"""법원경매정보 물건 목록 (2026-12-01 사용자 요청: 데이터를 리치고가 아니라 법원 기준으로).

법원경매정보 > 경매물건 > 물건상세검색 화면을 사람처럼 열어 소재지·용도·기간으로 검색하고, 사이트가 스스로 부르는
검색 응답(JSON)을 읽는다 (직접 API 호출 안 함 — 예전에 IP 차단됨). 결과 페이지마다 6~10초, 검색 조건마다 15초 쉬고
'차단' 응답이면 바로 멈춘다. 법원 검색은 오늘부터 2주 안 매각기일만 된다 (매각공고가 2주 전에 올라옴).

결과: predictions/court_list.json
  {updated, from, to, scopes: {이름: {done, total, got}}, items: {'2024타경4576[1]': {...}}, alias: {중복사건 키: 대표 키}}
  batch_predict.py / other_items.py 가 읽어 기일·최저가·감정가·유찰·용도·법원·담당계를 법원 값으로 맞추고,
  검색이 끝까지 된 범위(scope done)의 2주 안 물건 중 법원 목록에 없는 것은 뺀다 (court_sync.py).
노트북(run_all night)과 GitHub Actions(auction_predict.yml, 노트북이 꺼졌을 때) 둘 다에서 실행. 실패해도 다른 단계는 계속.
사용: python court_list.py [--budget-min 30] [--only 서울아파트] [--max-pages N]"""
import argparse, datetime as dt, json, os, random, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'predictions', 'court_list.json')
URL = 'https://www.courtauction.go.kr/pgj/index.on?w2xPath=/pgj/ui/pgj100/PGJ151F00.xml'
P = 'mf_wfm_mainFrame_'
KST = dt.timezone(dt.timedelta(hours=9))
SIDO = {'서울': '서울특별시', '경기': '경기도'}


def log(m):
    print(f'[{dt.datetime.now(KST):%H:%M:%S}] {m}', flush=True)


def scopes():
    """검색 범위: (이름, 시도, 시군구|None, 중분류, 소분류|None). 서울은 시도 전체로 한 번에, 경기는 검색 지역 시군구마다."""
    sys.path.insert(0, HERE)
    import search_cfg
    cfg = search_cfg.load()
    apt = [tuple(x) for x in (cfg.get('apt') or [])]
    out = [('서울 아파트', '서울', None, '주거용건물', '아파트'),
           ('서울 오피스텔', '서울', None, '주거용건물', '오피스텔'),
           ('서울 상업·업무용', '서울', None, '상업용및업무용', None),
           ('서울 용도복합', '서울', None, '용도복합용', None),
           ('서울 다가구', '서울', None, '주거용건물', '다가구주택'),
           ('서울 단독', '서울', None, '주거용건물', '단독주택'),
           ('서울 상가주택', '서울', None, '주거용건물', '상가주택')]
    cities = []
    for sd, sgg in apt:
        if sd != '서울':
            out.append((f'{sd} {sgg} 아파트', sd, sgg, '주거용건물', '아파트'))
            c = sgg.split()[0]
            if ' ' in sgg and (sd, c) not in cities: cities.append((sd, c))
    # 구가 새로 생긴 시(화성시 동탄구 등)는 예전에 접수된 사건이 '화성시'로만 등록돼 구 검색에 안 나옴 → 시 단위로도 검색
    for sd, c in cities:
        out.append((f'{sd} {c} 전체 아파트', sd, c, '주거용건물', '아파트'))
    return out


def norm(s):
    return re.sub(r'\s+', '', s or '')


def area_of(x):
    m = re.findall(r'([\d.]+)㎡', (x.get('pjbBuldList') or '') + ' ' + (x.get('convAddr') or ''))
    try: return float(m[0]) if m else float(x.get('minArea') or 0) or None
    except ValueError: return None


def rec(x, scope):
    d = x.get('maeGiil') or ''
    return dict(court=x.get('jiwonNm'), case=x.get('srnSaNo'), item_no=int(x.get('maemulSer') or 1),
                usage=x.get('dspslUsgNm'), cls=[x.get('lclsUtilCd'), x.get('mclsUtilCd'), x.get('sclsUtilCd')],
                sd=x.get('hjguSido'), sgg=x.get('hjguSigu'), emd=x.get('hjguDong'), lotno=x.get('daepyoLotno'),
                bldg=(x.get('buldNm') or '').strip() or None, unit=(x.get('buldList') or '').strip() or None, area=area_of(x),
                # 이번 기일 최저가 = notifyMinmaePrice1 (minmaePrice 는 앞 회차 값, 2026-12-01 확인: 2025타경104318 유찰1 → 3.4억 vs 공고 2.72억)
                appr=int(x.get('gamevalAmt') or 0), low=int(x.get('notifyMinmaePrice1') or 0) or int(x.get('minmaePrice') or 0),
                low_rate=int(x.get('notifyMinmaePriceRate1') or 0) or None, fails=int(x.get('yuchalCnt') or 0),
                date=f'{d[:4]}-{d[4:6]}-{d[6:8]}' if len(d) == 8 else '', time=x.get('maeHh1') or '',
                place=x.get('maePlace'), dept=x.get('jpDeptNm'), tel=x.get('tel'), addr=x.get('printSt'),
                dup=[s for s in re.split(r'<br/?>', x.get('dupSaNo') or '') if s.strip()], bigo=x.get('mulBigo') or '',
                stat=x.get('mulStatcd'), stop=x.get('stopsaGbncd'), scope=scope)


class Blocked(Exception):
    pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget-min', type=float, default=float(os.environ.get('COURT_LIST_BUDGET_MIN', '35')))
    ap.add_argument('--only')
    ap.add_argument('--max-pages', type=int, default=200)
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    now = dt.datetime.now(KST); today = now.date()
    d_from, d_to = today, today + dt.timedelta(days=13)
    only = [o.replace(' ', '') for o in (a.only or '').split(',') if o.strip()]
    S = [s for s in scopes() if not only or any(o in s[0].replace(' ', '') for o in only)]
    items, status = {}, {}
    t0 = time.time(); blocked = False
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        ctx = br.new_context(viewport={'width': 1400, 'height': 1000}, locale='ko-KR')
        ctx.set_default_timeout(30000)
        pg = ctx.new_page()
        pg.on('dialog', lambda dg: dg.accept())

        def wait_json(click_sel):
            with pg.expect_response(lambda r: 'searchControllerMain' in r.url, timeout=30000) as ri:
                pg.click(click_sel)
            j = json.loads(ri.value.text())
            if '차단' in (j.get('message') or ''):
                raise Blocked(j.get('message'))
            return j.get('data') or {}

        def pick(sel, want, by_norm=True):
            opts = pg.eval_on_selector_all(f'#{P}{sel} option', 'os=>os.map(o=>o.text.trim())')
            lab = next((o for o in opts if o == want), None) or (next((o for o in opts if norm(o) == norm(want)), None) if by_norm else None)
            if not lab:
                raise RuntimeError(f'{sel}: "{want}" 없음 ({opts[:12]}…)')
            pg.select_option(f'#{P}{sel}', label=lab); pg.wait_for_timeout(1500)

        try:
            for name, sd, sgg, mcl, scl in S:
                if time.time() - t0 > a.budget_min * 60:
                    log(f'시간 한도 → {name} 생략'); status[name] = dict(done=False, reason='시간 한도'); continue
                st = status[name] = dict(done=False, total=None, got=0)
                try:
                    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(3000)
                    pg.click(f'label[for="{P}rad_rletSrchBtn_input_1"]'); pg.wait_for_timeout(1500)   # 소재지(지번주소)
                    pick('sbx_rletAdongSdS', SIDO[sd])
                    if sgg:
                        try: pick('sbx_rletAdongSggS', sgg)
                        except RuntimeError:
                            if '전체' in name:   # 시 단위 칸이 없는 시(성남·수원·용인)는 구 검색으로 충분 → 해당 없음
                                st.update(done=True, total=0, reason='시 단위 칸 없음 (구 검색으로 충분)'); log(f'{name}: 시 단위 칸 없음 → 생략'); continue
                            pick('sbx_rletAdongSggS', sgg.split()[0])   # '화성시 동탄구' 칸이 없으면 '화성시' 전체
                    pick('sbx_rletLclLst', '건물'); pick('sbx_rletMclLst', mcl)
                    if scl: pick('sbx_rletSclLst', scl)
                    pg.fill(f'#{P}cal_rletPerdStr_input', d_from.strftime('%Y.%m.%d'))
                    pg.fill(f'#{P}cal_rletPerdEnd_input', d_to.strftime('%Y.%m.%d')); pg.wait_for_timeout(500)
                    data = wait_json(f'#{P}btn_gdsDtlSrch')
                    tot = int(((data.get('dma_pageInfo') or {}).get('totalCnt')) or 0); st['total'] = tot
                    psize = int((data.get('dma_pageInfo') or {}).get('pageSize') or 10)   # 사이트가 앞 검색의 쪽당 건수를 기억함
                    if tot > psize and psize < 40:   # 쪽당 40건으로 (클릭 수 1/4)
                        pg.wait_for_timeout(random.uniform(4000, 6000))
                        try:
                            with pg.expect_response(lambda r: 'searchControllerMain' in r.url, timeout=30000) as ri:
                                pg.select_option(f'#{P}sbx_pageSize', label='40')
                            j = json.loads(ri.value.text())
                            if '차단' in (j.get('message') or ''): raise Blocked(j.get('message'))
                            d2 = j.get('data') or {}
                            if d2.get('dlt_srchResult'):
                                data = d2; psize = int((d2.get('dma_pageInfo') or {}).get('pageSize') or 40)
                        except Blocked:
                            raise
                        except Exception as e:
                            log(f'{name}: 쪽당 40건 전환 실패 → 10건씩 ({type(e).__name__})')
                    page, seen, raw = 1, set(), set()
                    while True:
                        for x in data.get('dlt_srchResult') or []:
                            r = rec(x, name)
                            raw.add(f"{r['case']}[{r['item_no']}]#{x.get('mokmulSer')}#{x.get('docid')}")   # 총건수는 목록(행) 기준 — 한 물건에 목록 여러 개
                            # 시 전체로 검색한 경우(예: '화성시 동탄구' 칸이 없음)도 거르지 않음 — 법원 주소는 '화성시 반송동'처럼 구가 없어서
                            # 거르면 동탄 물건이 빠짐. 목록이 넓은 건 문제없음(맞춰 보기에만 씀).
                            k = f"{r['court']}|{r['case']}[{r['item_no']}]"   # 사건번호는 법원마다 겹침 → 법원까지 키
                            items[k] = r; seen.add(k)
                        st['got'] = len(seen)
                        n_pages = -(-tot // psize)
                        if page >= n_pages or page >= a.max_pages: break
                        page += 1
                        pg.wait_for_timeout(random.uniform(6000, 10000))
                        sel = f'#{P}pgl_gdsDtlSrchPage_page_{page}'
                        if not pg.locator(sel).count():   # 다음 10쪽 묶음
                            nxt = f'#{P}pgl_gdsDtlSrchPage_next_btn'
                            if not pg.locator(nxt).count(): raise RuntimeError(f'{page}쪽 버튼 없음')
                            data = wait_json(nxt)
                            continue_page = int(((data.get('dma_pageInfo') or {}).get('pageNo')) or page)
                            if continue_page != page: raise RuntimeError(f'다음 묶음 이동 실패 ({continue_page}≠{page})')
                            continue
                        data = wait_json(sel)
                    st['done'] = page >= -(-tot // psize) and len(raw) >= tot * 0.98   # 받은 건수가 법원 총건수와 맞아야 '끝까지'
                    log(f'{name}: {st["got"]}/{tot}건 ({page}쪽)' + ('' if st['done'] else ' · 일부만'))
                except Blocked as e:
                    blocked = True; st['reason'] = f'차단: {e}'; log(f'사이트 차단 응답 → 중단: {e}'); break
                except Exception as e:
                    st['reason'] = f'{type(e).__name__}: {str(e)[:150]}'; log(f'{name}: 실패 {st["reason"]}')
                pg.wait_for_timeout(random.uniform(12000, 18000))
        finally:
            br.close()
    if only:   # 일부 범위만 다시 받은 경우: 같은 날 기존 파일의 나머지 범위와 합침
        try:
            old = json.load(open(OUT, encoding='utf-8'))
            if old.get('from') == d_from.isoformat():
                redo = set(status)
                for k, r in (old.get('items') or {}).items():
                    if r.get('scope') not in redo and k not in items: items[k] = r
                status = {**{k: v for k, v in (old.get('scopes') or {}).items() if k not in redo}, **status}
        except Exception:
            pass
    alias = {}
    for k, r in items.items():
        for dcase in r['dup']:
            dcase = dcase.strip()
            if re.fullmatch(r'\d{4}타경\d+', dcase) and dcase != r['case']:
                alias[f"{r['court']}|{dcase}[{r['item_no']}]"] = k
    out = dict(updated=now.isoformat(timespec='seconds'), source='법원경매정보 물건상세검색', **{'from': d_from.isoformat(), 'to': d_to.isoformat()},
               scopes=status, blocked=blocked, items=items, alias=alias)
    ok = sum(1 for s in status.values() if s.get('done'))
    if ok == 0:   # 하나도 못 받았으면 이전 파일 유지
        log(f'완료된 범위 없음 → 저장 안 함 ({json.dumps(status, ensure_ascii=False)[:300]})'); sys.exit(1)
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    log(f'저장 {OUT}: {len(items)}건, 범위 {ok}/{len(status)} 완료' + (' (차단으로 중단)' if blocked else ''))


if __name__ == '__main__':
    main()

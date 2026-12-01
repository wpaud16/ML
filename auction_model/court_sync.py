"""리치고 물건을 법원경매정보 목록(court_list.py → predictions/court_list.json) 기준으로 맞추기 (2026-12-01 사용자 요청).

- 법원 목록에 있는 물건: 감정가·최저가·유찰 횟수·매각기일·용도·법원·담당계·법정·시각은 법원 값을 쓴다
  (예측 입력도 auction_predictor.OVER 로 법원 값 사용).
- 법원 목록에 없는데 리치고 기일이 법원 검색 기간(오늘~2주) 안이고, 그 범위 검색이 끝까지 된 물건
  → 법원에 매각공고가 없음(변경·연기·취하·정지 등) → 뺀다.
- 법원 용도가 종류와 다르면(아파트인데 법원 '다세대주택' 등) 뺀다.
- 2주 밖 물건은 법원 공고 전이라 리치고 값 그대로 (카드에 '법원 공고 전' 표시).
목록 파일이 없거나 오래됐으면(20시간 넘음) 아무것도 안 함 → 예전처럼 리치고 기준."""
import json, os, re
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, 'predictions', 'court_list.json')
KST = timezone(timedelta(hours=9))
MAX_AGE_H = 20
OTHER_SCOPES = ('서울 상업·업무용', '서울 용도복합', '서울 다가구', '서울 단독', '서울 상가주택')
USAGE_OK = {'아파트': lambda u: u == '아파트', '오피스텔': lambda u: '오피스텔' in u}   # 법원 대표 용도 ('상가,오피스텔,근린시설' 묶음 포함)


def load(now=None):
    now = now or datetime.now(KST)
    try:
        C = json.load(open(PATH, encoding='utf-8'))
        up = datetime.fromisoformat(C['updated'])
        if (now - up).total_seconds() > MAX_AGE_H * 3600:
            print(f'법원 목록이 오래됨({C["updated"]}) → 리치고 기준'); return None
        return C
    except FileNotFoundError:
        print('법원 목록 없음 → 리치고 기준'); return None
    except Exception as e:
        print(f'법원 목록 읽기 실패 → 리치고 기준: {type(e).__name__}: {e}'); return None


def _cn(s):
    """법원 이름 맞추기: '수원지방법원 성남지원' ~ '성남지원', '서울중앙지방법원' ~ '서울중앙지법'."""
    s = re.sub(r'\s+', '', s or '').replace('지방법원', '지법')
    return s.split('지법')[-1] if s.endswith('지원') else s


def _index(C):
    if '_idx' not in C:
        idx = {}
        for k, r in C['items'].items():
            idx.setdefault(k.split('|', 1)[-1], []).append(r)
        for a, k in (C.get('alias') or {}).items():
            if k in C['items']: idx.setdefault(a.split('|', 1)[-1], []).append(C['items'][k])
        C['_idx'] = idx
    return C['_idx']


def find(C, key, court=None):
    """key = '2025타경104318[1]', court = 리치고 법원 이름 (사건번호는 법원마다 겹쳐서 법원까지 맞춤)."""
    if not C: return None
    rs = _index(C).get(key) or []
    if court:
        rs = [r for r in rs if _cn(r.get('court')) == _cn(court)]
    return rs[0] if len(rs) == 1 or (rs and court) else None


def in_window(C, d):
    return bool(C and d and C['from'] <= d <= C['to'])


def scope_done(C, cat, region):
    """region: '서울 강남구' / '경기 성남시 수정구'."""
    if not C: return False
    sc = C.get('scopes') or {}
    sd, _, sgg = (region or '').partition(' ')
    if cat in ('아파트', '오피스텔'):
        name = f'서울 {cat}' if sd == '서울' else f'{sd} {sgg} {cat}'
        city = f'{sd} {sgg.split()[0]} 전체 {cat}' if ' ' in sgg else None   # 시 단위 검색도 했으면 그것까지 끝나야
        return bool((sc.get(name) or {}).get('done')) and (city is None or city not in sc or bool(sc[city].get('done')))
    if cat in ('상가', '건물'):
        return sd == '서울' and all((sc.get(n) or {}).get('done') for n in OTHER_SCOPES)
    return False


def over_of(r):
    return dict(appr=r['appr'] or None, low=r['low'] or None, fails=r['fails'], date=r['date'] or None)


def check(C, key, cat, region, rg_date, court=None):
    """→ ('court', 법원 기록) / ('drop', 사유) / ('keep', None: 법원 확인 불가 → 리치고 값)."""
    if not C: return 'keep', None
    r = find(C, key, court)
    if r:
        ok = USAGE_OK.get(cat)
        if ok and not ok(r.get('usage') or ''):
            return 'drop', f"법원 용도 '{r.get('usage')}' ({cat} 아님)"
        return 'court', r
    if _index(C).get(key):   # 같은 사건번호가 다른 이름의 법원으로만 있음 → 법원 이름 표기 차이일 수 있어 빼지 않음
        return 'keep', None
    if in_window(C, rg_date) and scope_done(C, cat, region):
        return 'drop', '법원 매각공고 없음 (변경·연기·취하 등, 법원 기준)'
    return 'keep', None


def facts(r):
    """카드·결과에 붙일 법원 값 (만원 단위는 기존 필드와 같게)."""
    return dict(appr_manwon=int(r['appr'] / 1e4) if r.get('appr') else None, low_manwon=int(r['low'] / 1e4) if r.get('low') else None,
                fails=r['fails'], bidding_date=r['date'], court=r['court'],
                court_list=dict(usage=r.get('usage'), dept=r.get('dept'), place=r.get('place'), time=r.get('time'), tel=r.get('tel'),
                                bldg=r.get('bldg'), unit=r.get('unit'), area=r.get('area'), bigo=r.get('bigo') or None))


def apply_facts(v, r):
    f = facts(r)
    for k in ('appr_manwon', 'low_manwon'):
        if f[k] is None: f.pop(k)
    if not f.get('bidding_date'): f.pop('bidding_date')
    v.update(f); v['basis'] = '법원'
    if v.get('appr_manwon'): v['appr_eok'] = round(v['appr_manwon'] / 1e4, 3)
    if v.get('low_manwon'): v['low_eok'] = round(v['low_manwon'] / 1e4, 3)
    return v


def summary(C, items, dropped):
    if not C: return dict(used=False)
    return dict(used=True, updated=C['updated'], window=[C['from'], C['to']], n_court=len(C['items']),
                scopes={k: bool(s.get('done')) for k, s in (C.get('scopes') or {}).items()},
                court_basis=sum(1 for v in items.values() if v.get('basis') == '법원'), dropped=dropped)

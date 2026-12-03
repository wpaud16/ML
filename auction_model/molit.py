"""국토부 아파트 실거래 + M 시세 (2026-11-05 확정, 사용자 결정 — 백테스트 dev/sise_bt.py·dev/combo_bt.py: 평균 오차 5.08→4.78%).

M 시세 = w × (층 보정 실거래 12개월 최근성 가중 평균) + (1 − w) × (층 보정 리치고 시세)
  - 실거래: 같은 단지(리치고 지번 = 국토부 동+지번), 전용 ±1㎡, 직거래·해제 제외, 최근 12개월, 반감기 3개월 가중,
            시군구 월별 ㎡당 중앙값 지수(3개월 이동 중앙)로 오늘 값으로 보정
  - 층 보정: 단지 안 상대 층 구간(1층·2~3층·저층·중층·고층·꼭대기) 가격 비율 FP (2024-07 이전 국토부 거래로 추정)
  - w = neff/(neff+2) (최대 0.7) × (1 − 0.5 × min(분산/0.2, 1)), neff = 가중치 합, 분산 = 거래가 표준편차/평균
  - 실거래 0건이면 층 보정 리치고 (no_trade=True → 메일에서 숨김, 웹페이지 '실거래 없음(참고)')
데이터: 공공데이터포털 API (환경변수 MOLIT_API_KEY), 시군구별 월 단위 캐시 molit_cache/apt_<코드>.csv.gz
  (지난달 이전 달은 한 번 받으면 재사용, 최근 2개월은 신고 지연 때문에 매번 다시 받음)."""
import os, re, json, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import date
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'molit_cache'); os.makedirs(CACHE, exist_ok=True)
URL = 'https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev'
FP = {'1층': 0.95, '2~3층': 0.975, '저층': 0.99, '중층': 1.0, '고층': 1.004, '꼭대기': 0.998, 'mid': 0.994}
COLS = ['aptSeq', 'aptNm', 'umdNm', 'jibun', 'excluUseAr', 'floor', 'buildYear', 'dealYear', 'dealMonth', 'dealDay', 'dealAmount', 'cdealType', 'dealingGbn']
CODE = {('서울', '종로구'): '11110', ('서울', '중구'): '11140', ('서울', '용산구'): '11170', ('서울', '성동구'): '11200', ('서울', '광진구'): '11215',
        ('서울', '동대문구'): '11230', ('서울', '중랑구'): '11260', ('서울', '성북구'): '11290', ('서울', '강북구'): '11305', ('서울', '도봉구'): '11320',
        ('서울', '노원구'): '11350', ('서울', '은평구'): '11380', ('서울', '서대문구'): '11410', ('서울', '마포구'): '11440', ('서울', '양천구'): '11470',
        ('서울', '강서구'): '11500', ('서울', '구로구'): '11530', ('서울', '금천구'): '11545', ('서울', '영등포구'): '11560', ('서울', '동작구'): '11590',
        ('서울', '관악구'): '11620', ('서울', '서초구'): '11650', ('서울', '강남구'): '11680', ('서울', '송파구'): '11710', ('서울', '강동구'): '11740',
        ('경기', '수원시 장안구'): '41111', ('경기', '수원시 권선구'): '41113', ('경기', '수원시 팔달구'): '41115', ('경기', '수원시 영통구'): '41117',
        ('경기', '성남시 수정구'): '41131', ('경기', '성남시 중원구'): '41133', ('경기', '성남시 분당구'): '41135', ('경기', '의정부시'): '41150',
        ('경기', '안양시 만안구'): '41171', ('경기', '안양시 동안구'): '41173', ('경기', '부천시 원미구'): '41192', ('경기', '부천시 소사구'): '41194',
        ('경기', '부천시 오정구'): '41196', ('경기', '광명시'): '41210', ('경기', '평택시'): '41220', ('경기', '동두천시'): '41250',
        ('경기', '안산시 상록구'): '41271', ('경기', '안산시 단원구'): '41273', ('경기', '고양시 덕양구'): '41281', ('경기', '고양시 일산동구'): '41285',
        ('경기', '고양시 일산서구'): '41287', ('경기', '구리시'): '41310', ('경기', '남양주시'): '41360', ('경기', '오산시'): '41370',
        ('경기', '시흥시'): '41390', ('경기', '군포시'): '41410', ('경기', '의왕시'): '41430', ('경기', '하남시'): '41450',
        ('경기', '용인시 처인구'): '41461', ('경기', '용인시 기흥구'): '41463', ('경기', '용인시 수지구'): '41465', ('경기', '파주시'): '41480',
        ('경기', '이천시'): '41500', ('경기', '안성시'): '41550', ('경기', '김포시'): '41570', ('경기', '광주시'): '41610', ('경기', '양주시'): '41630',
        ('경기', '포천시'): '41650', ('경기', '여주시'): '41670', ('경기', '양평군'): '41830',
        ('경기', '과천시'): '41290', ('경기', '화성시 동탄구'): '41597',
        ('경기', '화성시 만세구'): '41591', ('경기', '화성시 효행구'): '41593', ('경기', '화성시 병점구'): '41595',   # 2026-12-03 경기 전체
        ('경기', '연천군'): '41800', ('경기', '가평군'): '41820'}   # 2026-11-30 과천·동탄 추가 (동탄구 = 리치고 법정동 코드 41597)
_MEM = {}
_STALE = {}   # 시군구 코드 → 최근 달 재다운로드 실패로 이전 캐시를 쓴 경우 메모
import threading
_LOCK = threading.Lock()   # 배치가 여러 스레드로 물건을 처리해도 같은 시군구를 한 번만 받는다


def _key():
    return (os.environ.get('MOLIT_API_KEY') or '').strip()


def _call(lawd, ym, page=1):
    q = urllib.parse.urlencode(dict(serviceKey=_key(), LAWD_CD=lawd, DEAL_YMD=ym, pageNo=page, numOfRows=1000))
    for k in range(4):
        try:
            root = ET.fromstring(urllib.request.urlopen(URL + '?' + q, timeout=40).read().decode('utf-8', 'replace'))
            code = (root.findtext('.//resultCode') or '').strip()
            if code not in ('00', '000'):
                raise RuntimeError(f'API {code} {(root.findtext(".//resultMsg") or "").strip()}')
            return [{c.tag: (c.text or '').strip() for c in it} for it in root.iter('item')], int(root.findtext('.//totalCount') or 0)
        except Exception as e:
            err = str(e).replace(_key(), '***') if _key() else str(e)
            time.sleep(3 + 5 * k)
    raise RuntimeError(f'국토부 API 실패 {lawd} {ym}: {err[:150]}')


def _months(n=13, today=None):
    t = pd.Timestamp(today or date.today())
    return [p.strftime('%Y%m') for p in pd.period_range(t - pd.DateOffset(months=n), t, freq='M')]


def load_sgg(sd, sgg, months=13, refresh_recent=2, today=None):
    """시군구 최근 N개월 거래 (캐시 사용). API 키 없으면 캐시만."""
    lawd = CODE.get((sd, sgg))
    if not lawd: return None
    if lawd in _MEM: return _MEM[lawd]
    with _LOCK:
        if lawd in _MEM: return _MEM[lawd]
        return _load(sd, sgg, lawd, months, refresh_recent, today)


def _load(sd, sgg, lawd, months, refresh_recent, today):
    path = os.path.join(CACHE, f'apt_{lawd}.csv.gz')
    old = pd.read_csv(path, dtype=str) if os.path.exists(path) else pd.DataFrame(columns=COLS + ['ym'])
    want = _months(months, today); recent = set(want[-refresh_recent:])
    have = set(old.ym.unique()) if len(old) else set()
    if _key():
        parts = [old[~old.ym.isin(recent)]] if len(old) else []
        for ym in want:
            if ym in have and ym not in recent: continue
            rows, page = [], 1
            try:
                while True:
                    items, total = _call(lawd, ym, page)
                    rows += [{c: x.get(c, '') for c in COLS} | {'ym': ym} for x in items]
                    if page * 1000 >= total: break
                    page += 1
            except Exception as e:
                # 2026-11-28: 최근 달 재다운로드가 API 장애로 실패하면 시군구 전체를 버리고 리치고로 떨어지던 문제
                # (그날 108건 모델 시세가 리치고로 바뀜, 삼부 추천가 8.23→8.42억). 그 달은 전날 캐시를 그대로 쓴다.
                if ym not in have: raise
                _STALE[lawd] = f'{ym} 다시 받기 실패 → 이전 캐시 사용'
                parts.append(old[old.ym == ym]); continue
            parts.append(pd.DataFrame(rows, columns=COLS + ['ym']))
        new = pd.concat(parts, ignore_index=True) if parts else old
        new = new[new.ym >= want[0]]
        new.to_csv(path, index=False, compression='gzip')
        old = new
    _MEM[lawd] = _prep(old)
    return _MEM[lawd]


def _prep(m):
    if not len(m): return m
    m = m[(m.cdealType.fillna('') == '') & (m.dealingGbn.fillna('') != '직거래')].copy()
    m['price'] = pd.to_numeric(m.dealAmount.str.replace(',', ''), errors='coerce') * 1e4
    m['area'] = pd.to_numeric(m.excluUseAr, errors='coerce'); m['floor'] = pd.to_numeric(m.floor, errors='coerce')
    m['d'] = pd.to_datetime(m.dealYear + '-' + m.dealMonth.str.zfill(2) + '-' + m.dealDay.str.zfill(2), errors='coerce')
    m = m.dropna(subset=['price', 'area', 'd'])
    m['ppa'] = m.price / m.area; m['p'] = m.d.dt.to_period('M')
    m['top'] = m.groupby('aptSeq').floor.transform('max'); m['jb'] = m.jibun.astype(str).str.strip()
    return m


def fbin(f, top):
    if f is None or pd.isna(f) or pd.isna(top) or top < 3: return 'mid'
    if f <= 1: return '1층'
    if f <= 3: return '2~3층'
    if f >= top: return '꼭대기'
    r = f / top
    return '저층' if r < 1 / 3 else ('중층' if r < 2 / 3 else '고층')


def floor_of(address):
    x = re.search(r'(\d+)층', address or '')
    return int(x.group(1)) if x else (1 if '지하' in (address or '') else None)


def sise_feat(t, ix, I, tp, t0):
    """t: 같은 단지·면적 12개월 거래(날짜순). 반환: s_tr12(지수 보정 중앙값), s_tr12f(+층 보정), s_last·s_last_age_m(최근 1건),
    s_tr3(3개월 중앙값), s_n12, s_neff·s_disp(반감기 3개월 가중 합·흩어짐), s_q60(60% 분위, 3건 이상)."""
    k = np.array([I / float(ix.get(p, I)) for p in t.p])
    a = t.price.values * k
    af = a * np.array([tp / FP.get(fbin(f, tt), 1.0) for f, tt in zip(t.floor, t.top)])
    age = (t0 - t.d).dt.days.values / 30.4; wt = 0.5 ** (age / 3)
    r3 = t.d.values >= np.datetime64(t0 - pd.DateOffset(months=3))
    return dict(s_tr12=float(np.median(a)), s_tr12f=float(np.median(af)), s_last=float(af[-1]), s_last_age_m=float(age[-1]),
                s_tr3=float(np.median(a[r3])) if r3.any() else np.nan, s_n12=int(len(t)), s_neff=float(wt.sum()),
                s_disp=float(np.std(af, ddof=1) / np.mean(af)) if len(af) >= 3 else np.nan,
                s_q60=float(np.quantile(a, .6)) if len(a) >= 3 else np.nan)


LONG_MONTHS = 36


def load_long(sd, sgg, today=None):
    """시군구 14~36개월 전 거래 (리치고 단지 없는 물건용, 2026-11-30). 지난 달은 바뀌지 않으므로 없는 달만 받아 apt_<코드>_long.csv.gz 에 쌓음.
    API 실패한 달은 건너뜀 (있는 만큼만)."""
    lawd = CODE.get((sd, sgg))
    if not lawd: return None
    key = lawd + '_long'
    if key in _MEM: return _MEM[key]
    with _LOCK:
        if key in _MEM: return _MEM[key]
        path = os.path.join(CACHE, f'apt_{lawd}_long.csv.gz')
        old = pd.read_csv(path, dtype=str) if os.path.exists(path) else pd.DataFrame(columns=COLS + ['ym'])
        want = [x for x in _months(LONG_MONTHS, today) if x not in _months(13, today)]
        have = set(old.ym.unique()) if len(old) else set()
        parts = [old[old.ym.isin(want)]] if len(old) else []
        got = False
        if _key():
            for ym in want:
                if ym in have: continue
                rows, page = [], 1
                try:
                    while True:
                        items, total = _call(lawd, ym, page)
                        rows += [{c: x.get(c, '') for c in COLS} | {'ym': ym} for x in items]
                        if page * 1000 >= total: break
                        page += 1
                except Exception:
                    continue
                parts.append(pd.DataFrame(rows, columns=COLS + ['ym'])); got = True
        new = pd.concat(parts, ignore_index=True) if parts else old
        if got: new.to_csv(path, index=False, compression='gzip')
        _MEM[key] = _prep(new) if len(new) else new
        return _MEM[key]


def appr_sise(sd, sgg, appr_won, appr_date, today=None):
    """같은 건물 실거래가 없을 때 대략 시세 (2026-11-30 사용자 요청: 대략적으로라도 예측):
    법원 감정가 × (지금 시군구 국토부 ㎡당 지수 ÷ 감정 무렵 지수). 지수는 최근 36개월, 감정이 그보다 오래면 가장 오래된 달.
    국토부 자료가 없으면 감정가 그대로. 반환 dict(mkt, basis, n12=0, …, trend) — trade_only 와 같은 모양."""
    t0 = pd.Timestamp(today or date.today())
    f, trend = 1.0, dict(mom3=np.nan, mom6=np.nan, mom12=np.nan, dd24=np.nan)
    try:
        m = load_sgg(sd, sgg)
        lg = load_long(sd, sgg, today)
        allm = pd.concat([x for x in (lg, m) if x is not None and len(x)], ignore_index=True)
        ix = allm[allm.d <= t0].groupby('p').ppa.median().sort_index()
        ix = ix.reindex(pd.period_range(ix.index.min(), ix.index.max(), freq='M')).interpolate(limit_direction='both').rolling(3, min_periods=1).median()
        I = float(ix.iloc[-1])
        p0 = pd.Timestamp(appr_date).to_period('M') if appr_date else ix.index[0]
        f = I / float(ix.get(p0, ix.iloc[0] if p0 < ix.index[0] else I))
        f = float(np.clip(f, 0.7, 1.4))

        def back(k): return float(ix.iloc[-1 - k]) if len(ix) > k else np.nan
        trend = dict(mom3=I / back(3) - 1, mom6=I / back(6) - 1, mom12=I / back(12) - 1, dd24=I / float(ix.iloc[-25:].max()) - 1)
    except Exception:
        pass
    return dict(mkt=float(appr_won) * f, basis=f'감정가 기준 (실거래 없음, 감정 후 시군구 시세 {(f - 1) * 100:+.1f}% 보정)', n12=0, neff=0.0,
                disp=None, floor_bin=None, fprem=1.0, last_trade=None, feat=dict(s_n12=0), trend=trend, note=None, appr_factor=round(f, 4))


SIZE_B = -0.305   # ㎡당 가격 ∝ 면적^b (같은 단지·같은 달 거래, 2024-07 이전 85,063건 — dev/nodanji_bt.py)
# 섞기 가중치 (dev/nodanji_mix.py: 2025-01 이전 자료로 정하고 이후 자료로 검증). log(시세) = log(A) + Σ w·(log 근거 − log A) + c
MIX_W = {('C', 'D'): dict(C=0.705, D=0.078, c=-0.047), ('C',): dict(C=0.757, c=-0.062), ('D',): dict(D=0.287, c=-0.083)}


def alt_sise(sd, sgg, emd, jibun, name, area, build_year, appr_won, appr_date, address, today=None):
    """리치고 단지가 없는 아파트 시세 (2026-12-01 사용자 요청: 감정가만 말고 상관 높은 근거로, 백테스트 dev/nodanji_*.py).
    근거: B 같은 건물·같은 면적(±1㎡) 3년 안 실거래 / C 같은 건물 다른 평형(면적 차이 보정) / D 같은 동 비슷한 단지(준공 ±5년, 면적 ±25%)
          / A 감정가(시군구 지수 보정).
    B 가 10건 이상이면 B, 4~9건이면 B 80%·나머지 20%, 1~3건이면 B 10%·나머지 90% (기하 평균).
    나머지 = C·D·A 를 MIX_W 로 섞은 값, C·D 가 없으면 A 그대로.
    백테스트(2025~ 792건, 단지 정보 없음 가정) 낙찰가 평균 오차 6.13→5.93%, 같은 면적 1~3건 7.90→6.68%, 같은 면적 없음 11.18→9.00%."""
    t0 = pd.Timestamp(today or date.today())
    A = appr_sise(sd, sgg, appr_won, appr_date, today) if appr_won else None
    try:
        m = load_sgg(sd, sgg, today=today)
        try: lg = load_long(sd, sgg, today)
        except Exception: lg = None
        allm = pd.concat([x for x in (lg, m) if x is not None and len(x)], ignore_index=True) if m is not None else None
    except Exception:
        allm = None
    comp, note = {}, []
    if allm is not None and len(allm) and emd and area:
        allm = allm[(allm.d <= t0) & (allm.d >= t0 - pd.DateOffset(months=36))]
        ix = allm.groupby('p').ppa.median().sort_index()
        ix = ix.reindex(pd.period_range(ix.index.min(), ix.index.max(), freq='M')).interpolate(limit_direction='both').rolling(3, min_periods=1).median()
        I = float(ix.iloc[-1])
        same = allm.umdNm.map(lambda u: u == emd or emd in str(u).split())
        nn = _norm_nm(name)
        if jibun:
            own = allm[same & (allm.jb == jibun)]
        elif nn and len(nn) >= 2:
            own = allm[same & allm.aptNm.map(lambda a: (lambda b: len(b) >= 2 and (nn in b or b in nn))(_norm_nm(a)))]
        else:
            own = allm.iloc[:0]

        def at_area(t):
            return t.price.values * np.array([I / float(ix.get(p, I)) for p in t.p]) * (area / t.area.values) ** (1 + SIZE_B)
        ex = own[(own.area - area).abs() <= 1.0]
        if len(ex):
            tr = trade_only(sd, sgg, emd, jibun, area, address, today=today, name=name)
            if tr and str(tr.get('basis', '')).startswith('같은 면적'):
                comp['B'] = float(tr['mkt']); comp['B_n'] = int(len(ex)); comp['_tr'] = tr
        oth = own[((own.area - area).abs() > 1.0) & (own.area / area).between(0.6, 1 / 0.6)]   # 면적 0.6~1.67배, 2건 이상 (백테스트 7.6→7.1%)
        if len(oth) >= 2:
            comp['C'] = float(np.median(at_area(oth))); comp['C_n'] = int(len(oth))
        by0 = build_year
        if not by0 and len(own):
            by0 = pd.to_numeric(own.buildYear, errors='coerce').median()
        if by0 and not pd.isna(by0):
            o = allm[same & ~allm.aptSeq.isin(set(own.aptSeq))]
            o = o[((o.area - area).abs() / area <= 0.25) & ((pd.to_numeric(o.buildYear, errors='coerce') - float(by0)).abs() <= 5)]
            for mo in (12, 36):
                t = o[o.d >= t0 - pd.DateOffset(months=mo)]
                if len(t) >= 3:
                    per = t.assign(v=at_area(t)).groupby('aptSeq').v.median()
                    comp['D'] = float(per.median()); comp['D_k'] = int(len(per)); comp['D_n'] = int(len(t)); break
    if A is None and not comp:
        return None
    if A is None:   # 감정가가 없으면 있는 근거 중앙값
        vals = [comp[k] for k in ('B', 'C', 'D') if k in comp]
        A = dict(mkt=float(np.median(vals)), trend=dict(mom3=np.nan, mom6=np.nan, mom12=np.nan, dd24=np.nan), appr_factor=None, basis='')
    la = np.log(A['mkt'])
    key = tuple(k for k in ('C', 'D') if k in comp)
    if key:
        w = MIX_W[key]; P = float(np.exp(la + w['c'] + sum(w[k] * (np.log(comp[k]) - la) for k in key)))
    else:
        P = float(A['mkt'])   # 감정가뿐: 치우침 보정 안 함 (최근 시장에선 보정이 과함 — 백테스트)
    n = comp.get('B_n', 0)
    a = 1.0 if n >= 10 else 0.8 if n >= 4 else 0.1 if n >= 1 else 0.0
    mkt = float(np.exp(a * np.log(comp['B']) + (1 - a) * np.log(P))) if n else P
    parts = []
    if n: parts.append(f'같은 면적 실거래 {n}건' + ('' if a == 1 else f'({int(a * 100)}%)'))
    if 'C' in comp: parts.append(f"같은 건물 다른 평형 {comp['C_n']}건")
    if 'D' in comp: parts.append(f"같은 동 비슷한 단지 {comp['D_k']}곳")
    if a < 1: parts.append('감정가')
    tr = comp.get('_tr')
    return dict(mkt=mkt, basis=' + '.join(parts), rough=n < 4, n_same=n, comp={k: (round(v / 1e8, 3) if k in ('B', 'C', 'D') else v) for k, v in comp.items() if k != '_tr'},
                appr_sise=round(A['mkt'] / 1e8, 3), trend=(tr or {}).get('trend') or A.get('trend'), feat=(tr or {}).get('feat') or dict(s_n12=0),
                last_trade=(tr or {}).get('last_trade'), neff=(tr or {}).get('neff', 0.0), disp=(tr or {}).get('disp'), floor_bin=(tr or {}).get('floor_bin'),
                note=(tr or {}).get('note'), appr_factor=A.get('appr_factor'))


def _norm_nm(s):
    return re.sub(r'(아파트|apt|APT|\s|\(.*?\)|제?\d+동$)', '', str(s or ''))


def trade_only(sd, sgg, emd, jibun, area, address, today=None, name=None):
    """리치고 단지 페이지가 없는 아파트용 시세 (2026-11-30 사용자 요청: 단지 못 찾은 물건도 예측).
    건물 찾기: 같은 동·지번, 지번이 없으면(도로명 주소) 같은 동·단지명(국토부 aptNm).
    ① 같은 건물·전용 ±1㎡ 최근 12개월 실거래 → m_sise 와 같은 층 보정·최근 가중 평균
    ② 없으면 같은 건물 비슷한 면적(±20%) 12개월 ㎡당 × 전용면적
    ③ 12개월에 없으면 최대 36개월 전까지(①→②) — 시군구 국토부 ㎡당 지수로 오늘 값에 맞춤
    없으면 None. 반환 dict(mkt, basis, n12, neff, disp, last_trade, feat, trend=dict(mom3, mom6, mom12, dd24), note)."""
    m = load_sgg(sd, sgg)
    if m is None or not len(m) or not emd: return None
    nn = _norm_nm(name)

    def pick(x):
        same = x.umdNm.map(lambda u: u == emd or emd in str(u).split())
        if jibun:
            s = x[same & (x.jb == jibun)]
            if len(s) or not nn: return s
        if not nn or len(nn) < 2: return x.iloc[:0]
        return x[same & x.aptNm.map(lambda a: (lambda b: len(b) >= 2 and (nn in b or b in nn))(_norm_nm(a)))]
    t0 = pd.Timestamp(today or date.today())
    sj = pick(m)
    ix = m[m.d <= t0].groupby('p').ppa.median().sort_index()
    rec = sj[sj.d >= t0 - pd.DateOffset(months=12)] if len(sj) else sj
    top = sj.top.max() if len(sj) else np.nan
    exact = rec[(rec.area - area).abs() <= 1.0].sort_values('d') if len(rec) else rec
    near = rec[((rec.area - area).abs() / area) <= 0.2].sort_values('d') if len(rec) else rec
    t, basis = (exact, '같은 면적') if len(exact) else (near, '같은 건물 비슷한 면적(㎡당)') if len(near) else (None, None)
    old_used = False
    if t is None:   # ③ 36개월
        try: lg = load_long(sd, sgg, today)
        except Exception: lg = None
        if lg is not None and len(lg):
            allm = pd.concat([lg, m], ignore_index=True)
            ix = allm[allm.d <= t0].groupby('p').ppa.median().sort_index()
            sl = pick(allm)
            if len(sl):
                top = sl.top.max()
                ex2 = sl[(sl.area - area).abs() <= 1.0].sort_values('d')
                nr2 = sl[((sl.area - area).abs() / area) <= 0.2].sort_values('d')
                t, basis = (ex2, '같은 면적 (3년 안, 지수 보정)') if len(ex2) else (nr2, '같은 건물 비슷한 면적 (3년 안, ㎡당·지수 보정)') if len(nr2) else (None, None)
                old_used = t is not None
    if t is None or not len(t): return None
    fb = fbin(floor_of(address), top); tp = FP.get(fb, 1.0)
    ix = ix.reindex(pd.period_range(ix.index.min(), ix.index.max(), freq='M')).interpolate(limit_direction='both').rolling(3, min_periods=1).median()
    I = float(ix.iloc[-1])
    fl = np.array([tp / FP.get(fbin(f, tt), 1.0) for f, tt in zip(t.floor, t.top)])
    val = (t.price.values if basis.startswith('같은 면적') else t.ppa.values * area) * fl
    if old_used:   # 오래된 거래는 시군구 지수로 오늘 값에 맞춤
        val = val * np.array([I / float(ix.get(p, I)) for p in t.p])
    age = (t0 - t.d).dt.days.values / 30.4; wt = 0.5 ** (age / (12 if old_used else 3))

    def back(k):
        return float(ix.iloc[-1 - k]) if len(ix) > k else np.nan
    trend = dict(mom3=I / back(3) - 1, mom6=I / back(6) - 1, mom12=I / back(12) - 1 if len(ix) > 12 else np.nan,
                 dd24=I / float(ix.max()) - 1)
    try: feat = sise_feat(exact, ix, I, tp, t0) if len(exact) and not old_used else dict(s_n12=0)
    except Exception: feat = dict(s_n12=int(len(exact)))
    st = _STALE.get(CODE.get((sd, sgg)))
    return dict(mkt=float(np.sum(wt * val) / wt.sum()), basis=basis, n12=int(len(t)), neff=round(float(wt.sum()), 2),
                disp=round(float(np.std(val, ddof=1) / np.mean(val)), 3) if len(val) >= 3 else None, floor_bin=fb, fprem=tp,
                last_trade=dict(date=str(t.d.max().date()), price=int(t.price.iloc[-1]), area=float(t.area.iloc[-1])),
                feat=feat, trend=trend, note=f'국토부 {st}' if st else None)


def m_sise(sd, sgg, emd, jibun_addr, area, address, richgo_won, today=None, lag_days=0):
    """M 시세 (원). today = 기준일(기본 오늘), lag_days = 기준일 이전 며칠까지 계약된 거래만 (재학습: 매각일 −30일, 백테스트와 같게). 반환 dict(mkt, richgo, richgo_floor, trade_w, trade_avg, n12, neff, disp, w, floor_bin, fprem, no_trade, note)."""
    out = dict(mkt=richgo_won, richgo=richgo_won, no_trade=None, n12=0, w=0.0)   # no_trade None = 확인 못 함(숨기지 않음)
    try:
        m = load_sgg(sd, sgg)
    except Exception as e:
        out['note'] = f'국토부 실패: {str(e)[:80]}'; return out
    if m is None or not len(m):
        out['note'] = '국토부 자료 없음'; return out
    st = _STALE.get(CODE.get((sd, sgg)))
    if st: out['note'] = f'국토부 {st}'
    jb = (jibun_addr or '').split()[-1] if jibun_addr else None
    # 읍·면 지역: 국토부 umdNm = '오남읍 양지리', 리치고 emd = '오남읍' 또는 '양지리' → 띄어쓰기 단위로 비교 (2026-11-05 수정)
    same = m.umdNm.map(lambda u: u == emd or emd in str(u).split()) if emd else m.umdNm.map(lambda u: False)
    c = m[same & (m.jb == jb) & ((m.area - area).abs() <= 1.0)] if jb else m.iloc[:0]
    top = m[same & (m.jb == jb)].top.max() if jb else np.nan
    fb = fbin(floor_of(address), top); tp = FP.get(fb, 1.0)
    rf = richgo_won * tp
    out.update(floor_bin=fb, fprem=tp, richgo_floor=rf, mkt=rf, no_trade=True if jb else None)
    t0 = pd.Timestamp(today or date.today()); cut = t0 - pd.Timedelta(days=lag_days)
    t = c[(c.d >= t0 - pd.DateOffset(months=12)) & (c.d <= cut)]
    out['feat'] = dict(s_n12=0 if jb else np.nan)
    if not len(t): return out
    ix = m[m.d <= cut].groupby('p').ppa.median().sort_index()
    ix = ix.reindex(pd.period_range(ix.index.min(), ix.index.max(), freq='M')).interpolate(limit_direction='both').rolling(3, min_periods=1).median()
    I = float(ix.iloc[-1])
    try:   # 정확도 개선 모델용 실거래 세부값 (2026-11-15, dev/sise_bt.py 와 같은 정의: 시군구 지수로 기준일 값 보정, 층 보정)
        out['feat'] = sise_feat(t.sort_values('d'), ix, I, tp, t0)
    except Exception as e:
        out['feat'] = dict(s_n12=int(len(t)), err=str(e)[:80])
    # 거래가 × (이 물건 층 비율 / 그 거래 층 비율). 시군구 지수 추세 보정은 뺌 (2026-11-05: 거래 단지 구성에 따라 출렁여
    # 힐스테이트다산 실거래 평균이 12억대→9.6억으로 깎임. 백테스트 보정 없음 4.71% vs 있음 4.77%) — 최근 거래 가중(반감기 3개월)만 사용
    adj = t.price.values * np.array([tp / FP.get(fbin(f, tt), 1.0) for f, tt in zip(t.floor, t.top)])
    age = (t0 - t.d).dt.days.values / 30.4; wt = 0.5 ** (age / 3)
    tw = float(np.sum(wt * adj) / wt.sum()); neff = float(wt.sum())
    disp = float(np.std(adj, ddof=1) / np.mean(adj)) if len(adj) >= 3 else 0.1
    w = min(neff / (neff + 2), 0.7) * (1 - min(max(disp / 0.2, 0), 1) * 0.5)
    out.update(mkt=w * tw + (1 - w) * rf, trade_w=tw, n12=int(len(t)), neff=round(neff, 2), disp=round(disp, 3), w=round(w, 3), no_trade=False,
               last_trade=dict(date=str(t.d.max().date()), price=int(t.sort_values('d').price.iloc[-1])))
    return out

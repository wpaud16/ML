#!/usr/bin/env python3
"""JM 경매 낙찰가 예측기 (앙상블: 부스팅 + 군집별 회귀) — 보정된 낙찰확률.

사용법 (같은 폴더에 auction_train.csv, auction_config.json 필요):
  python3 auction_predictor.py predict --danji a7BuFFg --auction C49LSPHG
      -> JSON: 낙찰확률 40/45/50/55/60% 입찰가(만원), 500만원 단위 입찰가별 낙찰확률, 입력값 요약
  python3 auction_predictor.py calibrate   # (개발용) 월별 롤링 예측오차로 확률 곡선 재계산

낙찰확률 = P(실제 낙찰가 < 내 입찰가). 최근 12개월 롤링 예측오차 분포(가우시안 커널, 폭 BW)로
원확률을 구한 뒤, 2025-02 이후 1회 유찰 사건의 실제 결과로 맞춘 로지스틱 보정(a, b)을 적용한다.

예측 대상 정보는 리치고 단지 페이지(https://m.richgo.ai/realty/danji/<danji>)의
auctionInfo(해당 단지의 경매 목록)에서 auctionId로 찾아 읽는다.
학습: 2023-06~2026-10 서울·경기 아파트 매각 1,412건 (권리위험·지분 제외), 2026-10-29 구축.
"""
import sys, json, re, os, subprocess, argparse, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
try:
    from sklearn.linear_model import Ridge
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import KMeans
except ImportError:
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--break-system-packages', 'scikit-learn'])
    from sklearn.linear_model import Ridge
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import KMeans

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------- policy / rate (sale date & location) ----------------
RATE_PATH = [('2022-11-24', 3.25), ('2023-01-13', 3.50), ('2024-10-11', 3.25), ('2024-11-28', 3.00),
             ('2025-02-25', 2.75), ('2025-05-29', 2.50), ('2026-07-16', 2.75), ('2026-08-27', 3.00)]
GG12 = {'과천시', '광명시', '성남시 분당구', '성남시 수정구', '성남시 중원구', '수원시 영통구', '수원시 장안구',
        '수원시 팔달구', '안양시 동안구', '용인시 수지구', '의왕시', '하남시'}
GG_2026 = {'구리시', '화성시 동탄구', '용인시 기흥구'}
GANGNAM4 = {'강남구', '서초구', '송파구', '용산구'}
JSDC = {'잠실동', '삼성동', '대치동', '청담동'}
STRAT = {'압구정동', '여의도동', '목동', '신정동', '성수동1가', '성수동2가'}


def rate_at(d):
    d = pd.Timestamp(d); r = RATE_PATH[0][1]
    for day, v in RATE_PATH:
        if d >= pd.Timestamp(day):
            r = v
    return r


def tohu_at(d, sd, sgg, emd):
    d = pd.Timestamp(d)
    if sd == '서울':
        if d >= pd.Timestamp('2025-10-20'): return 1
        if sgg in GANGNAM4 and d >= pd.Timestamp('2025-03-24'): return 1
        if emd in JSDC and d < pd.Timestamp('2025-02-13'): return 1
        if emd in STRAT: return 1
        return 0
    if sgg in GG12 and d >= pd.Timestamp('2025-10-20'): return 1
    if sgg in GG_2026 and d >= pd.Timestamp('2026-07-05'): return 1
    return 0


def regulated_at(d, sd, sgg):
    d = pd.Timestamp(d)
    if sd == '서울' and sgg in GANGNAM4: return 1
    if (sd == '서울' or sgg in GG12) and d >= pd.Timestamp('2025-10-16'): return 1
    if sgg in GG_2026 and d >= pd.Timestamp('2026-07-01'): return 1
    return 0


def loan_ratio(d, sd, sgg, price):
    d = pd.Timestamp(d); reg = regulated_at(d, sd, sgg)
    ltv = (0.40 if reg else 0.70) if d >= pd.Timestamp('2025-10-16') else (0.50 if reg else 0.70)
    loan = ltv * price
    if d >= pd.Timestamp('2025-10-16'):
        loan = min(loan, 6e8 if price <= 15e8 else (4e8 if price <= 25e8 else 2e8))
    elif d >= pd.Timestamp('2025-06-28'):
        loan = min(loan, 6e8)
    return loan / price


# ---------------- features ----------------
def prep(d):
    X = pd.DataFrame(index=d.index)
    X['l_appr'] = np.log(d.r_appr_mkt); X['l_low'] = np.log(d.r_low_mkt)
    X['fails'] = d.fails.clip(upper=4); X['seoul'] = d.seoul
    X['l_area'] = np.log(d.area); X['age'] = d.age; X['l_hh'] = np.log(d.hh.clip(lower=10))
    X['py_share'] = d.py_share; X['jeonse'] = d.jeonse_ratio
    X['mom3'] = d.mom3; X['mom6'] = d.mom6; X['mom12'] = d.mom12; X['dd24'] = d.dd24
    X['lag_m'] = d.lag_m.clip(upper=60); X['heat'] = d.heat; X['l_mkt'] = np.log(d.mkt)
    X['tohu'] = d.tohu_r; X['rate'] = d.rate; X['rate_chg6'] = d.rate_chg6
    X['regulated'] = d.regulated; X['loan_ratio'] = d.loan_ratio
    # 2026-11-26: 은행채·은행 대출금리 (rates.py) — 매각일 기준
    if 'date' in d:
        import rates
        R = rates.add(pd.DataFrame({'date': d['date'].values}, index=d.index))
        for c in ('bond1', 'bond1_chg6', 'bank', 'bank_chg6'): X[c] = R[c].values
    nb = d['bidders'] if 'bidders' in d else pd.Series(np.nan, index=d.index)
    # 2026-12-03: 동네 경매 사례 (add_emd) — 같은 읍면동 최근 1년 log(낙찰가/시세) 중앙값·건수
    X['emd_y'] = d['emd_y'].values if 'emd_y' in d else np.nan
    X['emd_n'] = np.log1p(d['emd_n'].values) if 'emd_n' in d else np.nan
    X['l_bid'] = np.log(nb); X['bid1'] = (nb == 1).astype(float).where(nb.notna())
    X['bid2'] = (nb == 2).astype(float).where(nb.notna())
    return X


S0 = ['l_appr', 'l_low', 'fails', 'seoul', 'l_area']
POL = ['rate', 'rate_chg6', 'tohu', 'regulated', 'loan_ratio']
S1 = S0 + ['age', 'l_hh', 'heat'] + POL
S3 = S1 + ['jeonse', 'py_share', 'lag_m', 'l_mkt']
S4 = S3 + ['mom3', 'mom6', 'mom12', 'dd24']


def with_rate(cols, new):
    """피처 목록의 기준금리(rate, rate_chg6)를 다른 금리 열로 바꿈."""
    return [c for c in cols if c not in ('rate', 'rate_chg6')] + list(new)


# 2026-11-26 사용자 결정: 아파트 낙찰가 앙상블은 은행채(산금채 1년) 금리 사용 (백테스트 4.671% → 4.639%, dev/rate_bt.py).
# S1~S4(기준금리)는 인원·정확도 모델 등 다른 곳에서 그대로 씀.
APT_RATE = ['bond1', 'bond1_chg6']
MEMBERS = {'부스팅_감쇠': ('gb', with_rate(S4, APT_RATE), 365), '군집별회귀': ('cluster', with_rate(S1, APT_RATE), 365)}
# 2026-12-03 사용자 결정: 동네 경매 사례 피처 추가 (백테스트 4.639% → 4.623%, dev/comp_bt.py '동네(둘다)')
EMD_GB, EMD_CL = ['emd_y', 'emd_n'], ['emd_y']
MEMBERS['부스팅_감쇠'] = ('gb', MEMBERS['부스팅_감쇠'][1] + EMD_GB, 365)
MEMBERS['군집별회귀'] = ('cluster', MEMBERS['군집별회귀'][1] + EMD_CL, 365)
ENSEMBLE = ['부스팅_감쇠', '군집별회귀']
# 입찰 인원 시나리오 모델 (2026-11-02 백테스트 743건: 평균 오차 5.12% → 인원 알 때 4.07%)
BID = ['l_bid', 'bid1', 'bid2']
MEMBERS['부스팅_인원'] = ('gb', S4 + BID, 365)      # 전체 사례로 학습 (인원 없는 사례는 중앙값으로 채움)
MEMBERS['군집_인원'] = ('cluster', S1 + BID, 365)   # 인원 기록 있는 사례만 학습
BID_SCEN = [1, 2, 3, 5, 8, 13, 25]   # 2026-12-08: 13명 이상 → 13~19(13) + 20명 이상(25 = 그 구간 인원 중앙값)
# 표시용: 대표 인원 → 학습 구간(bid_group) 라벨. by_bidders['row_labels'] 로 저장 (키·값은 그대로, 2026-11-25)
BID_LABEL = {1: '1명', 2: '2명', 3: '3~4명', 5: '5~7명', 8: '8~12명', 13: '13~19명', 25: '20명 이상'}


_FIT = {}   # 학습 결과 캐시 (2026-11-05 속도 개선: 배치에서 물건마다 같은 학습을 반복하던 것)


def _fit(name, tr, T):
    kind, cols, decay = MEMBERS[name]
    key = (name, tuple(cols), id(prep), len(tr), str(tr.date.max()), str(pd.Timestamp(T)), float(tr.y.sum()))
    if key in _FIT:
        return _FIT[key]
    Xtr = prep(tr)[cols]
    med = Xtr.median(); Xtr = Xtr.fillna(med)
    sc = StandardScaler().fit(Xtr); Ztr = sc.transform(Xtr)
    y = tr.y.values
    wt = None if not decay else np.exp(-((pd.Timestamp(T) - tr.date).dt.days.values) / decay)
    if kind == 'gb':
        f = dict(kind=kind, cols=cols, med=med, model=HistGradientBoostingRegressor(
            max_iter=300, learning_rate=0.04, max_depth=3, min_samples_leaf=25, l2_regularization=2.0, random_state=0).fit(Xtr, y, sample_weight=wt))
    else:
        cc = [cols.index(c) for c in ['l_appr', 'l_low', 'seoul', 'l_area', 'age']]
        km = KMeans(n_clusters=6, n_init=10, random_state=0).fit(Ztr[:, cc])
        ctr = km.labels_
        sub = {}
        for c in range(6):
            mtr = ctr == c
            if mtr.sum() >= 40:
                sub[c] = Ridge(alpha=10.0).fit(Ztr[mtr], y[mtr], sample_weight=None if wt is None else wt[mtr])
        f = dict(kind=kind, cols=cols, med=med, sc=sc, cc=cc, km=km, ridge=Ridge(alpha=3.0).fit(Ztr, y, sample_weight=wt), sub=sub)
    if len(_FIT) > 2000:   # (2026-12-03) 64 → 2000: 기일이 30개 넘게 섞이면 4모델×기일 > 64 라 매번 비워져 물건마다 다시 학습(밤 배치 4시간 초과)
        _FIT.clear()
    _FIT[key] = f
    return f


def fit_predict(name, tr, te, T):
    f = _fit(name, tr, T)
    Xte = prep(te)[f['cols']].fillna(f['med'])
    if f['kind'] == 'gb':
        return f['model'].predict(Xte)
    Zte = f['sc'].transform(Xte)
    cte = f['km'].predict(Zte[:, f['cc']])
    p = f['ridge'].predict(Zte)
    for c, m in f['sub'].items():
        mte = cte == c
        if mte.any():
            p[mte] = 0.5 * p[mte] + 0.5 * m.predict(Zte[mte])
    return p


def load_train():
    df = pd.read_csv(os.path.join(HERE, 'auction_train.csv'))
    df['date'] = pd.to_datetime(df.date)
    df = df.sort_values('date', kind='mergesort').reset_index(drop=True)   # 같은 날짜 행 순서 고정 (2026-11-05)
    df['seoul'] = (df.sd == '서울').astype(int)
    df['y'] = np.log(df.r_sell_mkt)
    return add_emd(df, df)


def add_emd(rows, df, days=365):
    """rows 에 동네 사례 피처(emd_y, emd_n): df 중 같은 시도·시군구·읍면동, 매각일 전 days 일 안 사례의 y 중앙값·건수."""
    rows = rows.copy()
    ys, ns = [], []
    for r in rows[['date', 'sd', 'sgg', 'emd']].itertuples(index=False):
        T = pd.Timestamp(r.date)
        m = df[(df.date < T) & (df.date >= T - pd.Timedelta(days=days)) & (df.sd == r.sd) & (df.sgg == r.sgg) & (df.emd == r.emd)]
        ys.append(float(m.y.median()) if len(m) else np.nan); ns.append(len(m))
    rows['emd_y'] = ys; rows['emd_n'] = ns
    return rows


def recent_heat(df, seoul, T):
    T = pd.Timestamp(T)
    m = df[(df.date < T) & (df.date >= T - pd.Timedelta(days=120)) & (df.seoul == seoul)]
    if len(m) < 8:
        m = df[(df.seoul == seoul)].tail(30)
    return float(m.r_sell_mkt.median())


# ---------------- target row from Richgo complex page ----------------
_PAGES = {}
USE_M = os.environ.get('USE_M', '1') == '1'   # M 시세 사용 (학습 데이터 mkt 도 M, 2026-11-05)
USE_ACC = os.environ.get('USE_ACC', '1') == '1'   # 정확도 개선 앙상블 (acc_model.py, 2026-11-15)


def fetch(url):
    if url not in _PAGES:
        r = subprocess.run(['curl', '-sL', '-m', '40', '-A', 'Mozilla/5.0', url], capture_output=True, text=True).stdout
        if '__NEXT_DATA__' not in r:
            return r   # 실패한 응답은 캐시하지 않음
        if len(_PAGES) > 3000:
            _PAGES.clear()
        _PAGES[url] = r
    return _PAGES[url]


def mshift(m, k):
    y, mo = int(m[:4]), int(m[5:7]); t = y * 12 + mo - 1 - k
    return f'{t // 12:04d}-{t % 12 + 1:02d}'


def _fallback_price(dp):
    """리치고 추정시세(meme)가 빈 평형(신축 단지 등): 최근 12개월 국토부 실거래 → 매물 호가 대표값. (가격, 출처)"""
    md = dp.get('memePriceDict') or {}
    mo = md.get('MOLIT') or {}
    if mo.get('price') and mo.get('yyyymmdd'):
        try:
            if (pd.Timestamp.today() - pd.Timestamp(mo['yyyymmdd'].replace('.', '-'))).days <= 365:
                return mo['price'], 'MOLIT'
        except ValueError:
            pass
    of = md.get('OFFER') or {}
    if of.get('price') or of.get('minPrice'):
        return of.get('price') or of['minPrice'], 'OFFER'
    return None, None


def _ot_estimate(d, ot_id, area):
    """오피스텔: 이 면적의 가격이 없을 때 ① 같은 건물 다른 면적의 전용㎡당 가격(면적 가장 가까운 것) × 면적
    ② 없으면 주변 시세(같은 동 오피스텔 · 전용 ±30% · 12개월 실거래 ㎡당 중앙값) × 면적. best 튜플 형태로 반환."""
    near = None
    for p, v in (d.get('pyeongInfos') or {}).items():
        try: lo, hi = float(v['minPrivateArea']), float(v['maxPrivateArea'])
        except (TypeError, ValueError): continue
        dp = v.get('danjiPriceInfo') or {}
        pr = (dp.get('meme') or {}).get('price') or _fallback_price(dp)[0]
        if not pr or not lo: continue
        gap = abs((lo + hi) / 2 - area)
        if near is None or gap < near[0]:
            near = (gap, p, pr / ((lo + hi) / 2), v)
    if near:
        est = round(near[2] * area)
        pv = dict(near[3], danjiPriceInfo=dict(memePriceDict={}, memeSource='BLDG'), households=None)
        return (0, near[1], pv, est, None)
    bj = d.get('bjdInfo') or {}
    try:
        import nearby
        nb = nearby.nearby_ot(ot_id, bj.get('sgg'), bj.get('emd'), area)
    except Exception:
        nb = None
    if nb and nb.get('eok'):
        pv = dict(danjiPriceInfo=dict(memePriceDict={}, memeSource='NEARBY'), households=None)
        return (0, None, pv, round(nb['eok'] * 1e4), None)
    return None


ACC_S_COLS = ['s_tr12', 's_tr12f', 's_last', 's_last_age_m', 's_tr3', 's_n12', 's_neff', 's_disp', 's_q60']


OVER = {}   # 2026-12-01 사용자 요청(법원 기준): {리치고 auction_id: dict(appr, low, fails, date)} — 법원경매정보 값으로 덮어쓰기 (court_sync.py)


def apply_over(row, info, over, df):
    """법원 값(감정가·최저가·유찰·기일)으로 입력 행을 고치고 그에 딸린 비율·시점 변수를 다시 계산."""
    if not over: return row, info
    r0 = row.iloc[0]
    sd, sgg, emd = r0['sd'], r0['sgg'], r0['emd']
    if over.get('appr'): row['appr'] = float(over['appr'])
    if over.get('low'): row['low'] = float(over['low'])
    if over.get('fails') is not None: row['fails'] = int(over['fails'])
    T0 = row.date.iloc[0]; T = pd.Timestamp(over['date']) if over.get('date') else T0
    if T != T0:
        row['date'] = T
        if pd.notna(r0.get('lag_m', np.nan)): row['lag_m'] = float(r0['lag_m']) + (T - T0).days / 30.4
        row['heat'] = recent_heat(df, int(r0['seoul']), T)
        row['rate'] = rate_at(T); row['rate_chg6'] = rate_at(T) - rate_at(T - pd.DateOffset(months=6))
        row['tohu_r'] = int(bool(r0['tohu_r']) or bool(tohu_at(T, sd, sgg, emd)))
        row['regulated'] = regulated_at(T, sd, sgg)
    mkt = float(row.mkt.iloc[0])
    row['r_appr_mkt'] = row.appr / mkt; row['r_low_mkt'] = row.low / mkt
    row['loan_ratio'] = loan_ratio(T, sd, sgg, mkt)
    info.update(appr_eok=round(float(row.appr.iloc[0]) / 1e8, 3), low_eok=round(float(row.low.iloc[0]) / 1e8, 3),
                fails=int(row.fails.iloc[0]), bidding_date=str(T.date()), appr_vs_sise=round(float(row.r_appr_mkt.iloc[0]), 3), court_basis=True)
    return row, info


def target_row(danji, auction_id, df, kind='danji'):
    row, info = _target_row(danji, auction_id, df, kind)
    return apply_over(row, info, OVER.get(auction_id), df)


def _target_row(danji, auction_id, df, kind='danji'):
    raw = fetch(f'https://m.richgo.ai/realty/{kind}/' + danji)
    i = raw.find('__NEXT_DATA__'); j = raw.find('>', i); k = raw.find('</script>', j)
    d = json.loads(raw[j + 1:k])['props']['pageProps']['data']
    au = []

    def flat(x):
        if not x: return
        y = dict(x); sub = y.pop('subList', None); au.append(y)
        for s in sub or []: flat(s)
    flat(d.get('auctionInfo'))
    a = next((x for x in au if x.get('auctionId') == auction_id), None)
    if a is None:
        raise SystemExit(json.dumps({'error': f'auction {auction_id} not found on danji {danji} page',
                                     'auctions_on_page': [x.get('auctionId') for x in au]}, ensure_ascii=False))
    area = a['buildingTotalArea']
    best = None
    for p, v in (d.get('pyeongInfos') or {}).items():
        try: lo, hi = float(v['minPrivateArea']), float(v['maxPrivateArea'])
        except (TypeError, ValueError): continue
        dp = (v.get('danjiPriceInfo') or {})
        meme = (dp.get('meme') or {}).get('price')
        if not meme:
            meme, src = _fallback_price(dp)   # 2026-11-05 사용자 결정(A): 리치고 시세 없으면 12개월 내 실거래 → 호가
            if not meme: continue
            v = dict(v, danjiPriceInfo=dict(dp, memeSource=src))
        else:
            v = dict(v, danjiPriceInfo=dict(dp, memeSource=dp.get('memeSource') or 'RICHGO_SISE'))
        dist = 0 if lo - 0.5 <= area <= hi + 0.5 else abs(area - (lo + hi) / 2)
        if best is None or dist < best[0]:
            best = (dist, p, v, meme, (dp.get('jeonse') or {}).get('price'))
    if (best is None or best[0] > 3) and kind == 'officetel':
        best = _ot_estimate(d, danji, area) or best   # 2026-11-05 사용자 결정: 오피스텔은 같은 건물 다른 면적 → 주변 시세
    if best is None or best[0] > 3:
        raise SystemExit(json.dumps({'error': 'no matching pyeong price on complex page'}, ensure_ascii=False))
    tot_hh = sum((v.get('households') or 0) for v in (d.get('pyeongInfos') or {}).values()) or np.nan
    try:
        ch = {x['date'][:7]: x.get('averagePrice') for x in d['analyze']['invest']['invest']['chart']['data'] if x.get('averagePrice')}
    except (KeyError, TypeError):
        ch = {}
    if not ch:   # 시세 기록이 전혀 없는 건물(대체 시세 사용): 추세 0 으로
        ch = {pd.Timestamp.today().strftime('%Y-%m'): 1.0}
    ms = sorted(ch); last = ms[-1]

    def idx(m):
        pr = [x for x in ms if x <= m]
        return ch[pr[-1]] if pr else np.nan
    T = pd.Timestamp((a.get('biddingDate') or '')[:10]) if a.get('biddingDate') and not a['biddingDate'].startswith('9999') else pd.Timestamp.today().normalize()
    mkt = best[3] * 1e4
    bj = d.get('bjdInfo') or {}
    sd, sgg, emd = bj.get('sd'), bj.get('sgg'), bj.get('emd')
    richgo_mkt, msise = mkt, None
    if kind == 'danji' and USE_M:   # 2026-11-05 확정: 아파트 모델 시세 = M (리치고 + 국토부 실거래 가중, molit.py)
        try:
            import molit
            msise = molit.m_sise(sd, sgg, emd, ((d.get('basic') or {}).get('address') or {}).get('jibun'), area, a.get('address'), mkt)
            mkt = float(msise['mkt'])
        except Exception as e:
            msise = dict(note=f'M 시세 실패: {type(e).__name__}: {str(e)[:80]}', no_trade=None)
    kw = (a.get('keyword') or '') + ' ' + (a.get('historyKeyword') or '')
    reg = a.get('registrationDate')
    row = dict(appr=a['appraisedPrice'], low=a['lowestSellingPrice'], fails=a.get('numberOfFailures') or 0,
               area=area, mkt=mkt, sd=sd, sgg=sgg, emd=emd, seoul=int(sd == '서울'),
               age=a.get('constructYear'), hh=a.get('totalHouseholds') or tot_hh,
               py_share=(best[2].get('households') or np.nan) / tot_hh,
               jeonse_ratio=(best[4] / best[3]) if best[4] else np.nan,
               jeonse_ratio_bldg=_bldg_jeonse_ratio(d),
               mom3=ch[last] / idx(mshift(last, 3)) - 1, mom6=ch[last] / idx(mshift(last, 6)) - 1,
               mom12=ch[last] / idx(mshift(last, 12)) - 1,
               dd24=ch[last] / max(ch[m] for m in ms if m >= mshift(last, 24)) - 1,
               lag_m=((T - pd.Timestamp(reg[:10])).days / 30.4) if reg else np.nan,
               date=T)
    row['r_appr_mkt'] = row['appr'] / mkt; row['r_low_mkt'] = row['low'] / mkt
    row['heat'] = recent_heat(df, row['seoul'], T)
    row['rate'] = rate_at(T); row['rate_chg6'] = rate_at(T) - rate_at(T - pd.DateOffset(months=6))
    row['tohu_r'] = int(tohu_at(T, sd, sgg, emd) or ('토지거래허가' in kw))
    row['regulated'] = regulated_at(T, sd, sgg); row['loan_ratio'] = loan_ratio(T, sd, sgg, mkt)
    info = dict(name=d.get('name'), case=a.get('caseName'), address=a.get('address'), keyword=kw.strip(),
                pyeong=best[1], area=area, appr_eok=round(row['appr'] / 1e8, 3), low_eok=round(row['low'] / 1e8, 3),
                fails=row['fails'], bidding_date=str(T.date()), richgo_sise_eok=round(richgo_mkt / 1e8, 3),
                model_sise_eok=round(mkt / 1e8, 3), appr_vs_sise=round(row['r_appr_mkt'], 3))
    feat = (msise or {}).get('feat') or {}
    for k in ACC_S_COLS:   # 실거래 세부값 → 정확도 개선 모델 입력 (2026-11-15)
        row[k] = feat.get(k, np.nan)
    row['mkt_richgo'] = richgo_mkt; row['danji'] = danji
    if msise is not None:
        info['m_sise'] = {k: (round(v / 1e8, 3) if k in ('mkt', 'richgo', 'richgo_floor', 'trade_w') and v else v) for k, v in msise.items() if k != 'feat'}
        info['no_trade_12m'] = msise.get('no_trade')   # True = 1년 실거래 0건(메일 숨김), None = 확인 못 함
    try:
        info['sise'] = sise_detail(best[2], ch, richgo_mkt, row['low'], (best[2].get('memeOfferCount')))
    except Exception as e:
        info['sise'] = dict(error=f'{type(e).__name__}: {e}'[:150])
    return pd.DataFrame([row]), info


def sise_detail(pv, ch, mkt, low, offer_cnt=None):
    """시세 종합 (2026-11-03 사용자 요청: 리치고 추정치 하나보다 탄탄하게).
    리치고 단지 페이지의 평형별 값: 국토부 마지막 실거래 · KB 시세 · 매물 호가(최저~최고, 매물 수) · 리치고 추정시세
    + 단지 월별 시세 추세. 호가는 기록만 하고 종합에서 제외(2026-11-03). 실거래·KB는 그 시점 이후의 단지 추세만큼 보정해 오늘 값으로 맞춘다.
    종합 = 쓸 수 있는 값들의 중앙값 (실거래는 12개월, KB는 6개월 이내만). 모델 입력은 아직 리치고 추정시세 그대로(학습 기준)."""
    md = ((pv or {}).get('danjiPriceInfo') or {}).get('memePriceDict') or {}
    ms = sorted(ch); last = ms[-1] if ms else None
    today = pd.Timestamp.today().normalize()

    def adj(price, ymd):
        if not price or not ymd or not last: return None, None, None
        t = pd.Timestamp(ymd.replace('.', '-')); age = (today - t).days / 30.4
        m = t.strftime('%Y-%m'); pr = [x for x in ms if x <= m]
        f = ch[last] / ch[pr[-1]] if pr else 1.0
        return price * 1e4 * f, age, f - 1

    out, vals = {}, []
    rg = (md.get('RICHGO_SISE') or {}).get('price')
    if rg: out['richgo_eok'] = round(rg / 1e4, 2); vals.append(('리치고', rg * 1e4))
    elif mkt:   # 오피스텔 등 리치고 추정시세가 없으면 모델 시세는 호가 대표값과 같아 중복으로 넣지 않는다
        out['richgo_eok'] = round(mkt / 1e8, 2); out['richgo_source'] = ((pv or {}).get('danjiPriceInfo') or {}).get('memeSource')
        # 2026-11-03 사용자 요청: 호가는 종합에서 제외 → 호가 기반 모델 시세도 넣지 않는다
        if not (md.get('OFFER') or {}).get('price') and out.get('richgo_source') not in ('OFFER', 'MOLIT', 'BLDG', 'NEARBY'): vals.append(('리치고', mkt))
    mo = md.get('MOLIT') or {}
    p, age, tr = adj(mo.get('price'), mo.get('yyyymmdd'))
    if p:
        out['trade'] = dict(eok=round(mo['price'] / 1e4, 2), date=mo['yyyymmdd'].replace('.', '-'), months_ago=round(age, 1),
                            adj_eok=round(p / 1e8, 2), trend_since_pct=round(tr * 100, 1))
        if age <= 12: vals.append(('실거래', p))
    kb = md.get('KB') or {}
    p, age, tr = adj(kb.get('price'), kb.get('yyyymmdd'))
    if p:
        out['kb'] = dict(eok=round(kb['price'] / 1e4, 2), date=kb['yyyymmdd'].replace('.', '-'), adj_eok=round(p / 1e8, 2))
        if age <= 6: vals.append(('KB', p))
    of = md.get('OFFER') or {}
    if of.get('minPrice'):
        out['offer'] = dict(min_eok=round(of['minPrice'] / 1e4, 2), max_eok=round((of.get('maxPrice') or of['minPrice']) / 1e4, 2), count=offer_cnt)
        # 호가는 참고로만 기록, 종합 중앙값에는 넣지 않음 (2026-11-03 사용자 요청: 오피스텔에서 실거래 대비 최대 +9% 높게 잡힘)
        out['offer']['rep_eok'] = round((of.get('price') or of['minPrice']) / 1e4, 2)
    if ms:
        def idx(k):
            t = pd.Timestamp(last + '-01') - pd.DateOffset(months=k); pr = [x for x in ms if x <= t.strftime('%Y-%m')]
            return ch[pr[-1]] if pr else None
        out['trend'] = {f'{k}m_pct': (round((ch[last] / idx(k) - 1) * 100, 1) if idx(k) else None) for k in (3, 6, 12)}
    if vals:
        v = np.array([x[1] for x in vals]); est = float(np.median(v))
        out.update(est_eok=round(est / 1e8, 2), range_eok=[round(float(v.min()) / 1e8, 2), round(float(v.max()) / 1e8, 2)],
                   used=[x[0] for x in vals], spread_pct=round(float(v.max() / v.min() - 1) * 100, 1),
                   low_vs_est_pct=round(low / est * 100), richgo_vs_est_pct=round(mkt / est * 100 - 100, 1))
        flags = []
        if out['spread_pct'] > 15: flags.append('출처 간 차이 큼')
        if 'trade' not in out or out['trade']['months_ago'] > 6: flags.append('최근 6개월 실거래 없음 (거래 적음)')
        if out.get('richgo_source') not in ('OFFER', 'MOLIT', 'BLDG', 'NEARBY') and abs(out['richgo_vs_est_pct']) > 5: flags.append(f"리치고 시세가 종합보다 {out['richgo_vs_est_pct']:+.0f}%")
        out['flags'] = flags
    return out


BW = 0.012
PROB_LEVELS = [40, 45, 50, 55, 60]
# 소규모 단지 보정 (2026-10-31): 2024-07~2026-10 롤링 백테스트에서 300세대 미만은 예측이 평균 1.5% 높고,
# 모델 50% 가격 입찰 시 실제 낙찰률 59%·낙찰 시 평균 초과지불 7.0% → 예측가를 3% 낮추면 낙찰률 46%·초과지불 5.1%
SMALL_HH = 300
SMALL_ADJ = -0.03


def _logit(p):
    p = np.clip(p, 1e-3, 1 - 1e-3); return np.log(p / (1 - p))


def raw_prob(pool, g):
    """P(residual < g) with a Gaussian-kernel-smoothed residual distribution; g = log(bid/mkt) - pred."""
    from math import erf
    z = (g - np.asarray(pool)) / BW
    return float(np.mean(0.5 * (1 + np.vectorize(erf)(z / np.sqrt(2)))))


def win_prob(pool, a, b, g):
    return float(1 / (1 + np.exp(-(a * _logit(raw_prob(pool, g)) + b))))


def bid_group(n):
    return 1 if n <= 1 else 2 if n <= 2 else 3 if n <= 4 else 5 if n <= 7 else 8 if n <= 12 else 13 if n <= 19 else 25


def bidder_center(tr, te, T):
    trb = tr[tr.bidders.notna()]
    return (fit_predict('부스팅_인원', tr, te, T) + fit_predict('군집_인원', trb, te, T)) / 2


def calibrate_bidders(start='2024-07-01'):
    """인원 모델 월별 롤링 예측오차 → 인원 그룹별 잔차 풀(최근 18개월)을 auction_config.json 'bidder_resid'에 저장."""
    df = load_train(); has = df.bidders.notna()
    res = pd.Series(np.nan, index=df.index)
    for T in pd.date_range(start, df.date.max(), freq='MS'):
        te = df[(df.date >= T) & (df.date < T + pd.DateOffset(months=1)) & has]
        tr = df[df.date < T]
        if len(te) == 0 or tr.bidders.notna().sum() < 150: continue
        res[te.index] = te.y.values - bidder_center(tr, te, T)
    T0 = df.date.max()
    m = res.notna() & (df.date >= T0 - pd.DateOffset(months=18))
    g = df.bidders[m].map(bid_group)
    pools = {str(k): [round(float(x), 5) for x in res[m][g == k].values] for k in BID_SCEN}
    allp = [round(float(x), 5) for x in res[m].values]
    path = os.path.join(HERE, 'auction_config.json'); cfg = json.load(open(path, encoding='utf-8'))
    cfg['bidder_resid'] = dict(built=str(pd.Timestamp.today().date()), pools=pools, all=allp,
                               mape=round(float(np.mean(np.abs(np.exp(res.dropna()) - 1)) * 100), 2), n=int(res.notna().sum()))
    json.dump(cfg, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in pools.items()}, 'mape', cfg['bidder_resid']['mape'], 'n', cfg['bidder_resid']['n'])


_QFIT = {}   # (2026-12-03) 예상 입찰 인원 분위 모델 캐시 — 학습 자료·기일이 같으면 물건마다 같은 학습(3개)을 반복하던 것


def _bid_quant(trb, T):
    key = (len(trb), str(trb.date.max()), str(pd.Timestamp(T)), float(trb.bidders.sum()))
    if key not in _QFIT:
        X = prep(trb)[S4]; mdn = X.median()
        wt = np.exp(-((pd.Timestamp(T) - trb.date).dt.days.values) / 365); y = np.log(trb.bidders.values)
        qm = {k: HistGradientBoostingRegressor(loss='quantile', quantile=qq, max_iter=200, learning_rate=0.04, max_depth=3,
                                               min_samples_leaf=25, random_state=0).fit(X.fillna(mdn), y, sample_weight=wt)
              for k, qq in [('p25', .25), ('p50', .5), ('p75', .75)]}
        if len(_QFIT) > 500: _QFIT.clear()
        _QFIT[key] = (qm, mdn)
    return _QFIT[key]


def bidder_scenarios(df, row, T, low, mkt, adj=0.0, cfg=None, anchor_won=None):
    """입찰 인원별 낙찰확률 40~60% 입찰가 + 중앙값 + 예상 입찰 인원(25~75% 범위).
    anchor_won (2026-11-28 사용자 결정 A안): 종합 50% 가격(원). 예상 인원 정확한 값(예: 15명)의 50% 가격이 이 값이 되도록
    표 전체를 같은 비율로 이동 → 추천가와 ▶ 예상 인원 줄이 같아지고, 인원별 차이는 유지. 백테스트(dev/unify_bt 결과,
    아파트 751건): 추천가 오차 4.70% 그대로, 실제 인원을 알 때 인원표 오차 3.80→3.96%."""
    try:
        cfg = cfg or json.load(open(os.path.join(HERE, 'auction_config.json'), encoding='utf-8'))
        br = cfg.get('bidder_resid')
        tr = df[df.date < pd.Timestamp(T) + pd.Timedelta(days=1)]
        trb = tr[tr.bidders.notna()] if 'bidders' in tr else tr.iloc[:0]
        if len(trb) < 150 or not br: return None
        te = pd.concat([row] * len(BID_SCEN), ignore_index=True).assign(bidders=BID_SCEN)
        z = bidder_center(tr, te, T) + np.log(1 + adj)

        def price_at(pool, zc, q):
            lo, hi = low, mkt * 1.6
            for _ in range(60):
                mid = (lo + hi) / 2
                pr = 0.0 if mid < low else raw_prob(pool, np.log(mid / mkt) - zc)
                lo, hi = (mid, hi) if pr < q else (lo, mid)
            return max(low, hi)
        by_prob, med = {}, {}
        for n, zc in zip(BID_SCEN, z):
            pool = br['pools'].get(str(n)) or []
            if len(pool) < 30: pool = br['all']
            by_prob[f'{n}명'] = {f'{q}%': round(price_at(pool, zc, q / 100) / 1e8, 2) for q in PROB_LEVELS}
            med[f'{n}명'] = round(max(low, mkt * np.exp(zc)) / 1e8, 2)
        qm, mdn = _bid_quant(trb, T)
        xr = prep(row)[S4].fillna(mdn)
        est = {k: max(1, int(round(float(np.exp(m.predict(xr)[0]))))) for k, m in qm.items()}
        anchored = None
        if anchor_won:
            ne = est['p50']
            ze = float(bidder_center(tr, row.assign(bidders=[ne]), T)[0]) + np.log(1 + adj)
            pe = br['pools'].get(str(bid_group(ne))) or []
            if len(pe) < 30: pe = br['all']
            r = float(anchor_won) / price_at(pe, ze, 0.5)
            by_prob = {n: {q: round(max(low, x * 1e8 * r) / 1e8, 2) for q, x in row_.items()} for n, row_ in by_prob.items()}
            med = {n: round(max(low, x * 1e8 * r) / 1e8, 2) for n, x in med.items()}
            # ▶ 줄(예상 인원이 속한 구간)은 대표 인원(5명 등) 대신 예상 인원 그대로(7명 등)로 계산 → 50% = 추천가
            gk = f'{bid_group(ne)}명'
            by_prob[gk] = {f'{q}%': round(max(low, price_at(pe, ze, q / 100) * r) / 1e8, 2) for q in PROB_LEVELS}
            med[gk] = round(max(low, mkt * np.exp(ze) * r) / 1e8, 2)
            anchored = dict(ratio=round(r, 4), n=ne)
        return dict(bid_by_prob_eok=by_prob, price_eok=med, anchored=anchored,
                    row_labels={f'{n}명': BID_LABEL[n] for n in BID_SCEN},
                    expected_bidders=est['p50'], expected_range=[est['p25'], max(est['p50'], est['p75'])],
                    model_error_note=f"인원을 알 때 평균 오차 약 {br['mape']}%",
                    note='N명이 입찰한다고 가정할 때 낙찰확률별 입찰가. 인원은 당일에야 알 수 있어 예상 인원은 참고용')
    except Exception as e:
        return dict(error=str(e)[:200])


def _fail_info(kind, row):
    """이번 회차 유찰 확률 (fail_model.py). 실패해도 예측 전체는 계속."""
    try:
        import fail_model as fm
        return fm.fail_info(kind, row)
    except Exception as e:
        return dict(error=f'{type(e).__name__}: {e}'[:200])


def _bldg_jeonse_ratio(d):
    """같은 건물(단지) 다른 평형들의 전세가율 중앙값 — 해당 평형에 전세 시세가 없을 때 월세 추정용 (2026-11-03)."""
    rs = []
    for v in (d.get('pyeongInfos') or {}).values():
        dp = v.get('danjiPriceInfo') or {}
        m, j = (dp.get('meme') or {}).get('price'), (dp.get('jeonse') or {}).get('price')
        if m and j: rs.append(j / m)
    return float(np.median(rs)) if rs else np.nan


def nodanji_row(pg, df, area=None):
    """리치고 단지 페이지가 없는 아파트 (2026-11-30 사용자 요청): 경매 상세(pg) + 국토부 실거래(molit.trade_only)로 입력 행.
    세대수·평형 비중·전세가율은 없음(NaN → 모델이 학습 중앙값으로 채움), 시세 추세는 리치고 단지 차트 대신 시군구 국토부 ㎡당 지수.
    실거래가 없으면 SystemExit (예측 안 함)."""
    import molit
    sd, sgg, emd = pg.get('sd'), pg.get('sgg'), pg.get('emd')
    addr = pg.get('address') or ''
    jm = re.search(re.escape(emd or '#') + r'\s+(산?\d+(?:-\d+)?)', addr)
    area = float(pg.get('buildingTotalArea') or area or 0)   # 상세에 면적이 비면 목록 면적 (2026-11-30)
    T = pd.Timestamp((pg.get('biddingDate') or '')[:10]) if pg.get('biddingDate') and not pg['biddingDate'].startswith('9999') else pd.Timestamp.today().normalize()
    pm = re.search(r'\(([^)]*)\)\s*$', addr)   # 도로명 주소: '(개포동,은마아파트)'
    nm = next((x.strip() for x in (pm.group(1).split(',') if pm else []) if x.strip() and not re.fullmatch(r'\S+[동가리로길]', x.strip())), '')
    if not nm and jm:
        nm = re.sub(r'\s+(제?\d+동|제?\d+층|\d+,\d+층).*$', '', addr.split(jm.group(1), 1)[-1].strip()).strip()
    try:   # 카카오 주소 검색: 건물 이름·지번 (도로명 주소 → 지번, 2026-11-30)
        import kakao_addr
        kk = kakao_addr.lookup(addr) or {}
    except Exception:
        kk = {}
    jb = jm.group(1) if jm else kk.get('jibun')
    if not jm and kk.get('emd'): emd = kk['emd']
    nm = nm or kk.get('name') or ''
    # 2026-12-01 사용자 요청: 감정가만 말고 상관 높은 근거(같은 면적 실거래·같은 건물 다른 평형·같은 동 비슷한 단지)를 섞음 (molit.alt_sise)
    cy = pg.get('constructYear')   # 리치고: 준공 후 햇수
    by0 = (T.year - int(cy)) if cy not in (None, '') and str(cy).isdigit() and int(cy) < 80 else None
    reg_d = (pg.get('registrationDate') or '')[:10] or None   # 감정 시점 ≈ 경매 개시
    ts = None
    for nm_try in [nm] + ([kk['name']] if kk.get('name') and kk['name'] != nm else []):
        ts = molit.alt_sise(sd, sgg, emd, jb, nm_try, area, by0, pg.get('appraisedPrice'), reg_d, addr)
        if ts and ts.get('n_same'): break
    if not ts:
        raise SystemExit(json.dumps({'error': '리치고 단지 없음 · 국토부 실거래·감정가 없음'}, ensure_ascii=False))
    ts.setdefault('n12', ts.get('n_same', 0))
    mkt = ts['mkt']; tr = ts['trend']; reg = pg.get('registrationDate')
    row = dict(appr=pg['appraisedPrice'], low=pg['lowestSellingPrice'], fails=pg.get('numberOfFailures') or 0,
               area=area or np.nan, mkt=mkt, sd=sd, sgg=sgg, emd=emd, seoul=int(sd == '서울'), age=pg.get('constructYear'),
               hh=np.nan, py_share=np.nan, jeonse_ratio=np.nan, jeonse_ratio_bldg=np.nan,
               mom3=tr['mom3'], mom6=tr['mom6'], mom12=tr['mom12'], dd24=tr['dd24'],
               lag_m=((T - pd.Timestamp(reg[:10])).days / 30.4) if reg else np.nan, date=T)
    row['r_appr_mkt'] = row['appr'] / mkt; row['r_low_mkt'] = row['low'] / mkt
    row['heat'] = recent_heat(df, row['seoul'], T)
    row['rate'] = rate_at(T); row['rate_chg6'] = rate_at(T) - rate_at(T - pd.DateOffset(months=6))
    row['tohu_r'] = int(tohu_at(T, sd, sgg, emd)); row['regulated'] = regulated_at(T, sd, sgg); row['loan_ratio'] = loan_ratio(T, sd, sgg, mkt)
    for k in ACC_S_COLS:
        row[k] = (ts.get('feat') or {}).get(k, np.nan)
    row['mkt_richgo'] = np.nan; row['danji'] = None
    info = dict(name=kk.get('name') or nm or None, case=pg.get('caseName'), address=addr, keyword='', pyeong=None, area=area or None,
                appr_eok=round(row['appr'] / 1e8, 3), low_eok=round(row['low'] / 1e8, 3), fails=row['fails'], bidding_date=str(T.date()),
                richgo_sise_eok=None, model_sise_eok=round(mkt / 1e8, 3), appr_vs_sise=round(row['r_appr_mkt'], 3),
                nodanji=dict(basis=ts['basis'], n12=ts['n12'], neff=ts['neff'], disp=ts['disp'], floor_bin=ts['floor_bin'],
                             last_trade=ts['last_trade'], note=ts.get('note'), appr_based=bool(ts.get('rough')), appr_factor=ts.get('appr_factor'),
                             comp=ts.get('comp'), appr_sise_eok=ts.get('appr_sise')),
                m_sise=dict(mkt=round(mkt / 1e8, 3), trade_w=round(mkt / 1e8, 3), n12=ts['n12'], neff=ts['neff'], w=1.0,
                            no_trade=False, last_trade=ts['last_trade'], note='리치고 단지 없음 → ' + ts['basis']),
                no_trade_12m=False)
    return apply_over(pd.DataFrame([row]), info, OVER.get(pg.get('auctionId')), df)


def predict_dict(danji, auction_id, df=None, cfg=None, prebuilt=None):
    cfg = cfg or json.load(open(os.path.join(HERE, 'auction_config.json'), encoding='utf-8'))
    df = load_train() if df is None else df
    row, info = prebuilt if prebuilt is not None else target_row(danji, auction_id, df)   # prebuilt = nodanji_row (2026-11-30)
    T = row.date.iloc[0]
    row = add_emd(row, df)
    c_raw = float(np.mean([fit_predict(m, df, row, T)[0] for m in ENSEMBLE]))
    c_ens = c_raw
    g = f"{row.sd.iloc[0]} {row.sgg.iloc[0] or ''}"
    sgg_adj = float((cfg.get('sgg_adj') or {}).get(g, 0.0))   # 구별 치우침 보정 (calibrate 에서 계산)
    c_raw += sgg_adj
    # 감정 후 시세 상승형 (감정가 < 시세 85% & 1년 +8%↑): 감정가·최저가 대신 '시세 × 최근 120일 낙찰가율'로 예측 (2026-11-05 사용자 제안,
    # 백테스트 상승형 40건 오차 8.54→7.48%, 치우침 +3.8→+0.7%, 전체 4.71→4.67%)
    gap_shift = 0.0
    if float(row.r_appr_mkt.iloc[0]) < 0.85 and float(row.mom12.fillna(0).iloc[0]) > 0.08 and float(row.heat.iloc[0]) > 0:
        gap_shift = float(np.log(row.heat.iloc[0])) - c_raw
        c_raw += gap_shift
    mkt, low = float(row.mkt.iloc[0]), float(row.low.iloc[0])
    pool, a, b = cfg['resid_pool'], cfg['calib_a'], cfg['calib_b']
    hh = row.hh.iloc[0]
    small = bool(pd.notna(hh) and hh < SMALL_HH)
    c = c_raw + (np.log(1 + SMALL_ADJ) if small else 0.0)
    # 정확도 개선 앙상블 (2026-11-15, acc_model.py): 위 운영 예측 + 추가 피처 모델 8개 평균, 최저가 +1% 바닥, '3% 안 확률'·정밀 표시.
    # 확률표는 새 중심의 최근 12개월 오차 분포(정밀 물건은 정밀 그룹 분포) — 백테스트에서 보정 없이 맞아서 a=1, b=0
    acc, acc_err, rinfo = None, None, None
    if USE_ACC:
        try:   # 기일 이력: 오래된 유찰·매각 취소 → 유찰 상한 끔 (2026-12-09, 센트라스). 상세 페이지는 batch_predict 캐시 재사용
            import acc_model, batch_predict as _bp
            if auction_id and int(row.fails.iloc[0] or 0) >= 1:
                rinfo = acc_model.round_info((_bp.auction_detail(auction_id) or {}).get('historyList'), T.date())
        except Exception:
            rinfo = None
        try:
            import acc_model
            acc = acc_model.predict(df, row, c, cap_off=bool(rinfo and rinfo['stale']))
        except Exception as e:
            acc_err = f'{type(e).__name__}: {str(e)[:120]}'
    if acc:
        shift = acc['c_new'] - c
        c += shift; c_raw += shift
        pool, a, b = acc['pool'], 1.0, 0.0

    def wp(bid, cc=None):
        return 0.0 if bid < low else win_prob(pool, a, b, np.log(bid / mkt) - (c if cc is None else cc))

    def price_at(q, cc=None):  # bisection on bid (원), 1만원 precision
        lo, hi = low, mkt * 1.5
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if wp(mid, cc) < q else (lo, mid)
        return max(low, hi)
    prices = {f'{q}%': int(round(price_at(q / 100) / 1e4)) for q in PROB_LEVELS}
    prices_raw = {f'{q}%': int(round(price_at(q / 100, c_raw) / 1e4)) for q in PROB_LEVELS} if small else prices
    p25, p75 = price_at(0.25), price_at(0.75)
    grid = np.arange(np.ceil(max(low, p25) / 5e6) * 5e6, p75 + 1, 5e6)
    table = [dict(bid_manwon=int(g / 1e4), bid_eok=round(g / 1e8, 2), prob=int(round(wp(g) * 100))) for g in grid]
    warn = []
    if any(w in info['keyword'] for w in ['지분', '대항력', '유치권', '법정지상권', '선순위', '재매각', '별도등기', '대지권미등기']):
        warn.append('권리위험 키워드 — 학습 대상(일반 물건)과 달라 예측 신뢰 낮음')
    if info['appr_vs_sise'] < 0.6:
        warn.append('감정가가 시세의 60% 미만 — 지분경매 의심, 예측 부적합')
    notes = []
    if rinfo and rinfo['stale']:
        why = (f"직전 유찰({rinfo['last_fail']})이 {rinfo['gap_days'] // 30}개월 전" if rinfo['gap_days'] > acc_model.STALE_D else '')
        if rinfo['sold_after']:
            why += (' · ' if why else '') + f"그 뒤 {', '.join(rinfo['sold_after'])} 매각" + (' → ' + ', '.join(x.split(' ', 1)[1] for x in rinfo['cancel']) if rinfo['cancel'] else '')
        notes.append(f'⏳ 오래된 유찰·매각 취소 이력 — {why}. 최저가가 지금 시세보다 낮게 굳어 있어 유찰 상한을 끄고 예측')
    if small:
        notes.append(f'소규모 단지({int(hh)}세대) — 모델 가격 {SMALL_ADJ * 100:.0f}% 보정 적용. '
                     f'시세가 높게 잡히기 쉬우니 최근 실거래가·과거 낙찰가로 한 번 더 확인')
    bidders = bidder_scenarios(df, row, T, low, mkt, float(np.exp(c - c_ens)) - 1, cfg,
                               anchor_won=prices['50%'] * 1e4)   # 운영 보정 + 새 앙상블 이동분, ▶ 예상 인원 줄 = 추천가 (2026-11-28)
    _jr = row.jeonse_ratio.iloc[0]
    if _jr != _jr and 'jeonse_ratio_bldg' in row: _jr = row.jeonse_ratio_bldg.iloc[0]
    out = dict(info, model='앙상블(부스팅+군집별회귀)',
               jeonse_ratio=None if _jr != _jr else round(float(_jr), 3),
               sgg_adj_pct=round((np.exp(sgg_adj) - 1) * 100, 1),
               by_bidders=bidders, gap_rule=(round(gap_shift * 100, 1) if gap_shift else None),
               fail=_fail_info('apt', row),
               households=None if pd.isna(hh) else int(hh),
               small_danji_adj=dict(applied=small, adj_pct=SMALL_ADJ * 100 if small else 0.0,
                                    bid_by_prob_manwon_raw=prices_raw),
               bid_by_prob_manwon=prices,
               bid_by_prob_eok={k: round(v / 1e4, 2) for k, v in prices.items()},
               prob_by_bid_5m=table,
               p50_ensemble_manwon=prices['50%'], p50_ensemble_eok=round(prices['50%'] / 1e4, 2),
               model_error_note=f"평균 오차 약 {cfg['mape_recent']}% (최근 12개월 롤링), 확률 보정 오차 약 ±5%p",
               warnings=warn, notes=notes, round_info=rinfo)
    if acc:
        ac = acc_model._RUN.get('cfg') or {}
        out.update(model='앙상블(운영+랜덤포레스트·LightGBM 8개)', within3_pct=int(round(acc['within3'] * 100)), precise=acc['precise'],
                   acc=dict(shift_pct=round((np.exp(shift) - 1) * 100, 2), floor_applied=acc['floor_applied'], members=acc['members'],
                            within3_th=acc['within3_th']),
                   model_error_note=f"평균 오차 약 {ac.get('mape_recent12')}% (최근 12개월 롤링)"
                                    + (f", 정밀 물건 약 {ac.get('mape_precise')}%" if acc['precise'] else ''))
    elif acc_err:
        out['acc_error'] = acc_err
    return out


def predict(danji, auction_id):
    print(json.dumps(predict_dict(danji, auction_id), ensure_ascii=False))


SGG_K, SGG_W = 15, 12   # 구별 보정: 축소 강도, 최근 개월 수


def calibrate(start='2024-01-01'):
    df = load_train()
    df['m0'] = df.date.dt.to_period('M').dt.to_timestamp()
    res = pd.Series(np.nan, index=df.index)
    for T in pd.date_range(start, df.date.max(), freq='MS'):
        tr, te = df[df.date < T], df[(df.date >= T) & (df.date < T + pd.DateOffset(months=1))]
        if len(te) == 0: continue
        res[te.index] = te.y.values - np.mean([fit_predict(m, tr, te, T) for m in ENSEMBLE], axis=0)
    # 구별 치우침 사후 보정 (2026-11-03 백테스트: 평균 오차 5.09% → 5.01%, 관심 10개 구 치우침 +1.8% → +1.0%)
    df['g'] = df.sd + ' ' + df.sgg.fillna('')
    raw = res.copy()
    for T in df.m0[res.notna()].unique():
        h = df[(df.m0 < T) & (df.m0 >= T - pd.DateOffset(months=SGG_W)) & raw.notna()]
        if len(h) < 100: continue
        st = raw[h.index].groupby(h.g).agg(['mean', 'size'])
        adj = st['mean'] * st['size'] / (st['size'] + SGG_K)
        t = (df.m0 == T) & raw.notna()
        res[t] = raw[t] - df.g[t].map(adj).fillna(0).values
    T1 = df.m0.max() + pd.DateOffset(months=1)
    h = df[(df.m0 >= T1 - pd.DateOffset(months=SGG_W)) & raw.notna()]
    st = raw[h.index].groupby(h.g).agg(['mean', 'size'])
    sgg_adj = {g: round(float(m * n / (n + SGG_K)), 5) for g, (m, n) in st.iterrows()}
    # calibration pairs: each 1회 유찰 case, prior-12-month pool, offsets -15%..+15%
    offs = np.linspace(-.15, .15, 31); X, H = [], []
    for i in df.index[(df.date >= pd.Timestamp(start) + pd.DateOffset(months=12)) & (df.fails == 1) & res.notna()]:
        T = df.m0[i]; pool = res[(df.date < T) & (df.date >= T - pd.DateOffset(months=12)) & res.notna()].values
        if len(pool) < 50: continue
        for g in offs:
            X.append(_logit(raw_prob(pool, g))); H.append(float(res[i] < g))
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(C=1e6).fit(np.array(X).reshape(-1, 1), H)
    T0 = df.m0.max() + pd.DateOffset(months=1)
    pool = res[(df.date >= T0 - pd.DateOffset(months=12)) & res.notna()]
    cfg = dict(built=str(pd.Timestamp.today().date()), model='앙상블(부스팅+군집별회귀)', n_train=int(len(df)),
               bw=BW, calib_a=round(float(lr.coef_[0][0]), 5), calib_b=round(float(lr.intercept_[0]), 5),
               n_calib_pairs=len(H), mape_recent=round(float(np.mean(np.abs(np.exp(pool) - 1))) * 100, 2),
               resid_pool=[round(float(x), 5) for x in pool.values], sgg_adj=sgg_adj)
    try: cfg['bidder_resid'] = json.load(open(os.path.join(HERE, 'auction_config.json'), encoding='utf-8')).get('bidder_resid')
    except Exception: pass
    json.dump(cfg, open(os.path.join(HERE, 'auction_config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in cfg.items() if k not in ('resid_pool', 'bidder_resid')} | {'n_pool': len(cfg['resid_pool'])}, ensure_ascii=False))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['predict', 'calibrate', 'calibrate_bidders'])
    ap.add_argument('--danji'); ap.add_argument('--auction')
    a = ap.parse_args()
    if a.cmd == 'calibrate': calibrate()
    elif a.cmd == 'calibrate_bidders': calibrate_bidders()
    else: predict(a.danji, a.auction)

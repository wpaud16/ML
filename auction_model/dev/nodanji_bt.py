"""(2026-12-01 사용자 요청) 리치고 단지·같은 평형 실거래가 없는 아파트의 '대체 시세' 방법 비교.
학습 사례(낙찰 1,477건) 하나하나를 '단지 정보가 없다'고 가정하고 국토부 실거래(dev/molit/apt.csv.gz, 매각 30일 전까지)로 시세를 만들어
실제 모델 시세(mkt, 리치고+국토부 M)와 얼마나 가까운지 비교. 1단계: 시세 정확도. 2단계(--model): 그 시세로 모델 예측 → 실제 낙찰가 오차.

방법
 A 감정가: 감정가 × 시군구 ㎡당 지수(지금 ÷ 감정 무렵) [지금 운영 '대략 예측']
 B1 같은 건물·같은 면적(±1㎡) 3년 안 (최근 가중) [지금 운영 '국토부 예측' ①③]
 B2 같은 건물 ±20% 면적 ㎡당 × 면적 [운영 ②]
 C 같은 건물 모든 평형 — 면적 차이 보정(㎡당 가격 ∝ 면적^b, b 는 2024-07 이전 거래로 추정)
 D 같은 동 비슷한 단지 — 준공 ±5년, 면적 ±25%, 12개월(부족하면 36개월), 단지별 중앙값의 중앙값
 D0 같은 동 모든 단지 (준공 무관)
 E 같은 구 비슷한 단지 — 준공 ±3년, 면적 ±15%
결과: dev/nodanji_bt_S.csv (사례별 값), 화면에 방법별 정확도."""
import os, sys, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import auction_predictor as ap

df = ap.load_train()
m = pd.read_csv(os.path.join(HERE, 'molit', 'apt.csv.gz'), dtype=str)
m = m[(m.cdealType.fillna('') == '') & (m.dealingGbn.fillna('') != '직거래')].copy()
m['price'] = m.dealAmount.str.replace(',', '').astype(float) * 1e4
m['area'] = m.excluUseAr.astype(float); m['by'] = pd.to_numeric(m.buildYear, errors='coerce')
m['d'] = pd.to_datetime(m.dealYear + '-' + m.dealMonth.str.zfill(2) + '-' + m.dealDay.str.zfill(2), errors='coerce')
m = m.dropna(subset=['d', 'price', 'area']); m = m[m.area > 10]
m['ppa'] = m.price / m.area; m['ym'] = m.d.dt.to_period('M'); m['jb'] = m.jibun.astype(str).str.strip()
ix = m.groupby(['sgg', 'ym']).ppa.median().unstack(0).sort_index()
ix = ix.reindex(pd.period_range(ix.index.min(), ix.index.max(), freq='M')).interpolate(limit_direction='both').rolling(3, min_periods=1).median()


def idx(sgg, p):
    s = ix.get(sgg)
    if s is None: return np.nan
    p = min(max(p, s.index[0]), s.index[-1]); return float(s.loc[p])


# 면적 탄력성 b: 같은 단지·같은 달 안에서 log ㎡당 = 상수 + b·log 면적 (2024-07 이전)
e = m[m.d < '2024-07-01'].copy(); e['la'] = np.log(e.area); e['lp'] = np.log(e.ppa)
gk = [e.aptSeq, e.ym]
e = e[e.groupby(gk).la.transform('std') > 0.05]
x = e.la - e.groupby(gk).la.transform('mean'); y = e.lp - e.groupby(gk).lp.transform('mean')
B = float((x * y).sum() / (x * x).sum()); print(f'면적 탄력성 b = {B:.3f} (㎡당 가격 ∝ 면적^b), 표본 {len(e)}', flush=True)

G = {k: g for k, g in m.groupby(['sgg', 'umdNm'])}
GS = {k: g for k, g in m.groupby('sgg')}
INFO = json.load(open(os.path.join(HERE, 'probe', 'danji_info.json'), encoding='utf-8'))


def jibun_of(danji):
    a = (((INFO.get(danji) or {}).get('basic') or {}).get('address') or {}).get('jibun') or ''
    return a.split()[-1] if a else None


def at_area(t, A, I, sgg):
    """거래들을 대상 면적 A·오늘 값으로: 가격 × 지수비 × (A/면적)^(1+b)."""
    f = np.array([I / idx(sgg, p) for p in t.ym])
    return t.price.values * f * (A / t.area.values) ** (1 + B)


def wmean(v, d, T, hl):
    w = 0.5 ** (((T - d).dt.days.values / 30.4) / hl); return float(np.sum(w * v) / w.sum())


def nb(c, A, I, sgg, T, min_n=3):
    """이웃 단지들: 12개월(부족하면 36개월) → 단지별 중앙값의 중앙값."""
    for mo in (12, 36):
        t = c[c.d >= T - pd.DateOffset(months=mo)]
        if len(t) >= min_n:
            t = t.assign(v=at_area(t, A, I, sgg))
            per = t.groupby('aptSeq').v.median()
            return float(per.median()), len(per), len(t)
    return np.nan, 0, 0


rows = []
for i, r in df.iterrows():
    T = r.date - pd.Timedelta(days=30); Tp = T.to_period('M'); I = idx(r.sgg, Tp); A = r.area
    out = dict(i=i, mkt=r.mkt, sell=r.sell)
    # A 감정가 (감정 무렵 = 매각일 − lag_m 개월)
    if pd.notna(r.lag_m):
        p0 = (r.date - pd.DateOffset(months=int(round(r.lag_m)))).to_period('M')
        out['A'] = r.appr * float(np.clip(I / idx(r.sgg, p0), 0.7, 1.4))
    else:
        out['A'] = r.appr
    g = G.get((r.sgg, r.emd))
    if g is None:
        ks = [k for k in G if k[0] == r.sgg and r.emd in str(k[1]).split()]
        g = pd.concat([G[k] for k in ks]) if ks else None
    if g is not None:
        g = g[(g.d <= T) & (g.d >= T - pd.DateOffset(months=36))]
        jb = jibun_of(r.danji)
        own = g[g.jb == jb] if jb else g.iloc[:0]
        seqs = set(own.aptSeq)
        if len(own):
            ex = own[(own.area - A).abs() <= 1.0]
            if len(ex):
                hl = 3 if ex.d.max() >= T - pd.DateOffset(months=12) else 12
                out['B1'] = wmean(at_area(ex, A, I, r.sgg), ex.d, T, hl); out['B1_n'] = len(ex)
            nr = own[((own.area - A).abs() / A) <= 0.2]
            if len(nr): out['B2'] = float(np.median(nr.ppa.values * np.array([I / idx(r.sgg, p) for p in nr.ym]) * A))
            out['C'] = float(np.median(at_area(own, A, I, r.sgg))); out['C_n'] = len(own)
            oth = own[(own.area - A).abs() > 1.0]   # 같은 건물 '다른 평형'만 (같은 평형이 없는 상황)
            if len(oth): out['C_oth'] = float(np.median(at_area(oth, A, I, r.sgg))); out['C_oth_n'] = len(oth)
            o2 = oth[(oth.area / A).between(0.6, 1 / 0.6)]   # 면적 차이 너무 큰 평형 제외 + 2건 이상만 (2026-12-01 보완)
            if len(o2) >= 2: out['C2'] = float(np.median(at_area(o2, A, I, r.sgg))); out['C2_n'] = len(o2)
        by0 = r.date.year - r.age if pd.notna(r.age) else np.nan
        o = g[~g.aptSeq.isin(seqs)]
        c = o[((o.area - A).abs() / A <= 0.25) & ((o.by - by0).abs() <= 5)] if pd.notna(by0) else o.iloc[:0]
        out['D'], out['D_k'], out['D_n'] = nb(c, A, I, r.sgg, T)
        c0 = o[(o.area - A).abs() / A <= 0.25]
        out['D0'], out['D0_k'], _ = nb(c0, A, I, r.sgg, T)
    s = GS.get(r.sgg)
    if s is not None and pd.notna(r.age):
        by0 = r.date.year - r.age
        s = s[(s.d <= T) & (s.d >= T - pd.DateOffset(months=36))]
        if g is not None: s = s[~s.aptSeq.isin(set(g.aptSeq[g.jb == (jibun_of(r.danji) or '#')]))]
        c = s[((s.area - A).abs() / A <= 0.15) & ((s.by - by0).abs() <= 3)]
        out['E'], out['E_k'], _ = nb(c, A, I, r.sgg, T, min_n=5)
    rows.append(out)
S = pd.DataFrame(rows).set_index('i')
S.to_csv(os.path.join(HERE, 'nodanji_bt_S.csv'))


def rep(name, est, mask=None):
    v = est / S.mkt - 1
    if mask is not None: v = v[mask]
    v = v.dropna()
    return dict(방법=name, 건수=len(v), 덮는비율=round(len(v) / len(S) * 100, 1), 중앙오차=round(v.abs().median() * 100, 1),
                평균오차=round(v.abs().mean() * 100, 1), 치우침=round(v.median() * 100, 1), 오차10안=round((v.abs() <= .10).mean() * 100, 1))


R = [rep('A 감정가(지금 대략 예측)', S.A), rep('B1 같은 건물 같은 면적', S.get('B1')), rep('B2 같은 건물 ±20%', S.get('B2')),
     rep('C 같은 건물 모든 평형', S.get('C')), rep('C′ 같은 건물 다른 평형만', S.get('C_oth')),
     rep('D 같은 동 비슷한 단지', S.D), rep('D0 같은 동 모든 단지', S.D0), rep('E 같은 구 비슷한 단지', S.get('E'))]
# 같은 사례끼리 비교 (D 가 있는 사례에서 A vs D vs 섞기)
md = S.D.notna()
R += [rep('— D 있는 사례: A', S.A, md), rep('— D 있는 사례: D', S.D, md),
      rep('— D 있는 사례: √(A·D)', np.sqrt(S.A * S.D), md), rep('— D 있는 사례: 0.3A+0.7D', 0.3 * S.A + 0.7 * S.D, md)]
mc = S.get('C_oth', pd.Series(np.nan, index=S.index)).notna()
R += [rep('— C′ 있는 사례: A', S.A, mc), rep('— C′ 있는 사례: C′', S.C_oth, mc), rep('— C′ 있는 사례: D', S.D, mc & md)]
print(pd.DataFrame(R).to_string(index=False))

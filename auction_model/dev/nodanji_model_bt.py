"""(2026-12-01) 2단계: 대체 시세를 실제 모델에 넣었을 때 낙찰가 오차. 학습은 원래 자료, 검증 사례만 '단지 정보 없음'으로 바꿈
(세대수·평형 비중·전세가율 = NaN, 시세 = 각 방법). 2025-01~ 사례로 평가 (섞기 가중치는 그 전 자료로 정함 → nodanji_mix.py).
V0 원래(모든 정보) · V1 단지 정보만 없음(시세는 정답) · V2 감정가(지금 '대략 예측') · V3 제안(다른 평형·동네·감정 섞기) · V4 같은 건물 같은 면적(지금 '국토부 예측')"""
import os, sys, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import auction_predictor as ap
df = ap.load_train()
S = pd.read_csv(os.path.join(HERE, 'nodanji_bt_S.csv'), index_col=0).reindex(df.index)

# 섞기 가중치 (nodanji_mix.py, 2025-01 이전 자료)
W1 = dict(C2=0.705, D=0.078, c=-0.047)   # 다른 평형 + 동네 + 감정
W1b = dict(C2=0.757, c=-0.062)          # 다른 평형 + 감정
W2 = dict(D=0.287, c=-0.083)               # 동네 + 감정
W3 = dict(c=-0.129)                        # 감정만 (치우침 보정)


def mix(w):
    la = np.log(S.A); z = w['c'] + sum(v * (np.log(S[k]) - la) for k, v in w.items() if k != 'c')
    return np.exp(la + z)


P = mix(W1).where(S.C2.notna() & S.D.notna())
P = P.fillna(mix(W1b).where(S.C2.notna())).fillna(mix(W2).where(S.D.notna())).fillna(S.A)
def blend_b1(b1, n, p):   # 같은 면적 실거래 건수별 비중 (nodanji 결정 2026-12-01: 1~3건 0.1, 4~9건 0.8, 10건 이상 1)
    a = np.where(n >= 10, 1.0, np.where(n >= 4, 0.8, 0.1))
    return pd.Series(np.where(b1.notna(), np.exp(a * np.log(b1.fillna(1)) + (1 - a) * np.log(p)), p), index=p.index)


CUR = S.B1.fillna(S.B2).fillna(S.A)                       # 지금 운영: 같은 면적 → ±20% → 감정가
NEW = blend_b1(S.B1, S.B1_n.fillna(0), P)                 # 제안 전체
if os.environ.get('FINAL'):
    SISE = {'V0 원래(모든 정보)': None, 'C 지금 운영 (단지 없음 전체)': CUR, 'N 제안 (단지 없음 전체)': NEW}
else:
  SISE = {'V0 원래(모든 정보)': None, 'V1 단지 정보만 없음(시세 정답)': df.mkt, 'V2 감정가 (지금 대략 예측)': S.A,
          'V3 제안: 다른 평형·동네·감정 섞기': P, 'V3b 감정가 치우침만 보정': mix(W3),
          'V4 같은 건물 같은 면적 (지금 국토부 예측)': S.B1}
NOD = ['hh', 'py_share', 'jeonse_ratio', 'jeonse_ratio_bldg']


def te_frame(te, mkt):
    t = te.copy()
    if mkt is None: return t
    t['mkt'] = mkt.loc[t.index].values
    for c in NOD:
        if c in t: t[c] = np.nan
    t['r_appr_mkt'] = t.appr / t.mkt; t['r_low_mkt'] = t.low / t.mkt
    t['loan_ratio'] = [ap.loan_ratio(a, s, g, x) for a, s, g, x in zip(t.date, t.sd, t.sgg, t.mkt)]
    return t


rows = []
for name, mk in SISE.items():
    ap._FIT.clear(); E, idxs = [], []
    for T in pd.date_range('2025-01-01', df.date.max(), freq='MS'):
        tr, te = df[df.date < T], df[(df.date >= T) & (df.date < T + pd.DateOffset(months=1))]
        if mk is not None: te = te[mk.loc[te.index].notna()]
        if not len(te): continue
        t = te_frame(te, mk)
        p = np.mean([ap.fit_predict(m, tr, t, T) for m in ap.ENSEMBLE], axis=0)
        E.append(t.sell.values / (np.exp(p) * t.mkt.values) - 1); idxs.append(t.index)
    e = np.concatenate(E); ix = np.concatenate([np.asarray(i) for i in idxs])
    rows.append(dict(방법=name, 건수=len(e), 평균오차=round(np.abs(e).mean() * 100, 2), 중앙오차=round(np.median(np.abs(e)) * 100, 2),
                     치우침=round(np.median(e) * 100, 2), within5=round((np.abs(e) <= .05).mean() * 100, 1), within10=round((np.abs(e) <= .10).mean() * 100, 1)))
    print(rows[-1], flush=True)
    pd.Series(e, index=ix).to_csv(os.path.join(HERE, f'nodanji_model_bt_{name.split()[0]}.csv'))
print(pd.DataFrame(rows).to_string(index=False))

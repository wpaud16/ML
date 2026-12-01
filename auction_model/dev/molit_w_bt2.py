"""(2026-12-01) 국토부 실거래 비중 높이기·낮추기 백테스트 — 학습 데이터 자체 칸으로 (dev/sise_bt_S.csv 는 11-06 기준이라 11-24 재구축된 학습 데이터와 행이 안 맞음 → molit_w_bt.py 결과 무효).
현재 M: mkt = w·실거래 + (1−w)·리치고 (w = m_w). 실거래 값 = (mkt − (1−w)·리치고)/w 로 되살림 (층 보정 프리미엄은 리치고 쪽 1로 근사).
변형: 새 w' = min(w × 배율, 상한). 배율 0 = 리치고만, 1 = 현재. 지표: 2024-07~ 월별 시간 순 검증, 현재 앙상블, 실제 낙찰가 대비 평균 오차."""
import os, sys, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import auction_predictor as ap

df = ap.load_train()
rg = df.mkt_richgo.where(df.mkt_richgo > 0, df.mkt)
w = df.m_w.fillna(0).clip(0, 1)
tw = ((df.mkt - (1 - w) * rg) / w.where(w > 0)).where(w > 0)
print('w>0 비율', round((w > 0).mean() * 100, 1), '% · 평균 w', round(w[w > 0].mean(), 3), '· 현재 재구성 오차', float(((w * tw.fillna(0) + (1 - w) * rg) / df.mkt - 1).abs().max()))


def var(scale, cap=1.0):
    w2 = (w * scale).clip(upper=cap)
    return (w2 * tw.fillna(rg) + (1 - w2) * rg).where(w > 0, rg)


SISE = {'현재 (국토부 w 그대로)': df.mkt,
        '리치고만 (국토부 0)': rg,
        '국토부 ×0.5': var(0.5), '국토부 ×0.75': var(0.75),
        '국토부 ×1.25 (상한 85%)': var(1.25, 0.85), '국토부 ×1.5 (상한 100%)': var(1.5, 1.0)}


def frame(mkt):
    d = df.copy(); d['mkt'] = mkt.values
    d['r_sell_mkt'] = d.sell / d.mkt; d['r_appr_mkt'] = d.appr / d.mkt; d['r_low_mkt'] = d.low / d.mkt; d['y'] = np.log(d.r_sell_mkt)
    d['heat'] = [ap.recent_heat(d, s, t) for s, t in zip(d.seoul, d.date)]
    d['loan_ratio'] = [ap.loan_ratio(t, s, g, x) for t, s, g, x in zip(d.date, d.sd, d.sgg, d.mkt)]
    return d


rows = []
for sn, mkt in SISE.items():
    d = frame(mkt); ap._FIT.clear()
    P, idx = [], []
    for T in pd.date_range('2024-07-01', d.date.max(), freq='MS'):
        tr, te = d[d.date < T], d[(d.date >= T) & (d.date < T + pd.DateOffset(months=1))]
        if len(te) == 0 or len(tr) < 100: continue
        idx.append(te.index)
        P.append(np.mean([ap.fit_predict(m, tr, te, T) for m in ap.ENSEMBLE], axis=0))
    ix = np.concatenate([np.asarray(i) for i in idx]); p = np.concatenate(P)
    # 오차는 실제 낙찰가 기준 (시세가 달라도 같은 잣대): 예측 낙찰가 = exp(p)·시세
    pred_sell = np.exp(p) * d.loc[ix, 'mkt'].values; sell = d.loc[ix, 'sell'].values
    e = sell / pred_sell - 1; dt = d.loc[ix, 'date'].values; half = dt >= np.sort(dt)[len(dt) // 2]
    ht = (w.loc[ix] > 0).values
    rows.append(dict(시세=sn, 건수=len(e), 평균오차=round(np.abs(e).mean() * 100, 2), within5=round((np.abs(e) <= .05).mean() * 100, 1),
                     치우침=round(e.mean() * 100, 2), 최근절반=round(np.abs(e[half]).mean() * 100, 2),
                     실거래있음=round(np.abs(e[ht]).mean() * 100, 2), 실거래없음=round(np.abs(e[~ht]).mean() * 100, 2)))
    print(rows[-1], flush=True)
R = pd.DataFrame(rows)
print(R.to_string(index=False))
R.to_csv(os.path.join(HERE, 'molit_w_bt2_result.csv'), index=False)

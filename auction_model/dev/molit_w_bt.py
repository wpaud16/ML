"""(2026-12-01 사용자 요청: 시세를 국토부 중심으로) M 시세의 국토부 실거래 비중 상한·속도를 바꿔 현재 앙상블로 백테스트.
combo_bt.py 와 같은 방식 (2024-07~ 월별 시간 순 검증, 시세 후보는 dev/sise_bt_S.csv). 결과: dev/molit_w_bt_result.csv
※ 무효 (2026-12-01): sise_bt_S.csv 행이 11-24 재구축된 학습 데이터와 안 맞음 + 학습 mkt 가 이미 M → dev/molit_w_bt2.py 결과를 볼 것."""
import os, sys, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import auction_predictor as ap

df = ap.load_train()
S = pd.read_csv(os.path.join(HERE, 'sise_bt_S.csv'), index_col=0).reindex(df.index)
RF_ = df.mkt * S.fprem_case.fillna(1)
TR = S.tr12fw


def mw(cap, k, disp_pen=0.5):
    w = (S.neff / (S.neff + k)).clip(upper=cap).fillna(0) * (1 - (S.disp.fillna(0.1) / 0.2).clip(0, 1) * disp_pen)
    return w * TR.fillna(RF_) + (1 - w) * RF_


SISE = {'현재 M (상한 70%, k=2)': mw(0.7, 2),
        '국토부 상한 85% (k=2)': mw(0.85, 2),
        '국토부 상한 85% (k=1)': mw(0.85, 1),
        '국토부 상한 100% (k=1)': mw(1.0, 1),
        '국토부 상한 100% (k=1, 분산 감점 없음)': mw(1.0, 1, 0.0),
        '실거래 있으면 실거래만': TR.fillna(RF_)}
if os.environ.get('LOWER'):   # 2026-12-01 사용자: 국토부 비중을 낮추면?
    SISE = {'현재 M (상한 70%, k=2)': mw(0.7, 2),
            '국토부 상한 60% (k=2)': mw(0.6, 2),
            '국토부 상한 50% (k=2)': mw(0.5, 2),
            '국토부 상한 40% (k=2)': mw(0.4, 2),
            '국토부 상한 70% (k=4, 천천히)': mw(0.7, 4),
            '국토부 상한 70% (k=2, 분산 감점 강하게)': mw(0.7, 2, 0.8),
            '리치고만 (층 보정)': RF_,
            '리치고만 (원래)': df.mkt}


def frame(mkt):
    d = df.copy(); d['mkt'] = mkt.values
    d['r_sell_mkt'] = d.sell / d.mkt; d['r_appr_mkt'] = d.appr / d.mkt; d['r_low_mkt'] = d.low / d.mkt; d['y'] = np.log(d.r_sell_mkt)
    d['heat'] = [ap.recent_heat(d, s, t) for s, t in zip(d.seoul, d.date)]
    d['loan_ratio'] = [ap.loan_ratio(t, s, g, x) for t, s, g, x in zip(d.date, d.sd, d.sgg, d.mkt)]
    return d


rows = []
has_tr = TR.notna()
for sn, mkt in SISE.items():
    d = frame(mkt); ap._FIT.clear()
    P, idx = [], []
    for T in pd.date_range('2024-07-01', d.date.max(), freq='MS'):
        tr, te = d[d.date < T], d[(d.date >= T) & (d.date < T + pd.DateOffset(months=1))]
        if len(te) == 0 or len(tr) < 100: continue
        idx.append(te.index)
        P.append(np.mean([ap.fit_predict(m, tr, te, T) for m in ap.ENSEMBLE], axis=0))
    ix = np.concatenate([np.asarray(i) for i in idx]); y = d.loc[ix, 'y'].values; p = np.concatenate(P)
    e = np.exp(y - p) - 1; dt = d.loc[ix, 'date'].values; half = dt >= np.sort(dt)[len(dt) // 2]
    ht = has_tr.loc[ix].values
    rows.append(dict(시세=sn, 건수=len(e), 평균오차=round(np.abs(e).mean() * 100, 2), within5=round((np.abs(e) <= .05).mean() * 100, 1),
                     치우침=round(e.mean() * 100, 2), 최근절반=round(np.abs(e[half]).mean() * 100, 2),
                     실거래있음=round(np.abs(e[ht]).mean() * 100, 2), 실거래없음=round(np.abs(e[~ht]).mean() * 100, 2)))
    print(rows[-1], flush=True)
R = pd.DataFrame(rows)
print(R.to_string(index=False))
R.to_csv(os.path.join(HERE, 'molit_w_bt_lower.csv' if os.environ.get('LOWER') else 'molit_w_bt_result.csv'), index=False)

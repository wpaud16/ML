"""(2026-12-01) nodanji_bt_S.csv 로 근거 섞기: 앞 기간(2025-01 이전) 자료로 log 회귀 가중치를 정하고 뒤 기간으로 검증.
상황별 (같은 평형 실거래 없음 가정): ① 같은 건물 다른 평형(C′)+감정가(A)+같은 동(D) ② A+D ③ A만."""
import os, sys, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import auction_predictor as ap
df = ap.load_train()
S = pd.read_csv(os.path.join(HERE, 'nodanji_bt_S.csv'), index_col=0)
S['date'] = df.date.reindex(S.index).values
tr = S.date < '2025-01-01'; te = ~tr
y = np.log(S.mkt)


def fit(cols, mask):
    X = np.column_stack([np.log(S[c]) for c in cols] + [np.ones(len(S))])
    ok = mask & S[cols].notna().all(1)
    # 가중치 합 1 제약(상수항은 치우침 보정): y - log(A) = Σ w_k (log c_k - log A) + c
    base = np.log(S[cols[-1]])
    Z = np.column_stack([np.log(S[c]) - base for c in cols[:-1]] + [np.ones(len(S))])
    w, *_ = np.linalg.lstsq(Z[ok], (y - base)[ok], rcond=None)
    return w


def pred(cols, w):
    base = np.log(S[cols[-1]])
    z = sum(w[k] * (np.log(S[c]) - base) for k, c in enumerate(cols[:-1])) + w[-1]
    return np.exp(base + z)


def rep(name, est, mask):
    v = (est / S.mkt - 1)[mask].dropna()
    return dict(방법=name, 건수=len(v), 중앙오차=round(v.abs().median() * 100, 1), 평균오차=round(v.abs().mean() * 100, 1),
                치우침=round(v.median() * 100, 1), 오차10안=round((v.abs() <= .10).mean() * 100, 1))


R = []
sets = {'① 다른 평형+동네+감정': ['C_oth', 'D', 'A'], '① 다른 평형+감정': ['C_oth', 'A'], '② 동네+감정': ['D', 'A'], '② 같은 구+감정': ['E', 'A'],
        '② 동네+구+감정': ['D', 'E', 'A'], '③ 감정만(치우침 보정)': ['A']}
W = {}
for name, cols in sets.items():
    mask_all = S[cols].notna().all(1)
    w = fit(cols, tr & mask_all); W[name] = dict(zip([c for c in cols[:-1]] + ['상수'], np.round(w, 3)))
    R.append(rep(name + ' [검증]', pred(cols, w), te & mask_all))
    R.append(rep('   같은 사례 감정가 그대로', S.A, te & mask_all))
print(pd.DataFrame(R).to_string(index=False))
print(json.dumps(W, ensure_ascii=False, indent=0))

#!/usr/bin/env python3
"""경매 전체 카드 웹페이지 (2026-11-04 사용자 요청: 메일 용량 때문에 요약된 추적 물건도 물건별 전체 정보로 보기).

predictions/latest.json → page/index.html (GitHub Pages: https://wpaud16.github.io/ML/auction_model/page/)
메일 카드(브리핑 v24 CARD)와 같은 내용·같은 표 색을 코드로 만든다. 표시 기준도 메일과 같다:
  - risk.decision == show, safety 안전/보통만, 모델 예측 있는 물건만
  - 아파트는 전용 50㎡ 이상만 (2026-11-13)
  - 아파트는 서울·경기 전체 (2026-12-03: 경기 역 도보 조건 해제)
  python3 cards_page.py [latest.json] [출력 html]
"""
import json, os, re, sys, html
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
KST = timezone(timedelta(hours=9))
WD = '월화수목금토일'
E = html.escape


def day_label(d):
    """'2026-11-12' → '11/12(목)'."""
    try:
        t = datetime.strptime(d, '%Y-%m-%d'); return f'{t.month}/{t.day}({WD[t.weekday()]})'
    except Exception:
        return d or '기일 미정'


def eok(x, nd=2):
    return f'{x:.{nd}f}' if x is not None else '-'


def md(d):
    t = datetime.strptime(d[:10], '%Y-%m-%d')
    return f'{t.month}/{t.day}({WD[t.weekday()]})'


def m_line(v):
    """모델 시세(M) 한 줄 (2026-11-05: 아파트 예측에 쓰는 시세 = 리치고 + 국토부 실거래 가중)."""
    m = v.get('m_sise') or {}
    if not m or not v.get('model_sise_eok'): return []
    if m.get('no_trade') is True:
        why = '1년 실거래 없음 · 리치고' + (f' × 층 보정({m.get("floor_bin")})' if m.get('fprem') and m['fprem'] != 1 else '')
    elif m.get('no_trade') is None:
        why = '리치고' + (f' · {E(m.get("note") or "")}' if m.get('note') else '')
    else:
        why = f'리치고 {m.get("richgo_floor") or m.get("richgo"):.2f}억 · 1년 실거래 {m.get("n12")}건 {m.get("trade_w"):.2f}억 · 실거래 비중 {m.get("w", 0) * 100:.0f}%'
    return [f'🎯 모델 시세 <b>{v["model_sise_eok"]:.2f}억</b> <span class="g">({why})</span>']


def station_text(v, short=False):
    """가까운 역 (2개 이상이면 2개, 2026-11-05). short=True: '교대 7분 · 서초 9분'."""
    sl = v.get('stations') or ([v['station']] if (v.get('station') or {}).get('name') else [])
    if short:
        return ' · '.join(f"{E(x['name'])} {x['walk_min']}분" for x in sl)
    return ' · '.join(f"{E(x['name'])}역 도보 약 {x['walk_min']}분 ({x['distance_m']}m)" for x in sl)


APT_MIN_AREA = 40   # ㎡, 이하 제외 (2026-12-01)


def small_apt(v):
    try: return float(v.get('area')) <= APT_MIN_AREA
    except (TypeError, ValueError): return False   # 면적 모르면 남김


def noname_apt(v):
    """단지 이름을 몰라 '2동 102호'·'6층601호' 처럼 동·층·호만 남은 아파트 (2026-12-01 사용자 요청: 빼기)."""
    if v.get('danji_id'): return False
    nm = v.get('danji_name') or v.get('bldg_name') or ''
    return not re.search(r'[가-힣A-Za-z]{2,}', re.sub(r'제?\s*\d+\s*(동|층|호)|제|지하', '', nm))


def not_real_apt(v):
    """리치고 물건 분류가 '아파트'가 아님 (연립·다세대, 노인복지주택 '기타건물', 상가·근린 등) — 2026-12-01 사용자 요청: 진짜 아파트만."""
    t = v.get('item_type')
    return bool(t) and t != '아파트'


def unverified(v):
    """등기 요약이 없어 권리를 확인 못 한 물건 (법원 명세서로 '안전' 확인된 건 제외) — 2026-12-01: 깨끗한 물건만."""
    s = (v.get('risk') or {}).get('summary')
    if s is None or s.get('registry'): return False
    return (v.get('safety') or {}).get('grade') != '안전'


def keep(v):
    if v.get('category') not in ('아파트', '오피스텔'): return False
    if (v.get('risk') or {}).get('decision', 'show') != 'show': return False
    if (v.get('safety') or {}).get('grade', '보통') not in ('안전', '보통'): return False
    if not v.get('bid_by_prob_eok'): return False
    reg = v.get('region') or ''
    # 2026-11-13 '아파트 전용 50㎡ 이상만' → 2026-11-30 해제 → 2026-12-01 사용자 요청: 전용 40㎡ 이하는 뺌 (도시형생활주택 원룸 등)
    if v.get('category') == '아파트' and small_apt(v): return False
    if v.get('category') == '아파트' and noname_apt(v): return False
    if v.get('category') == '아파트' and not_real_apt(v): return False
    if unverified(v): return False
    # 2026-12-03 사용자 요청: 경기 아파트 역 도보 조건(구리 8호선·하남 5호선)·남양주 제외 해제 → 서울·경기 전체
    return True


def kb_line(v, low):
    """KB 시세 한 줄 (2026-11-17 사용자 요청, kb_sise.py — KB부동산 매매 일반가)."""
    k = v.get('kb') or {}
    if not k.get('eok'): return []
    return [f'🏦 KB 시세 <b>{k["eok"]:.2f}억</b>']   # 2026-11-19 사용자 요청: 뒤 괄호(하한~상한·%·기준일) 제거


def sise_lines(v, appr, low):
    s = v.get('sise') or {}
    if s.get('est_eok') and not s.get('error'):
        est = s['est_eok']; a, b = (s.get('range_eok') or [est, est])
        rng = f'범위 {a:.2f}~{b:.2f}억 · ' if abs(a - b) > 0.005 else ''
        out = [f'매매 시세(종합) <b>{est:.2f}억</b> <span class="g">({rng}감정가는 {appr / est * 100:.0f}% · 최저가는 {low / est * 100:.0f}%)</span>']
        src = []
        t = s.get('trade')
        if t: src.append(f"실거래 {t['eok']:.2f}억({md(t['date']).split('(')[0]} → 추세 반영 {t['adj_eok']:.2f})")
        if s.get('kb'): src.append(f"KB {s['kb']['eok']:.2f}억")
        if s.get('richgo_eok') and s.get('richgo_source') not in ('OFFER', 'MOLIT', 'BLDG', 'NEARBY'): src.append(f"리치고 {s['richgo_eok']:.2f}억")
        nb = s.get('nearby')
        if nb: src.append(f"주변 {nb['eok']:.2f}억({nb['n_danji']}개 단지)")
        if src: out.append(f'<span class="g s">{" · ".join(src)}</span>')
        out += m_line(v)
        tr = s.get('trend') or {}
        tt = [f'{lab} {tr[k]:+.1f}%' for k, lab in (('3m_pct', '3개월'), ('12m_pct', '1년')) if tr.get(k) is not None]
        if tt: out.append(f'<span class="g s">단지 시세 추세 {" · ".join(tt)}</span>')
        ws = s.get('weighted')
        if ws:
            NM = dict(trade3='3개월 실거래', floor='층 보정', offer='최저 호가', appr='감정 시차')
            out.append(f'⚖ 가중 시세 <b>{ws["eok"]:.2f}억</b> <span class="g">(최저가는 {low / ws["eok"] * 100:.0f}%' + (' · 최저 호가 상한 적용' if ws.get('cap_by_offer') else '') + ')</span>')
            out.append('<span class="g s">' + ' · '.join(f"{NM[x['key']]} {x['eok']:.2f}억×{int(x['weight'] * 100)}%" for x in ws['parts']) + '</span>')
        if nb and nb.get('detail'):
            unit = '평당' if 'per_pyeong' in nb['detail'][0] else '㎡당'
            out.append('<span class="g s">🏘 ' + E(nb.get('basis') or '') + ' · ' + ' · '.join(
                f"{E(d['name'] or '')} {unit} {(d.get('per_pyeong') or d.get('per_m2')):,}만" for d in nb['detail'][:4]) + '</span>')
        if s.get('flags'): out.append(f'<span class="warn">⚠ {E(" · ".join(s["flags"]))}</span>')
        return out
    rs = v.get('richgo_sise_eok')
    if rs:
        lab = {'OFFER': '리치고 · 매물 호가 기반 · 최근 실거래·KB 없음', 'MOLIT': '리치고 시세 없음 → 최근 실거래 기준', 'BLDG': '추정: 같은 건물 다른 면적 ㎡당 가격 × 면적', 'NEARBY': '추정: 주변 오피스텔 ㎡당 실거래 × 면적'}.get(s.get('richgo_source'), '리치고')
        return [f'매매 시세 {rs:.2f}억 <span class="g">({lab} · 감정가는 시세의 {appr / rs * 100:.0f}% · 최저가는 {low / rs * 100:.0f}%)</span>'] + m_line(v)
    return []


def exp_row(cat, n, bb=None):
    if n is None: return None
    if cat == '오피스텔':
        return '1명' if n <= 1 else '2명' if n <= 2 else '3명' if n <= 4 else '5명' if n <= 7 else '8명 이상'
    k = '1명' if n <= 1 else '2명' if n <= 2 else '3명' if n <= 4 else '5명' if n <= 7 else '8명' if n <= 12 else '13명' if n <= 19 else '25명'
    rows = (bb or {}).get('bid_by_prob_eok') or {}
    if k == '25명' and rows and k not in rows: k = '13명'   # 2026-12-08 이전 예측 파일은 '13명 이상' 한 줄
    return k


# 인원 표 행 = 대표 인원 키 → (구간 최소, 최대, 표시 라벨). 모델 학습 구간(auction_predictor.bid_group / officetel_model.ot_bid_group)과 같음 (2026-11-25)
# 2026-12-08 사용자 요청: '13명 이상' → '13~19명'(대표 13) + '20명 이상'(대표 25 = 20명 이상 물건 인원 중앙값)
_BINS_APT = [('1명', 1, 1, '1명'), ('2명', 2, 2, '2명'), ('3명', 3, 4, '3~4명'), ('5명', 5, 7, '5~7명'),
             ('8명', 8, 12, '8~12명'), ('13명', 13, 19, '13~19명'), ('25명', 20, None, '20명 이상')]
_BINS_OT = [('1명', 1, 1, '1명'), ('2명', 2, 2, '2명'), ('3명', 3, 4, '3~4명'), ('5명', 5, 7, '5~7명'), ('8명 이상', 8, None, '8명 이상')]


def _bins(cat):
    return _BINS_OT if cat == '오피스텔' else _BINS_APT


def exp_prices(cat, bb, p50_manwon, n=None):
    """A안(2026-11-28) ▶ 예상 인원 줄 확률표(만원), 50% = 추천가(p50)가 되게 맞춘 값. 이전 기록(맞추기 전)은 줄 전체를 같은 비율로 옮김.
    성적표 구간(40~60%) 계산용 (2026-11-29 사용자 요청: 종합 행이 사라져 성적표도 ▶ 줄 기준으로)."""
    lab = exp_row(cat, n if n is not None else (bb or {}).get('expected_bidders'), bb)
    row =((bb or {}).get('bid_by_prob_eok') or {}).get(lab) if lab else None
    if not row or not row.get('50%') or not p50_manwon: return None
    s = p50_manwon / (row['50%'] * 1e4)
    return {q: v * 1e4 * s for q, v in row.items() if v}


def band_in(actual, pr):
    """실제 낙찰가가 확률표(40~60%)의 어느 구간인지."""
    if pr['40%'] == pr['60%']: return '최저가 단일'
    lv = [(q, pr[f'{q}%']) for q in (40, 45, 50, 55, 60)]
    if actual < lv[0][1]: return '40% 미만'
    if actual >= lv[-1][1]: return '60% 초과'
    return next((f'{a}~{b}%' for (a, pa), (b, pb) in zip(lv, lv[1:]) if pa <= actual < pb), '-')


def row_label(cat, key, bb=None):
    """표시용 인원 구간 라벨. 예측 파일의 row_labels 우선, 없으면(이전 파일) 구간표로."""
    lab = ((bb or {}).get('row_labels') or {}).get(key)
    return lab or next((b[3] for b in _bins(cat) if b[0] == key), key)


def near_row(cat, n, r=None):
    """예상 인원이 구간 최댓값(폭 2 이상 구간)이거나 예상 범위(25~75%) 상단이 다음 구간에 걸치면 그 다음 구간 키."""
    if n is None: return None
    bins = _bins(cat); key = exp_row(cat, n)
    i = next((j for j, b in enumerate(bins) if b[0] == key), None)
    if i is None or i + 1 >= len(bins): return None
    lo, hi = bins[i][1], bins[i][2]
    edge = hi > lo and n >= hi
    over = bool(r) and len(r) == 2 and r[1] is not None and r[1] > hi
    return bins[i + 1][0] if (edge or over) else None


def gap_warn(v):
    """감정 후 시세가 많이 오른 물건 (2026-11-05 백테스트: 감정가<시세 85% & 1년 +8%↑ 76건, 실제가가 예측보다 평균 +2.2%,
    3건 중 1건은 5% 넘게 높음 — 2024타경3470 +15%). 모델 입력으로는 개선이 없어 경고로만 표시."""
    avs = v.get('appr_vs_sise'); m12 = ((v.get('sise') or {}).get('trend') or {}).get('12m_pct')
    if avs and m12 is not None and avs < 0.85 and m12 > 8:
        return f'⚠ 감정 후 시세 상승(감정가는 시세의 {avs * 100:.0f}% · 1년 {m12:+.0f}%) — 과거 이런 물건은 실제가가 예측보다 높은 경우가 많았어요(3건 중 1건 +5% 넘게)'
    return ''


def gap_short(v):
    """카드 압축용 한 줄 (2026-11-25)."""
    avs = v.get('appr_vs_sise'); m12 = ((v.get('sise') or {}).get('trend') or {}).get('12m_pct')
    if avs and m12 is not None and avs < 0.85 and m12 > 8:
        return f'⚠ 감정 후 시세 {m12:+.0f}% — 이런 물건은 실제가가 예측보다 높은 경우가 많았어요'
    return ''


# ---- 1원 단위 추천 입찰가 (2026-11-25 사용자 요청) ----
# 2026-11-30 사용자 요청: 선형으로 — 예전엔 100만원 단위 올림이라 예측이 35만원 움직여도 추천가가 100만원 뛰었음(삼부 823→824백만).
# 이제 q% 가격을 1만원 단위로 올림(1천만 미만은 1천원) + 사건별 고정 끝자리 → 추천가가 예측 변화만큼만 움직임.
# 딱 떨어지는 금액(1억↑ 100만원, 1천만↑ 10만원, 그 아래 1만원) 바로 아래(단위의 5% 안)면 그 금액 바로 위로 (경쟁자 많이 쓰는 금액 넘기).
REC_Q = (45, 50, 55)


def _rec_one(won, key, q):
    import math, zlib
    unit = 10_000 if won >= 1e7 else 1_000
    big = 1_000_000 if won >= 9.5e7 else 100_000 if won >= 9.5e6 else 10_000   # 1억·1천만 바로 아래도 넘기게
    base = math.ceil(won / unit) * unit
    if base % big and big - base % big <= big * 0.05: base = math.ceil(base / big) * big
    tail = unit // 10 + zlib.crc32(f'{key}|{q}'.encode()) % (unit - unit // 10)
    return int(base + tail)


# 2026-11-30 사용자 결정: 예측이 날마다 조금(±0.1%) 흔들려도 100만원 올림 경계를 넘으면 추천가가 100만원 뛰는 노이즈
# (삼부 823,048,798 → 824,048,798, 실제 예측 변화 +35만원) → 위처럼 1만원 단위(선형) + 이전 추천가의 오늘 낙찰확률이 목표(45·50·55%) ±1%p 안이면 그대로 유지.
REC_HOLD_PP = 1.0
REC_HOLD_PATH = os.path.join(HERE, 'predictions', 'rec_hold.json')
_HOLD = None


def _hold():
    global _HOLD
    if _HOLD is None:
        try: _HOLD = dict(old=json.load(open(REC_HOLD_PATH, encoding='utf-8')), new={})
        except Exception: _HOLD = dict(old={}, new={})
    return _HOLD


def _prob_at(prices, won):
    """prices: {'40%': 원, ...} 선형 보간 낙찰확률(%). 값이 평평하면(최저가 바닥) None."""
    pts = sorted((float(p), int(k.rstrip('%'))) for k, p in prices.items())
    if len({p for p, _ in pts}) < len(pts): return None
    if won <= pts[0][0]: return None if won < pts[0][0] else pts[0][1]
    for (a, qa), (b, qb) in zip(pts, pts[1:]):
        if a <= won <= b: return qa + (qb - qa) * (won - a) / (b - a)
    a, qa = pts[-2]; b, qb = pts[-1]   # 마지막 구간 기울기로 조금만 연장
    return min(qb + (qb - qa) * (won - b) / (b - a), qb + 5)


def rec_bids(prices_manwon, key, bd=None):
    """{'40%': 만원, ...} → {q: (원, 확률% 또는 None)}. bd(매각기일)를 주면 이전 추천가 유지(REC_HOLD_PP) 적용."""
    pr = {k: v * 1e4 for k, v in (prices_manwon or {}).items() if v}
    out = {}
    hk = f'{key}|{bd}' if bd else None
    old = (_hold()['old'].get(hk) or {}) if hk else {}
    for q in REC_Q:
        if f'{q}%' not in pr: continue
        w = _rec_one(pr[f'{q}%'], key, q); p = _prob_at(pr, w)
        o = old.get(str(q))
        if o and o != w:
            po = _prob_at(pr, o)
            if po is not None and abs(po - q) <= REC_HOLD_PP: w, p = o, po
        out[q] = (w, p)
    if hk and out: _hold()['new'][hk] = {str(q): w for q, (w, _) in out.items()}
    return out


def save_rec_hold():
    """오늘 표시한 추천가 + 기일 지난 지 60일 안의 이전 기록 (성적표가 기일 뒤에 '보여준 추천가'로 채점, 2026-11-30)."""
    h = _hold()
    if not h['new']: return
    lo = (datetime.now() - timedelta(days=60)).strftime('%Y-%m-%d')
    keep = {k: v for k, v in h['old'].items() if k not in h['new'] and k.rsplit('|', 1)[-1] >= lo}
    json.dump(dict(sorted({**keep, **h['new']}.items())), open(REC_HOLD_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)


def shown_rec_won(prices_manwon, key, bd):
    """성적표 채점용: 그 기일에 카드에 보여준 1원 단위 추천가(50%). 기록이 없으면(11/30 이전) 같은 계산식으로."""
    h = (_hold()['old'].get(f'{key}|{bd}') or {}).get('50')
    if h: return int(h)
    p = (prices_manwon or {}).get('50%')
    return _rec_one(p * 1e4, key, 50) if p else None


FAIL_HI = 50   # 2026-11-26 사용자 요청: 이번 회차 유찰 확률 50%↑이면 추천 칸에 유찰 예상 표시 (처음 70% → 같은 날 50%로)


def rec_row(prices_manwon, key, ncol, sise_won=None, fail_pct=None, bd=None):
    """표 맨 아래 병합 행: 🏷 추천(1원 단위) | 기본 50% 금액 · 확률 · 시세 대비 / 보수 45% · 적극 55%."""
    r = rec_bids(prices_manwon, key, bd)
    if 50 not in r: return ''
    warn = (f'<div class="failx">⚠ 유찰 예상 · 이번 회차 유찰 확률 {fail_pct}% — 다음 회차까지 기다려 보는 것도 방법</div>'
            if fail_pct is not None and fail_pct >= FAIL_HI else '')
    pt = lambda p: f' ({p:.0f}%)' if p is not None else ''
    w, p = r[50]
    sub = ' · '.join(x for x in ['기본' + (f' · 낙찰확률 약 {p:.0f}%' if p is not None else ''),
                                 f'시세 대비 {w / sise_won * 100:.1f}%' if sise_won else ''] if x)
    alt = ' · '.join(f'{lab} {r[q][0]:,}원{pt(r[q][1])}' for q, lab in ((45, '보수'), (55, '적극')) if q in r)
    return (f'<tr class="rec"><td class="lab">🏷 추천<br><span class="sub">1원 단위</span></td><td colspan="{ncol}">'
            f'{warn}<div class="rb">{w:,}원</div><span class="sub">{sub}</span>' + (f'<br><span class="sub">{alt}</span>' if alt else '') + '</td></tr>')


def precise_label(v):
    """2026-11-26 사용자 결정: 정밀은 '낙찰된다면' 기준이라 유찰 예상(FAIL_HI↑)과 같이 뜨면 '정밀(낙찰 시)'로."""
    f = v.get('fail') or {}
    hi = not f.get('error') and (f.get('prob_pct') or 0) >= FAIL_HI
    return '✅ 정밀(낙찰 시)' if hi else '✅ 정밀'


def rate_note():
    """2026-11-26 사용자 결정: 모델마다 백테스트가 가장 좋았던 금리 사용 → 재학습 때마다 기존 방식과 오차 비교 한 줄."""
    try:
        L = json.load(open(os.path.join(HERE, 'predictions', 'rate_compare.json'), encoding='utf-8'))
    except Exception:
        return ''
    nm = {'apt': '아파트', 'ot': '오피스텔', 'other': '상가·건물'}
    parts = [f"{nm[k]} {x['used']} {x['used_mape']}% vs 기존 {x['old']} {x['old_mape']}%"
             for k, x in L.items() if k in nm and x.get('used_mape') is not None]
    return ('🏦 금리 입력 백테스트 오차 (낮을수록 좋음) · ' + ' · '.join(parts) + '<br>') if parts else ''


def base_sise(v):
    """입찰가 % 기준 시세(억): 예측에 쓴 모델 시세 (아파트 M, 오피스텔 리치고)."""
    return v.get('model_sise_eok') or v.get('richgo_sise_eok')


GOOD_PCT = 0.88   # 2026-11-10 사용자 요청: 시세 88% 이하 입찰가 칸 초록 표시 (매매 대비 확실한 이득선)


def is_good(v, x):
    b = base_sise(v)
    return bool(b and x and x / b <= GOOD_PCT)


def pct_of(v, x):
    b = base_sise(v)
    if not (b and x): return ''
    return f'{x / b * 100:.1f}%'   # 카드는 M(모델 시세) 기준만 — 실거래 기준은 성적표에만 (2026-11-10 사용자 결정)


def bidder_table(v, seoul):
    bb = v.get('by_bidders') or {}
    probs = ['40%', '45%', '50%', '55%', '60%']
    head = '<b>👥 입찰 인원별 낙찰확률 입찰가</b>'
    if bb.get('bid_by_prob_eok') and not bb.get('error'):
        n = bb.get('expected_bidders'); r = bb.get('expected_range') or []
        if n is not None:
            head += f' <span class="n">· 예상 약 {n}명' + (f' (보통 {r[0]}~{r[1]}명)' if len(r) == 2 else '') + '</span>'
        cat = v.get('category')
        rows = list(bb['bid_by_prob_eok'].items()); ex = exp_row(cat, n, bb); nr = near_row(cat, n, r)
        anch = bool(bb.get('anchored'))   # 2026-11-28 A안: ▶ 예상 인원 줄 = 추천가 → 종합 행은 같은 값이라 뺌
        if v.get('bid_by_prob_eok') and not anch:   # 인원 가정 없는 종합 예측 = 성적표 '예상(50%)' 기준 (2026-11-08 사용자 요청)
            rows = [('종합', v['bid_by_prob_eok'])] + rows
    else:
        rows = [('예측', v['bid_by_prob_eok'])]; ex = nr = n = None; cat = v.get('category'); anch = False
    t = ['<table><col style="width:19%"><col><col><col><col><col>', '<tr><th>인원</th>' + ''.join(f'<th>{p}</th>' for p in probs) + '</tr>']
    for lab, vals in rows:
        hi = lab == ex; lt = (not hi) and lab == nr
        shown = lab if lab in ('종합', '예측') else row_label(cat, lab, bb)   # 2026-11-25: 대표 인원 대신 학습 구간 라벨
        mark = '▶ ' if hi else ('▷ ' if lt else '')
        cells = [f'<td class="lab{" hi" if hi else (" nr" if lt else "")}">{mark}{E(shown)}</td>']
        for p in probs:
            cls = ' hi' if (hi or p == '50%') else ''   # 2026-11-11 사용자 요청: 88% 이하 초록 칸 제거
            pc = pct_of(v, vals.get(p))   # 2026-11-05 사용자 요청: 입찰가마다 시세 대비 %
            cells.append(f'<td class="{cls.strip()}">{eok(vals.get(p))}' + (f'<br><span class="sub">{pc}</span>' if pc else '') + '</td>')
        t.append('<tr>' + ''.join(cells) + '</tr>')
    bs = base_sise(v)
    f = v.get('fail') or {}
    t.append(rec_row(v.get('bid_by_prob_manwon'), v.get('key', ''), len(probs), bs * 1e8 if bs else None,
                     None if f.get('error') else f.get('prob_pct'), bd=v.get('bidding_date')))   # 2026-11-25 / 유찰 예상 2026-11-26 / 유지 2026-11-30
    t.append('</table>')
    note = '단위 억 · 아래 % = 모델 시세' + (f' {base_sise(v):.2f}억' if base_sise(v) else '') + ' 대비 · ' + (
        f'▶ 예상 인원(약 {n}명) 50% = 추천가, 다른 줄은 인원 차이만큼 이동' if anch else '종합 = 인원 가정 없는 전체 예측(성적표 기준)') + (f' · ※ ▶는 예상 인원(약 {n}명)이 속한 구간' if ex else '') + (' · ▷는 예상 범위가 걸친 구간' if ex and nr else '') + ' · 모델 오차 약 ±6% · 확률 ±5%p'
    if seoul and f.get('level') in ('보통', '높음'):
        note += f" · 유찰 시 다음 최저가 {v['low_manwon'] * 0.8 / 1e4:.2f}억"
    return head + ''.join(t) + f'<div class="g s">{note}</div>'


def rights(v, seoul):
    """2026-11-25 압축: 첫 줄 말소기준·인수 권리·점유, 마지막 회색 줄에 명세서 공개·확인할 것·상세 링크."""
    sm = (v.get('risk') or {}).get('summary') or {}
    ci = v.get('court_info') or {}
    tn = v.get('tenant')
    head = ['⚖️ ' + (f"말소기준 {E(sm['base_right'])}" + (f"({sm['base_date']})" if sm.get('base_date') else '') + ' 이후 소멸' if sm.get('base_right') else '권리')]
    head.append('<b>인수 권리 있음 — 확인 필요</b>' if sm.get('right_risk') else '인수 권리 없음')
    if ci.get('occupant'):
        head.append(f"점유 {E(ci['occupant'])}" + (' · 폐문부재' if ci.get('closed_absent') else ''))
    elif not tn:
        head.append('점유자(대항력) 명세서 확인 필요')
    out = [' · '.join(head)]
    if tn:
        ck = tn.get('checked') or ''
        out.append(f'👤 법원 명세서({md(ck).split("(")[0] if ck else "-"})')
        out += [E(x) for x in (tn.get('lines') or [])]
        ck = tn.get('checks')
        if ck and tn.get('opposing_tenants'):   # 2026-11-12 대항력 임차인 5가지 안전 조건
            mk = lambda b: '미확인' if b is None else ('✅' if b else '❌')
            out.append('🛡 대항력 체크 ' + ' '.join(f'{c}{k} {mk(ck.get(k))}' for c, k in zip('①②③④⑤', ('배당요구', '확정일자', '순위', '재원', '전입유지'))))
        am = tn.get('assumed_manwon') or 0
        out.append('인수 예상 <b>' + ('0원 (배당으로 전액 변제 예상)' if am == 0 else f'{am:,}만') + '</b>')
        if tn.get('caution'): out.append(f'<span class="g s">{E(tn["caution"])}</span>')
    for w in (ci.get('withdraw_signal') or [])[:2]:
        out.append(f"<b>⚖️ 취하·변경 주의: {md(w['date']).split('(')[0]} {E(w.get('label') or '')} — {E(w.get('text') or '')}</b>")
    if ci.get('notes'):
        out.append('<span class="g s">📂 ' + ' · '.join(E(n.get('label') or '') for n in ci['notes']) + '</span>')
    tail = []
    if ci.get('spec_published') is False: tail.append('명세서 미공개(기일 1주 전 자동 반영)')
    if seoul and v.get('category') == '아파트': tail.append('토지거래허가 대상 아님')
    tail.append('입찰 전 확인: 배당요구종기 · 관리비 체납')
    link = (f' · <a href="https://m.richgo.ai/auctionMobile/{E(v["auction_id"])}" target="_blank" rel="noopener">상세 ↗</a>' if v.get('auction_id') else '')
    out.append('<span class="g s">' + ' · '.join(tail) + '</span>' + link)
    return out


def unmatched(d, today):
    """단지를 못 찾아 예측이 없는 아파트 (2026-11-05: 숨기지 말고 표시·추적)."""
    out = []
    for f in d.get('failed') or []:
        if f.get('category') != '아파트' or (f.get('bidding_date') or '') < today: continue
        if (f.get('risk') or {}).get('decision', 'show') == 'hide': continue
        if small_apt(f) or noname_apt(f) or not_real_apt(f) or unverified(f): continue   # 2026-12-01: 40㎡ 이하·이름 모름·아파트 아님·권리 미확인 제외
        out.append(f)
    return sorted(out, key=lambda f: f.get('bidding_date') or '9999')


COURT = {}   # 아침 브리핑이 법원경매정보에서 확인한 당일 진행 여부 (predictions/court_status.json, 2026-11-09)


def load_court():
    try:
        return json.load(open(os.path.join(HERE, 'predictions', 'court_status.json'), encoding='utf-8')).get('items') or {}
    except Exception:
        return {}


HALLS = {}   # 법원 부동산매각공고의 담당계·입찰법정·시간 (predictions/halls.json, local_runner/halls_job.py, 2026-11-22)


def load_halls():
    try:
        return json.load(open(os.path.join(HERE, 'predictions', 'halls.json'), encoding='utf-8')).get('items') or {}
    except Exception:
        return {}


def hall_lines(key, bd):
    """'🏛 경매1계 · 입찰법정(제101호) · 10:00 · ☎ …' + 법원 정정·변경 공고 경고. 기일이 다르면(공고 후 변경) 표시 안 함."""
    h = HALLS.get(key)
    if not h or h.get('date') != bd: return []
    tel = re.sub(r'\(구내.*?\)', '', h.get('tel') or '').strip()
    out = ['🏛 ' + ' · '.join(E(x) for x in (h.get('jdbn'), h.get('place'), h.get('time')) if x)
           + (f' <span class="g s">☎ {E(tel)}</span>' if tel else '')]
    for n in h.get('notes') or []:
        out.append(f'<span class="warn">📢 법원 {E(n.get("kind") or "")} 공고: {E(n.get("text") or "")}</span>')
    return out


def basis_tag(v):
    """' · ⚖ 법원 기준' (기일·최저가·유찰·용도를 법원경매정보 목록 값으로 맞춤) / ' · 법원 공고 전' (2주 밖, 리치고 값) — 2026-12-01."""
    if v.get('basis') == '법원': return ' · <span style="color:#3FB950">⚖ 법원 기준</span>'
    bd = v.get('bidding_date') or ''
    lim = (datetime.now(KST) + timedelta(days=13)).strftime('%Y-%m-%d')
    return ' · <span class="g">법원 공고 전</span>' if bd > lim else ''


def hall_compact(key, bd, v=None):
    """압축 카드용 (2026-11-25): ([시간, 담당계, 법정, ☎전화], [정정·변경 공고 경고 줄]). 기일이 다르면 ([], []).
    2026-12-01: 매각공고 수집(halls)이 없으면 법원 물건 목록(court_list) 값으로."""
    h = HALLS.get(key)
    if not h or h.get('date') != bd:
        c = (v or {}).get('court_list') or {}
        if (v or {}).get('basis') == '법원' and c.get('dept'):
            t = c.get('time') or ''
            t = f'{t[:2]}:{t[2:4]}' if re.fullmatch(r'\d{4}', t) else t
            tel = re.sub(r'\(.*?\)', '', c.get('tel') or '').strip()
            return [t, c.get('dept') or '', c.get('place') or '', f'☎ {tel}' if tel else ''], []
        return [], []
    tel = re.sub(r'\(구내.*?\)', '', h.get('tel') or '').strip()
    notes = [f'<span class="warn">📢 법원 {E(n.get("kind") or "")} 공고: {E(n.get("text") or "")}</span>' for n in h.get('notes') or []]
    return [h.get('time') or '', h.get('jdbn') or '', h.get('place') or '', f'☎ {tel}' if tel else ''], notes


def kv(icon, html_):
    """아이콘 + 내용 한 줄 (줄바꿈되면 내용만 들여쓰기)."""
    return f'<div class="kv"><span>{icon}</span><span>{html_}</span></div>'


VIEWS = {}   # 법원경매정보 관심등록 수 (predictions/views.json, 새벽 수집, 2026-11-09)


def load_views():
    try:
        return json.load(open(os.path.join(HERE, 'predictions', 'views.json'), encoding='utf-8')).get('items') or {}
    except Exception:
        return {}


def views_text(key):
    """'⭐ 관심 18명 (어제 +3)' — 법원 사이트에 관심물건으로 등록한 사람 수 (입찰 경쟁 신호)."""
    v = VIEWS.get(key)
    if not v or v.get('gwans') is None: return ''
    h = v.get('hist') or {}
    ds = sorted(d for d in h if d < (v.get('date') or ''))
    ch = ''
    if ds:
        diff = v['gwans'] - h[ds[-1]][1]
        ch = f' (전일 대비 {diff:+d})' if diff else ' (변동 없음)'
    return f'⭐ 법원 관심 {v["gwans"]}명{ch}'


def court_line(key, bd):
    """카드용 법원 진행 여부 한 줄 (메일과 같은 표시). 그 기일에 확인한 것만."""
    c = COURT.get(key)
    if not c or c.get('date') != bd: return ''
    ok, msg, at = c.get('ok'), E(c.get('msg') or ''), E((c.get('at') or '')[11:16])
    when = f' <span class="g s">({at} 확인)</span>' if at else ''
    if ok is True: return f'<b style="color:#3FB950">✅ 법원 확인: {msg}</b>{when}'
    if ok is False: return f'<b style="color:#FF6B6B">❌ 진행 안 함: {msg}</b>{when}'
    return f'<span class="g">❔ 법원 {msg}</span>{when}'


def unmatched_card(f):
    appr, low = (f.get('appr_manwon') or 0) / 1e4, (f.get('low_manwon') or 0) / 1e4
    reg = (f.get('region') or '').split(' ', 1)[-1]
    rk = f.get('risk') or {}
    chk = ' · ⚠ 권리 확인 필요' if rk.get('decision') == 'check' else ''
    nm = f.get('bldg_name')   # 카카오 주소 검색 건물 이름 (2026-11-30)
    L = [(f'<div class="t">{E(nm)} · 전용 {f.get("area")}㎡</div><div class="g s">{E((f.get("address") or "").split(" ", 2)[-1])}</div>' if nm
          else f'<div class="t">{E((f.get("address") or "").split(" ", 2)[-1])}</div>'),
         f'<div class="g s">{E(reg)} · {E(f["key"].replace("[1]", ""))} · {E(f.get("court") or "")}{chk}</div>',
         f'매각기일 {md(f["bidding_date"])} · <span class="dday" data-d="{f["bidding_date"]}"></span> · 전용 {f.get("area")}㎡',
         court_line(f['key'], f.get('bidding_date')),
         f'감정가 {appr:.2f}억 · 최저가 <b>{low:.2f}억</b> ({low / appr * 100:.0f}%) · 유찰 {f.get("fails") or 0}회' if appr else '',
         f'<span class="g s">🔍 예측 불가: {E(f.get("reason") or "")} — 리치고 단지 페이지가 없어 시세·모델 예측 없음</span>']
    if f.get('auction_id'):
        L.append(f'<a href="https://m.richgo.ai/auctionMobile/{E(f["auction_id"])}" target="_blank" rel="noopener">상세 보기 ↗</a>')
    return (f'<div class="card" data-d="{E(f.get("bidding_date") or "")}" data-gu="{E(reg)}" data-case="{E(f["key"].replace("[1]", ""))}"'
            f'{fattrs(f.get("low_manwon"), f.get("area"))}>' + '<br>'.join(x for x in L if x) + '</div>')


def fattrs(low_manwon, area):
    """캘린더 필터용 (2026-11-30 사용자 요청: 최저가·전용면적으로 거르기): data-low = 최저가(억), data-area = 전용㎡."""
    s = ''
    try:
        if low_manwon: s += f' data-low="{float(low_manwon) / 1e4:.3f}"'
    except (TypeError, ValueError): pass
    try:
        if area: s += f' data-area="{float(area):.2f}"'
    except (TypeError, ValueError): pass
    return s


def region_text():
    """검색 지역 문구 (search_regions.json, 2026-11-08 GUI 로 수정)."""
    try:
        rc = json.load(open(os.path.join(HERE, 'search_regions.json'), encoding='utf-8'))
    except Exception:
        return '-'
    by = {}
    for sd, sgg in rc.get('apt') or []:
        city, _, gu = sgg.partition(' ')
        name = f'{sd} {city}' if gu else sd
        by.setdefault(name, []).append((gu or city).removesuffix('구') if gu or sd == '서울' else city)
    apt = ' / '.join(f"{k} {'·'.join(v)}" for k, v in by.items())
    n_sd = {s: sum(1 for x in rc.get('apt') or [] if x[0] == s) for s in ('서울', '경기')}
    if n_sd['서울'] >= 25 and n_sd['경기'] >= 47: apt = '서울·경기 전체'   # 2026-12-03
    ot = rc.get('ot') or []
    ot_t = '서울 전체' if len(ot) >= 25 else '서울 ' + '·'.join(g.removesuffix('구') for g in ot)
    import search_cfg
    pa, po = search_cfg.price_text('아파트', rc), search_cfg.price_text('오피스텔', rc)
    return (f'아파트({pa + " · " if pa else ""}전용 {APT_MIN_AREA}㎡ 초과) {apt} · '   # 2026-11-30 50㎡ 해제 → 2026-12-01 40㎡ 이하 제외
            f'오피스텔 {ot_t}(역 도보 10분{", " + po if po else ""})')


def cfg_gus():
    """캘린더 지역 필터에 항상 보일 지역 = 검색 설정(search_regions.json)의 모든 지역 (2026-11-30 사용자 요청:
    물건이 아직 없는 새 지역도 목록에). 카드 data-gu 와 같은 형식: 서울 '강남구', 경기 '성남시 수정구'·'과천시'."""
    try:
        rc = json.load(open(os.path.join(HERE, 'search_regions.json'), encoding='utf-8'))
    except Exception:
        return []
    # 2026-12-01: 종류별 (캘린더 조건을 종류마다 따로) — 상가·건물·오피스텔은 설정이 없으면 서울 전체
    import search_cfg
    out = {'apt': [sgg for sd, sgg in rc.get('apt') or []]}
    for k, cat in (('ot', '오피스텔'), ('shop', '상가'), ('bldg', '건물')):
        out[k] = search_cfg.gus(cat, rc)
    return out


def unit_text(v):
    """주소에서 동·호·층 (2026-11-08 사용자 요청: 상세 정보에 몇 동 몇 호). 법정동(역삼동 등)은 지번 뒤에서만 찾아 제외."""
    a = v.get('address') or ''
    m = re.search(r'\d+(?:-\d+)?,?\s', a)
    tail = a[m.end():] if m else a
    dong = re.search(r'(?:^|\s)(?:제)?([0-9A-Za-z]+|[가-힣])동(?=\s|제|\d|$)', tail)
    ho = re.findall(r'(?:제)?([0-9A-Za-z]+)호', tail)
    fl = re.findall(r'(?:제)?(?:지하)?(\d+)층', tail)
    parts = ([f'{dong.group(1)}동'] if dong else []) + ([f'{ho[-1]}호'] if ho else [])
    if not parts: return ''
    return ' '.join(parts) + (f' ({fl[-1]}층)' if fl else '')


def result_line(r):
    """기일 지난 카드의 실제 결과 한 줄 (2026-11-08)."""
    if not r: return '<b>📊 결과:</b> 확인 전'
    st = r.get('status') or '결과대기'
    if st != '매각' or not r.get('actual_manwon'):
        return f'<b>📊 결과:</b> {E(st)}'
    a = r['actual_manwon']; s = r.get('sise_manwon')
    out = f'<b>📊 결과: 매각 {a / 1e4:.2f}억</b>' + (f' (시세 대비 {a / s * 100:.1f}%)' if s else '')
    if r.get('bidders') is not None: out += f' · 응찰 {r["bidders"]}명'
    if r.get('diff_pct') is not None: out += f' · {"추천가" if r.get("diff_basis") == "추천" else "예상(50%)"} 대비 {r["diff_pct"]:+.1f}%'
    return out


def card(v, today, cid=None, res=None):
    cat = v['category']; reg = v.get('region') or ''; seoul = reg.startswith('서울')
    gu = reg.split(' ', 1)[-1]
    appr, low = v['appr_manwon'] / 1e4, v['low_manwon'] / 1e4
    key = v['key']; no = key.split('[')[-1].rstrip(']')
    case = key.split('[')[0] + (f' [{no}]' if no != '1' else '')
    hh = f' <span class="hh">{v["households"]:,}세대</span>' if cat == '아파트' and v.get('households') else ''
    grade = (v.get('safety') or {}).get('grade', '보통')
    new = '<span class="new">New</span> ' if v.get('_new') else ''   # 어제 예측 파일에 없던 물건 (2026-11-05)
    # 2026-11-25 압축: 제목·부제(+동호) / 📅 일정·법정 / 💰 감정·최저·보증금·유찰 / 🎯 시세·KB·3%·역
    ut = unit_text(v)
    L = [f'<div class="t">{new}{E(v.get("danji_name") or "")}{hh} · 전용 {v.get("area")}㎡ · 🛡 {grade}</div>',
         f'<div class="g s">{E(gu)} · {E(case)} · {E(v.get("court") or "")}' + (f' · {E(ut)}' if ut else '') + '</div>']
    bd = v.get('bidding_date') or ''
    hl, hn = hall_compact(key, bd, v)
    L[-1] = L[-1][:-len('</div>')] + basis_tag(v) + '</div>'
    # 2026-12-10: 목록에 기일이 비면 리치고 상세 값(date_basis) · 정말 없으면 다음 기일 아직 안 잡힘 + 직전 회차
    und = '다음 매각기일 아직 안 잡힘' + (f' (직전 {E(v["prev_round"])})' if v.get('prev_round') else '')
    pend = ' · <b class="warn">결과 확인 중</b>' if '결과 확인 중' in (v.get('date_basis') or '') else ''
    L.append(kv('📅', (f'<b>{md(bd)}{(" " + E(hl[0])) if hl and hl[0] else ""}</b> · <span class="dday" data-d="{bd}"></span>{pend}' if bd else und)
                + (' · ' + ' · '.join(E(x) for x in hl[1:] if x) if hl and any(hl[1:]) else '')))
    L += hn
    cl = court_line(key, bd)
    if cl: L.append(cl)
    if cid: L.append(result_line(res))
    bs = base_sise(v)   # 모델 시세 (아파트 M, 오피스텔 리치고)
    f = v.get('fail') or {}
    money = (f'감정 = 최저 <b>{low:.2f}억</b>' if abs(appr - low) < 0.005 else f'감정 {appr:.2f}억 · 최저 <b>{low:.2f}억</b>') \
        + (f' (시세 {low / bs * 100:.0f}%)' if bs else '') + f' · 보증금 {v["low_manwon"] * 0.1:,.0f}만 · 유찰 {v.get("fails") or 0}회'
    if f.get('prob_pct') is not None and not f.get('error'): money += f" (이번 유찰 {f['prob_pct']}%)"
    L.append(kv('💰', money))
    s = [f'시세 <b>{bs:.2f}억</b>'] if bs else []
    if (v.get('kb') or {}).get('eok'): s.append(f"KB {v['kb']['eok']:.2f}억")
    if v.get('within3_pct') is not None:   # 2026-11-15: 예측이 실제 ±3% 안에 들 확률, 상위 20% = 정밀 (acc_model.py)
        s.append((f'<b>{precise_label(v)}</b> ' if v.get('precise') else '') + f"3% 안 확률 {v['within3_pct']}%")
    stt = station_text(v, short=True)
    s8 = v.get('station8'); s5 = v.get('station5')
    names = {x['name'] for x in (v.get('stations') or [])} | {(v.get('station') or {}).get('name')}
    for ln, sx in (('5호선', s5), ('8호선', s8)):
        if cat == '아파트' and sx and sx['name'].removesuffix('역') not in names and sx['name'] not in names and sx['distance_m'] <= 920:
            stt = (stt + ' · ' if stt else '') + f"{ln} {E(sx['name'].removesuffix('역'))} {sx['walk_min']}분"
    if s: L.append(kv('🎯', ' · '.join(s)))
    if stt: L.append(kv('🚇', stt))   # 2026-11-26 사용자 요청: 시세 줄에 붙이면 어중간하게 줄바꿈돼서 역은 따로 한 줄
    if cat == '오피스텔':
        inc = v.get('income') or {}
        if inc.get('est_monthly_rent_manwon'):
            b = ' · 같은 건물 다른 평형 기준' if '같은 건물' in (inc.get('rent_basis') or '') else ''
            L.append(f"월세 시세 약 {inc['est_monthly_rent_manwon']}만원 <span class=\"g\">(보증금 1,000만 기준 추정{b})</span>")
        pb = v.get('payback')
        if pb and not pb.get('error') and pb.get('years'):
            L.append(f"📈 월세 {pb['monthly_rent_manwon']}만 × 약 {pb['years']:.1f}년({pb['months']}개월)이면 50% 가격 {pb['price_manwon'] / 1e4:.2f}억 <span class=\"g\">(대출·세금·비용 제외 단순 계산)</span>")
    gw = gap_short(v)
    if gw: L.append(f'<span class="warn s">{gw}</span>')
    nd = v.get('nodanji')
    if nd and nd.get('appr_based'):   # 같은 면적 실거래 3건 이하 → 여러 근거를 섞은 대략 예측 (2026-11-30 감정가 → 2026-12-01 섞기)
        only_appr = (nd.get('basis') or '') in ('', '감정가')
        L.append(f'<span class="warn s">⚠ 대략 예측 — 리치고 단지·같은 면적 실거래가 부족해 '
                 + ('법원 감정가(시군구 시세 보정)를 시세로 씀' if only_appr else f'근거를 섞어 시세 추정: {E(nd.get("basis") or "")}')
                 + ' · 백테스트 평균 오차 약 ' + ('8~9%' if only_appr else '7~9%') + ' (일반 물건 약 4.7%) · 주변 시세 직접 확인</span>')
    elif nd:   # 2026-11-30: 리치고 단지 없음 → 국토부 실거래로만 시세
        lt = nd.get('last_trade') or {}
        low_w = ' · 시세가 최저가보다 낮게 잡힘 — 실거래가 오래됐거나 층·동 차이일 수 있어요' if (v.get('model_sise_eok') or 0) < (v.get('low_manwon') or 0) / 1e4 else ''
        L.append(f'<span class="warn s">⚠ 리치고 단지 없음 — 국토부 실거래 {nd.get("n12")}건({E(nd.get("basis") or "")})만으로 시세 추정'
                 + (f' · 최근 {lt.get("date")} {lt.get("price", 0) / 1e8:.2f}억({lt.get("area")}㎡)' if lt else '') + f' · 일반 물건보다 오차 큼{low_w}</span>')
    sa = v.get('small_danji_adj') or {}
    if sa.get('applied'):
        L.append('<span class="g s">🏘 소규모 단지(300세대 미만) −3% 보정 적용</span>')
    ri = v.get('round_info') or {}
    if ri.get('stale'):   # 2026-12-09 사용자 요청 (센트라스): 오래된 유찰·매각 취소 이력 → 유찰 상한 끔
        why = [f"직전 유찰 {E(ri.get('last_fail') or '')} ({(ri.get('gap_days') or 0) // 30}개월 전)"]
        if ri.get('sold_after'): why.append('그 뒤 ' + E(', '.join(ri['sold_after'])) + ' 매각')
        if ri.get('cancel'): why.append(E(', '.join(x.split(' ', 1)[-1] for x in ri['cancel'])))
        L.append('<span class="warn">⏳ 오래된 유찰·매각취소 이력 — ' + ' · '.join(why)
                 + ' · 최저가가 지금 시세보다 낮게 굳어 있어 유찰 상한 없이 예측, 경쟁 많을 수 있음</span>')
    if (v.get('risk') or {}).get('resale'):
        L.append('<span class="s">🔁 재매각 물건 — 이전 낙찰자 잔금 미납 · 보증금(보통 20%)·사유 확인 · 모델은 일반 물건 기준이라 참고용</span>')
    body = ''.join(x if x.startswith('<div') else f'<div>{x}</div>' for x in L)
    body += '<div class="sec">' + bidder_table(v, seoul) + '</div>'
    body += '<div class="sec s">' + '<br>'.join(rights(v, seoul)) + '</div>'   # 상세 링크는 권리 마지막 줄 (2026-11-25)
    idattr = f' id="{cid}"' if cid else ''
    p50 = (v.get('bid_by_prob_eok') or {}).get('50%')   # 캘린더 요약 줄용 (2026-11-22): 사건번호 · 종합 50% 예상 낙찰가
    extra = f' data-case="{E(case)}"' + (f' data-p50="{p50:.2f}"' if p50 else '') + fattrs(v.get('low_manwon'), v.get('area')) \
        + (f' data-unit="{E(ut)}"' if ut else '')   # 2026-12-03: 같은 사건 묶음 안 호실 줄
    return f'<div class="card"{idattr} data-d="{bd}" data-gu="{E(gu)}"{extra}>{body}</div>'


def tracked_past(today, pred_dir, days=14):
    """추적했던 물건 = 기일 전 예측 파일에서 웹페이지에 표시됐던(keep) 물건, 기일이 최근 days일 안에 지난 것 (2026-11-08 사용자 요청).
    반환 {'키|기일': 기일 전 마지막 예측 항목}."""
    lo = (datetime.strptime(today, '%Y-%m-%d') - timedelta(days=days)).strftime('%Y-%m-%d')
    out, shown = {}, set()
    try:
        fs = sorted(f for f in os.listdir(pred_dir) if re.fullmatch(r'\d{4}-\d{2}-\d{2}\.json', f))
    except Exception:
        return {}
    for fn in fs:
        if fn[:10] < (datetime.strptime(lo, '%Y-%m-%d') - timedelta(days=21)).strftime('%Y-%m-%d'): continue
        try:
            items = json.load(open(os.path.join(pred_dir, fn), encoding='utf-8'))['items']
        except Exception:
            continue
        for k, it in items.items():
            bd = it.get('bidding_date') or ''
            if not (lo <= bd < today) or fn[:10] > bd: continue
            rid = f'{k}|{bd}'
            it = dict(it, category=it.get('category') or '아파트')   # 초기 예측 파일은 아파트에 category 없음
            if keep(it): shown.add(rid)
            out[rid] = dict(it, pred_date=fn[:10])
    # 2026-11-17: 권리 판정 전 파일(10/31~11/1)에서 한 번 표시됐어도, 기일 전 마지막 예측이 숨김(지분매각 등)이면 뺀다
    def hidden(v):
        return (v.get('risk') or {}).get('decision') == 'hide' or (v.get('appr_vs_sise') is not None and v['appr_vs_sise'] < 0.6)
    return {rid: v for rid, v in out.items() if rid in shown and not hidden(v)}


def card_id(aid, bd):
    return f'p-{aid}-{bd}'


def results_all():
    try:
        return json.load(open(os.path.join(HERE, 'predictions', 'results.json'), encoding='utf-8'))
    except Exception:
        return None


def results_14d(today, RS=None, tracked=None):
    """predictions/results.json 최근 14일 (같은 물건은 매각 우선·최신 기일 하나). tracked 가 있으면 추적했던 물건만."""
    if RS is None: RS = results_all()
    if RS is None:
        return None
    R = RS.values()
    t = datetime.strptime(today, '%Y-%m-%d')
    lo = (t - timedelta(days=14)).strftime('%Y-%m-%d')
    best = {}
    for r in R:
        if not (lo <= r['bidding_date'] < today): continue
        if tracked is not None and f"{r['key']}|{r['bidding_date']}" not in tracked: continue
        r = dict(r); r['category'] = r.get('category') or '아파트'
        b = best.get(r['key'])
        if b is None or (r['status'] == '매각', r['bidding_date']) > (b['status'] == '매각', b['bidding_date']):
            best[r['key']] = r
    # 추적했는데 결과가 아직 없는 물건(기일 변경·결과 미수집)도 성적표에 '결과 미확인'으로 (2026-11-08: 기일 지남 칸과 건수 맞춤)
    for rid, v in (tracked or {}).items():
        k, bd = rid.rsplit('|', 1)
        if k in best or not (lo <= bd < today): continue
        p = (v.get('bid_by_prob_eok') or {}).get('50%')
        if not isinstance(p, (int, float)): continue
        best[k] = dict(key=k, bidding_date=bd, category=v.get('category') or '아파트', status='결과 미확인',
                       bid_by_prob_manwon={'50%': p * 1e4}, danji_name=v.get('danji_name'), area=v.get('area'),
                       auction_id=v.get('auction_id'), expected_bidders=None)
    return list(best.values())


def retrain_line(today):
    try:
        x = json.load(open(os.path.join(HERE, 'predictions', 'retrain_log.json')))[-1]
        d = datetime.strptime(x['date'], '%Y-%m-%d')
    except Exception:
        return ''
    if (datetime.strptime(today, '%Y-%m-%d') - d).days > 14: return ''
    if not x.get('apt_added') and not x.get('ot_added'):
        return f'🔄 {d.month}/{d.day} 재학습 확인 · 새 낙찰 사례 없음 (모델 그대로)'
    return (f"🔄 {d.month}/{d.day} 모델 재학습 · 아파트 +{x['apt_added']}건 (오차 {x['apt_mape_before']}% → {x['apt_mape_after']}%) · "
            f"오피스텔 +{x['ot_added']}건 (오차 {x['ot_mape_before']}% → {x['ot_mape_after']}%)")


def pct_sub(x, s, t=None):
    """시세 대비 % — 아파트는 M 과 실거래(t) 두 기준을 함께 (2026-11-10 사용자 요청)."""
    if not (x and s): return ''
    if not t: return f'<br><span class="sub">({x / s * 100:.1f}%)</span>'
    return f'<br><span class="sub">M {x / s * 100:.1f}%<br>실 {x / t * 100:.1f}%</span>'


def scorecard(rows, cat, tracked=None):
    tracked = tracked or {}
    rows = sorted([r for r in rows if r['category'] == cat], key=lambda r: r['bidding_date'], reverse=True)
    if not rows: return '<p class="g">최근 14일 추적 물건 결과 없음</p>'
    def bb_of(r):
        it = tracked.get(f"{r['key']}|{r['bidding_date']}") or {}
        return (r.get('rescored_pred') or {}).get('by_bidders') or it.get('by_bidders') or {}
    # 2026-11-29 A안: 구간 = 카드 ▶ 예상 인원 줄(50% = 추천가) 기준으로 다시 계산
    rows = [dict(r) for r in rows]; sold = [r for r in rows if r.get('status') == '매각' and r.get('diff_pct') is not None]
    for r in sold:
        pr = exp_prices(r['category'], bb_of(r), r['bid_by_prob_manwon']['50%'], r.get('expected_bidders'))
        if pr and all(f'{q}%' in pr for q in (40, 45, 50, 55, 60)): r['band'] = band_in(r['actual_manwon'], pr)
    out = []
    if sold:
        err = sum(abs(r['diff_pct']) for r in sold) / len(sold)
        w5 = sum(1 for r in sold if abs(r['diff_pct']) <= 5)
        mid = sum(1 for r in sold if (r.get('band') or '') not in ('', '60% 초과', '최저가 단일') and not (r.get('band') or '').startswith('40% 미만'))
        out.append(f'<div class="g s">낙찰 {len(sold)}건 · 평균 오차 {err:.1f}% · ±5% 안 {w5}건 · 40~60% 구간 안 {mid}건</div>')
        rp = lambda r: r['rec_won'] / 1e4 if r.get('rec_won') else r['bid_by_prob_manwon']['50%']   # 2026-11-30 추천가 기준
        mt = [(r['actual_manwon'], r['sise_manwon'], r['trade_manwon'], rp(r)) for r in sold if r.get('sise_manwon') and r.get('trade_manwon')]
        if mt:   # 2026-11-10 사용자 요청: M 시세 vs 실거래 기준 비교
            md_ = lambda xs: sorted(xs)[len(xs) // 2] if len(xs) % 2 else sum(sorted(xs)[len(xs) // 2 - 1:len(xs) // 2 + 1]) / 2
            out.append(f'<div class="g s">시세 대비 중앙값({len(mt)}건) · 실제 낙찰가 M {md_([a / s for a, s, t, p in mt]) * 100:.1f}% / 실거래 {md_([a / t for a, s, t, p in mt]) * 100:.1f}%'
                       f' · 추천가 M {md_([p / s for a, s, t, p in mt]) * 100:.1f}% / 실거래 {md_([p / t for a, s, t, p in mt]) * 100:.1f}%</div>')
        mk = [(r['actual_manwon'], r['kb_manwon'], rp(r)) for r in sold if r.get('kb_manwon')]
        if mk:   # 2026-11-17 사용자 요청: KB 시세 기준도
            md_ = lambda xs: sorted(xs)[len(xs) // 2] if len(xs) % 2 else sum(sorted(xs)[len(xs) // 2 - 1:len(xs) // 2 + 1]) / 2
            out.append(f'<div class="g s">KB 시세 대비 중앙값({len(mk)}건) · 실제 낙찰가 {md_([a / k for a, k, p in mk]) * 100:.1f}% · 추천가 {md_([p / k for a, k, p in mk]) * 100:.1f}%</div>')
    # 2026-11-11 물건마다 두 행(종합 / 인원 줄) → 2026-11-29 A안으로 한 행 (종합 = ▶ 줄 50%)
    t = ['<table class="sc"><col style="width:23%"><col style="width:11%"><col style="width:26%"><col style="width:13%"><col style="width:16%"><col style="width:11%">',
         '<tr><th>물건</th><th>기준</th><th>추천가<br><span class="sub">1원 단위</span></th><th>차이</th><th>실제<br><span class="sub">낙찰</span></th><th>인원<br><span class="sub">실제</span></th></tr>']

    def pc(x, s, tr, kb=None):   # 시세 대비 % (M · 실 · KB 각 한 줄, KB 는 2026-11-17)
        if not (x and s): return ''
        return f'<div class="sub">M {x / s * 100:.1f}%' + (f'<br>실 {x / tr * 100:.1f}%' if tr else '') + (f'<br>KB {x / kb * 100:.1f}%' if kb else '') + '</div>'

    def dcell(v):
        if v is None: return '<span class="sub">-</span>'
        c = '#FF6B6B' if v > 0 else '#6FA8FF'
        return f'<b style="color:{c}">{v:+.1f}%</b>'

    for i, r in enumerate(rows):
        rid = f"{r['key']}|{r['bidding_date']}"
        it = tracked.get(rid) or {}
        sise = r.get('sise_manwon') or (base_sise(it) or 0) * 1e4 or None
        tr_ = r.get('trade_manwon') if r['category'] == '아파트' else None
        kb_ = r.get('kb_manwon') or (it.get('kb') or {}).get('manwon')
        rw = r.get('rec_won') or shown_rec_won(r.get('bid_by_prob_manwon'), r['key'], r['bidding_date'])   # 2026-11-30: 1원 단위 추천가 기준
        p50m = rw / 1e4 if rw else r['bid_by_prob_manwon']['50%']; p50 = p50m / 1e4
        star = '<sup>*</sup>' if r.get('rescored') else ''
        d = datetime.strptime(r['bidding_date'], '%Y-%m-%d')
        sold_ = r.get('status') == '매각' and r.get('actual_manwon')
        b = r.get('bidders'); x = r.get('expected_bidders')
        bb = bb_of(r)
        lab = exp_row(r['category'], x if x is not None else bb.get('expected_bidders'), bb)
        d1 = (r.get('diff_pct') or 0) if sold_ else None
        # 2026-11-29 A안: ▶ 예상 인원 줄 50% = 추천가 → 물건마다 한 줄 (기준 칸 = 예상 인원 구간)
        tg = E(row_label(r['category'], lab, bb)) if lab else '추천가'
        bd_ = f'<div class="sub">{E(r["band"])}</div>' if sold_ and r.get('band') else ''
        won_ = f'<div class="sub won">{rw:,}원</div>' if rw else ''
        lines = [(tg, f'<b>{p50:.2f}</b>{star}' + won_ + pc(p50m, sise, tr_, kb_), dcell(d1) + bd_)]
        act = (f'<b class="big">{r["actual_manwon"] / 1e4:.2f}</b>' + pc(r['actual_manwon'], sise, tr_, kb_)) if sold_ else f'<span class="sub">{E(r.get("status") or "결과대기")}</span>'
        if r.get('source') == '법원': act += '<div class="sub">(법원 확인)</div>'
        ppl = f'<b class="big">{b if b is not None else "-"}</b><div class="sub">예상<br>{f"{x}명" if x is not None else "-"}</div>'
        aid = r.get('auction_id') or it.get('auction_id')
        nm = E(r.get('danji_name') or '')
        nm = f'<a href="#{card_id(aid, r["bidding_date"])}">{nm}</a>' if aid and it else nm
        name = f'{nm}<div class="sub">{E(r["key"].replace("[1]", ""))}<br>{r.get("area")}㎡<br><b>{d.month}/{d.day}</b></div>'
        n = len(lines); z = ' z' if i % 2 else ''
        for j, (tg, pv, dv) in enumerate(lines):
            first = j == 0
            lead = (f'<td class="nm" rowspan="{n}">{name}</td>' if first else '')
            tail = (f'<td rowspan="{n}">{act}</td><td rowspan="{n}">{ppl}</td>' if first else '')
            cls = ('top' if first else 'mid') + (' end' if j == n - 1 else '') + z
            t.append(f'<tr class="{cls}">{lead}<td><span class="tg">{tg}</span></td><td>{pv}</td><td>{dv}</td>{tail}</tr>')
    t.append('</table>')
    out.append(''.join(t))
    out.append('<div class="g s">추적했던 물건(기일 전 웹페이지에 표시된 물건)만 · 물건 이름을 누르면 위 \'기일 지남\' 카드로 이동 · '
               '예측 = 카드에 보여준 1원 단위 추천가(50%, ▶ 예상 인원 줄, 기준 칸 = 예상 인원 구간 · 11/30 이전 기록은 같은 계산식으로 다시 계산) · 차이 = 실제 ÷ 추천가 − 1 (빨강 = 실제가 더 높음, 파랑 = 더 낮음) · '
               '구간 = 실제 낙찰가가 ▶ 줄 확률표(40~60%)의 어디에 있었는지 · '
               'M = 모델 시세 대비, 실 = 예측 당시 층 보정 실거래 12개월 가중 평균 대비(오피스텔은 리치고), '
               'KB = KB부동산 매매 일반가 대비(예측 당시 값, 없으면 기일 달 KB 월별 시세) · '
               '<sup>*</sup> = 11/5 이전(리치고 시세) 예측을 11/8 현재 M 시세 모델로 다시 계산한 값(사후 계산)</div>')
    return ''.join(out)


CSS = """
:root{--bg:#ffffff;--fg:#1d1d1f;--mut:#777;--bd:#888}
@media (prefers-color-scheme:dark){:root{--bg:#121212;--fg:#ececec;--mut:#9a9a9a;--bd:#666}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font-family:'Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR',sans-serif;font-size:14px;line-height:1.55}
.wrap{max-width:600px;margin:0 auto;padding:12px 16px 40px}
h1{font-size:19px;margin:6px 0 2px} .meta{color:var(--mut);font-size:12px;margin-bottom:10px}
.nav{position:sticky;top:0;background:var(--bg);padding:8px 0 6px;z-index:2;border-bottom:1px solid var(--bd)}
.nav a{color:var(--fg);text-decoration:none;white-space:nowrap}
.nav b{font-weight:600;opacity:.75;font-size:12px}
.tabs{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none}
.tabs::-webkit-scrollbar{display:none}
.tab{flex:1 0 auto;white-space:nowrap;text-align:center;border:1px solid var(--bd);border-radius:10px;padding:7px 4px;font-size:14px;font-weight:bold}
.tab.on{background:#1a73e8;border-color:#1a73e8;color:#fff!important}
.tab.on b{opacity:.9}
.subs{display:flex;gap:6px;overflow-x:auto;padding-top:7px;scrollbar-width:none}
.subs::-webkit-scrollbar{display:none}
.sub-t{border:1px solid var(--bd);border-radius:16px;padding:4px 11px;font-size:13px}
.sub-t.on{border-color:#1a73e8;color:#1a73e8!important;font-weight:bold}
.js .subs{display:none} .js .subs.on{display:flex}
.js .pane,.js .mainh,.js .pane-note{display:none} .js .pane.on,.js .pane-note.on{display:block}
.dchips{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;margin:0 0 10px;padding:7px 0;
 position:sticky;top:var(--navh,88px);z-index:1;background:var(--bg);border-bottom:1px solid var(--bd)}
.dchips::-webkit-scrollbar{display:none}
.dchips a{border:1px dashed var(--bd);border-radius:12px;padding:2px 9px;font-size:12px;color:var(--fg);text-decoration:none;white-space:nowrap}
.dchips a.on{border-style:solid;border-color:#1a73e8;color:#1a73e8;font-weight:bold}
.dh{font-size:13px;color:var(--mut);margin:14px 0 6px;scroll-margin-top:calc(var(--stk,130px) + 6px);border-left:3px solid #1a73e8;padding-left:7px}
.pane{scroll-margin-top:110px}
h2{font-size:19px;margin:22px 0 6px;padding-bottom:4px;border-bottom:2px solid var(--bd)}
h3{font-size:15px;margin:16px 0 8px}
.card{border:1px solid var(--bd);border-radius:10px;padding:12px 14px;margin-bottom:12px;overflow:hidden;scroll-margin-top:calc(var(--stk,130px) + 6px)}
.card:target{outline:3px solid #1a73e8}
.t{font-weight:bold;font-size:15px} .hh{font-weight:normal;color:var(--mut);font-size:12px}
.g{color:var(--mut)} .s{font-size:12px} .n{font-weight:normal;font-size:13px}
.warn{color:#d93025;font-size:12px}
.sec{margin-top:10px}
table{border-collapse:collapse;width:100%;max-width:560px;table-layout:fixed;margin:8px 0;font-size:14px;text-align:center;background:#000;color:#fff;border:2px solid #fff}
th,td{background:#000;color:#fff;border:1px solid #fff;padding:9px 2px}
td.lab,th:first-child{white-space:nowrap} td.hi{font-weight:bold;background:#333} td.nr{background:#262626}
td.lab{white-space:normal;word-break:keep-all}
.kv{display:grid;grid-template-columns:22px 1fr;gap:0 2px;line-height:1.45;margin:2px 0}
tr.rec td{background:#0f3d24;border-top:2px solid #2ecc71} tr.rec .rb{font-size:18px;font-weight:bold;letter-spacing:.3px;color:#fff} tr.rec .failx{color:#ffcf5c;font-weight:bold;font-size:13px;margin-bottom:2px} td.good,td.hi.good{background:rgba(46,204,113,0.35)}
a{color:#1a73e8}
.sub{font-size:11px;color:#BBBBBB}
table.sc{font-size:12.5px;border:1px solid #555;line-height:1.35}
table.sc th{background:#1f2a36;border:0;border-bottom:2px solid #6FA8FF;padding:8px 3px;font-size:12.5px;white-space:normal}
table.sc td{border:0;padding:7px 3px;vertical-align:middle;overflow-wrap:anywhere}
table.sc tr.end td,table.sc td[rowspan]{border-bottom:1px solid #444}
table.sc tr.mid td{border-top:1px dashed #333}
table.sc tr.z td{background:#161616}
table.sc td.nm{text-align:left;padding-left:6px}
table.sc td.nm a{font-weight:bold;color:#8AB4F8;text-decoration:none}
table.sc .tg{display:inline-block;font-size:10.5px;color:#ddd;background:#2b2b2b;border-radius:4px;padding:1px 5px;white-space:nowrap}
table.sc .big{font-size:14.5px}
table.sc .won{white-space:nowrap;overflow-wrap:normal;font-size:10.5px;letter-spacing:-.2px}
.foot{color:var(--mut);font-size:12px;margin-top:24px;line-height:1.7}
.foot summary{cursor:pointer;padding:8px 10px;border:1px dashed var(--line,#ccc);border-radius:8px;font-weight:600}
.foot .footb{margin-top:8px}.lz{padding:16px 0}
.new{color:#d93025;font-size:12px;font-weight:bold}
.fbar{display:flex;gap:8px;align-items:center;padding:10px 0 4px}
.fsub{font-size:13px;margin:6px 0 2px} .fsub a{font-size:12px;margin-left:6px}
.frng input.eo{width:46px;padding:4px 4px} .frng input.ch{width:36px;padding:4px 4px} .frng{white-space:nowrap}
.frng{font-size:13px;margin:4px 0} .frng input{width:84px;padding:4px 6px;border:1px solid var(--bd);border-radius:8px;background:var(--bg);color:var(--fg);font-size:14px}
.ctag{font-size:11px;color:var(--mut);margin-bottom:2px}
.fbar button,.fact button{border:1px solid var(--bd);background:var(--bg);color:var(--fg);border-radius:16px;padding:4px 11px;font-size:13px;cursor:pointer}
.fbar button.on{border-color:#1a73e8;background:#1a73e8;color:#fff}
#fsum{flex:1;min-width:0;font-weight:bold}
#fpanel{border:1px solid var(--bd);border-radius:10px;padding:8px 10px;margin:4px 0 10px}
.fl{font-size:12px;font-weight:bold;margin:6px 0 4px}
.fchips{display:flex;flex-wrap:wrap;gap:6px}
.fchips button{border:1px dashed var(--bd);background:var(--bg);color:var(--fg);border-radius:14px;padding:3px 10px;font-size:13px;cursor:pointer}
.fchips button.on{border-style:solid;border-color:#1a73e8;color:#1a73e8;font-weight:bold}
.fchips button i{font-style:normal;opacity:.6;font-size:11px;margin-left:3px}
.fchips button.ftab{border-style:solid;opacity:.75} .fchips button.ftab.vis{opacity:1;color:#1a73e8}
.fchips button.ftab.on{background:#1a73e8;border-color:#1a73e8;color:#fff;opacity:1;font-weight:bold}
.fon{display:block;font-size:13px;margin:8px 0 2px;font-weight:bold} #fbody.off{opacity:.4;pointer-events:none}
.fact{display:flex;gap:8px;margin-top:10px} #fok{border-color:#1a73e8;background:#1a73e8;color:#fff}
.fempty{color:var(--mut);padding:10px 0}
.cal{margin:4px 0 16px}
.cal-hd{display:flex;align-items:center;justify-content:center;gap:18px;margin:6px 0 10px}
.cal-hd b{font-size:22px;letter-spacing:1px}
.cal-hd button{width:32px;height:32px;border-radius:50%;border:0;background:#1a73e8;color:#fff;font-size:18px;cursor:pointer}
.cal-hd button:disabled{background:#c9c9c9;opacity:.5;cursor:default}
.cal-past{display:block;width:100%;border:1px dashed var(--bd);background:var(--bg);color:var(--mut);border-radius:8px;padding:6px;font-size:13px;margin-bottom:8px;cursor:pointer}
.cal-wk{display:grid;grid-template-columns:repeat(5,1fr);text-align:center;background:rgba(128,128,128,.12);padding:9px 0;font-size:14px;color:var(--mut)}
.cal-row{display:grid;grid-template-columns:repeat(5,1fr);text-align:center}
.cal-d{padding:10px 0 8px;cursor:pointer;border:1px solid transparent;border-bottom:0;border-radius:6px 6px 0 0;user-select:none}
.cal-d .dn{font-size:19px}
.cal-d .dc{font-size:12.5px;color:var(--mut);margin-top:2px}
.cal-d.has .dc b{color:#1a73e8}
.cal-d.past{opacity:.45}
.cal-d.empty{cursor:default}
.cal-d.today .dn{color:#1a73e8;font-weight:bold}
.cal-d.sel{border-color:var(--bd);background:var(--bg);position:relative;top:1px;z-index:1;opacity:1}
.cal-d.sel .dn,.cal-d.sel .dc{font-weight:bold;color:var(--fg)}
.cal-open{border:1px solid var(--bd);border-radius:0 0 8px 8px;padding:12px 10px 4px;margin-bottom:8px}
.cal-open h4{margin:0 0 6px;font-size:15px}
.cal-sum{display:flex;align-items:center;gap:8px;padding:10px 2px;border-top:1px solid rgba(128,128,128,.25);cursor:pointer;font-size:15px}
.cal-open h4+.cal-sum{border-top:0}
.cal-sum .ic{font-size:11.5px;font-weight:bold;padding:2px 6px;border-radius:6px;white-space:nowrap;flex:none;align-self:center;border:1px solid}
.cal-sum .ic.apt{color:#1a73e8} .cal-sum .ic.ot{color:#8e44ad} .cal-sum .ic.shop{color:#d35400} .cal-sum .ic.bldg{color:#16a085}
.cal-sum .nm{flex:1;min-width:0;overflow-wrap:break-word;word-break:keep-all;line-height:1.35}
.cal-sum .sb{display:block;color:var(--mut);font-size:12px;font-weight:normal}
.cal-sum .pr{font-size:13px;white-space:nowrap;text-align:right}
.cal-sum .pr small{display:block;color:var(--mut);font-size:11.5px}
.cal-sum .ar{color:var(--mut);transition:transform .15s}
.cal-sum.on .ar{transform:rotate(180deg)}
.cal-sum.on .nm{font-weight:bold}
.cal-sum .nw{font-style:normal;background:#e8453c;color:#fff;font-size:10px;border-radius:4px;padding:1px 4px;margin-right:5px;vertical-align:2px}
.cal-open .card{margin:0 0 12px}
.cal-sum .gn{font-style:normal;font-weight:bold;font-size:11.5px;color:#1a73e8;border:1px solid #1a73e8;border-radius:10px;padding:0 6px;margin-left:6px;vertical-align:1px;white-space:nowrap}
.cal-grp{border-left:3px solid rgba(26,115,232,.35);margin:0 0 8px 6px;padding-left:8px}
.cal-sum.unit{font-size:14px;padding:8px 2px}
.cal-rg{display:flex;align-items:center;gap:6px;padding:10px 4px;border-top:1px solid var(--bd);cursor:pointer;font-size:15px}
.cal-rg i{font-style:normal;color:var(--mut);font-size:13px;flex:1}
.cal-rg .ar{color:var(--mut);transition:transform .15s} .cal-rg.on .ar{transform:rotate(180deg)}
"""

JS = """
function DDAY(root){var t=new Date();var k=new Date(t.getTime()+9*3600e3);var today=Date.UTC(k.getUTCFullYear(),k.getUTCMonth(),k.getUTCDate());
root.querySelectorAll('.dday').forEach(function(e){var p=e.getAttribute('data-d').split('-');var d=Date.UTC(+p[0],+p[1]-1,+p[2]);
var n=Math.round((d-today)/864e5);e.textContent=n>0?('D-'+n):(n==0?'D-day':'기일 지남');});}DDAY(document);
(function(){ /* 탭: 아파트·오피스텔·성적표 → 하위 칸 (2026-11-12) */
var D=document,R=D.documentElement;R.classList.add('js');
function $$(s){return Array.prototype.slice.call(D.querySelectorAll(s));}
function save(k,v){try{localStorage.setItem(k,v);}catch(e){}}
function load(k){try{return localStorage.getItem(k);}catch(e){return null;}}
function showPane(pid,noSave){var p=D.getElementById(pid);if(!p)return;var m=p.getAttribute('data-main');
 $$('.tab').forEach(function(t){t.classList.toggle('on',t.getAttribute('data-main')==m);});
 $$('.subs').forEach(function(s){s.classList.toggle('on',s.getAttribute('data-main')==m);});
 $$('.pane').forEach(function(x){x.classList.toggle('on',x===p);});
 $$('.pane-note').forEach(function(x){x.classList.toggle('on',x.getAttribute('data-main')==m);});
 $$('.sub-t').forEach(function(s){s.classList.toggle('on',s.getAttribute('data-pane')==pid);});
 if(p.classList.contains('lazy'))LOADALL();
 if(!noSave){save('pane-'+m,pid);save('main',m);}setH();}
/* 날짜 칸 고정 (2026-11-12): 메뉴 높이 → --navh, 메뉴+날짜칸 → --stk, 지금 보는 날짜 칩 강조 */
function setH(){var n=D.querySelector('.nav');var nh=n?n.offsetHeight:0;R.style.setProperty('--navh',nh+'px');
 var c=D.querySelector('.pane.on .dchips');R.style.setProperty('--stk',(nh+(c?c.offsetHeight:0))+'px');spy();}
function spy(){var c=D.querySelector('.pane.on .dchips');if(!c)return;var lim=c.getBoundingClientRect().bottom+12,cur=null;
 $$('.pane.on .dh').forEach(function(h){if(h.getBoundingClientRect().top<=lim)cur=h.id;});
 c.querySelectorAll('a').forEach(function(a){var on=a.getAttribute('href')=='#'+cur;if(on!=a.classList.contains('on')){a.classList.toggle('on',on);
  if(on&&a.scrollIntoView&&c.scrollWidth>c.clientWidth)c.scrollLeft=a.offsetLeft-c.clientWidth/2+a.offsetWidth/2;}});}
var tk=0;window.addEventListener('scroll',function(){if(!tk){tk=1;requestAnimationFrame(function(){tk=0;spy();});}},{passive:true});
window.addEventListener('resize',setH);
function firstPane(m){var k=load('pane-'+m);if(k&&D.getElementById(k))return k;var p=D.querySelector('.pane[id][data-main="'+m+'"]');return p&&p.id;}
/* 2026-12-08 사용자 요청: 지난 물건 카드 '상세 ↗' 옆 '📊 성적표 ↗' → 성적표의 그 물건 줄로 (성적표 물건명 → 카드의 반대) */
function scA(id){return id?D.querySelector('.pane a[href="#'+id+'"]'):null;}
function toScore(k,id){if(!scA(id))return;var a=D.createElement('a');a.href='#s-'+id;a.textContent='📊 성적표 ↗';
 var ds=k.querySelectorAll('a[target="_blank"]'),d=ds[ds.length-1];
 if(d){d.parentNode.insertBefore(a,d.nextSibling);d.parentNode.insertBefore(D.createTextNode(' · '),a);}
 else{var w=D.createElement('div');w.className='s';w.appendChild(a);k.appendChild(w);}}
function scoreGo(id){var a=scA(id);if(!a)return false;var p=a.closest('.pane[id]');if(p)showPane(p.id,true);
 var tr=a.closest('tr')||a;setTimeout(function(){tr.scrollIntoView({block:'start'});window.scrollBy(0,-(parseInt(getComputedStyle(R).getPropertyValue('--navh'))||0)-8);
  tr.style.outline='2px solid #F0B429';setTimeout(function(){tr.style.outline='';},2500);},0);return true;}
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href^="#s-p-"]');if(!a)return;e.preventDefault();e.stopPropagation();
 var h=a.getAttribute('href').slice(1);history.replaceState(null,'','#'+h);scoreGo(h.slice(2));},true);
function go(h,scroll){if(!h)return false;if(/^p-/.test(h))return calGo(h);if(/^s-p-/.test(h))return scoreGo(h.slice(2));var el=D.getElementById(h);if(!el)return false;
 var pm=el.getAttribute('data-main')||(el.closest&&el.closest('[data-main]')||{getAttribute:function(){return '';}}).getAttribute('data-main');
 if(pm&&pm!='my'&&pm!='score')return false;   /* 2026-12-03: 종류별 칸은 숨김 → 예전 주소(#apt-soon 등)는 캘린더로 */
 if(el.classList.contains('tab')||el.classList.contains('mainh')){var pid=firstPane(el.getAttribute('data-main')||h);if(pid)showPane(pid);window.scrollTo(0,0);return true;}
 var p=el.closest?el.closest('.pane[id]'):null;if(!p)return false;showPane(p.id);
 if(scroll){if(el===p)window.scrollTo(0,0);else setTimeout(function(){el.scrollIntoView();},0);}return true;}
$$('.tab').forEach(function(t){t.addEventListener('click',function(e){e.preventDefault();var pid=firstPane(t.getAttribute('data-main'));if(pid){showPane(pid);history.replaceState(null,'','#'+pid);}window.scrollTo(0,0);});});
$$('.sub-t').forEach(function(t){t.addEventListener('click',function(e){e.preventDefault();var pid=t.getAttribute('data-pane');showPane(pid);history.replaceState(null,'','#'+pid);window.scrollTo(0,0);});});
window.addEventListener('hashchange',function(){go(location.hash.slice(1),true);});
/* 2026-12-07 사용자 요청: 성적표 물건명 → 캘린더의 그 기일·그 물건 줄로 이동해 펼침 (조건 밖 물건이어도 그 날 목록에 붙여 보여줌) */
var FORCE=null;
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href^="#p-"]');if(!a)return;e.preventDefault();
 var h=a.getAttribute('href').slice(1);history.replaceState(null,'','#'+h);calGo(h);});
function calGo(h){var run=function(){var el=D.getElementById(h),x=null;if(!el)return;SRC.forEach(function(s){if(s.e===el)x=s;});if(!x||!x.d)return;
  showPane('my-list',true);FORCE=x;SEL=x.d;YM=[+SEL.slice(0,4),+SEL.slice(5,7)-1];cal();
  var r=$$('#cal .cal-sum').filter(function(q){return q._e===el;})[0];if(!r){setH();return;}
  for(var p=r.parentNode;p&&p.id!='cal';p=p.parentNode)if(p.hidden){p.hidden=false;var hd=p.previousSibling;if(hd&&hd.classList)hd.classList.add('on');}
  if(!r.classList.contains('on'))r.click();setH();setTimeout(function(){r.scrollIntoView({block:'start'});window.scrollBy(0,-(parseInt(getComputedStyle(R).getPropertyValue('--navh'))||0)-8);},0);};
 if(D.getElementById(h)&&SRC.some(function(s){return s.e.id===h;}))run();else LOADALL().then(run);return true;}
/* 캘린더 탭 (2026-11-22, 예전 '내 조건'): 고른 종류·구의 물건을 매각기일 달력으로 → 날짜 누르면 한 줄 요약 → 요약 누르면 카드 */
var CATS=[['apt','🏢 아파트'],['ot','🏬 오피스텔'],['shop','🏪 상가'],['bldg','🏙 건물']];
var TD=new Date(Date.now()+9*3600e3).toISOString().slice(0,10);
function p2(n){return ('0'+n).slice(-2);}
/* 2026-12-01 사용자 요청: 조건을 종류(아파트·오피스텔·상가·건물)별로 따로 — F.c[종류] = {on, gus, lo, hi, amin, amax}
   (2026-11-30: 최저가(억)·전용면적(㎡) 범위, 빈 칸 = 제한 없음). 예전 저장 형식({cats, gus, lo, …})은 종류마다 같은 값으로 옮김 */
function blank(on){return {on:on,gus:[],lo:'',hi:'',amin:'',amax:''};}
function cp(o){return {on:!!o.on,gus:(o.gus||[]).slice(),lo:o.lo==null?'':o.lo,hi:o.hi==null?'':o.hi,amin:o.amin==null?'':o.amin,amax:o.amax==null?'':o.amax};}
var F={v:2,c:{}};CATS.forEach(function(c){F.c[c[0]]=blank(c[0]=='apt'||c[0]=='ot');});
try{var s=JSON.parse(load('myf')||'null');
 if(s&&s.v==2&&s.c)CATS.forEach(function(c){if(s.c[c[0]])F.c[c[0]]=cp(s.c[c[0]]);});
 else if(s&&s.cats)CATS.forEach(function(c){var k=c[0];F.c[k]=cp({on:!s.cats.length||s.cats.indexOf(k)>=0,gus:s.gus,lo:s.lo,hi:s.hi,amin:s.amin,amax:s.amax});});}catch(e){}
var SRC=[],GC={},tmp=null,ACT='apt';
function gusOf(k){return Object.keys(GC[k]||{}).sort();}
function scan(){SRC=[];CATS.forEach(function(c){$$('#'+c[0]+'-soon .card,#'+c[0]+'-later .card,#past-'+c[0]+' .card,#'+c[0]+'-nt .card,#'+c[0]+'-um .card').forEach(function(e){SRC.push({c:c[0],lab:c[1],e:e,d:e.getAttribute('data-d')||'',g:e.getAttribute('data-gu')||'',nt:!!e.closest('#'+c[0]+'-nt'),um:!!e.closest('#'+c[0]+'-um'),
 lw:parseFloat(e.getAttribute('data-low')),ar:parseFloat(e.getAttribute('data-area'))});});});   /* 2026-11-24: 실거래 없음(참고)도, 2026-11-30: 예측 없음(단지 못 찾음)도 캘린더에 */
GC={};CATS.forEach(function(c){GC[c[0]]={};});SRC.forEach(function(x){if(x.g&&x.d>=TD)GC[x.c][x.g]=(GC[x.c][x.g]||0)+1;});
 var CG=window.CFG_GUS||{};   /* 2026-11-30: 검색 설정 지역은 물건이 없어도 목록에 (2026-12-01: 종류별) */
 CATS.forEach(function(c){var k=c[0];(CG[k]||[]).concat(F.c[k].gus).forEach(function(g){if(!(g in GC[k]))GC[k][g]=0;});});}
scan();
function isGG(g){return g.indexOf('시')>=0||g.indexOf('군')==g.length-1;}   /* 경기 = '성남시 수정구'·'과천시' 등, 서울 = '강남구' */
function chip(box,val,lab,n,sel){var b=D.createElement('button');b.type='button';b.innerHTML=lab+(n!=null?'<i>'+n+'</i>':'');b.setAttribute('data-v',val);
 b.classList.toggle('on',sel.indexOf(val)>=0);b.onclick=function(){var i=sel.indexOf(val);if(i>=0)sel.splice(i,1);else sel.push(val);b.classList.toggle('on',i<0);};box.appendChild(b);}
function grp(box,lab,gs,sel,cnt){if(!gs.length)return;var h=D.createElement('div');h.className='fsub';h.innerHTML='<b>'+lab+'</b> ';
 var all=D.createElement('a');all.href='#';all.textContent='전체 선택/해제';h.appendChild(all);box.appendChild(h);
 var w=D.createElement('div');w.className='fchips';box.appendChild(w);gs.forEach(function(g){chip(w,g,g,cnt[g],sel);});
 all.onclick=function(e){e.preventDefault();var on=gs.every(function(g){return sel.indexOf(g)>=0;});
  gs.forEach(function(g){var i=sel.indexOf(g);if(on&&i>=0)sel.splice(i,1);if(!on&&i<0)sel.push(g);});
  w.querySelectorAll('button').forEach(function(b){b.classList.toggle('on',!on);});};}
/* 2026-12-01: 종류 칸을 누르면 그 종류의 조건(보기 여부·지역·최저가·면적)을 따로 고침 — 다른 종류로 넘어갈 때 입력값은 그 종류에 저장 */
function stash(){if(!tmp)return;var o=tmp[ACT];o.lo=eokOf('lo');o.hi=eokOf('hi');
 ['amin','amax'].forEach(function(k){var v=D.getElementById('f'+k).value.trim();o[k]=(v===''||isNaN(+v))?'':String(+v);});}
function tabs(){var a=D.getElementById('fcat');a.innerHTML='';
 CATS.forEach(function(c){var k=c[0],n=SRC.filter(function(x){return x.c==k&&x.d>=TD;}).length,b=D.createElement('button');b.type='button';
  b.className='ftab'+(k==ACT?' on':'')+(tmp[k].on?' vis':'');b.innerHTML=(tmp[k].on?'✓ ':'')+c[1]+'<i>'+n+'</i>';
  b.onclick=function(){stash();ACT=k;paint();};a.appendChild(b);});}
function paint(){tabs();var o=tmp[ACT],lab=CATS.filter(function(c){return c[0]==ACT;})[0][1];
 D.getElementById('fon').checked=o.on;D.getElementById('fonl').textContent=lab+' 캘린더에 보기';
 var b=D.getElementById('fgu');b.innerHTML='';var gs=gusOf(ACT);
 grp(b,'서울',gs.filter(function(g){return !isGG(g);}),o.gus,GC[ACT]);grp(b,'경기',gs.filter(isGG),o.gus,GC[ACT]);
 ['lo','hi'].forEach(function(k){var v=o[k];D.getElementById('f'+k+'_e').value=v===''?'':Math.floor(+v+1e-9);
  var cc=v===''?0:Math.round((+v-Math.floor(+v+1e-9))*10);D.getElementById('f'+k+'_c').value=cc?cc:'';});
 ['amin','amax'].forEach(function(k){D.getElementById('f'+k).value=o[k];});
 D.getElementById('fbody').classList.toggle('off',!o.on);setH();}
function openP(){tmp={};CATS.forEach(function(c){tmp[c[0]]=cp(F.c[c[0]]);});
 if(!tmp[ACT].on){var f=CATS.filter(function(c){return tmp[c[0]].on;})[0];if(f)ACT=f[0];}
 D.getElementById('fpanel').hidden=false;paint();}
/* 2026-11-30 사용자 요청: 금액은 'N억 M천' 으로 입력 → 억 단위 소수(3억 4천 = 3.4) */
function eokOf(k){var e=D.getElementById('f'+k+'_e').value.trim(),c=D.getElementById('f'+k+'_c').value.trim();if(e===''&&(c===''||+c===0))return '';
 var v=(+e||0)+Math.min(9,Math.max(0,+c||0))/10;return String(Math.round(v*10)/10);}
function eokTxt(v){if(v==='')return '';var e=Math.floor(+v+1e-9),c=Math.round((+v-e)*10);return (e?e+'억':'')+(c?(e?' ':'')+c+'천':'')||'0';}
function inR(v,lo,hi){if(lo===''&&hi==='')return true;if(isNaN(v))return true;return (lo===''||v>=+lo)&&(hi===''||v<=+hi);}   /* 값이 없는 카드는 거르지 않음 */
function rngTxt(lo,hi,u){if(lo===''&&hi==='')return '';return (lo!==''?lo:'')+'~'+(hi!==''?hi:'')+u;}
function dl(d){var p=d.split('-');if(p.length<3)return '미정';var w='일월화수목금토'[new Date(Date.UTC(+p[0],+p[1]-1,+p[2])).getUTCDay()];return (+p[1])+'/'+(+p[2])+'('+w+')';}
var BY={},YM=null,SEL=null,SHOWPAST=false;
function esc(s){return s.replace(/[&<>"]/g,function(x){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[x];});}
function nmOf(c){var t=c.querySelector('.t');if(!t)return '';var q=t.cloneNode(true);q.querySelectorAll('.hh,.new').forEach(function(e){e.remove();});return q.textContent.split('·')[0].trim();}
/* 2026-12-03 사용자 요청: 접힌 줄에 가까운 역 — 카드의 🚇 줄 첫 역 ('교대 7분' / '교대역 도보 약 7분 (520m)' → '교대 7분') */
function stOf(c){var r='';Array.prototype.forEach.call(c.querySelectorAll('.kv'),function(k){var s=k.children;if(!r&&s.length>1&&s[0].textContent.indexOf('🚇')>=0)r=s[1].textContent;});
 if(!r)return '';var m=r.split('·')[0].trim().match(/^(.+?) (?:도보 약 )?(\\d+)분/);return m?m[1].replace(/역$/,'')+' '+m[2]+'분':'';}
function sumOf(x,unit){var c=x.e,t=c.querySelector('.t'),tx=c.textContent,nm=nmOf(c),tags=[];
 if(unit){var cs0=c.getAttribute('data-case')||'',no=cs0.match(/\\[(\\d+)\\]/);nm=c.getAttribute('data-unit')||(no?'물건 '+no[1]:nm);}
 var st=stOf(c);
 var sz=t&&(t.textContent.match(/전용 ([0-9.]+)㎡/)||t.textContent.match(/([0-9.]+)㎡/));
 if(!sz&&!isNaN(x.ar))sz=['전용 '+x.ar+'㎡',x.ar];
 if(x.nt)tags.push('🔍실거래 없음');if(x.um)tags.push(!c.getAttribute('data-p50')?'🔍예측 없음':tx.indexOf('⚠ 대략 예측')>=0?'🔍대략 예측':'🔍국토부 예측');if(tx.indexOf('✅ 정밀(낙찰 시)')>=0)tags.push('✅정밀(낙찰 시)');else if(tx.indexOf('✅ 정밀')>=0)tags.push('✅정밀');if(t&&t.textContent.indexOf('🛡 안전')>=0)tags.push('🛡안전');
 if(tx.indexOf('명세서 미공개')>=0&&tx.indexOf('📊 결과')<0)tags.push('📄명세서 미공개');
 if(tx.indexOf('오래된 유찰·매각취소')>=0)tags.push('⏳매각취소·오래된 유찰');   /* 2026-12-09 사용자 요청 (센트라스) */   /* 2026-12-07 사용자: 명세서 공개 전이면 입찰 피함 */
 var cs=c.getAttribute('data-case')||'',p5=c.getAttribute('data-p50');
 var sub=[unit?'':x.g].concat(sz?[(/전용/.test(sz[0])?'전용 ':'')+(+sz[1]).toFixed(1).replace(/\\.0$/,'')+'㎡']:[]).concat(st&&!unit?['🚇 '+st]:[]).concat(tags).filter(Boolean).join(' · ');
 var lo=tx.match(/최저가? ([0-9.]+억)/),pc=tx.match(/최저가 [0-9.]+억 [(]시세 대비 ([0-9]+)%/),pa=tx.match(/최저 [0-9.]+억 [(]([0-9]+)%[)]/);
 var rs=tx.match(/📊 결과: 매각 ([0-9.]+억)/),rd=tx.match(/예상[(]50%[)] 대비 ([-+][0-9.]+%)/),rx=tx.match(/📊 결과: *([가-힣]+(?: 전)?)/),R;
 var PE=p5?'예상 '+p5+'억':'';
 if(rs)R='<b>매각 '+rs[1]+'</b><small>'+[PE,rd?'대비 '+rd[1]:''].filter(Boolean).join(' · ')+'</small>';
 else if(rx)R='<b>'+esc(rx[1])+'</b><small>'+(PE||'결과')+'</small>';
 else R=(p5?'예상 <b>'+p5+'억</b>':lo?'최저 <b>'+lo[1]+'</b>':'')
  +'<small>'+[p5&&lo?'최저 '+lo[1]:'',pc?'시세 '+pc[1]+'%':pa?'감정 '+pa[1]+'%':''].filter(Boolean).join(' · ')+'</small>';
 return '<span class="ic '+x.c+'">'+x.lab.split(' ')[1]+'</span><span class="nm">'+(c.querySelector('.new')?'<i class="nw">N</i>':'')+esc(nm)
  +(cs?'<span class="sb">'+esc(cs)+'</span>':'')+'<span class="sb">'+esc(sub)+'</span></span><span class="pr">'+R+'</span><span class="ar">▾</span>';}
function cal(){var box=D.getElementById('cal');box.innerHTML='';var y=YM[0],m=YM[1],cur=y+'-'+p2(m+1),tm=TD.slice(0,7),ks=Object.keys(BY).sort();
 /* ‹ › 는 바로 앞·뒤 달로 이동 (물건 있는 달만 건너뛰면 11월 ‹ 가 1월로 튐), 물건이 있는 첫 달~마지막 달 범위 안에서만 */
 var MS=ks.map(function(k){return k.slice(0,7);}).concat([tm]).sort(),lo=MS[0],hi=MS[MS.length-1];
 function ymOf(n){var yy=y+Math.floor((m+n)/12),mm=((m+n)%12+12)%12;return yy+'-'+p2(mm+1);}
 var pm=ymOf(-1),nm=ymOf(1);
 function goM(s){YM=[+s.slice(0,4),+s.slice(5,7)-1];cal();setH();}
 var hd=D.createElement('div');hd.className='cal-hd';
 var pv=D.createElement('button');pv.type='button';pv.textContent='‹';pv.disabled=pm<lo;pv.onclick=function(){goM(pm);};
 var nx=D.createElement('button');nx.type='button';nx.textContent='›';nx.disabled=nm>hi;nx.onclick=function(){goM(nm);};
 var tt=D.createElement('b');tt.textContent=y+'.'+(m+1);hd.appendChild(pv);hd.appendChild(tt);hd.appendChild(nx);box.appendChild(hd);
 /* 주말 기일 물건이 있는 달만 토·일 칸도 (보통 법원 경매는 평일) */
 var wk=[],w=null,last=new Date(Date.UTC(y,m+1,0)).getUTCDate(),C7=ks.some(function(k){var g=new Date(k+'T00:00:00Z').getUTCDay();return k.slice(0,7)==cur&&(g==0||g==6);});
 for(var d=1;d<=last;d++){var ix=(new Date(Date.UTC(y,m,d)).getUTCDay()+6)%7;if(!C7&&ix>4)continue;
  if(!w){w=[];wk.push(w);for(var i=0;i<ix;i++)w.push(null);}else if(ix==0){w=[];wk.push(w);}w.push(y+'-'+p2(m+1)+'-'+p2(d));}
 /* 2026-12-07 사용자 요청: 지난 주 접기 없이 한 달 전체를 그대로 */
 var GT='repeat('+(C7?7:5)+',1fr)';
 var wh=D.createElement('div');wh.className='cal-wk';wh.style.gridTemplateColumns=GT;wh.innerHTML='<div>월</div><div>화</div><div>수</div><div>목</div><div>금</div>'+(C7?'<div>토</div><div>일</div>':'');box.appendChild(wh);
 wk.forEach(function(w){var row=D.createElement('div');row.className='cal-row';row.style.gridTemplateColumns=GT;box.appendChild(row);var hit=false;
  w.forEach(function(k){var c=D.createElement('div');if(!k){c.className='cal-d empty';row.appendChild(c);return;}
   var n=(BY[k]||[]).length;c.className='cal-d'+(n?' has':'')+(k<TD?' past':'')+(k==TD?' today':'')+(k==SEL?' sel':'');
   c.innerHTML='<div class="dn">'+k.slice(8)+'</div><div class="dc">('+(n?'<b>'+n+'</b>':'0')+'건)</div>';
   c.onclick=function(){SEL=k;cal();setH();};if(k==SEL)hit=true;row.appendChild(c);});
  if(hit)box.appendChild(openDay());});undated(box);}
function openDay(){var o=D.createElement('div');o.className='cal-open';var xs=BY[SEL]||[];
 if(FORCE&&FORCE.d==SEL&&xs.indexOf(FORCE)<0)xs=xs.concat([FORCE]);
 var h=D.createElement('h4');h.textContent=dl(SEL)+' · '+xs.length+'건'+(SEL<TD?' · 지난 기일':'');o.appendChild(h);
 if(!xs.length){var p=D.createElement('div');p.className='fempty';p.textContent='이 날은 조건에 맞는 경매가 없어요';o.appendChild(p);}
 rows(o,xs,SEL);return o;}
/* 2026-12-03 사용자 요청: 같은 사건(한 건물 여러 호실)은 한 줄로 묶고, 줄이 많은 날은 지역별로 접기 */
var FOLD=12,OPENRG={};
function one(box,x,unit){var r=D.createElement('div');r.className='cal-sum'+(unit?' unit':'');r.innerHTML=sumOf(x,unit);r._e=x.e;var k=x.e.cloneNode(true);k.removeAttribute('id');k.hidden=true;toScore(k,x.e.id);
 r.onclick=function(){k.hidden=!k.hidden;r.classList.toggle('on',!k.hidden);setH();};box.appendChild(r);box.appendChild(k);}
function nums(g,a){return g.map(function(x){return parseFloat(x.e.getAttribute(a));}).filter(function(v){return !isNaN(v);});}
function rg(a,nd,u){if(!a.length)return '';var lo=Math.min.apply(0,a),hi=Math.max.apply(0,a);return lo.toFixed(nd)+(hi-lo>=Math.pow(10,-nd)/2?'~'+hi.toFixed(nd):'')+u;}
function bundle(box,g){var x=g[0],c=x.e,cs=(c.getAttribute('data-case')||'').split('[')[0].trim(),st=stOf(c);
 var p5=nums(g,'data-p50'),lw=nums(g,'data-low'),ar=nums(g,'data-area');
 var sub=[x.g,ar.length?'전용 '+rg(ar,1,'㎡').replace(/\\.0(?=[~㎡])/g,''):'',st?'🚇 '+st:''].filter(Boolean).join(' · ');
 var R=(p5.length?'예상 <b>'+rg(p5,2,'억')+'</b>':lw.length?'최저 <b>'+rg(lw,2,'억')+'</b>':'')+'<small>'+(p5.length&&lw.length?'최저 '+rg(lw,2,'억'):'')+'</small>';
 var r=D.createElement('div');r.className='cal-sum grp';
 r.innerHTML='<span class="ic '+x.c+'">'+x.lab.split(' ')[1]+'</span><span class="nm">'+esc(nmOf(c))+'<i class="gn">'+g.length+'개 물건</i>'
  +(cs?'<span class="sb">'+esc(cs)+'</span>':'')+'<span class="sb">'+esc(sub)+'</span></span><span class="pr">'+R+'</span><span class="ar">▾</span>';
 var w=D.createElement('div');w.className='cal-grp';w.hidden=true;
 g.slice().sort(function(a,b){return (parseFloat(a.e.getAttribute('data-low'))||0)-(parseFloat(b.e.getAttribute('data-low'))||0);}).forEach(function(y){one(w,y,true);});
 r.onclick=function(){w.hidden=!w.hidden;r.classList.toggle('on',!w.hidden);setH();};box.appendChild(r);box.appendChild(w);}
function ent(box,g){if(g.length>1)bundle(box,g);else one(box,g[0]);}
var CI={apt:0,ot:1,shop:2,bldg:3};
function rows(o,xs,day){var es=[],gm={};
 xs.forEach(function(x){var k=(x.e.getAttribute('data-case')||'').split('[')[0].trim();k=k?x.c+'|'+k+'|'+x.d:'';if(k&&gm[k]){gm[k].push(x);return;}var g=[x];if(k)gm[k]=g;es.push(g);});
 es.sort(function(a,b){return (CI[a[0].c]-CI[b[0].c])||0;});
 if(es.length<=FOLD){es.forEach(function(g){ent(o,g);});return;}
 var by={},ks=[];es.forEach(function(g){var k=g[0].g||'기타';if(!by[k]){by[k]=[];ks.push(k);}by[k].push(g);});
 function cnt(k){return by[k].reduce(function(s,g){return s+g.length;},0);}
 ks.sort(function(a,b){return (isGG(a)-isGG(b))||(cnt(b)-cnt(a))||(a<b?-1:1);});
 var tg=D.createElement('button');tg.type='button';tg.className='cal-past';tg.textContent='지역 '+ks.length+'곳 · 모두 펼치기/접기';o.appendChild(tg);
 var bx=[];ks.forEach(function(k){var id=day+'|'+k,h=D.createElement('div');h.className='cal-rg'+(OPENRG[id]?' on':'');
  h.innerHTML='<b>'+(isGG(k)?'경기 ':k=='기타'?'':'서울 ')+esc(k)+'</b> <i>'+cnt(k)+'건</i><span class="ar">▾</span>';
  var w=D.createElement('div');w.hidden=!OPENRG[id];by[k].forEach(function(g){ent(w,g);});bx.push([h,w,id]);
  h.onclick=function(){w.hidden=!w.hidden;OPENRG[id]=!w.hidden;h.classList.toggle('on',!w.hidden);setH();};o.appendChild(h);o.appendChild(w);});
 tg.onclick=function(){var op=bx.some(function(b){return b[1].hidden;});bx.forEach(function(b){b[1].hidden=!op;OPENRG[b[2]]=op;b[0].classList.toggle('on',op);});setH();};}
/* 2026-12-03: 매각기일 미정 물건 (달력에 칸이 없어 따로) */
var UND=[],SHOWUND=false;
function undated(box){if(!UND.length)return;var b=D.createElement('button');b.type='button';b.className='cal-past';
 b.textContent=(SHOWUND?'▾ ':'▸ ')+'📌 다음 매각기일 아직 안 잡힘 '+UND.length+'건';b.onclick=function(){SHOWUND=!SHOWUND;cal();setH();};box.appendChild(b);
 if(SHOWUND){var o=D.createElement('div');o.className='cal-open';rows(o,UND,'und');box.appendChild(o);}}
function pass(x){var o=F.c[x.c];return !!o&&o.on&&(!o.gus.length||o.gus.indexOf(x.g)>=0)&&inR(x.lw,o.lo,o.hi)&&inR(x.ar,o.amin,o.amax);}
function condTxt(o){var gs=o.gus.length?(o.gus.length>2?o.gus.slice(0,2).join('·')+' 외 '+(o.gus.length-2):o.gus.join('·')):'';
 return [gs,(o.lo!==''||o.hi!=='')?eokTxt(o.lo)+'~'+eokTxt(o.hi):'',rngTxt(o.amin,o.amax,'㎡')].filter(Boolean).join(' · ');}
function build(){var xs=SRC.filter(pass);
 xs.sort(function(a,b){return a.d<b.d?-1:a.d>b.d?1:0;});BY={};xs.forEach(function(x){if(x.d)(BY[x.d]=BY[x.d]||[]).push(x);});
 UND=xs.filter(function(x){return !x.d;});
 if(!SEL||!BY[SEL]){var up=Object.keys(BY).filter(function(d){return d>=TD;}).sort();SEL=BY[TD]?TD:(up[0]||TD);}
 YM=[+SEL.slice(0,4),+SEL.slice(5,7)-1];cal();
 xs=xs.filter(function(x){return x.d>=TD;});
 var on=CATS.filter(function(c){return F.c[c[0]].on;}).map(function(c){var t=condTxt(F.c[c[0]]);return c[1].split(' ')[1]+(t?'('+t+')':'');});
 D.getElementById('fsum').textContent=(on.length?on.join(' · '):'고른 종류 없음')+' · 다가오는 '+xs.length+'건';
 var tb=D.querySelector('.tab[data-main="my"]');if(tb){var b=tb.querySelector('b');if(!b){b=D.createElement('b');tb.appendChild(D.createTextNode(' '));tb.appendChild(b);}b.textContent=xs.length;}
 save('myf',JSON.stringify(F));setH();}
D.getElementById('fbtn').onclick=function(){var p=D.getElementById('fpanel');if(!p.hidden){p.hidden=true;setH();}else openP();};
D.getElementById('fcancel').onclick=function(){D.getElementById('fpanel').hidden=true;setH();};
D.getElementById('fok').onclick=function(){stash();F.c=tmp;tmp=null;
 D.getElementById('fpanel').hidden=true;build();window.scrollTo(0,0);};
D.getElementById('fon').onchange=function(){tmp[ACT].on=this.checked;tabs();D.getElementById('fbody').classList.toggle('off',!this.checked);};
D.getElementById('rclr').onclick=function(e){e.preventDefault();['lo_e','lo_c','hi_e','hi_c','amin','amax'].forEach(function(k){D.getElementById('f'+k).value='';});};
D.getElementById('gclr').onclick=function(e){e.preventDefault();tmp[ACT].gus.length=0;$$('#fgu button').forEach(function(b){b.classList.remove('on');});};build();
/* 2026-11-22: 첫 화면은 항상 캘린더 (주소에 #이 있으면 그 칸) */
/* 2026-11-30 사용자 요청(속도): 상가·건물(그 이후)·기일 지남 칸은 parts/*.html 로 떼어 첫 화면 뒤에 불러옴 */
var LZP=null;
function LOADALL(){if(LZP)return LZP;var ps=$$('.pane.lazy');
 LZP=Promise.all(ps.map(function(p){return fetch(p.getAttribute('data-src')).then(function(r){if(!r.ok)throw 0;return r.text();})
  .then(function(t){var z=p.querySelector('.lz');if(z)z.remove();p.insertAdjacentHTML('beforeend',t);p.classList.remove('lazy');DDAY(p);})
  .catch(function(){var z=p.querySelector('.lz');if(z)z.textContent='불러오지 못했어요 — 새로고침해 주세요';});}))
  .then(function(){var op=D.getElementById('fpanel').hidden;scan();if(op)build();setH();
   var h=location.hash.slice(1);if(h&&h!=='foot'&&!HG)HG=go(h,true);});
 return LZP;}
function FOOT(){var f=D.getElementById('foot');if(f&&location.hash=='#foot'){f.open=true;setTimeout(function(){f.scrollIntoView();},0);}}
window.addEventListener('hashchange',FOOT);
var HG=go(location.hash.slice(1),true);if(!HG)showPane('my-list',true);FOOT();
if(window.fetch&&window.Promise){if(D.readyState=='complete')setTimeout(LOADALL,50);else window.addEventListener('load',function(){setTimeout(LOADALL,50);});}
})();
"""


# 빌라 탭은 2026-11-17 사용자 요청으로 뺌
def _other_cond(cat, base):
    """2026-11-18: 지역·최저가 범위는 search_regions.json (경매 지역 GUI)."""
    import search_cfg
    g = search_cfg.gus(cat)
    where = '서울' if len(g) >= 25 else '서울 ' + '·'.join(x.removesuffix('구') for x in g)
    return ' · '.join(x for x in (where, base, search_cfg.price_text(cat)) if x)


OTHER_CATS = (('상가', '🏪 상가', 'shop', _other_cond('상가', '구분상가 1칸 · 역 도보 15분')),
              ('건물', '🏙 건물', 'bldg', _other_cond('건물', '꼬마빌딩·상가주택·다가구 · 역 도보 15분')))


def load_others(pred_dir):
    """other_items.py 결과 (빌라·상가·건물, 2026-11-16). 없으면 None."""
    try:
        return json.load(open(os.path.join(pred_dir, 'others.json'), encoding='utf-8'))
    except Exception:
        return None


def other_card(v):
    """빌라·상가·건물 카드 — 사실 (2026-11-16) + 상가·건물 낙찰가 모델 예측 v['pred'] (2026-11-24)."""
    addr = re.sub(r'^서울특별시\s+\S+구\s+', '', v.get('address') or '').strip()
    bd = v.get('bidding_date') or ''
    appr, low = (v.get('appr_manwon') or 0) / 1e4, (v.get('low_manwon') or 0) / 1e4
    head = ' · '.join(x for x in [f"{v['area']:.1f}㎡" if v.get('area') else '', (v.get('region') or '').replace('서울 ', ''), v['key'].replace('[1]', '')] if x)
    pr = v.get('pred') or {}
    hl, hn = hall_compact(v['key'], bd, v)   # 2026-11-25 압축: 📅 일정·법정 / 💰 감정·최저·보증금·유찰
    L = [f'<div class="t">{E(addr)} <span class="hh">{E(head)}</span></div>' + (f'<div class="g s">{basis_tag(v).lstrip(" ·")}</div>' if basis_tag(v) else ''),
         kv('📅', f'<b>{day_label(bd)}{(" " + E(hl[0])) if hl and hl[0] else ""}</b> <span class="dday" data-d="{E(bd)}"></span>'
            + ''.join(f' · {E(x)}' for x in (hl[1:] if hl else []) if x) + (f' <span class="g s">· {E(v["court"])}</span>' if v.get('court') else '')),
         *hn,
         kv('💰', f'감정 {appr:.2f}억 → 최저 <b>{low:.2f}억</b> <span class="g">({low / appr * 100:.0f}%)</span> · 보증금 {v["low_manwon"] * 0.1:,.0f}만'
            f' · 유찰 {v.get("fails") or 0}회' + (f' (이번 유찰 {pr["fail_pct"]}%)' if pr.get('fail_pct') is not None else '')) if appr else
         kv('🔁', f'유찰 {v.get("fails") or 0}회')]
    sz = []
    if v['category'] == '건물' and v.get('land_area'):
        sz.append(f"토지 {v['land_area']:.0f}㎡({v['land_area'] / 3.3058:.0f}평)")
    if v.get('area'):
        sz.append(f"건물 {v['area']:.1f}㎡({v['area'] / 3.3058:.1f}평)")
    if v.get('construct_year'):
        sz.append(f"{v['construct_year']}년")
    td = [t for t in (v.get('type_details') or []) if t not in ('대지', '도로')]
    if td:
        sz.append('·'.join(td))
    if sz:
        L.append(f'<div class="g s">📐 {E(" · ".join(sz))}</div>')
    st = station_text(v)
    if st:
        L.append(kv('🚇', st))
    r = v.get('rights') or {}
    L.append('<div>🛡 등기 기준 인수 권리·대항력 임차인 없음'
             + (f' <span class="g s">(말소기준 {E(r.get("base_right") or "")} {E(r.get("base_date") or "")})</span>' if r.get('base_right') else '') + '</div>')
    if v.get('traffic'):
        L.append(f'<div class="g s">🚌 감정평가서 교통: {E(v["traffic"][:120])}</div>')
    p50 = None
    if pr.get('p50_manwon') and low:   # 2026-11-24 상가·건물 낙찰가 모델 (other_model.py)
        p50 = pr['p50_manwon'] / 1e4
        bp = pr.get('bid_by_prob_manwon') or {}
        mw = lambda m: f'{m / 1e4:.2f}억' if m >= 1e4 else f'{int(m):,}만'   # 1억 미만은 만원 단위
        # 2026-11-25: 낙찰확률별 입찰가를 표로 + 맨 아래 1원 단위 추천 병합 행 (아파트 카드와 같은 모양)
        tb = ('<table><tr><th></th>' + ''.join(f'<th>{k}</th>' for k in bp) + '</tr><tr><td class="lab">입찰가</td>'
              + ''.join(f'<td class="{"hi" if k == "50%" else ""}">{mw(bp[k])}<br><span class="sub">+{(bp[k] / 1e4 / low - 1) * 100:.0f}%</span></td>' for k in bp)
              + '</tr>' + rec_row(bp, v['key'], len(bp), fail_pct=pr.get('fail_pct'), bd=v.get('bidding_date')) + '</table><span class="g s">아래 % = 최저가 대비</span><br>') if bp else ''
        L.append(f'<div class="sec">🎯 예상 낙찰가(50%) <b>{mw(pr["p50_manwon"])}</b> <span class="g">(최저 대비 +{(p50 / low - 1) * 100:.0f}%'
                 + (f' · 감정 {p50 / appr * 100:.0f}%' if appr else '') + ')</span>' + tb
                 + (('<span class="s g">입찰가별 낙찰확률: ' + ' · '.join(f'{mw(g["bid_manwon"])} {g["prob"]}%' for g in pr['prob_by_bid']) + '</span><br>') if pr.get('prob_by_bid') else '')
                 + f'<span class="g s">📐 과거 상가·건물 낙찰 학습 · 평균 오차 약 {pr.get("mape")}% (±10% 안 {pr.get("within10")}%) · 응찰자 수에 따라 크게 달라져 아파트보다 오차 큼</span></div>')
    elif pr.get('error'):
        L.append(f'<div class="g s">🎯 예상 낙찰가 계산 실패 ({E(pr["error"][:80])})</div>')
    L.append(f'<div class="s"><a href="https://m.richgo.ai/auctionMobile/{E(v.get("auction_id") or "")}">상세 보기 →</a></div>')
    gu = (v.get('region') or '').split(' ', 1)[-1]
    return (f'<div class="card" data-d="{E(bd)}" data-gu="{E(gu)}" data-case="{E(v["key"].replace("[1]", ""))}"'
            + (f' data-p50="{p50:.2f}"' if p50 else '') + fattrs(v.get('low_manwon'), v.get('area')) + '>' + ''.join(x for x in L if x) + '</div>')


def prev_keys(day, pred_dir):
    """이 예측 날짜 이전 가장 최근 예측 파일의 물건 키 (New 판정, 메일과 같은 기준). 없으면 None."""
    try:
        fs = sorted(f for f in os.listdir(pred_dir) if re.fullmatch(r'\d{4}-\d{2}-\d{2}\.json', f) and f[:10] < day)
        return set(json.load(open(os.path.join(pred_dir, fs[-1])))['items']) if fs else None
    except Exception:
        return None


LAZY = {'shop-soon', 'shop-later', 'bldg-later', 'past-apt', 'past-ot'}   # 첫 화면 뒤에 불러오는 칸 (2026-11-30)


def build(src, dst):
    d = json.load(open(src))
    COURT.clear(); COURT.update(load_court())
    VIEWS.clear(); VIEWS.update(load_views())
    HALLS.clear(); HALLS.update(load_halls())
    now = datetime.now(KST); today = now.strftime('%Y-%m-%d')
    items = [v for v in d['items'].values() if keep(v)]
    pk = prev_keys(d.get('date') or today, os.path.dirname(src))
    for v in items: v['_new'] = pk is not None and v['key'] not in pk
    soon = (now + timedelta(days=7)).strftime('%Y-%m-%d')
    # 기일 지난 추적 물건 2주 (2026-11-08 사용자 요청: 성적표 물건을 기일 지남 칸에서 2주 동안 관리)
    RS = results_all() or {}
    tracked = tracked_past(today, os.path.dirname(src))
    for v in items:
        bd = v.get('bidding_date') or ''
        if bd and bd < today: tracked.setdefault(f"{v['key']}|{bd}", v)
    for rid, v in list(tracked.items()):
        rp = (RS.get(rid) or {}).get('rescored_pred')
        if rp: tracked[rid] = dict(v, **rp)   # M 시세로 다시 계산한 예측으로 카드 표시
    # 기일 변경으로 같은 물건이 여러 기일로 잡히면 하나만 (매각 결과 우선 → 최신 기일) — 성적표와 같은 기준 (2026-11-08)
    one = {}
    for rid, v in tracked.items():
        k, bd = rid.rsplit('|', 1)
        s = ((RS.get(rid) or {}).get('status') == '매각', rid in RS, bd)
        if k not in one or s > one[k][0]: one[k] = (s, rid)
    tracked = {rid: tracked[rid] for _, rid in one.values()}
    # 2026-11-22: 리치고 기일이 비어 예측일(주말 포함)이 기일로 잘못 들어갔던 기록 → 주말 기일은 빼기 (법원 경매는 평일)
    tracked = {rid: v for rid, v in tracked.items() if datetime.strptime(rid.rsplit('|', 1)[1], '%Y-%m-%d').weekday() < 5}
    # 2026-11-12 사용자 요청: 아파트·오피스텔·성적표를 탭으로, 그 안을 7일 이내·그 이후·기일 지남 등으로 나누고 날짜별로 바로 이동
    parts, nav, total = [], [], {}
    subnav = {}   # main -> [(pane_id, label, n)]
    lazy, ver = {}, now.strftime('%Y%m%d%H%M%S')

    def pane(main, pid, label, n, inner, dates=None):
        subnav.setdefault(main, []).append((pid, label.split(' · ')[0].replace(' (참고)', ''), n))
        chips = ''
        if dates and len(dates) > 1:
            chips = '<div class="dchips">' + ''.join(f'<a href="#{pid}-{d}">{day_label(d)} <b>{c}</b></a>' for d, c in dates) + '</div>'
        if pid in LAZY:   # 2026-11-30 사용자 요청(속도): 무거운 칸은 parts/{pid}.html 로 떼고 나중에 불러옴
            lazy[pid] = chips + inner
            parts.append(f'<section class="pane lazy" id="{pid}" data-main="{main}" data-src="parts/{pid}.html?v={ver}"><h3>{label} ({n}건)</h3>'
                         '<p class="g lz">불러오는 중…</p></section>')
            return
        parts.append(f'<section class="pane" id="{pid}" data-main="{main}"><h3>{label} ({n}건)</h3>{chips}{inner}</section>')

    def by_date(pid, rows, render):
        """같은 날짜끼리 묶어 날짜 제목(id={pid}-YYYY-MM-DD)을 달고 카드 출력 → (html, [(날짜, 건수)])."""
        out, dates, cur = [], [], None
        for x in rows:
            bd = (x[1] if isinstance(x, tuple) else x).get('bidding_date') or ''
            if bd != cur:
                cur = bd; dates.append([bd, 0])
                out.append(f'<h4 class="dh" id="{pid}-{bd}">{day_label(bd)}</h4>')
            dates[-1][1] += 1
            out.append(render(x))
        html = ''.join(out)
        for d, c in dates:
            html = html.replace(f'id="{pid}-{d}">{day_label(d)}</h4>', f'id="{pid}-{d}">{day_label(d)} · {c}건</h4>', 1)
        return html, dates

    for cat, title, anchor in (('아파트', '🏢 아파트', 'apt'), ('오피스텔', '🏬 오피스텔 (서울 · 역 도보 10분)', 'ot')):
        xs = sorted((v for v in items if v['category'] == cat), key=lambda v: (v.get('bidding_date') or '9999', v.get('danji_name') or ''))
        nd = [v for v in xs if v.get('nodanji')]   # 리치고 단지 없음 → 국토부 실거래로만 예측 (2026-11-30), 아래 '단지 못 찾음' 칸에
        xs = [v for v in xs if not v.get('nodanji')]
        nt = [v for v in xs if v.get('no_trade_12m') is True]   # 1년 실거래 0건 → 따로 (2026-11-05 사용자 결정: 예측 오차 큼)
        xs = [v for v in xs if v.get('no_trade_12m') is not True]
        total[cat] = len(xs)
        nav.append((anchor, title.split(' (')[0], len(xs)))
        parts.append(f'<h2 class="mainh" id="{anchor}" data-main="{anchor}">{title} · {len(xs)}건</h2>')
        groups = (('soon', '🔔 7일 이내', [v for v in xs if today <= (v.get('bidding_date') or '') <= soon]),
                  ('later', '📅 그 이후', [v for v in xs if (v.get('bidding_date') or '9999') > soon]))
        for sid, lab, g in groups:
            if not g: continue
            html, dates = by_date(f'{anchor}-{sid}', g, lambda v: card(v, today))
            pane(anchor, f'{anchor}-{sid}', lab, len(g), html, dates)
        past = sorted(((rid, v) for rid, v in tracked.items() if (v.get('category') or '아파트') == cat),
                      key=lambda x: (x[1].get('bidding_date') or '', x[1].get('danji_name') or ''), reverse=True)
        if past:
            html, dates = by_date(f'past-{anchor}', past, lambda x: card(x[1], today, cid=card_id(x[1].get('auction_id'), x[1].get('bidding_date')), res=RS.get(x[0])))
            pane(anchor, f'past-{anchor}', '⏳ 기일 지남 · 최근 2주', len(past), html, dates)
        if not xs and not past: parts.append(f'<p class="g pane" data-main="{anchor}">표시할 물건 없음</p>')
        if nt:
            pane(anchor, f'{anchor}-nt', '🔍 실거래 없음 (참고)', len(nt),
                 '<p class="g s">최근 1년 같은 평형 실거래가 없어 시세가 불확실한 물건 — 백테스트에서 이런 물건은 평균 오차 약 6.1% (다른 물건 4.6%), 메일에는 넣지 않음</p>'
                 + ''.join(card(v, today) for v in nt))
        # 예측 불가(단지 못 찾음) 물건: 2026-11-05 숨김 → 2026-11-30 사용자 요청으로 다시 표시 (투자용, 예측 없이 사실만)
        um = unmatched(d, today) if cat == '아파트' else []
        um_all = sorted([('nd', v) for v in nd if (v.get('bidding_date') or '') >= today] + [('um', f) for f in um],
                        key=lambda x: (x[1].get('bidding_date') or '9999', x[0]))
        if um_all:
            html, dates = by_date(f'{anchor}-um', um_all, lambda x: card(x[1], today) if x[0] == 'nd' else unmatched_card(x[1]))
            pane(anchor, f'{anchor}-um', '🔍 단지 못 찾음 (국토부 실거래로 예측·참고)', len(um_all),
                 '<p class="g s">리치고에 단지 페이지가 없는 물건 — 같은 지번·단지명의 국토부 실거래(최대 3년, 오래된 거래는 시군구 지수로 보정)로 시세를 잡아 같은 모델로 예측. '
                 '세대수·전세가율·단지 시세 추세가 없어 일반 물건보다 오차가 큼, 메일에는 넣지 않음. 실거래도 없는 물건은 예측 없이 사실만 · 도시형생활주택·나홀로 단지 많음</p>' + html, dates)
    # 빌라·상가·건물 탭 (2026-11-16 사용자 요청) — 예측 없이 사실만, other_items.py 결과
    oth = load_others(os.path.dirname(src))
    for cat, title, anchor, cond in OTHER_CATS:
        xs = sorted((v for v in ((oth or {}).get('items') or {}).values()
                     if v.get('category') == cat and (v.get('bidding_date') or '') >= today),
                    key=lambda v: (v.get('bidding_date') or '9999', v.get('address') or ''))
        total[cat] = len(xs)
        nav.append((anchor, title, len(xs)))
        parts.append(f'<h2 class="mainh" id="{anchor}" data-main="{anchor}">{title} ({E(cond)}) · {len(xs)}건</h2>')
        parts.append(f'<div class="g s pane-note" data-main="{anchor}">{E(cond)} · 권리 깨끗한 물건만 · 낙찰가 예측 없음(시세 자료 없음)</div>')
        if oth is None or (not xs and not (oth or {}).get('station_source')):
            msg = '아직 수집 전입니다' if oth is None else '역 거리 확인용 카카오 키가 없어 표시할 수 없어요 (.env KAKAO_REST_KEY)'
            parts.append(f'<section class="pane" id="{anchor}-none" data-main="{anchor}"><p class="g">{msg}</p></section>')
            subnav.setdefault(anchor, []).append((f'{anchor}-none', '안내', None))
            continue
        groups = (('soon', '🔔 7일 이내', [v for v in xs if (v.get('bidding_date') or '') <= soon]),
                  ('later', '📅 그 이후', [v for v in xs if (v.get('bidding_date') or '9999') > soon]))
        for sid, lab, g in groups:
            if not g: continue
            html, dates = by_date(f'{anchor}-{sid}', g, other_card)
            pane(anchor, f'{anchor}-{sid}', lab, len(g), html, dates)
        if not xs:
            parts.append(f'<section class="pane" id="{anchor}-none" data-main="{anchor}"><p class="g">표시할 물건 없음</p></section>')
            subnav.setdefault(anchor, []).append((f'{anchor}-none', '없음', None))
    # 2026-11-19 사용자 요청: '내 조건' 탭 — 고른 종류·구의 물건만 한데 모아 날짜순 (카드는 각 탭에서 JS 로 복사, 선택은 기기에 저장)
    # 2026-11-22 사용자 요청: '내 조건' → '📅 캘린더' (매각기일 달력, 날짜 → 한 줄 요약 → 카드), 첫 화면
    nav.insert(0, ('my', '📅 캘린더', None))
    parts.insert(0, '<h2 class="mainh" id="my" data-main="my">📅 캘린더</h2><section class="pane" id="my-list" data-main="my">'
                    '<div class="fbar"><span id="fsum" class="s"></span><button type="button" id="fbtn">⚙️ 조건 바꾸기</button></div>'
                    '<div id="fpanel" hidden><div class="fl">종류별 조건 <span class="g">(종류를 누르면 그 종류만 따로 설정 · ✓ = 캘린더에 보임)</span></div><div class="fchips" id="fcat"></div>'
                    '<label class="fon"><input type="checkbox" id="fon"> <span id="fonl"></span></label><div id="fbody">'
                    '<div class="fl">지역 <span class="g">(안 고르면 전체)</span> <a href="#" id="gclr">모두 해제</a></div><div id="fgu"></div>'
                    '<div class="fl">최저입찰가 · 전용면적 <span class="g">(빈 칸 = 제한 없음)</span> <a href="#" id="rclr">지우기</a></div>'
                    '<div class="frng">최저가 <input id="flo_e" class="eo" type="number" inputmode="numeric" step="1" min="0" placeholder="0">억 '
                    '<input id="flo_c" class="ch" type="number" inputmode="numeric" step="1" min="0" max="9" placeholder="0">천 ~ '
                    '<input id="fhi_e" class="eo" type="number" inputmode="numeric" step="1" min="0" placeholder="-">억 '
                    '<input id="fhi_c" class="ch" type="number" inputmode="numeric" step="1" min="0" max="9" placeholder="0">천</div>'
                    '<div class="frng">전용 <input id="famin" type="number" inputmode="decimal" step="1" min="0" placeholder="하한"> ~ '
                    '<input id="famax" type="number" inputmode="decimal" step="1" min="0" placeholder="상한"> ㎡</div></div>'
                    '<div class="fact"><button type="button" id="fok">적용</button><button type="button" id="fcancel">닫기</button></div></div>'
                    '<div class="cal" id="cal"></div></section>')
    res = results_14d(today, RS, tracked)
    nav.append(('score', '📊 성적표', None))
    parts.append('<h2 class="mainh" id="score" data-main="score">📊 모델 성적표 (최근 14일)</h2>')
    rt = retrain_line(today)
    if rt: parts.append(f'<div class="g s pane-note" data-main="score">{rt}</div>')
    if res is None:
        parts.append('<p class="g pane" data-main="score">성적표를 만들지 못했습니다</p>')
    else:
        for cat, title, sid in (('아파트', '🏢 아파트', 'apt'), ('오피스텔', '🏬 오피스텔', 'ot')):
            n = sum(1 for r in res if (r.get('category') or '아파트') == cat) if isinstance(res, list) else 0
            subnav.setdefault('score', []).append((f'score-{sid}', title, n or None))
            parts.append(f'<section class="pane" id="score-{sid}" data-main="score"><h3>{title}</h3>{scorecard(res, cat, tracked)}</section>')
    # 2026-12-03 사용자 요청: 탭은 캘린더·성적표만 (종류별 칸은 숨긴 채 캘린더 자료로만 씀)
    SHOWN = ('my', 'score')
    navhtml = '<div class="tabs">' + ''.join(
        f'<a class="tab" href="#{a}" data-main="{a}">{t}' + (f' <b>{n}</b>' if n is not None else '') + '</a>' for a, t, n in nav if a in SHOWN) + '</div>'
    navhtml += ''.join(f'<div class="subs" data-main="{m}">' + ''.join(
        f'<a class="sub-t" href="#{pid}" data-pane="{pid}">{lab}' + (f' <b>{n}</b>' if n else '') + '</a>' for pid, lab, n in L) + '</div>'
        for m, L in subnav.items() if m in SHOWN)
    nav = [navhtml]
    gen = d.get('generated_at', '')[:16].replace('T', ' ')
    foot = ('표시 기준: 권리 위험·주의 물건과 모델 예측이 없는 물건은 숨김 · 1년 실거래 없는 아파트는 \'실거래 없음(참고)\'에 따로<br>'
            '⚖ 법원 기준 = 매각기일 2주 안 물건은 기일·감정가·최저가·유찰·용도·담당계를 법원경매정보 물건 목록 값으로 맞추고, 법원 매각공고에 없는 물건(변경·연기·취하 등)은 숨김 · '
            '2주 밖 물건은 법원 공고 전이라 리치고 값 (2026-12-01~)<br>'
            f'검색 지역: {E(region_text())}<br>'
            '🛡 안전 = 법원 매각물건명세서로 인수 금액 0원 확인 · 보통 = 리치고 기준 권리 문제 없음(명세서 미확인) · 주의·위험은 숨김<br>'
            '🎯 모델 시세(아파트) = 리치고 시세와 국토부 실거래(최근 12개월, 최근일수록 가중, 층 보정)를 거래 수·흩어진 정도에 따라 섞은 값 — 입찰가와 % 의 기준<br>'
            '🏢 아파트 입찰가 = 앙상블 모델(부스팅+군집별 회귀) + 랜덤포레스트·LightGBM 8개 평균, 최저가 +1% 아래는 올림 (2026-11-15~, 백테스트 평균 오차 4.6→4.3%) · 🏬 오피스텔 = 랜덤포레스트+부스팅(시세는 리치고) · 확률 오차 약 ±5%p<br>'
            '📐 3% 안 확률 = 예상 낙찰가(50%)가 실제 낙찰가 ±3% 안에 들 확률 · ✅ 정밀 = 그 확률 상위 20%(백테스트 평균 오차 약 2.8%, 낙찰된 경우 기준 — 유찰 예상과 같이 뜨면 &#39;정밀(낙찰 시)&#39;), 정밀 물건 입찰가표는 정밀 물건끼리의 오차로 계산<br>'
            '🏷 매매 시세(종합) = 최근 12개월 실거래(추세 보정) · 리치고 추정시세 · 주변 단지 시세(같은 동)의 중앙값 (호가 제외) — 참고용<br>'
            '🏦 KB 시세 = KB부동산 매매 일반가(전용면적이 가장 가까운 평형, ±2㎡) · 하한~상한 = KB 하위·상위 평균가 · 모델 입력 아님, 참고·성적표 비교용<br>'
            '⚖ 가중 시세 = 최근 3개월 같은 평형 실거래 60% · 층 보정 실거래 20% · 매물 최저 호가 15%(상한) · 감정가 시차 보정 5% (직거래 제외) — 참고용<br>'
            '🎲 유찰 확률 = 회차별 낙찰·유찰 이력으로 학습한 모델 · 📈 회수기간(오피스텔) = 낙찰확률 50% 가격 ÷ (추정 월세 × 12), 대출·세금·비용 제외 단순 계산<br>'
            + rate_note() +
            '⚠️ 주거용 오피스텔은 세법상 주택 수에 들어갈 수 있어요 — 세무사·은행에 확인<br>'
            '🏪 상가·🏙 건물 =리치고 경매 목록 중 등기 요약상 인수 권리·대항력 임차인 없는 물건 · 역 거리 = 카카오 지도 주소 좌표 기준 직선거리 · 낙찰가 예측 없음, 법원 명세서 미확인<br>'
            '👤 임차인·⚖️ 문건 = 법원경매정보(매각물건명세서·현황조사서·문건송달내역) 수집분 · 역 도보시간은 직선거리 기준 추정<br>'
            '권리분석은 등기 기준 자동요약을 바탕으로 한 1차 추정입니다. 점유자·대항력은 매각물건명세서에서, 대출 한도는 은행에서 직접 확인하세요. 입찰 권유가 아닙니다.')
    doc = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>경매 전체 카드</title><script>document.documentElement.classList.add('js')</script><style>{CSS}</style></head><body><div class="wrap">
<h1>🏠 경매 전체 카드</h1><div class="meta">예측 {E(gen)} 기준 · 아파트 {total['아파트']}건 · 오피스텔 {total['오피스텔']}건 · 상가 {total.get('상가', 0)} · 건물 {total.get('건물', 0)}건 · 매각기일 순</div>
<div class="nav">{''.join(nav)}</div>
{''.join(parts)}
<details class="foot" id="foot"><summary>ⓘ 설명 보기 · 표시 기준 · 검색 지역 · 모델·시세 설명</summary><div class="footb">{foot}</div></details></div><script>window.CFG_GUS={json.dumps(cfg_gus(), ensure_ascii=False)};</script><script>{JS}</script></body></html>"""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    pdir = os.path.join(os.path.dirname(dst), 'parts')
    os.makedirs(pdir, exist_ok=True)
    for fn in os.listdir(pdir):   # 지난 빌드 조각 정리
        if fn.endswith('.html') and fn[:-5] not in lazy: os.remove(os.path.join(pdir, fn))
    for pid, html in lazy.items():
        open(os.path.join(pdir, pid + '.html'), 'w').write(html)
    open(dst, 'w').write(doc)
    print('page', dst, total, f'{len(doc.encode()) / 1024:.0f}KB')


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'predictions', 'latest.json')
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'page', 'index.html')
    build(src, dst)
    if len(sys.argv) <= 2: save_rec_hold()   # 실제 페이지를 만들 때만 추천가 유지 기록 (미리보기 실행은 기록 안 함)

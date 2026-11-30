"""경매 주소 → 건물 이름·지번 주소 (카카오 로컬 주소 검색, 2026-11-30 사용자 요청: 단지 이름 없는 카드 · 리치고 말고 다른 곳에서도 찾기).
리치고 단지를 못 찾은 아파트에만 사용. 결과는 predictions/kakao_bldg.json 에 저장해 다시 묻지 않음 (.env KAKAO_REST_KEY)."""
import os, re, json, threading, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, 'predictions', 'kakao_bldg.json')
_C, _LOCK, _DIRTY = None, threading.Lock(), [False]


def _cache():
    global _C
    if _C is None:
        try: _C = json.load(open(PATH, encoding='utf-8'))
        except Exception: _C = {}
    return _C


def query_of(address):
    """'서울특별시 강남구 대치동 650  5층501호' → '서울특별시 강남구 대치동 650', 도로명 '삼성로 212, 31동 …' → '… 삼성로 212'."""
    a = address or ''
    m = re.match(r'(.*?\S+[동가리]\s+산?\d+(?:-\d+)?)(?=\s|$)', a) or re.match(r'(.*?\S+[로길]\s*\d+(?:-\d+)?)', a)
    return (m.group(1) if m else a).strip()


def lookup(address):
    """→ dict(name, jibun_addr, jibun, emd) 또는 None. 키 없거나 실패하면 None."""
    q = query_of(address)
    if not q: return None
    c = _cache()
    if q in c: return c[q]
    key = os.environ.get('KAKAO_REST_KEY', '').strip()
    if not key: return None
    try:
        u = 'https://dapi.kakao.com/v2/local/search/address.json?' + urllib.parse.urlencode(dict(query=q, size=1))
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'Authorization': 'KakaoAK ' + key}), timeout=10))
    except Exception:
        return None
    doc = (d.get('documents') or [None])[0]
    out = None
    if doc:
        ad = doc.get('address') or {}
        jb = ad.get('main_address_no') or ''
        if jb and ad.get('sub_address_no') not in (None, '', '0'): jb += '-' + ad['sub_address_no']
        if ad.get('mountain_yn') == 'Y': jb = '산' + jb
        out = dict(name=((doc.get('road_address') or {}).get('building_name') or '').strip() or None,
                   jibun_addr=ad.get('address_name'), jibun=jb or None, emd=ad.get('region_3depth_name') or None)
    with _LOCK:
        c[q] = out; _DIRTY[0] = True
    return out


def _get(path, params):
    key = os.environ.get('KAKAO_REST_KEY', '').strip()
    if not key: return None
    u = 'https://dapi.kakao.com' + path + '?' + urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'Authorization': 'KakaoAK ' + key}), timeout=10))


def stations(address, radius=2000):
    """주소 → 주변 지하철역 [(직선거리m, 역명, [노선...])] 가까운 순 (2026-11-30: 단지 못 찾은 아파트도 역 거리 표시).
    batch_predict.page_stations 와 같은 모양. 실패하면 None."""
    q = query_of(address)
    if not q: return None
    c = _cache(); ck = 'st|' + q
    if ck in c: return [tuple(x) for x in c[ck]] if c[ck] is not None else None
    try:
        d = _get('/v2/local/search/address.json', dict(query=q, size=1))
        if d is None: return None
        doc = (d.get('documents') or [None])[0]
        out = None
        if doc:
            r = _get('/v2/local/search/category.json', dict(category_group_code='SW8', x=doc['x'], y=doc['y'], radius=radius, sort='distance'))
            by = {}
            for p in (r or {}).get('documents') or []:
                pn = p.get('place_name') or ''
                nm = re.sub(r'역(\s.*)?$', '', pn).strip()
                ln = pn.split('역', 1)[-1].strip() if '역' in pn else ''
                if not nm: continue
                if nm not in by: by[nm] = [int(p.get('distance') or 0), nm, []]
                if ln and ln not in by[nm][2]: by[nm][2].append(ln)
            out = sorted(by.values())
    except Exception:
        return None
    with _LOCK:
        c[ck] = out; _DIRTY[0] = True
    return [tuple(x) for x in out] if out is not None else None


def save():
    if _DIRTY[0] and _C is not None:
        with _LOCK:
            json.dump(_C, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
            _DIRTY[0] = False

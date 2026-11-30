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


def save():
    if _DIRTY[0] and _C is not None:
        with _LOCK:
            json.dump(_C, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
            _DIRTY[0] = False

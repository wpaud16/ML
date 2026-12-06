# usage: python3 page.py d.json OUT_DIR   -> writes OUT_DIR/index.html (cards card1..4.png must sit in OUT_DIR)
import json, sys, html, urllib.parse
d=json.load(open(sys.argv[1],encoding='utf-8')); out=sys.argv[2]; e=html.escape
def pin(lk):
    q=lk.get("pin") or " ".join(it["name"].split(" · ")[1]+" "+it["name"].split(" · ")[0] for it in lk["items"][:2])+" 남자 코디"
    return "https://www.pinterest.co.kr/search/pins/?q="+urllib.parse.quote(q)
looks="".join(f'''<section><img src="card{i+2}.png" alt="코디 {"ABC"[i]}">
<a class="btn" href="{pin(lk)}" target="_blank" rel="noopener">📌 코디 {"ABC"[i]} 실제 착용 사진 보기 (핀터레스트)</a></section>''' for i,lk in enumerate(d["looks"]))
page=f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>오늘의 코디 · {e(d["date"])}</title><style>
body{{margin:0;background:#E9E6E0;font-family:-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;color:#1F1D1A}}
main{{max-width:540px;margin:0 auto;padding:12px 12px 32px}}
h1{{font-size:18px;margin:6px 4px 12px}}
section{{margin-bottom:18px}}img{{width:100%;display:block;border-radius:14px;box-shadow:0 2px 10px #0001}}
.btn{{display:block;margin-top:8px;padding:13px;border-radius:12px;background:#fff;color:#E60023;font-weight:700;text-align:center;text-decoration:none;font-size:15px}}
footer{{font-size:12px;color:#7A746B;text-align:center}}
.mx{{background:#fff;border-radius:14px;padding:16px;box-shadow:0 2px 10px #0001}}.mx h2{{font-size:17px;margin:0 0 4px}}
.mx-d{{font-size:13px;color:#7A746B;margin:0 0 10px}}.mx-row{{display:flex;gap:6px}}
#mixIn{{flex:1;font-size:16px;padding:11px 12px;border:1px solid #D6D1C8;border-radius:10px;min-width:0}}
#mixGo{{font-size:15px;font-weight:700;padding:0 16px;border:0;border-radius:10px;background:#1F1D1A;color:#fff}}
.mx-ex{{font-size:12px;border:1px solid #D6D1C8;background:#F7F5F1;border-radius:14px;padding:4px 10px;margin:8px 4px 0 0}}
.mx-w,.mx-warn{{font-size:13px;color:#7A746B;margin:12px 2px 6px}}
.mx-card{{background:#F4F1EC;border-radius:12px;padding:14px;margin-top:10px}}.mx-k{{font-size:11px;font-weight:700;letter-spacing:2px;color:#00000080}}
.mx-t{{font-size:18px;font-weight:900;margin:2px 0 8px}}.mx-i{{display:flex;align-items:center;gap:8px;font-size:15px;padding:5px 0;border-bottom:1px solid #00000010}}
.mx-s{{width:20px;height:20px;border-radius:5px;border:1px solid #00000025;flex:none}}.mx-r{{font-size:12px;color:#7A746B;width:30px}}
.mx-i em{{font-style:normal;font-size:11px;background:#E8C27A;border-radius:6px;padding:1px 6px}}.mx-tip{{font-size:13px;color:#5A554D;margin-top:8px}}.mx-save{{color:#1F1D1A}}
</style></head><body><main><h1>☀️ {e(d["date"])} 오늘의 날씨·코디</h1>
<section><img src="card1.png" alt="오늘의 날씨"></section>
<section class="mx"><h2>👕 내 옷으로 코디 받기</h2><p class="mx-d">입고 싶은 옷 1~2개를 쉼표로 적으면, 오늘 날씨에 맞춰 나머지를 채운 3벌을 보여줘요. 마음에 드는 코디는 💾 저장 → GitHub 화면에서 <b>Commit changes</b> 누르면 매일 추천 후보에 들어가요.</p>
<div class="mx-row"><input id="mixIn" placeholder="예: 오렌지 니트, 연청 데님" enterkeyhint="go"><button id="mixGo">추천</button></div>
<div><button class="mx-ex">오렌지 니트</button><button class="mx-ex">네이비 코트, 연청 데님</button><button class="mx-ex">버건디 맨투맨</button><button class="mx-ex">크림 터틀넥</button></div>
<div id="mixOut"></div></section>{looks}
<footer>{e(d.get("footer",""))}</footer></main>
<script>window.W={json.dumps(dict(tmin=int(d["tmin"]),tmax=int(d["tmax"]),rain=d.get("level","없음")!="없음"))};</script>
<script src="../mix.js"></script><script>mixInit()</script></body></html>'''
open(out.rstrip('/')+'/index.html','w',encoding='utf-8').write(page); print("ok")

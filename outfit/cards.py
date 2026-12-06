import json, sys, html
from playwright.sync_api import sync_playwright
from PIL import Image
d=json.load(open(sys.argv[1],encoding='utf-8')); e=html.escape
SK="#E6C3A0"
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from figure import figure_svg, fabric
def figure(items, kind, uid='f'): return figure_svg(items, kind, uid)
CSS='''*{box-sizing:border-box;margin:0;padding:0}body{font-family:"Noto Sans CJK KR",sans-serif;color:#1F1D1A}
.card{width:540px;height:675px;padding:36px;position:relative;overflow:hidden}
.no{position:absolute;top:34px;right:36px;font-size:14px;font-weight:700;color:#00000055;letter-spacing:1px}
.kick{font-size:14px;font-weight:700;letter-spacing:3px;color:#00000080}
'''
# 2026-12-07 사용자: 비/맑음 이모지가 작고 흑백이라 눈에 안 띔 → 컬러 이모지 글꼴 강제 + 큰 날씨 배지
EMO='font-family:"Noto Color Emoji","Segoe UI Emoji","Apple Color Emoji",sans-serif'
def em(s):
    s=(s or "").replace("️","")
    return e(s[:1]+"️"+s[1:]) if s else ""
def hero():
    ic,_,word=d["sky"].partition(" "); lv=d["level"]; ic=ic.replace("️","")
    if d["rain_title"].startswith("❄"): bg,fg,big,msg,sub="#DCE7F3","#1F1D1A","❄","눈 와요","미끄럼 조심"
    elif lv!="없음": bg,fg,big,msg,sub="#2F6DB5","#FFFFFF","☔","비 와요",lv+(" · 우산 필수" if lv!="약한 비" else " · 우산 챙기기")
    elif ic in ("☀","🌤"): bg,fg,big,msg,sub="#F7C948","#1F1D1A","☀","맑아요","비 소식 없음"
    else: bg,fg,big,msg,sub="#C9CED6","#1F1D1A",ic or "☁",word or "흐려요","비 소식 없음"
    return (f'<div style="position:absolute;top:66px;right:36px;background:{bg};color:{fg};border-radius:18px;padding:8px 14px 10px;text-align:center;min-width:150px;box-shadow:0 2px 8px #0002">'
            f'<div style="font-size:62px;line-height:1.1;{EMO}">{em(big)}</div>'
            f'<div style="font-size:21px;font-weight:900;line-height:1.2">{e(msg)}</div><div style="font-size:12px;font-weight:700;opacity:.85">{e(sub)}</div></div>')
def cover():
    lv=d["level"]
    sc="".join(f'<div style="flex:1;border-radius:10px;padding:8px 4px;text-align:center;font-size:11px;background:{"#1F1D1A" if l==lv else "#ffffffb0"};color:{"#F4F1EC" if l==lv else "#7A746B"}"><b style="display:block;font-size:13px;color:{"#E8C27A" if l==lv else "#1F1D1A"}">{r}</b><b>{l}</b><br>{t}</div>' for r,l,t in [("~5mm","약한 비","우산 있으면 OK"),("5~20mm","보통 비","우산 필수"),("20~50mm","많은 비","신발 젖음"),("50mm~","매우 많은 비","외출 자제")])
    rows="".join(f'<tr><td style="color:#7A746B;width:96px;padding:2px 0">{e(k)}</td><td style="padding:2px 0">{e(v)}</td></tr>' for k,v in d["rain"])
    # 시간대별 기온 (2026-11-08 사용자 요청)
    hr="".join(f'<div style="flex:1;text-align:center;background:{"#BFD6EE" if x["rain"] else "#ffffffb0"};border-radius:10px;padding:5px 0"><div style="font-size:12px;color:#7A746B">{x["h"]}시</div><div style="font-size:30px;line-height:1.15;{EMO}">{em(x["icon"])}</div><div style="font-size:17px;font-weight:700">{x["t"]}°</div></div>' for x in d.get("hourly",[]))
    hr=f'<div style="display:flex;gap:5px;margin:0 0 12px">{hr}</div>' if hr else ''
    return f'''<div class="card" style="background:#F4F1EC"><div class="no">01 / 04</div>
<div class="kick">TODAY'S WEATHER</div><div style="font-size:26px;font-weight:900;margin-top:6px">{e(d["date"])}</div><div style="font-size:15px;color:#7A746B">서울 강동구 · {e(d["sky"])} · {e(d["sub"])}</div>
{hero()}<div style="display:flex;gap:28px;margin:12px 0 12px"><div><div style="font-size:14px;color:#7A746B">최저</div><div style="font-size:64px;font-weight:900;line-height:1;color:#3E6E9E;letter-spacing:-3px">{e(d["tmin"])}°</div></div>
<div><div style="font-size:14px;color:#7A746B">최고</div><div style="font-size:64px;font-weight:900;line-height:1;color:#C0583A;letter-spacing:-3px">{e(d["tmax"])}°</div></div></div>
{hr}<div style="background:#fff;border-radius:16px;padding:12px 18px"><div style="font-size:17px;font-weight:700;margin-bottom:4px">{e(d["rain_title"])}</div><table style="font-size:15px;border-collapse:collapse;width:100%">{rows}</table>
<div style="font-size:11px;color:#9A9389;margin:8px 0 4px">하루 강수량 기준</div><div style="display:flex;gap:5px">{sc}</div></div>
<div style="background:#1F1D1A;color:#F4F1EC;border-radius:16px;padding:14px 18px;margin-top:14px;font-size:16px;line-height:1.55">{d["guide"].replace("<b>",'<b style="color:#E8C27A">')}</div></div>'''
BG=["#E9EEF3","#ECEDE4","#E8E9EE"]
def look(i,lk):
    its="".join(f'<div style="display:flex;align-items:center;gap:10px;font-size:17px;padding:6px 0;border-bottom:1px solid #00000012"><span style="width:20px;height:20px;border-radius:5px;background:{fabric(it["color"])};border:1px solid #00000025;flex:none"></span>{e(it["name"])}</div>' for it in lk["items"])
    return f'''<div class="card" style="background:{BG[i]}"><div class="no">0{i+2} / 04</div>
<div class="kick">LOOK {"ABC"[i]}</div><div style="font-size:30px;font-weight:900;margin-top:4px">{e(lk["title"])}</div>
<div style="display:flex;align-items:flex-end;gap:10px;margin-top:8px"><div style="flex:none;margin-left:-14px">{figure(lk["items"],lk.get("kind","tee"),"f%d"%i)}</div>
<div style="flex:1;padding-bottom:26px">{its}<div style="font-size:14px;color:#5A554D;line-height:1.5;margin-top:14px;background:#ffffff90;border-radius:10px;padding:10px 12px">💡 {e(lk["tip"])}</div></div></div></div>'''
cards=[cover()]+[look(i,l) for i,l in enumerate(d["looks"])]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={"width":540,"height":675},device_scale_factor=2)
    for n,c in enumerate(cards):
        pg.set_content(f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{c}</body></html>')
        f=f'card{n+1}.png'; pg.screenshot(path=f,clip={"x":0,"y":0,"width":540,"height":675})
        Image.open(f).convert('RGB').save(f,optimize=True)
    b.close()
print("ok")

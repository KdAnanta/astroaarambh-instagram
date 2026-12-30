"""Product Reel (1080x1920, 30 fps, ~15 s) for @astroaarambhstore.

Usage: python3 tools/reel.py spec.json out.mp4 [--frames 0,3.5,8,11.5,14]

The page is driven by a timeline function setT(t); Playwright steps the clock,
takes JPEG frames and pipes them into one ffmpeg encode. The product photo is
always shown whole (contain), only scaled and moved. No music: the owner adds a
trending sound in the Instagram app, which also helps reach.
Style: calm and premium (slow push-in, soft fades, serif type, hairline gold).
Text stays inside the Reels safe zone (clear of the top bar, the caption area at
the bottom and the button column on the right).
"""
import json, pathlib, subprocess, sys, shutil
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
FPS, DUR, W, H = 30, 15.0, 1080, 1920

def font_css():
    faces = [("Corm", "cormorant-garamond-latin-500-normal", 500, "normal"),
             ("Corm", "cormorant-garamond-latin-600-normal", 600, "normal"),
             ("Corm", "cormorant-garamond-latin-700-normal", 700, "normal"),
             ("Corm", "cormorant-garamond-latin-500-italic", 500, "italic"),
             ("Josefin", "josefin-sans-latin-300-normal", 300, "normal"),
             ("Josefin", "josefin-sans-latin-400-normal", 400, "normal"),
             ("Josefin", "josefin-sans-latin-600-normal", 600, "normal")]
    return "".join(f"@font-face{{font-family:'{f}';font-weight:{w};font-style:{st};src:url('{(ROOT/'fonts'/(n+'.woff2')).as_uri()}')}}"
                   for f, n, w, st in faces)

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>__FONTS__
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:Josefin;font-weight:300;color:__IVORY__;
 background:radial-gradient(ellipse 80% 55% at 50% 38%,__BG1__,__BG2__ 85%)}
#grain{position:absolute;inset:0;opacity:.07;mix-blend-mode:overlay;
 background:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")}
#veil{position:absolute;inset:0;background:#000;z-index:9}
.abs{position:absolute;left:0;right:0;text-align:center;will-change:transform,opacity,clip-path}
#brand{top:232px;font-weight:600;font-size:24px;letter-spacing:12px;color:__GOLD__}
#wrap{position:absolute;left:50%;top:__CT__px;width:__CW__px;height:__CH__px;margin-left:-__CWH__px}
#line{position:absolute;inset:-22px;border:1.5px solid __GOLD__;opacity:.55}
#card{position:absolute;inset:0;overflow:hidden;background:#fff;box-shadow:0 40px 90px rgba(0,0,0,.55)}
#card i{position:absolute;inset:0;background:url('__IMG__') center/contain no-repeat;transform-origin:50% 50%}
.t{top:__TY__px;padding:0 110px}
.eb{font-weight:600;font-size:24px;letter-spacing:9px;color:__GOLD__;margin-bottom:26px}
.serif{font-family:Corm;font-weight:500;line-height:1.08;text-wrap:balance;font-variant-numeric:lining-nums}
.it{font-family:Corm;font-style:italic;font-weight:500}
.rule{width:0;height:1.5px;background:__GOLD__;margin:30px auto}
#hook .serif{font-size:80px}
#name .serif{font-weight:700;font-size:72px;letter-spacing:5px;text-transform:uppercase}
#name .meta{font-size:28px;letter-spacing:6px;text-transform:uppercase;opacity:.85}
#bens .row{font-size:40px;letter-spacing:1px;padding:20px 0;border-bottom:1px solid __GOLD__44;opacity:0}
#bens .row:last-child{border:0}
#price .serif{font-weight:600;font-size:160px;line-height:1}
#price .meta{font-size:28px;letter-spacing:6px;text-transform:uppercase;margin-top:18px}
#price .meta s{text-decoration-thickness:1.5px}
#price .rate{font-size:28px;letter-spacing:2px;opacity:.75;margin-top:16px}
#end .serif{font-size:64px}
#end .site{font-size:34px;letter-spacing:4px;margin-top:8px}
#end .bio{display:inline-block;margin-top:34px;padding:18px 54px;border:1.5px solid __GOLD__;font-weight:600;font-size:26px;letter-spacing:8px;color:__GOLD__}
</style></head><body>
<div id="grain"></div>
<div id="brand" class="abs">ASTRO AARAMBH</div>
<div id="wrap"><div id="line"></div><div id="card"><i></i></div></div>
<div id="hook" class="abs t"><div class="eb">__EYEBROW__</div><div class="serif">__HOOK__</div></div>
<div id="name" class="abs t"><div class="serif">__TITLE__</div><div class="rule"></div><div class="meta">__SUB__</div></div>
<div id="bens" class="abs t">__BENS__</div>
<div id="price" class="abs t"><div class="serif">&#8377;__PRICE__</div><div class="meta">MRP <s>&#8377;__MRP__</s> &nbsp;&#183;&nbsp; __OFF__% off</div><div class="rate">__STARS__</div></div>
<div id="end" class="abs t"><div class="it serif">__ENDLINE__</div><div class="site">astroaarambh.store</div><div class="bio">LINK IN BIO</div></div>
<div id="veil"></div>
<script>
const $=id=>document.getElementById(id);
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
const p=(t,a,b)=>cl((t-a)/(b-a));
const ease=x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;     // in-out cubic: calm, no bounce
// a text block that rises in with a soft mask between a and b
function block(id,t,a,b){const i=ease(p(t,a,a+.9)),o=ease(p(t,b-.6,b)),e=$(id);
 e.style.opacity=i*(1-o);e.style.transform=`translateY(${(1-i)*26-o*16}px)`;
 e.style.clipPath=`inset(0 0 ${(1-i)*100}% 0)`;return i*(1-o)}
function setT(t){
 $('veil').style.opacity=1-ease(p(t,0,.9))+ease(p(t,14.3,15));   // fade from and to black
 const z=1+0.07*ease(p(t,0,15));                                  // slow push-in
 $('card').firstElementChild.style.transform=`scale(${1+0.04*ease(p(t,0,15))})`;
 $('wrap').style.transform=`scale(${z*0.97+0.03*ease(p(t,0,1.4))})`;
 $('line').style.transform=`scale(${1+0.02*Math.sin(t*0.4)})`;
 $('brand').style.opacity=ease(p(t,.6,1.6));
 block('hook',t,.8,3.6);
 block('name',t,3.7,7.1); document.querySelector('#name .rule').style.width=(220*ease(p(t,4.3,5.3)))+'px';
 block('bens',t,7.2,10.7);
 [...$('bens').children].forEach((r,i)=>{const a=ease(p(t,7.4+i*.45,8.2+i*.45));r.style.opacity=a;r.style.transform=`translateY(${(1-a)*14}px)`});
 block('price',t,10.8,13.4);
 block('end',t,13.5,99);
}
window.setT=setT;setT(0);
</script></body></html>"""

def build(spec):
    photo = ROOT / "photos" / spec["photo"]
    png = ROOT / ".cache" / (photo.stem + ".png")
    png.parent.mkdir(exist_ok=True)
    if not png.exists():
        Image.open(photo).convert("RGB").save(png)
    w, h = Image.open(png).size
    cw = 760; ch = round(cw * h / w)
    if ch > 760: ch = 760; cw = round(ch * w / h)
    ct = 360 + (760 - ch) // 2
    off = round(100 - spec["price"] * 100 / spec["mrp"])
    bens = "".join(f'<div class="row">{b}</div>' for b in spec["benefits"][:3])
    stars = f'Rated {spec["rating"]} &#9733; by {spec["reviews"]} customers' if spec.get("rating") else ""
    rep = {"__FONTS__": font_css(), "__BG1__": spec.get("bg1", "#123528"), "__BG2__": spec.get("bg2", "#06120d"),
           "__GOLD__": spec.get("gold", "#d6bd85"), "__IVORY__": spec.get("ivory", "#f3ead8"),
           "__IMG__": png.resolve().as_uri(), "__CW__": cw, "__CWH__": cw // 2, "__CH__": ch, "__CT__": ct,
           "__TY__": 1210, "__EYEBROW__": spec.get("eyebrow", "NEW ARRIVAL"), "__HOOK__": spec["hook"],
           "__TITLE__": spec["title"], "__SUB__": spec["sub"], "__BENS__": bens,
           "__PRICE__": f"{spec['price']:,}", "__MRP__": f"{spec['mrp']:,}", "__OFF__": off, "__STARS__": stars,
           "__ENDLINE__": spec.get("endline", "Energised for you.")}
    html = PAGE
    for k, v in rep.items():
        html = html.replace(k, str(v))
    return html

def main():
    spec = json.loads(pathlib.Path(sys.argv[1]).read_text())
    out = pathlib.Path(sys.argv[2])
    stills = [float(x) for x in sys.argv[sys.argv.index("--frames") + 1].split(",")] if "--frames" in sys.argv else None
    page_file = ROOT / ".cache" / "_reel.html"
    page_file.parent.mkdir(exist_ok=True)
    page_file.write_text(build(spec), encoding="utf-8")
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=shutil.which("google-chrome") or None)
        pg = br.new_page(viewport={"width": W, "height": H})
        pg.goto(page_file.as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(400)
        if stills:
            for t in stills:
                pg.evaluate(f"setT({t})")
                pg.screenshot(path=str(out.with_name(f"{out.stem}_t{t}.jpg")), type="jpeg", quality=88)
            br.close(); return
        tmp = out.with_name(out.stem + ".part.mp4")
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
                               "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                               "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
        for f in range(int(DUR * FPS)):
            pg.evaluate(f"setT({f / FPS})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
        ff.stdin.close(); ff.wait(); br.close()
        if ff.returncode != 0:
            sys.exit("ffmpeg failed")
        tmp.rename(out)

if __name__ == "__main__":
    main()

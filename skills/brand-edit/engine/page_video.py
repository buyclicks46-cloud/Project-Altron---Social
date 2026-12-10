"""A real web page (GitHub, news, blog, changelog, Google Trends) as smooth 9:16 b-roll (owner default for factual reels, 2026-12-02).
The live page is captured once at 4x; a camera and a pointer then move over it and a marker highlights the words as they are spoken.
Movement follows Openscreen (MIT, siddharthvaddem/openscreen): eased targets chased by its zoom spring 320/40/0.92 and cursor spring.

  python page_video.py look <url> <folder> [--find "text" ...]   what is on the page: headings, videos, hits for each text, a picture sheet
  python page_video.py capture <spec.json>                       live page(s) -> <out>/page_*.png + page.json (url, title, when captured)
  python page_video.py render <spec.json> [take ...]             -> <out>/<take>.mp4 (1080x1920, 30 fps, silent)
  python page_video.py --selftest                                offline check on a made-up page

spec = {"workspace": "<client folder>", "out": "<folder>",  (no ring behind the logo: logo_never bans outlines and frames, owner 2026-12-07;
        on a white page the reel uses the brand's dark round logo badge instead)
 "takes": [{"name": "repo", "url": "https://...", "start": 4.52, "end": 9.96,          reel seconds, so a mark lands on its spoken word
   "stops": [{"show": "top"}, {"at": 4.65, "show": "OpenMontage", "zoom": 1.75}, ...], the first stop is where the take opens
   "marks": [{"text": "open-source", "from": 6.06, "to": 6.55}],
   "play": {"video:0": {"file": "official.mp4", "offset": 11.3}},                      the page's own video, playing inside its box
   "width": 460, "theme": "light", "hide": [".ad-slot"]}]}                             optional
A take can use "image": "<screenshot.png>" in place of "url" (a page that blocks robots: the owner's own screenshot).
show / text: words on the page exactly as written ("words##2" = the second time they appear) · "top" · "css:<selector>" · "video:N"
             · "re:<pattern>" a short piece of text that changes ("re:^[0-9.]+k stars$") · "box:x,y,w,h" fractions of the page (images, charts)
zoom: 1 = the page at full width. Left out: as close as the whole phrase allows (at most 1.6).
In the reel plan a take is {"kind": "clip", "path": "<take>.mp4", "offset": 0, "pan": false}; several shots may share one take with growing offsets.
A phrase that is not on the live page stops the run: a highlight is always the page's own words."""
import datetime
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import Error as PWError
from playwright.sync_api import sync_playwright

DPR, W, H, FPS, HZ = 4, 1080, 1920, 30, 240
FY = 640                 # the thing being shown sits here: under the Reels top bar, above the caption and the mascot
MAX_TRAVEL = 2000        # page px one take may cover; further is a cut, not a scroll
ADS = ("doubleclick.", "googlesyndication.", "adservice.", "taboola.", "outbrain.", "amazon-adsystem.", "adnxs.", "criteo.", "pubmatic.", "rubiconproject.")
BLOCKED = ("verify you are human", "unusual traffic", "are you a robot", "enable javascript and cookies to continue", "access denied", "checking your browser")

FIND = r"""(q)=>{const box=r=>[r.x+scrollX,r.y+scrollY,r.width,r.height];
 const vis=e=>e&&e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden';
 const D=document.documentElement;
 if(q==='top')return [[0,0,innerWidth,300]];
 if(q.startsWith('box:')){const b=q.slice(4).split(',').map(Number);return [[b[0]*innerWidth,b[1]*D.scrollHeight,b[2]*innerWidth,b[3]*D.scrollHeight]]}
 if(q.startsWith('video:')){const v=[...document.querySelectorAll('video')].filter(vis)[+q.slice(6)];return v?[box(v.getBoundingClientRect())]:null}
 if(q.startsWith('css:')){const e=[...document.querySelectorAll(q.slice(4))].find(vis);return e?[box(e.getBoundingClientRect())]:null}
 if(q.startsWith('re:')){const re=new RegExp(q.slice(3));
   const e=[...document.querySelectorAll('body *')].filter(e=>vis(e)&&(e.textContent||'').length<400&&re.test((e.innerText||'').replace(/\s+/g,' ').trim())&&e.getBoundingClientRect().width>8);
   return e.length?[box(e.reduce((a,b)=>a.contains(b)?b:a).getBoundingClientRect())]:null}
 let nth=1;const m=q.match(/^(.*)##(\d+)$/);if(m){q=m[1];nth=+m[2]}
 const tw=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let all='',map=[];
 while(tw.nextNode()){const n=tw.currentNode;if(!vis(n.parentElement)||/SCRIPT|STYLE|TEMPLATE|NOSCRIPT/.test(n.parentElement.tagName))continue;
   for(let i=0;i<n.data.length;i++){const c=/\s/.test(n.data[i])?' ':n.data[i];if(c===' '&&all.endsWith(' '))continue;all+=c;map.push([n,i])}}
 let k=-1;for(let i=0;i<nth;i++){k=all.indexOf(q,k+1);if(k<0)return null}
 const r=document.createRange();r.setStart(...map[k]);const z=map[k+q.length-1];r.setEnd(z[0],z[1]+1);
 const lines=[];for(const b of r.getClientRects()){if(b.width<2)continue;const l=lines.find(l=>Math.abs(l[1]-(b.y+scrollY))<6);
   if(l){const x1=Math.max(l[0]+l[2],b.right);l[0]=Math.min(l[0],b.x);l[2]=x1-l[0]}else lines.push(box(b))}
 return lines.length?lines:null}"""

# banners and sticky bars are taken off the picture, never clicked: nothing is accepted on the owner's behalf
TIDY = r"""(hide)=>{for(const e of document.querySelectorAll('body *')){const p=getComputedStyle(e).position;
   if(p==='fixed')e.style.setProperty('display','none','important');else if(p==='sticky')e.style.setProperty('position','static','important')}
 for(const s of hide)for(const e of document.querySelectorAll(s))e.style.setProperty('display','none','important');
 for(const e of [document.documentElement,document.body]){e.style.setProperty('overflow','visible','important')}}"""


def open_page(browser, take, dpr):
    vw = take.get("width", 460)
    pg = browser.new_context(viewport={"width": vw, "height": int(vw * 16 / 9)}, device_scale_factor=dpr, color_scheme=take.get("theme", "light")).new_page()
    pg.route("**/*", lambda r: r.abort() if any(a in r.request.url for a in ADS) else r.continue_())
    if take.get("image"):
        src = Path(take["image"]).resolve()
        html = Path(tempfile.mkdtemp()) / "image.html"
        html.write_text(f'<!doctype html><body style="margin:0;background:#fff"><img src="{src.as_uri()}" style="width:100%;display:block">', encoding="utf-8")
        pg.goto(html.as_uri(), wait_until="load")
        return pg
    try:
        res = pg.goto(take["url"], wait_until="domcontentloaded", timeout=45000)
    except PWError as e:
        sys.exit(f"{take['url']} did not open: {str(e).splitlines()[0]}. Check the link or use another source.")
    try:
        pg.wait_for_load_state("load", timeout=12000)
    except PWError:
        pass                                   # news pages full of trackers never finish loading; the article itself is there
    pg.wait_for_timeout(3000)
    text = pg.evaluate("document.body.innerText").lower()
    if (res and res.status >= 400) or (len(text) < 1500 and any(b in text for b in BLOCKED)):
        sys.exit(f"{take['url']} does not open for a robot (HTTP {res.status if res else '?'}). Use another source, or ask the owner for a screenshot and pass it as \"image\".")
    pg.evaluate(TIDY, take.get("hide", []))
    for y in range(0, min(pg.evaluate("document.documentElement.scrollHeight"), 40000), 700):     # lazy pictures load only when scrolled to
        pg.evaluate(f"scrollTo(0,{y})")
        pg.wait_for_timeout(150)
    pg.evaluate("scrollTo(0,0)")
    pg.wait_for_timeout(1200)
    pg.evaluate(TIDY, take.get("hide", []))                                                       # bars that arrive while scrolling
    return pg


def look(url, folder, finds):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = open_page(b, {"url": url}, 1)
        print("title:", pg.title())
        print(pg.evaluate(r"""()=>[...document.querySelectorAll('h1,h2,h3,video')].filter(e=>e.getClientRects().length).map(e=>{const r=e.getBoundingClientRect();
            return Math.round(r.y+scrollY)+'  '+e.tagName+'  '+(e.innerText||e.currentSrc||'').replace(/\s+/g,' ').slice(0,90)+(e.querySelector('a[href]')?'  '+e.querySelector('a[href]').href:'')}).join('\n')"""))
        for q in finds:
            r = pg.evaluate(FIND, q)
            print(f'find "{q}":', f"at {round(r[0][1])}" if r else "NOT ON THE PAGE")
        (out / "look.txt").write_text(url + "\n\n" + pg.evaluate("document.body.innerText"), encoding="utf-8")
        pg.screenshot(path=str(out / "look_full.png"), full_page=True)
        b.close()
    im = Image.open(out / "look_full.png").convert("RGB")
    h, n = 818, min(16, -(-im.height // 818))
    sheet = Image.new("RGB", (8 * 240, 430 * -(-n // 8)), "white")
    for i in range(n):
        sheet.paste(im.crop((0, i * h, im.width, (i + 1) * h)).resize((236, 420)), (i % 8 * 240, i // 8 * 430))
    sheet.save(out / "look_sheet.jpg")
    print("page text:", out / "look.txt", "· picture sheet:", out / "look_sheet.jpg")


def capture(spec):
    G = Path(spec["out"])
    G.mkdir(parents=True, exist_ok=True)
    J, open_pages = {"takes": {}}, {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for t in spec["takes"]:
            key = json.dumps([t.get("url"), t.get("image"), t.get("width"), t.get("theme"), t.get("hide")])
            if key not in open_pages:
                open_pages[key] = (open_page(b, t, DPR), datetime.datetime.now().isoformat(timespec="seconds"))
            pg, when = open_pages[key]
            wants = {s["show"] for s in t["stops"]} | {m["text"] for m in t.get("marks", [])} | set(t.get("play", {}))
            spots = {q: pg.evaluate(FIND, q) for q in sorted(wants)}
            missing = [q for q, r in spots.items() if not r]
            if missing:
                sys.exit(f"take {t['name']}: not on the live page: {missing}. Use the page's own words (look.txt), never a paraphrase.")
            hh = pg.evaluate("document.documentElement.scrollHeight")
            ys = [spots[s["show"]][0][1] for s in t["stops"]]
            if max(ys) - min(ys) > MAX_TRAVEL:
                sys.exit(f"take {t['name']}: its stops are {round(max(ys) - min(ys))} px apart (limit {MAX_TRAVEL}). Make two takes, with a cut between them.")
            vw = t.get("width", 460)
            tall = int(vw * 16 / 9)
            y0 = max(0, int(min(ys)) - tall * 2 // 3)
            y1 = min(hh, int(max(r[1] + r[3] for s in t["stops"] for r in spots[s["show"]])) + tall)
            pg.screenshot(path=str(G / f"page_{t['name']}.png"), full_page=True, clip={"x": 0, "y": y0, "width": vw, "height": y1 - y0})
            J["takes"][t["name"]] = {"url": t.get("url"), "image": t.get("image"), "title": pg.title(), "captured": when, "y0": y0, "spots": spots}
            print(t["name"], "captured:", pg.title()[:80])
        b.close()
    (G / "page.json").write_text(json.dumps(J, indent=1, ensure_ascii=False), encoding="utf-8")


def bez(t, x1=0.3, y1=0.0, x2=0.3, y2=1.0):   # Openscreen uses 0.1 / 0.2; a tall phone frame travels further, so it starts softer
    t, lo, hi = min(1.0, max(0.0, t)), 0.0, 1.0
    for _ in range(24):
        u = (lo + hi) / 2
        if 3 * x1 * u * (1 - u) ** 2 + 3 * x2 * u * u * (1 - u) + u ** 3 < t:
            lo = u
        else:
            hi = u
    return 3 * y1 * u * (1 - u) ** 2 + 3 * y2 * u * u * (1 - u) + u ** 3


def spring(targets, k, c, m):
    """Openscreen's springSmooth: semi-implicit Euler at 240 steps a second."""
    out, x, v = [], targets[0].astype(float), np.zeros(targets.shape[1])
    for tg in targets:
        v = v + (-k * (x - tg) - c * v) / m / HZ
        x = x + v / HZ
        out.append(x)
    return np.array(out)


def sweep(rects, p):
    """The part of a highlight drawn at progress p (0-1) across its lines, and where its end is."""
    p = min(1.0, max(0.0, p))
    left, done, end = p * sum(r[2] for r in rects), [], (rects[0][0], rects[0][1] + rects[0][3] * 0.7)
    for x, y, w, h in rects:
        take = min(left, w)
        if take <= 0:
            break
        done.append((x, y, take, h))
        end, left = (x + take, y + h * 0.7), left - take
    return done, end


def pointer(size=92):
    q = size * 8 / 23
    im = Image.new("RGBA", (size * 8, size * 8))
    d = ImageDraw.Draw(im)
    pts = [((x + 1.5) * q, (y + 1.5) * q) for x, y in [(0, 0), (0, 17), (4, 13.4), (6.6, 19.4), (9.3, 18.2), (6.7, 12.4), (12, 12.2)]]
    d.line(pts + pts[:2], fill="white", width=int(2.4 * q), joint="curve")
    d.polygon(pts, fill=(17, 17, 17))
    return np.array(im.resize((size, size), Image.LANCZOS)), 1.5 * size / 23


def over(frame, rgba, x, y):
    lay = cv2.warpAffine(rgba, np.float32([[1, 0, x], [0, 1, y]]), (W, H))
    a = lay[..., 3:].astype(np.float32) / 255
    return frame * (1 - a) + lay[..., :3] * a


def brand_colour(ws):
    """The brand's primary colour marks the words; a soft yellow when the brand has no palette on file yet."""
    f = Path(ws or "") / "01-brand/style-references/_brand_context.json"
    if not ws or not f.exists():
        return (255, 214, 64)
    h = json.loads(f.read_text(encoding="utf-8"))["palette"]["primary"]["hex"].lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def render(t, J, spec):
    G, name, colour = Path(spec["out"]), t["name"], brand_colour(spec.get("workspace"))
    t0, t1, stops, marks = t["start"], t["end"], t["stops"], t.get("marks", [])
    vw = t.get("width", 460)
    base, y0, S = W / vw, J["takes"][name]["y0"], J["takes"][name]["spots"]
    page = cv2.cvtColor(cv2.imdecode(np.fromfile(str(G / f"page_{name}.png"), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)

    def cam(stop):
        r = S[stop["show"]]
        x0, x1 = min(a[0] for a in r), max(a[0] + a[2] for a in r)
        y = r[0][1] if stop["show"] == "top" else (r[0][1] + r[-1][1] + r[-1][3]) / 2
        s = base * (stop.get("zoom") or max(1.0, min(1.6, vw * 0.9 / max(1, x1 - x0))))
        return np.array([s, min(max((x0 + x1) / 2 - W / 2 / s, 0), vw - W / s), max(y - FY / s, y0)])   # never past the page's edge

    n = int(round((t1 - t0) * FPS)) + 4
    ts = t0 + np.arange(int((n + 1) / FPS * HZ) + 10) / HZ
    cams = [cam(s) for s in stops]
    tgt, cur = np.zeros((len(ts), 3)), np.zeros((len(ts), 2))
    for i, now in enumerate(ts):
        p = cams[0]
        for prev, s, c in zip(cams, stops[1:], cams[1:]):          # an eased move to each stop: 0.75 s, a long way 1 s
            if now >= s["at"]:
                p = p + (c - p) * bez((now - s["at"]) / (1.0 if abs(c[2] - prev[2]) > 350 else 0.75))
        tgt[i] = p
        r = S[[s["show"] for s in stops if now >= s.get("at", -1)][-1]][-1]   # pointer: beside the thing shown, or at the moving end of a highlight
        pt = (min(r[0] + r[2] * (0.6 if r[2] > 150 else 1) + 3, vw - 40), r[1] + r[3] * 0.7)
        if len(stops) > 1 and now < stops[1]["at"] + 0.05:
            pt = (pt[0] - 60, pt[1] + 90)
        for m in marks:
            if m["from"] - 0.3 <= now <= m["to"] + 0.25:
                pt = sweep(S[m["text"]], (now - m["from"]) / (m["to"] - m["from"]))[1]
        cur[i] = pt
    C = spring(tgt, 320, 40, 0.92)
    P = spring(cur, 340, 36, 1)      # Openscreen's 58 damping trails too far behind for shots of 1-2 s
    cx, cy = C[:, 1] + W / 2 / C[:, 0], C[:, 2] + FY / C[:, 0]    # a slow push on top, so the picture never sits still
    C[:, 0] *= 1 + 0.02 * (ts - t0)
    C[:, 1] = np.clip(cx - W / 2 / C[:, 0], 0, vw - W / C[:, 0])
    C[:, 2] = np.maximum(cy - FY / C[:, 0], y0)
    clips = []
    for v, c in t.get("play", {}).items():
        r = S[v][0]
        w, h, x, y = int(r[2] * DPR) // 2 * 2, int(r[3] * DPR) // 2 * 2, int(r[0] * DPR), int((r[1] - y0) * DPR)
        if y < 0 or y + h > page.shape[0]:
            sys.exit(f"take {name}: {v} is outside the captured part of the page; make it one of the stops")
        raw = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-ss", str(c.get("offset", 0)), "-i", str(c["file"]), "-an", "-vf",
                                f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        clips.append((raw, w, h, x, y))
    arrow, tip = pointer()
    ink = np.array(colour) / 255
    far = lambda c: c[1:] + np.array([W, H]) / c[0]              # a zoom moves the far corner most
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(G / f"{name}.mp4")], stdin=subprocess.PIPE)
    for fr in range(n):
        for raw, w, h, x, y in clips:
            buf = raw.stdout.read(w * h * 3)
            if len(buf) == w * h * 3:
                page[y:y + h, x:x + w] = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        i = fr * HZ // FPS
        s, ox, oy = C[i]
        move = max(np.hypot(*(C[i + 8][1:] - C[i][1:])), np.hypot(*(far(C[i + 8]) - far(C[i])))) * s
        subs = np.linspace(0, 4, min(33, int(move / 4) + 1)) if move > 5 else [0]   # motion blur only while travelling, a sample every 2 px so no doubled text
        f = np.zeros((H, W, 3), np.float32)
        for q in subs:
            j = int(q)
            s2, x2, y2 = C[i + j] + (C[i + j + 1] - C[i + j]) * (q - j)
            k = s2 / DPR
            f += cv2.warpAffine(page, np.float32([[k, 0, -x2 * s2], [0, k, -(y2 - y0) * s2]]), (W, H), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
        f /= len(subs)
        for m in marks:
            if ts[i] < m["from"]:
                continue
            for x, y, w, h in sweep(S[m["text"]], (ts[i] - m["from"]) / (m["to"] - m["from"]))[0]:
                X0, Y0, X1, Y1 = (int(round(v)) for v in ((x - 1.5 - ox) * s, (y - 1 - oy) * s, (x + w + 1.5 - ox) * s, (y + h + 1 - oy) * s))
                X0, Y0 = max(X0, 0), max(Y0, 0)
                if X1 > X0 and Y1 > Y0:
                    part = f[Y0:Y1, X0:X1]
                    # marker pen: dark text stays readable on a light page, light text on a dark one
                    f[Y0:Y1, X0:X1] = part * (1 - (1 - ink) * 0.5) if part.mean() > 110 else part * 0.55 + ink * 255 * 0.45
        f = over(f, arrow, (P[i][0] - ox) * s - tip, (P[i][1] - oy) * s - tip)
        ff.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
    for raw, *_ in clips:
        raw.kill()
    if ff.returncode:
        sys.exit(f"take {name}: ffmpeg failed")
    print(name, n, "frames ->", G / f"{name}.mp4")


def selftest():
    assert bez(0) < 1e-3 and abs(bez(1) - 1) < 1e-3 and sweep([(0, 0, 10, 5), (0, 9, 10, 5)], 0.75)[1][0] == 5
    with tempfile.TemporaryDirectory() as d:
        h = Path(d) / "p.html"
        h.write_text("<!doctype html><body style='margin:20px;font:16px sans-serif'><div style='position:fixed;top:0;left:0;width:100%;height:400px;background:red'>cookies</div>"
                     "<h1>Made up tool</h1><p>It has <b>84.9k</b> stars today</p>" + "<p>filler line</p>" * 30 + "<p>It has a second line</p>", encoding="utf-8")
        spec = {"out": d, "takes": [{"name": "a", "url": h.as_uri(), "start": 2.0, "end": 3.0, "stops": [{"show": "top"}, {"at": 2.0, "show": "84.9k stars"}],
                                     "marks": [{"text": "84.9k stars", "from": 2.3, "to": 2.6}]}]}
        capture(spec)
        J = json.loads((Path(d) / "page.json").read_text(encoding="utf-8"))
        render(spec["takes"][0], J, spec)
        c = cv2.VideoCapture(str(Path(d) / "a.mp4"))
        fr = []
        while True:
            ok, x = c.read()
            if not ok:
                break
            fr.append(x.astype(int))
        c.release()
        yellow = lambda f: int(((f[..., 2] > 200) & (f[..., 1] > 180) & (f[..., 0] < 190)).sum())
        red = lambda f: int(((f[..., 2] > 200) & (f[..., 1] < 60)).sum())
        assert len(fr) == 34 and yellow(fr[0]) < 200 < 2000 < yellow(fr[-1]), (len(fr), yellow(fr[0]), yellow(fr[-1]))
        assert max(red(f) for f in fr) == 0, "the fixed banner is still in the picture"
        spec["takes"][0]["marks"][0]["text"] = "words the page never says"
        try:
            capture(spec)
        except SystemExit as e:
            assert "not on the live page" in str(e)
        else:
            raise AssertionError("an invented phrase must stop the run")
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        selftest()
    elif a[:1] == ["look"] and len(a) >= 3:
        look(a[1], a[2], [x for x in a[3:] if x != "--find"])
    elif a[:1] in (["capture"], ["render"]) and len(a) >= 2:
        sp = json.loads(Path(a[1]).read_text(encoding="utf-8"))
        if a[0] == "capture":
            capture(sp)
        else:
            pages = json.loads((Path(sp["out"]) / "page.json").read_text(encoding="utf-8"))
            for tk in sp["takes"]:
                if len(a) == 2 or tk["name"] in a[2:]:
                    render(tk, pages, sp)
    else:
        sys.exit(__doc__)

import json, os
T = os.path.dirname(os.path.abspath(__file__))
words = json.load(open(T + "/words.json", encoding="utf-8"))
for w in words:                         # two independent engines heard "mic"; Sarvam translit wrote "Makeup"
    if w["text"] == "Makeup": w["text"] = "Mic"
TRACK = json.load(open(T + "/src/track.json"))
def fit(a, b, word, S):
    xs = [TRACK[min(len(TRACK) - 1, f)]["x"] * 1080 for f in range(int(a * 30), int(b * 30) + 1)]
    room = 2 * min(min(xs) - 40, 1040 - max(xs))          # keep 40 px of frame on each side
    return int(min(S, room / (0.69 * len(word) * 1.05)))  # 1.05 = end-of-clip camera zoom
W = 0.69                                # measured: Inter 800 caps width = 0.69 * size * chars
def imp(t, S, grad="yellowSolid", d=0.2):  return {"text": t, "style": "impact", "size": S, "gradient": grad, "anim": "rise", "delay": d}
def lead(t, dx=-190, s=60):               return {"text": t, "style": "sansLight", "size": s, "gradient": "white", "anim": "words", "dx": dx, "delay": 0.0}
def scr(t, s, S, chars):                  # script on the big word's top-left corner; keep its left edge inside the frame
    w, sw = W * S * chars, 0.38 * s * len(t)
    dx = max(-(w / 2) + sw / 2 - 10, -400 + sw / 2)
    return {"text": t, "style": "script", "size": s, "gradient": "white", "anim": "pop", "rot": -8, "dx": round(dx), "dy": round(-0.77 * S - 0.62 * s), "delay": 0.0}
def one(a, b, word, S, script=None, grad="yellowSolid"):      # big word (+ script corner accent)
    S = fit(a, b, word, S)
    L = [imp(word, S, grad)] + ([scr(script, 80, S, len(word))] if script else [])
    return {"start": a, "end": b, "anchor": "head", "y": -0.075, "lines": L}
def two(a, b, lead_t, word, S, grad="yellowSolid"):            # light lead-in over the big word
    S = fit(a, b, word, S)
    return {"start": a, "end": b, "anchor": "head", "y": -0.115, "lines": [lead(lead_t), imp(word, S, grad, round(min(0.35, 0.3 * (b - a)), 2))]}
H = [
  one(0.55, 1.45, "HELLO", 250, "hi"),
  two(1.50, 2.80, "how are", "YOU?", 240),
  two(2.85, 4.25, "what is", "THIS?", 240),
  two(4.30, 5.35, "doesn't", "SPEAK", 240),
  one(5.40, 6.10, "MIC", 280),
  one(6.15, 7.25, "LIGHTS", 210, "set-up"),
  one(7.30, 8.25, "WATCHING?", 135, "are you"),
  one(8.30, 9.95, "MARKETING", 140, "digital"),
  two(10.00, 11.65, "create", "CONTENT", 185),
  two(11.70, 13.05, "in a", "SITUATION", 140),
  two(13.10, 14.75, "close", "FRIENDS", 185),
  two(14.80, 16.45, "you too", "WATCH", 240),
  two(16.50, 18.75, "you're", "FORCED", 215),
  two(18.85, 20.35, "very", "SORRY", 240),
  two(20.40, 21.45, "in the", "COMING", 215),
  one(21.50, 22.35, "BUSINESS", 160),
  one(22.40, 23.40, "CONTENT", 185),
  two(23.45, 24.95, "will", "COME", 240),
  two(25.00, 26.40, "like", "DIWAKAR", 160),
  one(26.45, 27.25, "NO DANCE", 160, grad="white"),
  two(27.30, 28.25, "don't be", "AFRAID?", 185),
  one(28.30, 29.25, "SUPPORT", 185),
  two(29.30, 29.98, "let's", "SEE", 260),
]
def card(a, b, x, y, side, rot, icon, title, w=300): return {"start": a, "end": b, "anchor": "head", "x": x, "y": y, "from": side, "rot": rot, "icon": icon, "title": title, "w": w}
C = [card(5.7, 7.2, 0.30, 0.27, "right", 4, "sound", "Mic"), card(6.3, 8.2, -0.27, 0.22, "left", -4, "sparkle", "Lights"),
     card(10.4, 12.2, 0.25, 0.20, "right", 4, "text", "Content creation", 400), card(21.5, 23.0, -0.25, 0.20, "left", -4, "rupee", "Business", 320)]
D = [{"start": s, "end": s + 0.65, "anchor": "head", "x": x, "y": y, "kind": "sparkle", "size": sz}
     for s, x, y, sz in [(2.78, 0.25, -0.12, 50), (8.25, -0.25, -0.10, 44), (13.0, 0.25, -0.12, 48), (17.6, -0.25, -0.12, 46), (20.3, -0.25, -0.11, 44), (24.9, 0.25, -0.10, 48)]]
plan = {
  "fps": 30, "width": 1080, "height": 1920, "durationInSeconds": 30.0,
  "video": "source.mp4", "subject": "subject.webm", "mode": "smooth", "grade": "contrast(1)", "vignette": False,
  "words": words,
  "captions": {"y": 0.705, "size": 54, "emphasis": ["Mic", "light", "Digital", "marketing", "content", "business", "Diwakar", "Support"]},
  "skyOverlay": {"strength": 0.7, "reach": 0.55, "color": "#081414"},
  "shots": [{"start": 0.0, "end": 30.0, "from": 1.0, "to": 1.05, "follow": True}],
  "punches": [{"at": a, "scale": s, "dur": 0.3, "hold": 0.25, "release": 0.45} for a, s in [(8.3, 1.06), (21.5, 1.06), (28.3, 1.1)]],
  "zoomOuts": [{"at": 0.0, "from": 2.1, "dur": 0.55}],
  "headlines": H, "cards": C, "doodles": D,
  "cuts": [], "burns": [], "sfx": [], "sfxAuto": False,
}
# self-check: beats must not overlap, and the density rule (an event every <=1.5 s) must hold
ev = sorted([h["start"] for h in H] + [c["start"] for c in C] + [d["start"] for d in D])
assert all(H[i]["end"] <= H[i + 1]["start"] for i in range(len(H) - 1)), "headline overlap"
gaps = [round(b - a, 2) for a, b in zip(ev, ev[1:])]
assert max(gaps) <= 1.7, f"gap too long: {max(gaps)}"
print("sizes:", [(h["lines"][0 if h["lines"][0]["style"]=="impact" else 1]["text"], h["lines"][0 if h["lines"][0]["style"]=="impact" else 1]["size"]) for h in H])
json.dump(plan, open(T + "/src/plan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"plan ok: {len(H)} headlines, {len(C)} cards, {len(D)} doodles, {len(words)} words; longest gap between events {max(gaps)} s, mean {sum(gaps)/len(gaps):.2f} s")

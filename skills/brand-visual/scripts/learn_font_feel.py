"""Give the ~1,470 Google fonts that have no Canva personality tags their feel words, LEARNED from how each font looks.
BUILD-TIME tool, runs in the vision environment (torch + CLIP), not the system Python:
  ~\\.claude-vision-data\\venv\\Scripts\\python.exe scripts\\learn_font_feel.py [--dry]
1. Render every cached font file (~\\.claude-font-data\\ttf, made by build_font_index.py) as a sample image and embed it with CLIP (cached, so re-runs are fast).
2. Features = CLIP embedding + measured shape numbers (ink, contrast, squareness, lean, width, category...) + Google's own scored style tags (Calm, Loud, Vintage, Business, Playful... 0-100 per family, published in github.com/google/fonts tags/all/families.csv, saved at ~\\.claude-font-data\\google-font-tags.csv; used when the file exists).
3. The ~480 fonts with real Canva tags are the answer key. Per feel word: logistic regression, 5-fold cross-validation x 3 repeats, scored on the held-out folds only.
4. PRECISION-FIRST: for each word the confidence cut-off is the lowest one at which held-out precision is still >= .65; the word is applied only if recall there is >= .20 and lift >= 1.5 (so it tags a useful number of fonts, and most tags are right). Others stay blank: never guessed.
5. Writes feel (+ feel_conf, feel_src='learned-clip') into references/fonts/google-fonts-index.json and appends a section to docs/eligoo-font-calibration.md.
Canva-tagged fonts keep their own tags; measured bold from font_feel.py is kept unless the learned words contradict it (then neither is applied)."""
import json, math, os, random, re, sys
from pathlib import Path
os.environ.setdefault("HF_HOME", str(Path.home() / ".claude-vision-data" / "hf"))
import numpy as np, torch
from PIL import Image, ImageDraw, ImageFont
from transformers import CLIPModel, CLIPProcessor

HERE = Path(__file__).resolve().parent; IDX = HERE.parent / "references" / "fonts" / "google-fonts-index.json"
FW = json.loads((HERE.parents[1] / "edit-asset-intelligence" / "references" / "feel-words.json").read_text(encoding="utf-8"))["pairs"]
REPORT = HERE.parents[2] / "docs" / "eligoo-font-calibration.md"
CACHE = Path(os.environ.get("CLAUDE_FONT_DATA_DIR") or Path(__file__).resolve().parents[3] / "Master Assets" / "Font Assets"); TTF = CACHE / "ttf"; EMB = CACHE / "clip_font_embeddings.npz"
pole_of = {w: p for p, ws in FW.items() for w in ws}; WORDS = list(pole_of); DRY = "--dry" in sys.argv
idx = json.loads(IDX.read_text(encoding="utf-8"))
import csv
GT = {}; GT_FILE = CACHE / "google-font-tags.csv"
if GT_FILE.exists():
    for r in csv.reader(open(GT_FILE, encoding="utf-8")):
        if len(r) >= 4 and r[2].startswith("/Expressive/"):
            try: GT.setdefault(r[0], {})[r[2].split("/")[-1]] = float(r[3]) / 100
            except ValueError: pass
GT_TAGS = sorted({t for d in GT.values() for t in d})
USE_GT = "--no-google-tags" not in sys.argv and bool(GT_TAGS)
print("Google style tags:", f"{len(GT_TAGS)} traits for {len(GT)} families" if USE_GT else "not used", flush=True)

def resolve(ws):
    g = {}
    for w in ws: g.setdefault(pole_of[w], set()).add(w)
    return sorted(w for s in g.values() if len(s) == 1 for w in s)

def ttf_of(fam):
    f = TTF / (re.sub(r"\W+", "_", fam) + f"_{idx[fam].get('measured_weight_req', 400)}.ttf"); return f if f.exists() else None

def render(path):
    im = Image.new("RGB", (224, 224), "white"); d = ImageDraw.Draw(im)
    for y, line in ((12, "Hamburg"), (82, "efonstiv"), (152, "ABC abc 123")):
        size = 60
        while size > 12:
            f = ImageFont.truetype(str(path), size)
            if f.getlength(line) <= 208: break
            size -= 2
        d.text((8, y), line, font=f, fill="black")
    return im

fams = [k for k, v in idx.items() if v.get("contrast") is not None and ttf_of(k)]
model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").eval(); proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
emb = dict(np.load(EMB, allow_pickle=True)["d"].item()) if EMB.exists() else {}
todo = [k for k in fams if k not in emb]; print(len(fams), "fonts;", len(todo), "to embed", flush=True)
for i in range(0, len(todo), 32):
    batch = todo[i:i + 32]; ims = []
    for k in batch:
        try: ims.append(render(ttf_of(k)))
        except Exception: ims.append(Image.new("RGB", (224, 224), "white"))
    with torch.no_grad():
        f = model.get_image_features(**proc(images=ims, return_tensors="pt")); f = f.pooler_output if hasattr(f, "pooler_output") else f
    f = (f / f.norm(dim=-1, keepdim=True)).numpy()
    for k, e in zip(batch, f): emb[k] = e
    if (i // 32) % 10 == 0: print(f"  {i + len(batch)}/{len(todo)}", flush=True)
if todo: np.savez(EMB, d=np.array(emb, dtype=object))

def geo(v):
    c, cl = v["category"], v["classifications"]
    return [v["contrast"], v["square"], abs(v["lean"]), v["ink"], v["xh"], v["cap"] / max(v["xh"], .01), v["avg_w"], abs(v["italic_angle"]), math.log(v["popularity"] + 1), len(v["weights"]),
            c == "Serif" or v["stroke"] in ("Serif", "Slab Serif"), v["stroke"] == "Slab Serif", c == "Sans Serif", "Display" in cl or c == "Display", c == "Handwriting" or "Handwriting" in cl, c == "Monospace"]
X = np.array([np.concatenate([emb[k], np.array(geo(idx[k]), dtype=np.float32), np.array([GT.get(k, {}).get(t, 0.0) for t in GT_TAGS] if USE_GT else [], dtype=np.float32)]) for k in fams], dtype=np.float32)
mu, sd = X[:, 512:].mean(0), X[:, 512:].std(0) + 1e-6; X[:, 512:] = (X[:, 512:] - mu) / sd
lab = [i for i, k in enumerate(fams) if idx[k]["feel_src"] == "canva-table"]; unl = [i for i, k in enumerate(fams) if idx[k]["feel_src"] != "canva-table"]
print(len(lab), "labelled,", len(unl), "unlabelled", flush=True)

def fit(Xa, ya, lam=0.05, steps=60):
    Xt = torch.tensor(Xa); yt = torch.tensor(ya, dtype=torch.float32); w = torch.zeros(Xt.shape[1], requires_grad=True); b = torch.zeros(1, requires_grad=True)
    pw = torch.tensor(max(1.0, (len(ya) - ya.sum()) / max(ya.sum(), 1)) ** 0.5)                  # soften class imbalance
    opt = torch.optim.LBFGS([w, b], max_iter=steps, line_search_fn="strong_wolfe")
    def closure():
        opt.zero_grad(); loss = torch.nn.functional.binary_cross_entropy_with_logits(Xt @ w + b, yt, pos_weight=pw) + lam * (w * w).sum() / len(yt) * 50; loss.backward(); return loss
    opt.step(closure); return w.detach(), b.detach()
def prob(m, Xa): return torch.sigmoid(torch.tensor(Xa) @ m[0] + m[1]).numpy()
def prf(pred, y):
    tp = int((pred & y).sum()); fp = int((pred & ~y).sum()); fn = int((~pred & y).sum()); p = tp / (tp + fp) if tp + fp else 0; r = tp / (tp + fn) if tp + fn else 0
    return p, r, (2 * p * r / (p + r) if p + r else 0)

Xl = X[lab]; results = {}; final = {}
for w in WORDS:
    y = np.array([w in idx[fams[i]]["feel"] for i in lab]); base = y.mean()
    if y.sum() < 15: results[w] = dict(base=base, accepted=False, why="too few examples (<15)"); continue
    oofs = []
    for seed in (1, 2, 3):
        rnd = np.random.RandomState(seed); perm = rnd.permutation(len(y)); folds = np.array_split(perm, 5); oof = np.zeros(len(y))
        for f in folds:
            tr = np.setdiff1d(perm, f); oof[f] = prob(fit(Xl[tr], y[tr]), Xl[f])
        oofs.append(oof)
    grid = []                                                                  # (threshold, mean held-out precision, mean held-out recall) over the 3 repeats
    for t in np.arange(.3, .96, .05):
        m = [prf(o >= t, y) for o in oofs]; grid.append((float(t), float(np.mean([x[0] for x in m])), float(np.mean([x[1] for x in m]))))
    cand = [g for g in grid if g[1] >= .65 and g[2] > 0]
    thr, p, r = max(cand, key=lambda g: g[2]) if cand else max(grid, key=lambda g: g[1])[0:3]
    f1 = 2 * p * r / (p + r) if p + r else 0
    ok = bool(cand) and r >= .20 and p / base >= 1.5
    results[w] = dict(base=float(base), p=p, r=r, f1=f1, thr=thr, accepted=bool(ok), why="" if ok else "no cut-off reaches 65% precision with 20% recall")
    if ok: final[w] = (fit(Xl, y), thr)
    print(f"{w:10} base {base:.0%} P {p:.2f} R {r:.2f} F1 {f1:.2f} thr {thr:.2f} -> {'APPLY' if ok else 'blank'}", flush=True)

lines = ["", "## Learned from rendered samples (CLIP + shape numbers), written by scripts/learn_font_feel.py", "",
         f"{len(lab)} Canva-tagged fonts were the answer key; {len(unl)} untagged fonts were predicted. Scores below are cross-validated (5 folds x 3 repeats, held-out folds only). Precision-first: each word's cut-off is the lowest at which held-out precision is still >= .65; a word is applied only if recall there is >= .20 and lift >= 1.5.", "",
         "| word | base rate | precision at cut-off | recall at cut-off | F1 | applied to untagged fonts? |", "|---|---|---|---|---|---|"]
for w in WORDS:
    r = results[w]; lines.append(f"| {w} | {r['base']:.0%} | " + (f"{r['p']:.2f} | {r['r']:.2f} | {r['f1']:.2f}" if "p" in r else "- | - | -") + f" | {'YES' if r['accepted'] else 'no (' + r['why'] + ')'} |")
if DRY: print("\n".join(lines)); sys.exit()
n_tag = 0
for i in unl:
    k = fams[i]; conf = {}
    if idx[k]["feel_src"].startswith("learned"): idx[k].update(feel=(["bold"] if idx[k]["feel_src"] == "learned-clip+measured" and "bold" in idx[k]["feel"] else []), feel_src="measured-rule"); idx[k].pop("feel_conf", None)
    for w, (m, thr) in final.items():
        pr = float(prob(m, X[i:i + 1])[0])
        if pr >= thr: conf[w] = round(pr, 2)
    if not conf: continue
    src0 = idx[k]["feel_src"]; existing = idx[k]["feel"] if src0 == "measured-rule" else (["bold"] if src0 == "learned-clip+measured" and "bold" in idx[k]["feel"] else [])   # measured bold only; earlier learned words are recomputed
    words = resolve(list(existing) + list(conf))
    idx[k].update(feel=words, feel_conf=conf, feel_src="learned-clip" + ("+measured" if existing else "")); n_tag += 1
IDX.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
REPORT.write_text(REPORT.read_text(encoding="utf-8").split("\n## Learned from rendered samples")[0].rstrip() + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
print(f"learned words added to {n_tag} of {len(unl)} untagged fonts; accepted words: {sorted(final)}; report appended to {REPORT}")

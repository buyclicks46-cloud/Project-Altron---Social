"""Add Google's 0-100 tag scores to the font index. Missing = absent key = not rated, never 0. Usage: build_scores.py <tags.csv> <index in> <index out>"""
import csv, json, sys
from bisect import bisect_right
GROUPS = {"Expressive": "feel", "Seasonal": "occasion", "Theme": "subject", "Purpose": "subject", "Quality": "quality"}   # everything else (Sans, Serif, Slab, Script, Monospace, Special use) = physical
# feel word -> Google traits that actually mean it. A low score on an opposite trait is NOT evidence for a word ("not awkward" is not "premium"). Only exception: modern = low Vintage, because that is era's one real axis (AUC .77 vs Canva modern).
WORDS = {"energetic": ["Active", "Excited", "Loud"], "calm": ["Calm"], "premium": ["Sophisticated", "Fancy"], "casual": ["Happy", "Childlike"], "formal": ["Business", "Competent"], "playful": ["Playful", "Cute", "Happy", "Childlike"], "retro": ["Vintage"]}
PAIRS = [("calm", "energetic"), ("casual", "premium"), ("playful", "formal"), ("retro", "modern"), ("cool", "warm"), ("soft", "bold")]

def wght_of(axis):
    """'wght@700' -> 700; 'wdth,wght@100,900' -> 900 at default width only, else None; '' -> 'any'"""
    if not axis: return "any"
    names, vals = axis.split("@"); d = dict(zip(names.split(","), map(float, vals.split(","))))
    return d["wght"] if d.get("wdth", 100) == 100 and "wght" in d else None

def at(rec, w):
    """score at weight w, interpolated between the weights Google rated, clamped at the ends"""
    if "score" in rec: return rec["score"]
    pts = sorted((float(k), x) for k, x in rec["by_wght"].items()); i = bisect_right([p[0] for p in pts], w)
    if i == 0: return pts[0][1]
    if i == len(pts): return pts[-1][1]
    (a, x), (b, y) = pts[i - 1], pts[i]; return x + (y - x) * (w - a) / (b - a)

def word_value(feel, word, w):
    vals = [at(feel[x], w) for x in WORDS[word] if x in feel]
    return round(sum(vals) / len(vals), 1) if vals else None                  # None = not rated; only rated traits count

def load(path):
    raw = {}
    for fam, axis, tag, val in (r for r in csv.reader(open(path, encoding="utf-8")) if len(r) == 4):
        w = wght_of(axis)
        if w is None: continue
        parts = tag.strip("/").split("/"); g = GROUPS.get(parts[0], "physical"); name = parts[-1] if g in ("feel", "occasion", "quality") else "/".join(parts)
        raw.setdefault(fam, {}).setdefault(g, {}).setdefault(name, {})[w] = float(val)
    out = {}
    for fam, groups in raw.items():
        for g, tags in groups.items():
            for name, pts in tags.items():
                rec = {"score": pts["any"]} if "any" in pts else {"score": next(iter(pts.values()))} if len(pts) == 1 else {"by_wght": {str(int(k)): x for k, x in sorted(pts.items())}}
                rec["source"] = "google"; out.setdefault(fam, {}).setdefault(g, {})[name] = rec
    return out

def apply(idx, scores):
    inks = sorted(v["ink"] for v in idx.values() if v.get("ink") is not None)
    for fam, v in idx.items():
        s = scores.get(fam); prev = list(v.get("feel") or []); v["feel_prev"], v["feel_prev_src"] = prev, v.get("feel_src")
        if s: v["scores"] = s
        feel = (s or {}).get("feel")
        if not feel: continue
        ps = {}
        for role, w in (("heading", 700), ("body", 400)):
            p = {k: word_value(feel, k, w) for k in WORDS}
            if "Vintage" in feel: p["modern"] = round(100 - at(feel["Vintage"], w), 1)
            if v.get("feel_src") == "canva-table" and ("warm" in prev or "cool" in prev):   # Canva tag only; no measured temperature exists
                p["warm"], p["cool"] = (75.0, 25.0) if "warm" in prev else (25.0, 75.0)
            if v.get("ink") is not None:                                      # measured ink, percentile across all fonts
                p["bold"] = round(100 * bisect_right(inks, v["ink"]) / len(inks), 1); p["soft"] = round(100 - p["bold"], 1)
            ps[role] = {k: x for k, x in p.items() if x is not None}          # absent = not rated
        v["word_scores"] = ps; words = []
        for x, y in PAIRS:                                                    # the 12-word view older readers use; both poles high cancel to nothing
            hi = [k for k in (x, y) if ps["body"].get(k, 0) >= 60]
            if len(hi) == 1: words += hi
        v["feel"], v["feel_src"] = sorted(words), "google-scores"
    return idx

def demo():
    feel = {"Loud": {"score": 80, "source": "google"}, "Calm": {"by_wght": {"100": 90, "900": 10}, "source": "google"}}
    assert at(feel["Calm"], 500) == 50 and at(feel["Calm"], 50) == 90 and at(feel["Calm"], 950) == 10
    assert word_value(feel, "energetic", 500) == 80    # unrated Active/Excited are skipped, not counted as 0
    assert word_value(feel, "formal", 400) is None     # nothing rated = None, not 0
    assert wght_of("wdth,wght@200,900") is None and wght_of("wdth,wght@100,900") == 900 and wght_of("") == "any" and wght_of("wght@700") == 700

if __name__ == "__main__":
    demo()
    idx = json.load(open(sys.argv[2], encoding="utf-8")); idx = apply(idx, load(sys.argv[1]))
    json.dump(idx, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False)
    print("fonts", len(idx), "scored", sum("scores" in v for v in idx.values()), "with feel", sum("word_scores" in v for v in idx.values()))

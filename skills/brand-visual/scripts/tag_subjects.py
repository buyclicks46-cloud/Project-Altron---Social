r"""Tag WHAT IS IN THE FRAME of every layer reference image with a local vision model (CLIP zero-shot). No Claude tokens; no image is shown to Claude.
Runs in its own environment (torch + transformers live OUTSIDE the skills tree), not the system Python:
  ~\\.claude-vision-data\\venv\\Scripts\\python.exe scripts\\tag_subjects.py --style-refs {workspace}\\01-brand\\style-references [--limit N]
Writes into layer_refs_index.json (run layer_refs.py tag first): subjects (top labels), subject_conf, has_person, has_text, subjects_src. `subject_tags` stays the search keyword, labelled as such.
How it decides: each image is scored against a fixed vocabulary for its layer; labels under the confidence floor are dropped, and an image with no confident label gets ["unclear"], never a guess.
One-time setup (about 2 GB incl. the model, CPU only): python -m venv ~\.claude-vision-data\venv ; venv\Scripts\python -m pip install torch --index-url https://download.pytorch.org/whl/cpu ; venv\Scripts\python -m pip install transformers pillow numpy. The CLIP model (openai/clip-vit-base-patch32) downloads on first run into that folder.
Calibrated by eye on real client images (2026-11-04: ~16 of 20 right, 2 wrong, rest 'unclear'; the first vocabulary was confidently wrong on anything outside the list, hence the OTHER labels in every layer) (see report at the end of the run); CLIP is good at objects and scenes, weaker at style, mood and exact counts."""
import argparse, json, os, sys
from pathlib import Path
os.environ.setdefault("HF_HOME", str(Path.home() / ".claude-vision-data" / "hf"))
import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODEL = "openai/clip-vit-base-patch32"
COMMON = ["a person", "a group of people", "a building", "a city skyline", "a landscape", "an interior room", "a product on a plain background", "food", "a vehicle", "an animal", "a hand", "an aeroplane", "text and lettering", "an illustration", "an abstract pattern"]
VOCAB = {
    "hero": COMMON + ["a portrait of a woman", "a portrait of a man", "a family", "a couple", "a child", "a worker in a hard hat", "an aeroplane window", "a passport", "a house", "a map", "a suitcase"],
    "background": ["a blueprint grid", "a plain gradient", "a paper texture", "a concrete wall", "a sky with clouds", "a sunset", "a city skyline", "a landscape", "a studio backdrop", "an abstract pattern", "a wooden surface", "a blurred interior", "a geometric pattern", "a map", "water or sea", "mountains"],
    "lighting": ["warm sunset light", "neon glow", "soft window light", "a dramatic spotlight", "lens flare", "backlit silhouette", "studio lighting", "golden hour light", "light rays through haze", "a plain dark scene"],
    "typography": ["bold headline lettering", "script lettering", "a poster with large type", "handwritten text", "a sign with text", "a stamp or badge with text", "a book cover", "a font specimen", "a logo", "a user interface with text"],
    "ui-elements": ["a dashboard screenshot", "a mobile app screen", "a button", "a card interface", "an icon set", "a form", "a chart or graph", "a notification", "a table", "a map interface", "a listing card", "a badge or label"],
    "texture": ["paper", "concrete", "fabric", "metal", "film grain", "wood", "stone or marble", "plaster", "leather", "a noisy gradient", "brick", "a scratched surface"],
    "world-architecture": ["a skyscraper", "a building facade", "a city street", "a bridge", "a monument", "a house", "an interior", "a construction site", "an airport", "a temple or heritage building", "a skyline", "a landscape"],
    "atmosphere": ["floating interface cards", "a notification", "clouds", "smoke or haze", "bokeh lights", "particles", "an app screen", "a plain scene", "confetti", "a sunset sky"],
    "ground": ["a reflective floor", "a wooden floor", "grass", "sand", "water", "a road", "tiles", "concrete", "a carpet", "snow", "a rooftop", "a plain surface"],
}
OTHER = ["documents or paper sheets", "building materials like bricks and timber", "a greeting card or stationery", "an infographic with text", "a diagram or timeline", "a product package or bottle", "a framed print on a wall", "a plain white page", "a collage of many small pictures"]   # in every layer: stops a wrong confident label when the truth is not in the layer list
FLOOR = 0.30                                    # a label needs at least this softmax share to be kept
ap = argparse.ArgumentParser(); ap.add_argument("--style-refs", required=True); ap.add_argument("--limit", type=int); ap.add_argument("--top", type=int, default=3); a = ap.parse_args()
root = Path(a.style_refs); idxp = root / "layer_refs_index.json"
if not idxp.exists(): sys.exit(f"no {idxp}: run layer_refs.py tag first")
doc = json.loads(idxp.read_text(encoding="utf-8")); imgs = doc["images"][: a.limit]
model = CLIPModel.from_pretrained(MODEL).eval(); proc = CLIPProcessor.from_pretrained(MODEL)

def text_emb(prompts):
    with torch.no_grad():
        t = model.get_text_features(**proc(text=prompts, return_tensors="pt", padding=True)); t = t.pooler_output if hasattr(t, "pooler_output") else t
    return t / t.norm(dim=-1, keepdim=True)
T = {k: (v + [o for o in OTHER if o not in v], text_emb([f"a photo of {x}" for x in v + [o for o in OTHER if o not in v]])) for k, v in VOCAB.items()}
PERSON = text_emb(["a photo with a person in it", "a photo with no people in it"]); TEXT = text_emb(["an image with prominent readable text", "an image with no text"])

def probs(e, tm, scale=100.0): return torch.softmax(scale * (e @ tm.T), dim=-1)[0]
done = 0
for e in imgs:
    path = root / "layers" / e["filename"]
    if not path.exists(): continue
    try: im = Image.open(path).convert("RGB")
    except Exception: continue
    with torch.no_grad():
        f = model.get_image_features(**proc(images=im, return_tensors="pt")); f = f.pooler_output if hasattr(f, "pooler_output") else f
    f = f / f.norm(dim=-1, keepdim=True)
    labels, tm = T.get(e["layer"], T["hero"]); p = probs(f, tm); top = torch.topk(p, min(a.top, len(labels)))
    keep = [(labels[i], float(s)) for s, i in zip(top.values, top.indices) if float(s) >= FLOOR]
    e["subjects"] = [l for l, _ in keep] or ["unclear"]; e["subject_conf"] = round(keep[0][1], 2) if keep else round(float(top.values[0]), 2)
    e["has_person"] = bool(probs(f, PERSON)[0] > 0.85); e["has_text"] = bool(probs(f, TEXT)[0] > 0.6); e["subjects_src"] = "clip-vit-base-patch32 zero-shot (local)"
    done += 1
doc["subjects_note"] = "subjects/has_person/has_text from CLIP zero-shot on a fixed per-layer vocabulary; 'unclear' = no label reached the confidence floor. subject_tags remains the search keyword."
idxp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
unclear = sum(1 for e in imgs if e.get("subjects") == ["unclear"])
print(f"subjects written for {done} of {len(imgs)} images ({unclear} unclear)")

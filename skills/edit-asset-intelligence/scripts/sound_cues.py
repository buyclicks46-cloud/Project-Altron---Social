"""Read the 'Sound / Transition Notes' of a reel-script file into cues. Stdlib only.
  python sound_cues.py <slug>-reel-scripts.json     adds scene["cues"] + scene["unparsed"] in place, prints a summary
  python sound_cues.py --selftest                   checks the vocabulary against the client A sample notes
Rules live in ../references/sound-note-vocab.json (first match wins). A phrase nothing matches goes to 'unparsed', never dropped."""
import json, re, sys
from pathlib import Path
VOCAB = Path(__file__).resolve().parent.parent / "references" / "sound-note-vocab.json"

def parse_notes(notes, rules=None):
    rules = rules or json.loads(VOCAB.read_text(encoding="utf-8"))["rules"]
    cues, unparsed = [], []
    for phrase in re.split(r"\s*\+\s*|(?<=[.!?])\s+", (notes or "").strip()):
        phrase = phrase.strip(" .")
        if not phrase: continue
        for r in rules:
            if re.search(r["match"], phrase, re.I):
                cues.append({k: v for k, v in r.items() if k != "match"} | {"phrase": phrase}); break
        else: unparsed.append(phrase)
    return cues, unparsed

def run(path):
    d = json.loads(Path(path).read_text(encoding="utf-8")); n = bad = 0
    for reel in d["reels"]:
        for s in reel["scenes"]:
            s["cues"], s["unparsed"] = parse_notes(s["sound_notes"]); n += len(s["cues"]); bad += len(s["unparsed"])
            print(f'{reel["reel_id"]} s{s["scene"]}: ' + ", ".join(c.get("role") or c.get("action") or c["marker"] for c in s["cues"]) + (f'  UNPARSED={s["unparsed"]}' if s["unparsed"] else ""))
    Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8"); print(f"{n} cues, {bad} unparsed")

def selftest():
    cases = {"Low bass hit. Futuristic whoosh transition.": ["hit", "cut"], "Rhythmic modern beat begins.": ["start"],
             "Soft digital chime + slow-motion cuts.": ["accent", "edit_note"], "Music lifts. Cinematic rise.": ["lift", "build"],
             "Music resolves with premium finish. Logo fade-in.": ["resolve", "logo"], "Soft classical-instrument intro. Warm cinematic tone.": ["start", "mood"],
             "Subtle construction sound + smooth wipe transition.": ["ambience_dropped", "cut"], "Music becomes richer. Slow cinematic motion.": ["richer", "edit_note"],
             "Urban ambient tone + clean transition.": ["ambience_dropped", "cut"], "Music softens emotionally.": ["soften"], "Gentle whoosh transitions.": ["cut"],
             "Music resolves strong & confident.": ["resolve"]}
    for notes, want in cases.items():
        c, u = parse_notes(notes); got = [x.get("role") or x.get("action") or x["marker"] for x in c]
        assert got == want and not u, (notes, got, u)
    print("selftest OK:", len(cases), "notes")

if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else run(sys.argv[1])

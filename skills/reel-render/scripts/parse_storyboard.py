"""Parse a reel-director storyboard (03-creatives/reel/reel_{post_id}_{date}.md) into render-ready scenes.

Usage: python parse_storyboard.py <storyboard.md> [--master-table <file-with-pasted-table>] [--raw]
Prints a render spec (schema: render-provider/scripts/render_pack.py) to stdout — or, with --raw, the
parsed scenes {post_id, date, style, scenes:[...], warnings:[]} for debugging.

Only the per-scene "Scene N thumbnail row" blocks and the S6 "Scene thumbnails:" style line are
render content. S2-S5 and S7-S15 describe the storyboard *document* layout (dark grid, footer bar,
typography) and must never reach the image model, or it draws a storyboard sheet instead of a frame.
"""
import json
import re
import sys
from pathlib import Path

SCENE_RE = re.compile(
    r"Scene\s+(\d)\s+thumbnail row\s*[—–-]+\s*(\d+(?:\.\d+)?)\s*s\s*\|(.*?)Frame 1 \(START\) shows(.*?)"
    r"Frame 2 \(END\) shows(.*?)Motion Prompt column:(.*?)(?=Scene\s+\d\s+thumbnail row|Typography for|$)",
    re.S | re.I,
)
STYLE_RE = re.compile(r"Scene thumbnails:(.*?)(?=Scene\s+1\s+thumbnail row|Per scene:|$)", re.S | re.I)
ROW_RE = re.compile(r"^\|\s*(\d)\s*\|\s*Frame\s*([12])\s*\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|?\s*$", re.M | re.I)
NAME_RE = re.compile(r"reel_(.+?)_(\d{8})\.md$", re.I)
DEFAULT_DURATION = {1: 4}  # reel-director S8 footer: Scene 1 = 4s, Scenes 2-5 = 6s


def clean(s):
    return re.sub(r"\s+", " ", s).strip(" .:|—-")


def parse(md_text, table_text=None, filename=""):
    warnings = []
    scenes = {}
    for m in SCENE_RE.finditer(md_text):
        n = int(m.group(1))
        scenes[n] = {
            "scene": n,
            "duration": float(m.group(2)),
            "beat": clean(m.group(3)),
            "frame1": clean(m.group(4)),
            "frame2": clean(m.group(5)),
            "motion": clean(m.group(6)),
            "vo_en": "", "vo_ta": "", "on_screen": "",
        }
    for n in range(1, 6):
        if n not in scenes:
            warnings.append(f"scene {n} not found in storyboard")
    for n, s in scenes.items():
        expected = DEFAULT_DURATION.get(n, 6)
        if s["duration"] != expected:
            warnings.append(f"scene {n} duration {s['duration']}s differs from reel-director default {expected}s — using the file's value")

    style_m = STYLE_RE.search(md_text)
    style = clean(style_m.group(1)) if style_m else ""
    if not style:
        warnings.append("no S6 'Scene thumbnails:' style line — keyframes will rely on brand lock only")

    # Master Table: reel-director prints it in chat after the file; accept it appended to the file or pasted separately.
    rows = ROW_RE.findall((table_text or "") + "\n" + md_text)
    for sc, fr, _role, en, ta, osd in rows:
        sc = int(sc)
        if sc in scenes and fr == "1":
            scenes[sc]["vo_en"] = clean(en) if clean(en) not in ("", "—") else ""
            scenes[sc]["vo_ta"] = clean(ta) if clean(ta) not in ("", "—") else ""
            scenes[sc]["on_screen"] = clean(osd) if clean(osd) not in ("", "—") else ""
    if not rows:
        warnings.append("no Master Table found — voiceover/captions unavailable until it is pasted")

    nm = NAME_RE.search(filename)
    return {
        "post_id": nm.group(1) if nm else "manual-01",
        "date": nm.group(2) if nm else "",
        "style": style,
        "scenes": [scenes[k] for k in sorted(scenes)],
        "total_duration": sum(s["duration"] for s in scenes.values()),
        "warnings": warnings,
    }


# Reel keyframes are clean cinematic frames: text/captions go on in post (igcaption, overlays), where they stay editable,
# and reel-director S14 forbids the logo as a visual symbol.
REEL_TAIL = "vertical 9:16 full-bleed cinematic frame, no text, no captions, no logo, no UI, no borders"

END_EDIT_LEAD = ("Edit this exact frame into the end moment of the same shot. Keep the same scene, camera angle, background, colours, "
                 "style, paper grain and every unchanged object in the same place. Change only what this describes: ")


def to_spec(r, source):
    stem = f"reel_{r['post_id']}_{r['date']}" if r["date"] else f"reel_{r['post_id']}"
    items = []
    for s in r["scenes"]:
        style = f". {r['style']}" if r["style"] else ""
        items.append({
            "id": f"scene{s['scene']}", "duration": s["duration"], "beat": s["beat"],
            "vo_en": s["vo_en"], "vo_ta": s["vo_ta"], "on_screen": s["on_screen"],
            # The end frame is an EDIT of the start frame (i2i), not a second independent render: two separate t2i calls
            # draw two different pictures and the video model then has nothing coherent to animate between (live run 2026-10-18).
            "images": [{"name": "start", "op": "t2i", "prompt": s["frame1"] + style},
                       {"name": "end", "op": "i2i", "refs": [f"@scene{s['scene']}/start"],
                        "prompt": END_EDIT_LEAD + s["frame2"] + style}],
            "clip": {"motion": s["motion"], "start": "start", "end": "end"},
        })
    return {"kind": "reel", "stem": stem, "source": source, "aspect": "9:16", "size": [1080, 1920],
            "prompt_tail": REEL_TAIL, "append_brand": True, "warnings": r["warnings"], "items": items}


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    path = Path(args[0])
    table = None
    if "--master-table" in args:
        table = Path(args[args.index("--master-table") + 1]).read_text(encoding="utf-8")
    result = parse(path.read_text(encoding="utf-8"), table, path.name)
    sys.stdout.reconfigure(encoding="utf-8")
    out = result if "--raw" in args else to_spec(result, path.as_posix())
    print(json.dumps(out, indent=2, ensure_ascii=False))
    for w in result["warnings"]:
        print(f"WARNING: {w}", file=sys.stderr)
    sys.exit(0 if len(result["scenes"]) == 5 else 2)

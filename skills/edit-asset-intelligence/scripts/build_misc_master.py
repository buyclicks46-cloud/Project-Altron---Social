"""Build the last three layer cookbooks (owner, 2026-11-23) into _system/edit-asset-intelligence/:
  layer 10 Music      -> edit-asset-music-intelligence.docx       (competitor/reference-reel beds in shared/music/competitor/<brand> + their analysis)
  layer 5  VFX        -> edit-asset-vfx-intelligence.docx         (no library assets: candidates on file + code recipes, none built)
  layer 8  Brand lock -> edit-asset-brand-lock-intelligence.docx  (logo rule, logo zones per format, CTA rule, logo files, per brand)
Sources: edit_assets.db, EditAssetLibrary/_system/collected-sources.json, references/layers-by-mode.json, each client's
01-brand/style-references/_brand_context.json. Re-run after new beds, new brands or a brand-visual change.
Usage: python build_misc_master.py [--layer music|vfx|brand-lock|all] [--workspace <client folder> ...] [--selftest]"""
import argparse, datetime, json, os, shutil, sqlite3, sys
from pathlib import Path
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Inches, Pt, Twips

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib
from build_sfx_master import heading, para, table, footer, GREY

LIBROOT = assetlib.LIB.parent
OUTDIR = assetlib.LIB / "edit-asset-intelligence"
CLIENTS = Path(os.environ["ALTRON_CLIENTS"]) if os.environ.get("ALTRON_CLIENTS") else None  # folder holding the client folders
MODES = ["brand-video-render", "brand-video-footage", "talking-head-render", "talking-head-footage"]
VFX_RECIPES = [   # proposed, not built (2026-11-23)
    ("Glitch hit", "RGB channels split a few pixels and blocks jump for 2-6 frames on a hit", "ffmpeg: rgbashift + random crop offsets; or the 10 glitch clips in shared-footage/overlay/built-in/glitch, screen blend"),
    ("Zoom punch", "the picture jumps 6-10% closer on a beat, then settles", "ffmpeg/Remotion: scale 1.00 -> 1.08 in 3 frames, ease back over 8"),
    ("Camera shake", "a short handheld shake on an impact", "ffmpeg: crop with small random x/y offsets for 6-10 frames"),
    ("Speed ramp", "footage slows, then snaps back to speed", "ffmpeg: setpts curve (real footage only)"),
    ("Light sweep", "a bright band sweeps across text or a product", "Remotion/PIL: moving gradient band, screen blend"),
    ("Chromatic edge", "colour fringes at the frame edges for a moment", "ffmpeg: rgbashift with an edge mask"),
]


def new_doc(title, intro):
    doc = Document(); sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE; sec.page_width, sec.page_height = Twips(16838), Twips(11906)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"): setattr(sec, side, Inches(0.5))
    doc.styles["Normal"].font.name = "Arial"; doc.styles["Normal"].font.size = Pt(9)
    footer(sec)
    heading(doc, title, 0)
    para(doc, intro + f" Built {datetime.date.today().strftime('%d %b %Y').lstrip('0')} by build_misc_master.py.", color=GREY)
    return doc


def modes_row(doc, layer):
    r = json.loads((HERE.parent / "references" / "layers-by-mode.json").read_text(encoding="utf-8"))
    live = r.get("group_b_live") or layer not in r["group_b"]
    table(doc, ["Brand video render", "Brand video footage", "Talking head render", "Talking head footage", "Switched on now?"],
          [["yes" if r["table"][m][layer] else "no" for m in MODES] + ["yes" if live else "no: off until the owner's four-mode tests"]],
          [2400, 2400, 2400, 2400, 5798])


def save(doc, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        made = datetime.date.fromtimestamp(out.stat().st_mtime)
        old = out.parent / "_old" / f"{out.stem}-{made.isoformat()}{out.suffix}"
        if made != datetime.date.today() and not old.exists():
            old.parent.mkdir(exist_ok=True); shutil.move(str(out), str(old))
    doc.save(out)


def music():
    src = {s["asset_id"]: s for s in json.loads((LIBROOT / "_system" / "collected-sources.json").read_text(encoding="utf-8")) if s.get("asset_id")}   # b-roll lines carry no id
    db = sqlite3.connect(assetlib.LIB / "edit_assets.db"); db.row_factory = sqlite3.Row
    rows = [dict(r) for r in db.execute("""select a.asset_id, a.name, a.pack, m.mood, m.mood2, m.mood_score, m.energy_db, m.vocals, m.dur_s, m.usable,
        b.bpm, b.steady, c.verdict, c.reasons, c.notes from assets a join music_analysis m using(asset_id) left join music_beats b using(asset_id)
        left join music_check c using(asset_id) where a.status='active' order by a.pack, a.name""")]
    import music_map
    cov = music_map.coverage(db); jobs = json.loads((HERE.parent / "references" / "music-map.json").read_text(encoding="utf-8"))["jobs"]
    vc = {k: sum(1 for r in rows if r["verdict"] == k) for k in ("pass", "check", "fail")}
    doc = new_doc("Edit Asset Intelligence: Layer 10 Music",
                  "Owner rule (2026-11-23): music comes only from competitor or reference reels (voice removed with Demucs), music we build, tracks the owner uploads "
                  "or songs the owner approves from Meta's Sound Collection or names in a reel link. Stock music packs are not used. Instagram's trending audio can still be added when posting.")
    heading(doc, "1. Which reel modes may use it", 1); modes_row(doc, "music")
    heading(doc, "2. How a song is looked at", 1)
    para(doc, "Every song goes through the same four looks, all on this computer with no paid calls: (1) analyze_music.py: mood, tempo, loudness, singing left in it; "
              "(2) import_music.py: a beat map (BPM, steady or not, beat times) used to land cuts on beats; (3) check_music.py (new 2026-12-06): a technical listening check "
              "for clipping, dead air, a dull or low-quality source, a missing file and an unsteady beat; (4) music_map.py: which of the 7 content jobs it suits. "
              f"Check result today: {vc['pass']} pass, {vc['check']} to play once before first use, {vc['fail']} fail (a failed song is never offered).")
    para(doc, "The check cannot judge taste or brand fit. 'Play once' means: listen to it by ear once, then it can be used. Notes (a song with no fade-out, a sung song) are facts for the editor, not faults.", size=8, color=GREY)
    heading(doc, f"3. Music on file ({len(rows)})", 1)
    body = []
    for r in rows:
        s = src.get(r["asset_id"], {})
        beat = "-" if r["bpm"] is None else f"{r['bpm']:.0f}" + (" steady" if r["steady"] else " unsteady")
        body.append([r["name"][:34], r["pack"][:20], f"{r['mood']} / {r['mood2']}", beat, f"{r['energy_db']:.1f}", f"{r['vocals']:.2f}", f"{r['dur_s']:.0f}",
                     (r["verdict"] or "not checked") + (": " + r["reasons"][:70] if r["reasons"] else ""), "; ".join(filter(None, [r["notes"] or "", "from " + s["handle"] if s.get("handle") else ""]))[:90]])
    table(doc, ["Song", "Pack", "Mood", "Beat map BPM", "Energy dB", "Singing (0-1)", "Length s", "Check", "Notes"],
          body, [2300, 1500, 2100, 1100, 800, 900, 700, 3000, 2998])
    para(doc, "Singing: above 0.6 the song has lyrics; keep it for no-voice posts or very low under a voice. BPM is the beat map's, which is more reliable than the older tempo guess (half or double on some songs).", size=8, color=GREY)
    heading(doc, "4. Songs per content job (target 6 each)", 1)
    table(doc, ["Job", "What the post is about", "Songs on file", "Without singing"],
          [[j, jobs[j]["label"], str(cov[j]["songs"]), str(cov[j]["without_singing"])] for j in jobs], [2400, 5600, 3000, 3398], first_bold=True)
    thin = [j for j in jobs if cov[j]["without_singing"] < cov[j]["target"]]
    para(doc, f"Jobs with fewer than {cov[next(iter(cov))]['target']} singing-free songs: {', '.join(thin) or 'none'}. Voiceover posts need singing-free songs; the gap is filled from Meta's Sound Collection "
              "(owner approves the list first, see 06-docs\meta-sound-songs-to-add.md) and from reel links the owner pastes.", bold=True)
    heading(doc, "5. How a song gets here", 1)
    para(doc, "Four routes, all owner-approved: (a) /video-style harvests a reference reel's sound and Demucs splits voice from bed; (b) the owner pastes reel links for a music set (reel_music.py: the song is "
              "used as it is, about 14 dB under the voice); (c) the owner approves songs from Meta's Sound Collection (import_music.py with pack meta-sound-<job>); (d) a named song "
              "is found and filed by fetch_song.py. Each is then analysed, beat-mapped and checked. After adding songs run: analyze_music.py, check_music.py, music_map.py coverage.")
    heading(doc, "6. Gaps", 1)
    para(doc, f"{len(rows)} songs on file; {sum(1 for j in jobs if cov[j]['songs'] == 0)} of {len(jobs)} jobs have no song at all. Brand-personality ranking (energy, premium, tone, trend, as sound effects have) "
              "is not built: it adds little until about 60 songs are on file. No music-generation tool exists: 'build our own' means the owner's uploads or a tool still to be chosen.", bold=True)
    save(doc, OUTDIR / "edit-asset-music-intelligence.docx")
    return len(rows)


def vfx():
    db = sqlite3.connect(assetlib.LIB / "edit_assets.db")
    glitch = db.execute("""select count(*) from assets a join video_analysis v using(asset_id) where a.status='active' and v.style='glitch'""").fetchone()[0]
    doc = new_doc("Edit Asset Intelligence: Layer 5 VFX",
                  "Effects on real footage: glitches, punches, shakes, ramps. There are no VFX assets in the library yet; this page lists what exists "
                  "nearby and how code could make each effect. None of the recipes is built as a tool yet.")
    heading(doc, "1. Which reel modes may use it", 1); modes_row(doc, "vfx")
    heading(doc, "2. On file today", 1)
    para(doc, f"{glitch} glitch clips (in shared-footage/transition or /overlay, analysed as style 'glitch'): the closest thing to VFX. "
              "The Remotion premium template's camera moves (smooth reframes on cuts) also act as light VFX in talking-head footage.")
    heading(doc, "3. Recipes (proposed, not built)", 1)
    table(doc, ["Effect", "What the viewer sees", "How code can make it"], [list(r) for r in VFX_RECIPES], [2400, 5400, 7598], first_bold=True)
    para(doc, "Build order once VFX is switched on: whichever effects the owner's reference reels use most (count them in /video-style's animation library).", size=8, color=GREY)
    save(doc, OUTDIR / "edit-asset-vfx-intelligence.docx")
    return glitch


def brand_lock(workspaces):
    doc = new_doc("Edit Asset Intelligence: Layer 8 Brand lock",
                  "The client's real logo and the CTA bar, on every creative. The logo is always the client's own file: never redrawn, recoloured, "
                  "stretched or generated. The CTA bar is generated in the brand's colours and fonts.")
    heading(doc, "1. Which reel modes may use it", 1); modes_row(doc, "brand_lock")
    heading(doc, "2. Rules", 1)
    for t in ["Logo: use the supplied files only (dark version on dark, light on light), with the clear space the brand sets. Never redrawn, recoloured or stretched.",
              "Position is NOT fixed per brand (owner, 2026-11-23, all four creatives): every poster, carousel, reel and story gets its own logo zone, chosen from its "
              "composition while it is planned, kept flat and empty in the render, and stamped in afterwards. Carousel: the same zone on all 5 slides. Reel and story: "
              "one zone empty in every scene, held for the whole clip. Two creatives of one brand may differ.",
              "Where it is written: the designer's storyboard / brief line 'LOGO ZONE (for compositing): x_pct, y_pct, w_pct', and `logo_zone` in the render spec or manifest. "
              "Render steps stamp there; scheduled finishers use a creative's own zone first and write it next to the file so QA checks the real spot.",
              "The brand's `logo_zones` in _brand_context.json is only a starting candidate and the fallback for older creatives (and the last-resort default x 0.06, y 0.72 for reels).",
              "Code-built reels: the plan gives `logo_zone`; presenter_reel.py warns when the picture under the logo is busy in more than 20% of samples.",
              "CTA: the brand's CTA rule (button colour, text colour, verb first, 2-4 words); end_card and the CTA bar follow it."]:
        para(doc, "• " + t)
    heading(doc, "3. Per brand (starting candidates, not rules)", 1)
    rows = []
    for ws in workspaces:
        f = ws / "01-brand" / "style-references" / "_brand_context.json"
        if not f.is_file():
            continue
        c = json.loads(f.read_text(encoding="utf-8")); ap, lz = c.get("asset_paths") or {}, c.get("logo_zones") or {}
        files = [p for p in (ap.get("logo"), ap.get("logo_light")) if p]
        ok = all((ws / p).is_file() for p in files) and bool(files)
        z = lambda k: (f"x {lz[k]['x_pct']}, y {lz[k]['y_pct']}, w {lz[k]['w_pct']}" if k in lz else "-")
        b = c.get("brand")
        rows.append([(b.get("name") if isinstance(b, dict) else b) or ws.name, ", ".join(files) or "none", "yes" if ok else "MISSING", z("reel"), z("story"), z("poster"),
                     (c.get("brand_ruleset", {}).get("logo") or "")[:120], (c.get("brand_ruleset", {}).get("cta") or "")[:90]])
    if rows:
        table(doc, ["Brand", "Logo files", "On disk", "Reel zone", "Story zone", "Poster zone", "Logo rule", "CTA rule"],
              rows, [1100, 2400, 800, 1700, 1700, 1700, 3700, 2298])
    else:
        para(doc, "No brand with a _brand_context.json found.")
    save(doc, OUTDIR / "edit-asset-brand-lock-intelligence.docx")
    return len(rows)


def _selftest():
    assert len(VFX_RECIPES) >= 5 and all(len(r) == 3 for r in VFX_RECIPES)
    r = json.loads((HERE.parent / "references" / "layers-by-mode.json").read_text(encoding="utf-8"))
    assert all(k in r["table"]["brand-video-footage"] for k in ("music", "vfx", "brand_lock"))
    assert (LIBROOT / "_system" / "collected-sources.json").is_file()
    print("build_misc_master selftest OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--layer", default="all", choices=["music", "vfx", "brand-lock", "all"])
    ap.add_argument("--workspace", action="append"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest:
        _selftest(); sys.exit()
    ws = [Path(w) for w in a.workspace] if a.workspace else ([p for p in CLIENTS.iterdir() if p.is_dir()] if CLIENTS and CLIENTS.exists() else [])
    if a.layer in ("music", "all"): print(f"music: {music()} bed(s) -> {OUTDIR / 'edit-asset-music-intelligence.docx'}")
    if a.layer in ("vfx", "all"): print(f"vfx: {vfx()} glitch clip(s) on file, recipes listed -> {OUTDIR / 'edit-asset-vfx-intelligence.docx'}")
    if a.layer in ("brand-lock", "all"): print(f"brand lock: {brand_lock(ws)} brand(s) -> {OUTDIR / 'edit-asset-brand-lock-intelligence.docx'}")

# Quality checklist (before delivery)
[ ] Correct source footage and audio   [ ] Aspect ratio / resolution / fps
[ ] Strong hook                        [ ] Pacing fits content
[ ] No black or frozen frames          [ ] No overlapping graphics
[ ] Text readable, safe margins        [ ] Captions accurate, spelling correct
[ ] Opening gate passed (every reel): `formats_check.py opening <final.mp4>` and O1-O7 of `hook-writer/references/hook-checks.md` all "yes".
[ ] Margins checked by script, not by eye: `~/.claude-video-skills-data/ocr-venv/Scripts/python.exe <skills>/harness-layer/scripts/formats_check.py zones <final.mp4> --format reel` and the cover with `--format cover`. Exit 2 = text (logo included) inside a covered zone: move it or show the owner the FAIL lines before delivery. Exit 3 = reader missing (install line in the script's header).
[ ] Brand fonts/colours consistent     [ ] Speaker framed properly
[ ] Supporting visuals relevant        [ ] Animation smooth, no excess transitions
[ ] Dialogue clear, music balanced     [ ] No clipping; sync correct
[ ] Output file exists and plays       [ ] Approval obtained
[ ] Motion graphics present (every reel, every mode): at least one brand graphic, logo or CTA bar actually on screen. A reel with none FAILS; do not deliver it.
[ ] The brand's real logo file (`_brand_context.json` asset_paths, never redrawn) is on screen: at the plan's logo zone or on the end card, and on the cover. A reel without it FAILS even when a CTA bar is there (2026-11-25: the audience must know whose reel it is).
[ ] First 2 seconds say "this brand": brand palette or brand font is on screen from frame one (a borrowed style keeps the brand's logo, fonts and accent colour).
[ ] The voice is the brand's (`_system/providers.json` voice, or the voice the owner picked for this post); the post's one message is on screen or spoken, not only in the caption.
List every check you could not do. Do not claim to have reviewed media you did not inspect.

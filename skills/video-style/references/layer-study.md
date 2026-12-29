# Step 4a: layer study

*Read only when the owner asks for it (Step 4a says when). `W`, `S` and `V` mean the same as in SKILL.md.*

*When the owner says a reel built from this style is "flat", "less engaging" or "does not look like the references", or asks "study how these layers are used": do this before changing any build tool. fl-05 went through 10 versions of guessing before the owner asked for it (Eligoo, ox8erlin reels V17-V37).*

Study ONE creator's reels at a time (`--only` range) against the reel's 11 layers: 1 base (the pictures), 2 grade, 3 transition, 4 overlay, 5 VFX, 6 motion graphics (frames, pages, mascot), 7 captions, 8 brand lock, 9 voice, 10 music, 11 SFX (12 ambience is left out, owner 2026-11-24). Write `01-brand/style-references/video/{creator}-layer-study.md` with, per layer: what the creator does (measured or seen, said which), what our reel does, the gap, and what the edit-asset library already has for it. Then a table "What to change".

Measure with `scripts/layer_study.py <cuts|voice|bed> <video dir> --skip <duplicates> --only <range>` (free, local):
- `cuts`: every cut as hard cut, light flash or moving transition (ox8erlin: 64% / 8% / 27%). `--sheet out.jpg` saves strips of the non-cut ones; LOOK at them to name each kind (slide, zoom, pixel dissolve, warm light burn).
- `voice`: words, words a minute, hook (ox8erlin: 224-305, median about 270; reels about 32 s).
- `bed`: how much of the voice-removed track carries music (ox8erlin: a low bed in 71-100% of the time, median -45 dB). Not proof it is music: confirm by ear.
- From `study_rows`/`shots.json` already on disk: picture kinds, pages, mascot poses, effects per 10 s, moves per reel. Count with a script, never by eye.
- Mascot movement and transitions need frames at 30 fps around the moves (`animations/*/strip.jpg`, or `ffmpeg -vf fps=30,tile`). Look at 8+ of them before writing a rule (the first fl-05 guess "the mascot slides" was wrong: it pops in place).
- Other creators' reels in the same database (V01-V16 for Eligoo) are for ideas the first creator does not show (title over the picture, tiles side by side). Take frame ideas only; never swap the brand's own picture kind for theirs.

Layers the creator does not use are written as "not used" and left alone. Library gaps (0 VFX clips, 1 music bed) are listed, not filled silently. A rule the study turns up that conflicts with `layers-by-mode.json` goes to the owner as a question.

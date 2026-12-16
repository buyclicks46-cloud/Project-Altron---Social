# Editing rules (pro-edit)

## Pacing
- Establish the subject in the first second. Meaningful change about every 2-3 s in fast sections (reframe, text emphasis, new shot, split, supporting visual, diagram). Do not cut just to hit a timer.
- Remove filler and repeats only if meaning survives. Keep pauses that aid emphasis or comprehension.

## Layouts (choose by narrative purpose, no fixed alternation)
- Full-screen speaker: hook, opinions, personal statements, CTA. Keep the face framed; digital reframing only if resolution allows.
- Split screen: speaker + tool/UI/before-after. Supporting visual large and legible; speaker smaller. Return to full-screen when the support is done.
- Full-screen graphic card: workflows, comparisons, technical concepts.
- Face bubble over graphic card: speaker stays present while a diagram or card is explained.

## Captions
- Accurate, speech-aligned, brand font, safe margins (clear of platform UI). Highlight only meaningful keywords. Never cover the face or key UI. Never alter words.

## Motion
- Prefer kinetic type, UI callouts, subtle zooms, masks, diagrams. Deliberate easing. One primary message at a time.
- Avoid bounce, heavy glow, 3D, repeated zoom transitions, flashes. Default transition is a clean cut.

## Audio
- Dialogue first. Music subordinate. SFX selective (`/brand-sound-effect`). No clipping or abrupt cuts.

## Assets
- Real screenshots, recordings, supplied assets only. Request missing assets instead of inventing.

## Premium talking head (beats with text behind the speaker)
Overrides Pacing and Motion above for reels rendered with the Remotion premium template. Source: Edit With Aasir's approved edits + his learnings.
- **Two voices per beat**: one big impact word in the brand accent + at most one small supporting word. One accent word per beat. One accent colour + one supporting colour; multi-colour gradients looked cheap.
- **Behind the speaker, head-anchored** (`anchor: "head"`): hair may touch the word's bottom edge, but the head must never hide most of a word or number, and text never covers the face.
- **Density**: a new event every 1-1.5 s; every pause gets a beat, card or sparkle. Calm and sparse read flat. Motion glides (rise, word reveals); no shake or glitch in smooth mode.
- **Animate only what is said**: show a "subscribe" animation only if the speaker says it; "comment X" gets the comment card; list items become cards; "zoom" gets a real zoom.
- **Cuts**: transitions/reframes only on real cuts (`find_cuts.py`), never mid-shot ("random, like a glitch"). Alternate framing across jump cuts (1.0 / 1.1 / 1.03 / 1.13) so they read as reframes; keep punch-ins <= 1.1x on low-res sources. A zoom-out reveal (about 2x + blur to 1x in 0.5 s) on the hook only.
- **Safe zone** (9:16): cards/doodles inside x 0.05-0.84, y 0.115-0.72 (platform UI covers the top 220 px, the bottom ~22% and the right buttons). The covered zones for every format live in `conductor/references/formats.json`; this premium box is stricter on purpose, never looser. Check the finished reel with `harness-layer/scripts/formats_check.py zones <final.mp4> --format reel` (run with the OCR venv python). Captions at chest height (`captions.y` about 0.70), never on the neck.
- **Readability**: white text on a bright wall disappears, so use `skyOverlay` (darkens the background only, under the person).
- **Pipeline gotchas**: an interrupted prep leaves a corrupt file (check 0 decode errors); Whisper collapses long non-English stretches (use Sarvam or a timing source, then `segments_to_words.py`); Whisper and the cut-out together make the cut-out about 6x slower, so run in sequence; downscaled preview grids posterise colour.
- **Do not take from the source**: the creator's name, yellow, burns, music, SFX files.

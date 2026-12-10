# Shared render flow — used by reel-render, story-render, carousel-render, poster-render

Each render skill does its own kind-specific part (find the designer's file, build the spec, finish the deliverable). Everything between those is this procedure, so the rules for spend, approval and resume are identical everywhere. `CORE` = the `render-provider` skill folder (a sibling of the calling skill's folder: `$SKILL_DIR/../render-provider`).

## A. Provider

Read `_system/providers.json` (`render` section) in the brand workspace root. Missing → run the setup in `CORE/SKILL.md` ("Setting up a brand") first, then continue. Read **only** the chosen provider's section of `CORE/references/providers.md`.

Check the ops this kind needs exist in the config: reel/story need `text_to_image` + `image_to_video`; carousel needs `image_to_image` (and `text_to_image` only if a slide has no reference image); poster needs `text_to_image` or `image_to_image`. A missing op → ask for that model, update the file, continue.

## B. Pack

```bash
python "$CORE/scripts/render_pack.py" <spec.json> _system/providers.json (render section) --brand-suffix "<suffix>"
```

Brand suffix: rendering type + palette names and hex from `01-brand/style-references/_brand_context.json` (preferred) or `01-brand/{slug}-visual-identity.md`. Poster specs set `append_brand: false` (the poster prompt is already brand-immersed), and the script respects it.

`SPEC INVALID` → fix the spec, never the validator. The layout-leak check exists because storyboard-document text (footer bar, row headers, layout grid...) makes a model draw a storyboard sheet instead of the creative. An existing `render.json` → this is a resume, go to F.

**Product marks** (2026-12-03). A prompt from any designer may hold `{product:P01}`, `{shot:P01-S03}` or `{hold}`. Keep them verbatim in the spec: `render_pack.py` swaps them for the brand's approved product pictures from `/product-shoot` (how: its header). `{product:..}` needs an `image_to_image` model, best one that takes several reference images (`image_field_is_list`, `max_refs` in `providers.json`). An image the pack marks `already made` is on disk: never render it, never count it on the card. After a `{product:..}` render run the label check (`product-shoot` Step 3) before the next paid step: the still before its clip, then the clip's last frame.

**Manual provider → stop after the pack.** Hand over `_system/render/{stem}/renderpack.md`: every prompt, reference image and exact save-as filename. When the user says the files are in, go to E. This skill spends nothing on that path, so no approval card.

## C. Approval card → pilot

**Fast-lane post with `spend_approved` in its post file** (`02-content-plan/fastlane/{post_id}.json`, *owner 2026-11-25*): the owner already approved this spend in the fastlane form, with the amount shown. That record is the card: no card, no question. Run the pilot, check its look yourself against the storyboard (rules 1-2), then the rest. Stop and show a card only if the real cost would go over `spend_approved.amount`.

Read the balance if the adapter has a balance op, and store it as `spend.balance_before`. Pilot = the first item only. Card (contract: `harness-gate/SKILL.md`: one card per distinct action, explicit yes only):

```
Needs approval:
Action:        Render PILOT — {first item} of {N}, {kind} {stem}, on {provider}
Current state: {designer} output only, nothing rendered
Proposed:      {job list for the pilot item: count x op x model, aspect}
Evidence:      {source file}; brand lock from {file | none}; pack {path}
Blast radius:  {n} paid jobs on {provider}; not refundable. Balance: {n | not exposed — see dashboard}
Risk:          low — nothing is published; output stays in _system/render/
Reply "approve", "edit" (change a prompt/model first), or "reject".
```

Silence, "looks fine" or approval of something else isn't approval, because spend can't be taken back. A single-item job (poster) is its own pilot: one card, done.

The pilot exists because style drift is the most common failure. Seeing it after 1 item instead of all of them saves most of a wasted run. After the pilot, show the output paths and ask if the look is on-brand. A re-pilot needs a new card. Once approved, show one card for the remaining items, then submit all of that stage's independent jobs before polling any.

## D. Running an item

In order, per item, using the adapter's ops:

1. **Images.** `t2i` with the prompt at the spec aspect. `i2i` with the prompt + **all** its reference images in the listed order (the prompt says "image 1", "image 2"), where `@item/name` means an already-rendered file in `_system/render/{stem}/`. Most i2i endpoints need a URL, not a path: upload via the adapter's upload op, or pass the earlier job's result URL (stored in the manifest).
2. **Clip** (reel/story; no end image listed = start image only). `i2v` with the start image, `motion`, the aspect, the smallest accepted duration ≥ the item's duration, and the end image in the adapter's `end_frame_param`. No end-frame support → set `end_frame_honoured: false`, and name it in the report.
3. **Download** each result to the manifest's `file` path (fixed names).

Write each job id into the manifest **the moment it's returned, before polling**, and save after every status change. That is what makes a crash or timeout resumable without paying twice. Record which `model` actually rendered each output.

On a hard API error, try the next model in that op's `fallbacks`. "I don't like the look" is a prompt edit, not a fallback.

**On fal.ai, run this section with `python "$CORE/scripts/fal_run.py" _system/render/{stem}/render.json`** (see `providers.md`, fal.ai). It does the submit, record, poll and download steps below and is safe to re-run.

**Rules learned in live runs (2026-10-18). They apply on every provider.**

1. **A paired frame must be an edit, not an independent render.** When two frames must show the same scene (a reel scene's start and end, a story's opening and closing), render the first with `t2i` and make the second an `i2i` edit of it (`refs: ["@item/start"]`, prompt "edit this exact frame into the end moment, keep everything else"). Two separate `t2i` calls draw two different pictures, and the video model then invents the bridge between them.
2. **Look at the stills before paying for video.** Run the images first (`--images-only`), build a contact sheet, and check three things: copy spelled exactly as quoted, props true to the real world (an Indian passport is navy blue), and nothing invented. Models invent text, for example a fake customer review in a story's closing frame. Fix an image with one re-roll; a bad clip costs a re-roll plus a clip.
3. **Quote real text verbatim.** If a frame carries a customer quote, the prompt must contain the exact words from the source file, and the edit prompt must say "do not change, shorten or add any review text".
4. **Pilot, then batch.** A reel's clips are independent jobs: after the pilot is approved they can be submitted in parallel (`fal_run.py --parallel`). Serial is simpler but a 5-clip reel then takes about 25 minutes.
5. **Re-rendering an asset: move the old file aside first.** `fal_run.py` (and every render step) skips a file that already exists, so editing a prompt and re-running changes nothing and ships the old asset (this happened once: a story kept its old clip with a paraphrased review). Rename the old file (`_v1_...`), reset that item's job id and status in the manifest, then run.
6. **Stamp at the creative's own logo zone** (owner 2026-11-23: composition-derived, not fixed per brand): the designer's `LOGO ZONE (for compositing)` line, copied by `render_pack.py` into `render.json` as `logo_zone`. Only a creative without one uses the brand's `_brand_context.json -> logo_zones[kind]` default, and the hand-off says so.

## E. Finish (kind-specific script)

- reel/story: `python "$CORE/scripts/assemble.py" _system/render/{stem}/render.json [--captions en|ta] [--vo-audio f]`
- poster/carousel: `python "$CORE/scripts/finalize_images.py" _system/render/{stem}/render.json`

Both refuse if any expected file is missing, so a half-finished manual handback can't slip through. Both flag outputs whose aspect ratio came back wrong (`letterboxed` / `wrong_aspect`, exit 3 for images). Name those and offer to re-render just those items (new card).

## F. Resume

Manifest exists → per output: file present → skip. A job id recorded but no file → poll that id on the same provider, never resubmit. Nothing recorded → render normally, behind a card if not covered by an earlier yes in this session.

## G. Spend + report rules

Balance again after the run if available. Spend = before − after, in the provider's unit. No balance op → report the job count and "see {provider} dashboard". Never present an estimate as spend. The calling skill's report names: provider, model(s) actually used, caveats (end frame not honoured / wrong aspect / silent), spend, deliverable paths, next step. **No render skill ever publishes.** Everything goes to /client-handoff.

---
name: film-direction
description: "The direction loop for a reel, before and after the render: a written direction sheet (one hero per shot, a hold that really moves, hand-offs between shots) checked by a script and the direction-checker agent, then a motion measurement and a frames-only reviewer agent. A failed check gets 2 repair rounds, then the reel is held with the failing frames and timecodes. Covers Code reels (presenter_reel.py), Full AI video (the reel-director storyboard is the plan, checked before the paid render; after it, frozen scene ends and AI-made jumps) and Brand footage (pro-edit's Remotion plan for a voiceover over the client's clips: no tiny leftover shots, the client's end card kept clean, silent at most 1 s after the voice). Run by /brand-edit pro-edit; also use for: direction check, check the motion, review the reel frames, why does this reel feel flat or frozen. Free, local, never publishes. NOT for talking head or AI presenter reels (not built), logo, colour or word checks (visual-checker, content-verifier), or sound."
---

# Film direction (Code reels, Full AI video and Brand footage)

A reel is directed before it is rendered and reviewed after, by checkers that did not make it. Paths below: `FD` = this skill's folder. `REEL` = the reel's folder (`03-creatives/reel/{post_id}/`). All checking files go in `REEL/_direction/`.

Rules and their measured numbers: `references/motion-rules.json`. Never loosen a rule to make a reel pass.

**The brand's own motion rules** (owner notes saved by `/calibrate` in `01-brand/{slug}-calibration.md`) are read automatically from the plan's folder: the two check scripts measure the number rules (flags named `brand R-001`), and `direction.py sheet` and `review_frames.py` write `brand-rules.md` where the agent looks. The gate prints which rules it read; "none" for a brand that has saved some means the plan is not inside the brand folder: stop and fix that. Check: `python FD/scripts/brand_rules.py list <brand folder>`.

## Before the render

1. Start from the finished presenter plan (shots, captions, times final; after any beat fit).
2. `python FD/scripts/direction.py seed <plan.json> --out REEL/_direction/direction.json`
3. Write for every beat: `hero` (the one thing the viewer looks at while the line is said; for a picture, look at it first), `hold` (what moves while it is on screen) and, where one thing carries from the previous shot, `carries` + `carry_tr`.
4. Make the plan say the same: the shot's `tr` (and `tr_at`, `tr_from`, `tr_word`; pro-edit "Carry something over") equals the beat's `enter`; a flat card (headline, number, end) gets `"push"` equal to `hold.amount`. The check refuses a sheet that differs from the plan.
5. Flat cards: push of at least 0.18 x seconds for a headline, 0.35 x seconds for a number, 0.08 x seconds for the end card, never over 0.4. A number card too long for that is shortened or given a picture.
6. `python FD/scripts/direction.py sheet REEL/_direction/direction.json --out REEL/_direction/direction.sheet.png`
7. Run the `direction-checker` agent (`agents/direction-checker.md`) with the path of `direction.json`. Not installed as an agent type: start a fresh general-purpose agent on model opus and tell it only to follow that file, with the paths.
8. `python FD/scripts/gate.py REEL/_direction/loop.json plan --direction REEL/_direction/direction.json --plan <plan.json> --agent PASS|FAIL [--fault "..."]` (the agent's slip verdict, one `--fault` per fault).

## After the render

1. `python FD/scripts/review_frames.py <reel.mp4> --plan <plan.json> --out REEL/_direction/frames`
2. Run the `reel-reviewer` agent (`agents/reel-reviewer.md`, same fallback) with the frames folder and the video path. Give it nothing else.
3. `python FD/scripts/gate.py REEL/_direction/loop.json render --video <reel.mp4> --plan <plan.json> --agent PASS|FAIL [--fault "..."]`

## The gate's answer

| Exit | Meaning | Do |
|---|---|---|
| 0 PASS | this stage is clean | go on |
| 1 FIX (round 1 or 2) | repair only what is listed | change the plan or the sheet, render again if the plan changed, run the stage again with a **new** checker agent |
| 2 HOLD | 2 repair rounds used up | stop. Show the owner `HOLD.md` and `hold.png` (failing frames and timecodes). Never deliver or publish it as passed. Only the owner clears it |

The render stage also re-runs the direction check against the plan, so after a repair that changes a push or an entrance, change the same field in `direction.json`. A repair that changes a hero, a picture or a carry-over goes back through the `direction-checker` first.

Repairs that are allowed: push, `tr` and its keys, picture choice for a shot, crop, `pan`, caption height, text size, sticker place, splitting a long shot at a word. For a `brand R-...` flag also change what that rule names (mascot on or off a shot, picture kind, entrance, shot split). Never the voice, the script, the owner's picks or a rule.

A still stretch on a picture the plan thought was alive (a screenshot or a clip that is itself still): remove `"pan": false` so the engine pans it, give a still picture a `push`, or use another picture.

## Full AI video (`reel_build: ai_footage`)
The plan is the `/reel-director` storyboard (`REEL/reel_{post_id}_{date}.md`): each of its 5 scenes is one beat. The commands are the ones above, with the storyboard where a Code reel gives its presenter plan; `scripts/ai_video.py` reads it with reel-render's own parser. Its numbers: `motion-rules.json` `kinds.ai_video`.

**Before the paid render** (`/reel-render` refuses to spend without this PASS):
1. `python FD/scripts/direction.py seed <storyboard.md> --out REEL/_direction/direction.json` (spoken lines from the `_vo.json` next to it; an older reel without one: `--master-table <file>`).
2. For every beat write `hero` (something seen in its `start_frame` or `end_frame`) and `carries`: what from the previous scene's END frame is in this scene's START frame, or `none`. At least 2 of the 4 scene changes carry something.
3. `direction.py check`, `direction.py sheet`, the `direction-checker` agent (its sheet has a "Full AI video" section), `gate.py ... plan --plan <storyboard.md>`.
Repairs here: the storyboard's frames, Camera, Motion and Transition lines, scene lengths (4 to 6 s), and each beat's hero and carries. After any storyboard change, seed again: the check refuses a sheet whose scene changed. Never the voiceover lines or the owner's picks.

**After the render**, on the edited reel (pro-edit's motion-graphics layer on, before sound):
1. `python FD/scripts/review_frames.py <edited.mp4> --plan <storyboard.md> --out REEL/_direction/frames`, then the `reel-reviewer` agent.
2. `python FD/scripts/gate.py REEL/_direction/loop.json render --video <edited.mp4> --footage <reel-render's stitched mp4> --plan <storyboard.md> --agent PASS|FAIL`. Always give `--footage`: AI-made jumps are measured on the footage, because the edit's own cards look like jumps.

Repairs that cost nothing:
- A still stretch at the end of a scene (the model's clip ran out of movement, `frozen_run`): since 2026-12-08 `render-provider/scripts/assemble.py` fixes this by itself (cuts the still tail, plays the rest up to 15 % slower, pushes only past that; see its `assembly.fills`). For a reel stitched before that, or by hand: a slow push over that whole scene, 0.015 of the frame a second, then stitch again: `ffmpeg -i scene.mp4 -vf "scale=2160:3840,zoompan=z='1+0.015*on/30':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30" -an out.mp4`. Tested on client B reel-01: 3 frozen endings (5.3 % of the reel) to none; 0.01 was already enough.
- A still end card from the edit: give it a slow push or shorten it.
- A jump inside a scene (`model_cut`): keep the side of the jump that fits the line, fill the time with a push on it; never show both sides.
- A scene too long (`shot_length`, a brand `shot_s` rule): shorten it in the storyboard and give the time to its neighbour, then render only if the clip must change.
A repair that costs money (a new clip for one scene) only after the owner's yes on the `/render-provider` approval card. No yes: that round counts as failed.

## Brand footage (`reel_mode: brand-video-footage`)
The plan is pro-edit's Remotion `plan.json` ("Variant: voiceover over b-roll"): each shot between two `cuts` is one beat; `scripts/brand_footage.py` reads it. Its numbers: `motion-rules.json` `kinds.brand_footage`. The plan must say where the client's designed end card starts: `"endCardAt": <seconds>` (pro-edit writes it; without it the card is treated as ordinary footage and fails `frozen_run`).

**Before the Remotion render** (after the plan is approved, before the 8-10 s preview):
1. `python FD/scripts/direction.py seed <plan.json> --out REEL/_direction/direction.json` (fills times, spoken words, `on_screen` headline words, and the protected end card).
2. For every footage beat write `hero` (what the eye looks at in that clip: look at the clip, never copy the headline), `hold.what` (what moves in the clip) and `carries` (what it shares with the previous shot, or `none`). A still photo used as a shot gets `hold.type` `none` or a push.
3. `direction.py check`, `direction.py sheet`, the `direction-checker` agent (its sheet has a "Brand footage" section), `gate.py ... plan --plan <plan.json>`.
Script rules here: `flash_shot` (no shot under 0.2 s: a 2-frame black gap or a 4-frame sliver of another clip is a leftover), `end_card_clear` (no headline, sparkle, card, caption word or grade runs onto the end card), `live_hold`, `matches_plan`, brand rules.
Repairs: merge a flash shot into its neighbour (move or delete the cut, fill a black gap from the neighbouring clip), end a headline or caption word before `endCardAt` (shorten its `end`; a word said over the card is simply not captioned), stop the last grade at `endCardAt`, choose another clip. Never the voice, the script or the owner's picks.

**After the render**, on `out/edit.mp4` (before sound, which comes from `/brand-sound-effect` afterwards):
1. `python FD/scripts/review_frames.py <edit.mp4> --plan <plan.json> --out REEL/_direction/frames`, then the `reel-reviewer` agent.
2. `python FD/scripts/gate.py REEL/_direction/loop.json render --video <edit.mp4> --plan <plan.json> --agent PASS|FAIL`.
The end card is left out of `frozen_run` and `shot_length`; `end_card_silence` measures it instead: it may sit still while the voice talks over it, then at most 1 s silent (owner, 2026-12-08). Repair: trim the silent tail (`durationInSeconds`). `transition_run` is not used for this kind (every change is a cut to new footage).

## Say in the report
Motion numbers (share of the reel that sits still, longest stretch, carry-overs, share of plain cuts), the reviewer's notes, rounds used, and what was not checked.

## Limits
- Code reels, Full AI video and Brand footage only. Talking head and the AI presenter have no module yet.
- Brand footage: the sheet is text only (the checker cannot see the clips; the hero is the planner's word), carries are not counted, and `end_card_silence` hears any sound: run it before sound effects are mixed in, or a sound effect on the card counts as voice.
- Full AI video: `model_cut` sees a hard jump; a slow morph (a face changing over a second) is left to the reviewer, who sees still frames. Before the render the sheet is text only: no picture exists yet.
- The reviewer sees frames, not motion or sound.
- The hold is a file and an instruction: `/ig-fb-publish` does not read `loop.json` yet.
- A finished file with a cover in front runs about 0.3 s behind plan times: check the render before the cover is added.

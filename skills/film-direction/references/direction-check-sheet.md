# Direction check sheet (look: direction)

Used by the `direction-checker` agent on one reel's `direction.json` and its thumbnail sheet, before any render. The script (`direction.py check`) has already measured the numbers (a finished hold, hand-off counts, same-action runs, plan match); you check what a script cannot: whether the words in the file make sense against each other.

Files you read: `direction.json`, `direction.sheet.png`, `references/motion-rules.json` (the `direction` part and the `kinds` part named by `direction.json` `kind`: `code` when there is no `kind`), the plan named in `direction.json` `plan` (a presenter plan: only each shot's spoken words and picture kind; a Full AI video storyboard `.md`: only to see that each beat's frames are its scene's; a Brand footage Remotion `plan.json`: only its `words`, `headlines` and `endCardAt`).

Files on the slip: `direction.json`, `direction.sheet.png`.

## Points

1. **Hero fits the line.** For every beat, `hero` is what the viewer looks at while `line` is said. Fault: the hero has nothing to do with the line, or contradicts it. Quote the `line` and the `hero`.
2. **One hero.** A beat's `hero` names one thing to look at. Fault: it names two or more equal things ("chat and calendar") with no main one.
3. **The carry is real.** Where `carry_tr` is `match`, `grow` or `mask`, the thing named in `carries` must appear in this beat's `hero` or `hold.what` AND in the previous beat's. Fault: it appears in only one, or in neither. Quote the three fields.
4. **Same idea twice.** Two neighbouring beats with the same `hero` (same thing, same words) and `carries` of `none`. Fault. The only exception: both lines say the same words again, or one running count. Two different items of a list ("writes posts" then "makes reels") need two different pictures, so that is a fault.
5. **The hold changes something you can see.** A beat longer than 0.6 s whose `hold.type` is `clip`, `count`, `stagger` or `scroll` must say in `hold.what` what changes. Fault: `what` is empty, or describes something still ("the card stays", "same picture").
6. **The sheet shows the file.** Open `direction.sheet.png`. Fault: a beat's box shows a different hero text, hold or hand-off than `direction.json` (the sheet was made from another version), or beats are missing from it.
7. **The brand's own rules.** Only when `brand-rules.md` is next to `direction.json`: check every rule in it against every beat. Fault: a beat or the whole sheet breaks it. Quote the rule id and the beat. A brand rule stands over the "Never a fault" list below. No file: say nothing about this point.

## Full AI video (`kind` is `ai_video`)
Each beat is one AI scene: `start_frame` and `end_frame` are the two pictures the video model animates between, `camera` and `hold.what` are its Camera and Motion lines, `transition` is how it hands over to the next scene. Here `hold.type` is the camera move word from the Camera line (the `hold_types` list is for Code reels), there is no `carry_tr`, and the sheet shows text only: no picture exists before the paid render. Points 1, 2, 4, 6 and 7 stay as written. Points 3 and 5 change, and point 8 is added:

3. **The carry is real.** Where `carries` is not `none`, the thing it names must be in the previous beat's `end_frame` AND in this beat's `start_frame` (the two pictures that meet at the cut). Fault: it is in only one of them, or it is in an earlier scene but not in the previous beat's `end_frame`. Quote both frames.
5. **One scene changing.** `end_frame` is the same scene as `start_frame` a few seconds later (the clip is made from start to end): the same place and subject, moved by the `camera` line or the `hold.what` action. Fault: `end_frame` shows another place or subject that neither the camera nor the action leads to (a villa that becomes an apartment block, a family that becomes an empty end plate). Quote both frames and the camera line.
8. **The hero is in the pictures.** The `hero` must be visible in `start_frame` or `end_frame`. Fault: it is in neither.

## Brand footage (`kind` is `brand_footage`)
Each beat is one shot of the client's own footage between two cuts of pro-edit's Remotion plan (`plan` names that `plan.json`: its `words` are the spoken words, its `headlines` the big words). `on_screen` is the headline the edit draws on that shot, `hold.what` is what moves in the clip, and the beat marked `protected` is the client's designed end card. There is no `carry_tr`, and the sheet shows text only: you cannot see the clips. Points 1, 2, 4, 6 and 7 stay as written; point 1 also covers `on_screen`. Points 3 and 5 change, and point 9 is added:

3. **The carry is real.** Where `carries` is not `none`, the thing it names must appear in the previous beat's `hero` or `hold.what` AND in this beat's. Fault: it appears in only one of them. Quote the fields.
5. **The hold says what moves.** A footage beat longer than 0.6 s must say in `hold.what` what moves in the clip. Fault: empty, or something still. Never ask for movement on the `protected` end card.
9. **The end card is left alone.** The `protected` beat is the last beat, its `hero` is the card, and its `on_screen` is empty. Fault: another beat is marked protected, the end card is not last, or it has headline words. A still end card is never a fault: its sound and length are measured after the render.

## Never a fault
- Taste: which hero, which hold, which order.
- A real or official picture, a GitHub page or a news page as the hero of a factual line (owner rule: show the real thing).
- A brand default that relaxes a rule (Eligoo code-mode default: text cards up to 40 %, no frames).
- Anything the script already measured (`live_hold`, `handoff`, `same_action_run`, `matches_plan`, `complete`): do not repeat it.
- A hero that looks like stock footage: that is a note, never a fault.
- Full AI video: the style, the colour mode, a product mark (`{shot:...}`, `{product:...}`, `{hold}`), and the captions, cards and end card that the edit adds later.
- Brand footage: the same place shown again later in the reel (a footage reel cuts back to the client's few locations), a headline that shortens or translates the spoken words, the client's logo or badge in their footage, and the spoken words being in another language than the headline.

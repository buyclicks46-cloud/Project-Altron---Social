# Approval: finished files, checks and the approval file

*Side file of `fastlane`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: Phase 2, steps 1 and 4.*

   | Format | Finished file | Refuse when |
   |---|---|---|
   | poster | `03-creatives/poster/poster_{post_id}_*.png` (or .jpg) | no image |
   | carousel | every `03-creatives/carousel/carousel_{post_id}_*_slide{n}.png`, in slide order | fewer than 5 slides |
   | reel | `03-creatives/reel/{post_id}/reel_{post_id}_*_final.mp4` | only `_edit.mp4` or the raw render: the voice or sound step has not run |
   | story with voiceover | `03-creatives/story/story_{post_id}_*_final.mp4` | no `_final.mp4` |
   | story, music and text only | `03-creatives/story/story_{post_id}_*.mp4` | no video |

   **Source match on the approval screen** *(2026-11-28)*: no PASS stamp for this file's sha1 (reel, voiced story) or no passing `formats_check.py source` (poster, carousel): do not show it for approval. With the file, show a table: source point, the post's words, change (if any).

   **Communication check, before the client sees it** *(2026-11-25; split into words and picture 2026-12-07)*: two read-only agents, each starting fresh.
   - **Words:** the read-only `content-verifier` agent (Agent tool, `subagent_type: content-verifier`) with W, slug and the post file `02-content-plan/fastlane/{post_id}.json`. It asks: spoken to the ICP, the brand's own message, brand limits.
   - **Picture and sound:** for a reel or story first run the measuring sheet, `"~/.claude-video-skills-data/ocr-venv/Scripts/python.exe" "<skills>/content-qa-gate/scripts/measure_video.py" W <file> --post {post_id}` (free; it writes the frame sheets, the opening sheet and `_measure.md` into the file's `_check/` folder). Then send the read-only `visual-checker` agent (`subagent_type: visual-checker`) these lines: `client: W`, `post: {post_id}`, `format: {type}`, `look: final`, the sound facts (voice provider and id, music source, the sound-effect log lines for this post), and `files:` the finished file(s), the cover, and the `_check` sheets for this file. It asks: the real logo, the brand's look, the approved words on screen, the opening, the words heard, the sound and the motion.
   **Words:** a `blocking` flag: fix the copy and check again once; still blocked, stop that post and say why. **Picture and sound advises only** *(owner, 2026-12-08: it failed its test against the owner's marks)*: fix once only a clear mistake (a wrong or redrawn logo, misspelled or cut-off words, missing audio, words dropped from the voice), never with a new paid render. It never stops a post: list what is left in plain words on the approval form and the owner decides. Save both reports as `04-delivery/fastlane/{post_id}-verifier.md` with the file's sha1 and show their verdict lines on the approval form.

```markdown
# {post_id}: fast-lane approval
status: ✅ APPROVED — CLEARED FOR PUBLISHING
type: {poster | carousel | reel | story}
approved_by: {name}, {how}, {date}
asset: {path} · sha1 {hash}
slot: {YYYY-MM-DD HH:MM} (clash: {post id or none})
```

   A carousel has one `asset:` line per slide, in slide order. Set `scheduled_date` in the post file to the slot date.

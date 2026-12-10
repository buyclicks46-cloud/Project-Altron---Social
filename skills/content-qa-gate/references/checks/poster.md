# Check sheet: poster

**Files on the slip**
- `plan`: the designer's prompt file `03-creatives/poster/poster_{post}_*.md` (the file the render pack names as its `source`).
- `stills`: not used for posters (the render is the finished picture).
- `final`: the finished image that will be posted (`03-creatives/poster/*{post}*.png` or `.jpg`; the most finished one: `_final` before `_edit` before the bare render).

**Sources:** the post entry (hook, body, cta, `key_message`), the designer's prompt file (for `final`), the brand sources in the agent, and the 3 posters before this one by date (their prompt files in `03-creatives/poster/`). For `final`, the output of `formats_check.py zones <image> --format poster` when the caller gives it.

1. **One message in 2 seconds.** One headline and one main picture carry the post's one message (its hook or `key_message`). Two headlines of the same size, or a picture that says something else than the words, is a fault. In a plan: one headline and one hero are planned.
2. **Words in the picture are right** (V3). In a plan: every word the image is asked to carry is the approved copy, letter for letter.
3. **Hands and objects are whole** (`final`). No extra or missing fingers, no melted, doubled or floating objects, no garbled letters in the background.
4. **Not a copy of the last 3 posters.** The same hero subject, the same layout and the same background as one of the 3 posters before it is a fault. One of the three alone is fine.
5. **Planned for the brand's canvas** (`plan`): the RENDER-META line's canvas is the brand's poster canvas in the visual identity, and the logo zone is inside the canvas and not on the hero's face or the headline.
6. **Nothing in Instagram's margins** (`final`): a FAIL line from the zones check is a fault, quote it. No zones output given: CANNOT VERIFY (a note).
7. **It stops the scroll** (`final`, and `plan` for the planned layout). Read `<skills>/senior-poster-designer/references/composition-rules.md` sections 2 and 7. A fault: no single focal point (two or more things fight equally for the eye, or the eye lands on nothing), or the hero is too small or too quiet to be seen first at phone size. Quote what is seen and where. The other composition rules (bands, balance, depth, colour echo, grid match, colour order) are "craft:" notes. The focal-point fault applies to every poster, whatever its date: it is the same idea as point 1 (owner: a poster that is not attention grabbing is bad, 2026-12-07).

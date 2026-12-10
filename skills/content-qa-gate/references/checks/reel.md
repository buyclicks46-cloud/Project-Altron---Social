# Check sheet: reel

**Files on the slip**
- `plan`: the reel's design file, the one the render pack names as its `source` (the storyboard `03-creatives/reel/{post}/reel_{post}_*.md` or `03-creatives/reel/reel_{post}_*.md`), and the edit plan `03-creatives/reel/{post}/*plan*.json` when one exists.
- `stills`: the start and end pictures made for the clips (`03-creatives/reel/{post}/*.png`), one line each.
- `final`: the finished reel `03-creatives/reel/{post}/*_final.mp4` (else `_edit.mp4`) and its cover `*_cover.png` when it has one.

**Sources:** the post entry (`script_beats` or hook/body/cta, `opening`, `max_seconds`, `voice`, `reel_mode`), the design file (for `stills` and `final`), the brand sources in the agent, `01-brand/style-references/video/video_style.json` (or the post's `02-content-plan/fastlane/{post}-style-map.json` for a borrowed style), `<skills>/hook-writer/references/hook-checks.md` section 5, and the reel before this one by date (calendar and `02-content-plan/fastlane/fl-*.json`). For `final`: the opening sheet `*_opening.jpg` with the `formats_check.py opening` result, the frame sheets, the shot sheet and the measuring sheet `*_measure.md`, all made by `measure_video.py`.

**Plan look** (before any money)
1. **The opening is planned.** The post's `opening` names a real picture at 0.0 s, its movement, an on-screen line of 5 words or fewer and a first sound, and its `lead` differs from the reel before it.
2. **Every spoken line has its picture.** Each script line has a shot in the plan that shows what the line says. A line with no shot, or a shot that shows something else, is a fault.
3. **Real pictures where the brand wants them.** A factual reel (news, a tool, a page) plans the maker's own video or the real page as b-roll; a mascot or presenter is only the owner's own pose cut-outs, never drawn or built by AI (owner rules 2026-11-28 and 2026-11-20, all brands), unless the brand's calibration file says otherwise.
4. **Different from the last reel.** The same first shot kind and the same layout as the reel before it is a fault.

**Stills look** (before paid clips)
5. Each picture is its beat's shot, with whole hands and objects, no garbled text and no person from a Do-Not-Target group. The real thing the reel is about is the biggest element, never the mascot alone.

**Final look** (the exact file)
6. **The opening works** (craft: notes, never a fault). Answer O1 to O7 of hook-checks.md section 5 from the opening sheet, quoting what you see. A FAIL from the `opening` script, or any no, is a "craft:" note. No opening sheet given: Cannot verify. For O6 take the audio layer from the script's sound-start result and the post's `opening.sound`, the verbal layer from the script; for O7 find the reel before this one by date and look at its opening sheet in `03-creatives/reel/{post}/` when there is one: the same kind of first shot is a no even when the recorded leads differ.
7. **The message lands in the file**, not only in the caption: the post's one message is read or heard in it.
8. **The words heard are the script.** From the measuring sheet: a missing, added or changed spoken word that changes the meaning is a fault; small drift (a "the", a "so") is a note, and so is one word heard as a word that sounds like it ("will" for "wheel"): the free speech reader mishears those. The voice in the sound facts is the brand's or the post's own `voice`, else a fault.
9. **The sound is there.** From the measuring sheet: an audio stream is there (silent is a fault unless the post says the owner allowed it). Craft notes, never faults: dead silence of 1 second or more inside the reel; music closer than about 14 dB under the voice (owner, 2026-12-03); sound effects the sheet lists as off their frame. Where the music came from is the owner's job (see the agent): never a fault.
10. **Not choppy** (craft note). The measuring sheet marks a sentence choppy when 3 or more pauses of 0.3 s or longer fall inside it. Report it as a "craft:" note.
11. **Captions say what is spoken.** Words the measuring sheet reads on screen as captions are the spoken words at that moment. A caption word that is misspelled, garbled, or says something else than the spoken line (a different number, name or claim) is a fault. An extra word that is spelled right and fits the post (an end-card line, a label) is a "craft:" note.
12. **Length** (craft note). The measured length is no more than the post's `max_seconds` (or 40 s when it has none). Longer is a "craft:" note.
13. **Motion.** The frame and shot sheets break no `do_not` item of the video style (a fault); other drift is a note.
14. **The cover** (when given) passes V1 to V3.

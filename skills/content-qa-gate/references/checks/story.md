# Check sheet: story

**Files on the slip**
- `plan`: the story storyboard `03-creatives/story/story_{post}_*.md` (the render pack's `source`).
- `stills`: the frame pictures made for the clips (`03-creatives/story/*{post}*.png`), one line each.
- `final`: the finished story file(s) (`03-creatives/story/story_{post}_*_final.mp4`, else `_edit.mp4`, else the render; or the story image).

**Sources:** the post entry (hook, body, cta, `voice` when it has one), the storyboard (for `stills` and `final`), the brand sources in the agent, `01-brand/style-references/video/video_style.json`. For a finished video: its frame sheets (first look, whole clip, last 3 seconds), its measuring sheet when it has a voice, and the output of `formats_check.py zones <file> --format story`.

1. **Readable in 3 seconds.** Each frame carries one short line (about 8 words or fewer) in large type. A frame that needs longer than 3 seconds to read is a fault.
2. **Nothing under Instagram's buttons** (`final`): a FAIL line from the zones check is a fault, quote it. No zones output given: CANNOT VERIFY (a note). In a plan: no text planned in the top or bottom band the storyboard's canvas marks as covered.
3. **The first frame says it is the brand**: the real logo or the brand's palette and type are on frame 1.
4. **Voice** (voiced stories): the voice in the sound facts is the brand's (brand-audio Voice in use, or `providers.json` `voice`) or the one the post's `voice` names. Any other voice is a fault; a provisional brand voice is a note. The measuring sheet's spoken words match the story's script (a changed or missing word that changes the meaning is a fault).
5. **Motion** (video): the frame sheets break no item of `video_style.json`'s `do_not` list (a fault); any other drift from the style is a note.
6. **Stills** (`stills`): each picture shows its frame of the storyboard, with whole hands and objects and no garbled text.

# Check sheet: carousel

**Files on the slip**
- `plan`: the designer's storyboard `03-creatives/carousel/carousel_{post}_*.md` (the render pack's `source`).
- `stills`: not used for carousels.
- `final`: every finished slide image of this post, in order (`03-creatives/carousel/*{post}*`), one line each.

**Sources:** the post entry (`slides`, hook, cta), the storyboard (for `final`), the brand sources in the agent. For `final`, the output of `formats_check.py zones <slides> --format carousel` when the caller gives it.

1. **Slide 1 stops the scroll.** It carries the hook as one big headline or one striking picture, readable at phone size. A slide 1 that is mostly small text, or opens on the brand name only, is a fault.
2. **One point per slide, in order.** Each slide carries the one point of the post's `slides` entry with the same number. Two points on one slide, a point missing, or slides out of order is a fault.
3. **The same look on every slide.** Same palette, fonts, logo place and margins from the first slide to the last. One slide in another style is a fault.
4. **The last slide only asks.** It carries the post's one CTA and nothing new (no new point, no second ask).
5. **Count.** The number of slides is the number in the post's `slides` (5 by default).
6. **Nothing in Instagram's margins** (`final`): a FAIL line from the zones check is a fault, quote it. No zones output given: CANNOT VERIFY (a note).

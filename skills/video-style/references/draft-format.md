# The draft: fields and rules

*Read in Step 5 before writing the draft. Every rule here is binding. `W`, `S` and `V` mean the same as in SKILL.md.*

Write `V/video_style.draft.json`:

```json
{
  "brand": "{slug}",
  "sources": [{"n": 1, "source": "{link}", "duration": 0}],
  "pacing": {"median_shot_s": 0, "cuts_per_10s": 0, "first_cut_s": 0, "median_duration_s": 0, "note": "from _breakdown/summary.json"},
  "captions": {"main_font": "{brand body font}", "emphasis_font": "{brand heading font}", "words_per_line": 0, "emphasis_rule": "", "placement_rule": "", "seen_in": 0},
  "rhythm_rules": ["{e.g. a new idea is announced on the speaker's face; it is described with a visual}"],
  "rules": [{"n": 1, "rule": "{testable on one line of script}", "seen_in": "{k} of {n} reels", "example": "V03-A07"}],
  "hook": "{how the first 3 s work in these reels}",
  "hooks": [{"n": 1, "source": "{link}", "words_3s": "", "text_on_screen": "", "opening_shot": "", "first_cut_s": 0, "scene_type": "{type id}", "how": ""}],
  "ending": "{how they end}",
  "scene_types": [{
    "id": "line-text", "name": "Line and text",
    "what": "{what the viewer sees}",
    "use_when": "{the script moment that triggers it, testable on one line of script}",
    "composition": "{layout, where the subject and text sit}",
    "text": "{text design in this type, with sizes and the small-to-big ratio}",
    "motion": "{what enters, how and how long in ms; the camera; easing}",
    "recipe": "{the build in two or three measured sentences: what to make, in which order, timings}",
    "colour": "{in the brand's palette names}", "texture": "{paper, grain, none}",
    "fits_formats": ["reel", "story"], "fits_modes": ["brand-video-render", "brand-video-footage", "talking-head-render", "talking-head-footage"],
    "build_with": "{AI scene frames | client footage | motion graphics in post | stock b-roll}",
    "animations": ["V03-A07", "V05-A02", "V11-A14"],
    "rules": [3, 7]
  }],
  "do_not": ["{things to avoid, from the references and from brand-dna's counter-voice and the visual identity}"]
}
```

Rules for the draft:
- **Numbers are measured.** `catalog_sheet.py` fills `count`, `seen_in`, `duration_s`, `examples` and each type's `sound` (share of its animations with an effect, which roles, how long they ring) from the animations it lists, and copies the sound map in. Never type those numbers yourself. `pacing` and `hooks[].first_cut_s` come from `summary.json` / `shots.json`.
- **The brand wins.** Fonts are the brand's own (`brand_ruleset.typography`: heading font for emphasis, body font for the main text), colours from the brand palette, the logo the brand's real file. The references give structure, timing and sound, not their colours, fonts or logo.
- **No named style.** Describe the style by its parts. Never call it after a creator, an account or a category.
- **Text behind the speaker** *(owner, 2026-12-16: Talking head Premium merged into Talking head)*: when the Talking group shows big words placed behind the speaker (the person in front of the text), group those animations into one scene type with the fixed id `text-behind-speaker`, `fits_modes` the two talking-head modes, `build_with` "motion graphics in post". The look is built into the edit plan and offered in every talking reel anyway; a learned type only gives it this brand's measured timings and example shots, so never name it anything else. The usual minimum applies (3 animations); fewer: leave it out (the built-in look stays) and say in the catalogue message how many were seen.
- **fits_modes**: types with a speaker on screen fit the talking-head modes only (a type that only works as a split also gets `"layout": "split"`); types with no person fit the brand-video modes; motion-graphic types fit every mode as a post layer. Old numbers (1.1-2.2) in a draft are rewritten by `catalog_sheet.py`.
- **do_not** always includes: never copy a reference's logo, watermark, faces, exact on-screen text or music.

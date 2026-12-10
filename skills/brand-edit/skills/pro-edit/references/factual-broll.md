# Factual reels: show the real thing (owner default, 2026-12-02)

Applies to every brand, fast lane and monthly plan, every reel mode's b-roll. First built on Eligoo fl-13 (Open Montage on GitHub).

**A reel is factual when its subject can be looked up**: news, a tool or app, an update or launch, a GitHub repo, a company's announcement, research, or a claim that stands on a number. Write `"factual": true` in the post file. Advice, opinion or a story is not factual: the normal "B-roll source order" applies.

## 1. Find the sources (before the script is final, so before the voice)

Look for all of these; keep what exists.

| Source | Where | Good for |
|---|---|---|
| Official video | the maker's own YouTube or Instagram (pro-edit "B-roll source order", step 1, says how to confirm it) | "see it working" |
| Official page | the GitHub repo, docs, changelog, launch post, the maker's blog | the name, what it does, numbers, "free", "open source" |
| News article | a web search for the subject plus this week or month; a known publisher's own article, not a copy of it | "it just launched", who said it, dates |
| Blog or report | the author of the research or test, not a summary | study results, comparisons |
| Google Trends | **refuses robots (HTTP 429, tested 2026-12-02).** Only from a screenshot the owner supplies, as an `image` take. Never work around the block, never draw a fake chart | "everyone is searching for this" |

Never the source creator's reel, a fan repost, or a page that only repeats the news. `python page_video.py look <url> <folder> --find "words"` shows what a page holds, its videos, and whether the words you want are really there.

## 2. Use the live number

When the page shows a newer number than the source, the script, captions, cards and post caption say the live one, rounded down (84.9k stars -> "over 80,000"), and the same number is used everywhere. Log it in the post: `"live_numbers": [{"source": "60,000", "live": "84.9k", "said": "over 80,000", "url": ""}]` and say so in the report. This is the one change a faithful post makes to the source's facts. It is not a fact check: a claim that cannot be found on a page stays as the source says it, and the shot uses another picture.

## 3. Proof map: the best picture for each spoken line

Write `02-content-plan/_research/<post or source>/proof-map.json`, one row per line or phrase: `{"line", "show": "page | official-video | brand-page | scene | pinterest", "url", "page_words", "video", "offset", "why"}`.

- A **name, number, claim, quote or date**: the page, with the page's own words highlighted. Pick the passage closest to the line; the words on the page need not match the script, but must say the same thing.
- **"See it working", a result, a style of output**: the official video, full frame, or playing inside its own box on the page.
- **A list or a feeling** (a role, "any format", the ask): the brand's own word page or approved scene.
- At least one page shot and one official-video shot when both exist.
- **Nothing real fits the line:** the brand's word page or an approved mascot scene first; Pinterest only for a plain mood shot, never for a line that states a fact. The report names every Pinterest shot and why.
- No more than about three page shots in a row: put a word page, scene or official clip between runs. A talk beat stays where the brand's pattern wants one.

## 4. Turn the page into smooth video

`engine/page_video.py` (free, local; its header has the full spec). System Python with `playwright` (Chromium), `opencv-python`, `numpy`, `pillow`, plus `ffmpeg`.

```
python page_video.py capture <spec.json>     # live page(s), once
python page_video.py render  <spec.json>     # one silent 1080x1920 clip per take
```

1. Word times come from the final voice (`words.json`). Each `mark` starts on its spoken word and ends with it; the camera move to it starts about 0.3 s earlier (0.6 s for a long way down).
2. One take covers one stretch of neighbouring page. Several shots can share it (same file, growing `offset`), so the recording runs on while the mascot's pose changes. Places more than 2,000 px apart are two takes with a cut.
3. Leave `zoom` out and the whole phrase fits. Set it (1.75 to 2.5) only for a name or a number. A highlighted phrase is never cut off at the screen edge.
4. `"play"` runs the page's own video inside its box, from the official file.
5. In the reel plan: `{"kind": "clip", "path": "<take>.mp4", "offset": 0, "pan": false}` with no frame, the mascot's pose at `scale` 0.48 or less on the side away from the highlight, and `"emph": false` on captions over a light page (the cream box vanishes on white). On a white or light page the logo is the brand's dark round badge (`brand_ruleset.logo_on.dark` file; Eligoo: `eligoo-dark-round.png`), never a light logo with a ring, outline or frame around it (`logo_never`; owner decision 2026-12-07).
6. Cookie and sticky bars are taken out of the picture; nothing is clicked or accepted. Empty ad boxes: name them in `hide`.

**The page will not open for a robot** (the tool says so): another page for the same fact, else the owner's own screenshot as `"image"`. Never disguise the browser or solve a check.

## 5. Check before the sound step

Look at one frame per page shot and a strip through the longest move: the highlighted words are whole, readable and clear of the caption, logo and mascot; no doubled text; the number on screen equals the number said. `page.json` keeps each page's link, title and capture time: that is the proof record. If the post goes out more than 7 days after capture, capture again and compare the number.

Say it plainly in the report: the page and its words are real; the pointer, the highlights and the movement are added.

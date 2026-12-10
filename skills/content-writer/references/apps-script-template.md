# Apps Script template and continuation protocol

*Side file of `content-writer`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: APPS SCRIPT TEMPLATE (fallback delivery, and the tab names, column schemas and row formats Connector Delivery reuses) and CONTINUATION PROTOCOL.*

This section is the source of truth for the Apps Script output format and, equally, for the tab names, column schemas and row formats that Connector Delivery reuses. `references/apps-script.md` and `references/content-templates.md` supplement this section when present — if either is absent, this section governs entirely.

### Helper Function (required — use setupSheet, never buildSheet)

```javascript
function setupSheet(name, headers) {
  var sheet = ss.getSheetByName(name);
  if (!sheet) sheet = ss.insertSheet(name);
  sheet.clearContents();
  sheet.getRange(1, 1, 1, headers.length).setValues([headers]);
  sheet.getRange(1, 1, 1, headers.length).setFontWeight('bold');
  return sheet;
}
```

Pattern: reuse existing sheet if found — never delete and recreate. `clearContents()` resets data without destroying sheet formatting. Always bold row 1. Do NOT use a `buildSheet()` pattern that calls `ss.deleteSheet()`.

### Function Name Convention

```
function create{BrandNameNoSpaces}ContentArchive() { ... }
```

Strip spaces and punctuation from brand name. Example: "Eligoo OS" → `createEligooOSContentArchive`. "Acme Builders" → `createAcmeBuildersContentArchive`.

### Outer Scaffold

```javascript
function create{BrandNameNoSpaces}ContentArchive() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();

  function setupSheet(name, headers) {
    var sheet = ss.getSheetByName(name);
    if (!sheet) sheet = ss.insertSheet(name);
    sheet.clearContents();
    sheet.getRange(1, 1, 1, headers.length).setValues([headers]);
    sheet.getRange(1, 1, 1, headers.length).setFontWeight('bold');
    return sheet;
  }

  // REELS
  var vidSheet = setupSheet('Reels', ['Post #','Theme','Mode','Unified Script','Long Caption','Hashtags']);
  var vidData = [ /* reel rows */ ];
  if (vidData.length) vidSheet.getRange(2,1,vidData.length,5).setValues(vidData);

  // CAROUSELS
  var carSheet = setupSheet('Carousels', ['Post #','Theme','Slide #','Slide Copy','Caption (once per carousel)','Hashtags']);
  var carData = [ /* carousel rows — one row per slide */ ];
  if (carData.length) carSheet.getRange(2,1,carData.length,6).setValues(carData);

  // POSTERS
  var posSheet = setupSheet('Posters', ['Post #','Theme','Post Copy (Hook / Body / Soft CTA)','Long Caption','Hashtags']);
  var posData = [ /* poster rows */ ];
  if (posData.length) posSheet.getRange(2,1,posData.length,5).setValues(posData);

  // STORIES
  var stoSheet = setupSheet('Stories', ['Post #','Theme','Post Copy (Hook / Body / CTA)','Hashtags']);
  var stoData = [ /* story rows */ ];
  if (stoData.length) stoSheet.getRange(2,1,stoData.length,4).setValues(stoData);

  // CALENDAR
  var calSheet = setupSheet('Calendar', ['Week','Date','Day','Post #','Format','Theme','Posting Goal']);
  var calData = [ /* calendar rows */ ];
  if (calData.length) calSheet.getRange(2,1,calData.length,7).setValues(calData);

  SpreadsheetApp.getUi().alert('Done — {N} tabs created: {TabList}. {SkipNote}');
}
```

Omit any section (Posters, Stories, etc.) whose count = 0. Remove its variable declarations entirely — do not leave empty arrays.

### Column Schemas (exact — do not add, remove, or rename columns)

**Reels:** `['Post #', 'Theme', 'Mode', 'Unified Script', 'Long Caption', 'Hashtags']` — 6 columns

**Carousels:** `['Post #', 'Theme', 'Slide #', 'Slide Copy', 'Caption (once per carousel)', 'Hashtags']` — 6 columns

**Posters:** `['Post #', 'Theme', 'Post Copy (Hook / Body / Soft CTA)', 'Long Caption', 'Hashtags']` — 5 columns

**Stories:** `['Post #', 'Theme', 'Post Copy (Hook / Body / CTA)', 'Hashtags']` — 4 columns (no Long Caption column). The Hashtags column stays in the schema for consistency but is always written as an empty string: Stories carry no hashtags

**Calendar:** `['Week', 'Date', 'Day', 'Post #', 'Format', 'Theme', 'Posting Goal']` — 7 columns

Do NOT add columns for Post ID, Pillar, Employee, Task Type, Hook (separate), Video Length, Video Framework, or CTA (separate). These are content-generation internals — they never appear as spreadsheet columns.

---

### REELS — Data Row Format

```javascript
['Reel N', 'Theme Name', 'Render · Code', 'Unified Script — full flowing prose paragraph here', 'Long Caption text here', '#Tag1 #Tag2 #Tag3 #Tag4 #Tag5']
```

**Mode cell** *(two main kinds, owner 2026-12-03)*: `Real · Brand footage`, `Real · Talking head`, `Real · Talking head Premium`, `Render · Code`, `Render · Code + AI scenes`, `Render · Full AI video` or `Render · AI presenter`, matching the post's fields (`reel_modes.py` `label`); `Render · kind not chosen yet` for a brand-video-render reel with no `reel_build`; `—` when no mode is locked (Manual Mode or an older strategy). Script shape: for the brand-video modes the Unified Script is a voiceover (no speaker on screen); for the talking-head modes it is what the speaker (or AI presenter) says on camera, speakable first person. Same 5 beats and no-labels rule in all four. Write the filming note in the JSON `filming_note`, not in the sheet: brand-video-footage = which clips the client supplies; talking-head-footage = what the speaker films, and which beats are split screen with what supporting visual; talking-head-render = "AI presenter: {the name in `_system/providers.json` `avatar`}", or "presenter not chosen yet", plus which beats need a real screen or place instead of the face (nothing is filmed). Every reel also gets a motion-graphics layer in post, so say nothing about it per reel.

**Unified Script cell — HARD rules:**

- **One flowing narrative paragraph.** All beats (whether EDUCATE → CHALLENGE → COMMENT → NEXT TASK PREVIEW per content-strategy, or the default 5-beat Hook / Context / Escalation / Turn / Resolution) live implicitly inside the prose — never as labelled sections or separate lines.
- **ZERO label prefixes inside the cell.** Never write `Hook:`, `Educate:`, `Challenge:`, `Comment:`, `Context:`, `Escalation:`, `Turn:`, `Resolution:`, `CTA:`, `Next Task Preview:`, or any beat name followed by a colon, anywhere inside the Unified Script cell.
- Transitions between beats: `but`, `so` (the spoken `therefore`) or a spoken signpost ("Here's how it works") — never `and then`.
- Sentences follow `<skills>/conductor/references/script-rules.md`: about 15 words, short, medium and long mixed, never a run of broken lines.
- The script reads as natural spoken monologue from start to finish.

---

### CAROUSELS — Data Row Format (one row per slide)

Slide 1 carries all metadata. Slides 2–5 leave Post #, Theme, Caption, and Hashtags empty.

```javascript
// Slide 1 — full metadata
['Carousel N', 'Theme Name', 'Slide 1', 'Copy: Hook slide text here', 'Long caption text here', '#Tag1 #Tag2 #Tag3 #Tag4 #Tag5'],
// Slides 2–4 — content only
['', '', 'Slide 2', 'Copy: Slide 2 body text here', '', ''],
['', '', 'Slide 3', 'Copy: Slide 3 body text here', '', ''],
['', '', 'Slide 4', 'Copy: Slide 4 body text here', '', ''],
// Slide 5 — CTA only
['', '', 'Slide 5', 'Copy: Comment [TRIGGER] and I\'ll send you [resource].', '', ''],
```

**Slide Copy cell rules:**
- Every Slide Copy cell starts with `Copy: ` (capital C, colon, space) — no exceptions.
- Slide 5 is comment-trigger CTA only — one line, no body content.
- No sequential prefixes (Step N, Tip N, Point N) in slide copy — each slide is standalone prose.

---

### POSTERS — Data Row Format

```javascript
['Poster N', 'Theme Name', 'Hook: [hook text]\n\nBody: [body text]\n\nSoft CTA: [cta text]', 'Long Caption text here', '#Tag1 #Tag2 #Tag3 #Tag4 #Tag5']
```

Post Copy cell uses `Hook:` / `Body:` / `Soft CTA:` labels on separate lines within the single cell. Soft CTA only — never a hard sell or conversion push.

---

### STORIES — Data Row Format

```javascript
['Story N', 'Theme Name', 'Hook: [hook] | Body: [body] | CTA: [cta]', '#Tag1 #Tag2 #Tag3 #Tag4 #Tag5']
```

Stories have no Long Caption column and no hashtags inside the Post Copy cell. `CTA:` label (not `Soft CTA:`).

---

### CALENDAR — Data Row Format

```javascript
['Week N', 'DD Mon', 'DayOfWeek', 'Format N', 'Format', 'Theme Name', 'Posting Goal']
```

Example: `['Week 1', '24 Aug', 'Monday', 'Reel 1', 'Reel', 'Operator Vs Employee Mindset', 'Awareness / Engage']`

- Date format: `DD Mon` (no year, e.g. `24 Aug`, `31 Aug`).
- Post # column (4th): `Reel 1`, `Carousel 1`, `Poster 1`, `Story 1` — format name + number, not a Post ID.
- Format column (5th): bare format word — `Reel`, `Carousel`, `Poster`, `Story`.
- Week: `Week 1` / `Week 2` / `Week 3` / `Week 4` within the batch month.
- Total calendar rows must equal R + C + P + S exactly.

---

### Alert Message Format

```javascript
SpreadsheetApp.getUi().alert('Done — {N} tabs created: {TabList}. {SkipNote}');
```

- `{N}` = number of tabs actually created (omit count for skipped tabs).
- `{TabList}` = comma-separated names of created tabs only, e.g. `Reels, Carousels, Calendar`.
- `{SkipNote}` = one sentence explaining which tab types were skipped and why (Format Lock reason or count = 0). Example: `Posters and Stories were skipped: this Aug 24-31 batch is 4 department openers (Reel) plus 1 tactical follow-up (Carousel) — no Poster or Story slots land in this date range.`

---

### How to Use Block (Apps Script Delivery only — verbatim — always append immediately after closing code fence)

```
**How to Use**
1. Open Google Sheets and create a blank spreadsheet.
2. Go to Extensions → Apps Script.
3. Delete any placeholder code, then paste the entire script above.
4. Click Run → authorize when prompted → return to your sheet.
5. Tabs are built automatically — ready to hand off to your designer or scheduler.
```

### Archive Reminder (verbatim — always append after How to Use, every session, no exceptions)

```
**Archive Reminder**
Save this spreadsheet. Next batch, share the link or file path when asked — this stops themes, hooks, and CTAs from repeating across months.
```

**Connector wording (Connector Delivery):** `**Archive Reminder** — This sheet is your archive: {viewUrl}. Next batch, give me this link and I will read it for the freshness check.`

If the Apps Script block cannot fit in one response:

1. Complete the current data array in full. Never stop mid-array or mid-row.
2. Close the code fence.
3. End with exactly: "CONTINUE -- paste 'continue' to receive the next part. Next: [array name] data."
4. Stop.

On "continue" / "go" / "next" / "keep going":

1. Open a new fenced JavaScript block. Resume from the EXACT next unwritten data array. Never repeat completed arrays.
2. On the final continuation: close the script with the alert line and closing brace, then How to Use block, then Archive Reminder, then state BATCH COMPLETE.
3. Framework choice, exclusion registry, hashtag rules persist across continuations.

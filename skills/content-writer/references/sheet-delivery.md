# Delivery through the Google Sheets connector

*Side file of `content-writer`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: DELIVERY.*

Added 2026-11-03. The Apps Script paste step exists only because chat can't write to Sheets. When the Google Drive and Google Sheets connectors are available, **build the sheet directly and skip Apps Script entirely.** The tab names, column schemas, row formats and copy rules in the template section below still govern the data — only the delivery changes.

**Detect first:** the deferred tools `create_file` (Google Drive connector) and `update_values` / `update_spreadsheet` (Google Sheets connector) must be loadable via ToolSearch. Both present → Connector Delivery. Either absent, or any connector call fails → Apps Script Delivery (the template section below), and say why in one line. Fall back immediately on an auth, permission or quota error from Drive or Sheets; retry a single tab once on a transient write error before falling back.

**Connector Delivery — steps:**
1. **Load tools** with ToolSearch: Drive `create_file`; Sheets `update_spreadsheet`, `update_values`, `get_spreadsheet` (and `get_values` for archive reads).
2. **Create the spreadsheet** with Drive `create_file`: `title` = `{Brand Name} Content Archive - {Month Year}`, `contentMimeType` = `text/csv`, `textContent` = the Reels header row only. This converts to a native Google Sheet with one tab (do not use the deprecated `mimeType` field). **Next batch with an existing archive link:** reuse that spreadsheet, add a new tab set only if the user asks, and never overwrite prior months' rows.
3. **Get the first tab's sheetId** (`get_spreadsheet`, fields `sheets.properties.sheetId` and `sheets.properties.title`), then one `update_spreadsheet` call: rename it to `Reels` and `addSheet` for `Carousels`, `Posters`, `Stories`, `Calendar` (omit any whose count = 0; if Reels = 0, rename the first tab to the first created type instead). The reply lists each new sheetId.
4. **Write each tab** with `update_values` (range `Tab!A1:..`), row 1 = the exact header from the Column Schemas section, then the data rows in the exact Data Row Formats. Differences from the Apps Script rows: plain strings with no JS quote-escaping; Poster cells use real newlines (`\n\n`) between Hook / Body / Soft CTA; empty cells are `""`. Independent tab writes may be sent in parallel.
5. **Format** with one `update_spreadsheet` call: bold row 1 on every tab (`repeatCell`, `userEnteredFormat.textFormat.bold`), wrap the long-text columns (`wrapStrategy: WRAP`), widen them (`updateDimensionProperties`, ~420–520 px).
6. **Hand over the link** from `create_file`'s `viewUrl`. Say which Drive account owns it and that it is private (not shared) unless the user shares it. Never share or change permissions unasked.

**Rules for Connector Delivery:**
- The user's request to build the content is the authorization to create the one spreadsheet. Do not create extra files, and do not share the file.
- Copy parity still applies: the copy written to the sheet must be character-for-character the copy in `02-content-plan/{slug}-content-calendar.json`. Run Self-Audit check 6 against the values you sent.
- Skip the How to Use block (nothing to paste) — replace it with the sheet link and the tab list. Keep the Archive Reminder in its Connector wording (see below).
- If a write fails midway, report which tab failed and retry that tab only; never leave the user thinking a half-built sheet is complete. If retries fail, fall back to Apps Script Delivery for the whole batch and say so.
- Do not print the full copy block in chat on top of the sheet — the sheet is the deliverable. Print only the self-audit result, the sheet link, and any judgement calls (e.g. a 5th week label).

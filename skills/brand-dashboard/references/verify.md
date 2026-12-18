# Verify (step 8)

Run both; neither needs a display.

```
python scripts/shoot.py <dashboard.html> <out_dir>        # screenshots + console errors + sideways scroll
python scripts/privacy_scan.py data <data.json>           # strict
python scripts/privacy_scan.py page <dashboard.html>      # emails, paths, secrets fail; phones warn
```

`shoot.py` writes `overview.png` (the Dashboard page, full page) and `overview-dark.png`, then opens the 3D office page (sidebar link `[data-view=office]`) for `desktop-day.png`, `desktop-select.png` (gauge selected, camera zoomed), `desktop-night.png`, `phone.png` and prints JSON. It exits 1 on any console error (blocked font loads are ignored) or horizontal overflow at 1280 or 400 px. It uses Chromium with the software WebGL renderer; the browsers are expected in `~/.claude-seo-data/ms-playwright` (set `PLAYWRIGHT_BROWSERS_PATH` to use another).

## Read the images, not only the exit code

| Look for | Fix |
|---|---|
| a person sunk into or floating above a chair | tune `seatTop` for that chair model in the scene's `people` |
| a label hiding another, or a card covering the room | `labelY`, object positions; on phones non-selected labels are hidden by design |
| unreadable text on the brand colours | `references/brand-mapping.md` token rules; re-run with `--theme light` or `dark` |
| "no data" where the owner expects a number | `sync_workflow.py` table and its note; fix the source or the contract, never the page |
| invented-looking numbers | a sample page that is not labelled. Sample mode must show the "Sample data" banner |
| thumbnails missing in the gallery | ffmpeg (videos) or Pillow (images) not found; the card shows "no preview" |

## Hand-over checklist

- scene used, and whether it was the fallback
- the number table summary with every null and its reason
- font substitutions
- screenshots opened and what was checked (overview, day, selected, night, phone)
- privacy scan result
- what was not done: auto-refresh not installed, nothing published, nothing shared with the client

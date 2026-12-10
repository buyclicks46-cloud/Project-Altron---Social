# New brand: before it can be scheduled

A routine only does the **monthly** work. A brand's first set is made interactively, with a person present, because it needs decisions only a person can make.

1. **Workspace**: a folder named after the brand (the folder name becomes the slug, lowercase-hyphen). Put the client's own material in it: logo files, review exports, reports, itineraries, price lists.
2. **Logo**: ask for a transparent PNG/SVG. An opaque logo works (pasted as a badge tile) but only if its background is one solid colour.
3. **Keys**: `FAL_KEY` and `APIFY_TOKEN` in the workspace `.env`. Never paste a key in chat. Check them with `python routine-runner/scripts/preflight.py <workspace>` (it reports accepted / rejected without spending).
4. **Providers**: `_system/providers.json` with its `render` and `scrape` sections (see `/render-provider`, `/scrape-provider`; the Sarvam/voice settings go in its `voice` section). Test a single image before any batch.
5. **Foundation**, interactively through `/altron-agent`: onboarding, Brand DNA (a person confirms the customer and offer choices), Brand Visual, Brand Messaging. Content Strategy.
6. **Logo zones**: after the first renders, fix one logo position per format in `01-brand/style-references/_brand_context.json` -> `logo_zones` (`x_pct`, `y_pct`, `w_pct`) and check each against a real render.
7. **First set by hand**: one of each format, finished with the routine-runner scripts, reviewed by the owner and (if needed) the client.
9. **Create `_system/routine.json`** (start with `approvals.render: "ask"`), run `preflight.py` until it says GO, add the brand to `~/.eligoo-routines/clients.json`, then schedule it (SKILL.md, Scheduling a client).
10. **Run it once manually** as the scheduled task would, and read the run report before leaving it on its own.

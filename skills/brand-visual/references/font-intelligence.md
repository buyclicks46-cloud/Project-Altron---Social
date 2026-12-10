# Font Intelligence — Typography (Step 5B)

A script picks the fonts; Claude reads the result, never the tables. Source: the **Google Fonts master** `FontLibrary\font-master.json` (default `Master Assets\Font Assets` next to the `skills` folder, override with `FONT_LIBRARY`): one row per English (Latin) Google Fonts family, about 1,680, built only from Google data — the local Google Fonts repo (`METADATA.pb`, font files, licences), Google's 0-100 tag scores, and measurements of the real font files. No Canva data. The owner's readable copy is `font-master.xlsx` in the same folder (tabs: Fonts, Google feel scores, Rules).

Each family carries: category, build class, weights, personality and era from Google's tags, Google quality score, measured legibility (x-height ratio, width, stroke weight, contrast), digits and ₹ coverage, a good / OK / poor rating for 11 text jobs (poster headline, support line, price, CTA; carousel title, body paragraph, step numbers; story big words, sticker labels; reel captions, hook), what it is for pairing and what it must not be paired with. A missing input is "not rated", never a guess.

## Step 1 — The owner's choice comes first
If `01-brand/{slug}-onboarding-intake.json` has `fonts.chosen` (the owner picked one of five rendered pairings in `/brand-onboarding-ig`'s second round), lock it — do not pick again:
```
python scripts/pick_fonts.py --context {workspace}/01-brand/style-references/_brand_context.json --lock "{heading} + {body}" --fetch {workspace}/00-client-files/fonts --write
```
A printed `WARNING` (hard avoid-pairing clash) goes in the Step 7 summary; the owner's choice still stands.

## Step 2 — No choice on file: pick
Brand axes (energy, register, tone, time) come from `_brand_context.json`. Add only what the axes cannot see: from the Aesthetic DNA and the logo's type style, up to 3 feel words from `calm energetic casual premium playful formal retro modern soft bold` as `--want`. (Google has no warm/cool score; those words are ignored.) No named style, no category default.
```
python scripts/pick_fonts.py --context {workspace}/01-brand/style-references/_brand_context.json --want playful --fetch {workspace}/00-client-files/fonts --write
```
- Heading pool: any font the master rates good for a headline and not poor for a hook or slide title — clean strong sans and serif faces qualify, not only display faces. The brand's main feel word must be rated by Google. Of the five pairings, at most two have a headline-only heading; the rest are text faces that also set small copy.
- Body pool: sans or serif fonts rated good for a body paragraph at phone size and not poor for reel captions.
- Every pair is checked: a hard avoid-pairing clash (two scripts, two decorative display faces, two heavy faces, two high-contrast serifs, two slabs) is never offered; the same build class (e.g. two rounded sans) is allowed but marked `soft`.
- `--write` stores pairing 1 (or `--choice N`) in `brand_ruleset.typography`: `heading` / `body` as strings like `Fredoka (Sans Serif: untagged), Google Fonts (OFL)` (the dashboard parses that shape), `caption`, `rule`, and `picks` with the cards, the pair check, alternates, the font files and **`job_fonts`**.
- `--fetch` copies the families' font files and licence from the local Google Fonts repo into `00-client-files/fonts/` (no download).
- The master is Latin (English) only; `--script` for another script stops with a message.

## Step 3 — Per-format text jobs (`job_fonts`)
`picks.job_fonts` maps each text job to the brand font the master rates best for it, with weight and rating: e.g. `poster_headline → Fredoka 700 (good)`, `carousel_body → Nunito Sans 400 (good)`, `poster_price → Nunito Sans 700` when the heading font has no ₹ sign. The poster, carousel, story and reel skills put the job name on each text zone (`"job": "poster_headline"` in the layout file), and `render-provider/scripts/stamp_text.py` sets that zone in the mapped font and weight. For a brand whose fonts were set earlier, refresh only the map: `python scripts/pick_fonts.py --context ... --roles`.

## Step 4 — Check, then use
- If the brand already has a locked custom font (check `brand-dna.md`), skip the picker, record that font, and note it.
- Fill the Typography section (03) with heading + category, body, caption font + weight, the job map's poor or OK ratings if any, and "Google Fonts, open source; rated from the Google Fonts master".

## Rebuilding the master (source tree only)
`python scripts/build_font_master.py` (needs `fonttools`, `Pillow`, `numpy`, `openpyxl`; reads the local repo `~\.claude-video-skills-data\google-fonts`, override `GOOGLE_FONTS_REPO`). It re-uses the measurements already in `references/fonts/google-fonts-index.json`, measures new families from their local file, and stops if the built-in check on known fonts (Inter, Nunito, Lora, Oswald, Modak, Playfair, Caveat, DynaPuff, Fredoka) fails. `python scripts/pick_fonts.py --test` checks the picker on a playful-warm and a calm-premium brand. `render_pairings.py` draws the pairings for the owner.

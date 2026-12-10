# Reel layers: the 12-layer master list, 5 active (REVISED 2026-11-05, per the owner)

The master list stays at **12 layers**. The reel is carried by sound and motion graphics, so only **5 are active ("Now")**; the rest wait ("Later"). The same split names the two folders in the library (`EditAssetLibrary\00-inbox\Edit presets ... (sorted v2)\1 Usable on this PC\Now` and `\Later`).

| # | Layer (master list) | Status | Source | Notes |
|---|---|---|---|---|
| 1 | **Base** | **Now** | Render pipeline (`/reel-render`, `/produce`) or the client's footage | not an asset library |
| 2 | Grade (a LUT file) | By mode (off for now) | edit library | render modes: never; footage modes: yes in `layers-by-mode.json`, switched off until the owner's tests |
| 3 | Transition (clip between scenes) | By mode (off for now) | edit library | render modes: never; footage modes: yes in `layers-by-mode.json`, switched off until the owner's tests |
| 4 | Overlay (light leak, dust, film burn) | By mode (off for now) | edit library | render modes: never; footage modes: yes in `layers-by-mode.json`, switched off until the owner's tests |
| 5 | VFX | By mode (off for now) | edit library | render modes: never; footage modes: yes in `layers-by-mode.json`, switched off until the owner's tests |
| 6 | **Motion graphics** | **Now** (active layer "Brand graphics") | **Generated from brand guidelines** (`brand_graphics.py` static cards; Hyperframes for animated) | brand-styled shapes, bars, UI; palette and UI rules from `_brand_context.json`; fonts per the Google Fonts rule below. Pinterest is reference only |
| 7 | **Captions** | **Now** | **Generated**: the English script lines, timed to the Tamil voice by `script_to_srt.py` (ffmpeg silence detection), rendered by compose captions or Hyperframes | fonts per the Google Fonts rule below. `premium_captions.py` is NOT used (user decision 2026-11-05) |
| 8 | **Brand lock** | **Now** (merged into "Brand graphics" with 6) | the client's real logo file, never redrawn; CTA bar generated | logo / CTA bar |
| 9 | **Voice** | **Now** | Client recording, or ElevenLabs / Sarvam | uploaded manually |
| 10 | Music | By source (owner, 2026-11-23) | **Only** music beds taken from competitor/reference reels (`EditAssetLibrary\shared\music\competitor\<brand>\`, voice removed with Demucs), music we build ourselves, or tracks the owner uploads; **Since 2026-12-03 (owner): first choice is the brand's own music set, from reel links the owner pastes for their music (`scripts/reel_music.py`, used as it is, only quieter); a picked Instagram song is fetched by name (`fetch_song.py`) and goes inside the file; then Meta Sound Collection** (free on Instagram and Facebook for business accounts, instrumentals, filed per music job). Which song for which post: `references/music-map.json` + `scripts/music_map.py pick`. Other downloaded stock packs are still not used | script music notes (lifts, resolves) guide which track to pick |
| 11 | **SFX** | **Now** | **Edit library**, picked per brand (`{slug}-sfx-library.json`), placed per scene from the script's Sound / Transition Notes (`sound_cues.py` -> `cues_to_events.py` -> `/brand-sound-effect`) | hit, whoosh, chime at the right moment |

**The 5 active layers:** Base, Brand graphics (6 + 8), Captions, Voice, SFX (11). Layer 12 Ambience was removed 2026-11-23 (owner): no room tone or background bed in any reel.

## Library folder (`layers.py` holds the rules)
One sorted folder with three folders: `1 Usable on this PC`, `2 Not usable (needs Adobe)`, `3 Processable`. Only **Usable** is sorted further: `Now` or `Later`, then one folder per layer of the 11 above (`11 SFX`, `6 Motion graphics`, `7 Captions (fonts)`, `3 Transition` ...; `0 Other (check)` for tutorials and unknown files). Not usable and Processable keep their original sub-paths.
- **Now** = layers 1, 6, 7, 8, 9, 11 (Base, Motion graphics, Captions, Brand lock, Voice, SFX).
- **Later** = layers 2, 3, 4, 5, 10 and 0 (Grade, Transition, Overlay, VFX, Music, other).
To bring a layer back: add it to the `NOW` set in `layers.py`, run `sort_by_layer.py --apply`, and restore it in `/pro-edit`'s layer table.

**Google Fonts rule (user decision 2026-11-05).** Every font on a reel (captions and brand graphics) is a **Google Font**, and the heading / body / caption pairing comes from Font Intelligence: `/brand-visual`'s picker (`pick_fonts.py` over `references/fonts/google-fonts-index.json`), stored in `_brand_context.json → brand_ruleset.typography.picks` with the real font files. Never a system font (Arial, Segoe), a font from a downloaded pack (the 252 fonts in the library's `6 Captions (fonts)` folder are such a pack: reference only), or a client font that is not on Google Fonts. If a brand has no pick yet, run `/brand-visual`'s picker; do not choose a font by hand.

**Layers by reel mode (owner, 2026-11-23):** Grade (LUT), Transition clip, Overlay and VFX (layers 2-5) are never used in the render modes (`brand-video-render`, `talking-head-render`) and are allowed in the footage modes (`brand-video-footage`, `talking-head-footage`) by `references/layers-by-mode.json`, which also holds how much of each (`settings`, draft numbers). They stay **switched off in every mode** (`group_b_live: false`, as since 2026-11-05) until the owner's four-mode tests; then that one flag turns them on. `scripts/layers_by_mode.py <mode>` prints the yes/no list; `/brand-edit` `finish.py compose` refuses a LUT or overlay the mode does not allow. Until then, do not pick assets for them. Music stays Instagram's, added when posting. The library rows for LUTs / transition clips / overlays stay in `edit_assets.db` untouched.

Origin tags: `offline` = already downloaded on disk, `drive` = catalogued/downloaded from Google Drive on demand.

**Inbox clean-up (owner, 2026-11-23):** 861 inbox files moved to `EditAssetLibrary\_to_delete\inbox-2026-11-23\` (recoverable; undo list `_system\logs\inbox_bin_undo_2026-11-23-1315.csv`): exact copies, unusable clips, all non-Google and spare Google font files (fonts come only from the local Google Fonts repo), stock music, text presets and paper stills. Kept in the inbox for import: 33 LUTs, 20 usable leak/light clips, 1 reel-harvest sound, the intake records.

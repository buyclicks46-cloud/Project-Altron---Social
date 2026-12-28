# Logo Analysis & Palette Building

## LOGO ANALYSIS

Read the logo from `00-client-files/logo/` using the Read tool.

### 2A — Color Extraction

Identify every distinct color in the logo. For each:
- **Descriptive name** (e.g., "neon green", "deep navy", "warm coral") — never just "blue" or "red"
- **Approximate hex value**
- **Where it appears** (which letter, mark, background, outline, fill, shadow)

Count distinct colors. Slots the logo does not give are filled by the palette the owner picks (`scripts/harmony.py`).

### 2B — Logo Spec

| Element | What to capture |
|---|---|
| **Colors** | Per-element color breakdown — which letters/words/marks are which color. Include backgrounds and negative space. |
| **Typography** | Font style (serif/sans/script/display), weight (light/regular/bold/black), distinctive features (rounded corners, sharp terminals, etc.). If purely symbolic: "No typography — icon/symbol only." |
| **Decorative elements** | Swooshes, arcs, shapes, underlines, badges, outlines, shadow layers, gradients, frames, circles, shields — anything beyond the core letterform or symbol. |
| **Arrangement** | Relative layout and proportions — what dominates, what's secondary, spatial relationships. |
| **Aspect ratio** | Landscape / square / portrait / circular badge / horizontal wordmark / stacked / icon-only. |
| **Visual weight** | Light / medium / heavy — how much of the canvas the logo fills, contrast level, readability at small sizes. |

### 2C — Logo Variations to Define

| Variation | Description |
|---|---|
| **Primary (Horizontal)** | Full logo — icon + wordmark side by side |
| **Stacked** | Icon above wordmark |
| **Icon Only** | Symbol/mark without wordmark |
| **White on Black (Reversed)** | For dark backgrounds |
| **App Icon / Favicon** | Square crop, icon only, suitable for 32×32px |

### 2D — Brand Temperature

- **Warm** (reds, oranges, yellows, warm browns)
- **Cool** (blues, greens, teals, purples)
- **Neutral** (grays, blacks, whites — no strong temperature bias)
- **Mixed** (warm and cool — note which dominates)

---

## PALETTE BUILDING

A palette has 3 to 6 real colours. All 6 slots are always written: logo colours fill their slots by the mapping below (measured, kept exactly), the picked palette fills the rest, and a slot without a colour of its own holds a step of a real one.

### Direct Mapping (3+ logo colors)

| Slot | Assignment rule |
|---|---|
| **Primary** | Most prominent/vibrant brand color |
| **Tint** | Lighter variant of primary (if in logo), OR lighten primary 50–65% |
| **Shade** | Darker variant (if in logo), OR darken primary 60–75% |
| **Complement** | Contrasting logo color (if present), OR hue-rotate primary 150–180° at 40–60% saturation |
| **Temperature Neutral** | Neutral in logo biased toward brand temperature. If none: warm → cream/sand/ochre, cool → slate/silver/ash |
| **Deep Foundation** | Darkest logo color. If none: near-black tinted toward brand temperature |

### Customer brief: `01-brand/style-references/_palette_brief.json`

Write it before running `../scripts/harmony.py options`. Source: Brand DNA (ICP, buyer behaviour), the channel audit, the intake. Never a fixed category table.

```json
{
  "moods":    [{"mood": "Welcoming", "why": "families come for an easy breakfast close to home"}],
  "familiar": [{"name": "Banana Leaf", "hex": "#5E9A3A", "thing": "the leaf the food is served on"}],
  "dark":     [{"name": "Roasted Coffee", "hex": "#3B2417", "thing": "roasted coffee beans"}],
  "light":    [{"name": "Coconut White", "hex": "#FBF6EA", "thing": "fresh coconut chutney"}],
  "avoid":    [{"hue": "blue", "why": "no food in this kitchen is blue"}],
  "jobs":     ["Today's special", "Price", "Order bar"]
}
```

| Key | Rule |
|---|---|
| `moods` | 5 to 8 of the 22 workbook moods, best fit for the customer first, each with a reason about this customer. Prefer 7: it gives the script room for 5 different palettes |
| `familiar` | 2 to 4 real things the customer already connects with this business (material, place, food, uniform, tool), with that thing's real colour. Spread them over different colour families |
| `dark`, `light` | 1 to 3 real things each, for the dark and light base. Optional |
| `avoid` | Colour families that would put this customer off, with the reason. Keep it short: every entry removes possible twists. Hue names: red, red-orange, orange, amber, yellow, lime, green, teal, blue, indigo, violet, magenta |
| `jobs` | 0 to 3 jobs that really need a colour of their own, most important first. No job = no extra colour. Use words the customer would see on a post |

### How the palettes are made (any slot not measured from the logo)

Done by `../scripts/harmony.py` (SKILL.md Step 3), not by hand. The script:
- takes the hues from the owner's workbook: ten schemes on the painter's colour wheel from the logo's main colour, plus the mood's key colour. A black, grey or white logo has no hue, so the first `familiar` colour is the starting point and the logo colour still leads;
- turns a hue near a `familiar` thing into that thing's own colour; any other hue is the twist, clearly away from the logo and every familiar colour. One twist per palette at most;
- the mood sets how light and how bright the added colours sit;
- adds a 4th, 5th or 6th colour only for a job in the brief: accent (Complement slot) first, then a light one (Tint slot), then a deep one (Shade slot);
- drops a palette that fails: dark/light text 7:1, brand colour 3:1, every extra colour readable and different from the brand colour, no two slots nearly the same;
- shows 5 that are clearly different, each with its own mood. The owner picks; nothing is applied before that.

### Use Zone Assignment

Written by `../scripts/colour_choice.py apply`; shown here for reference only.

| Slot | A Brand world | B Photo kept true | C Painted |
|---|---|---|---|
| Primary | Subject rim lighting, typography, overlays | Headline band, call-to-action shape | Main shapes of the drawing, headline |
| Tint | Highlight zones, secondary glow elements | Rings, chips and label shapes | Light areas of the drawing |
| Shade | Background neutral wash, deep shadow zones | Footer bar, shadows of primary shapes | Shadows in the drawing |
| Complement | Atmospheric accent, secondary lighting | Accent shape, labels, highlight word | Accent shapes, highlight word |
| Temperature Neutral | Environment mid-tones, negative space fills | Paper ground, text on dark fills | Paper and highlights |
| Deep Foundation | Canvas background base, environmental shadow depth | Rule lines, text on light fills | Outlines and darkest areas |

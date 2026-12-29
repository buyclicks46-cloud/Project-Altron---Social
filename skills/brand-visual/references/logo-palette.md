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

Every palette has six seats: main, second, third, soft surface, light base, dark base (SKILL.md Step 3 has the table of seats and slots).

### Marking the logo's colours

| In the logo | Slot to write it in, with source `measured from logo` |
|---|---|
| Main colour (most prominent or vibrant) | `primary` |
| Second colour, or a grey | `complement` |
| Third colour | `shade` |
| Its own white or cream | `temperature_neutral` |
| Its own black or near-black | `deep_foundation` |

Do not mark a colour the logo does not have. Never list one colour twice.

### Customer brief: `01-brand/style-references/_palette_brief.json`

Write it before running `../scripts/harmony.py options`. Source: Brand DNA (ICP, buyer behaviour), the channel audit, the intake. Never a fixed category table.

```json
{
  "familiar": [
    {"name": "Banana Leaf", "hex": "#5E9A3A", "thing": "the leaf the food is served on"},
    {"name": "Tumbler Brass", "hex": "#C99A4B", "thing": "the brass filter-coffee tumbler"},
    {"name": "Small Onion", "hex": "#8A3B66", "thing": "small onions in the sambar"}
  ],
  "dark":  [{"name": "Roasted Coffee", "hex": "#3B2417", "thing": "roasted coffee beans"}],
  "light": [{"name": "Coconut White", "hex": "#FBF6EA", "thing": "fresh coconut chutney"}],
  "avoid": [{"hue": "blue", "why": "no food in this kitchen is blue"}]
}
```

| Key | Rule |
|---|---|
| `familiar` | At least 3, better 5 to 6 real things the customer already connects with this business (material, place, food, uniform, tool), with that thing's real colour. Spread them over different colour families: a thing is used only when a scheme needs a colour near it. For a logo with no colour, put the best main colour first |
| `dark`, `light` | Optional, one real thing each: it gives the dark and light base its warmth and its name |
| `avoid` | Colour families that would put this customer off, with the reason. Keep it short: every entry can remove a palette. Hue names: red, red-orange, orange, amber, yellow, lime, green, teal, blue, indigo, violet, magenta |

### How the palettes are made

Done by `../scripts/harmony.py`, not by hand:
- the schemes sit on the painter's colour wheel (red opposite green, blue opposite orange), counted from the main colour. With two logo colours, a scheme that already holds both is preferred; with three, the scheme sets the soft surface and which logo colour leads;
- the brand personality (4 scores from Step 1F) ranks the schemes: lively brands get opposites and triads first, calm or premium ones get neutral and one-colour schemes first. A scheme that uses real things from the brief moves up;
- the shade of an added colour: a real thing from the brief first, then a designer-made shade, then the wheel;
- supporting colours are kept about equally strong, so none shouts while another is dull. Clash is the exception;
- a palette is dropped when text does not read (light on dark 7:1, any colour 4.5:1) or two colours look nearly the same.

### Use Zone Assignment

Written by `../scripts/colour_choice.py apply`; shown here for reference only. Under `six_seats` the tint row is a soft surface and the shade row a small accent; the script writes those words itself.

| Slot | A Brand world | B Photo kept true | C Painted |
|---|---|---|---|
| Primary | Subject rim lighting, typography, overlays | Headline band, call-to-action shape | Main shapes of the drawing, headline |
| Tint | Highlight zones, secondary glow elements | Rings, chips and label shapes | Light areas of the drawing |
| Shade | Background neutral wash, deep shadow zones | Footer bar, shadows of primary shapes | Shadows in the drawing |
| Complement | Atmospheric accent, secondary lighting | Accent shape, labels, highlight word | Accent shapes, highlight word |
| Temperature Neutral | Environment mid-tones, negative space fills | Paper ground, text on dark fills | Paper and highlights |
| Deep Foundation | Canvas background base, environmental shadow depth | Rule lines, text on light fills | Outlines and darkest areas |

# Shot recipes

Write prompts in this order; it is the order that keeps a picture under control: **subject** (the mark), **where** it stands, **orientation** (angle, distance, where in the frame), **light and camera** (lens, light direction, texture), **rules** (what stays empty). Two to five sentences. Good description beats a list of bans.

The marks add the "keep the product exactly" paragraph and the sheet's `always_say` by themselves: never write them by hand, and never retype the label words in a prompt.

Model: an editing model that follows instructions and takes several reference images. Pure style models redraw the label. The brand's choice is in `_system/providers.json` → `image_to_image`; when a label keeps coming back wrong, try the next editing model on the same prompt before rewriting the prompt.

## Master

Route A, phone photo (`aspect` 3:4):

```json
{"kind": "product", "stem": "product_P01_master", "aspect": "3:4", "append_brand": false,
 "items": [{"id": "P01", "images": [{"name": "master", "op": "t2i",
   "prompt": "{product:P01} alone on a seamless light grey studio background. Straight front view at product height, centred, the whole product visible with space around it. Large soft light from the upper left, gentle shadow on the ground, 85 mm lens, everything sharp, natural surface texture. Nothing else in the frame."}]}]}
```

Background: light for dark products, mid grey for white or clear ones. Glass, chrome and gold need something to reflect: add "a white card reflected along the left edge".

Route B, label file + plain pack: two images in one item, no mark, because the product does not exist as a photo yet. Crop the label file to the part that is visible from the front before using it.

```json
"images": [
 {"name": "blank", "op": "i2i", "refs": ["{plain pack photo}"], "prompt": "The same {pack} with nothing printed on it, {studio sentence as above}."},
 {"name": "master", "op": "i2i", "refs": ["@P01/blank", "{label crop}"], "prompt": "Put the label from image 2 on the {pack} in image 1. The label is copied exactly as it is: same words, lettering, colours and layout. It covers {how much}, leaves {margin} above and below, follows the curve of the surface, and its finish is {matte or glossy} on a {finish} pack. Nothing else in image 1 changes."}]
```

Then `source` = the label crop, and the size and finish are confirmed by the owner.

## Library pictures

Same spec, one item per picture, one spec per shape.

| Kind | Prompt skeleton |
|---|---|
| `clean` | `{product:P01} on {brand background colour}, centred low, the top third empty. Soft light from the {side}, short shadow.` |
| `styled` | `refs: ["{layer image}"]` + `{product:P01} standing on {surface}. The light, surface and colours follow image 1; none of its objects appear. {side} third empty.` |
| `floating` | `{product:P01} floating, tilted a little, {3 to 5 real ingredients or parts} around it at different distances, the far ones out of focus. {brand colour} background, hard light from the upper right.` |
| `scene` | `{product:P01} on {the real place the customer uses it}, seen from {sitting, standing} eye height, {time of day} light from the window, a few everyday things around it, slightly out of focus.` |
| `detail` | `A close-up of {product:P01}: {lid, texture, edge}, 100 mm macro lens, light across the surface to show the texture.` Only what the photos show; a side nobody photographed is invented |

To borrow the idea of a picture the owner likes: describe that scene in words without its product, then use those words as the scene. Do not hand the picture over when its own product is in it: the two products mix.

**Hand or person, two steps:**

```json
"images": [
 {"name": "scene", "op": "t2i", "prompt": "{person and place as on a normal phone photo}, holding {stand_in}. {angle, light, time of day}. Real skin, real room, nothing posed."},
 {"name": "shot", "op": "i2i", "refs": ["@P01-S05/scene"], "prompt": "Replace the {stand_in} in image 1 with {product:P01}, same size, same angle, held the same way, fingers in front where they are now. The light, the grain and the sharpness follow image 1. Everything else in image 1 stays."}]
```

People: the customer from the brand's own ICP, in their real surroundings. An AI-made person is still AI-made: follow the platform's AI label rule when the post is published.

**Repair one thing:** `{"op": "i2i", "refs": ["{picture}", "{real photo}"], "prompt": "In image 1 change only {the wrong thing}: it looks like it does in image 2. Everything else stays exactly the same."}` Product problems use the real photo; a garbled shirt or book cover can simply be made plain.

Tricky shapes (handles, straps, clear bottles, sets): add the side or back photo as a second reference, or shoot one picture with 3 angles side by side first and approve that.

## Reel and story clips (our own rules, not from the lesson, not yet proven live)

A video model redraws every frame, and a label is the first thing it loses. So let the camera and the light do the work.

| Job | Start frame | Motion | End frame |
|---|---|---|---|
| Hook, first second | `detail` or `clean` | fast push in that settles, light sweeps across | `{hold}` |
| Show the product | `clean` or `styled` | slow push in, or a slow slide sideways of a few centimetres | `{hold}` |
| Ingredient or feature | `floating` | the parts drift slowly, the product stays still | `{hold}` |
| In use | `hand` or `scene` | the hand moves a little, steam, water, curtain, people behind | `{hold}` |
| Offer, end card | `clean` | nearly still, light breathes; words are set in the edit | `{hold}` |

- 2 to 4 seconds per clip; cut sooner rather than let it drift.
- Never: the product turning round, the camera going behind it, opening it, pouring from it or a label passing through a liquid, unless the owner filmed it. Those need real footage: ask for a phone clip.
- An end frame only when the product is small, blurred or not in the picture.
- Look at the first, middle and last frame of every clip next to the master before it goes into the edit. A label that changed = the clip is out: shorten it to the good part, or use the still with a slow zoom in the edit.

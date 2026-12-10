# Scene spec

A scene is one JS file in `assets/scenes/` exporting `spec` (the room and its objects), `people`, and `palette` (defaults only: `build_dashboard.py` overwrites the colours from the client brand). Units are metres. The page expects a fixed set of object ids, so a new scene changes the look, not the ids.

## Object ids the page reads (do not rename)

| id | Stands for | Data it shows |
|---|---|---|
| `counter` | Approval gate | items waiting for the owner; approval modes; last run. Has `count` parts (`inbox`) |
| `desk-reel` `desk-carousel` `desk-poster` `desk-story` | one production desk per format | stages done (prompt, render, edit, final). Status light + seated person |
| `gauge` | Job caps | tanks with `gauge` parts keyed `t2i`, `i2i`, `i2v` |
| `map` | Content plan | planned posts and dates (wall board) |
| `rack` | Brand library | brand files in place |
| `plane` | Publishing | publishing mode. Moves on `orbit: [cx, cz, radius, height]` |
| `globe` | Results | Instagram results (usually "no data") |
| `sofa` | Reviews | review count |

Ids starting with `_` are decoration and are not clickable.

## spec

```js
export const spec = {
  room: { w: 10, d: 8, h: 3.3 },        // floor x -w/2..w/2, z -d/2..d/2; walls on the west (x) and north (-z) sides
  palette,                               // keys below; overwritten by the brand
  lights: [{ pos: [x, y, z], max: 24, color: '#ffd9a0' }],   // warm point lights that fade in at night
  modelColors: { wood: 'white', metal: 'ink', carpet: 'coral', ... },   // Kenney material name -> palette key or #hex
  objects: [ { id, pos: [x, z], rot, label, labelY, orbit?, parts: [...] } ],
};
```

Palette keys: `primary ink accent coral maroon sky wall wall2 floor wood white screen glow green pot metal metalDark`. Parts reference a key (`c: 'primary'`) or a literal hex.

## parts

| t | Shape | s (size) | Notes |
|---|---|---|---|
| `b` | box | `[w, h, d]` | |
| `c` | cylinder | `[radius, height]` | |
| `s` | sphere | `[radius]` | |
| `k` | cone | `[radius, height]` | |
| `m` | Kenney GLB | none, use `k` (scale, 2 gives real metres) | `model` name from `assets/engine/models.js`; `colors: { materialName: paletteKey }` overrides `modelColors`. Centred on x/z, base on the floor |
| `p` | flat image | `[w, h]` | `tex: 'logo'` puts the client's real logo file on a plane. Unlit so the brand colour stays true |

Common: `p: [x, y, z]` position inside the object, `r: [rx, ry, rz]` rotation, `c` colour, `emit` + `ei` glow, `rough`.

Data-driven parts:
- `gauge: 't2i'` on a box: scale.y follows `world.setGauge('t2i', used/max, over)`. The box is anchored at its base.
- `count: { key: 'inbox', idx: i }`: visible only while `idx < n` from `world.setCount('inbox', n)`. Use for stacks (folders on the counter).
- `status: true` on a sphere: the desk status light (`world.setStatus(id, 'free'|'busy'|'away')`).

## people

```js
export const people = [
  { kind: 'seated', desk: 'desk-reel', pick: 'desk-reel', at: [x, z], yaw: Math.PI, seatTop: 0.54, phase: 0, look: { skin: 1, top: 'primary', hairStyle: 'long', lanyard: 'accent' } },
  { kind: 'stand', pick: 'counter', at: [x, z], yaw: 0, look: {...} },
  { kind: 'sofa',  pick: 'sofa',    at: [x, z], yaw: 0, seatTop: 0.5, look: {...} },
  { kind: 'queue', pick: 'counter', slots: [[x,z],[x,z]], entry: [x, z], looks: [{...}, {...}, {...}] },   // customers rotate; scale in/out at the floor edge
];
```
`yaw 0` faces +z (toward the camera side), `Math.PI` faces the back wall. A seated person is busy (typing) when the desk status is `busy`. `pick` is the object id a click on the person opens. `look`: `skin 0-3`, `hair 0-1`, `top`/`bottom` palette keys, `hairStyle short|long|bun|buzz`, `glasses`, `lanyard`, `sleeve`.

The client B example has no queue (no real data behind customers). Add one only if a real number backs it.

## Adding a scene

1. Copy `travel-agency.js`, change decor and labels, keep the ids.
2. Register it in `assets/scenes/scenes.json` with keywords for the business types it serves.
3. Build for a real client and read the zoomed screenshots (`desktop-select.png`): check chairs and seated people, nothing floating, labels not overlapping.
4. Only CC0 / MIT assets (see `credits.md`).

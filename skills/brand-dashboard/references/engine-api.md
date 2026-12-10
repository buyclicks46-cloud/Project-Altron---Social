# Engine API (assets/engine/world.js)

`build_dashboard.py` bundles the engine and exposes `window.createWorld(hostElement, onSelect, assets)`. The page script (`assets/page/page.js`) is the only caller.

```js
const world = window.createWorld(document.getElementById('world'), (id, tag) => {...}, { logo: dataUri });
```

`onSelect(id)` fires on a click, a chip, or the fly-through. `onSelect(null, 'fly-end')` fires when the fly-through finishes.

| Call | Does |
|---|---|
| `select(id, focus = true)` | selects an object: glow, ring and pin, camera eases to it (`focus: false` skips the camera move) |
| `setStatus(id, 'free' \| 'busy' \| 'away')` | desk light colour; a `busy` desk's person types |
| `setGauge(key, ratio, over)` | gauge bar height 0..1; `over` = true colours it with the primary colour (cap reached) |
| `setCount(key, n)` | shows the first n stacked props |
| `pulse(id)` | brief flash on the status light |
| `ripple(id)` | expanding ring on the floor under an object |
| `setNight(bool)` | smooth day/night: lights, moon, glowing monitors, warm lamps |
| `flyThrough()` / `stopFly()` | guided tour through the main objects, then back home |
| `home()` | resets orbit, zoom and pan |
| `setSpeed(n)` | animation speed 1, 4, 16 (people and plane; not the data) |
| `time()` | simulated seconds |

Input: drag turns (limited to about 50 degrees each way, with inertia), wheel or pinch zooms, right-drag or shift-drag pans, click selects. Reduced-motion users get no inertia-driven animation and static people.

Rendering: orthographic camera, soft shadows, no tone mapping, flat matte materials (roughness 1) so the brand colours stay true. The room is shifted left on screens 900 px and wider to leave space for the floating record card.

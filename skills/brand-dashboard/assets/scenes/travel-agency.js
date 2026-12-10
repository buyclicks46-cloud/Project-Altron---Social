// Travel agency office (scene id: travel-agency). Units are metres. The palette below is only the default: build_dashboard.py overwrites it from the client brand (see references/brand-mapping.md).
// Parts are primitives (t: b box, c cylinder, s sphere, k cone, m Kenney GLB, p flat image) plus data-driven ones: gauge (bar height) and count (stacked props). See references/scene-spec.md.
export const palette = {
  primary: '#CD131A', ink: '#0F3B44', accent: '#FDC705', coral: '#E8564B', maroon: '#8C0E13', sky: '#1d5a66',
  wall: '#14505b', wall2: '#0F3B44', floor: '#EAD7B3', wood: '#C9A36C', white: '#F6EBD9',
  screen: '#0F3B44', metalDark: '#15262b', glow: '#FFE9A8', green: '#2f6f62', pot: '#E8564B', metal: '#b9a98c',
};

const desk = (id, x, label) => ({
  id, pos: [x, -2.55], rot: 0, label, labelY: 1.7,
  parts: [
    { t: 'm', model: 'desk', k: 2, p: [0, 0, 0] },
    { t: 'm', model: 'computerScreen', k: 1.5, p: [0, 0.76, -0.22] },
    { t: 'm', model: 'computerKeyboard', k: 1.5, p: [0, 0.76, 0.12] },
    { t: 's', s: [0.07], p: [0.62, 0.83, 0.3], c: '#46d39a', emit: '#46d39a', ei: 0.8, status: true },
    { t: 'm', model: 'chairDesk', k: 2, p: [0, 0, 1.05], colors: { carpet: 'primary' } },
  ],
});

export const spec = {
  room: { w: 10, d: 8, h: 3.3 },
  palette,
  // Kenney material names -> client B palette
  lights: [{ pos: [-3.5, 2.4, 0.4], max: 24, color: '#ffd9a0' }, { pos: [3.3, 2.8, 2.0], max: 24, color: '#ffd9a0' }, { pos: [0.4, 2.8, -1.4], max: 18, color: '#ffe3b8' }],
  modelColors: { wood: 'white', woodDark: 'wood', metal: 'ink', metalMedium: '#2d5560', metalDark: '#15262b', carpet: 'coral', carpetDarker: 'maroon', carpetWhite: 'white', plant: 'green', lamp: 'glow', glass: 'sky' },
  objects: [
    { id: '_rug', pos: [0.4, 0.6], parts: [
      { t: 'b', s: [4.6, 0.03, 3.2], p: [0, 0.015, 0], c: 'primary' },
      { t: 'b', s: [4.2, 0.035, 2.8], p: [0, 0.02, 0], c: 'accent' },
      { t: 'b', s: [3.9, 0.04, 2.5], p: [0, 0.025, 0], c: 'primary' },
    ] },
    desk('desk-reel', -3.6, 'Reel'), desk('desk-carousel', -1.2, 'Carousel'), desk('desk-poster', 1.2, 'Poster'), desk('desk-story', 3.6, 'Story'),

    { id: 'counter', pos: [3.3, 2.1], rot: 0, label: 'Approval gate', labelY: 1.9, parts: [
      { t: 'b', s: [3.2, 1.0, 0.8], p: [0, 0.5, 0], c: 'primary' },
      { t: 'b', s: [3.4, 0.08, 1.0], p: [0, 1.04, 0.02], c: 'accent' },
      { t: 'b', s: [0.5, 0.34, 0.04], p: [-0.8, 1.26, -0.1], c: 'screen', emit: 'glow', ei: 0.5 },
      { t: 'b', s: [0.2, 0.28, 0.12], p: [0.9, 1.22, 0.05], c: 'maroon' },
      { t: 'b', s: [2.2, 0.04, 0.02], p: [0, 0.78, 0.41], c: 'accent' },
      // one folder per item waiting for the owner (shown by setCount('inbox', n))
      ...Array.from({ length: 8 }, (_, i) => ({ t: 'b', s: [0.5, 0.05, 0.36], p: [0.15, 1.11 + 0.055 * i, -0.05], c: i % 2 ? 'white' : 'accent', count: { key: 'inbox', idx: i } })),
    ] },

    { id: 'globe', pos: [-4.55, -3.55], label: 'Results', labelY: 2.4, parts: [
      { t: 'c', s: [0.32, 0.06], p: [0, 0.03, 0], c: 'ink' },
      { t: 'c', s: [0.04, 1.0], p: [0, 0.55, 0], c: 'metal' },
      { t: 's', s: [0.52], p: [0, 1.4, 0], c: 'sky', rough: 0.4 },
      { t: 's', s: [0.215], p: [0.32, 1.55, 0.28], c: 'accent' },
      { t: 's', s: [0.19], p: [-0.28, 1.25, 0.34], c: 'accent' },
      { t: 's', s: [0.17], p: [0.05, 1.7, -0.38], c: 'accent' },
    ] },
    { id: 'plane', pos: [0, 0], orbit: [-4.55, -3.55, 1.05, 2.45], label: 'Publishing', labelY: 0.5, parts: [
      { t: 'c', s: [0.07, 0.5], p: [0, 0, 0], r: [0, 0, Math.PI / 2], c: 'white' },
      { t: 'k', s: [0.07, 0.14], p: [0.31, 0, 0], r: [0, 0, -Math.PI / 2], c: 'white' },
      { t: 'b', s: [0.14, 0.015, 0.46], p: [0.02, 0, 0], c: 'accent' },
      { t: 'b', s: [0.07, 0.1, 0.012], p: [-0.24, 0.07, 0], c: 'coral' },
    ] },

    { id: 'map', pos: [-4.97, 0.5], rot: Math.PI / 2, label: 'Content plan', labelY: 2.6, parts: [
      { t: 'b', s: [3.2, 1.9, 0.06], p: [0, 1.95, 0], c: 'ink' },
      { t: 'b', s: [3.0, 1.7, 0.04], p: [0, 1.95, 0.03], c: 'sky' },
      { t: 'b', s: [0.9, 0.7, 0.05], p: [-0.7, 2.1, 0.05], c: 'white' },
      { t: 'b', s: [0.7, 0.9, 0.05], p: [0.3, 1.75, 0.05], c: 'white' },
      { t: 'b', s: [0.8, 0.5, 0.05], p: [1.0, 2.2, 0.05], c: 'white' },
      { t: 's', s: [0.07], p: [-0.8, 2.2, 0.1], c: 'coral', emit: 'coral', ei: 0.6 },
      { t: 's', s: [0.07], p: [0.3, 1.9, 0.1], c: 'accent', emit: 'accent', ei: 0.6 },
      { t: 's', s: [0.07], p: [1.1, 2.25, 0.1], c: 'coral', emit: 'coral', ei: 0.6 },
    ] },

    { id: 'rack', pos: [-4.55, 2.2], rot: Math.PI / 2, label: 'Brand library', labelY: 2.0, parts: [
      { t: 'm', model: 'bookcaseOpen', k: 2.2, p: [0, 0, 0] },
      { t: 'b', s: [0.7, 0.3, 0.05], p: [0, 1.5, 0.05], c: 'coral' },
      { t: 'b', s: [0.7, 0.3, 0.05], p: [0, 1.1, 0.05], c: 'accent' },
      { t: 'b', s: [0.7, 0.3, 0.05], p: [0, 0.7, 0.05], c: 'primary' },
    ] },

    { id: 'sofa', pos: [-1.9, 1.2], rot: 0, label: 'Reviews', labelY: 1.5, parts: [
      { t: 'm', model: 'loungeSofa', k: 2.4, p: [0, 0, 0] },
      { t: 'm', model: 'tableCoffee', k: 1.8, p: [0, 0, 1.45] },
    ] },
    // job-cap gauge tower: three tanks, each fill bar is scaled by jobs used / limit (setGauge)
    { id: 'gauge', pos: [4.1, 0.4], label: 'Job caps', labelY: 2.0, parts: [
      { t: 'b', s: [1.5, 0.1, 0.6], p: [0, 0.05, 0], c: 'ink' },
      ...[[-0.5, 't2i'], [0, 'i2i'], [0.5, 'i2v']].flatMap(([x, k]) => [
        { t: 'b', s: [0.22, 1.5, 0.22], p: [x, 0.85, 0], c: 'metalDark' },
        { t: 'b', s: [0.27, 1.5, 0.27], p: [x, 0.1, 0], c: 'accent', gauge: k },
        { t: 'b', s: [0.34, 0.05, 0.34], p: [x, 1.62, 0], c: 'white' },
      ]),
    ] },
    { id: '_lamp', pos: [-3.5, 0.2], parts: [{ t: 'm', model: 'lampRoundFloor', k: 2.2, p: [0, 0, 0] }] },

    ...[[4.7, -3.7], [-4.5, 3.4]].map((p, i) => ({ id: '_plant' + i, pos: p, parts: [
      { t: 'm', model: 'pottedPlant', k: 3, p: [0, 0, 0], colors: { wood: 'pot', woodDark: 'maroon' } },
    ] })),

    ...[['primary', 'accent', -2.9], ['coral', 'white', 3.3]].map(([bg, disc, x], i) => ({ id: '_poster' + i, pos: [x, -3.97], parts: [
      { t: 'b', s: [1.0, 1.3, 0.04], p: [0, 2.15, 0], c: 'maroon' },
      { t: 'b', s: [0.88, 1.18, 0.05], p: [0, 2.15, 0.01], c: bg },
      { t: 'c', s: [0.26, 0.04], p: [0.0, 2.32, 0.04], r: [Math.PI / 2, 0, 0], c: disc },
      { t: 'b', s: [0.7, 0.07, 0.03], p: [0, 1.78, 0.04], c: 'white' },
    ] })),
    { id: '_logo', pos: [0.0, -3.97], parts: [
      { t: 'b', s: [1.7, 1.28, 0.04], p: [0, 2.2, 0], c: 'accent' },
      { t: 'p', s: [1.5, 1.105], p: [0, 2.2, 0.03], tex: 'logo' },
    ] },
  ],
};

// People: positions are metres on the floor plan. yaw 0 faces +z (toward the camera side); PI faces the back wall.
export const people = [
  { kind: 'seated', desk: 'desk-reel', pick: 'desk-reel', at: [-3.6, -1.62], yaw: Math.PI, seatTop: 0.54, phase: 0.0, look: { skin: 1, top: 'primary', hairStyle: 'long', lanyard: 'accent' } },
  { kind: 'seated', desk: 'desk-carousel', pick: 'desk-carousel', at: [-1.2, -1.62], yaw: Math.PI, seatTop: 0.54, phase: 1.7, look: { skin: 0, top: 'white', hairStyle: 'short', glasses: true, lanyard: 'primary' } },
  { kind: 'seated', desk: 'desk-poster', pick: 'desk-poster', at: [1.2, -1.62], yaw: Math.PI, seatTop: 0.54, phase: 3.1, look: { skin: 2, top: 'primary', hairStyle: 'bun', lanyard: 'accent' } },
  { kind: 'seated', desk: 'desk-story', pick: 'desk-story', at: [3.6, -1.62], yaw: Math.PI, seatTop: 0.54, phase: 4.4, look: { skin: 3, top: 'accent', hairStyle: 'short', hair: 1, lanyard: 'primary' } },
  { kind: 'stand', pick: 'counter', at: [3.3, 1.25], yaw: 0, look: { skin: 3, top: 'white', hairStyle: 'bun', hair: 1, lanyard: 'accent' } },
  { kind: 'sofa', pick: 'sofa', at: [-2.3, 1.05], yaw: 0, seatTop: 0.5, look: { skin: 1, top: 'accent', hairStyle: 'short' } },
];

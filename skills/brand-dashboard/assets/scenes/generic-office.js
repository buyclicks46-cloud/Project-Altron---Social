// Generic office: the same room and the same object ids as travel-agency, without the travel decor.
// Used when the client's business type has no bespoke scene yet. The globe becomes a results screen on a stand.
import { spec as travel, people, palette } from './travel-agency.js';

const objects = travel.objects.map(o => o.id !== 'globe' ? o : {
  id: 'globe', pos: o.pos, label: 'Results', labelY: 2.2, parts: [
    { t: 'b', s: [0.7, 0.06, 0.5], p: [0, 0.03, 0], c: 'ink' },
    { t: 'b', s: [0.07, 1.1, 0.07], p: [0, 0.6, 0], c: 'metal' },
    { t: 'b', s: [1.0, 0.66, 0.06], p: [0, 1.5, 0], c: 'ink' },
    { t: 'b', s: [0.9, 0.56, 0.05], p: [0, 1.5, 0.04], c: 'screen', emit: 'glow', ei: 0.55 },
    { t: 'b', s: [0.14, 0.2, 0.03], p: [-0.26, 1.38, 0.08], c: 'accent' },
    { t: 'b', s: [0.14, 0.32, 0.03], p: [0, 1.44, 0.08], c: 'coral' },
    { t: 'b', s: [0.14, 0.44, 0.03], p: [0.26, 1.5, 0.08], c: 'primary' },
  ],
});
export const spec = { ...travel, objects };
export { people, palette };

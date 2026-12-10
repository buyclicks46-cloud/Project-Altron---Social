import type {Plan, Shake, Sfx} from './types';

/** Sound kits. 'energy' = v4 punchy kit (impact/glitch/whoosh). 'premium' = v5 smooth kit modelled
 *  on the user's SFX references: tonal ticks per word, sub drops on reveals, airy swishes,
 *  shimmer risers, chimes on UI. No glitch or bit-crush sounds. */
const KITS = {
  energy: {
    slamPre: 'swoosh', slam: 'impact', pop: 'pop', type: 'type', enter: 'swoosh', flashPre: 'riser',
    flash: 'hit', whip: 'whoosh', glitch: 'glitch', punch: 'swoosh', item: 'pop', card: 'swoosh',
    click: 'click', ding: 'ding', word: '', dissolve: 'swoosh',
  },
  premium: {
    slamPre: 'air', slam: 'softhit', pop: 'tap', type: 'typesoft', enter: 'swish', flashPre: 'shimmer',
    flash: 'sub', whip: 'air', glitch: 'swell', punch: 'air', item: 'tick', card: 'swish',
    click: 'uiclick', ding: 'chime', word: 'tick', dissolve: 'swell',
  },
} as const;

/** Derive camera shakes and sound effects from the edit's events, so every hit has a sound
 *  without hand-placing it. Explicit plan.shakes / plan.sfx are kept. */
export const deriveEvents = (plan: Plan, fps: number): {shakes: Shake[]; sfx: Sfx[]} => {
  const smooth = plan.mode === 'smooth';
  const K = KITS[plan.sfxKit ?? (smooth ? 'premium' : 'energy')];
  const shakes: Shake[] = smooth ? [] : [...(plan.shakes ?? [])];
  const sfx: Sfx[] = [];
  const add = (at: number, name: string, vol: number) => {
    if (name) sfx.push({at, name, vol});
  };

  for (const h of plan.headlines ?? []) {
    let shook = false;
    h.lines.forEach((l, i) => {
      const at = h.start + (l.delay ?? i * 0.13);
      const anim = l.anim ?? h.anim ?? (smooth ? 'rise' : 'focus');
      if (anim === 'slam') {
        add(at - 0.06, K.slamPre, 0.22);
        add(at + 5 / fps, K.slam, 0.5);
        if (!smooth && h.shake && !shook) {
          shakes.push({at: at + 6 / fps, amp: 18, dur: 0.32});
          shook = true;
        }
      } else if (anim === 'pop') {
        add(at, K.pop, 0.32);
      } else if (anim === 'type') {
        const n = Math.min(14, Array.from(l.text).length);
        for (let k = 0; k < n; k += 2) add(at + (k * 1.6) / fps, K.type, 0.16);
      } else if (anim === 'words') {
        // one soft tick per word, like the references' fast rhythmic ticks
        l.text.split(/\s+/).forEach((_, k) => add(at + k * 0.11, K.word, 0.2));
      } else if (l.style !== 'script') {
        add(at, K.enter, 0.2);
      }
    });
  }
  for (const f of plan.flashes ?? []) {
    add(f.at - 1.0, K.flashPre, 0.22);
    add(f.at, K.flash, 0.5);
  }
  for (const d of plan.dissolves ?? []) {
    add(d.at - 0.35, K.dissolve, 0.3);
    if (smooth) add(d.at + 0.02, 'sub', 0.28);
  }
  for (const w of plan.whips ?? []) add(w.at - 0.2, K.whip, 0.45);
  for (const g of plan.glitches ?? []) add(g.at, K.glitch, 0.38);
  for (const p of plan.punches ?? []) add(p.at, K.punch, 0.2);
  for (const p of plan.pills ?? []) p.items.forEach((it, i) => add(p.start + (it.delay ?? i * 0.32), K.item, 0.3));
  for (const c of plan.chips ?? []) c.items.forEach((it) => add(it.at, K.item, 0.26));
  for (const c of plan.cards ?? []) {
    add(c.start, K.card, 0.28);
    if (smooth) add(c.start + 0.12, 'pluck', 0.16);
    if (c.kind === 'subscribe') {
      const ck = c.clickAt ?? c.start + 1;
      add(ck, K.click, 0.75);
      add(ck + 0.06, K.ding, 0.28);
    }
  }
  for (const s of plan.strikes ?? []) add(s.strikeAt ?? s.start + 0.5, K.enter, 0.3);
  for (const s of plan.stats ?? []) add(s.start + 0.68, K.ding, 0.24);
  for (const d of plan.doodles ?? []) if (d.kind === 'sparkle' || d.kind === 'question' || d.kind === 'x') add(d.start, K.item, 0.14);

  const auto = plan.sfxAuto === false ? [] : sfx;
  // De-duplicate: same sound within 3 frames → keep the loudest.
  const all = [...auto, ...(plan.sfx ?? [])].sort((a, b) => a.at - b.at);
  const out: Sfx[] = [];
  for (const s of all) {
    const prev = out.find((o) => o.name === s.name && Math.abs(o.at - s.at) < 3 / fps);
    if (prev) prev.vol = Math.max(prev.vol ?? 1, s.vol ?? 1);
    else out.push({...s, at: Math.max(0, s.at)});
  }
  return {shakes, sfx: out};
};

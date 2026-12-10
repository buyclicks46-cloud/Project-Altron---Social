import {random} from 'remotion';
import type {Plan} from './types';
import {EASE, prog} from './style';
import {headAt} from './track';

export type Cam = {scale: number; fx: number; fy: number; blur: number; tx: number; ty: number; rot: number};

/** Virtual camera: slow push per shot × punch-ins × snap zoom-outs, + head-follow, shake and whip pans. */
export const cameraAt = (plan: Plan, frame: number, fps: number, width: number): Cam => {
  const t = frame / fps;
  const shots = plan.shots ?? [];
  const shot = shots.find((s) => t >= s.start && t < s.end) ?? shots[shots.length - 1];

  let scale = 1;
  let fx = 50;
  let fy = 36;
  let blur = 0;
  let tx = 0;
  let ty = 0;
  let rot = 0;

  if (shot) {
    const k = prog(frame, shot.start * fps, shot.end * fps, EASE.inOut);
    scale = shot.from + (shot.to - shot.from) * k;
    if (shot.follow) {
      // Head tracking camera: zoom origin sits on the face, so the face stays put while we zoom.
      const h = headAt(frame);
      fx = h.x * 100;
      fy = (h.y + 0.04) * 100;
    } else {
      fx = shot.fx ?? 50;
      fy = shot.fy ?? 36;
    }
    if (shot.snap) {
      const s = 1 - prog(frame, shot.start * fps, shot.start * fps + 0.35 * fps, EASE.out);
      scale *= 1 + 0.12 * s;
      blur += 3 * s;
    }
  }

  // Jump-cut softener: tiny push that settles over 5 frames + light blur, so the cut reads as intentional.
  for (const c of plan.cuts ?? []) {
    const f0 = Math.round(c * fps);
    if (frame < f0 || frame > f0 + 5) continue;
    const k = EASE.out((frame - f0) / 5);
    scale *= 1 + 0.025 * (1 - k);
    blur += 2.2 * (1 - k);
  }

  // Zoom-out reveal: hold close + blurred for ~25% of dur, then glide out (inOut) as the blur clears.
  for (const z of plan.zoomOuts ?? []) {
    const f0 = z.at * fps;
    const d = (z.dur ?? 0.5) * fps;
    if (frame < f0 || frame > f0 + d) continue;
    const k = prog(frame, f0 + d * 0.25, f0 + d, EASE.inOut);
    scale *= (z.from ?? 2.0) + (1 - (z.from ?? 2.0)) * k;
    blur += 16 * (1 - k);
  }

  for (const p of plan.punches ?? []) {
    const dur = Math.max(0.05, p.dur ?? 0.2);
    const hold = p.hold ?? 1.0;
    const rel = Math.max(0.05, p.release ?? 0.35);
    const a0 = p.at * fps;
    const a1 = (p.at + dur) * fps;
    const r0 = (p.at + dur + hold) * fps;
    const r1 = (p.at + dur + hold + rel) * fps;
    const env = prog(frame, a0, a1, EASE.punch) * (1 - prog(frame, r0, r1, EASE.inOut));
    scale *= 1 + (p.scale - 1) * env;
    if (frame >= a0 && frame <= a1) blur += 2.5 * Math.sin((Math.PI * (frame - a0)) / (a1 - a0));
  }

  // Shake: decaying deterministic jitter (handheld impact feel).
  for (const s of plan.shakes ?? []) {
    const f0 = s.at * fps;
    const dur = (s.dur ?? 0.32) * fps;
    if (frame < f0 || frame > f0 + dur) continue;
    const k = 1 - (frame - f0) / dur;
    const amp = (s.amp ?? 16) * k * k;
    tx += (random(`sx${s.at}-${frame}`) - 0.5) * 2 * amp;
    ty += (random(`sy${s.at}-${frame}`) - 0.5) * 2 * amp;
    rot += (random(`sr${s.at}-${frame}`) - 0.5) * 2 * (s.rot ?? 1.1) * k;
    blur += 1.2 * k;
  }

  // Whip pan: fast slide with heavy motion blur, peaking on the cut to hide it.
  for (const w of plan.whips ?? []) {
    const c = w.at * fps;
    const half = ((w.dur ?? 0.24) * fps) / 2;
    if (frame < c - half || frame > c + half) continue;
    const u = (frame - (c - half)) / (2 * half); // 0..1
    const dir = w.dir ?? 1;
    // first half: slide out of the old shot; second half: slide in to the new one
    const offset = u < 0.5 ? -dir * EASE.inOut(u * 2) : dir * (1 - EASE.out((u - 0.5) * 2));
    tx += offset * width * 0.28;
    blur += 22 * Math.sin(Math.PI * u);
  }

  return {scale, fx, fy, blur, tx, ty, rot};
};

/** White bloom flash amount 0..1 (peak at the flash time). */
export const flashAt = (plan: Plan, frame: number, fps: number) => {
  let f = 0;
  for (const fl of plan.flashes ?? []) {
    const c = fl.at * fps;
    const up = prog(frame, c - 4, c, EASE.inOut);
    const down = prog(frame, c, c + 8, EASE.out);
    f = Math.max(f, frame <= c ? up : 1 - down);
  }
  return f;
};

/** Smooth dissolve amount 0..1 (v5): a soft blur + push + warm light leak, centred on `at`. */
export const dissolveAt = (plan: Plan, frame: number, fps: number) => {
  let v = 0;
  for (const d of plan.dissolves ?? []) {
    const c = d.at * fps;
    const half = ((d.dur ?? 0.5) * fps) / 2;
    if (frame < c - half || frame > c + half) continue;
    const u = (frame - (c - half)) / (2 * half);
    v = Math.max(v, EASE.inOut(Math.sin(Math.PI * u)));
  }
  return v;
};

/** Glitch amount 0..1 */
export const glitchAt = (plan: Plan, frame: number, fps: number) => {
  for (const g of plan.glitches ?? []) {
    const f0 = g.at * fps;
    const d = (g.dur ?? 0.22) * fps;
    if (frame >= f0 && frame <= f0 + d) return Math.sin((Math.PI * (frame - f0)) / d);
  }
  return 0;
};

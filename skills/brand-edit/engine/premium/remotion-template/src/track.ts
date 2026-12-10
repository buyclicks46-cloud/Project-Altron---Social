import trackJson from './track.json';

/** Per-frame head data from scripts/track_head.py (normalised 0..1). Empty array = no tracking. */
export type HeadPoint = {x: number; y: number; top: number; w: number};
const TRACK = trackJson as unknown as HeadPoint[];
const FALLBACK: HeadPoint = {x: 0.5, y: 0.3, top: 0.18, w: 0.14};

export const hasTrack = TRACK.length > 0;

export const headAt = (frame: number): HeadPoint => {
  if (!hasTrack) return FALLBACK;
  const i = Math.max(0, Math.min(TRACK.length - 1, Math.round(frame)));
  return TRACK[i];
};

/** Where a normalised frame point lands on screen after the virtual camera (scale about origin + shake). */
export const toScreen = (
  px: number,
  py: number,
  cam: {scale: number; fx: number; fy: number; tx: number; ty: number},
  width: number,
  height: number,
) => {
  const ox = cam.fx / 100;
  const oy = cam.fy / 100;
  return {
    x: (ox + (px - ox) * cam.scale) * width + cam.tx,
    y: (oy + (py - oy) * cam.scale) * height + cam.ty,
  };
};

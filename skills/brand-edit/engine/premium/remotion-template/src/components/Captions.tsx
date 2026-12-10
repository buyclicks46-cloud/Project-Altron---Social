import React from 'react';
import type {Plan} from '../types';
import {COLORS, SANS, focusPull} from '../style';

export const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9%$']/g, '');

/** One word at a time, small and quiet, at chest height. */
export const Captions: React.FC<{plan: Plan; frame: number; fps: number; height: number; hidden: Set<string>}> = ({
  plan,
  frame,
  fps,
  height,
  hidden,
}) => {
  if (plan.captions?.enabled === false) return null;
  const t = frame / fps;
  const words = plan.words;
  let idx = -1;
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    const next = words[i + 1];
    const until = Math.min(next ? next.start : Infinity, w.end + 0.4);
    if (t >= w.start && t < until) {
      idx = i;
      break;
    }
  }
  if (idx < 0) return null;
  const w = words[idx];
  if (hidden.has(norm(w.text))) return null;

  const emphasis = new Set((plan.captions?.emphasis ?? []).map(norm));
  const strong = emphasis.has(norm(w.text));
  const sf = w.start * fps;
  const a = focusPull(frame, sf, Infinity, {inDur: 4, blurIn: 6, rise: 6, scaleIn: 0.04});

  return (
    <div
      style={{
        position: 'absolute',
        top: (plan.captions?.y ?? 0.58) * height,
        left: 0,
        right: 0,
        textAlign: 'center',
        fontFamily: SANS,
        fontWeight: strong ? 800 : 300,
        fontStyle: strong ? 'italic' : 'normal',
        fontSize: (plan.captions?.size ?? 48) * (strong ? 1.2 : 1),
        letterSpacing: '-0.01em',
        color: strong ? COLORS.yellow : COLORS.secondary,
        textShadow: strong
          ? `0 0 10px ${COLORS.glowNear}, 0 0 28px ${COLORS.glowFar}, 0 2px 12px rgba(0,0,0,0.35)`
          : '0 2px 14px rgba(0,0,0,0.38)',
        opacity: a.opacity,
        transform: `translateY(${a.y}px) scale(${a.scale})`,
        filter: `blur(${a.blur}px)`,
      }}
    >
      {w.text.trim()}
    </div>
  );
};

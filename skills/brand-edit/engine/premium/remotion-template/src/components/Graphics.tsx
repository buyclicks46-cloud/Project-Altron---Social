import React from 'react';
import {spring} from 'remotion';
import type {Chips, Pills, Stat, Strike} from '../types';
import {COLORS, EASE, SANS, YELLOW_GLOW, focusPull, gradientText, prog} from '../style';

const visible = (frame: number, fps: number, s: number, e: number) => frame >= s * fps - 1 && frame <= e * fps + 1;

// ---------- Glowing yellow stat (behind subject by default) ----------
// Placement: `y` is the TOP of the number. Put it high (9:16: 0.12–0.18, 16:9: 0.04–0.10) so the
// head covers only the lower ~25% of the digits; the number must stay readable.
export const NeonStat: React.FC<{s: Stat; frame: number; fps: number; height: number}> = ({s, frame, fps, height}) => {
  if (!visible(frame, fps, s.start, s.end)) return null;
  const inF = s.start * fps;
  const a = focusPull(frame, inF, s.end * fps, {inDur: 14, blurIn: 24, scaleIn: -0.15, rise: 0});
  let text = s.value;
  if (s.countTo !== undefined) {
    const n = Math.round(s.countTo * prog(frame, inF, inF + 20));
    text = `${s.prefix ?? ''}${n.toLocaleString('en-US')}${s.suffix ?? ''}`;
  }
  return (
    <div
      style={{
        position: 'absolute',
        top: s.y * height,
        left: 0,
        right: 0,
        textAlign: 'center',
        fontFamily: SANS,
        fontWeight: 900,
        fontSize: s.size ?? 260,
        letterSpacing: '-0.045em',
        lineHeight: 0.9,
        opacity: a.opacity,
        transform: `scale(${a.scale})`,
        transformOrigin: '50% 30%',
        filter: `blur(${a.blur}px) ${YELLOW_GLOW}`,
      }}
    >
      <span style={{...gradientText('yellowSolid'), fontVariantNumeric: 'tabular-nums'}}>{text}</span>
    </div>
  );
};

// ---------- Progress bar (front), sits just ABOVE the stat so it never lands on the face ----------
export const ProgressBar: React.FC<{s: Stat; frame: number; fps: number; height: number}> = ({s, frame, fps, height}) => {
  if (s.bar === undefined || !visible(frame, fps, s.start, s.end)) return null;
  const inF = s.start * fps;
  const a = focusPull(frame, inF, s.end * fps, {inDur: 10, blurIn: 10});
  const fill = prog(frame, inF + 6, inF + 30) * s.bar;
  return (
    <div
      style={{
        position: 'absolute',
        top: s.y * height - 54,
        left: '50%',
        width: 420,
        marginLeft: -210,
        display: 'flex',
        alignItems: 'center',
        gap: 14,
        opacity: a.opacity,
        filter: `blur(${a.blur}px)`,
        transform: `translateY(${a.y}px)`,
      }}
    >
      <div style={{flex: 1, height: 22, borderRadius: 11, background: 'rgba(255,255,255,0.20)', overflow: 'hidden'}}>
        <div
          style={{
            width: `${fill}%`,
            height: '100%',
            borderRadius: 11,
            background: `linear-gradient(90deg, #FFF59A, ${COLORS.yellow})`,
            boxShadow: `0 0 14px ${COLORS.glowNear}, 0 0 34px ${COLORS.glowFar}`,
          }}
        />
      </div>
      <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 24, color: COLORS.secondary, minWidth: 54, textAlign: 'right'}}>
        {Math.round(fill)}%
      </div>
    </div>
  );
};

// ---------- Pills: dot pops, then widens into a labelled pill ----------
export const PillGroup: React.FC<{p: Pills; frame: number; fps: number; width: number; height: number}> = ({
  p,
  frame,
  fps,
  width,
  height,
}) => {
  if (!visible(frame, fps, p.start, p.end)) return null;
  const ring = COLORS.ringYellow;
  const glow = COLORS.ringGlow;
  const exit = 1 - prog(frame, p.end * fps - 8, p.end * fps, EASE.inOut);
  return (
    <>
      {p.items.map((it, i) => {
        const s0 = (p.start + (it.delay ?? i * 0.32)) * fps;
        if (frame < s0) return null;
        const pop = spring({frame: frame - s0, fps, config: {damping: 14, stiffness: 180}});
        const widen = prog(frame, s0 + 6, s0 + 16);
        const fullW = 44 + it.text.length * 19;
        const w = 44 + (fullW - 44) * widen;
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: it.x * width - w / 2,
              top: it.y * height - 26,
              width: w,
              height: 52,
              borderRadius: 26,
              background: COLORS.pillFill,
              border: `3px solid ${ring}`,
              boxShadow: `0 0 18px ${glow}, 0 0 50px ${glow}`,
              transform: `scale(${pop})`,
              opacity: exit,
              filter: `blur(${(1 - exit) * 10}px)`,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              overflow: 'hidden',
              boxSizing: 'border-box',
            }}
          >
            <span
              style={{fontFamily: SANS, fontWeight: 600, fontSize: 30, color: COLORS.secondary, whiteSpace: 'nowrap', opacity: widen}}
            >
              {it.text}
            </span>
          </div>
        );
      })}
    </>
  );
};

// ---------- Glass chips: a list that grows one item at a time ----------
export const ChipList: React.FC<{c: Chips; frame: number; fps: number; width: number; height: number}> = ({
  c,
  frame,
  fps,
  width,
  height,
}) => {
  if (!visible(frame, fps, c.start, c.end)) return null;
  return (
    <div style={{position: 'absolute', left: c.x * width, top: c.y * height, display: 'flex', flexDirection: 'column', gap: 14}}>
      {c.items.map((it, i) => {
        if (frame < it.at * fps) return null;
        const a = focusPull(frame, it.at * fps, c.end * fps, {inDur: 10, blurIn: 10, rise: 14});
        return (
          <div
            key={i}
            style={{
              alignSelf: 'flex-start',
              padding: '14px 24px',
              borderRadius: 18,
              background: 'rgba(12,12,14,0.6)',
              border: `1px solid ${COLORS.glowFar}`,
              fontFamily: SANS,
              fontWeight: 500,
              fontSize: 30,
              color: COLORS.secondary,
              opacity: a.opacity,
              transform: `translateY(${a.y}px) scale(${a.scale})`,
              filter: `blur(${a.blur}px)`,
            }}
          >
            {it.text}
          </div>
        );
      })}
    </div>
  );
};

// ---------- White caps with a glowing yellow strike drawn through ----------
export const StrikeLabel: React.FC<{s: Strike; frame: number; fps: number; height: number}> = ({s, frame, fps, height}) => {
  if (!visible(frame, fps, s.start, s.end)) return null;
  const inF = s.start * fps;
  const a = focusPull(frame, inF, s.end * fps);
  const at = (s.strikeAt ?? s.start + 0.5) * fps;
  const line = prog(frame, at, at + 8);
  const size = s.size ?? 120;
  const thick = Math.max(8, size * 0.085);
  return (
    <div
      style={{
        position: 'absolute',
        top: s.y * height,
        left: 0,
        right: 0,
        display: 'flex',
        justifyContent: 'center',
        opacity: a.opacity,
        transform: `translateY(${a.y}px) scale(${a.scale})`,
        filter: `blur(${a.blur}px)`,
      }}
    >
      <div style={{position: 'relative', padding: '0 24px'}}>
        <div
          style={{
            fontFamily: SANS,
            fontWeight: 800,
            fontSize: size,
            textTransform: 'uppercase',
            letterSpacing: '-0.02em',
            lineHeight: 1,
            color: COLORS.secondary,
            textShadow: '0 6px 22px rgba(0,0,0,0.3)',
          }}
        >
          {s.text}
        </div>
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: '50%',
            height: thick,
            marginTop: -thick / 2,
            borderRadius: thick / 2,
            background: COLORS.yellow,
            boxShadow: `0 0 12px ${COLORS.glowNear}, 0 0 30px ${COLORS.glowFar}`,
            transformOrigin: 'left center',
            transform: `scaleX(${line})`,
          }}
        />
      </div>
    </div>
  );
};

import React from 'react';
import {spring} from 'remotion';
import type {Headline as H, HeadlineLine, LineAnim, LineStyle} from '../types';
import {EASE, IMPACT, IMPACT_WEIGHT, SANS, SCRIPT, SERIF, SOFT_SHADOW, YELLOW_GLOW, focusPull, gradientText, isYellow, prog} from '../style';
import type {GradientName} from '../style';
import type {Cam} from '../camera';
import {headAt, toScreen} from '../track';

const LINE_STYLES: Record<LineStyle, React.CSSProperties> = {
  serif: {fontFamily: SERIF, fontWeight: 700, letterSpacing: '-0.02em'},
  serifItalic: {fontFamily: SERIF, fontWeight: 700, fontStyle: 'italic', letterSpacing: '-0.02em'},
  serifCaps: {fontFamily: SERIF, fontWeight: 500, textTransform: 'uppercase', letterSpacing: '-0.01em'},
  sansLight: {fontFamily: SANS, fontWeight: 300, fontStyle: 'italic', letterSpacing: '-0.02em'},
  sans: {fontFamily: SANS, fontWeight: 500, fontStyle: 'italic', letterSpacing: '-0.03em'},
  sansBoldItalic: {fontFamily: SANS, fontWeight: 800, fontStyle: 'italic', letterSpacing: '-0.035em'},
  sansBlack: {fontFamily: SANS, fontWeight: 900, letterSpacing: '-0.045em'},
  caps: {fontFamily: SANS, fontWeight: 800, textTransform: 'uppercase', letterSpacing: '-0.02em'},
  impact: {fontFamily: IMPACT, fontWeight: IMPACT_WEIGHT, textTransform: 'uppercase', letterSpacing: '0.005em'},
  script: {fontFamily: SCRIPT, fontWeight: 400, letterSpacing: '0'},
};

/** Animation state for one line. Exits always blur away (calm exit, energetic entrance). */
const lineAnim = (anim: LineAnim, frame: number, inF: number, outF: number, fps: number) => {
  const exit = focusPull(frame, -1e9, outF); // exit-only values
  const q = 1 - exit.opacity; // 0 → 1 during exit
  if (anim === 'slam') {
    const p = prog(frame, inF, inF + 7, EASE.punch);
    return {
      opacity: Math.min(1, p * 3) * (1 - q),
      blur: (1 - p) * 12 + q * 14,
      y: -(1 - p) * 30,
      scale: (1.75 - 0.75 * p) * (1 + q * 0.04),
      rotX: (1 - p) * 38,
    };
  }
  if (anim === 'pop') {
    const s = frame < inF ? 0 : spring({frame: frame - inF, fps, config: {damping: 12, stiffness: 220}});
    return {opacity: Math.min(1, s * 2) * (1 - q), blur: q * 14, y: 0, scale: s * (1 + q * 0.04), rotX: 0};
  }
  if (anim === 'type' || anim === 'words') {
    const shown = frame >= inF ? 1 : 0;
    return {opacity: shown * (1 - q), blur: q * 14, y: 0, scale: 1 + q * 0.04, rotX: 0};
  }
  if (anim === 'rise') {
    // Premium smooth entrance: rises ~35% of its height out of a soft blur, long silky settle.
    const p = prog(frame, inF, inF + 14, EASE.out);
    return {opacity: Math.min(1, p * 1.6) * (1 - q), blur: (1 - p) * 14 + q * 14, y: (1 - p) * 60, scale: (1.06 - 0.06 * p) * (1 + q * 0.03), rotX: 0};
  }
  const a = focusPull(frame, inF, outF);
  return {opacity: a.opacity, blur: a.blur, y: a.y, scale: a.scale, rotX: 0};
};

/** Words reveal one by one: each rises 0.35em out of a blur, 0.11 s apart (premium caption feel). */
const WordReveal: React.FC<{text: string; frame: number; inF: number; fps: number; grad: GradientName}> = ({
  text,
  frame,
  inF,
  fps,
  grad,
}) => (
  <>
    {text.split(/(\s+)/).map((w, i) => {
      if (/^\s+$/.test(w)) return <span key={i} style={{whiteSpace: 'pre'}}>{w}</span>;
      const k = Math.floor(i / 2);
      const at = inF + k * 0.11 * fps;
      const p = prog(frame, at, at + 10, EASE.out);
      return (
        <span
          key={i}
          style={{
            ...gradientText(grad),
            display: 'inline-block',
            opacity: Math.min(1, p * 1.5),
            transform: `translateY(${(1 - p) * 0.35}em)`,
            filter: `blur(${(1 - p) * 8}px)`,
          }}
        >
          {w}
        </span>
      );
    })}
  </>
);

const Typewriter: React.FC<{text: string; frame: number; inF: number; grad: GradientName}> = ({text, frame, inF, grad}) => (
  <>
    {Array.from(text).map((ch, i) => {
      const at = inF + i * 1.6;
      const v = frame >= at ? Math.min(1, (frame - at) / 2 + 0.4) : 0;
      return (
        <span
          key={i}
          style={{
            ...gradientText(grad),
            opacity: v,
            display: 'inline-block',
            transform: `translateY(${(1 - v) * 8}px)`,
            whiteSpace: 'pre',
          }}
        >
          {ch}
        </span>
      );
    })}
  </>
);

export const Headline: React.FC<{h: H; frame: number; fps: number; width: number; height: number; cam: Cam}> = ({
  h,
  frame,
  fps,
  width,
  height,
  cam,
}) => {
  const inF = h.start * fps;
  const outF = h.end * fps;
  if (frame < inF - 1 || frame > outF + 1) return null;

  let cx: number;
  let top: number;
  if (h.anchor === 'head') {
    const hd = headAt(frame);
    const scr = toScreen(hd.x, hd.top, cam, width, height);
    cx = scr.x + (h.x ?? 0) * width;
    top = scr.y + h.y * height;
  } else {
    cx = (h.x ?? 0.5) * width;
    top = h.y * height;
  }

  return (
    <div
      style={{
        position: 'absolute',
        top,
        left: cx,
        transform: 'translateX(-50%)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        perspective: 900,
        pointerEvents: 'none',
      }}
    >
      {h.lines.map((line: HeadlineLine, i) => {
        const anim = line.anim ?? h.anim ?? 'focus';
        const lin = inF + (line.delay ?? i * 0.13) * fps;
        const a = lineAnim(anim, frame, lin, outF, fps);
        const grad = line.gradient ?? 'white';
        const glow = line.glow ?? isYellow(grad);
        const isScript = line.style === 'script';
        const isImpact = line.style === 'impact';
        return (
          <div
            key={i}
            style={{
              ...LINE_STYLES[line.style],
              fontSize: line.size,
              lineHeight: isImpact ? 0.9 : isScript ? 1.1 : 0.95,
              marginTop: i === 0 ? 0 : -line.size * (isScript ? 0.32 : isImpact ? 0.06 : 0.14),
              padding: '0 0.12em 0.06em',
              whiteSpace: 'nowrap',
              opacity: a.opacity,
              transform: `translate(${line.dx ?? 0}px, ${a.y + (line.dy ?? 0)}px) rotateX(${a.rotX}deg) rotate(${line.rot ?? 0}deg) scale(${a.scale})`,
              transformOrigin: '50% 80%',
              filter: `blur(${a.blur}px) ${glow ? YELLOW_GLOW : SOFT_SHADOW}`,
              zIndex: isScript ? 2 : 1,
            }}
          >
            {anim === 'words' ? (
              <span style={{padding: '0 0.06em'}}>
                <WordReveal text={line.text} frame={frame} inF={lin} fps={fps} grad={grad} />
              </span>
            ) : anim === 'type' ? (
              <span style={{padding: '0 0.06em'}}>
                <Typewriter text={line.text} frame={frame} inF={lin} grad={grad} />
              </span>
            ) : (
              <span style={{...gradientText(grad), padding: '0 0.06em'}}>{line.text}</span>
            )}
          </div>
        );
      })}
    </div>
  );
};

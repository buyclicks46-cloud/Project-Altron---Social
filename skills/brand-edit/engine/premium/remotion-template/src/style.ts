import type React from 'react';
import {Easing, interpolate} from 'remotion';
import brandJson from './brand.json';
import {FONT} from './fonts';

// ---------- Brand (src/brand.json; written during onboarding) ----------
export type Brand = {
  name: string;
  accentName?: string;
  accent: string; // the ONE highlight colour (glows)
  accentDeep?: string; // darker end of the accent gradient
  accentLight?: string; // lighter top of the accent gradient
  secondary: string; // supporting text colour (usually white)
  secondaryTint?: string;
  glow?: boolean;
  cardFill?: string;
  fonts: {impact: string; script: string; sans: string; serif: string};
  impactWeight?: number; // default 400 (single-weight condensed fonts like Anton); bold sans brands set 800
};
export const BRAND = brandJson as unknown as Brand;

const hexRgb = (hex: string) => {
  const h = hex.replace('#', '');
  const v = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
  return [0, 2, 4].map((i) => parseInt(v.slice(i, i + 2), 16));
};
const mix = (hex: string, toward: number[], k: number) => {
  const [r, g, b] = hexRgb(hex);
  const m = [r, g, b].map((c, i) => Math.round(c + (toward[i] - c) * k));
  return `#${m.map((c) => c.toString(16).padStart(2, '0')).join('')}`;
};
const rgba = (hex: string, a: number) => `rgba(${hexRgb(hex).join(',')},${a})`;

const A = BRAND.accent;
const A_DEEP = BRAND.accentDeep ?? mix(A, [0, 0, 0], 0.18);
const A_LIGHT = BRAND.accentLight ?? mix(A, [255, 255, 255], 0.8);
const S = BRAND.secondary ?? '#FFFFFF';
const S_TINT = BRAND.secondaryTint ?? mix(S, hexRgb(A), 0.12);

// ---------- Fonts ----------
export const SERIF = FONT.serif;
export const SANS = FONT.sans;
export const IMPACT_WEIGHT = BRAND.impactWeight ?? 400;
export const IMPACT = FONT.impact; // giant condensed knock-out words
export const SCRIPT = FONT.script; // handwritten accents

// ---------- Colours: ONE accent with glow + ONE supporting colour ----------
// Names stay 'yellow'/'yellowSolid' for plan compatibility; 'accent'/'accentSolid' are aliases.
const accentGrad = `linear-gradient(180deg, ${A_LIGHT} 0%, ${A} 38%, ${A_DEEP} 100%)`;
const accentSolid = `linear-gradient(180deg, ${A} 0%, ${A} 100%)`;
export const GRADIENTS = {
  yellow: accentGrad,
  yellowSolid: accentSolid,
  accent: accentGrad,
  accentSolid: accentSolid,
  white: `linear-gradient(180deg, ${S} 0%, ${mix(S, [200, 204, 210], 0.06)} 100%)`,
  cream: `linear-gradient(180deg, ${S} 0%, ${S_TINT} 100%)`,
} as const;
export type GradientName = keyof typeof GRADIENTS;

export const COLORS = {
  yellow: A,
  yellowDeep: A_DEEP,
  glowNear: rgba(A, 0.95),
  glowFar: rgba(A_DEEP, 0.6),
  ringYellow: A,
  ringGlow: rgba(A_DEEP, 0.65),
  pillFill: BRAND.cardFill ?? '#0B0B0C',
  shadow: 'rgba(0,0,0,0.35)',
  secondary: S,
  /** Text/icon colour that sits ON the accent (dark on light accents, white on dark accents). */
  ink: (() => {
    const [r, g, b] = hexRgb(A);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 150 ? '#111111' : '#FFFFFF';
  })(),
};

/** Accent glow: tight halo + wide bloom + a soft dark shadow so it still reads on bright walls. */
export const YELLOW_GLOW =
  BRAND.glow === false
    ? `drop-shadow(0 4px 14px ${COLORS.shadow})`
    : `drop-shadow(0 0 14px ${COLORS.glowNear}) drop-shadow(0 0 48px ${COLORS.glowFar}) drop-shadow(0 4px 14px ${COLORS.shadow})`;
export const ACCENT_GLOW = YELLOW_GLOW;
export const SOFT_SHADOW = 'drop-shadow(0 6px 22px rgba(0,0,0,0.30))';
export const isYellow = (g?: GradientName) => g === 'yellow' || g === 'yellowSolid' || g === 'accent' || g === 'accentSolid';

export const DEFAULT_GRADE = 'contrast(1.06) saturate(1.07) brightness(1.02)';

// ---------- Easing ----------
export const EASE = {
  out: Easing.bezier(0.16, 1, 0.3, 1),
  inOut: Easing.bezier(0.65, 0, 0.35, 1),
  punch: Easing.bezier(0.22, 1, 0.36, 1),
};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** 0→1 progress between two frames with easing (safe when a === b). */
export const prog = (frame: number, a: number, b: number, easing = EASE.out) =>
  b <= a ? (frame >= a ? 1 : 0) : interpolate(frame, [a, b], [0, 1], {...clamp, easing});

/** Focus-pull entrance + blur exit used by all big type. */
export const focusPull = (
  frame: number,
  inFrame: number,
  outFrame: number,
  opts: {inDur?: number; outDur?: number; blurIn?: number; rise?: number; scaleIn?: number} = {},
) => {
  const {inDur = 12, outDur = 8, blurIn = 18, rise = 24, scaleIn = 0.08} = opts;
  const p = prog(frame, inFrame, inFrame + inDur);
  const q = prog(frame, outFrame - outDur, outFrame, EASE.inOut);
  return {
    opacity: p * (1 - q),
    blur: (1 - p) * blurIn + q * 14,
    y: (1 - p) * rise,
    scale: 1 + (1 - p) * scaleIn + q * 0.04,
  };
};

export const gradientText = (g: GradientName): React.CSSProperties => ({
  backgroundImage: GRADIENTS[g],
  WebkitBackgroundClip: 'text',
  backgroundClip: 'text',
  color: 'transparent',
  WebkitTextFillColor: 'transparent',
});

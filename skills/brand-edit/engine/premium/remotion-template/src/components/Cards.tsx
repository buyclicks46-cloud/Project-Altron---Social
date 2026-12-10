import React from 'react';
import {spring} from 'remotion';
import type {Card, Doodle, IconName} from '../types';
import {COLORS, EASE, SANS, YELLOW_GLOW, prog} from '../style';

// ---------- Icons (24×24, stroke = currentColor) ----------
export const Icon: React.FC<{name: IconName; size?: number; color?: string}> = ({name, size = 30, color = COLORS.ink}) => {
  const p = {fill: 'none', stroke: color, strokeWidth: 2.4, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const};
  const f = {fill: color, stroke: 'none'};
  const body: Record<IconName, React.ReactNode> = {
    scissors: (
      <g {...p}>
        <circle cx="6" cy="6" r="3" />
        <circle cx="6" cy="18" r="3" />
        <line x1="20" y1="4" x2="8.12" y2="15.88" />
        <line x1="14.47" y1="14.48" x2="20" y2="20" />
        <line x1="8.12" y1="8.12" x2="12" y2="12" />
      </g>
    ),
    sparkle: <path {...f} d="M12 2 L14 10 L22 12 L14 14 L12 22 L10 14 L2 12 L10 10 Z" />,
    zoom: (
      <g {...p}>
        <circle cx="11" cy="11" r="7" />
        <line x1="21" y1="21" x2="16.65" y2="16.65" />
        <line x1="11" y1="8" x2="11" y2="14" />
        <line x1="8" y1="11" x2="14" y2="11" />
      </g>
    ),
    text: (
      <g {...p}>
        <polyline points="4 7 4 4 20 4 20 7" />
        <line x1="9" y1="20" x2="15" y2="20" />
        <line x1="12" y1="4" x2="12" y2="20" />
      </g>
    ),
    transition: (
      <g {...p}>
        <rect x="3" y="3" width="12" height="12" rx="2" />
        <rect x="9" y="9" width="12" height="12" rx="2" />
      </g>
    ),
    sound: (
      <g {...p}>
        <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
        <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
        <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
      </g>
    ),
    bolt: <polygon {...f} points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />,
    rupee: (
      <text x="12" y="19" textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize="19" fill={color}>
        ₹
      </text>
    ),
    check: <polyline {...p} strokeWidth={3} points="20 6 9 17 4 12" />,
    x: (
      <g {...p} strokeWidth={3}>
        <line x1="18" y1="6" x2="6" y2="18" />
        <line x1="6" y1="6" x2="18" y2="18" />
      </g>
    ),
    play: <polygon {...f} points="7 4 20 12 7 20 7 4" />,
    bell: (
      <g {...p}>
        <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
        <path d="M13.73 21a2 2 0 0 1-3.46 0" />
      </g>
    ),
    ai: (
      <text x="12" y="17" textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize="13" fill={color}>
        AI
      </text>
    ),
  };
  return (
    <svg width={size} height={size} viewBox="0 0 24 24">
      {body[name]}
    </svg>
  );
};

const GLASS: React.CSSProperties = {
  background: 'linear-gradient(160deg, rgba(28,28,34,0.78), rgba(10,10,14,0.66))',
  border: '2px solid rgba(255,255,255,0.92)',
  borderRadius: 24,
  boxShadow: '0 0 18px rgba(255,255,255,0.55), 0 0 44px rgba(255,255,255,0.18), 0 22px 44px rgba(0,0,0,0.38)',
  boxSizing: 'border-box',
  color: COLORS.secondary,
  fontFamily: SANS,
};

const IconDot: React.FC<{icon: IconName}> = ({icon}) => (
  <div
    style={{
      width: 58,
      height: 58,
      borderRadius: 18,
      background: COLORS.yellow,
      boxShadow: `0 0 16px ${COLORS.glowNear}`,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      flex: 'none',
    }}
  >
    <Icon name={icon} size={32} />
  </div>
);

const TimelineArt: React.FC<{frame: number; inF: number; outF: number}> = ({frame, inF, outF}) => {
  const tracks = [
    [0.02, 0.3, 0.34, 0.62, 0.66, 0.95],
    [0.1, 0.45, 0.5, 0.88],
    [0.0, 0.22, 0.26, 0.55, 0.6, 0.8],
  ];
  const colors = [COLORS.yellow, 'rgba(255,255,255,0.85)', 'rgba(255,255,255,0.4)'];
  const head = prog(frame, inF, outF, EASE.inOut);
  return (
    <div style={{position: 'relative', display: 'flex', flexDirection: 'column', gap: 9, marginTop: 12}}>
      {tracks.map((t, r) => (
        <div key={r} style={{position: 'relative', height: 20, borderRadius: 6, background: 'rgba(255,255,255,0.08)'}}>
          {Array.from({length: t.length / 2}).map((_, k) => (
            <div
              key={k}
              style={{
                position: 'absolute',
                top: 2,
                bottom: 2,
                left: `${t[k * 2] * 100}%`,
                width: `${(t[k * 2 + 1] - t[k * 2]) * 100}%`,
                borderRadius: 5,
                background: colors[r],
              }}
            />
          ))}
        </div>
      ))}
      <div style={{position: 'absolute', top: -6, bottom: -6, left: `${head * 100}%`, width: 3, background: '#fff', boxShadow: '0 0 8px #fff'}} />
    </div>
  );
};

const WaveArt: React.FC<{frame: number}> = ({frame}) => (
  <div style={{display: 'flex', alignItems: 'center', gap: 6, height: 54, marginTop: 10}}>
    {Array.from({length: 18}).map((_, i) => {
      const h = 10 + 40 * Math.abs(Math.sin(frame * 0.33 + i * 0.75) * Math.cos(frame * 0.11 + i * 0.3));
      return <div key={i} style={{width: 8, height: h, borderRadius: 4, background: i % 3 === 0 ? COLORS.yellow : COLORS.secondary}} />;
    })}
  </div>
);

const Cursor: React.FC = () => (
  <svg width="44" height="54" viewBox="0 0 22 27">
    <path d="M2 2 L2 22 L7.5 17 L11 25 L14.5 23.5 L11 15.8 L18.5 15.8 Z" fill="#fff" stroke="#111" strokeWidth="1.6" strokeLinejoin="round" />
  </svg>
);

const SubscribeArt: React.FC<{frame: number; fps: number; clickF: number}> = ({frame, fps, clickF}) => {
  const clicked = frame >= clickF;
  const press = frame >= clickF && frame < clickF + 4 ? 0.92 : 1;
  const move = prog(frame, clickF - 0.55 * fps, clickF - 0.05 * fps, EASE.inOut);
  const ripple = prog(frame, clickF, clickF + 12);
  return (
    <div style={{position: 'relative', display: 'flex', alignItems: 'center', gap: 16}}>
      <div
        style={{
          width: 64,
          height: 64,
          borderRadius: 32,
          background: COLORS.yellow,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: `0 0 16px ${COLORS.glowNear}`,
        }}
      >
        <Icon name="play" size={30} />
      </div>
      <div
        style={{
          position: 'relative',
          padding: '16px 26px',
          borderRadius: 999,
          background: clicked ? 'rgba(255,255,255,0.16)' : COLORS.yellow,
          color: clicked ? '#fff' : COLORS.ink,
          fontWeight: 900,
          fontSize: 30,
          letterSpacing: '0.02em',
          display: 'flex',
          alignItems: 'center',
          gap: 12,
          transform: `scale(${press})`,
          boxShadow: clicked ? 'none' : `0 0 18px ${COLORS.glowNear}`,
        }}
      >
        <Icon name={clicked ? 'check' : 'bell'} size={28} color={clicked ? '#fff' : COLORS.ink} />
        {clicked ? 'SUBSCRIBED' : 'SUBSCRIBE'}
        {ripple > 0 && ripple < 1 ? (
          <div
            style={{
              position: 'absolute',
              left: '50%',
              top: '50%',
              width: 40 + ripple * 160,
              height: 40 + ripple * 160,
              marginLeft: -(20 + ripple * 80),
              marginTop: -(20 + ripple * 80),
              borderRadius: '50%',
              border: `3px solid ${COLORS.yellow}`,
              opacity: 1 - ripple,
            }}
          />
        ) : null}
      </div>
      <div
        style={{
          position: 'absolute',
          left: 250 + (1 - move) * 160,
          top: 34 + (1 - move) * 130,
          transform: `scale(${press < 1 ? 0.85 : 1})`,
          opacity: prog(frame, clickF - 0.7 * fps, clickF - 0.5 * fps),
          filter: 'drop-shadow(0 4px 8px rgba(0,0,0,0.5))',
        }}
      >
        <Cursor />
      </div>
    </div>
  );
};

/** IG-style comment: box types the word, send tap at clickF, then the posted comment slides up with a heart. */
const CommentArt: React.FC<{frame: number; fps: number; inF: number; clickF: number; word: string}> = ({
  frame,
  fps,
  inF,
  clickF,
  word,
}) => {
  const typeStart = inF + 0.35 * fps;
  const n = Math.max(0, Math.min(word.length, Math.floor((frame - typeStart) / 3)));
  const posted = frame >= clickF;
  const press = frame >= clickF && frame < clickF + 4 ? 0.88 : 1;
  const post = prog(frame, clickF + 2, clickF + 14, EASE.out);
  const heart = frame < clickF + 10 ? 0 : spring({frame: frame - clickF - 10, fps, config: {damping: 9, stiffness: 220}});
  const caret = Math.floor(frame / 8) % 2 === 0;
  return (
    <div style={{display: 'flex', flexDirection: 'column', gap: 14}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 14, opacity: 1 - post * 0.35}}>
        <div style={{width: 52, height: 52, borderRadius: 26, background: `linear-gradient(135deg, ${COLORS.yellow}, #FFB300)`, flex: 'none'}} />
        <div
          style={{
            flex: 1,
            height: 58,
            borderRadius: 29,
            border: '2px solid rgba(255,255,255,0.35)',
            display: 'flex',
            alignItems: 'center',
            padding: '0 20px',
            fontWeight: 600,
            fontSize: 28,
            color: n && !posted ? '#fff' : 'rgba(255,255,255,0.5)',
          }}
        >
          {posted || !n ? 'Add a comment...' : word.slice(0, n)}
          {!posted && n > 0 && caret ? <span style={{width: 3, height: 30, background: COLORS.yellow, marginLeft: 3}} /> : null}
        </div>
        <div
          style={{
            width: 58,
            height: 58,
            borderRadius: 29,
            background: COLORS.yellow,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transform: `scale(${press})`,
            boxShadow: `0 0 14px ${COLORS.glowNear}`,
            flex: 'none',
          }}
        >
          <svg width="28" height="28" viewBox="0 0 24 24">
            <path d="M3 11 L21 3 L13 21 L11 13 Z" fill={COLORS.ink} />
          </svg>
        </div>
      </div>
      {post > 0 ? (
        <div style={{display: 'flex', alignItems: 'center', gap: 14, opacity: post, transform: `translateY(${(1 - post) * 30}px)`}}>
          <div style={{width: 52, height: 52, borderRadius: 26, background: `linear-gradient(135deg, ${COLORS.yellow}, #FFB300)`, flex: 'none'}} />
          <div style={{display: 'flex', flexDirection: 'column', flex: 1}}>
            <span style={{fontSize: 22, fontWeight: 600, opacity: 0.7}}>you · now</span>
            <span style={{fontSize: 40, fontWeight: 900, color: COLORS.yellow, letterSpacing: '0.02em', filter: YELLOW_GLOW}}>{word}</span>
          </div>
          <svg width="44" height="44" viewBox="0 0 24 24" style={{transform: `scale(${0.6 + 0.4 * heart})`, flex: 'none'}}>
            <path
              d="M12 21 C5 15 2 12 2 8 C2 5 4.5 3 7 3 C9 3 11 4.5 12 6 C13 4.5 15 3 17 3 C19.5 3 22 5 22 8 C22 12 19 15 12 21 Z"
              fill={heart > 0.05 ? '#FF3B5C' : 'none'}
              stroke={heart > 0.05 ? '#FF3B5C' : '#fff'}
              strokeWidth={2}
            />
          </svg>
        </div>
      ) : null}
    </div>
  );
};

/** Floating 3D card: swings in on Y with blur, bobs gently, blurs out. */
export const FloatCard: React.FC<{c: Card; frame: number; fps: number; left: number; top: number}> = ({c, frame, fps, left, top}) => {
  const inF = c.start * fps;
  const outF = c.end * fps;
  if (frame < inF - 1 || frame > outF + 1) return null;
  const s = spring({frame: frame - inF, fps, config: {damping: 15, stiffness: 150}});
  const sIn = Math.min(1, s);
  const q = prog(frame, outF - 7, outF, EASE.inOut);
  const dir = c.from === 'left' ? 1 : c.from === 'bottom' ? 0 : -1;
  const kind = c.kind ?? 'label';
  const w = c.w ?? (kind === 'timeline' ? 420 : kind === 'subscribe' ? 470 : kind === 'comment' ? 560 : kind === 'wave' ? 330 : 380);
  const bob = Math.sin(frame / fps * 2.1 + c.start * 3) * 6;
  return (
    <div
      style={{
        position: 'absolute',
        left,
        top,
        width: w,
        transform: `translate(-50%, -50%) translateY(${bob + (dir === 0 ? (1 - sIn) * 120 : 0)}px) perspective(900px) rotateY(${dir * (1 - sIn) * 60}deg) rotate(${c.rot ?? 0}deg) scale(${(0.6 + 0.4 * s) * (1 - q * 0.1)})`,
        opacity: Math.min(1, sIn * 1.6) * (1 - q),
        filter: `blur(${(1 - sIn) * 10 + q * 10}px)`,
      }}
    >
      <div style={{...GLASS, padding: kind === 'subscribe' ? '18px 20px' : '18px 22px'}}>
        {kind === 'subscribe' ? (
          <SubscribeArt frame={frame} fps={fps} clickF={(c.clickAt ?? c.start + 1) * fps} />
        ) : kind === 'comment' ? (
          <CommentArt frame={frame} fps={fps} inF={inF} clickF={(c.clickAt ?? c.start + 1.4) * fps} word={c.title ?? 'SKILL'} />
        ) : (
          <>
            <div style={{display: 'flex', alignItems: 'center', gap: 16}}>
              {c.icon ? <IconDot icon={c.icon} /> : null}
              <div style={{display: 'flex', flexDirection: 'column', minWidth: 0}}>
                {c.title ? <div style={{fontWeight: 800, fontSize: 32, lineHeight: 1.05, letterSpacing: '-0.02em'}}>{c.title}</div> : null}
                {c.sub ? <div style={{fontWeight: 500, fontSize: 21, opacity: 0.78, marginTop: 4}}>{c.sub}</div> : null}
              </div>
            </div>
            {kind === 'timeline' ? <TimelineArt frame={frame} inF={inF} outF={outF} /> : null}
            {kind === 'wave' ? <WaveArt frame={frame} /> : null}
          </>
        )}
      </div>
    </div>
  );
};

// ---------- Hand-drawn doodles (stroke draws on) ----------
const DOODLE_PATHS: Record<string, string> = {
  x: 'M22 22 L78 78 M78 22 L22 78',
  circle: 'M52 12 C80 12 93 34 90 54 C87 78 62 92 40 87 C16 82 7 60 12 39 C17 22 32 12 56 15',
  arrow: 'M10 72 C34 42 60 36 86 40 M70 24 L88 40 L71 56',
  underline: 'M5 60 C30 49 70 49 95 58',
  burst: 'M50 6 L50 24 M50 76 L50 94 M6 50 L24 50 M76 50 L94 50 M19 19 L31 31 M69 69 L81 81 M81 19 L69 31 M19 81 L31 69',
};

export const DoodleMark: React.FC<{d: Doodle; frame: number; fps: number; left: number; top: number}> = ({d, frame, fps, left, top}) => {
  const inF = d.start * fps;
  const outF = d.end * fps;
  if (frame < inF - 1 || frame > outF + 1) return null;
  const size = d.size ?? 140;
  const color = d.color === 'white' ? '#fff' : COLORS.yellow;
  const draw = prog(frame, inF, inF + 9, EASE.out);
  const q = prog(frame, outF - 6, outF, EASE.inOut);
  const common: React.CSSProperties = {
    position: 'absolute',
    left,
    top,
    width: size,
    height: size,
    transform: `translate(-50%, -50%) rotate(${d.rot ?? 0}deg)`,
    opacity: 1 - q,
    filter: `${d.color === 'white' ? 'drop-shadow(0 0 8px rgba(255,255,255,0.6))' : YELLOW_GLOW} blur(${q * 6}px)`,
  };
  if (d.kind === 'sparkle' || d.kind === 'question') {
    const s = frame < inF ? 0 : spring({frame: frame - inF, fps, config: {damping: 10, stiffness: 200}});
    const tw = d.kind === 'sparkle' ? 1 + 0.15 * Math.sin(frame * 0.5) : 1;
    return (
      <div style={{...common, transform: `translate(-50%, -50%) rotate(${(d.rot ?? 0) + (1 - s) * 40}deg) scale(${s * tw})`}}>
        {d.kind === 'sparkle' ? (
          <svg width={size} height={size} viewBox="0 0 24 24">
            <path fill={color} d="M12 1 L14.2 9.8 L23 12 L14.2 14.2 L12 23 L9.8 14.2 L1 12 L9.8 9.8 Z" />
          </svg>
        ) : (
          <div style={{fontFamily: SANS, fontWeight: 900, fontSize: size, lineHeight: 1, color, textAlign: 'center'}}>?</div>
        )}
      </div>
    );
  }
  return (
    <svg style={common} viewBox="0 0 100 100">
      <path
        d={DOODLE_PATHS[d.kind]}
        fill="none"
        stroke={color}
        strokeWidth={7}
        strokeLinecap="round"
        strokeLinejoin="round"
        pathLength={1}
        strokeDasharray={1}
        strokeDashoffset={1 - draw}
      />
    </svg>
  );
};

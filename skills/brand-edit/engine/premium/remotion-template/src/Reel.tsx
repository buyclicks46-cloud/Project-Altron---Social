import React, {useMemo} from 'react';
import {AbsoluteFill, Audio, OffthreadVideo, Sequence, random, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import planJson from './plan.json';
import type {Plan} from './types';
import {COLORS, DEFAULT_GRADE} from './style';
import {cameraAt, dissolveAt, flashAt, glitchAt} from './camera';
import type {Cam} from './camera';
import {deriveEvents} from './events';
import {headAt, toScreen} from './track';
import {Headline} from './components/Headline';
import {Captions, norm} from './components/Captions';
import {ChipList, NeonStat, PillGroup, ProgressBar, StrikeLabel} from './components/Graphics';
import {DoodleMark, FloatCard} from './components/Cards';

const plan = planJson as unknown as Plan;
const fill: React.CSSProperties = {width: '100%', height: '100%', objectFit: 'cover'};

/** RGB-split + sliced displacement + pixel blocks, layered over the frame while a glitch runs. */
const GlitchLayer: React.FC<{g: number; frame: number; camStyle: React.CSSProperties; width: number; height: number}> = ({
  g,
  frame,
  camStyle,
  width,
  height,
}) => {
  if (g <= 0.01) return null;
  const slices = 7;
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      {Array.from({length: slices}).map((_, i) => {
        const y0 = (i / slices) * 100;
        const y1 = 100 - ((i + 1) / slices) * 100;
        const off = (random(`gs${i}-${frame}`) - 0.5) * 2 * 90 * g;
        return (
          <AbsoluteFill key={i} style={{clipPath: `inset(${y0}% 0 ${y1}% 0)`, transform: `translateX(${off}px)`}}>
            <AbsoluteFill style={camStyle}>
              <OffthreadVideo src={staticFile(plan.video)} muted style={fill} />
            </AbsoluteFill>
          </AbsoluteFill>
        );
      })}
      <AbsoluteFill style={{...camStyle, mixBlendMode: 'screen', opacity: 0.55 * g, transform: `${camStyle.transform} translateX(${14 * g}px)`}}>
        <OffthreadVideo src={staticFile(plan.video)} muted style={{...fill, filter: 'sepia(1) saturate(9) hue-rotate(-45deg)'}} />
      </AbsoluteFill>
      <AbsoluteFill style={{...camStyle, mixBlendMode: 'screen', opacity: 0.55 * g, transform: `${camStyle.transform} translateX(${-14 * g}px)`}}>
        <OffthreadVideo src={staticFile(plan.video)} muted style={{...fill, filter: 'sepia(1) saturate(9) hue-rotate(150deg)'}} />
      </AbsoluteFill>
      {Array.from({length: 10}).map((_, i) => {
        const r = (k: string) => random(`gb${i}-${k}-${frame}`);
        return (
          <div
            key={`b${i}`}
            style={{
              position: 'absolute',
              left: r('x') * width,
              top: r('y') * height,
              width: 40 + r('w') * 220,
              height: 14 + r('h') * 60,
              background: [COLORS.yellow, '#ffffff', '#7EE8FF'][i % 3],
              opacity: 0.5 * g * r('o'),
              mixBlendMode: 'screen',
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};

export const Reel: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;

  const events = useMemo(() => deriveEvents(plan, fps), [fps]);
  const camPlan = useMemo(() => ({...plan, shakes: events.shakes}), [events]);
  const cam: Cam = cameraAt(camPlan, frame, fps, width);
  const flash = flashAt(plan, frame, fps);
  const glitch = plan.mode === 'smooth' ? 0 : glitchAt(plan, frame, fps);
  const diss = dissolveAt(plan, frame, fps);
  const grade = (plan.grades ?? []).find((g) => t >= g.start && t < g.end)?.filter ?? plan.grade ?? DEFAULT_GRADE;

  // Identical transform + filter on base video and subject cut-out so they register perfectly.
  const camStyle: React.CSSProperties = {
    transform: `translate(${cam.tx}px, ${cam.ty}px) rotate(${cam.rot}deg) scale(${cam.scale * (1 + 0.06 * diss)})`,
    transformOrigin: `${cam.fx}% ${cam.fy}%`,
    filter: `${grade} brightness(${1 + 1.3 * flash + 0.25 * diss}) blur(${cam.blur + 14 * flash + 18 * diss}px)`,
  };

  // Head position on screen (for head-anchored elements).
  const hd = headAt(frame);
  const head = toScreen(hd.x, hd.y, cam, width, height);
  const at = (anchor: string | undefined, x: number, y: number) =>
    anchor === 'head' ? {left: head.x + x * width, top: head.y + y * height} : {left: x * width, top: y * height};
  // Platform safe zone (IG/YouTube UI covers the top 220 px, the bottom ~22% and the right-side buttons).
  // top 0.115 = 220/1920 from conductor/references/formats.json (was 0.06, inside the Reels top bar; fixed 2026-11-26).
  const sz = {left: 0.05, right: 0.84, top: 0.115, bottom: 0.72, ...(plan.safe ?? {})};
  const clampBox = (p: {left: number; top: number}, w: number, h: number) => ({
    left: Math.min(Math.max(p.left, sz.left * width + w / 2), sz.right * width - w / 2),
    top: Math.min(Math.max(p.top, sz.top * height + h / 2), sz.bottom * height - h / 2),
  });
  const sky = plan.skyOverlay;

  const headlines = plan.headlines ?? [];
  const stats = plan.stats ?? [];
  const live = (s: {start: number; end: number}) => t >= s.start && t <= s.end;

  const hidden = new Set<string>();
  headlines.filter(live).forEach((h) => h.lines.forEach((l) => l.text.split(/\s+/).forEach((w) => hidden.add(norm(w)))));
  (plan.strikes ?? []).filter(live).forEach((s) => s.text.split(/\s+/).forEach((w) => hidden.add(norm(w))));
  stats.filter(live).forEach((s) => hidden.add(norm(s.value)));

  const hasSubject = Boolean(plan.subject);
  const behind = (b?: boolean) => hasSubject && b !== false;
  const master = plan.sfxVolume ?? 1;

  return (
    <AbsoluteFill style={{backgroundColor: '#000'}}>
      <AbsoluteFill style={camStyle}>
        <OffthreadVideo src={staticFile(plan.video)} style={fill} />
      </AbsoluteFill>

      {sky ? (
        <AbsoluteFill
          style={{
            background: `linear-gradient(180deg, ${sky.color ?? 'rgba(8,10,16,1)'} 0%, transparent ${(sky.reach ?? 0.5) * 100}%)`,
            opacity: sky.strength ?? 0.6,
          }}
        />
      ) : null}

      {/* Behind the subject */}
      {headlines.filter((h) => behind(h.behind)).map((h, i) => (
        <Headline key={`hb${i}`} h={h} frame={frame} fps={fps} width={width} height={height} cam={cam} />
      ))}
      {stats.filter((s) => behind(s.behind)).map((s, i) => (
        <NeonStat key={`sb${i}`} s={s} frame={frame} fps={fps} height={height} />
      ))}

      {hasSubject ? (
        <AbsoluteFill style={camStyle}>
          <OffthreadVideo src={staticFile(plan.subject as string)} transparent muted style={fill} />
        </AbsoluteFill>
      ) : null}

      {/* In front of the subject */}
      {headlines.filter((h) => !behind(h.behind)).map((h, i) => (
        <Headline key={`hf${i}`} h={h} frame={frame} fps={fps} width={width} height={height} cam={cam} />
      ))}
      {stats.filter((s) => !behind(s.behind)).map((s, i) => (
        <NeonStat key={`sf${i}`} s={s} frame={frame} fps={fps} height={height} />
      ))}
      {stats.map((s, i) => (
        <ProgressBar key={`pb${i}`} s={s} frame={frame} fps={fps} height={height} />
      ))}
      {(plan.strikes ?? []).map((s, i) => (
        <StrikeLabel key={`st${i}`} s={s} frame={frame} fps={fps} height={height} />
      ))}
      {(plan.pills ?? []).map((p, i) => {
        const pp =
          p.anchor === 'head'
            ? {...p, items: p.items.map((it) => ({...it, x: head.x / width + it.x, y: head.y / height + it.y}))}
            : p;
        return <PillGroup key={`pl${i}`} p={pp} frame={frame} fps={fps} width={width} height={height} />;
      })}
      {(plan.chips ?? []).map((c, i) => (
        <ChipList key={`ch${i}`} c={c} frame={frame} fps={fps} width={width} height={height} />
      ))}
      {(plan.cards ?? []).map((c, i) => {
        const cw = c.w ?? (c.kind === 'comment' ? 560 : c.kind === 'timeline' ? 420 : c.kind === 'subscribe' ? 470 : 380);
        const ch = c.kind === 'comment' ? 230 : c.kind === 'timeline' || c.kind === 'wave' ? 190 : 110;
        const p = clampBox(at(c.anchor, c.x, c.y), cw, ch);
        return <FloatCard key={`cd${i}`} c={c} frame={frame} fps={fps} left={p.left} top={p.top} />;
      })}
      {(plan.doodles ?? []).map((d, i) => {
        const ds = d.size ?? 140;
        const p = clampBox(at(d.anchor, d.x, d.y), ds, ds);
        return <DoodleMark key={`dd${i}`} d={d} frame={frame} fps={fps} left={p.left} top={p.top} />;
      })}
      <Captions plan={plan} frame={frame} fps={fps} height={height} hidden={hidden} />

      <GlitchLayer g={glitch} frame={frame} camStyle={camStyle} width={width} height={height} />

      {/* Soft vignette + white bloom */}
      {plan.vignette === false ? null : (
        <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.28) 100%)'}} />
      )}
      <AbsoluteFill style={{backgroundColor: '#FFFFFF', opacity: 0.6 * flash}} />
      {/* Film-burn style overlay transitions: screen-blended, peak lands on the cut */}
      {(plan.burns ?? []).map((b, i) => {
        const from = Math.max(0, Math.round((b.at - b.peak) * fps));
        // Exact clip length (minus 1 frame safety): a shorter clip would otherwise freeze on its last frame.
        const len = Math.max(2, Math.floor((b.len ?? 0.8) * fps) - 1);
        const local = frame - from;
        const fadeOut = local < len - 4 ? 1 : Math.max(0, (len - local) / 4);
        return (
          <Sequence key={`burn${i}`} from={from} durationInFrames={len} layout="none">
            <AbsoluteFill style={{mixBlendMode: 'screen', opacity: (b.opacity ?? 1) * fadeOut}}>
              <OffthreadVideo src={staticFile(b.src)} volume={b.vol ?? 0.6} style={fill} />
            </AbsoluteFill>
          </Sequence>
        );
      })}
      {diss > 0.01 ? (
        <AbsoluteFill
          style={{
            background:
              `radial-gradient(ellipse at 85% 15%, ${COLORS.glowFar} 0%, transparent 55%), radial-gradient(ellipse at 10% 90%, rgba(255,255,255,0.3) 0%, transparent 50%)`,
            opacity: diss,
            mixBlendMode: 'screen',
          }}
        />
      ) : null}

      {/* Sound design */}
      {events.sfx.map((s, i) => (
        <Sequence key={`sfx${i}`} from={Math.round(s.at * fps)} durationInFrames={Math.round(2 * fps)} layout="none">
          <Audio src={staticFile(`sfx/${s.name}.wav`)} volume={(s.vol ?? 1) * master} />
        </Sequence>
      ))}
      {plan.music ? (
        <Audio
          src={staticFile(plan.music.src)}
          loop
          volume={(f) => {
            // Duck under speech: full level in pauses, ~55 % while a word is being spoken (smoothed ±0.15 s).
            const tt = f / fps;
            const talking = plan.words.some((w) => tt > w.start - 0.15 && tt < w.end + 0.15);
            return (plan.music?.volume ?? 0.12) * (talking ? 0.55 : 1);
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

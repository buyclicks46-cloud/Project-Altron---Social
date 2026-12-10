import type {GradientName} from './style';

export type Word = {text: string; start: number; end: number};

export type LineStyle =
  | 'serif' // Playfair 700
  | 'serifItalic' // Playfair 700 italic
  | 'serifCaps' // Playfair 500 uppercase
  | 'sansLight' // Inter 300 italic (lead-in / tail words)
  | 'sans' // Inter 500 italic
  | 'sansBoldItalic' // Inter 800 italic (punch)
  | 'sansBlack' // Inter 900 upright, tight ("Zoom Out")
  | 'caps' // Inter 800 uppercase
  | 'impact' // Anton, uppercase, condensed: giant knock-out words behind the head ("ATTENTION")
  | 'script'; // Yellowtail handwritten accent ("In", "Don't")

/** focus = de-blur (calm), slam = drops in big with 3D tilt + motion blur (hits),
 *  type = typewriter per letter, pop = springy scale-in (small labels). */
export type LineAnim =
  | 'focus'
  | 'slam'
  | 'type'
  | 'pop'
  | 'rise' // smooth (v5): masked rise-up from below with blur, 14 f, no overshoot
  | 'words'; // smooth (v5): words reveal one by one (0.11 s apart), each rising + de-blurring

export type HeadlineLine = {
  text: string;
  style: LineStyle;
  size: number; // px at 1080 (short side)
  gradient?: GradientName; // 'yellow' | 'yellowSolid' | 'white' | 'cream'
  glow?: boolean; // default: true for yellow
  dx?: number; // horizontal offset px
  dy?: number; // vertical offset px: negative lifts a script/lead word onto the big word's top-left corner
  rot?: number; // tilt in degrees (script accents −8…−4)
  anim?: LineAnim; // default 'focus' (or the headline's anim)
  delay?: number; // seconds after headline start (default index * 0.13)
};

export type Anchor = 'frame' | 'head';

export type Headline = {
  start: number;
  end: number;
  /** frame anchor: y = top of the stack (0..1 of height). head anchor: y = offset from the
   *  TOP OF THE HEAD on screen (negative = above; e.g. -0.16 puts a 1-line impact word so the hair covers its bottom). */
  y: number;
  x?: number; // frame anchor: centre x 0..1 (default 0.5); head anchor: offset from head x (default 0)
  anchor?: Anchor; // 'head' = follows the head (head tracking) and the camera zoom
  lines: HeadlineLine[];
  anim?: LineAnim; // default anim for all lines
  behind?: boolean; // default true (behind the subject)
  shake?: boolean; // add a camera shake when the first slam lands (auto SFX: impact)
};

export type Stat = {
  start: number;
  end: number;
  value: string;
  countTo?: number;
  prefix?: string;
  suffix?: string;
  y: number; // TOP of the number. Keep it high: the head may cover only the lower ~25% of it
  size?: number;
  behind?: boolean;
  bar?: number;
};

export type PillItem = {text: string; x: number; y: number; delay?: number};
export type Pills = {start: number; end: number; items: PillItem[]; anchor?: Anchor; ring?: string};

export type Chips = {start: number; end: number; x: number; y: number; items: {text: string; at: number}[]};

export type Strike = {start: number; end: number; text: string; y: number; size?: number; strikeAt?: number};

export type IconName =
  | 'scissors' | 'sparkle' | 'zoom' | 'text' | 'transition' | 'sound' | 'bolt' | 'rupee' | 'check' | 'x' | 'play' | 'bell' | 'ai';

/** Floating 3D card (white-glow border, glass). kinds:
 *  label = icon + title (+ sub); timeline = mini editing-timeline graphic; wave = animated audio bars;
 *  subscribe = button that a cursor clicks at clickAt. */
export type Card = {
  start: number;
  end: number;
  x: number; // frame anchor: centre x 0..1; head anchor: offset from head centre (0..1 of width)
  y: number; // frame anchor: centre y 0..1; head anchor: offset from head centre (0..1 of height)
  anchor?: Anchor;
  /** comment = IG-style comment box that types `title` (e.g. "SKILL"), taps send at clickAt, then posts it with a heart. */
  kind?: 'label' | 'timeline' | 'wave' | 'subscribe' | 'comment';
  title?: string;
  sub?: string;
  icon?: IconName;
  w?: number; // px (default by kind)
  rot?: number; // resting tilt in degrees
  from?: 'left' | 'right' | 'bottom'; // 3D swing-in direction
  clickAt?: number; // subscribe: when the cursor clicks
};

export type Doodle = {
  start: number;
  end: number;
  x: number;
  y: number;
  anchor?: Anchor;
  kind: 'x' | 'circle' | 'arrow' | 'underline' | 'sparkle' | 'question' | 'burst';
  size?: number; // px
  rot?: number;
  color?: 'yellow' | 'white';
};

export type Shot = {
  start: number;
  end: number;
  from: number;
  to: number;
  fx?: number;
  fy?: number;
  follow?: boolean; // zoom origin follows the tracked face (head tracking camera)
  snap?: boolean;
};

export type Punch = {at: number; scale: number; dur?: number; hold?: number; release?: number};
export type Shake = {at: number; amp?: number; dur?: number; rot?: number};
export type Whip = {at: number; dir?: 1 | -1; dur?: number};
export type Glitch = {at: number; dur?: number};
export type Grade = {start: number; end: number; filter: string};
export type Sfx = {at: number; name: string; vol?: number};
/** Smooth premium transition (v5): blur + scale dissolve with a soft light leak, no glitch. */
export type Dissolve = {at: number; dur?: number};

export type Plan = {
  fps: number;
  width: number;
  height: number;
  durationInSeconds: number;
  video: string;
  subject?: string;
  grade?: string;
  grades?: Grade[]; // timed grade overrides (e.g. a "night" look after a flash)
  words: Word[];
  captions?: {y?: number; emphasis?: string[]; enabled?: boolean; size?: number};
  shots: Shot[];
  punches?: Punch[];
  shakes?: Shake[];
  whips?: Whip[];
  glitches?: Glitch[];
  flashes?: {at: number}[];
  headlines?: Headline[];
  stats?: Stat[];
  pills?: Pills[];
  chips?: Chips[];
  strikes?: Strike[];
  cards?: Card[];
  doodles?: Doodle[];
  /** Dark gradient over the BACKGROUND only (between base video and text; the person cut-out stays
   *  bright) so white/yellow text reads on a white sky or wall. strength 0..1, reach = how far down (0..1). */
  skyOverlay?: {strength?: number; reach?: number; color?: string};
  /** Hook-style zoom-out reveal (user's own reel): starts ~2× on the face with heavy blur and pulls
   *  out to the shot's framing over `dur` (default 0.5 s). */
  zoomOuts?: {at: number; from?: number; dur?: number}[];
  /** Platform safe zone: cards/doodles are clamped inside it so IG/YouTube UI never covers them.
   *  Defaults (9:16): x 0.05–0.84, y 0.115–0.72 (top = the 220 px Reels top bar, conductor/references/formats.json). */
  safe?: {left?: number; right?: number; top?: number; bottom?: number};
  /** 'energy' (v4, default): slams, shakes, glitches. 'smooth' (v5, premium): no shake/glitch,
   *  rise/words text, blur dissolves, premium sound kit, softer camera. */
  mode?: 'energy' | 'smooth';
  sfxKit?: 'energy' | 'premium'; // default follows mode
  dissolves?: Dissolve[];
  sfx?: Sfx[]; // explicit extra sound effects
  sfxAuto?: boolean; // default true: derive SFX from edit events
  sfxVolume?: number; // master SFX gain (default 1)
  music?: {src: string; volume?: number}; // optional music bed in public/
  /** Real cut points in the rough cut (from scripts/find_cuts.py). Each gets a soft settle
   *  (5 frames: +2.5 % scale easing back, light blur) so jump cuts never feel like glitches.
   *  Put shot boundaries on these times too, alternating zoom levels. */
  cuts?: number[];
  /** Overlay transition clips (e.g. the user's film-burn pack, yellow-tinted) in public/, blended with
   *  'screen' so black is transparent. `peak` = seconds into the clip where it's brightest; it lands on `at`
   *  (use a real cut). The clip's own audio plays at `vol`. */
  /** `len` = clip length in seconds (REQUIRED in practice: the Sequence is cut to exactly this, with a
   *  4-frame fade-out, because a video that ends early freezes on its last frame until the Sequence ends). */
  burns?: {at: number; src: string; peak: number; len?: number; vol?: number; opacity?: number}[];
  vignette?: boolean; // default true
};

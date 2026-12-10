import {continueRender, delayRender, staticFile} from 'remotion';
import {getAvailableFonts} from '@remotion/google-fonts';
import brandJson from './brand.json';

type Brand = {
  fonts: {impact: string; script: string; sans: string; serif: string};
  localFonts?: {family: string; file: string; weight?: string; style?: string}[];
};
const brand = brandJson as unknown as Brand;

/** Weights each role would like; only the ones the font actually has get loaded. */
const WANT: Record<keyof Brand['fonts'], string[]> = {
  impact: ['400', '700', '800', '900'],
  script: ['400', '700'],
  sans: ['300', '400', '500', '600', '800', '900'],
  serif: ['500', '700'],
};

const localNames = new Set((brand.localFonts ?? []).map((f) => f.family.toLowerCase()));
const catalog = getAvailableFonts();

const loadGoogle = async (family: string, want: string[]) => {
  const entry = catalog.find((f) => f.fontFamily.toLowerCase() === family.toLowerCase());
  if (!entry) {
    console.warn(`Font "${family}" is not on Google Fonts: add its file to brand.localFonts (public/fonts/...).`);
    return;
  }
  const mod = await entry.load();
  const info = mod.getInfo();
  const waits: Promise<unknown>[] = [];
  for (const style of Object.keys(info.fonts)) {
    const has = Object.keys(info.fonts[style]);
    const weights = want.filter((w) => has.includes(w));
    const use = weights.length ? weights : has.slice(0, 1);
    const subsets = info.subsets.includes('latin') ? ['latin'] : info.subsets.slice(0, 1);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = mod.loadFont(style as any, {weights: use as any, subsets: subsets as any, ignoreTooManyRequestsWarning: true});
    waits.push(res.waitUntilDone());
  }
  await Promise.all(waits);
};

const handle = delayRender('Loading brand fonts');
(async () => {
  for (const f of brand.localFonts ?? []) {
    try {
      const face = new FontFace(f.family, `url(${staticFile(f.file)})`, {weight: f.weight ?? '100 900', style: f.style ?? 'normal'});
      await face.load();
      document.fonts.add(face);
    } catch (e) {
      console.warn(`Could not load local font ${f.family} from ${f.file}`);
    }
  }
  const roles = Object.keys(brand.fonts) as (keyof Brand['fonts'])[];
  const fams = new Map<string, string[]>();
  for (const r of roles) {
    const fam = brand.fonts[r];
    if (!fam || localNames.has(fam.toLowerCase())) continue;
    fams.set(fam, Array.from(new Set([...(fams.get(fam) ?? []), ...WANT[r]])));
  }
  await Promise.all(Array.from(fams.entries()).map(([fam, w]) => loadGoogle(fam, w).catch((e) => console.warn(String(e)))));
  continueRender(handle);
})();

const stack = (name: string, fallback: string) => `"${name}", ${fallback}`;
export const FONT = {
  impact: stack(brand.fonts.impact, 'Impact, "Arial Narrow", sans-serif'),
  script: stack(brand.fonts.script, '"Brush Script MT", cursive'),
  sans: stack(brand.fonts.sans, 'Inter, Arial, sans-serif'),
  serif: stack(brand.fonts.serif, 'Georgia, serif'),
};

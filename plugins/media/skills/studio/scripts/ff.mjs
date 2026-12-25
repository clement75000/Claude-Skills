// Shared by the studio scripts: ffmpeg/ffprobe discovery, a strict runner, and brand paths.
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

function findFfmpeg() {
  if (process.env.FFMPEG) return process.env.FFMPEG;
  try {
    return execFileSync('where', ['ffmpeg'], { encoding: 'utf8' }).split(/\r?\n/)[0].trim();
  } catch {
    /* best effort */
  }
  const pkgs = join(process.env.LOCALAPPDATA ?? '', 'Microsoft', 'WinGet', 'Packages');
  for (const d of existsSync(pkgs) ? readdirSync(pkgs) : [])
    if (d.startsWith('Gyan.FFmpeg'))
      for (const b of readdirSync(join(pkgs, d))) {
        const exe = join(pkgs, d, b, 'bin', 'ffmpeg.exe');
        if (existsSync(exe)) return exe;
      }
  throw new Error('ffmpeg not found: winget install --id Gyan.FFmpeg -e');
}

export const FFMPEG = findFfmpeg();
export const FFPROBE = FFMPEG.replace(/ffmpeg(\.exe)?$/, (_, ext) => `ffprobe${ext ?? ''}`);

/** Runs ffmpeg quietly; throws on failure. */
export function run(args) {
  const r = spawnSync(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-y', ...args], {
    stdio: 'inherit',
  });
  if (r.status !== 0) throw new Error(`ffmpeg failed: ${args.join(' ').slice(0, 240)}`);
}

/** Duration of a media file, in seconds. */
export function duration(file) {
  return Number(
    execFileSync(FFPROBE, [
      '-v',
      'error',
      '-show_entries',
      'format=duration',
      '-of',
      'csv=p=0',
      file,
    ])
      .toString()
      .trim(),
  );
}

/** A path as drawtext/textfile wants it on Windows (C\:/…). */
export const esc = (p) => p.replaceAll('\\', '/').replace(/^([A-Za-z]):/, '$1\\:');

const here = dirname(fileURLToPath(import.meta.url));
export const PRODUCTS_DIR = resolve(here, '..', 'products');

/**
 * The product the media is about, picked from MEDIA_PRODUCT (a folder name under products/ or
 * a path to a folder with a brand.json), else from the current repository's folder name
 * (Remote-Cockpit → remote-cockpit). Each product folder holds brand.json, the logo and brand.md.
 */
export function productDir() {
  const wanted = process.env.MEDIA_PRODUCT ?? basename(process.cwd()).toLowerCase();
  const known = readdirSync(PRODUCTS_DIR);
  if (existsSync(join(wanted, 'brand.json'))) return resolve(wanted);
  if (known.includes(wanted)) return join(PRODUCTS_DIR, wanted);
  throw new Error(
    `media product "${wanted}" unknown: run from the product's repository or set MEDIA_PRODUCT to one of ${known.join(', ')}`,
  );
}

const brandDir = productDir();
const brand = JSON.parse(readFileSync(join(brandDir, 'brand.json'), 'utf8'));
export const BRAND = {
  name: brand.name,
  dir: brandDir,
  logo: join(brandDir, brand.logo),
  /** The one accent colour of headlines and labels (Remote Cockpit's aircraft yellow). */
  yellow: brand.accent,
  frame: brand.frame,
  /** Optional, for the title and end screens: the route line, the button, the sea (light, dark). */
  route: brand.route,
  button: brand.button,
  sea: brand.sea,
};
export const FONTS = {
  black: 'C\\:/Windows/Fonts/seguibl.ttf',
  bold: 'C\\:/Windows/Fonts/segoeuib.ttf',
  semi: 'C\\:/Windows/Fonts/seguisb.ttf',
  title: 'C\\:/Windows/Fonts/bahnschrift.ttf',
  text: 'C\\:/Windows/Fonts/segoeui.ttf',
};

/**
 * Camera cuts in a video (seconds, the pts of the new camera's first frame): frames whose scene
 * score jumps, i.e. the simulator switching view. Over CUT_SURE it always counts; over CUT_LOW only
 * when it stands out from the frames around it, because a change between two skies scores low and
 * fast motion scores high on many frames in a row. Computed once per file (a 192×108 pass) and
 * cached next to it as <file>.cuts.json.
 */
const CUT_SURE = 0.45;
const CUT_LOW = 0.28;
export function sceneCuts(file) {
  const cache = `${file}.cuts.json`;
  const rule = `${CUT_SURE}/${CUT_LOW}`;
  if (existsSync(cache)) {
    const c = JSON.parse(readFileSync(cache, 'utf8'));
    if (c.rule === rule && c.size === statSync(file).size) return c.cuts;
  }
  console.log(`camera cuts: scanning ${file} (once, cached)…`);
  const r = spawnSync(
    FFMPEG,
    [
      ...['-hide_banner', '-loglevel', 'error', '-hwaccel', 'auto', '-i', file, '-an', '-vf'],
      "scale=192:108:flags=area,format=gray,select='gte(scene,0)',metadata=print:key=lavfi.scene_score:file=-",
      ...['-f', 'null', '-'],
    ],
    { encoding: 'utf8', maxBuffer: 1 << 29 },
  );
  if (r.status !== 0) throw new Error(`scene scan failed: ${file}`);
  const cuts = pickCuts(
    [...r.stdout.matchAll(/pts_time:([\d.]+)\s+lavfi\.scene_score=([\d.]+)/g)].map((m) => [
      Number(m[1]),
      Number(m[2]),
    ]),
  );
  writeFileSync(cache, JSON.stringify({ rule, size: statSync(file).size, cuts }));
  return cuts;
}

/** The cuts in per-frame scene scores [[time, score], …]. */
export function pickCuts(scores) {
  return scores
    .filter(([, score], i) => {
      if (score > CUT_SURE) return true;
      if (score < CUT_LOW) return false;
      // The 3rd highest around it: a neighbour or two may be the other half of a double cut.
      const near = [...scores.slice(Math.max(0, i - 8), i), ...scores.slice(i + 1, i + 9)];
      const third = near.map(([, v]) => v).sort((x, y) => y - x)[2] ?? 0;
      return score > 2 * third + 0.05;
    })
    .map(([t]) => t);
}

/**
 * [a, b] split at the camera cuts inside it, each part ending one frame before the next camera:
 * a part that ran to the cut itself would show that camera for one frame, a flash.
 */
export function splitAtCuts(cuts, a, b, frame = 1 / 30) {
  const near = (t) => cuts.some((c) => Math.abs(c - t) < frame / 2);
  const edges = [a, ...cuts.filter((t) => t > a + 0.02 && t < b - 0.02), b];
  return edges.slice(0, -1).map((s, i) => {
    const e = edges[i + 1];
    return { in: s, out: near(e) ? e - frame : e };
  });
}

/**
 * The parts of [a, b] (source seconds) to keep so that no shot lasts under `min` seconds on screen
 * (at `speed`): the range is split at camera cuts and shots shorter than `min` are dropped. An edge
 * that continues straight into the neighbouring clip (openStart / openEnd) is not a cut: a shot
 * touching it goes on in the next clip and is measured as long enough.
 * Returns [{ in, out }] in source seconds, adjacent kept shots merged, and the dropped pieces.
 */
export function keepShots(
  cuts,
  a,
  b,
  { speed = 1, min = 1, openStart = false, openEnd = false } = {},
) {
  const inside = cuts.filter((t) => t > a + 0.02 && t < b - 0.02);
  const edges = [a, ...inside, b];
  const keep = [];
  const dropped = [];
  for (let j = 0; j < edges.length - 1; j++) {
    const s = edges[j];
    const e = edges[j + 1];
    const open = (j === 0 && openStart) || (j === edges.length - 2 && openEnd);
    if ((e - s) / speed < min && !open) dropped.push([s, e]);
    else if (keep.length && Math.abs(keep.at(-1).out - s) < 1e-6) keep.at(-1).out = e;
    else keep.push({ in: s, out: e });
  }
  return { keep, dropped };
}

/** Command-line option value, or the fallback. */
export const opt = (name, fallback) => {
  const i = process.argv.indexOf(name);
  return i > 0 ? process.argv[i + 1] : fallback;
};

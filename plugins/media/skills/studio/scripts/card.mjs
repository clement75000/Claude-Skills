// Branded image from a spec: a YouTube thumbnail, a social card, a Reddit or Discord image.
// Layout (scaled to any size): background shot, dark gradient on the text side, headline in two
// lines (white, then brand yellow), a sub line, an optional framed inset (an app screenshot) at
// the bottom left, and the product's logo top right (products/<product>, see ff.mjs).
//
//   node card.mjs <spec.json>
//
// spec: { "out": "publish/thumbnail.png",          // relative to the spec's folder
//         "size": "1280x720",                     // 1280x720 YouTube · 1200x630 link card · 1080x1080 square
//         "background": { "file": "video/92/game.mkv", "at": 1272,     // video + time, or an image
//                         "crop": [0, 0.1, 0.8, 0.9] },              // optional window (zoom, pan)
//         "headline": ["LFPG → LFLL", "FULL FLIGHT"],      // route or place, never a phase
//         "sub": "REMOTE COCKPIT · MSFS · FLYBYWIRE A32NX",
//         "inset": { "file": "video/92/app.mkv", "at": 900, "crop": [0.43, 0.32, 0.87, 0.78] },  // x0,y0,x1,y1 fractions
//         "logo": true }
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { BRAND, FONTS, esc, run } from './ff.mjs';

const specFile = resolve(process.argv[2] ?? '');
const spec = JSON.parse(readFileSync(specFile, 'utf8'));
const base = dirname(specFile);
const out = resolve(base, spec.out ?? 'card.png');
const work = join(dirname(out), '.card');
mkdirSync(work, { recursive: true });
const [W, H] = (spec.size ?? '1280x720').split('x').map(Number);
const u = W / 1280; // layout unit: 1 at YouTube size

/** One frame of a video, or an image, as input args. */
const source = (s) =>
  s.at !== undefined
    ? ['-ss', String(s.at), '-i', resolve(base, s.file)]
    : ['-i', resolve(base, s.file)];

const inputs = [...source(spec.background)];
const lines = (spec.headline ?? []).slice(0, 2);
// One grid: the same margin on all four sides; every element's visible edge sits on it. Metrics
// measured on renders (upper-case text): Segoe UI Black cap height 0.71 em, left side bearing
// 0.075 em, ≈ 0.62 em per character; Segoe UI Bold 30 px: cap 21 px, bearing 3 px. drawtext's y
// is the cap top for upper-case text.
const m = Math.round(48 * u);
const logoSize = spec.logo === false ? 0 : Math.round(150 * u);
const gutter = Math.round(32 * u); // between the headline and the logo
// The headline fills the width left beside the logo, up to 84 px at 1280 (bigger crowds the subject).
const longest = Math.max(1, ...lines.map((l) => [...l].length));
const room = W - 2 * m - logoSize - gutter;
const fs = Math.round(Math.min(84 * u, room / (0.66 * longest)));
const cap = Math.round(0.71 * fs);
const gap = Math.round(0.34 * fs); // between headline lines, and before the sub line
const subFs = Math.round(30 * u);
const subCap = Math.round(0.71 * subFs);
const lineY = (i) => m + i * (cap + gap);
const subY = lineY(lines.length - 1) + cap + gap;
const textBottom = spec.sub ? subY + subCap : lineY(lines.length - 1) + cap;
// "background": { …, "crop": [x0, y0, x1, y1] } (fractions): the window of the shot to use, to
// zoom in and move the aircraft centre-right, clear of the headline and the inset.
const bgc = spec.background.crop;
const bgCrop = bgc
  ? `crop=iw*${bgc[2] - bgc[0]}:ih*${bgc[3] - bgc[1]}:iw*${bgc[0]}:ih*${bgc[1]},`
  : '';
let graph =
  // setpts: a seek into a screencast (variable frame rate) can land after t=0, and overlay would
  // then write the background alone; both inputs start at 0.
  `[0:v]setpts=PTS-STARTPTS,${bgCrop}scale=${W}:${H}:force_original_aspect_ratio=increase,crop=${W}:${H},setsar=1[bg];` +
  `gradients=s=${W}x${H}:c0=0x000000C0:c1=0x00000000:x0=0:y0=0:x1=${Math.round(W * 0.6)}:y1=0:d=1,format=rgba[grad];` +
  `[bg][grad]overlay=0:0[l0]`;
let last = 'l0';
let n = 1;
if (spec.inset) {
  inputs.push(...source(spec.inset));
  const [x0, y0, x1, y1] = spec.inset.crop ?? [0, 0, 1, 1];
  const b = Math.max(4, Math.round(6 * u));
  // Framed, its outer edge on the margin (left, bottom), below the text block with a clear gap,
  // never wider than 34 % of the card (the subject is usually centre-right).
  const iw = Math.floor((0.34 * W - 2 * b) / 2) * 2;
  const ih = Math.max(40, Math.floor((H - m - (textBottom + 2 * gap) - 2 * b) / 2) * 2);
  graph +=
    `;[${n}:v]setpts=PTS-STARTPTS,crop=iw*${x1 - x0}:ih*${y1 - y0}:iw*${x0}:ih*${y0},` +
    `scale=${iw}:${ih}:force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2,` +
    `pad=iw+${2 * b}:ih+${2 * b}:${b}:${b}:color=${BRAND.frame}[inset]` +
    `;[${last}][inset]overlay=${m}:H-h-${m}[l1]`;
  last = 'l1';
  n++;
}
if (spec.logo !== false) {
  inputs.push('-i', BRAND.logo);
  // The logo's rounded square is drawn ~3 % inside its image: shift it so the visible edges sit on
  // the margin, its top level with the headline's cap top.
  const inset = Math.round(0.03 * logoSize);
  graph += `;[${n}:v]scale=${logoSize}:${logoSize}[logo];[${last}][logo]overlay=W-w-${m - inset}:${m}[l2]`;
  last = 'l2';
  n++;
}
// drawtext expands its text: "%" starts a sequence (a bare "%" fails with "Stray %") and "\"
// escapes the next character. Escape both so the headline and sub line print as written.
const text = (i, t) => {
  const f = join(work, `t${i}.txt`);
  writeFileSync(f, t.replace(/[\\%]/g, '\\$&'));
  return esc(f);
};
const draws = lines.map(
  (l, i) =>
    `drawtext=fontfile='${FONTS.black}':textfile='${text(i, l)}':fontsize=${fs}:fontcolor=${i === 0 ? 'white' : BRAND.yellow}:x=${m - Math.round(0.075 * fs)}:y=${lineY(i)}:shadowcolor=black@0.7:shadowx=${Math.round(4 * u)}:shadowy=${Math.round(4 * u)}`,
);
if (spec.sub)
  draws.push(
    `drawtext=fontfile='${FONTS.bold}':textfile='${text(9, spec.sub)}':fontsize=${subFs}:fontcolor=white:x=${m - Math.round(0.1 * subFs)}:y=${subY}:shadowcolor=black@0.8:shadowx=2:shadowy=2`,
  );
graph += `;[${last}]${draws.length ? draws.join(',') : 'null'}[v]`;
run([...inputs, '-filter_complex', graph, '-map', '[v]', '-frames:v', '1', out]);
console.log(`card ${W}x${H} → ${out}`);

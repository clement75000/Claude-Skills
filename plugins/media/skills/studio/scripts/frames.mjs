// Full-resolution stills from a video: screenshots for a flightsim.to gallery, a Reddit image
// post, a card background. Times in seconds (or m:ss).
//
//   node frames.mjs <video> <t> [<t> …] [--out <dir>]   → <dir>/still-<t>.png
import { mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { run } from './ff.mjs';

const args = process.argv.slice(2);
const outIdx = args.indexOf('--out');
const outDir = outIdx >= 0 ? args.splice(outIdx, 2)[1] : null;
const [first, ...rest] = args;
const video = resolve(first ?? '');
const out = resolve(outDir ?? join(dirname(video), 'stills'));
const seconds = (t) =>
  t.includes(':') ? t.split(':').reduce((s, x) => s * 60 + Number(x), 0) : Number(t);
const times = rest.map(seconds);
mkdirSync(out, { recursive: true });
for (const t of times) {
  const file = join(out, `still-${String(Math.round(t)).padStart(5, '0')}.png`);
  run(['-ss', String(t), '-i', video, '-frames:v', '1', file]);
  console.log(file);
}

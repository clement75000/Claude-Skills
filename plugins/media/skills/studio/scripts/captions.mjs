// Burned-in quote captions: a small accent label over a quoted line in a soft box, faded in and
// out. Made for a voice the viewer must follow over music (the captain's PA in a short or a
// highlight); placed in the band every platform keeps clear.
//
//   node captions.mjs <video> <captions.json> --out <file>
//
// captions.json:
// { "items": [ { "from": 4.9, "to": 7.6, "label": "CAPTAIN", "text": "“Welcome aboard…”" },
//              { "from": 78.2, "to": 83.9, "label": "A320 CALLOUTS", "text": "50 · 40 · 30 · 20 · RETARD" } ],
//   "y": 1300,          // optional: the label's top, px (default: vertical 1300, landscape 60)
//   "size": 54 }        // optional: the quote's size, px (default: vertical 54, landscape 44)
//
// Times are the video's. "text" may hold "\n" for a second line (centred). Keep each item on screen
// at least 2 s and on the words it quotes: find them with speech.mjs, and keep the quote exact.
// The video is re-encoded (NVENC, cq 21); the audio is copied.
import { execFileSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { BRAND, FFPROBE, FONTS, esc, opt, run } from './ff.mjs';

const [video, specFile] = process.argv.slice(2);
const out = opt('--out');
if (!video || !specFile || !out) {
  console.log('node captions.mjs <video> <captions.json> --out <file>');
  process.exit(1);
}
const spec = JSON.parse(readFileSync(specFile, 'utf8'));
const [w, h] = execFileSync(FFPROBE, ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video])
  .toString().trim().split(',').map(Number);
const vertical = h > w;
const size = spec.size ?? (vertical ? 54 : 44);
const labelSize = Math.round(size * (vertical ? 0.74 : 0.68));
const y = spec.y ?? (vertical ? 1300 : 60);
const border = Math.round(size * 0.37);
const qy = y + Math.round(labelSize * 1.25) + border + Math.round(size * 0.2); // the box clears the label
const accent = `0x${String(BRAND.yellow).replace(/^0x|#/i, '')}`;

const work = join(dirname(resolve(out)), '.captions');
mkdirSync(work, { recursive: true });
const filters = [];
spec.items.forEach((c, i) => {
  if (!(c.to > c.from)) throw new Error(`caption ${i}: "to" must be after "from"`);
  const fade = Math.min(0.15, (c.to - c.from) / 4);
  const alpha = `if(lt(t,${c.from}+${fade}),(t-${c.from})/${fade},if(gt(t,${c.to}-${fade}),(${c.to}-t)/${fade},1))`;
  const when = `alpha='${alpha}':enable='between(t,${c.from},${c.to})'`;
  const shadow = 'shadowcolor=black@0.8:shadowx=3:shadowy=3';
  if (c.label) {
    const lf = join(work, `l${i}.txt`);
    writeFileSync(lf, c.label);
    filters.push(`drawtext=fontfile='${FONTS.bold}':textfile='${esc(lf)}':fontsize=${labelSize}:fontcolor=${accent}:x=(w-tw)/2:y=${y}:${shadow}:${when}`);
  }
  const tf = join(work, `t${i}.txt`);
  writeFileSync(tf, c.text);
  filters.push(`drawtext=fontfile='${FONTS.semi}':textfile='${esc(tf)}':fontsize=${size}:fontcolor=white:x=(w-tw)/2:y=${qy}:` +
    `line_spacing=${Math.round(size * 0.19)}:text_align=center:box=1:boxcolor=black@0.42:boxborderw=${border}:${shadow}:${when}`);
});
const filterFile = join(work, 'filter.txt');
writeFileSync(filterFile, filters.join(',\n'));
run(['-i', video, '-/vf', filterFile, '-c:v', 'h264_nvenc', '-preset', 'p6', '-cq', '21', '-pix_fmt', 'yuv420p', '-c:a', 'copy', out]);
console.log(`${spec.items.length} caption(s) → ${out}`);

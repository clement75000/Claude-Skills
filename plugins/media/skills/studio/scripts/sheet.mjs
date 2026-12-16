// Contact sheets of a video to choose shots: one frame every --every seconds (default 30), each
// stamped with its time, 6×6 per sheet. Read the PNGs to find the intro, outro and thumbnail shots.
//
//   node sheet.mjs <video> [--every 30] [--out <dir>]   → <dir>/sheet-1.png, sheet-2.png…
import { mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { FONTS, duration, opt, run } from './ff.mjs';

const video = resolve(process.argv[2] ?? '');
const every = Number(opt('--every', '30'));
const out = resolve(opt('--out', join(dirname(video), 'sheets')));
mkdirSync(out, { recursive: true });
const sheets = Math.ceil(duration(video) / every / 36);
run([
  '-i',
  video,
  '-vf',
  `fps=1/${every},scale=320:-1,drawtext=fontfile='${FONTS.bold.replace('segoeuib', 'consola')}':text='%{pts\\:hms}':x=4:y=4:fontsize=18:fontcolor=yellow:box=1:boxcolor=black,tile=6x6`,
  '-frames:v',
  String(sheets),
  join(out, 'sheet-%d.png'),
]);
console.log(`${sheets} sheet(s), one frame every ${every} s → ${out}`);

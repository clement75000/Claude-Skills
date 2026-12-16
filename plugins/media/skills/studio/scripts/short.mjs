// Vertical short (YouTube Shorts, TikTok, Reels): 1080×1920, hard cuts, game sound.
//
//   node short.mjs <project dir> <short.json> [--out short.mp4]
//
// Two layouts per clip:
//   "split" (default): a header (yellow label + one or two white lines), the game cropped to
//            1080×640, and the app below it at full width (from video/<take>/app.mkv, aligned with
//            marks.jsonl). For moments where the app is in use.
//   "full":  the game cropped to a 9:16 column (centred on "x", 0–1 of the width) and scaled to
//            fill the screen, with a big title. For exterior shots: the hook and the closing shot.
// Text stays inside the platforms' safe zone (below the top 130 px, above the bottom ~330 px,
// clear of the right-hand buttons for the important parts).
//
// spec: { "out": "short.mp4",
//         "clips": [
//           { "seg": "91-full-flight", "in": 31, "out": 35, "layout": "full", "x": 0.42,
//             "title": "MUNICH → LYON", "sub": "A320NEO · NIGHT FLIGHT" },
//           { "seg": "91-full-flight", "in": 503, "out": 509, "label": "PUSHBACK",
//             "text": "Brakes off, tug speed\nset from the tablet" } ] }
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { BRAND, FONTS, esc, keepShots, opt, run, sceneCuts } from './ff.mjs';

const project = resolve(process.argv[2] ?? '');
const spec = JSON.parse(readFileSync(resolve(process.argv[3] ?? ''), 'utf8'));
const out = resolve(project, opt('--out', spec.out ?? 'short.mp4'));
const work = join(project, 'edit', 'short');
mkdirSync(work, { recursive: true });

const W = 1080;
const H = 1920;
const BG = '0x0C1013';
const GAME = { y: 350, h: 640 };
const APP = { y: 1012, w: 920 };

// marks.jsonl: the app recording's start relative to the game's, per take.
const marks = new Map();
const marksFile = join(project, 'marks.jsonl');
if (existsSync(marksFile))
  for (const line of readFileSync(marksFile, 'utf8').split(/\r?\n/).filter(Boolean)) {
    const m = JSON.parse(line);
    if (m.step) marks.set(m.step, m);
  }
const appOffset = (seg) => {
  const m = marks.get(seg);
  return m?.gameStartMs ? ((m.appStartMs ?? m.startMs) - m.gameStartMs) / 1000 : 0;
};

// drawtext expands "%" and "\": escape both so text prints as written.
let nText = 0;
const textFile = (t) => {
  const f = join(work, `t${nText++}.txt`);
  writeFileSync(f, t.replace(/[\\%]/g, '\\$&'));
  return esc(f);
};
const draw = (font, t, size, color, y, extra = '') =>
  `drawtext=fontfile='${font}':textfile='${textFile(t)}':fontsize=${size}:fontcolor=${color}` +
  `:x=(w-tw)/2:y=${y}:line_spacing=${Math.round(size * 0.18)}:text_align=center` +
  `:shadowcolor=black@0.75:shadowx=3:shadowy=3${extra}`;

// One step, one shot: a clip that runs across a camera change of the simulator is trimmed to its
// longest shot, so no shot under a second (spec.minShot) flashes past at either end.
const cutCache = new Map();
const clips = (spec.clips ?? []).map((c, i) => {
  const game = join(project, 'segments', `${c.seg}.game.mp4`);
  if (!cutCache.has(game)) cutCache.set(game, sceneCuts(game));
  const { keep } = keepShots(cutCache.get(game), c.in, c.out, { min: spec.minShot ?? 1 });
  if (!keep.length) throw new Error(`clip ${i} (${c.seg} ${c.in}-${c.out}): no shot of a second`);
  const best = keep.reduce((x, y) => (y.out - y.in > x.out - x.in ? y : x));
  if (best.in > c.in + 0.01 || best.out < c.out - 0.01)
    console.log(
      `clip ${i}: camera change, trimmed ${c.in}-${c.out} → ${best.in.toFixed(2)}-${best.out.toFixed(2)}`,
    );
  return { ...c, in: Number(best.in.toFixed(2)), out: Number(best.out.toFixed(2)) };
});
const parts = [];
clips.forEach((c, i) => {
  const dur = c.out - c.in;
  const game = join(project, 'segments', `${c.seg}.game.mp4`);
  const fade = `afade=t=in:d=0.08,afade=t=out:st=${(dur - 0.12).toFixed(2)}:d=0.12`;
  const inputs = ['-ss', String(c.in), '-t', String(dur), '-i', game];
  let graph;
  if (c.layout === 'full') {
    // A 608×1080 column of the 1920×1080 game, centred on x, scaled to 1080×1920.
    const cw = 608;
    const cx = Math.max(0, Math.min(1920 - cw, Math.round((c.x ?? 0.5) * 1920 - cw / 2)));
    const draws = [];
    if (c.title) draws.push(draw(FONTS.black, c.title.toUpperCase(), 112, 'white', 230));
    if (c.sub) draws.push(draw(FONTS.bold, c.sub.toUpperCase(), 44, BRAND.yellow, 375));
    if (c.text) draws.push(draw(FONTS.bold, c.text, 46, 'white', c.textY ?? 1420));
    // Darken the top so the title reads over a bright sky or apron.
    graph =
      `[0:v]fps=30,crop=${cw}:1080:${cx}:0,scale=${W}:${H}:flags=lanczos,setsar=1[bg]` +
      `;gradients=s=${W}x${H}:c0=0x000000B0:c1=0x00000000:x0=0:y0=0:x1=0:y1=760:d=${dur}:r=30,format=rgba[gr]` +
      `;[bg][gr]overlay=0:0:shortest=1${draws.length ? ',' + draws.join(',') : ''}[v]`;
  } else {
    const app = join(project, 'video', c.seg, 'app.mkv');
    inputs.push('-ss', String(c.in - appOffset(c.seg)), '-t', String(dur), '-i', app);
    const gw = Math.round((1920 * GAME.h) / 1080 / 2) * 2;
    const gx = Math.max(0, Math.min(gw - W, Math.round((c.x ?? 0.5) * gw - W / 2)));
    const b = 4;
    const draws = [];
    if (c.label) draws.push(draw(FONTS.bold, c.label.toUpperCase(), 40, BRAND.yellow, 150));
    if (c.text) draws.push(draw(FONTS.black, c.text, 54, 'white', 205));
    graph =
      `color=c=${BG}:s=${W}x${H}:r=30:d=${dur}[base]` +
      `;[0:v]fps=30,scale=${gw}:${GAME.h},crop=${W}:${GAME.h}:${gx}:0,setsar=1[g]` +
      `;[1:v]fps=30,scale=${APP.w}:-2,pad=iw+${2 * b}:ih+${2 * b}:${b}:${b}:color=${BRAND.frame},setsar=1[a]` +
      `;[2:v]scale=84:84[logo]` +
      `;[base][g]overlay=0:${GAME.y}:shortest=1[l1]` +
      `;[l1][a]overlay=(W-w)/2:${APP.y}:eof_action=repeat[l2]` +
      `;[l2][logo]overlay=(W-w)/2:${APP.y + 680}` +
      `${draws.length ? ',' + draws.join(',') : ''}[v]`;
    inputs.push('-i', BRAND.logo);
  }
  const part = join(work, `p${String(i).padStart(2, '0')}.mp4`);
  run([
    ...inputs,
    '-filter_complex',
    graph,
    '-map',
    '[v]',
    '-map',
    '0:a',
    '-af',
    fade,
    '-t',
    String(dur),
    '-c:v',
    'h264_nvenc',
    '-preset',
    'p5',
    '-cq',
    '20',
    '-pix_fmt',
    'yuv420p',
    '-r',
    '30',
    '-c:a',
    'aac',
    '-b:a',
    '192k',
    '-ar',
    '48000',
    '-ac',
    '2',
    part,
  ]);
  parts.push(part);
  console.log(`clip ${i} ${c.seg} ${c.in}-${c.out} (${dur} s) ${c.layout ?? 'split'}`);
});

const list = join(work, 'list.txt');
writeFileSync(list, parts.map((p) => `file '${p.replaceAll('\\', '/')}'`).join('\n'));
run(['-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out]);
const total = clips.reduce((s, c) => s + c.out - c.in, 0);
console.log(`short ${W}x${H}, ${total} s → ${out}`);

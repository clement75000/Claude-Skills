// Vertical short (YouTube Shorts, TikTok, Reels): 1080×1920, game sound, a soft join between clips.
//
//   node short.mjs <project dir> <short.json> [--out short.mp4]
//   node short.mjs grid <project dir> <short.json>
//            framing sheets, no video: edit/short/grid-NN.png per "full" clip, its frames at 10,
//            50 and 90 % with a 100 px grid (source pixels) to read the aircraft's box, and once
//            "subject" is set, that box (green) and the window the short will show (white).
//
// Two layouts per clip:
//   "split" (default): a header (yellow label + one or two white lines), the game cropped to
//            1080×640, and the app below it at full width (from video/<take>/app.mkv, aligned with
//            marks.jsonl). For moments where the app is in use.
//   "full":  the game filling the screen. The opening shot has a big "title" at the top with "sub"
//            under it; every other shot a caption at the lower left: "label", a small line in the
//            accent colour, and "text", one or two large lines (short-caption.mjs; "\n" breaks a
//            line, else it wraps by itself). Framed by its subject, so the aircraft is always whole:
//            "subject": [x0, y0, x1, y1], the aircraft's box in source pixels (wingtip to wingtip,
//            fin to wheels) over the whole clip, read on the grid sheet. If it fits in a 9:16
//            column with a margin, the column is centred on it and scaled to fill the screen;
//            if not (a side view, a wide aircraft, a pass across the frame), a wider window, at
//            most the whole frame, is shown as a band across the middle over a blurred, dimmed
//            copy of the column. A "full" clip without "subject" is refused.
// A short has only one inside sequence, app or cockpit (references/flight-cut.md): neighbouring
// "split" clips count as one, and so does a cockpit view shown "full" when it is marked
// "inside": true. A second sequence is refused ("maxInside" in the spec changes the limit). The
// cold open is two shots of ~2 s: a first clip over 2.5 s gets a note.
// Text stays inside the platforms' safe zone (below the top 130 px, above the bottom ~330 px,
// clear of the right-hand buttons for the important parts).
//
// spec: { "out": "short.mp4",
//         "transition": 0.3,   // the dissolve at each join, seconds; clips overlap by that much
//         "accent": "0xFFC21A",  // the captions' bar and small line; default: the product's accent
//         "clips": [
//           { "seg": "91-full-flight", "in": 31, "out": 33, "layout": "full",
//             "subject": [690, 380, 1240, 640],
//             "title": "MUNICH → LYON", "sub": "A320NEO · NIGHT FLIGHT" },
//           { "seg": "91-full-flight", "in": 420, "out": 425, "layout": "full",
//             "subject": [400, 380, 1130, 650],
//             "label": "MUNICH TO LYON", "text": "One runway,\nsomewhere ahead" },
//           { "seg": "91-full-flight", "in": 503, "out": 509, "label": "PUSHBACK",
//             "text": "Brakes off, tug speed\nset from the tablet" } ] }
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { BRAND, FONTS, esc, keepShots, opt, run, sceneCuts, splitAtCuts } from './ff.mjs';
import { FPS, joinFrames, joinSoft, timeline } from './join.mjs';
import { drawCaptions } from './short-caption.mjs';

const gridMode = process.argv[2] === 'grid';
const argv = gridMode ? process.argv.slice(1) : process.argv;
const project = resolve(argv[2] ?? '');
const spec = JSON.parse(readFileSync(resolve(argv[3] ?? ''), 'utf8'));
const out = resolve(project, opt('--out', spec.out ?? 'short.mp4'));
const work = join(project, 'edit', 'short');
mkdirSync(work, { recursive: true });

const W = 1080;
const H = 1920;
const BG = '0x0C1013';
const GAME = { y: 350, h: 640 };
const SRC = { w: 1920, h: 1080 };
const COLUMN = 608; // a 9:16 column of the 1080-high game
const FILL = 0.86; // at most this share of the window's width is aircraft (never cut a wingtip)
const APP = { y: 1012, w: 920 };

// Only one inside sequence (app or cockpit), and a fast cold open: checked before any work.
const isInside = (c) => c.layout !== 'full' || c.inside === true;
const sequences = (spec.clips ?? []).filter((c, i, all) => isInside(c) && !(i && isInside(all[i - 1])));
const maxInside = spec.maxInside ?? 1;
if (sequences.length > maxInside)
  throw new Error(
    `${sequences.length} inside sequences (app or cockpit), at most ${maxInside} in a short: ` +
      sequences.map((c) => `${c.seg} ${c.in}-${c.out}`).join(', ') +
      '. Keep the one the story needs and show exteriors for the others.',
  );
const first = spec.clips?.[0];
if (first && first.out - first.in > 2.5)
  console.log(
    `NOTE the first shot lasts ${(first.out - first.in).toFixed(1)} s: open on two shots of ~2 s, so the first 3 s catch the viewer`,
  );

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
  // Split at the camera changes, each part ending a frame before the next camera.
  const parts = keep.flatMap((r) => splitAtCuts(cutCache.get(game), r.in, r.out));
  const best = parts.reduce((x, y) => (y.out - y.in > x.out - x.in ? y : x));
  if (best.in > c.in + 0.01 || best.out < c.out - 0.01)
    console.log(
      `clip ${i}: camera change, trimmed ${c.in}-${c.out} → ${best.in.toFixed(2)}-${best.out.toFixed(2)}`,
    );
  const n = Math.floor((best.out - best.in) * FPS + 0.01);
  const start = Math.max(0, Math.round(best.in * FPS) / FPS - 0.008);
  return { ...c, n, in: Number(start.toFixed(3)), out: Number((start + n / FPS).toFixed(3)) };
});
// Where the subject is, which window of the game a "full" clip shows, and how.
//   column: a COLUMN-wide, full-height window centred on the subject, scaled to fill 1080×1920;
//   band:   a wider, full-height window (as wide as the subject needs, at most the whole frame),
//           scaled to 1080 wide and centred vertically over the blurred column.
const even = (n) => Math.round(n / 2) * 2;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
function framing(c, i) {
  const s = c.subject;
  if (!Array.isArray(s) || s.length !== 4 || !(s[2] > s[0] && s[3] > s[1]))
    throw new Error(
      `clip ${i} (${c.seg} ${c.in}-${c.out}): a "full" clip needs "subject": [x0, y0, x1, y1], ` +
        `the aircraft's box in source pixels over the whole clip. Read it on ` +
        `\`node short.mjs grid <project> <short.json>\`.`,
    );
  const [x0, y0, x1, y1] = s;
  const cx = (x0 + x1) / 2;
  const need = (x1 - x0) / FILL;
  const notes = [];
  if (x0 < 0 || x1 > SRC.w || y0 < 0 || y1 > SRC.h)
    notes.push('the subject runs off the source frame: trim the clip to where it is whole');
  if (need <= COLUMN) {
    const wx = clamp(Math.round(cx - COLUMN / 2), 0, SRC.w - COLUMN);
    return { mode: 'column', w: COLUMN, x: wx, notes };
  }
  const w = even(Math.min(SRC.w, need));
  const wx = clamp(Math.round(cx - w / 2), 0, SRC.w - w);
  if (need > SRC.w) notes.push('the subject is wider than the frame allows a margin for: the whole frame is shown');
  return { mode: 'band', w, x: wx, h: even((W * SRC.h) / w), col: clamp(Math.round(cx - COLUMN / 2), 0, SRC.w - COLUMN), notes };
}

const describe = (c, i, f) =>
  `clip ${i}: ${f.mode} ${f.w}×${SRC.h} at x ${f.x}, subject ${c.subject[2] - c.subject[0]} px ` +
  `(${Math.round(((c.subject[2] - c.subject[0]) / f.w) * 100)} % of the window)` +
  (f.mode === 'band' ? `, band ${W}×${f.h}` : '') +
  f.notes.map((n) => `\n  NOTE ${n}`).join('');

if (gridMode) {
  // One sheet per "full" clip: 10, 50 and 90 % of it, half size, grid in source pixels.
  const lines = [];
  for (let x = 0; x < SRC.w; x += 100)
    lines.push(`drawbox=x=${x}:y=0:w=2:h=ih:color=${x % 500 ? 'yellow' : 'red'}@0.8:t=fill`);
  for (let y = 0; y < SRC.h; y += 100) lines.push(`drawbox=x=0:y=${y}:w=iw:h=2:color=cyan@0.8:t=fill`);
  for (let x = 0; x < SRC.w; x += 100)
    lines.push(`drawtext=fontfile='${FONTS.bold}':text='${x}':x=${x + 4}:y=4:fontsize=40:fontcolor=red:box=1:boxcolor=black@0.5`);
  for (let y = 100; y < SRC.h; y += 100)
    lines.push(`drawtext=fontfile='${FONTS.bold}':text='${y}':x=4:y=${y + 4}:fontsize=40:fontcolor=cyan:box=1:boxcolor=black@0.5`);
  let n = 0;
  clips.forEach((c, i) => {
    if (c.layout !== 'full') return;
    const game = join(project, 'segments', `${c.seg}.game.mp4`);
    let f = null;
    try {
      f = framing(c, i);
    } catch {
      /* no subject yet: the sheet is for measuring it */
    }
    const marks = f
      ? [
          `drawbox=x=${f.x}:y=0:w=${f.w}:h=${SRC.h}:color=white:t=8`,
          `drawbox=x=${c.subject[0]}:y=${c.subject[1]}:w=${c.subject[2] - c.subject[0]}:h=${c.subject[3] - c.subject[1]}:color=lime:t=6`,
        ]
      : [];
    const dur = c.out - c.in;
    const ins = [];
    [0.1, 0.5, 0.9].forEach((p) => ins.push('-ss', (c.in + dur * p).toFixed(2), '-i', game));
    const graph =
      [0, 1, 2]
        .map(
          (k) =>
            `[${k}:v]scale=${SRC.w}:${SRC.h},${[...lines, ...marks].join(',')},` +
            `drawtext=fontfile='${FONTS.bold}':text='clip ${i}   ${(c.in + dur * [0.1, 0.5, 0.9][k]).toFixed(2)} s':x=w-tw-20:y=h-th-20:fontsize=48:fontcolor=white:box=1:boxcolor=black@0.6,` +
            `scale=${SRC.w / 2}:-2[f${k}]`,
        )
        .join(';') + ';[f0][f1][f2]vstack=inputs=3[v]';
    const out = join(work, `grid-${String(i).padStart(2, '0')}.png`);
    run([...ins, '-filter_complex', graph, '-map', '[v]', '-frames:v', '1', out]);
    console.log(`${out}\n  ${f ? describe(c, i, f) : 'no subject yet: read its box on this sheet'}`);
    n++;
  });
  console.log(`${n} framing sheet(s) in ${work}`);
  process.exit(0);
}

// Refuse an unframed "full" clip before encoding anything.
const frames = clips.map((c, i) => (c.layout === 'full' ? framing({ ...c }, i) : null));
const captions = clips.map((c, i) =>
  c.layout === 'full' && (c.label || c.text)
    ? {
        file: join(work, `caption-${String(i).padStart(2, '0')}.png`),
        label: c.label,
        text: c.text,
        accent: spec.accent ?? BRAND.yellow,
      }
    : null,
);
await drawCaptions(captions.filter(Boolean));
const parts = [];
clips.forEach((c, i) => {
  const dur = c.n / FPS;
  const game = join(project, 'segments', `${c.seg}.game.mp4`);
  // The joins crossfade the sound; only the first and last clips fade from and to silence.
  const fade = [
    'anull',
    ...(i === 0 ? ['afade=t=in:d=0.08'] : []),
    ...(i === clips.length - 1 ? [`afade=t=out:st=${(dur - 0.12).toFixed(2)}:d=0.12`] : []),
  ].join(',');
  const inputs = ['-ss', String(c.in), '-t', String(dur), '-i', game];
  let graph;
  if (c.layout === 'full') {
    const f = frames[i];
    console.log(describe(c, i, f));
    const draws = [];
    if (c.title) draws.push(draw(FONTS.black, c.title.toUpperCase(), 112, 'white', 230));
    if (c.sub) draws.push(draw(FONTS.bold, c.sub.toUpperCase(), 44, BRAND.yellow, 375));
    // Darken the top so the title reads over a bright sky or apron.
    // column: the window itself fills the screen. band: the wider window across the middle,
    // over the column blurred and dimmed, so the aircraft is whole and the screen still full.
    const pic =
      f.mode === 'column'
        ? `[0:v]fps=30,crop=${f.w}:${SRC.h}:${f.x}:0,scale=${W}:${H}:flags=lanczos,setsar=1[bg]`
        : `[0:v]fps=30,split[m][b]` +
          `;[b]crop=${COLUMN}:${SRC.h}:${f.col}:0,scale=${W}:${H},boxblur=24:2,eq=brightness=-0.12:saturation=0.85,setsar=1[fill]` +
          `;[m]crop=${f.w}:${SRC.h}:${f.x}:0,scale=${W}:${f.h}:flags=lanczos,setsar=1[band]` +
          `;[fill][band]overlay=0:(H-h)/2[bg]`;
    graph =
      pic +
      `;gradients=s=${W}x${H}:c0=0x000000B0:c1=0x00000000:x0=0:y0=0:x1=0:y1=760:d=${dur}:r=30,format=rgba[gr]` +
      `;[bg][gr]overlay=0:0:shortest=1${draws.length ? ',' + draws.join(',') : ''}`;
    if (captions[i]) {
      // It comes in once the dissolve is mostly over; on the first shot it is there from frame 0.
      inputs.push('-loop', '1', '-framerate', '30', '-t', String(dur), '-i', captions[i].file);
      graph +=
        `[pic];[1:v]format=rgba${i ? ',fade=in:st=0.2:d=0.25:alpha=1' : ''}[cap]` +
        `;[pic][cap]overlay=0:0:eof_action=repeat`;
    }
    graph += '[v]';
  } else {
    const app = join(project, 'video', c.seg, 'app.mkv');
    inputs.push('-ss', String(c.in - appOffset(c.seg)), '-t', String(dur), '-i', app);
    const gw = Math.round((1920 * GAME.h) / 1080 / 2) * 2;
    const sx = c.subject ? (c.subject[0] + c.subject[2]) / 2 / SRC.w : (c.x ?? 0.5);
    const gx = Math.max(0, Math.min(gw - W, Math.round(sx * gw - W / 2)));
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
    '16',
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
  console.log(`clip ${i} ${c.seg} ${c.in}-${c.out} (${dur.toFixed(1)} s) ${c.layout ?? 'split'}`);
});

const items = clips.map((c, k) => ({
  file: parts[k],
  n: c.n,
  join: k ? { type: 'fade', n: joinFrames(spec.transition ?? 0.3, clips[k - 1].n, c.n) } : undefined,
}));
await joinSoft(items, out, work);
const { starts, total } = timeline(items);
clips.forEach((c, k) => console.log(`at ${(starts[k] / FPS).toFixed(2)} s: clip ${k}`));
console.log(`short ${W}x${H}, ${(total / FPS).toFixed(2)} s → ${out}`);

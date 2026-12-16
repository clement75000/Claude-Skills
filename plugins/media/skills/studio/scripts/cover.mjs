// Vertical cover (1080×1920) for a short: YouTube Shorts thumbnail, TikTok / Reels cover.
// Same top block on every cover so a set reads as one brand: the logo, a yellow line (what the
// tablet does in the shot, or a branding line), REMOTE COCKPIT, and the tagline. All text sits in
// the centre band that feeds and grids crop to: YouTube's Shorts grid shows ~2:3 (y 150–1770),
// feeds 3:4 (y 240–1680). The logo too: at the top of the frame it was cut in half on YouTube.
//
//   node cover.mjs <spec.json>
//
// spec: { "out": "publish/short-cover-1.png",            // relative to the spec's folder
//         "line": "ATC TAXI ROUTE ON THE AIRPORT MAP",
//         "title": "REMOTE COCKPIT",                     // optional, default: the product name
//         "tagline": "TABLET COMPANION FOR THE FLYBYWIRE A32NX",   // optional
//         "layout": "full" | "card" | "split",
//         "game": { "file": "segments/91-full-flight.game.mp4", "at": 668, "x": 0.5,
//                   "zoom": 0.6, "y": 0.66,          // full: a wider shot in a band (aircraft whole)
//                   "crop": [x0, y0, x1, y1] },      // split: a 16:9 window of the shot (fractions)
//         "app":  { "file": "video/91-full-flight/app.mkv", "at": 670.3, "crop": [466, 120, 578, 600] } }
//
// full:  the game cropped to a 9:16 column around x (0–1 of the width), darkened at the top.
// card:  the same column blurred and dimmed, with the app (or the crop of it, in px: x, y, w, h)
//        framed at 900 px wide in the middle: the airport map, a page of the app.
// split: the game at full width (1080×520, the middle of the 16:9 frame) under the text, the whole app framed below it.
// "at" is seconds into the file; for app.mkv use the segment time minus appOffset (see SKILL.md).
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { BRAND, FONTS, esc, run } from './ff.mjs';

const specFile = resolve(process.argv[2] ?? '');
const spec = JSON.parse(readFileSync(specFile, 'utf8'));
const base = dirname(specFile);
const out = resolve(base, spec.out ?? 'cover.png');
const work = join(dirname(out), '.card');
mkdirSync(work, { recursive: true });

// drawtext expands "%" and "\": escape both so text prints as written.
let n = 0;
const tf = (t) => {
  const f = join(work, `cover-${process.pid}-${n++}.txt`);
  writeFileSync(f, t.replace(/[\\%]/g, '\\$&'));
  return esc(f);
};
// Shrink a line until it fits ~90 % of the width (Segoe UI ≈ 0.62 em per upper-case glyph).
const fit = (t, size, em) => Math.min(size, Math.floor((0.9 * 1080) / (em * [...t].length)));
const draw = (font, t, size, color, y, sh = 4) =>
  `drawtext=fontfile='${font}':textfile='${tf(t)}':fontsize=${size}:fontcolor=${color}` +
  `:x=(w-tw)/2:y=${y}:shadowcolor=black@0.75:shadowx=${sh}:shadowy=${sh}`;

const line = (spec.line ?? '').toUpperCase();
const title = (spec.title ?? BRAND.name).toUpperCase();
const tagline = (spec.tagline ?? 'TABLET COMPANION FOR THE FLYBYWIRE A32NX').toUpperCase();
const text = [
  line && draw(FONTS.bold, line, fit(line, 46, 0.62), BRAND.yellow, 404),
  draw(FONTS.black, title, fit(title, 104, 0.68), 'white', 472, 5),
  tagline && draw(FONTS.bold, tagline, fit(tagline, 36, 0.62), 'white', 590, 3),
]
  .filter(Boolean)
  .join(',');

// A 9:16 column of the 1920×1080 game around x, from y 56 down (the sim's camera marker sits in
// the top rows), scaled to 1080×1920.
const column = (x = 0.5) => {
  const cx = Math.max(0, Math.min(1920 - 576, Math.round(x * 1920 - 288)));
  return `setpts=PTS-STARTPTS,crop=576:1024:${cx}:56,scale=1080:1920:flags=lanczos,setsar=1,drawbox=x=0:y=0:w=iw:h=70:color=black:t=fill`;
};
// "zoom" < 1 (full layout): a wider window of the game (576/zoom px of the 1920), sharp, in a
// band centred at "y" (0–1 of the height, default 0.66) over the same column blurred and dimmed,
// its top and bottom edges feathered: an aircraft wider than the 9:16 column fits whole.
const band = (x = 0.5, zoom = 1, y = 0.66) => {
  const cw = Math.min(1920, Math.round(576 / zoom / 2) * 2);
  const cx = Math.max(0, Math.min(1920 - cw, Math.round(x * 1920 - cw / 2)));
  const h = Math.round((1024 * 1080) / cw / 2) * 2;
  const top = Math.max(0, Math.min(1920 - h, Math.round(y * 1920 - h / 2)));
  const f = 90;
  return {
    graph:
      `setpts=PTS-STARTPTS,crop=${cw}:1024:${cx}:56,scale=1080:${h}:flags=lanczos,setsar=1,format=rgba,` +
      `geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='255*min(1,min(Y,H-1-Y)/${f})'`,
    top,
  };
};
const grad =
  'gradients=s=1080x1920:c0=0x000000C8:c1=0x00000000:x0=0:y0=0:x1=0:y1=1150:d=1,format=rgba';
const frame = (w) =>
  `scale=${w}:-2:flags=lanczos,pad=iw+12:ih+12:6:6:color=${BRAND.frame},setsar=1`;
const appCrop = (c) => (c ? `crop=${c[2]}:${c[3]}:${c[0]}:${c[1]},` : '');

const g = spec.game;
const a = spec.app;
const inputs = ['-ss', String(g.at), '-i', resolve(base, g.file)];
let graph;
switch (spec.layout ?? 'full') {
  case 'full':
    if ((g.zoom ?? 1) < 1) {
      const b = band(g.x, g.zoom, g.y);
      graph =
        `[0:v]split=2[s0][s1];[s0]${column(g.x)},boxblur=60:3,eq=brightness=-0.18[bl]` +
        `;[s1]${b.graph}[sharp];[bl][sharp]overlay=0:${b.top}[b0];${grad}[gr];[b0][gr]overlay=0:0[pre]`;
    } else graph = `[0:v]${column(g.x)}[bg];${grad}[gr];[bg][gr]overlay=0:0[pre]`;
    break;
  case 'card':
    inputs.push('-ss', String(a.at), '-i', resolve(base, a.file));
    graph =
      `[0:v]${column(g.x)},boxblur=12:2,eq=brightness=-0.12[bg];${grad}[gr];[bg][gr]overlay=0:0[b0]` +
      `;[1:v]setpts=PTS-STARTPTS,${appCrop(a.crop)}${frame(900)}[app]` +
      `;[b0][app]overlay=(W-w)/2:690[pre]`;
    break;
  case 'split':
    inputs.push('-ss', String(a.at), '-i', resolve(base, a.file));
    graph =
      `color=c=0x0C1013:s=1080x1920:d=1[base]` +
      `;[0:v]setpts=PTS-STARTPTS,${g.crop ? `crop=iw*${g.crop[2] - g.crop[0]}:ih*${g.crop[3] - g.crop[1]}:iw*${g.crop[0]}:ih*${g.crop[1]},` : ''}scale=1080:608:flags=lanczos,crop=1080:520,setsar=1[gm]` +
      `;[1:v]setpts=PTS-STARTPTS,${appCrop(a.crop)}${frame(960)}[app]` +
      `;[base][gm]overlay=0:668:shortest=1[b1];[b1][app]overlay=(W-w)/2:1206[pre]`;
    break;
  default:
    throw new Error(`layout must be full, card or split, not ${spec.layout}`);
}
const logoIn = inputs.filter((x) => x === '-i').length;
inputs.push('-i', BRAND.logo);
graph += `;[${logoIn}:v]scale=120:120[lg];[pre][lg]overlay=(W-w)/2:250,${text}[v]`;
run([...inputs, '-filter_complex', graph, '-map', '[v]', '-frames:v', '1', out]);
console.log(`cover 1080x1920 → ${out}`);

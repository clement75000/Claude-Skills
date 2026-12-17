// Every miniature from one spec: Shorts covers, YouTube thumbnails, link cards and squares, laid
// out by measured ink and checked in pixels.
//
//   node thumb.mjs <spec.json> [more specs…]     render each spec, then check it (exit 1 on a fault)
//   node thumb.mjs grid <video|image> [<t>] [--out <dir>]
//                                                the frame with a 100 px coordinate grid, to read
//                                                the subject's box: <dir or the file's>/<file>-grid-<t>.png
//
// Formats (spec "format"):
//   cover      1080×1920  stacked: lockup (logo + product name), headline, sub, picture below.
//                         Type and logo in the band every Shorts grid and feed shows (y 240–1680).
//   square     1080×1080  stacked, the same order, smaller.
//   thumbnail  1920×1080  side by side: headline top-left, logo top-right on the headline's cap top,
//                         inset bottom-left, the aircraft centre-right. Also writes a JPEG (q 2) to
//                         upload. The bottom-right corner stays clear (YouTube's duration badge).
//   card       1200×630   the thumbnail layout, for link previews.
//
// spec (paths relative to the spec's folder):
// { "format": "cover", "out": "../cover-1.png",
//   "picture": { "file": "../../video/91-full-flight/game.mkv", "at": 1778,
//                "subject": [410, 370, 1490, 720],   // the aircraft's box in the frame, px (`grid`)
//                "width": 0.88,                      // optional: subject width / canvas width
//                "at_xy": [0.5, 0.62],               // optional: subject centre, fractions of the canvas
//                "fill": [1600, 500, 1920, 1080],    // optional: frame window for the blurred backdrop
//                "trimTop": 56,                      // optional: rows dropped (the sim's camera marker)
//                "backdrop": true,                   // optional: the frame only as the blurred backdrop
//                "bleed": true },                    // side layouts: cover the canvas even if the subject moves
//                                                    // (default: cover it only when the subject stays put; false: never)
//   "headline": ["SUNSET", "ARRIVAL"],                // 2 lines: white, then the brand accent
//   "sub": "SKIATHOS · RUNWAY 01",
//   "caption": { "label": "CAPTAIN", "lines": ["“We’ve just reached", "our cruising altitude…”"] },
//   "inset": { "file": "../../video/91-full-flight/app.mkv", "at": 881.91,
//              "crop": [463, 128, 582, 585],         // x, y, w, h px of the app frame
//              "style": "tablet" | "frame" } }       // a device, or a flat framed screenshot
//
// How it lays out (the same on every miniature of a format, so a set reads as a series):
//   - type is drawn on a canvas; each line is placed by its measured ink (actualBoundingBox), so a
//     centred line is centred on its letters and a left-aligned line starts exactly on the margin;
//     lines are spaced cap height to cap height, whatever their letters;
//   - the headline has one size per format, shrunk only if a line would not fit;
//   - the picture is the frame scaled so the subject has the width asked, placed on its centre:
//     never scaled up on a cover or square, at most 1.1× on a thumbnail or card (sharpness); its
//     edges are feathered into a blurred, dimmed copy of the frame (or of "fill") behind it. On a
//     thumbnail or card the frame covers the whole canvas instead when that leaves the subject
//     where it was asked ("bleed"): a hard picture edge over the dark backdrop looks pasted on.
// The check renders the same page with the type only, on black, measures each row of ink and
// fails if a centred row is off centre by more than 1 px, a left-aligned row is off the margin by
// more than 1 px, or any ink leaves the safe area. It also writes <out>-check.png: the miniature at
// feed size and at 10 % (the readability test, references/thumbnails.md).
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { BRAND, FFMPEG, FFPROBE, FONTS, run } from './ff.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const hex = (c) => `#${String(c).replace(/^0x/i, '')}`;

const FORMATS = {
  cover: { W: 1080, H: 1920, layout: 'stack', top: 252, safe: [72, 240, 1008, 1680], head: 140, logo: 92, word: 44,
    sub: 34, gapLock: 78, width: 0.88, maxScale: 1, preview: 216 },
  square: { W: 1080, H: 1080, layout: 'stack', top: 64, safe: [64, 56, 1016, 1024], head: 100, logo: 64, word: 31,
    sub: 26, gapLock: 52, width: 0.8, maxScale: 1, preview: 320 },
  thumbnail: { W: 1920, H: 1080, layout: 'side', m: 72, head: 126, logo: 220, sub: 44, width: 0.5, maxScale: 1.1,
    preview: 320 },
  card: { W: 1200, H: 630, layout: 'side', m: 45, head: 79, logo: 138, sub: 28, width: 0.5, maxScale: 1.1, preview: 320 },
};

function probe(file) {
  const r = spawnSync(FFPROBE, ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
    '-of', 'csv=p=0', file], { encoding: 'utf8' });
  const [w, h] = r.stdout.trim().split(',').map(Number);
  if (!w || !h) throw new Error(`cannot read ${file}`);
  return { w, h };
}

/** One frame of a video (or an image) as a PNG in the work folder. */
function still(file, at, work, name) {
  const out = join(work, `${name}.png`);
  const isImage = /\.(png|jpe?g|webp)$/i.test(file);
  run([...(isImage ? [] : ['-ss', String(at ?? 0)]), '-i', file, '-frames:v', '1', out]);
  return out;
}

// --- The page ------------------------------------------------------------------------------------

const PAGE = String.raw`<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:__W__px;height:__H__px;overflow:hidden;background:#06090d}
.abs{position:absolute}
.fill{position:absolute;inset:-6%;background-size:cover;background-position:center;filter:blur(__BLUR__px) brightness(.55) saturate(1.15)}
.pic{position:absolute;filter:contrast(1.08) saturate(1.15)}
.tablet{position:absolute;background:#0C1013;border-radius:__TR__px;padding:__TP__px;box-shadow:0 36px 90px rgba(0,0,0,.65),0 0 0 2px rgba(226,231,235,.35)}
.framed{position:absolute;border:__FB__px solid __FRAME__;box-shadow:0 18px 50px rgba(0,0,0,.6)}
.screen{display:block;background-repeat:no-repeat}
canvas{position:absolute;left:0;top:0}
.tick{position:absolute;width:1px;height:1px;opacity:0;animation:t 1s linear forwards}@keyframes t{to{opacity:.01}}
__DEBUGCSS__
</style></head><body>__LAYERS__<canvas id="c" width="__W__" height="__H__"></canvas><img id="logo" src="__LOGO__" style="display:none"><div class="tick"></div>
<script>
const L = __L__, DEBUG = __DEBUG__;
const c = document.getElementById('c'), x = c.getContext('2d');
const F = (w, s) => w + ' ' + s + "px 'Segoe UI'";
function ink(t, w, s, ls) { x.font = F(w, s); x.letterSpacing = (ls || 0) + 'px'; const m = x.measureText(t);
  return { l: m.actualBoundingBoxLeft, r: m.actualBoundingBoxRight, w: m.actualBoundingBoxLeft + m.actualBoundingBoxRight }; }
function cap(w, s) { x.font = F(w, s); x.letterSpacing = '0px'; return x.measureText('H').actualBoundingBoxAscent; }
function shadow(b, dy, a) { if (DEBUG) { x.shadowColor = 'transparent'; return; } x.shadowColor = 'rgba(0,0,0,' + a + ')'; x.shadowBlur = b; x.shadowOffsetX = 0; x.shadowOffsetY = dy; }
// Draw t with its ink centred on cx (align 'c') or starting at cx (align 'l'); baseline y.
function text(t, w, s, ls, color, y, cx, align) { const k = ink(t, w, s, ls); x.font = F(w, s); x.letterSpacing = (ls || 0) + 'px';
  x.fillStyle = color; x.textAlign = 'left'; x.fillText(t, (align === 'l' ? cx : cx - k.w / 2) + k.l, y); return k; }
function fit(lines, w, s, ls, room) { while (s > 10 && Math.max(...lines.map(t => ink(t, w, s, ls).w)) > room) s -= 1; return s; }
function draw() {
  const W = L.W, A = L.accent, head = L.headline || [], rows = [];
  if (L.layout === 'stack') {
    const room = L.safe[2] - L.safe[0];
    // Lockup: the logo and the product name, centred together on their ink.
    const wm = ink(L.name, 900, L.word, Math.round(L.word * 0.07)), wc = cap(900, L.word);
    const gap = Math.round(L.logo * 0.26), gw = L.logo + gap + wm.w, gx = (W - gw) / 2;
    shadow(16, 3, .55);
    x.drawImage(document.getElementById('logo'), gx, L.top, L.logo, L.logo);
    x.font = F(900, L.word); x.letterSpacing = Math.round(L.word * 0.07) + 'px'; x.fillStyle = '#FFFFFF';
    x.fillText(L.name, gx + L.logo + gap + wm.l, L.top + L.logo / 2 + wc / 2);
    const s = fit(head, 900, L.head, 0, room), hc = cap(900, s);
    let base = L.top + L.logo + L.gapLock + hc;
    shadow(26, 6, .6);
    head.forEach((t, i) => { if (i) base += Math.round(s * 0.2) + hc; text(t, 900, s, 0, i ? A : '#FFFFFF', base, W / 2, 'c'); });
    if (L.sub) { const ls = Math.round(L.sub_ * 0.15), ss = fit([L.sub], 700, L.sub_, ls, room); base += Math.round(L.sub_ * 1.3) + cap(700, ss);
      shadow(12, 3, .7); text(L.sub, 700, ss, ls, 'rgba(255,255,255,.92)', base, W / 2, 'c'); }
    if (L.caption) caption(L.caption, L.captionBottom, W / 2);
  } else {
    // Side: the headline's ink starts on the margin; the logo's top is level with its cap top.
    const m = L.m, room = W - 2 * m - L.logo - Math.round(L.logo * 0.25);
    const s = fit(head, 900, L.head, 0, Math.min(room, W * 0.56)), hc = cap(900, s);
    let base = m + hc;
    shadow(26, 6, .6);
    head.forEach((t, i) => { if (i) base += Math.round(s * 0.22) + hc; text(t, 900, s, 0, i ? A : '#FFFFFF', base, m, 'l'); });
    if (L.sub) { const ls = Math.round(L.sub_ * 0.08), ss = fit([L.sub], 700, L.sub_, ls, W * 0.56); base += Math.round(L.sub_ * 0.9) + cap(700, ss);
      shadow(12, 3, .7); text(L.sub, 700, ss, ls, '#FFFFFF', base, m, 'l'); }
    if (!DEBUG) { shadow(20, 4, .5); x.drawImage(document.getElementById('logo'), W - m - L.logo, m, L.logo, L.logo); }
  }
}
function caption(cfg, bottom, cx) {
  const LS = Math.round(L.sub_ * 0.9), QS = Math.round(L.sub_ * 1.4), lc = cap(700, LS), qc = cap(600, QS);
  const qg = Math.round(QS * 0.62), px = Math.round(QS * 0.85), py = Math.round(QS * 0.7), lg = Math.round(QS * 0.55);
  const w = Math.max(ink(cfg.label, 700, LS, 4).w, ...cfg.lines.map(t => ink(t, 600, QS, 0).w)) + 2 * px;
  const h = py + lc + lg + qc * cfg.lines.length + qg * (cfg.lines.length - 1) + py, bx = cx - w / 2, by = bottom - h;
  x.shadowColor = 'transparent';
  if (!DEBUG) { x.fillStyle = 'rgba(0,0,0,.5)'; x.beginPath(); x.roundRect(bx, by, w, h, Math.round(QS * 0.45)); x.fill(); }
  let b = by + py + lc; shadow(8, 2, .7); text(cfg.label, 700, LS, 4, L.accent, b, cx, 'c');
  b += lg + qc; cfg.lines.forEach(t => { text(t, 600, QS, 0, '#FFFFFF', b, cx, 'c'); b += qg + qc; });
}
const logo = document.getElementById('logo');
(logo.complete ? Promise.resolve() : new Promise(r => logo.onload = r)).then(() => document.fonts.ready).then(draw);
</script></body></html>`;

const DEBUG_CSS = '.fill,.pic,.shade,.tablet,.framed{display:none!important}body{background:#000}';

function layers(f, L, pic, insetBox) {
  const out = [];
  if (pic) {
    out.push(`<div class="fill" style="background-image:url('${pic.fillUrl}')"></div>`);
    // The picture: scaled, placed, its edges feathered where they fall inside the canvas.
    const fe = (a, b) => `linear-gradient(${a},transparent 0,#000 ${b}%,#000 ${100 - b}%,transparent 100%)`;
    const masks = [];
    if (pic.y > 0 || pic.y + pic.h < f.H) masks.push(fe('to bottom', 14));
    if (pic.x > 0 || pic.x + pic.w < f.W) masks.push(fe('to right', 8));
    if (pic.backdrop) return [out[0], ...restLayers(f, insetBox)].join('\n');
    const mask = masks.length ? `-webkit-mask-image:${masks.join(',')};-webkit-mask-composite:source-in;` : '';
    out.push(`<img class="pic" src="${pic.url}" style="left:${pic.x}px;top:${pic.y}px;width:${pic.w}px;height:${pic.h}px;` +
      `object-fit:cover;object-position:0 ${-pic.trim * pic.s}px;${mask}">`);
  }
  out.push(...restLayers(f, insetBox));
  return out.join('\n');
}

function restLayers(f, insetBox) {
  const out = [];
  if (f.layout === 'stack') {
    out.push(`<div class="abs shade" style="inset:0;background:linear-gradient(to bottom,rgba(6,9,13,.82) 0,rgba(6,9,13,.6) ${Math.round(f.H * 0.22)}px,rgba(6,9,13,0) ${Math.round(f.H * 0.45)}px)"></div>`);
    out.push(`<div class="abs shade" style="inset:0;background:linear-gradient(to top,rgba(6,9,13,.55) 0,rgba(6,9,13,0) ${Math.round(f.H * 0.17)}px)"></div>`);
  } else {
    out.push(`<div class="abs shade" style="inset:0;background:linear-gradient(90deg,rgba(6,9,13,.9) 0%,rgba(6,9,13,.62) 34%,rgba(6,9,13,0) 60%)"></div>`);
  }
  if (insetBox) out.push(insetBox);
  return out;
}

function render(specFile) {
  const spec = JSON.parse(readFileSync(specFile, 'utf8'));
  const base = dirname(resolve(specFile));
  const f = FORMATS[spec.format];
  if (!f) throw new Error(`${specFile}: format must be one of ${Object.keys(FORMATS).join(', ')}`);
  const out = resolve(base, spec.out ?? `${basename(specFile, '.json')}.png`);
  const work = join(dirname(out), '.thumb', basename(out, extname(out)));
  mkdirSync(work, { recursive: true });
  const { W, H } = f;
  const notes = [];

  // Where the type ends (stack): measured after the first render; estimated here for placing the
  // picture region (cap ≈ 0.73 em for Segoe UI Black, 0.71 for Bold).
  const textBottom = f.layout === 'stack'
    ? f.top + f.logo + f.gapLock + 2 * Math.round(0.73 * f.head) + Math.round(f.head * 0.2) + Math.round(f.sub * 1.3) + Math.round(0.71 * f.sub)
    : 0;

  // The picture.
  let pic = null;
  if (spec.picture) {
    const p = spec.picture;
    const src = still(resolve(base, p.file), p.at, work, 'picture');
    const { w: sw, h: sh } = probe(src);
    const trim = p.trimTop ?? (/\.(png|jpe?g|webp)$/i.test(p.file) ? 0 : 56);
    const [x0, y0, x1, y1] = p.subject ?? [0, trim, sw, sh];
    let s = ((p.width ?? f.width) * W) / (x1 - x0);
    // Stack: the subject also has to fit the band under the type (90 % of its height).
    // (A caption takes the bottom of the band: its box ends 80 px above the safe edge and is ~230 px tall.)
    const band = f.layout === 'stack' ? [textBottom + 40, (spec.caption ? f.safe[3] - 310 : f.safe[3])] : [0, H];
    if (f.layout === 'stack') s = Math.min(s, (0.9 * (band[1] - band[0])) / (y1 - y0));
    if (s > f.maxScale) { notes.push(`subject scale capped at ${f.maxScale} (asked ${s.toFixed(2)}): choose a frame where it is bigger`); s = f.maxScale; }
    // Side layouts bleed: the frame covers the whole canvas, so no picture edge shows (a hard edge
    // over the dimmed backdrop reads as a pasted box). See "bleed" in the spec above.
    // If covering would move the subject's centre more than 4 % of the width or 8 % of the height
    // (into the type), the frame stays feathered instead.
    const [ax, ay] = p.at_xy ?? (f.layout === 'stack' ? [0.5, (band[0] + band[1]) / 2 / H] : [0.68, 0.56]);
    const cx = ax * W, cy = ay * H;
    const sx = (x0 + x1) / 2, sy = (y0 + y1) / 2;
    let px = Math.round(cx - sx * s), py = Math.round(cy - sy * s);
    if (f.layout === 'side' && p.bleed !== false) {
      const bs = Math.max(s, H / (sh - trim));
      const bx = Math.min(0, Math.max(Math.ceil(W - sw * bs), Math.round(cx - sx * bs)));
      const by = Math.min(Math.floor(-trim * bs), Math.max(Math.ceil(H - sh * bs), Math.round(cy - sy * bs)));
      const dx = Math.abs(bx + sx * bs - cx), dy = Math.abs(by + sy * bs - cy);
      if (p.bleed === true || (dx <= 0.04 * W && dy <= 0.08 * H)) { s = bs; px = bx; py = by; notes.push(`bleed: the frame covers the canvas (scale ${bs.toFixed(3)})`); }
      else notes.push(`no bleed: covering would move the subject ${Math.round(dx)}, ${Math.round(dy)} px; the frame stays feathered (a bigger subject box or another frame bleeds)`);
    }
    pic = { url: pathToFileURL(src).href, x: px, y: Math.round(py + trim * s), w: Math.round(sw * s), h: Math.round((sh - trim) * s), s, trim };
    const subj = [px + x0 * s, py + y0 * s, px + x1 * s, py + y1 * s].map(Math.round);
    pic.subject = subj;
    pic.backdrop = Boolean(p.backdrop);
    // The backdrop: the frame (or its "fill" window) blurred.
    if (p.fill) {
      const [a, b, c2, d] = p.fill;
      const fillPng = join(work, 'fill.png');
      run(['-i', src, '-vf', `crop=${c2 - a}:${d - b}:${a}:${b}`, fillPng]);
      pic.fillUrl = pathToFileURL(fillPng).href;
    } else pic.fillUrl = pic.url;
    notes.push(`picture scale ${s.toFixed(3)}, subject on canvas [${subj.join(', ')}]`);
    if (f.layout === 'stack' && (subj[1] < band[0] - 2 || subj[3] > (f.safe[3]))) notes.push('WARN subject leaves the band under the type');
    if (subj[0] < 0 || subj[2] > W) notes.push('WARN subject cut by the canvas edge');
  }

  // The inset (an app screen): a tablet or a framed screenshot.
  let insetBox = '';
  if (spec.inset) {
    const i = spec.inset;
    const src = still(resolve(base, i.file), i.at, work, 'inset');
    const { w: iw } = probe(src);
    const [cx0, cy0, cw, ch] = i.crop ?? [0, 0, iw, probe(src).h];
    const tablet = (i.style ?? (f.layout === 'stack' ? 'tablet' : 'frame')) === 'tablet';
    const outer = f.layout === 'stack' ? Math.round(W * 0.74) : Math.round(W * (i.width ?? 0.3));
    const pad = tablet ? Math.round(outer * 0.0275) : Math.round(outer * 0.012);
    const sw = outer - 2 * pad, s = sw / cw, shh = Math.round(ch * s);
    const left = f.layout === 'stack' ? Math.round((W - outer) / 2) : f.m;
    const top = f.layout === 'stack' ? Math.round(textBottom + 80) : H - f.m - shh - 2 * pad;
    const screen = `<div class="screen" style="width:${sw}px;height:${shh}px;border-radius:${tablet ? Math.round(pad * 1.1) : 0}px;` +
      `background-image:url('${pathToFileURL(src).href}');background-size:${(iw * s).toFixed(1)}px auto;background-position:${(-cx0 * s).toFixed(1)}px ${(-cy0 * s).toFixed(1)}px"></div>`;
    insetBox = tablet
      ? `<div class="tablet" style="left:${left}px;top:${top}px;padding:${pad}px">${screen}</div>`
      : `<div class="framed" style="left:${left}px;top:${top}px">${screen}</div>`;
    if (top + shh + 2 * pad > (f.safe?.[3] ?? H)) notes.push('WARN inset leaves the safe area');
  }

  const L = { ...f, sub_: f.sub, sub: spec.sub, headline: spec.headline, caption: spec.caption, name: BRAND.name.toUpperCase(),
    accent: hex(BRAND.yellow), captionBottom: (f.safe?.[3] ?? H) - 80 };
  const page = (debug) => PAGE.replaceAll('__W__', W).replaceAll('__H__', H)
    .replace('__BLUR__', Math.round(W * 0.035)).replace('__TR__', Math.round(W * 0.043)).replace('__TP__', Math.round(W * 0.02))
    .replace('__FB__', Math.max(3, Math.round(W / 320))).replace('__FRAME__', hex(BRAND.frame))
    .replace('__LOGO__', pathToFileURL(BRAND.logo).href)
    .replace('__LAYERS__', layers(f, L, pic, insetBox))
    .replace('__L__', JSON.stringify(L)).replace('__DEBUG__', String(debug)).replace('__DEBUGCSS__', debug ? DEBUG_CSS : '');
  const html = join(work, 'page.html');
  const dbg = join(work, 'page-debug.html');
  writeFileSync(html, page(false));
  writeFileSync(dbg, page(true));
  const png = extname(out).toLowerCase() === '.png' ? out : out.replace(/\.[^.]+$/, '.png');
  const dbgPng = join(work, 'debug.png');
  for (const [h, o] of [[html, png], [dbg, dbgPng]]) {
    const r = spawnSync(process.execPath, [join(here, 'graphic.mjs'), h, o, '--size', `${W}x${H}`], { encoding: 'utf8' });
    if (r.status !== 0) throw new Error(`graphic.mjs failed for ${h}: ${r.stderr || r.stdout}`);
  }
  if (spec.format === 'thumbnail') run(['-i', png, '-q:v', '2', png.replace(/\.png$/, '.jpg')]);
  // Feed size and 10 %, side by side: the readability test.
  const pv = f.preview, ten = Math.round(W * 0.1);
  run(['-i', png, '-filter_complex',
    `[0]split[a][b];[a]scale=${pv}:-2:flags=lanczos[p];[b]scale=${ten}:-2:flags=lanczos[t];` +
    `[p]pad=${pv + ten + 20}:ih:0:0:color=white[pp];[pp][t]overlay=${pv + 20}:0[v]`,
    '-map', '[v]', png.replace(/\.png$/, '-check.png')]);
  const faults = check(dbgPng, f, spec);
  console.log(`${spec.format} ${W}x${H} → ${png}`);
  for (const n of notes) console.log(`  ${n}`);
  for (const r of faults.report) console.log(`  ${r}`);
  return faults.errors;
}

/** Rows of ink on the text-only render, checked against the layout's rules. */
function check(png, f, spec) {
  const r = spawnSync(FFMPEG, ['-v', 'error', '-i', png, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], { maxBuffer: 1 << 27 });
  const { W, H } = f;
  const g = r.stdout;
  const on = (xx, yy) => g[yy * W + xx] > 40;
  const rowOn = new Array(H).fill(false);
  for (let yy = 0; yy < H; yy++) for (let xx = 0; xx < W; xx++) if (on(xx, yy)) { rowOn[yy] = true; break; }
  const bands = [];
  for (let yy = 0; yy < H; yy++) {
    if (!rowOn[yy]) continue;
    const s = yy;
    while (yy < H && rowOn.slice(yy, yy + 6).some(Boolean)) yy++;
    bands.push([s, yy - 1]);
  }
  const report = [];
  let errors = 0;
  const safe = f.safe ?? [f.m, f.m, W - f.m, H - f.m];
  let prev = null;
  for (const [a, b] of bands) {
    let l = W, rr = -1;
    for (let yy = a; yy <= b; yy++) for (let xx = 0; xx < W; xx++) if (on(xx, yy)) { if (xx < l) l = xx; if (xx > rr) rr = xx; }
    const err = f.layout === 'stack' ? (l - (W - 1 - rr)) / 2 : l - f.m;
    const bad = Math.abs(err) > 1 || l < safe[0] - 1 || rr > safe[2] + 1 || a < safe[1] - 1 || b > safe[3] + 1;
    if (bad) errors++;
    report.push(`${bad ? 'FAULT' : 'ok   '} ink y ${a}-${b}  x ${l}-${rr}  ${f.layout === 'stack' ? 'centre' : 'margin'} ${err >= 0 ? '+' : ''}${err.toFixed(1)}${prev === null ? '' : `  gap ${a - prev - 1}`}`);
    prev = b;
  }
  return { errors, report };
}

function grid(file, t, outDir) {
  const src = resolve(file);
  const out = join(outDir ? resolve(outDir) : dirname(src), `${basename(src, extname(src))}-grid-${t ?? 0}.png`);
  const { w, h } = probe(src);
  const lines = [];
  for (let xx = 0; xx < w; xx += 100) lines.push(`drawbox=x=${xx}:y=0:w=1:h=ih:color=${xx % 500 ? 'yellow' : 'red'}@0.8:t=fill`);
  for (let yy = 0; yy < h; yy += 100) lines.push(`drawbox=x=0:y=${yy}:w=iw:h=1:color=cyan@0.8:t=fill`);
  const labels = [];
  for (let xx = 0; xx < w; xx += 100) labels.push(`drawtext=fontfile='${FONTS.bold}':text='${xx}':x=${xx + 4}:y=4:fontsize=30:fontcolor=red:box=1:boxcolor=black@0.5`);
  for (let yy = 100; yy < h; yy += 100) labels.push(`drawtext=fontfile='${FONTS.bold}':text='${yy}':x=4:y=${yy + 4}:fontsize=30:fontcolor=cyan:box=1:boxcolor=black@0.5`);
  const isImage = /\.(png|jpe?g|webp)$/i.test(src);
  run([...(isImage ? [] : ['-ss', String(t ?? 0)]), '-i', src, '-frames:v', '1', '-vf', [...lines, ...labels].join(','), out]);
  console.log(`grid ${w}x${h} → ${out}`);
}

const args = process.argv.slice(2);
if (args[0] === 'grid') {
  const o = args.indexOf('--out');
  const rest = args.slice(1).filter((_, i) => o < 0 || (i !== o - 1 && i !== o));
  grid(rest[0], rest[1], o > 0 ? args[o + 1] : undefined);
}
else if (!args.length) {
  console.log(readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\nimport')[0]);
  process.exit(1);
} else {
  let errs = 0;
  for (const s of args) {
    if (!existsSync(s)) throw new Error(`no spec ${s}`);
    errs += render(s);
  }
  if (errs) {
    console.log(`${errs} fault(s): fix the spec (shorter headline, other subject box) and render again`);
    process.exit(1);
  }
}

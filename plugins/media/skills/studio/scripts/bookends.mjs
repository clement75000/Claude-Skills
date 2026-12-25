// The opener and the end screen of a long cut, as two segments edit.mjs plays like any clip:
//   opener  a cold open (the best exterior shots, dissolved, under wide-screen bars), then a designed
//           title screen: the route drawn on a map of the real coastlines, the aircraft flying it;
//   outro   an end screen: logo, name, tagline, call to action, thanks, and moving shots in a frame
//           where YouTube's end-screen video goes (the Subscribe element fits under it).
//
//   node bookends.mjs <project> <bookends.json> --still    stills only (20 s): look at them first
//   node bookends.mjs <project> <bookends.json>            segments/opener.* and segments/outro.*
//
// The spec (templates/bookends.example.json), in one block for each; leave one out to skip it:
//   opener.shots  [{ "seg", "in", "out" }]   segment seconds, like the EDL; outro.shots the same
//   opener.bars   px of each wide-screen bar over the shots (110; 0 for none)
//   opener.drop   the second the music kicks in: the build says how far the title is from it
//   opener.title  { "lines": [white, accent], "sub", "dur": 8.3,
//                   "from"/"to": { "lat", "lon", "code", "sub", "label": "below|above|left|right" } }
//   outro         { "tagline": [..], "cta", "thanks": [..], "shots": [..] }   as long as its shots
//   join          the dissolve, seconds (0.5)
// In the EDL: "intro": { "seg": "opener", "in": 0, "out": <printed>, "title": "…", "drawn": true }.
//
// Each run also measures the shots: a frame the simulator held for 3 or more (0.1 s) reads as lag, most
// of all in the first shot, and no render repairs it. Take another shot, or another part of it.
//
// The map is turned so that the route runs level across the screen, never upside down: a westbound
// flight goes right to left. The arrow shows north. The line is a sketch, not the track flown.
// Coastlines and borders: Natural Earth 1:10m (public domain), downloaded once to the cache
// (MEDIA_CACHE, else %LOCALAPPDATA%/media-studio).
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { BRAND, FFMPEG, duration, run } from './ff.mjs';
import { ffmpeg } from './join.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const W = 1920;
const H = 1080;
const FPS = 30;
const WINDOW = { x: 1024, y: 234, w: 800, h: 450 }; // the outro's framed picture
const hex = (c) => `#${String(c).replace(/^0x/i, '')}`;
const f1 = (n) => n.toFixed(1);
const f3 = (n) => n.toFixed(3);
const html = (s) => String(s ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;');

// --- The map -------------------------------------------------------------------------------------
async function naturalEarth(name) {
  const dir = process.env.MEDIA_CACHE ?? join(process.env.LOCALAPPDATA ?? tmpdir(), 'media-studio');
  const file = join(dir, `${name}.geojson`);
  if (!existsSync(file)) {
    mkdirSync(dir, { recursive: true });
    const url = `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/${name}.geojson`;
    console.log(`downloading ${name} (once)…`);
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    writeFileSync(`${file}.part`, Buffer.from(await r.arrayBuffer()));
    renameSync(`${file}.part`, file);
  }
  return JSON.parse(readFileSync(file, 'utf8')).features.map((f) => f.geometry).filter(Boolean);
}

/** Places (lat, lon) on the canvas so that from → to is level, 1230 px long, centred at y 742. */
export function projection(from, to) {
  const midLat = (from.lat + to.lat) / 2;
  const wrap = (d) => ((((d + 180) % 360) + 360) % 360) - 180; // over the date line too
  const half = wrap(to.lon - from.lon) / 2;
  const midLon = from.lon + half;
  const kx = Math.cos((midLat * Math.PI) / 180);
  const flat = ({ lat, lon }) => [wrap(lon - midLon) * kx, midLat - lat]; // east, south
  const a = flat(from);
  const b = flat(to);
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (len < 0.05) throw new Error('title: "from" and "to" are the same place');
  // Left to right, unless that turns the map more than a quarter (with 10° to spare).
  let turn = -Math.atan2(b[1] - a[1], b[0] - a[0]);
  if (Math.abs(turn) > (100 * Math.PI) / 180) turn += turn > 0 ? -Math.PI : Math.PI;
  const k = 1230 / len;
  const [c, s] = [Math.cos(turn), Math.sin(turn)];
  const put = (x, y) => [W / 2 + (x * c - y * s) * k, 742 + (x * s + y * c) * k];
  const px = (p) => put(...flat(p));
  // A whole coastline, moved by a turn of the globe and never wrapped point by point: a continent
  // that crosses the far side of the globe would jump across the canvas.
  const line = (pts, turnOfGlobe) => pts.map(([lon, lat]) => put((lon + turnOfGlobe - midLon) * kx, midLat - lat));
  return { px, line, turn, k, midLat, midLon };
}

// Sutherland–Hodgman against the canvas and a margin: a continent is a few hundred points on screen.
const BOX = [-260, -260, W + 260, H + 260];
export function clip(ring) {
  let pts = ring;
  for (const [axis, at, keepAbove] of [[0, BOX[0], true], [1, BOX[1], true], [0, BOX[2], false], [1, BOX[3], false]]) {
    const inside = (p) => (keepAbove ? p[axis] >= at : p[axis] <= at);
    const next = [];
    pts.forEach((p, i) => {
      const q = pts[(i + pts.length - 1) % pts.length];
      if (inside(p) !== inside(q)) {
        const t = (at - q[axis]) / (p[axis] - q[axis]);
        next.push([q[0] + (p[0] - q[0]) * t, q[1] + (p[1] - q[1]) * t]);
      }
      if (inside(p)) next.push(p);
    });
    pts = next;
    if (!pts.length) break;
  }
  return pts;
}
// Points closer than a pixel to the last one are dropped.
const thin = (pts) => {
  const out = [];
  for (const p of pts) if (!out.length || Math.hypot(p[0] - out.at(-1)[0], p[1] - out.at(-1)[1]) >= 1) out.push(p);
  return out;
};
const d = (pts, close) => `M${pts.map((p) => p.map(f1).join(',')).join('L')}${close ? 'Z' : ''}`;

async function map(title) {
  const P = projection(title.from, title.to);
  let land = '';
  for (const g of [...(await naturalEarth('ne_10m_land')), ...(await naturalEarth('ne_10m_minor_islands'))])
    for (const poly of g.type === 'Polygon' ? [g.coordinates] : g.coordinates)
      for (const ring of poly)
        for (const turn of [-360, 0, 360]) {
          const pts = thin(clip(P.line(ring, turn)));
          if (pts.length > 2) land += d(pts, true);
        }
  let borders = '';
  const onCanvas = ([x, y]) => x > BOX[0] && x < BOX[2] && y > BOX[1] && y < BOX[3];
  for (const g of await naturalEarth('ne_10m_admin_0_boundary_lines_land'))
    for (const line of g.type === 'LineString' ? [g.coordinates] : g.coordinates)
      for (const turn of [-360, 0, 360]) {
        const pts = P.line(line, turn);
        if (pts.some(onCanvas)) borders += d(thin(pts));
      }
  // Graticule: about seven lines across.
  const span = W / P.k;
  const step = [0.25, 0.5, 1, 2, 5, 10, 20].find((v) => span / v < 9) ?? 30;
  let grid = '';
  const n = 9;
  const la0 = Math.round(P.midLat / step) * step;
  const lo0 = Math.round(P.midLon / step) * step;
  for (let i = -n; i <= n; i++) {
    const lat = la0 + i * step;
    const row = [-n, n].map((j) => [lo0 + j * step, lat]);
    const column = [-n, n].map((j) => [lo0 + i * step, la0 + j * step]);
    grid += d(P.line(row, 0)) + d(P.line(column, 0));
  }
  const a = P.px(title.from);
  const b = P.px(title.to);
  const s = Math.sign(b[0] - a[0]);
  const route = `M${a.map(f1).join(',')}C${f1(a[0] + s * 330)},${f1(a[1] + 95)} ${f1(b[0] - s * 420)},${f1(b[1] + 95)} ${b.map(f1).join(',')}`;
  return { land, borders, grid, a, b, s, route, north: (P.turn * 180) / Math.PI };
}

// --- The pages -----------------------------------------------------------------------------------
const accent = hex(BRAND.yellow);
const frame = hex(BRAND.frame);
const routeColour = hex(BRAND.route ?? BRAND.yellow);
const [light, dark] = (BRAND.sea ?? ['0x16528F', '0x0E386A']).map(hex);
const PLANE =
  'M34,0C34,-3 29,-4.5 24,-4.5L9,-4.5L-8,-31L-15,-31L-6,-4.5L-20,-4L-26,-12L-31,-12L-27.5,0L-31,12L-26,12L-20,4L-6,4.5L-15,31L-8,31L9,4.5L24,4.5C29,4.5 34,3 34,0Z';
const SEA = `radial-gradient(1500px 900px at 55% 68%,${light} 0,${dark} 42%,#0a1f39 78%,#0C1013 100%)`;
const CSS = `html,body{margin:0;width:${W}px;height:${H}px;overflow:hidden;font-family:'Segoe UI',sans-serif;color:#fff}
*{box-sizing:border-box}.abs{position:absolute}.blk{font-family:'Segoe UI Black','Segoe UI',sans-serif;font-weight:900}
.e{animation:in .7s cubic-bezier(.2,.8,.2,1) both}@keyframes in{from{opacity:0;transform:translateY(26px)}}@keyframes fade{from{opacity:0}}
@keyframes pop{0%{opacity:0;transform:scale(.6)}70%{opacity:1;transform:scale(1.06)}100%{transform:scale(1)}}`;
// Text that must hold on one line in a width: its size comes down until it does.
const FIT = `<script>for(const e of document.querySelectorAll('[data-fit]'))for(let s=parseFloat(getComputedStyle(e).fontSize);s>14&&e.scrollWidth>+e.dataset.fit;s--)e.style.fontSize=s+'px'</script>`;
const logo = pathToFileURL(BRAND.logo).href;
const landPaths = (m) => `<path d="${m.land}" fill="#6c9a78" fill-rule="evenodd" stroke="${frame}" stroke-width="2" stroke-linejoin="round"/><path d="${m.borders}" fill="none" stroke="#0b2747" stroke-opacity=".45" stroke-width="2"/>`;
const gridPath = (m, o) => `<path d="${m.grid}" fill="none" stroke="#9cc4ee" stroke-opacity="${o}" stroke-width="1.5"/>`;

function label(p, [x, y], fallback, delay) {
  const w = 420;
  const spot = {
    below: [x - w / 2, y + 100, 'center'],
    above: [x - w / 2, y - 190, 'center'],
    left: [x - 72 - w, y - 52, 'right'],
    right: [x + 82, y - 52, 'left'],
  }[p.label ?? fallback];
  if (!spot) throw new Error(`title: label "${p.label}": use below, above, left or right`);
  return `<div class="abs e lab" style="left:${f1(spot[0])}px;top:${f1(spot[1])}px;width:${w}px;text-align:${spot[2]};animation-delay:${delay}s"><b class="blk">${html(p.code)}</b><span>${html(p.sub)}</span></div>`;
}

function titlePage(t, m) {
  const ends = [[...m.a, 0.5], [...m.b, 5.9]];
  // The route is three strokes, not a blur filter: a blur repaints the whole map on every frame and
  // stalls the renderer.
  const line = (w, o) => `<path class="route" pathLength="1" d="${m.route}" fill="none" stroke="${routeColour}" stroke-width="${w}" stroke-opacity="${o}" stroke-linecap="round"/>`;
  return `<!doctype html><meta charset="utf-8"><style>${CSS}body{background:#0C1013}
.map{inset:0;background:${SEA};animation:drift 9s linear both;transform-origin:50% 68%}@keyframes drift{from{transform:scale(1.1)}to{transform:scale(1)}}
.route{stroke-dasharray:1;animation:draw 5s 1.1s cubic-bezier(.45,.05,.3,1) both}@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
.pl{offset-path:path('${m.route}');offset-rotate:auto;animation:fly 5s 1.1s cubic-bezier(.45,.05,.3,1) both,fade .4s .7s both}@keyframes fly{from{offset-distance:0%}to{offset-distance:100%}}
.ring{transform-box:fill-box;transform-origin:center;animation:ring 1.3s cubic-bezier(.1,.7,.3,1) both}@keyframes ring{from{transform:scale(.1);opacity:1}to{transform:scale(1);opacity:0}}
.lab b{display:block;font-size:44px;letter-spacing:3px}.lab span{font-size:25px;font-weight:600;letter-spacing:1.5px;color:#cfe0f2}
.lab{text-shadow:0 2px 8px rgba(8,12,18,.8)}[data-fit]{white-space:nowrap;width:max-content}</style>
<div class="abs map"><svg width="${W}" height="${H}" style="overflow:visible">${gridPath(m, 0.11)}
<path d="${m.land}" fill="none" stroke="#0b2747" stroke-width="16" stroke-opacity=".35"/>${landPaths(m)}
<path d="${m.route}" fill="none" stroke="#fff" stroke-opacity=".32" stroke-width="4" stroke-dasharray="3 15" stroke-linecap="round"/>
${line(26, 0.14)}${line(16, 0.25)}${line(8, 1)}
${ends.map(([x, y, at]) => `<circle class="ring" style="animation-delay:${at}s" cx="${f1(x)}" cy="${f1(y)}" r="95" fill="none" stroke="${accent}" stroke-width="5"/><circle cx="${f1(x)}" cy="${f1(y)}" r="11" fill="#fff" stroke="#0C1013" stroke-width="4"/>`).join('')}
<g class="pl"><path d="${PLANE}" transform="scale(1.45)" fill="${accent}" stroke="#0C1013" stroke-width="2.5" stroke-linejoin="round"/></g></svg></div>
<div class="abs" style="inset:0;background:linear-gradient(180deg,rgba(8,12,18,.86) 0,rgba(8,12,18,.7) 32%,rgba(8,12,18,0) 52%)"></div>
<img class="abs" src="${logo}" style="left:96px;top:88px;width:200px;animation:pop .6s .05s both">
<div class="abs blk" style="left:346px;top:62px;font-size:118px;line-height:122px;letter-spacing:1px"><div class="e" data-fit="1290" style="animation-delay:.12s">${html(t.lines[0])}</div><div class="e" data-fit="1290" style="animation-delay:.3s;color:${accent}">${html(t.lines[1])}</div></div>
<div class="abs e" data-fit="1290" style="left:352px;top:322px;font-size:33px;font-weight:700;letter-spacing:4px;animation-delay:.6s">${html(t.sub)}</div>
${label(t.from, m.a, 'below', 0.8)}${label(t.to, m.b, m.s > 0 ? 'right' : 'left', 5.7)}
<svg class="abs" style="right:84px;top:76px;animation:fade .6s 1s both" width="110" height="110" viewBox="-55 -55 110 110" font-size="26" font-weight="700" fill="#cfe0f2"><g transform="rotate(${f1(m.north)})"><path d="M0,34V-26M-13,-12L0,-28L13,-12" fill="none" stroke="#cfe0f2" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><text transform="translate(0,-42) rotate(${f1(-m.north)})" text-anchor="middle" dominant-baseline="central">N</text></g></svg>${FIT}`;
}

function outroPage(o, m) {
  const { x, y, w, h } = WINDOW;
  const words = BRAND.name.toUpperCase().split(' ');
  const name = `${html(words[0])}<br><span style="color:${accent}">${html(words.slice(1).join(' '))}</span>`;
  return `<!doctype html><meta charset="utf-8"><style>${CSS}html,body{background:transparent}
.bg{inset:0;background:${SEA};clip-path:path(evenodd,'M0,0H${W}V${H}H0ZM${x},${y}H${x + w}V${y + h}H${x}Z')}[data-fit]{white-space:nowrap;width:max-content}</style>
<div class="abs bg">${m ? `<svg width="${W}" height="${H}">${gridPath(m, 0.1)}<g transform="translate(-140 60)" opacity=".4">${landPaths(m)}<path d="${m.route}" fill="none" stroke="${routeColour}" stroke-width="7" stroke-linecap="round"/></g></svg>` : ''}<div class="abs" style="inset:0;background:linear-gradient(90deg,rgba(8,12,18,.82) 0,rgba(8,12,18,.6) 48%,rgba(8,12,18,.35) 100%)"></div></div>
<div class="abs" style="left:${x - 6}px;top:${y - 6}px;width:${w + 12}px;height:${h + 12}px;border:6px solid ${frame};box-shadow:0 18px 60px rgba(0,0,0,.55);animation:fade .6s .2s both"></div>
<img class="abs" src="${logo}" style="left:96px;top:228px;width:190px;animation:pop .6s .1s both">
<div class="abs blk e" data-fit="860" style="left:96px;top:446px;font-size:92px;line-height:96px;animation-delay:.3s">${name}</div>
<div class="abs e" data-fit="860" style="left:100px;top:662px;font-size:34px;font-weight:600;line-height:46px;animation-delay:.6s">${o.tagline.map(html).join('<br>')}</div>
<div class="abs e" data-fit="800" style="left:96px;top:790px;padding:15px 28px 18px;background:${hex(BRAND.button ?? BRAND.yellow)};color:${BRAND.button ? '#fff' : '#0C1013'};border-radius:12px;font-size:32px;font-weight:700;animation-delay:.9s">${html(o.cta)}</div>
<div class="abs e" data-fit="860" style="left:100px;top:920px;font-size:25px;font-weight:600;line-height:36px;color:#cfe0f2;animation-delay:1.2s">${(o.thanks ?? []).map(html).join('<br>')}</div>${FIT}`;
}

// --- Rendering -----------------------------------------------------------------------------------
const graphic = (args) =>
  new Promise((ok, ko) => {
    const p = spawn(process.execPath, [join(here, 'graphic.mjs'), ...args, '--size', `${W}x${H}`], { stdio: ['ignore', 'pipe', 'pipe'] });
    let log = '';
    p.stdout.on('data', (x) => (log += x));
    p.stderr.on('data', (x) => (log += x));
    p.on('close', (c) => (c ? ko(new Error(`graphic.mjs ${args[1]}:\n${log}`)) : ok(log)));
  });

/** Renders a page to a .mov in parts of about 3 s, three at a time; an unchanged page is kept. */
async function animate(page, mov, dur) {
  const key = createHash('sha1').update(readFileSync(page)).update(String(dur)).digest('hex');
  if (existsSync(mov) && existsSync(`${mov}.key`) && readFileSync(`${mov}.key`, 'utf8') === key) return;
  const frames = Math.round(dur * FPS);
  const n = Math.min(3, Math.ceil(frames / 80));
  const cuts = Array.from({ length: n + 1 }, (_, i) => Math.round((i * frames) / n));
  const parts = cuts.slice(1).map((_, i) => `${mov}.part${i}.mov`);
  await Promise.all(parts.map((p, i) => graphic([page, p, '--from', f3(cuts[i] / FPS), '--dur', f3((cuts[i + 1] - cuts[i]) / FPS)])));
  const list = `${mov}.txt`;
  writeFileSync(list, parts.map((p) => `file '${p.replaceAll('\\', '/')}'\n`).join(''));
  run(['-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', mov]);
  for (const f of [...parts, list]) rmSync(f);
  writeFileSync(`${mov}.key`, key);
}

/** The shots as ffmpeg inputs, dissolved one into the next: pictures [vs], sound [as], and their length. */
function montage(project, shots, J, pic) {
  const inputs = [];
  const g = [];
  let total = 0;
  shots.forEach((s, i) => {
    const seg = (kind) => join(project, 'segments', `${s.seg}${kind}.mp4`);
    if (!existsSync(seg(''))) throw new Error(`no segments/${s.seg}.mp4`);
    const len = s.out - s.in;
    if (!(len > 2 * J)) throw new Error(`shot ${s.seg} ${s.in}-${s.out}: too short for its dissolves`);
    const picture = existsSync(seg('.game')) ? seg('.game') : seg('');
    for (const f of [picture, seg('')]) inputs.push('-ss', f3(s.in), '-t', f3(len), '-i', f);
    g.push(`[${2 * i}:v]fps=${FPS},settb=1/${FPS},setpts=PTS-STARTPTS${pic},format=yuv420p[v${i}]`);
    g.push(`[${2 * i + 1}:a]aresample=48000,asetpts=PTS-STARTPTS[a${i}]`);
    if (i) {
      g.push(`[${i > 1 ? 'x' + (i - 1) : 'v0'}][v${i}]xfade=fade:${J}:${f3(total - J)}[x${i}]`);
      g.push(`[${i > 1 ? 'y' + (i - 1) : 'a0'}][a${i}]acrossfade=d=${J}[y${i}]`);
    }
    total += len - (i ? J : 0);
  });
  const k = shots.length - 1;
  return { inputs, g, total, v: k ? `x${k}` : 'v0', a: k ? `y${k}` : 'a0', n: 2 * shots.length };
}

/** Prints how evenly the simulator delivered each shot: repeated frames, and the longest hold. */
function smoothness(project, name, shots) {
  const [w, h] = [480, 270];
  for (const s of shots) {
    const game = join(project, 'segments', `${s.seg}.game.mp4`);
    const r = spawnSync(FFMPEG, ['-v', 'error', '-ss', f3(s.in), '-t', f3(s.out - s.in), '-i', existsSync(game) ? game : join(project, 'segments', `${s.seg}.mp4`),
      '-an', '-vf', `scale=${w}:${h}:flags=area,format=gray`, '-f', 'rawvideo', '-'], { maxBuffer: 1 << 30 });
    const n = Math.floor((r.stdout?.length ?? 0) / (w * h));
    if (n < 2) throw new Error(`${name}: no picture at ${s.seg} ${s.in}-${s.out}`);
    const move = [];
    for (let i = 1; i < n; i++) {
      let sum = 0;
      for (let p = 0, a = i * w * h, b = a - w * h; p < w * h; p++) sum += Math.abs(r.stdout[a + p] - r.stdout[b + p]);
      move.push(sum / (w * h));
    }
    // Held: under a quarter of the motion around it.
    let hold = 0;
    let longest = 0;
    let held = 0;
    move.forEach((m, i) => {
      const around = move.slice(Math.max(0, i - 7), i + 8).sort((x, y) => x - y);
      hold = m < 0.25 * around[around.length >> 1] ? hold + 1 : 0;
      held += hold > 0;
      longest = Math.max(longest, hold);
    });
    console.log(`${name} ${s.seg} ${s.in}-${s.out}: ${Math.round((100 * held) / move.length)} % repeated frames, longest hold ${longest}${longest >= 3 ? ': WARNING, looks laggy' : ''}`);
  }
}

const ENC = ['-c:v', 'h264_nvenc', '-preset', 'p6', '-cq', '14', '-pix_fmt', 'yuv420p', '-r', String(FPS), '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-ac', '2'];
function publish(project, name) {
  const f = join(project, 'segments', `${name}.mp4`);
  copyFileSync(f, join(project, 'segments', `${name}.game.mp4`));
  const len = duration(f);
  console.log(`segments/${name}.mp4: ${len.toFixed(2)} s`);
  return len;
}

async function main() {
  const [projectArg, specArg] = process.argv.slice(2).filter((a) => !a.startsWith('--'));
  if (!specArg) throw new Error('usage: node bookends.mjs <project> <bookends.json> [--still]');
  const project = resolve(projectArg);
  const spec = JSON.parse(readFileSync(resolve(specArg), 'utf8'));
  const { opener, outro } = spec;
  const J = spec.join ?? 0.5;
  const t = opener?.title;
  if (opener && !(t?.lines?.length === 2 && t.from && t.to && opener.shots?.length))
    throw new Error('opener: needs "shots" and a "title" with two "lines", "from" and "to"');
  if (outro && !(outro.shots?.length && outro.tagline?.length && outro.cta))
    throw new Error('outro: needs "shots", "tagline" and "cta"');
  if (opener) smoothness(project, 'opener', opener.shots);
  if (outro) smoothness(project, 'outro', outro.shots);
  const work = join(project, 'package', 'bookends');
  mkdirSync(work, { recursive: true });
  const at = (f) => join(work, f);
  const m = t ? await map(t) : null;
  if (opener) writeFileSync(at('title.html'), titlePage(t, m));
  if (outro) writeFileSync(at('outro.html'), outroPage(outro, m));

  if (process.argv.includes('--still')) {
    await Promise.all([
      opener && graphic([at('title.html'), at('title-mid.png'), '--at', '3.4']),
      opener && graphic([at('title.html'), at('title-end.png'), '--at', String(t.dur ?? 8.3)]),
      outro && graphic([at('outro.html'), at('outro.png'), '--at', '4']),
    ]);
    console.log(`stills → ${work} (the outro's window is transparent)`);
    return;
  }

  if (opener) {
    const dur = t.dur ?? 8.3;
    if (dur < 7) throw new Error('opener.title.dur: 7 s or more, or the aircraft never arrives');
    const bar = opener.bars ?? 110;
    const s = montage(project, opener.shots, J, bar ? `,drawbox=0:0:${W}:${bar}:black:fill,drawbox=0:${H - bar}:${W}:${bar}:black:fill` : '');
    const full = s.total; // the title is fully in as the last shot ends
    if (opener.drop !== undefined) {
      const off = full - opener.drop;
      console.log(`title fully in at ${full.toFixed(2)} s, drop at ${opener.drop} s${Math.abs(off) > 0.2 ? `: WARNING, make the shots ${Math.abs(off).toFixed(2)} s ${off > 0 ? 'shorter' : 'longer'}` : ''}`);
    }
    const len = full - J + dur;
    await animate(at('title.html'), at('title.mov'), dur);
    await ffmpeg([...s.inputs, '-i', at('title.mov'), '-filter_complex',
      [...s.g, `[${s.n}:v]fps=${FPS},settb=1/${FPS},format=yuv420p[t]`, `[${s.v}][t]xfade=fade:${J}:${f3(full - J)}[v]`,
        `[${s.a}]afade=t=out:st=${f3(full - 1.3)}:d=1.3,apad=whole_dur=${f3(len)}[a]`].join(';'),
      '-map', '[v]', '-map', '[a]', '-t', f3(len), ...ENC, join(project, 'segments', 'opener.mp4')]);
    const out = publish(project, 'opener');
    console.log(`  "intro": { "seg": "opener", "in": 0, "out": ${Math.floor(out * 100) / 100}, "title": "${t.lines.join(' ')}", "drawn": true }`);
  }
  if (outro) {
    const { x, y, w, h } = WINDOW;
    const s = montage(project, outro.shots, J, '');
    if (s.total < 8 || s.total > 20) console.log(`WARNING: outro of ${s.total.toFixed(1)} s: YouTube's end screen covers the last 5 to 20 s, aim for 12 to 18`);
    await animate(at('outro.html'), at('outro.mov'), 2.4);
    await ffmpeg([...s.inputs, '-i', at('outro.mov'), '-filter_complex',
      [...s.g, `[${s.v}]scale=${w}:${h}:flags=lanczos,pad=${W}:${H}:${x}:${y}:0x0C1013[w]`, `[w][${s.n}:v]overlay=eof_action=repeat,format=yuv420p[v]`,
        `[${s.a}]volume=-5dB,afade=t=out:st=${f3(s.total - 4)}:d=4[a]`].join(';'),
      '-map', '[v]', '-map', '[a]', '-t', f3(s.total), ...ENC, join(project, 'segments', 'outro.mp4')]);
    const out = publish(project, 'outro');
    console.log(`  "outro": { "seg": "outro", "in": 0, "out": ${Math.floor(out * 100) / 100}, "title": "${BRAND.name.toUpperCase()}", "recap": false, "drawn": true }`);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) await main();

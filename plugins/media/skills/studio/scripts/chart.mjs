// Draws the flown route and the landing runway on a chart, for a "still" in a flight cut.
//
//   node chart.mjs grid <chart.png> [W:H:X:Y] [--scale 3] [--out <file.png>]
//                                      the chart, or a part of it enlarged, under a grid labelled in the
//                                      chart's own pixels: read the waypoints and the runway ends off it
//   node chart.mjs <spec.json> [more specs…]   draw each spec (out must not be the source image)
//
// spec (paths relative to the spec's folder; every point is in pixels of the whole chart):
// { "image": "plain/gcts-star.png", "out": "gcts-star.png",
//   "crop": "1180:1560:215:205",             // the "crop" the EDL shows (line widths follow it), or absent
//   "route": [[911, 262, "ORTIS"], [935, 640, "BRICK"], …],   // in flight order; the name is for the check
//   "gap": [3],                              // optional: no line from point 3 to point 4 (0-based)
//   "runway": [[1040, 1322], [1064, 1312]] } // the landing runway's two ends → a red ring round it
//
// "route": false says there is no route to draw, "runway": false that the landing runway is not on this
// chart (a departure, the departure airport); one of the two must be drawn. Beside the picture goes
// <out>.json, which tells edit.mjs the chart is done. The drawn chart has the source's size, so the
// EDL's "crop" stays right.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const ROUTE = '#3DDC84';
const RUNWAY = '#E8112D';
// edit.mjs fits a still in this box: one picture pixel on screen is `1 / shownScale` chart pixels.
const BOX = [1720, 1000];

const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const i = args.indexOf(name);
  return i < 0 ? fallback : args.splice(i, 2)[1];
};

function size(file) {
  if (!existsSync(file)) throw new Error(`no chart ${file}`);
  const r = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', file], {
    encoding: 'utf8',
  });
  const [w, h] = r.stdout.trim().split(',').map(Number);
  if (!w || !h) throw new Error(`cannot read ${file}`);
  return [w, h];
}

function cropBox(crop, [W, H]) {
  if (!crop) return [W, H, 0, 0];
  const c = crop.split(':').map(Number);
  if (c.length !== 4 || c.some((n) => !Number.isFinite(n)) || c[2] + c[0] > W || c[3] + c[1] > H)
    throw new Error(`crop ${crop} is not W:H:X:Y inside ${W}x${H}`);
  return c;
}

function render(svg, w, h, out) {
  const dir = mkdtempSync(join(tmpdir(), 'chart-'));
  try {
    const page = join(dir, 'chart.html');
    writeFileSync(page, `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:transparent}svg{display:block}</style>${svg}`);
    mkdirSync(dirname(out), { recursive: true });
    const r = spawnSync(process.execPath, [join(here, 'graphic.mjs'), page, out, '--size', `${w}x${h}`], { encoding: 'utf8' });
    if (r.status !== 0) throw new Error(`could not draw ${out}: ${r.stderr || r.stdout}`);
  } finally {
    rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
}

function grid(file, crop, scale, out) {
  const full = size(file);
  const [w, h, x, y] = cropBox(crop, full);
  const step = scale >= 3 ? 50 : 100;
  let lines = '';
  for (let gx = Math.ceil(x / step) * step; gx < x + w; gx += step)
    lines += `<path d="M${(gx - x) * scale} 0V${h * scale}"/><text x="${(gx - x) * scale + 3}" y="14">${gx}</text>`;
  for (let gy = Math.ceil(y / step) * step; gy < y + h; gy += step)
    lines += `<path d="M0 ${(gy - y) * scale}H${w * scale}"/><text x="3" y="${(gy - y) * scale - 3}">${gy}</text>`;
  render(
    `<svg xmlns="http://www.w3.org/2000/svg" width="${w * scale}" height="${h * scale}">` +
      `<image href="${pathToFileURL(file).href}" width="${full[0] * scale}" height="${full[1] * scale}" x="${-x * scale}" y="${-y * scale}"/>` +
      `<g stroke="#ff7800" stroke-opacity=".55" stroke-width="1" fill="none">${lines.replaceAll(/<text.*?<\/text>/g, '')}</g>` +
      `<g font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="#c00000" stroke="#fff" stroke-width="3" paint-order="stroke">${lines.replaceAll(/<path.*?\/>/g, '')}</g></svg>`,
    Math.round(w * scale), // a scale under 1 shows a whole chart: a picture has whole pixels
    Math.round(h * scale),
    out,
  );
  console.log(`${out}: ${w}x${h} at ${x},${y}, ${scale}x, a line every ${step} px`);
}

function draw(specFile) {
  const base = dirname(resolve(specFile));
  const spec = JSON.parse(readFileSync(specFile, 'utf8'));
  const image = resolve(base, spec.image ?? '');
  const out = resolve(base, spec.out ?? '');
  if (!spec.image || !spec.out) throw new Error(`${specFile}: "image" and "out" are required`);
  if (image.toLowerCase() === out.toLowerCase()) throw new Error(`${specFile}: "out" would overwrite the plain chart`);
  for (const k of ['route', 'runway'])
    if (spec[k] === undefined) throw new Error(`${specFile}: "${k}" is missing; say false when it is not on this chart`);
  if (!spec.route && !spec.runway) throw new Error(`${specFile}: nothing to draw`);
  const full = size(image);
  const [cw, ch, cx, cy] = cropBox(spec.crop, full);
  const px = 1 / Math.min(BOX[0] / cw, BOX[1] / ch); // chart pixels per pixel of the film (1080p)
  const seen = ([x, y, name]) => {
    if (!Number.isFinite(x) || !Number.isFinite(y)) throw new Error(`${specFile}: a point is not [x, y]`);
    if (x < cx || y < cy || x > cx + cw || y > cy + ch) throw new Error(`${specFile}: ${name ?? 'a point'} ${x},${y} is outside the crop`);
  };

  let body = '';
  if (spec.route) {
    if (spec.route.length < 2) throw new Error(`${specFile}: a route needs two points`);
    spec.route.forEach(seen);
    const gap = new Set(spec.gap ?? []);
    const d = spec.route.map(([x, y], i) => `${i === 0 || gap.has(i - 1) ? 'M' : 'L'}${x} ${y}`).join('');
    const line = (color, width, opacity) =>
      `<path d="${d}" fill="none" stroke="${color}" stroke-width="${width * px}" stroke-opacity="${opacity}" stroke-linejoin="round" stroke-linecap="round"/>`;
    // see-through, so the chart's own line, headings and distances stay readable under it
    body += line('#fff', 14, 0.45) + line(ROUTE, 9, 0.6);
    for (const [x, y, name] of spec.route)
      if (name) body += `<circle cx="${x}" cy="${y}" r="${5 * px}" fill="${ROUTE}" stroke="#fff" stroke-width="${1.5 * px}"/>`;
  }
  if (spec.runway) {
    const [a, b] = spec.runway;
    [a, b].forEach(seen);
    const [mx, my] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    const half = Math.hypot(b[0] - a[0], b[1] - a[1]) / 2;
    const angle = (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI;
    // A circle while the runway is short on the chart; on an airport chart, an ellipse along it.
    const r = Math.max(half + 16 * px, 30 * px);
    const ry = half > 90 * px ? 34 * px : r;
    const ring = (color, width) =>
      `<ellipse cx="${mx}" cy="${my}" rx="${r}" ry="${ry}" transform="rotate(${angle} ${mx} ${my})" fill="none" stroke="${color}" stroke-width="${width * px}"/>`;
    body += ring('#fff', 10) + ring(RUNWAY, 6);
  }
  render(
    `<svg xmlns="http://www.w3.org/2000/svg" width="${full[0]}" height="${full[1]}"><image href="${pathToFileURL(image).href}" width="${full[0]}" height="${full[1]}"/>${body}</svg>`,
    ...full,
    out,
  );
  const names = spec.route ? spec.route.map((p) => p[2]).filter(Boolean) : [];
  writeFileSync(`${out}.json`, `${JSON.stringify({ route: names.length ? names : !!spec.route, runway: !!spec.runway }, null, 1)}\n`);
  console.log(`${out}: route ${names.join(' – ') || (spec.route ? 'drawn' : 'none')}; landing runway ${spec.runway ? 'ringed' : 'not on this chart'}`);
}

const outArg = opt('--out');
const scale = Number(opt('--scale', '1'));
if (args[0] === 'grid' && args[1]) {
  const file = resolve(args[1]);
  grid(file, args[2], scale, resolve(outArg ?? file.replace(/\.\w+$/, '-grid.png')));
} else if (args.length && args[0] !== 'grid') args.forEach(draw);
else {
  console.log(readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\nimport')[0]);
  process.exit(2);
}

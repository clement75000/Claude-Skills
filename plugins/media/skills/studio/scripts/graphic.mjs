// Renders an HTML page to pictures with headless Edge (no Playwright needed): a motion graphic
// (lower third, chapter card, feature label, banner, intro/outro sting) as a transparent video to
// overlay in a cut, or a still (thumbnail, logo, card).
//
//   node graphic.mjs <page.html> <out.mov> [--size 1920x1080] [--fps 30] [--dur 4]   # animation
//   node graphic.mjs <page.html> <out.png> [--size 1280x720] [--at 1.2]              # one frame
//   add --png to an animation to keep its frames as a PNG folder instead of a .mov
//
// The page draws on a transparent background (html, body { background: transparent }) and animates
// with CSS animations or the Web Animations API. Every frame is set exactly (each animation is
// paused and seeked to t), so timing is frame-accurate on any machine. --dur defaults to the
// longest animation. Each frame is kept only once two captures in a row agree, and the finished
// sequence is scanned for frames that jump away from both neighbours (a blank or half-drawn capture),
// which are shot again: the output is checked, not just captured. A .mov is QuickTime PNG with alpha; overlay it with
//   ffmpeg -i cut.mp4 -itsoffset <t> -i out.mov -filter_complex "[0][1]overlay=eof_action=pass" …
// A .png output is the frame at --at seconds (default: the end of the animations, i.e. the settled
// layout), transparent where the page is.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';

// Frames of a PNG sequence that jump away from both neighbours: d[k] is the mean luma difference
// between frames k and k+1; frame i is bad when d[i-1] and d[i] both dwarf the motion around them.
function blinks(dir, fps) {
  const r = spawnSync(
    'ffmpeg',
    [
      '-hide_banner',
      '-loglevel',
      'error',
      '-framerate',
      String(fps),
      '-i',
      join(dir, 'f%05d.png'),
      '-vf',
      'format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-',
      '-f',
      'null',
      '-',
    ],
    { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 },
  );
  if (r.status !== 0) throw new Error(`ffmpeg (frame check) failed: ${r.stderr}`);
  const d = [...r.stdout.matchAll(/YAVG=([\d.]+)/g)].map((m) => Number(m[1]));
  const bad = [];
  for (let i = 1; i < d.length; i++) {
    const base = Math.min(d[i - 2] ?? d[i + 1] ?? 0, d[i + 1] ?? d[i - 2] ?? 0);
    if (d[i - 1] > 4 * base + 1 && d[i] > 4 * base + 1) bad.push(i);
  }
  return bad;
}
const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf(name);
  if (i < 0) return def;
  const [, v] = args.splice(i, 2);
  return v;
};
const keepPng = args.includes('--png') && args.splice(args.indexOf('--png'), 1).length > 0;
const still = (args[1] ?? '').toLowerCase().endsWith('.png');
const [w, h] = opt('--size', still ? '1280x720' : '1920x1080')
  .split('x')
  .map(Number);
const fps = Number(opt('--fps', '30'));
const durArg = opt('--dur');
const atArg = opt('--at');
const [html, out] = args;
if (!html || !out) {
  console.error(
    'node graphic.mjs <page.html> <out.mov|out.png> [--size WxH] [--fps 30] [--dur s] [--at s] [--png]',
  );
  process.exit(2);
}
if (!existsSync(EDGE)) throw new Error(`Microsoft Edge not found at ${EDGE}`);

// Edge, headless, on a free port it writes into the profile folder.
const profile = mkdtempSync(join(tmpdir(), 'sd-graphic-'));
const edge = spawn(EDGE, [
  '--headless=new',
  '--remote-debugging-port=0',
  `--user-data-dir=${profile}`,
  '--hide-scrollbars',
  '--force-device-scale-factor=1',
  '--no-first-run',
  'about:blank',
]);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let port;
for (let i = 0; i < 100 && !port; i++) {
  await sleep(100);
  const f = join(profile, 'DevToolsActivePort');
  if (existsSync(f)) port = readFileSync(f, 'utf8').split('\n')[0].trim();
}
if (!port) throw new Error('Edge did not open its debugging port');
let pageWs;
for (let i = 0; i < 50 && !pageWs; i++) {
  const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  pageWs = list.find((t) => t.type === 'page')?.webSocketDebuggerUrl;
  if (!pageWs) await sleep(100);
}

const socket = new WebSocket(pageWs);
await new Promise((ok, fail) => {
  socket.addEventListener('open', ok);
  socket.addEventListener('error', () => fail(new Error('CDP connection failed')));
});
let next = 0;
const waiting = new Map();
socket.addEventListener('message', (e) => {
  const m = JSON.parse(String(e.data));
  if (m.id && waiting.has(m.id)) {
    waiting.get(m.id)(m);
    waiting.delete(m.id);
  }
});
const send = (method, params = {}) =>
  new Promise((ok, fail) => {
    const id = ++next;
    waiting.set(id, (m) =>
      m.error ? fail(new Error(`${method}: ${m.error.message}`)) : ok(m.result),
    );
    socket.send(JSON.stringify({ id, method, params }));
  });
const evaluate = async (expression) =>
  (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result
    .value;

try {
  await send('Emulation.setDeviceMetricsOverride', {
    width: w,
    height: h,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await send('Page.navigate', { url: pathToFileURL(resolve(html)).href });
  for (let i = 0; i < 100; i++) {
    if ((await evaluate('document.readyState')) === 'complete') break;
    await sleep(100);
  }
  await evaluate('document.fonts.ready.then(() => true)');
  // Pause everything at 0 and find the longest animation.
  const longest = await evaluate(`Math.max(0, ...document.getAnimations().map((a) => {
    a.pause(); a.currentTime = 0;
    const t = a.effect.getComputedTiming();
    return Number.isFinite(t.endTime) ? t.endTime / 1000 : 0;
  }))`);
  const seek = (sec) =>
    evaluate(`(() => { for (const a of document.getAnimations()) { a.pause(); a.currentTime = ${sec * 1000}; }
      return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))); })()`);
  // Headless Edge sometimes hands back a frame the compositor hasn't finished painting (blank, or
  // drawn in tiles): one such frame blinks a title or glitches a card. Keep a capture only when the
  // next one is identical, i.e. the frame has settled.
  let retakes = 0;
  const shoot = async (file) => {
    let { data } = await send('Page.captureScreenshot', { format: 'png' });
    for (let k = 0; k < 8; k++) {
      const again = (await send('Page.captureScreenshot', { format: 'png' })).data;
      if (again === data) break;
      data = again;
      retakes++;
    }
    writeFileSync(file, Buffer.from(data, 'base64'));
  };

  if (still) {
    await seek(atArg != null ? Number(atArg) : longest);
    mkdirSync(dirname(resolve(out)), { recursive: true });
    await shoot(out);
    console.log(`${out}: ${w}x${h} at ${atArg ?? longest} s`);
  } else {
    const dur = durArg ? Number(durArg) : longest || 3;
    const frames = Math.round(dur * fps);
    const dir = keepPng ? out.replace(/\.[^.]+$/, '') : join(profile, 'frames');
    mkdirSync(dir, { recursive: true });
    const frameFile = (i) => join(dir, `f${String(i).padStart(5, '0')}.png`);
    for (let i = 0; i < frames; i++) {
      await seek(i / fps);
      await shoot(frameFile(i));
    }
    // Verify: a frame that jumps away from both neighbours while they agree is a bad capture (a
    // blank or half-drawn frame can come back identical twice, so the settle check misses it).
    // Shoot those frames again until the sequence is clean.
    let repaired = 0;
    for (let pass = 0; pass < 4; pass++) {
      const bad = blinks(dir, fps);
      if (!bad.length) break;
      if (pass === 3) throw new Error(`frames still bad after 3 re-takes: ${bad.join(', ')}`);
      for (const i of bad) {
        await seek(i / fps);
        await sleep(150);
        await seek(i / fps);
        await shoot(frameFile(i));
        repaired++;
      }
    }
    if (repaired) console.log(`re-shot ${repaired} bad frame(s)`);
    if (!keepPng) {
      const r = spawnSync(
        'ffmpeg',
        [
          '-hide_banner',
          '-loglevel',
          'error',
          '-y',
          '-framerate',
          String(fps),
          '-i',
          join(dir, 'f%05d.png'),
          '-c:v',
          'png',
          '-pix_fmt',
          'rgba',
          out,
        ],
        { stdio: 'inherit' },
      );
      if (r.status !== 0) throw new Error('ffmpeg failed');
    }
    console.log(
      `${keepPng ? dir : out}: ${frames} frames, ${dur.toFixed(2)} s, ${w}x${h} @ ${fps}, ${retakes} unsettled captures retaken`,
    );
  }
} finally {
  socket.close();
  edge.kill();
  await sleep(300);
  // Edge can hold its profile a moment after exit: cleaning the temp folder is best-effort.
  try {
    rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  } catch {
    // left for the OS to clear
  }
}

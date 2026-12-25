// Renders an HTML page to pictures with headless Edge (no Playwright needed): a motion graphic
// (lower third, chapter card, feature label, banner, intro/outro sting) as a transparent video to
// overlay in a cut, or a still (thumbnail, logo, card).
//
//   node graphic.mjs <page.html> <out.mov> [--size 1920x1080] [--fps 30] [--dur 4]   # animation
//   node graphic.mjs <page.html> <out.png> [--size 1280x720] [--at 1.2]              # one frame
//   add --from <s> to start an animation later: long ones render in parts, side by side
//   add --png to an animation to keep its frames as a PNG folder instead of a .mov
//
// The page draws on a transparent background (html, body { background: transparent }) and animates
// with CSS animations or the Web Animations API. Every frame is set exactly (each animation is
// paused and seeked to t), so timing is frame-accurate on any machine. --dur defaults to the
// longest animation. Each frame is kept only once two captures in a row agree, and the finished
// sequence is scanned for frames that jump away from both neighbours (a blank or half-drawn capture),
// which are shot again: the output is checked, not just captured. A call Edge never answers (it
// happens) times out after 20 s and relaunches Edge on the same frame, so a render never hangs. A .mov is QuickTime PNG with alpha; overlay it with
//   ffmpeg -i cut.mp4 -itsoffset <t> -i out.mov -filter_complex "[0][1]overlay=eof_action=pass" …
// A .png output is the frame at --at seconds (default: the end of the animations, i.e. the settled
// layout), transparent where the page is.
import { spawn, spawnSync } from 'node:child_process';
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

// Edge: EDGE_PATH, else its usual install folders.
const EDGE =
  process.env.EDGE_PATH ||
  [process.env['ProgramFiles(x86)'], process.env.ProgramFiles, process.env.LOCALAPPDATA]
    .filter(Boolean)
    .map((d) => join(d, 'Microsoft', 'Edge', 'Application', 'msedge.exe'))
    .find((p) => existsSync(p)) ||
  'msedge.exe';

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
const from = Number(opt('--from', '0'));
const atArg = opt('--at');
const [html, out] = args;
if (!html || !out) {
  console.error(
    'node graphic.mjs <page.html> <out.mov|out.png> [--size WxH] [--fps 30] [--dur s] [--from s] [--at s] [--png]',
  );
  process.exit(2);
}
if (!existsSync(EDGE)) throw new Error('Microsoft Edge not found: set EDGE_PATH to msedge.exe');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// Headless Edge now and then never answers one call (a frame wait or a screenshot): the render then
// stalls for good mid-sequence (2026-12 tutorial: a chapter card stuck at frame 46 of 57, again at 51
// on a retry, fine on the third run at ~0.55 s a frame). So every call has a deadline, the frame
// wait has a timer fallback, Edge is told not to throttle a page it thinks is hidden, and a call
// that misses its deadline relaunches Edge and re-shoots the same frame.
const CALL_MS = 20000;
const RELAUNCHES = 4;

class Stalled extends Error {}

// Temp folders (an Edge profile can reach hundreds of MB) are named sd-<kind>-<pid>-<random>. Each is
// removed when it is done with, and whatever is left goes when the script exits, on an error or
// Ctrl+C too. A killed render (a timeout, a stopped task) can't clean up after itself, so each run
// first removes the folders of renders that are no longer running.
const temps = new Set();
const browsers = new Set();
function makeTemp(kind) {
  const dir = mkdtempSync(join(tmpdir(), `sd-${kind}-${process.pid}-`));
  temps.add(dir);
  return dir;
}
function removeTemp(dir) {
  try {
    // Edge can hold its profile a moment after it exits.
    rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    temps.delete(dir);
  } catch {
    // tried again at exit, then by the next run
  }
}
function running(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch (e) {
    return e.code !== 'ESRCH';
  }
}
for (const name of readdirSync(tmpdir())) {
  const pid = /^sd-(?:graphic|frames)-(\d+)-[^-]+$/.exec(name)?.[1];
  if (pid && !running(Number(pid))) removeTemp(join(tmpdir(), name));
}
process.on('exit', () => {
  for (const edge of browsers) edge.kill();
  for (const dir of temps) removeTemp(dir);
  for (const dir of temps) console.error(`could not remove ${dir}: the next render will try again`);
});
for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP', 'SIGBREAK']) {
  if (signal !== 'SIGBREAK' || process.platform === 'win32') process.on(signal, () => process.exit(130));
}

// Edge, headless, on a free port it writes into its profile folder, with the page loaded and every
// animation paused at 0.
async function launch() {
  const profile = makeTemp('graphic');
  const edge = spawn(EDGE, [
    '--headless=new',
    '--remote-debugging-port=0',
    `--user-data-dir=${profile}`,
    '--hide-scrollbars',
    '--force-device-scale-factor=1',
    '--no-first-run',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    '--disable-backgrounding-occluded-windows',
    'about:blank',
  ]);
  browsers.add(edge);
  const b = { profile, edge, socket: null };
  try {
    let port;
    for (let i = 0; i < 100 && !port; i++) {
      await sleep(100);
      const f = join(profile, 'DevToolsActivePort');
      if (existsSync(f)) port = readFileSync(f, 'utf8').split('\n')[0].trim();
    }
    if (!port) throw new Stalled('Edge did not open its debugging port');
    let pageWs;
    for (let i = 0; i < 50 && !pageWs; i++) {
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      pageWs = list.find((t) => t.type === 'page')?.webSocketDebuggerUrl;
      if (!pageWs) await sleep(100);
    }
    if (!pageWs) throw new Stalled('Edge opened no page');
    const socket = new WebSocket(pageWs);
    b.socket = socket;
    await new Promise((ok, fail) => {
      socket.addEventListener('open', ok);
      socket.addEventListener('error', () => fail(new Stalled('CDP connection failed')));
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
    b.send = (method, params = {}) =>
      new Promise((ok, fail) => {
        const id = ++next;
        const timer = setTimeout(() => {
          waiting.delete(id);
          fail(new Stalled(`${method}: no answer from Edge in ${CALL_MS / 1000} s`));
        }, CALL_MS);
        waiting.set(id, (m) => {
          clearTimeout(timer);
          if (m.error) fail(new Error(`${method}: ${m.error.message}`));
          else ok(m.result);
        });
        socket.send(JSON.stringify({ id, method, params }));
      });
    b.evaluate = async (expression) =>
      (await b.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }))
        .result.value;
    await b.send('Emulation.setDeviceMetricsOverride', {
      width: w,
      height: h,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await b.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
    await b.send('Page.navigate', { url: pathToFileURL(resolve(html)).href });
    for (let i = 0; i < 100; i++) {
      if ((await b.evaluate('document.readyState')) === 'complete') break;
      await sleep(100);
    }
    await b.evaluate('document.fonts.ready.then(() => true)');
    // Pause everything at 0 and find the longest animation.
    b.longest = await b.evaluate(`Math.max(0, ...document.getAnimations().map((a) => {
      a.pause(); a.currentTime = 0;
      const t = a.effect.getComputedTiming();
      return Number.isFinite(t.endTime) ? t.endTime / 1000 : 0;
    }))`);
    return b;
  } catch (e) {
    await close(b);
    throw e;
  }
}

async function close(b) {
  try {
    b.socket?.close();
  } catch {
    // already gone
  }
  b.edge.kill();
  browsers.delete(b.edge);
  await sleep(300);
  removeTemp(b.profile);
}

let b = null;
let relaunches = 0;
// Runs one step against the browser; a stall relaunches Edge and runs the step again.
async function step(fn) {
  for (;;) {
    try {
      if (!b) b = await launch();
      return await fn(b);
    } catch (e) {
      if (!(e instanceof Stalled)) throw e;
      if (relaunches >= RELAUNCHES) throw new Error(`${e.message}; gave up after ${RELAUNCHES} relaunches`);
      relaunches++;
      console.log(`${e.message}: relaunching Edge (${relaunches}/${RELAUNCHES})`);
      if (b) await close(b);
      b = null;
    }
  }
}

// Seek every animation to t, then wait for two painted frames; the timer is the fallback when the
// page gets no animation frames (headless Edge can stop sending them to a page it thinks is hidden).
const seek = (br, sec) =>
  br.evaluate(`(() => { for (const a of document.getAnimations()) { a.pause(); a.currentTime = ${sec * 1000}; }
    return new Promise((r) => { const t = setTimeout(() => r(true), 500);
      requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(t); r(true); })); }); })()`);
// Headless Edge sometimes hands back a frame the compositor hasn't finished painting (blank, or
// drawn in tiles): one such frame blinks a title or glitches a card. Keep a capture only when the
// next one is identical, i.e. the frame has settled.
let retakes = 0;
const shoot = async (br, file) => {
  let { data } = await br.send('Page.captureScreenshot', { format: 'png' });
  for (let k = 0; k < 8; k++) {
    const again = (await br.send('Page.captureScreenshot', { format: 'png' })).data;
    if (again === data) break;
    data = again;
    retakes++;
  }
  writeFileSync(file, Buffer.from(data, 'base64'));
};
const frameAt = (sec, file, settle = 0) =>
  step(async (br) => {
    await seek(br, sec);
    if (settle) {
      await sleep(settle);
      await seek(br, sec);
    }
    await shoot(br, file);
  });

try {
  const longest = await step(async (br) => br.longest);
  if (still) {
    mkdirSync(dirname(resolve(out)), { recursive: true });
    await frameAt(atArg != null ? Number(atArg) : longest, out);
    console.log(`${out}: ${w}x${h} at ${atArg ?? longest} s`);
  } else {
    const dur = durArg ? Number(durArg) : longest - from || 3;
    const frames = Math.round(dur * fps);
    const work = makeTemp('frames');
    const dir = keepPng ? out.replace(/\.[^.]+$/, '') : work;
    mkdirSync(dir, { recursive: true });
    const frameFile = (i) => join(dir, `f${String(i).padStart(5, '0')}.png`);
    for (let i = 0; i < frames; i++) await frameAt(from + i / fps, frameFile(i));
    // Verify: a frame that jumps away from both neighbours while they agree is a bad capture (a
    // blank or half-drawn frame can come back identical twice, so the settle check misses it).
    // Shoot those frames again until the sequence is clean.
    let repaired = 0;
    for (let pass = 0; pass < 4; pass++) {
      const bad = blinks(dir, fps);
      if (!bad.length) break;
      if (pass === 3) throw new Error(`frames still bad after 3 re-takes: ${bad.join(', ')}`);
      for (const i of bad) {
        await frameAt(from + i / fps, frameFile(i), 150);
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
    removeTemp(work);
    console.log(
      `${keepPng ? dir : out}: ${frames} frames, ${dur.toFixed(2)} s, ${w}x${h} @ ${fps}, ${retakes} unsettled captures retaken` +
        (relaunches ? `, Edge relaunched ${relaunches}x` : ''),
    );
  }
} finally {
  if (b) await close(b);
}

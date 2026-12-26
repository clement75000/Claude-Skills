// Final cut from a media project: a sim-session folder after compose.mjs, or any video brought in
// with import.mjs. An edit list of clips cut from <project>/segments/<seg>.*.mp4, made for a viewer
// who wants to follow the flight.
//
//   node edit.mjs <project dir> <edl.json> [--out final.mp4] [--plan]
//   → final.mp4 and final.chapters.txt (YouTube chapters: the intro at 0:00, then each phase)
//
// edl.json: { "ambient": "<step whose sound fills silent steps>",
//             "intro": { "seg", "in", "out", "title": "MUNICH – LYON", "sub": "AF7755 · A320neo" },
//             "outro": { "seg", "in", "out", "title": "…", "sub": "…", "recap": true, "titleAt": "top" },  // both required
//               ("titleAt": top | middle | bottom — put the titles where they don't cover the aircraft)
//               (centred titles, no inset or strip; the outro adds the phases flown: GATE › … › CLIMB)
//               ("drawn": true — the segment carries its own titles (bookends.mjs): none are added, its
//                dissolves are not taken for camera cuts, and "title" only names the chapter)
//             "phases": ["GATE", "PLANNING", …],          // optional: the progress strip's list
//             "progress": true,                            // false: no progress strip
//             "logo": true,                                // the product logo, small, top right (not on intro/outro)
//             "clips": [{ "seg": "50-pushback-start", "in": 2, "out": 72,
//                         "phase": "PUSHBACK",             // carried over to the next clips
//                         "title": "…", "sub": "…", "style": "lower" | "center",
//                         "pip": "auto" | "on" | "off",    // the app inset (default auto)
//                         "pipAt": "br" | "bl" | "tr", "pipSize": 420,  // corner (default: automatic), width
//                         "notes": [{ "at": 30, "text": "Engine 2 start", "for": 4 }],
//                         "still": { "file": "assets/sid.png", "crop": "W:H:X:Y", "from": 1, "to": 14 },
//                           (a chart is drawn with chart.mjs first: the flown route, a red ring round the
//                            landing runway; the plan lists each one that is not. "chart": false in the
//                            still says there is nothing to draw: a flight plan, a departure stand chart)
//                         "bed": "apron",                  // ambience bed mixed under (see "beds")
//                         "speed": 1 }],                   // > 1 only in taxi (refused elsewhere)
//             "beds": { "apron": { "seg", "in", "out", "gain": -12 } },  // steady ambience, looped
//             "minShot": 1 }                               // shortest shot on screen, seconds
//
// Viewer-first rules, enforced here:
//   - Real time. Only taxi may be fast-forwarded (a "×N" badge says so); elsewhere dead time is
//     cut out, never sped up.
//   - The viewer always knows the phase: a progress strip top left (n/N, phase name, one bar per
//     phase), a lower-third title when a phase starts (the phase name unless the clip has its own
//     title; "title": "" for none), optional captions ("notes", times in segment seconds).
//   - No raw cuts: every join inside a phase is a dissolve ("transition", 0.5 s), every phase change
//     and the intro and outro dip to black ("phaseTransition", 0.8 s), and the sound crossfades. A
//     camera change inside a clip is a join too. Clips overlap, so each join shortens the film; a
//     clip that goes straight on from the one before starts earlier, so its join does not show.
//     "cuts": { "<seg>": { "add": [s], "skip": [s] } } corrects the camera cuts found in a segment.
//   - The app inset (PiP) shows while the app is used — taps, checklist checks, screen changes from
//     logs/<seg>.log and logs/<seg>.inputs.jsonl — slides in 2.5 s before and out 4 s after; gaps
//     under 12 s stay visible, and windows near a cut join across it, so it never blinks.
//     "pip": "on" keeps it (e.g. taxi with the app following on the map), "off" hides it.
//   - Best takes (sim-session logs/<seg>.shots.jsonl, "keep": "must": the travelling plans the
//     pilot played from CAM › VIEWS, and Shot Director takes played to the end) stay in the cut whole, in real time, with the inset off (auto):
//     a cut that drops or speeds one up is refused, unless the EDL lists it in
//     "dropShots": ["<seg>@<t0>"] (the user agreed to lose it).
//   - No shot under a second: clips are split at the simulator's camera changes (scene detection,
//     cached in segments/<seg>.game.mp4.cuts.json) and shots shorter than minShot are cut out.
//   - No long silence: a clip with "bed" gets a looped ambience under its own sound, ducked by it.
// --plan prints the cut (durations, phases, PiP windows, shots cut) without encoding.
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { BRAND, FFMPEG, esc, keepShots, run, sceneCuts, splitAtCuts } from './ff.mjs';
import { FPS, ffmpeg, joinFrames, joinSoft, pool, timeline } from './join.mjs';

const session = resolve(process.argv[2]);
const edl = JSON.parse(readFileSync(resolve(process.argv[3]), 'utf8'));
const outIdx = process.argv.indexOf('--out');
// A bare --out name lands in the session folder, next to final.mp4 (not in the working directory).
const out = outIdx > 0 ? resolve(session, process.argv[outIdx + 1]) : join(session, 'final.mp4');
const planOnly = process.argv.includes('--plan');
const work = join(session, 'edit');
mkdirSync(work, { recursive: true });

const TITLE_FONT = 'C\\:/Windows/Fonts/bahnschrift.ttf';
const SUB_FONT = 'C\\:/Windows/Fonts/segoeui.ttf';
const f3 = (n) => n.toFixed(3);

// PiP layout (same as compose.mjs) and timing, in seconds of the final cut.
const MARGIN = 28;
const PIP = { lead: 2.5, tail: 4, merge: 12, edge: 3, slide: 0.5, min: 6 };
const FADE = 0.4; // from and to black, at the start and the end of the film
const HARD = 0.005; // audio only, at a clip's edge under the crossfade (no click)

const segFile = (seg, kind) => join(session, 'segments', `${seg}${kind ? `.${kind}` : ''}.mp4`);

// --- When the app is used, in segment seconds ----------------------------------------------------
const marks = new Map();
if (existsSync(join(session, 'marks.jsonl')))
  for (const line of readFileSync(join(session, 'marks.jsonl'), 'utf8').split('\n').filter(Boolean))
    try {
      const m = JSON.parse(line);
      marks.set(m.step, m);
    } catch {
      /* a torn line */
    }
// Log times count from the step's start (startMs); the segment from the game's first frame.
const USE = /^(pressed |checklist |tap › |input › |key |page |click .* blocked|CHECK click)/;
const useCache = new Map();
const shiftOf = (seg) => {
  const m = marks.get(seg);
  return m?.startMs && m?.gameStartMs ? (m.startMs - m.gameStartMs) / 1000 : 0;
};
function appUse(seg) {
  if (useCache.has(seg)) return useCache.get(seg);
  const shift = shiftOf(seg);
  const times = [];
  const logFile = join(session, 'logs', `${seg}.log`);
  if (existsSync(logFile))
    for (const line of readFileSync(logFile, 'utf8').split('\n')) {
      const l = line.match(/^\[(\d+(?:\.\d+)?)s\] (.*)$/);
      if (l && USE.test(l[2])) times.push(Number(l[1]) + shift);
    }
  const inputs = join(session, 'logs', `${seg}.inputs.jsonl`);
  if (existsSync(inputs))
    for (const line of readFileSync(inputs, 'utf8').split('\n').filter(Boolean))
      try {
        const e = JSON.parse(line);
        if (['tap', 'input', 'key', 'page'].includes(e.kind)) times.push(e.t + shift);
      } catch {
        /* a torn line */
      }
  times.sort((a, b) => a - b);
  useCache.set(seg, times);
  return times;
}

// --- Best takes: the moves the pilot played (CAM › VIEWS, Shot Director), in segment seconds ------
const bestTakes = [];
const logsDir = join(session, 'logs');
if (existsSync(logsDir))
  for (const f of readdirSync(logsDir).filter((n) => n.endsWith('.shots.jsonl'))) {
    const seg = f.replace(/\.shots\.jsonl$/, '');
    for (const line of readFileSync(join(logsDir, f), 'utf8').split('\n').filter(Boolean))
      try {
        const s = JSON.parse(line);
        if (s.keep === 'must')
          bestTakes.push({ ...s, seg, a: s.t0 + shiftOf(seg), b: s.t1 + shiftOf(seg) });
      } catch {
        /* a torn line */
      }
  }
const takeId = (s) => `${s.seg}@${s.t0}`;

// --- Plan: phases, speeds, fades, PiP windows ----------------------------------------------------
const isTaxi = (c, phase) => c.taxi === true || /taxi/i.test(phase ?? '');
// Every film opens on an intro and closes on an outro: centred titles, no inset, no strip.
for (const k of ['intro', 'outro'])
  if (!edl[k]?.seg || !edl[k]?.title)
    throw new Error(
      `edl.${k} missing: { "seg", "in", "out", "title", "sub" } — every cut has an intro and an outro`,
    );
const flown = edl.phases ?? [...new Set(edl.clips.map((c) => c.phase).filter(Boolean))];
const bookend = (c, recap) => ({
  pip: 'off',
  ...c,
  recap,
  style: 'center',
  phase: undefined,
  speed: 1,
});
const listed = [
  bookend(edl.intro, ''),
  ...edl.clips,
  // The outro recaps the phases flown unless it says otherwise ("recap": false).
  bookend(edl.outro, edl.outro.recap === false ? '' : flown.join('  ›  ')),
];

// --- No shot under a second ----------------------------------------------------------------------
// A camera change just inside a clip's in or out point, or two changes close together, flashes a
// shot the viewer cannot read. Each clip is split at the simulator's camera cuts (segments/
// <seg>.game.mp4, scanned once) and every shot shorter than edl.minShot (1 s, on screen) is
// dropped; an edge that runs straight into the next clip of the same segment is not a cut.
const MIN_SHOT = edl.minShot ?? 1;
const cutCache = new Map();
const drawn = new Set([edl.intro, edl.outro].filter((c) => c.drawn).map((c) => c.seg));
const camCuts = (seg) => {
  if (drawn.has(seg)) return [];
  if (!cutCache.has(seg)) {
    const g = segFile(seg, 'game');
    const { add = [], skip = [] } = edl.cuts?.[seg] ?? {};
    const found = sceneCuts(existsSync(g) ? g : segFile(seg));
    cutCache.set(
      seg,
      [...found.filter((t) => !skip.some((x) => Math.abs(x - t) < 0.05)), ...add].sort(
        (x, y) => x - y,
      ),
    );
  }
  return cutCache.get(seg);
};
const shotLog = [];
const allClips = [];
let listedPhase;
for (const [i, c] of listed.entries()) {
  const phaseStarts = c.style !== 'center' && (c.phase ?? listedPhase) !== listedPhase;
  if (c.style !== 'center') listedPhase = c.phase ?? listedPhase;
  const near = (x, y) => Math.abs(x - y) < 0.05;
  const prev = listed[i - 1];
  const next = listed[i + 1];
  const speed = c.speed ?? 1;
  let { keep, dropped } = keepShots(camCuts(c.seg), c.in, c.out, {
    speed,
    min: MIN_SHOT,
    openStart: prev?.seg === c.seg && near(prev.out, c.in),
    openEnd: next?.seg === c.seg && near(next.in, c.out),
  });
  if (!keep.length) {
    if (c.style === 'center')
      throw new Error(`clip ${i}: every shot of the intro/outro is under ${MIN_SHOT} s`);
    shotLog.push(`clip ${c.seg} ${c.in}-${c.out}: only shots under ${MIN_SHOT} s, left out`);
    continue;
  }
  // A camera change inside a clip is a join like the others; no part runs into the next camera.
  // (A sliver left between a camera change and an edge shared with the next clip goes too.)
  const parts = keep.flatMap((r) => splitAtCuts(camCuts(c.seg), r.in, r.out));
  const long = parts.filter((r) => (r.out - r.in) / speed >= MIN_SHOT);
  keep = long.length ? long : parts;
  // Intro and outro stay one shot: the longest part.
  if (c.style === 'center' && keep.length > 1)
    keep = [keep.reduce((x, y) => (y.out - y.in > x.out - x.in ? y : x))];
  for (const [a, b] of dropped)
    shotLog.push(
      `shot under ${MIN_SHOT} s cut: ${c.seg} ${a.toFixed(1)}-${b.toFixed(1)} (${(b - a).toFixed(1)} s)`,
    );
  if (c.still && c.still.chart !== false && !existsSync(resolve(session, `${c.still.file}.json`)))
    shotLog.push(
      `chart not drawn: ${c.still.file} has no flown route or landing runway ring (chart.mjs; "chart": false in the still if there is nothing to draw)`,
    );
  const sa = c.still ? c.in + (c.still.from ?? 0.8) * speed : 0;
  const sb = c.still
    ? c.still.to !== undefined
      ? c.in + c.still.to * speed
      : c.out - 0.8 * speed
    : 0;
  // The lower third goes on the first part long enough to read it (4 s on screen), once.
  const titled = Math.max(
    0,
    keep.findIndex((r) => (r.out - r.in) / speed >= 4),
  );
  for (const [j, r] of keep.entries()) {
    const part = { ...c, in: r.in, out: r.out };
    if (keep.length > 1 && c.style !== 'center') {
      if (j === titled) part.title = c.title ?? (phaseStarts ? listedPhase : '');
      else {
        part.title = '';
        delete part.sub;
      }
    }
    if (c.notes) part.notes = c.notes.filter((n) => n.at >= r.in - 0.5 && n.at < r.out);
    if (c.still) {
      const from = Math.max(0, (sa - r.in) / speed);
      const to = Math.min((r.out - r.in) / speed, (sb - r.in) / speed);
      if (to - from >= 2) part.still = { ...c.still, from, to };
      else delete part.still;
    }
    allClips.push(part);
  }
}
let phase;
const plan = allClips.map((c, i) => {
  if (!(c.out > c.in)) throw new Error(`clip ${i} (${c.seg}): out must be after in`);
  if (!existsSync(segFile(c.seg))) throw new Error(`clip ${i}: no segments/${c.seg}.mp4 (compose)`);
  const prevPhase = phase;
  phase = c.phase ?? phase;
  const speed = c.speed ?? 1;
  if (speed > 1 && !isTaxi(c, phase))
    throw new Error(
      `clip ${i} (${c.seg} ${c.in}-${c.out}, ${phase ?? 'no phase'}): ×${speed} refused — the cut ` +
        'runs in real time except taxi. Cut the dead time out instead (split the clip).',
    );
  const center = c.style === 'center';
  const phaseStart = !center && phase !== undefined && phase !== prevPhase;
  const title = c.title !== undefined ? c.title : phaseStart ? phase : '';
  return { ...c, i, phase, speed, center, title, dur: (c.out - c.in) / speed };
});
// Joins: a dip to black at a phase change and around the opening and closing titles, a dissolve
// everywhere else. A clip that goes straight on from the one before starts earlier by the length of
// the join, so both show the same frames during it and nothing is seen.
const JOIN = edl.transition ?? 0.5;
const PHASE_JOIN = edl.phaseTransition ?? 0.8;
for (const [k, p] of plan.entries()) {
  const prev = plan[k - 1];
  p.fadeIn = !prev;
  p.fadeOut = k === plan.length - 1;
  // Whole frames: in on a frame of the source, out right after the last one shown.
  p.in = Math.max(0, Math.round(p.in * FPS) / FPS - 0.008);
  p.n = Math.max(1, Math.floor(((p.out - p.in) / p.speed) * FPS + 0.01));
  p.out = p.in + (p.n * p.speed) / FPS;
  p.black = !prev || prev.phase !== p.phase || prev.center || p.center;
  if (prev) {
    p.join = {
      type: p.black ? 'fadeblack' : 'fade',
      n: joinFrames(p.black ? PHASE_JOIN : JOIN, prev.n, p.n),
    };
    const goesOn = !p.black && prev.seg === p.seg && prev.speed === 1 && p.speed === 1;
    const cut = camCuts(p.seg).some((t) => t > prev.out - 0.02 && t < p.in + 0.02);
    if (goesOn && !cut && Math.abs(prev.out - p.in) < 0.05) {
      p.in -= p.join.n / FPS;
      p.n += p.join.n;
      if (p.still) {
        p.still.from = (p.still.from ?? 0.8) + p.join.n / FPS;
        if (p.still.to !== undefined) p.still.to += p.join.n / FPS;
      }
    }
  }
  p.dur = p.n / FPS;
}
const { starts, total: totalFrames } = timeline(plan);
for (const [k, p] of plan.entries()) p.at = starts[k] / FPS;
const phases = edl.phases ?? [...new Set(plan.map((p) => p.phase).filter(Boolean))];

let warnedBaked = false;
for (const p of plan) {
  // .game = the picture alone; .pip = the app inset layer (absent for an imported video without
  // --app: no inset). Without .game (an old compose) only the baked preview exists, inset always on.
  p.layered = existsSync(segFile(p.seg, 'game'));
  p.hasPip = p.layered && existsSync(segFile(p.seg, 'pip'));
  if (!p.layered && !warnedBaked) {
    console.log('WARNING: no .game layer (re-run compose.mjs): the PiP stays on everywhere');
    warnedBaked = true;
  }
  const mode = p.pip ?? 'auto';
  if (!p.hasPip || mode === 'off') p.windows = [];
  else if (mode === 'on') p.windows = [[-1, p.dur + 1]];
  else {
    const raw = appUse(p.seg)
      .map((t) => (t - p.in) / p.speed)
      .filter((t) => t > -PIP.tail && t < p.dur + PIP.lead)
      .map((t) => [t - PIP.lead, t + PIP.tail]);
    const merged = [];
    for (const w of raw) {
      const last = merged.at(-1);
      if (last && w[0] - last[1] < PIP.merge) last[1] = Math.max(last[1], w[1]);
      else merged.push([...w]);
    }
    // The inset slides out over a best take: the pilot set that shot up for the film.
    const holes = bestTakes
      .filter((s) => s.seg === p.seg)
      .map((s) => [(s.a - p.in) / p.speed, (s.b - p.in) / p.speed]);
    p.windows = merged.flatMap((w) =>
      holes.reduce(
        (parts, [ha, hb]) =>
          parts.flatMap(([a, b]) =>
            hb <= a || ha >= b
              ? [[a, b]]
              : [...(ha > a ? [[a, ha]] : []), ...(hb < b ? [[hb, b]] : [])],
          ),
        [w],
      ),
    );
  }
}
// No slide out-and-in around a cut: a window near the clip's edge runs to it, and if the inset is
// up at the end of one clip and comes back soon in the next, it stays up across the cut.
for (const p of plan)
  for (const w of p.windows) {
    if (w[0] < PIP.edge) w[0] = -1;
    if (w[1] > p.dur - PIP.edge) w[1] = p.dur + 1;
    // Never on screen for a moment only: at least PIP.min seconds once it is up.
    if (Math.min(w[1], p.dur) - Math.max(w[0], 0) < PIP.min)
      w[1] = Math.min(p.dur + 1, Math.max(w[0], 0) + PIP.min);
  }
for (const [k, p] of plan.entries()) {
  const next = plan[k + 1];
  if (!next || next.black) continue;
  const last = p.windows.at(-1);
  const first = next.windows[0];
  const upAtEnd = last && last[1] > p.dur;
  const upAtStart = first && first[0] < 0;
  if (upAtEnd && first && first[0] < PIP.merge) first[0] = -1;
  if (upAtStart && last && p.dur - last[1] < PIP.merge) last[1] = p.dur + 1;
}

// --- Where the inset goes: the corner that hides the least of the picture ----------------------
// The aircraft (or whatever the shot is about) is where the detail is: sample frames while the
// inset is up, measure edge density under each candidate corner, and move off bottom-right only
// for a clear gain. Bottom-left is out when the clip shows a lower-third title, top-right when the
// logo is on. "pipAt": "br" | "bl" | "tr" forces a corner, "pipSize" the width (default 576).
const PIP_ASPECT = 820 / 1180;
const GRID = { w: 192, h: 108 }; // analysis size (1920×1080 / 10)
const PIP_BUSY = 1.5; // mean edge level above which a corner holds the subject
const PIP_SKY = 110; // top-quarter brightness above which the shot is outside…
const PIP_GROUND = 49; // …when the bottom quarter is not the dark cockpit panel
const cachePath = join(work, 'placement.json');
const cache = existsSync(cachePath) ? JSON.parse(readFileSync(cachePath, 'utf8')) : {};
function edges(seg, t) {
  const key = `${seg}@${t.toFixed(1)}`;
  if (cache[key]) return Buffer.from(cache[key], 'base64');
  const r = spawnSync(
    FFMPEG,
    [
      '-v',
      'error',
      '-ss',
      String(t),
      '-i',
      segFile(seg, 'game'),
      '-frames:v',
      '1',
      '-vf',
      `scale=${GRID.w}:${GRID.h},edgedetect=low=0.08:high=0.25,format=gray`,
      '-f',
      'rawvideo',
      '-',
    ],
    { maxBuffer: 1 << 20 },
  );
  const buf = r.stdout?.length === GRID.w * GRID.h ? r.stdout : Buffer.alloc(GRID.w * GRID.h);
  cache[key] = buf.toString('base64');
  return buf;
}
/** Mean brightness (0–255) of the frame's top and bottom quarters. */
function levels(seg, t) {
  const key = `Q${seg}@${t.toFixed(1)}`;
  if (cache[key] === undefined) {
    const r = spawnSync(
      FFMPEG,
      [
        '-v',
        'error',
        '-ss',
        String(t),
        '-i',
        segFile(seg, 'game'),
        '-frames:v',
        '1',
        '-vf',
        `scale=${GRID.w}:${GRID.h},format=gray`,
        '-f',
        'rawvideo',
        '-',
      ],
      { maxBuffer: 1 << 20 },
    );
    const buf = r.stdout ?? Buffer.alloc(0);
    const q = GRID.w * Math.round(GRID.h / 4);
    const mean = (part) => (part.length ? part.reduce((s, v) => s + v, 0) / part.length : 0);
    cache[key] = [mean(buf.subarray(0, q)), mean(buf.subarray(buf.length - q))];
  }
  return cache[key];
}
const box = (corner, width) => {
  const w = Math.round((width / 1920) * GRID.w);
  const h = Math.round(w * PIP_ASPECT);
  const m = Math.round(MARGIN / 10);
  const x = corner === 'bl' ? m : GRID.w - w - m;
  const y = corner === 'tr' ? m : GRID.h - h - m;
  return { x, y, w, h };
};
const detail = (buf, b) => {
  let sum = 0;
  for (let y = b.y; y < b.y + b.h; y++)
    for (let x = b.x; x < b.x + b.w; x++) sum += buf[y * GRID.w + x] ?? 0;
  return sum / (b.w * b.h);
};
let prevCorner = 'br';
let prevUpAtEnd = false;
for (const p of plan) {
  p.pipW = p.pipSize ?? 576;
  if (!p.hasPip || !p.windows.length) {
    p.corner = 'br';
    prevUpAtEnd = false;
    continue;
  }
  const allowed = ['br', ...(p.title && !p.center ? [] : ['bl']), ...(edl.logo ? [] : ['tr'])];
  if (p.pipAt) p.corner = p.pipAt;
  else {
    const samples = [];
    for (const [a, b] of p.windows) {
      const lo = Math.max(0, a);
      const hi = Math.min(p.dur, b);
      for (const f of [0.2, 0.5, 0.8]) samples.push(p.in + (lo + (hi - lo) * f) * p.speed);
    }
    const picks = samples.slice(0, 6).map((t) => edges(p.seg, t));
    const score = Object.fromEntries(
      allowed.map((c) => [
        c,
        picks.reduce((s, buf) => s + detail(buf, box(c, p.pipW + 6)), 0) / picks.length,
      ]),
    );
    const best = allowed.reduce((a, c) => (score[c] < score[a] ? c : a), 'br');
    // The inset keeps its place unless that place is busy (the subject is there) and another
    // corner is clearly emptier; across a cut where it stays up, it moves only for a bigger gain.
    const continuing = prevUpAtEnd && p.windows[0][0] < 0 && allowed.includes(prevCorner);
    const base = continuing ? prevCorner : 'br';
    // Only outside views, where the aircraft is the subject: sky at the top and no dark
    // glareshield at the bottom (a cockpit pilot view has both a bright windshield and a dark
    // panel). Cockpit shots keep the inset where it always is.
    const lv = samples.slice(0, 6).map((t) => levels(p.seg, t));
    const outside =
      lv.reduce((s, [top]) => s + top, 0) / lv.length > PIP_SKY &&
      lv.reduce((s, [, bottom]) => s + bottom, 0) / lv.length > PIP_GROUND;
    const move =
      outside && score[base] > PIP_BUSY && score[best] < (continuing ? 0.3 : 0.4) * score[base];
    p.corner = move ? best : base;
    p.scores = score;
  }
  prevCorner = p.corner;
  prevUpAtEnd = p.windows.at(-1)[1] > p.dur;
}
writeFileSync(cachePath, JSON.stringify(cache));

const total = totalFrames / FPS;
for (const p of plan) {
  const win = p.windows.map(
    ([a, b]) => `${Math.max(0, a).toFixed(0)}-${Math.min(p.dur, b).toFixed(0)}`,
  );
  console.log(
    `clip ${String(p.i).padStart(2)} ${p.seg} ${p.in.toFixed(2)}-${p.out.toFixed(2)}${p.speed !== 1 ? ` ×${p.speed}` : ''} → ` +
      `${p.dur.toFixed(1)} s  [${p.phase ?? '—'}]${p.title ? ` "${p.title}"` : ''}` +
      `  pip ${!p.layered ? 'baked' : !p.hasPip ? 'none' : win.length ? `${win.join(',')} ${p.corner}${p.pipW !== 576 ? ` ${p.pipW}px` : ''}` : 'hidden'}  at ${p.at.toFixed(2)}${p.join ? ` (${p.join.type} ${(p.join.n / FPS).toFixed(1)} s)` : ''}`,
  );
}
console.log(
  `total ${Math.floor(Math.round(total) / 60)} min ${Math.round(total) % 60} s, ${phases.length} phases`,
);
// YouTube chapters: the intro at 0:00, then each phase's first clip (needs ≥ 3, each ≥ 10 s).
const chapters = [];
for (const p of plan) {
  // The chapter starts once its picture is in, not in the middle of the dip to black.
  const at = p.at + (p.join ? p.join.n / FPS / 2 : 0);
  if (p.i === 0 || (p.title && p.phase && !p.center) || (p.center && p.i === plan.length - 1))
    chapters.push(
      `${Math.floor(at / 60)}:${String(Math.floor(at % 60)).padStart(2, '0')} ${p.i === 0 || p.center ? p.title : p.phase}`,
    );
}
const chaptersFile = join(dirname(out), `${basename(out, '.mp4')}.chapters.txt`);
writeFileSync(chaptersFile, `${chapters.join('\n')}\n`);
console.log(`chapters → ${chaptersFile}`);
for (const line of shotLog) console.log(line);

// Every best take whole and in real time, or listed in dropShots.
const dropped = new Set(edl.dropShots ?? []);
const missing = [];
for (const s of bestTakes) {
  const len = s.b - s.a;
  let kept = 0;
  let fast = false;
  for (const p of plan.filter((c) => c.seg === s.seg)) {
    const overlap = Math.min(p.out, s.b) - Math.max(p.in, s.a);
    if (overlap <= 0) continue;
    if (p.speed !== 1) fast = true;
    else kept += overlap;
  }
  const whole = kept >= len - 1 && !fast;
  const where = `${s.seg} ${s.a.toFixed(1)}-${s.b.toFixed(1)}`;
  if (whole) console.log(`best take ★ ${s.what} (${where}): kept`);
  else if (dropped.has(takeId(s)))
    console.log(`best take ★ ${s.what} (${where}): dropped (dropShots)`);
  else
    missing.push(
      `${s.what} (${where}, dropShots id "${takeId(s)}"): ${fast ? 'sped up' : `${Math.round((100 * kept) / len)} % in the cut`}`,
    );
}
if (missing.length)
  throw new Error(
    `best takes the pilot played (CAM › VIEWS, Shot Director) must be in the cut, whole and in real time:\n  ` +
      `${missing.join('\n  ')}\nAdd a clip covering each one, or list its id in edl.dropShots if the ` +
      'user agrees to lose it.',
  );
if (planOnly) process.exit(0);

// --- Encode ----------------------------------------------------------------------------------------
const ambient = join(work, 'ambient.wav');
if (edl.ambient) run(['-i', segFile(edl.ambient), '-vn', '-ac', '2', '-ar', '48000', ambient]);
// A sim-session take without game.wav was recorded silent; an imported video keeps its own sound.
const hasSound = (seg) =>
  !existsSync(join(session, 'video', seg)) || existsSync(join(session, 'video', seg, 'game.wav'));

// --- Ambience beds -------------------------------------------------------------------------------
// A walk-around, a crane shot or a high orbit can sit in near silence for half a minute. A bed
// (edl.beds: { "<name>": { "seg", "in", "out" (segment s of steady, clean ambience), "gain" (dB) } },
// and "bed": "<name>" | { "name", "gain" } on a clip) is looped seamlessly (2 s crossfades) and
// mixed under the clip's own sound, ducked by it: it fills the gaps and steps back when the game
// speaks. Its offset follows the cut's running time, so it flows on across the joins.
const BED_XFADE = 2;
const bedSpec = (p) => {
  if (!p.bed) return undefined;
  const name = typeof p.bed === 'string' ? p.bed : p.bed.name;
  const def = edl.beds?.[name];
  if (!def) throw new Error(`clip ${p.i}: no bed "${name}" in edl.beds`);
  return {
    name,
    def,
    gain: (typeof p.bed === 'object' ? p.bed.gain : undefined) ?? def.gain ?? -10,
  };
};
const bedFiles = new Map();
function bedFile(name, def) {
  if (bedFiles.has(name)) return bedFiles.get(name);
  const len = def.out - def.in;
  if (len < 3 * BED_XFADE) throw new Error(`bed "${name}": at least ${3 * BED_XFADE} s of sound`);
  const longest = Math.max(...plan.filter((p) => bedSpec(p)?.name === name).map((p) => p.dur));
  const want = Math.max(300, longest + 60);
  const n = Math.max(2, Math.ceil((want - BED_XFADE) / (len - BED_XFADE)));
  const f = join(work, `bed-${name}.wav`);
  let g = `[0:a]atrim=${def.in}:${def.out},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,asplit=${n}${Array.from({ length: n }, (_, j) => `[c${j}]`).join('')}`;
  let last = 'c0';
  for (let j = 1; j < n; j++) {
    g += `;[${last}][c${j}]acrossfade=d=${BED_XFADE}:c1=qsin:c2=qsin[x${j}]`;
    last = `x${j}`;
  }
  run([
    '-i',
    segFile(def.seg ?? edl.intro.seg, 'game'),
    '-filter_complex',
    g,
    '-map',
    `[${last}]`,
    f,
  ]);
  const total = n * len - (n - 1) * BED_XFADE;
  bedFiles.set(name, { f, total });
  return bedFiles.get(name);
}

const atempo = (speed) => {
  const parts = [];
  let s = speed;
  while (s > 2) {
    parts.push('atempo=2');
    s /= 2;
  }
  while (s < 0.5) {
    parts.push('atempo=0.5');
    s /= 0.5;
  }
  parts.push(`atempo=${s.toFixed(4)}`);
  return parts.join(',');
};
// drawtext expands its text: "%" starts a sequence ("CG 34.7 %" fails with "Stray %") and "\"
// escapes the next character. Escape both so titles, captions and labels print as written.
const textFile = (name, text) => {
  const f = join(work, name);
  writeFileSync(f, text.replace(/[\\%]/g, '\\$&'));
  return esc(f);
};
// Opacity of a text that fades in at a, holds, and fades out at b (output seconds).
const fadeAlpha = (a, b) =>
  `if(lt(t,${f3(a)}),0,if(lt(t,${f3(a + 0.5)}),(t-${f3(a)})/0.5,if(lt(t,${f3(b - 0.6)}),1,if(lt(t,${f3(b)}),(${f3(b)}-t)/0.6,0))))`;

const SEP = '  ›  ';
/** Splits "A › B › …" into balanced lines of at most ~70 characters, upper case. */
function recapLines(recap) {
  if (!recap) return [];
  const items = recap.toUpperCase().split(SEP);
  const lines = Math.ceil(recap.length / 70);
  const per = Math.ceil(items.length / lines);
  const out = [];
  for (let i = 0; i < items.length; i += per) out.push(items.slice(i, i + per).join(SEP));
  return out;
}

/** The progress strip: one bar per phase (done, current, to come) over "n/N  PHASE". */
function progressStrip(p, k) {
  const idx = phases.indexOf(p.phase);
  if (edl.progress === false || p.center || idx < 0) return [];
  const x0 = 48;
  const y0 = 40;
  const n = phases.length;
  const bar = Math.max(14, Math.min(44, Math.floor(560 / n) - 6));
  const width = n * (bar + 6) - 6;
  const f = [`drawbox=x=${x0 - 12}:y=${y0 - 10}:w=${width + 24}:h=26:color=black@0.4:t=fill`];
  for (let j = 0; j < n; j++) {
    const x = x0 + j * (bar + 6);
    if (j === idx) f.push(`drawbox=x=${x}:y=${y0 - 2}:w=${bar}:h=10:color=white@1:t=fill`);
    else f.push(`drawbox=x=${x}:y=${y0}:w=${bar}:h=6:color=white@${j < idx ? 0.8 : 0.25}:t=fill`);
  }
  const ff = p.speed > 1 ? `    »  ×${p.speed}` : '';
  const label = textFile(`p-${k}.txt`, `${idx + 1}/${n}   ${p.phase.toUpperCase()}${ff}`);
  f.push(
    `drawtext=fontfile='${TITLE_FONT}':textfile='${label}':fontsize=30:fontcolor=white:x=${x0}:y=${y0 + 28}:box=1:boxcolor=black@0.4:boxborderw=12`,
  );
  return f;
}

const clips = [];
const encodes = [];
for (const [k, p] of plan.entries()) {
  const clipStart = p.at;
  const file = join(work, `clip-${String(k).padStart(2, '0')}.mp4`);
  const timed = `setpts=(PTS-STARTPTS)/${p.speed},fps=30`;
  const vf = [];
  vf.push(...progressStrip(p, k));
  for (const [j, note] of (p.notes ?? []).entries()) {
    const a = (note.at - p.in) / p.speed;
    const b = Math.min(p.dur, a + (note.for ?? 4));
    if (b <= a + 1) continue;
    vf.push(
      `drawtext=fontfile='${SUB_FONT}':textfile='${textFile(`n-${k}-${j}.txt`, note.text)}':fontsize=28:fontcolor=white:x=48:y=${p.center ? 48 : 128}:alpha='${fadeAlpha(a, b)}':box=1:boxcolor=black@0.5:boxborderw=12`,
    );
  }
  if (p.title && !p.drawn) {
    const tFile = textFile(`t-${k}.txt`, p.title);
    const sFile = textFile(`s-${k}.txt`, p.sub ?? '');
    // Centred titles (intro, outro) stay up for the whole shot; lower thirds hold ~4 s.
    const alpha = fadeAlpha(0, p.center ? p.dur - 0.2 : Math.min(4.2, p.dur - 0.4));
    if (p.center) {
      // The title block (title, sub, recap) sits where the shot leaves room for it — "titleAt":
      // "top" | "middle" (default) | "bottom" — so it never covers the aircraft.
      const recap = recapLines(p.recap);
      const height = 160 + recap.length * 44;
      const y0 = { top: '90', middle: 'h*0.38', bottom: `h-${height + 90}` }[p.titleAt ?? 'middle'];
      if (!y0) throw new Error(`titleAt "${p.titleAt}": use top, middle or bottom`);
      vf.push(
        `drawtext=fontfile='${TITLE_FONT}':textfile='${tFile}':fontsize=96:fontcolor=white:x=(w-tw)/2:y=${y0}:alpha='${alpha}':shadowcolor=black@0.6:shadowx=2:shadowy=2`,
        `drawtext=fontfile='${SUB_FONT}':textfile='${sFile}':fontsize=34:fontcolor=white@0.85:x=(w-tw)/2:y=${y0}+120:alpha='${alpha}':shadowcolor=black@0.6:shadowx=2:shadowy=2`,
        // The recap, in lines of at most ~70 characters (each centred), so it never runs off.
        ...recap.map(
          (line, j) =>
            `drawtext=fontfile='${TITLE_FONT}':textfile='${textFile(`r-${k}-${j}.txt`, line)}':fontsize=28:fontcolor=white@0.75:x=(w-tw)/2:y=${y0}+${184 + j * 44}:alpha='${alpha}':shadowcolor=black@0.6:shadowx=2:shadowy=2`,
        ),
      );
    } else
      vf.push(
        `drawtext=fontfile='${TITLE_FONT}':textfile='${tFile}':fontsize=58:fontcolor=white:x=72:y=h-250:alpha='${alpha}':box=1:boxcolor=black@0.45:boxborderw=18`,
        ...(p.sub
          ? [
              `drawtext=fontfile='${SUB_FONT}':textfile='${sFile}':fontsize=28:fontcolor=white@0.9:x=72:y=h-160:alpha='${alpha}':box=1:boxcolor=black@0.45:boxborderw=12`,
            ]
          : []),
      );
  }
  if (p.fadeIn) vf.push(`fade=t=in:st=0:d=${FADE}`);
  if (p.fadeOut) vf.push(`fade=t=out:st=${f3(Math.max(0, p.dur - FADE))}:d=${FADE}`);

  // Inputs: 0 = picture (game layer, or the baked preview segment), 1 = PiP layer, then ambient.
  const inputs = [
    '-ss',
    f3(p.in),
    '-to',
    f3(p.out),
    '-i',
    segFile(p.seg, p.layered ? 'game' : ''),
  ];
  let nextInput = 1;
  let graph;
  if (p.hasPip && p.windows.length) {
    inputs.push('-ss', String(p.in), '-to', String(p.out), '-i', segFile(p.seg, 'pip'));
    nextInput++;
    // Shown fraction v(t) in [0,1], eased; the inset slides in from the right edge.
    const v = p.windows
      .map(([a, b]) => `clip((t-${f3(a)})/${PIP.slide},0,1)*clip((${f3(b)}-t)/${PIP.slide},0,1)`)
      .join('+');
    const shown = `st(0,clip(${v},0,1));ld(0)*ld(0)*(3-2*ld(0))`;
    graph =
      `[0:v]${timed}[bg];[1:v]${timed}${p.pipW !== 576 ? `,scale=${p.pipW + 6}:-2` : ''}[pip];` +
      `[bg][pip]overlay=x='${
        p.corner === 'bl'
          ? `${MARGIN}-(w+${MARGIN}+8)*(1-(${shown}))`
          : `W-w-${MARGIN}+(w+${MARGIN}+8)*(1-(${shown}))`
      }':y=${p.corner === 'tr' ? MARGIN : `H-h-${MARGIN}`}` +
      `:eval=frame:eof_action=pass:enable='gt(${v},0)'[base]`;
  } else graph = `[0:v]${timed}[base]`;
  // A still (chart, flight plan…) over the dimmed picture, the sound going on: "still": { "file"
  // (absolute, or relative to the session), "crop": "W:H:X:Y", "from"/"to" (clip seconds) }.
  if (p.still) {
    const img = resolve(session, p.still.file);
    if (!existsSync(img)) throw new Error(`clip ${k}: no still ${img}`);
    const a = p.still.from ?? 0.8;
    const b = Math.min(p.dur, p.still.to ?? p.dur - 0.8);
    const fades = `fade=t=in:st=${f3(a)}:d=0.6:alpha=1,fade=t=out:st=${f3(b - 0.6)}:d=0.6:alpha=1`;
    inputs.push('-loop', '1', '-framerate', '30', '-t', f3(p.dur), '-i', img);
    graph +=
      `;[${nextInput}:v]format=rgba${p.still.crop ? `,crop=${p.still.crop}` : ''},` +
      `scale=1720:1000:force_original_aspect_ratio=decrease,${fades}[img]` +
      `;color=c=black:s=1920x1080:r=30:d=${f3(p.dur)},format=rgba,colorchannelmixer=aa=0.65,${fades}[dim]` +
      `;[base][dim]overlay=0:0[dimmed];[dimmed][img]overlay=(W-w)/2:(H-h)/2:eof_action=pass[top]`;
    nextInput++;
  } else graph += `;[base]null[top]`;
  // Brand bug: the logo, small and slightly transparent, top right (not on the intro/outro).
  if (edl.logo && !p.center) {
    inputs.push('-loop', '1', '-framerate', '30', '-t', f3(p.dur), '-i', BRAND.logo);
    graph +=
      `;[${nextInput}:v]scale=84:84,format=rgba,colorchannelmixer=aa=0.85[bug]` +
      `;[top][bug]overlay=W-w-${MARGIN}:${MARGIN}:eof_action=pass[topb]`;
    graph += `;[topb]${vf.length ? vf.join(',') : 'null'}[v]`;
    nextInput++;
  } else graph += `;[top]${vf.length ? vf.join(',') : 'null'}[v]`;
  const useAmbient = !hasSound(p.seg) && edl.ambient;
  const ambientIdx = nextInput;
  if (useAmbient) inputs.push('-stream_loop', '-1', '-i', ambient);
  const aIn = useAmbient
    ? `[${ambientIdx}:a]atrim=0:${f3(p.dur)},asetpts=PTS-STARTPTS`
    : `[0:a]asetpts=PTS-STARTPTS${p.speed !== 1 ? `,${atempo(p.speed)}` : ''}`;
  let aMix = aIn;
  const bed = !useAmbient && bedSpec(p);
  if (bed) {
    const { f, total } = bedFile(bed.name, bed.def);
    const room = total - p.dur - 1;
    inputs.push('-ss', f3(room > 0 ? clipStart % room : 0), '-i', f);
    aMix =
      `${aIn},aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[g0][sc]` +
      `;[${ambientIdx}:a]atrim=0:${f3(p.dur)},asetpts=PTS-STARTPTS,volume=${bed.gain}dB[bd]` +
      `;[bd][sc]sidechaincompress=threshold=0.004:ratio=8:attack=40:release=1500[duck]` +
      `;[g0][duck]amix=inputs=2:normalize=0:duration=first`;
  }
  const aFadeIn = p.fadeIn ? FADE : HARD;
  const aFadeOut = p.fadeOut ? FADE : HARD;
  graph += `;${aMix},afade=t=in:st=0:d=${aFadeIn},afade=t=out:st=${f3(Math.max(0, p.dur - aFadeOut))}:d=${aFadeOut},aresample=48000[a]`;
  const args = [
    ...inputs,
    '-filter_complex',
    graph,
    ...['-map', '[v]', '-map', '[a]', '-t', f3(p.dur)],
    ...['-c:v', 'h264_nvenc', '-preset', 'p6', '-cq', '16', '-pix_fmt', 'yuv420p', '-r', '30'],
    ...['-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2'],
    file,
  ];
  encodes.push(async () => {
    await ffmpeg(args);
    console.log(`encoded clip ${k}`);
  });
  clips.push(file);
}
await pool(encodes);
await joinSoft(
  plan.map((p, k) => ({ file: clips[k], n: p.n, join: p.join })),
  out,
  work,
);
console.log(`final: ${out}`);

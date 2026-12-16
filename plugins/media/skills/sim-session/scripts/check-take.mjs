// Measures the smoothness of a take's game video: real frame rate and the moments it froze.
//
//   node check-take.mjs <session>/video/<take>/game.mkv [--min-ms 100]
//
// ddagrab repeats the last frame when no new one came from the screen in time, and NVENC encodes a
// repeat as a near-empty packet. A run of such packets is a freeze in the video: either the sim
// itself hitched (its fps fell, a scenery load) or the capture missed its ticks. Times are seconds
// into game.mkv (≈ into the take: see gameStartMs in marks.jsonl), to match against the take log
// (airborne, page changes…) and against what the pilot saw in the sim.
// Run by run-step after every recorded take; prints one summary line and the longest freezes.
import { execFileSync } from 'node:child_process';
import { closeSync, existsSync, openSync, readSync } from 'node:fs';
import { dirname, join } from 'node:path';

/** A packet this small (bytes) is a repeated frame: an encoded real 1080p+ frame is far larger. */
const REPEAT_BYTES = 400;

/**
 * Freezes in a list of packets (pts in s, size in bytes): runs of repeated frames, and gaps between
 * timestamps, of at least minMs.
 */
export function findFreezes(packets, minMs = 100) {
  const freezes = [];
  let runStart = null;
  let last = null;
  const close = (end) => {
    if (runStart !== null && (end - runStart) * 1000 >= minMs)
      freezes.push({ at: runStart, ms: Math.round((end - runStart) * 1000) });
    runStart = null;
  };
  const step = packets.length > 1 ? medianStep(packets) : 1 / 30;
  for (const p of packets) {
    if (last && p.pts - last.pts > 2.5 * step) {
      // A hole in the timestamps: nothing was written for that time.
      close(last.pts);
      if ((p.pts - last.pts - step) * 1000 >= minMs)
        freezes.push({ at: last.pts, ms: Math.round((p.pts - last.pts - step) * 1000) });
    }
    if (p.size < REPEAT_BYTES) {
      // The run starts at the previous (real) frame: that is the picture that stayed on screen.
      if (runStart === null) runStart = last?.pts ?? p.pts;
    } else close(p.pts);
    last = p;
  }
  if (last) close(last.pts + step);
  return freezes;
}

function medianStep(packets) {
  const d = [];
  for (let i = 1; i < packets.length; i++) d.push(packets[i].pts - packets[i - 1].pts);
  d.sort((a, b) => a - b);
  return d[Math.floor(d.length / 2)] || 1 / 30;
}

function ffprobePath() {
  if (process.env.FFPROBE) return process.env.FFPROBE;
  if (process.env.FFMPEG) {
    const sib = join(
      dirname(process.env.FFMPEG),
      process.platform === 'win32' ? 'ffprobe.exe' : 'ffprobe',
    );
    if (existsSync(sib)) return sib;
  }
  return 'ffprobe';
}

/** Reads the packets of a video and returns a summary of its smoothness. */
export function checkVideo(file, { minMs = 100, ffprobe = ffprobePath() } = {}) {
  const out = execFileSync(
    ffprobe,
    [
      '-v',
      'error',
      '-select_streams',
      'v:0',
      '-show_entries',
      'packet=pts_time,size',
      '-of',
      'csv=p=0',
      file,
    ],
    { encoding: 'utf8', maxBuffer: 1 << 30 },
  );
  const packets = out
    .split(/\r?\n/)
    .map((l) => l.split(','))
    .filter(([t, s]) => t && s && t !== 'N/A')
    .map(([t, s]) => ({ pts: Number(t), size: Number(s) }))
    .sort((a, b) => a.pts - b.pts);
  if (packets.length < 2) return { frames: packets.length, duration: 0, realFps: 0, freezes: [] };
  const duration = packets.at(-1).pts - packets[0].pts;
  const real = packets.filter((p) => p.size >= REPEAT_BYTES).length;
  return {
    frames: packets.length,
    duration,
    realFps: real / duration,
    freezes: findFreezes(packets, minMs),
  };
}

export function report(file, opts) {
  const r = checkVideo(file, opts);
  const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const frozen = r.freezes.reduce((a, f) => a + f.ms, 0) / 1000;
  const lines = [
    `smoothness ${file}: ${r.realFps.toFixed(1)} new frames/s over ${mmss(r.duration)}, ` +
      `${r.freezes.length} freezes ≥ ${opts?.minMs ?? 100} ms (${frozen.toFixed(1)} s frozen)`,
  ];
  for (const f of [...r.freezes].sort((a, b) => b.ms - a.ms).slice(0, 15))
    lines.push(`  freeze ${mmss(f.at)} (${f.at.toFixed(1)} s) ${f.ms} ms`);
  return lines.join('\n');
}

/**
 * Sound gaps in a take's game.wav (16-bit PCM): runs of digital silence of 4 ms - 1.5 s on every
 * channel, heard in the cut as a stutter. A longer silence is real (sim paused, sound off). Read in
 * chunks: a 90 min take is ~1 GB.
 */
export function checkSound(file) {
  const fd = openSync(file, 'r');
  try {
    const head = Buffer.alloc(4096);
    readSync(fd, head, 0, head.length, 0);
    let p = 12;
    let channels = 2;
    let rate = 48000;
    let data = -1;
    while (p + 8 <= head.length) {
      const id = head.toString('ascii', p, p + 4);
      const len = head.readUInt32LE(p + 4);
      if (id === 'fmt ') {
        channels = head.readUInt16LE(p + 10);
        rate = head.readUInt32LE(p + 12);
      }
      if (id === 'data') {
        data = p + 8;
        break;
      }
      p += 8 + len + (len % 2);
    }
    if (data < 0) throw new Error('no data chunk');
    const min = Math.round(0.004 * rate);
    const max = Math.round(1.5 * rate);
    const frameBytes = 2 * channels;
    const buf = Buffer.alloc(frameBytes << 20);
    const gaps = [];
    let frame = 0;
    let start = -1;
    let pos = data;
    for (;;) {
      const n = readSync(fd, buf, 0, buf.length, pos);
      const frames = Math.floor(n / frameBytes);
      if (frames === 0) break;
      pos += frames * frameBytes;
      for (let f = 0; f < frames; f++, frame++) {
        let quiet = true;
        for (let c = 0; quiet && c < channels; c++)
          if (Math.abs(buf.readInt16LE(f * frameBytes + 2 * c)) > 4) quiet = false;
        if (quiet && start < 0) start = frame;
        if (!quiet && start >= 0) {
          const len = frame - start;
          if (len >= min && len <= max && start > rate / 2) gaps.push([start / rate, len / rate]);
          start = -1;
        }
      }
    }
    return { duration: frame / rate, gaps };
  } finally {
    closeSync(fd);
  }
}

export function soundReport(file, recorder = '') {
  const r = checkSound(file);
  const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const total = r.gaps.reduce((a, [, l]) => a + l, 0);
  const bins = new Map();
  for (const [at, l] of r.gaps) {
    const b = Math.floor(at / 30) * 30;
    bins.set(b, (bins.get(b) ?? 0) + l);
  }
  const worst = [...bins].sort((a, b) => b[1] - a[1]).slice(0, 5);
  const lines = [
    `sound ${file}: ${r.gaps.length} gaps (${total.toFixed(1)} s) over ${mmss(r.duration)}` +
      (recorder ? `, recorder ${recorder}` : ''),
  ];
  for (const [b, s] of worst) lines.push(`  gaps ${mmss(b)}-${mmss(b + 30)} ${s.toFixed(1)} s`);
  return lines.join('\n');
}

if (
  process.argv[1] &&
  import.meta.url.endsWith(process.argv[1].replace(/\\/g, '/').split('/').pop())
) {
  const file = process.argv[2];
  if (!file) {
    console.error('usage: node check-take.mjs <game.mkv | game.wav> [--min-ms 100]');
    process.exit(2);
  }
  const i = process.argv.indexOf('--min-ms');
  if (file.toLowerCase().endsWith('.wav')) console.log(soundReport(file));
  else console.log(report(file, { minMs: i > 0 ? Number(process.argv[i + 1]) : 100 }));
}

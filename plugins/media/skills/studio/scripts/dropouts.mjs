// Sound dropouts in a recording: short runs of digital silence inside the game sound, written when
// the PC is overloaded while recording (MSFS sound breaking up in heavy scenes: drone and external
// views, the climb). Heard in the cut as a stutter, "the sound lags". A dropout is filled with the
// audio just before it (engine and wind noise are steady), crossfaded into what follows.
//
//   node dropouts.mjs <session dir | game.wav> [--fix]
//     check (default): dropouts per 30 s for each take's video/<take>/game.wav
//     --fix: writes video/<take>/game.fixed.wav (the raw game.wav is never changed); compose.mjs
//            does this by itself and uses the fixed file
//
// Only runs of 4 ms – 1.5 s count: a longer silence may be real (sim paused, sound off).
import { existsSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { run } from './ff.mjs';

const QUIET = 4; // |sample| ≤ 4 of 32768 (−78 dBFS) on every channel
const MIN_S = 0.004;
const MAX_S = 1.5;
const XF_S = 0.01;

/** Reads a WAV as 16-bit PCM (converting through ffmpeg if it is anything else). */
function readPcm(file) {
  let buf = readFileSync(file);
  let fmt = parseWav(buf);
  if (!fmt || fmt.bits !== 16 || fmt.format !== 1) {
    const tmp = join(dirname(file), `.${basename(file)}.s16.wav`);
    run(['-i', file, '-c:a', 'pcm_s16le', tmp]);
    buf = readFileSync(tmp);
    fmt = parseWav(buf);
  }
  if (!fmt) throw new Error(`${file}: not a WAV file`);
  const samples = new Int16Array(fmt.dataLen / 2);
  for (let i = 0; i < samples.length; i++) samples[i] = buf.readInt16LE(fmt.dataOffset + i * 2);
  return { ...fmt, samples, header: buf.subarray(0, fmt.dataOffset) };
}

function parseWav(buf) {
  if (buf.toString('ascii', 0, 4) !== 'RIFF' || buf.toString('ascii', 8, 12) !== 'WAVE')
    return null;
  let p = 12;
  let fmt = null;
  while (p + 8 <= buf.length) {
    const id = buf.toString('ascii', p, p + 4);
    let len = buf.readUInt32LE(p + 4);
    if (id === 'fmt ')
      fmt = {
        format: buf.readUInt16LE(p + 8),
        channels: buf.readUInt16LE(p + 10),
        rate: buf.readUInt32LE(p + 12),
        bits: buf.readUInt16LE(p + 22),
      };
    if (id === 'data') {
      // A recorder stopped hard may leave the size at 0 or too large: take what is there.
      if (len === 0 || p + 8 + len > buf.length) len = buf.length - p - 8;
      return fmt && { ...fmt, dataOffset: p + 8, dataLen: len - (len % (2 * fmt.channels)) };
    }
    p += 8 + len + (len % 2);
  }
  return null;
}

/** Finds the dropouts: [startFrame, endFrame) runs of digital silence. */
export function findDropouts(samples, channels, rate) {
  const min = Math.round(MIN_S * rate);
  const max = Math.round(MAX_S * rate);
  const frames = samples.length / channels;
  const runs = [];
  let start = -1;
  for (let f = 0; f <= frames; f++) {
    let quiet = f < frames;
    for (let c = 0; quiet && c < channels; c++)
      if (Math.abs(samples[f * channels + c]) > QUIET) quiet = false;
    if (quiet && start < 0) start = f;
    if (!quiet && start >= 0) {
      const len = f - start;
      // Skip the very start: a take often opens on true silence.
      if (len >= min && len <= max && start > rate / 2) runs.push([start, f]);
      start = -1;
    }
  }
  return runs;
}

/**
 * Fills each dropout with one unbroken piece of the audio just before it, laid over the gap and
 * XF_S past each edge with equal-power crossfades, so neither edge clicks. (Looping a short piece
 * and starting it hard at the gap's edge clicked at every gap: dense dropouts, 50–150 ms every
 * ~250 ms in a heavy climb, then sounded like a stutter.)
 */
function fill(samples, channels, rate, runs) {
  const frames = samples.length / channels;
  const xf0 = Math.round(XF_S * rate);
  runs.forEach(([s, e], k) => {
    const prevEnd = k > 0 ? runs[k - 1][1] : 0;
    const nextStart = k + 1 < runs.length ? runs[k + 1][0] : frames;
    // The fades run over real audio on both sides: keep them out of the neighbouring gaps.
    const xf = Math.max(1, Math.min(xf0, s - prevEnd, nextStart - e));
    const n = e - s + 2 * xf; // the span written, fades included
    const at = s - xf;
    // Source: the n frames just before the span (already repaired if they held a gap).
    const src = at - n;
    if (src < 0) return;
    for (let i = 0; i < n; i++) {
      // Weight of the fill: rises over the first xf frames, 1 across the gap, falls over the last.
      const r = i < xf ? (i + 0.5) / xf : i >= n - xf ? (n - i - 0.5) / xf : 1;
      const wFill = Math.sin((Math.PI / 2) * r);
      const wOrig = Math.cos((Math.PI / 2) * r);
      for (let c = 0; c < channels; c++) {
        const p = (at + i) * channels + c;
        const v = samples[p] * wOrig + samples[(src + i) * channels + c] * wFill;
        samples[p] = Math.max(-32768, Math.min(32767, Math.round(v)));
      }
    }
  });
}

/** Per-30-s summary: "1110-1140 s: 33 dropouts, 6.4 s". Times are seconds into the WAV. */
function summary(runs, rate) {
  const bins = new Map();
  for (const [s, e] of runs) {
    const b = Math.floor(s / rate / 30) * 30;
    const v = bins.get(b) ?? { n: 0, s: 0 };
    v.n++;
    v.s += (e - s) / rate;
    bins.set(b, v);
  }
  return [...bins].sort((a, b) => a[0] - b[0]);
}

/**
 * Writes <dir>/game.fixed.wav from <dir>/game.wav when it has dropouts (cached). Returns the WAV to use and what was found.
 */
export function repairWav(wav, { log = console.log } = {}) {
  const out = join(dirname(wav), 'game.fixed.wav');
  // Cached while newer than both the recording and this script (a better fill redoes it).
  const script = statSync(new URL(import.meta.url)).mtimeMs;
  if (existsSync(out) && statSync(out).mtimeMs >= Math.max(statSync(wav).mtimeMs, script))
    return { wav: out, cached: true };
  const pcm = readPcm(wav);
  const runs = findDropouts(pcm.samples, pcm.channels, pcm.rate);
  const total = runs.reduce((t, [s, e]) => t + (e - s), 0) / pcm.rate;
  // A handful of tiny gaps is normal and inaudible; repair only when it would be heard.
  if (total < 0.5) {
    log(`sound: ${runs.length} dropouts (${total.toFixed(1)} s), clean enough, kept as recorded`);
    return { wav, runs: runs.length, seconds: total };
  }
  fill(pcm.samples, pcm.channels, pcm.rate, runs);
  const data = Buffer.alloc(pcm.samples.length * 2);
  for (let i = 0; i < pcm.samples.length; i++) data.writeInt16LE(pcm.samples[i], i * 2);
  const header = Buffer.from(pcm.header);
  header.writeUInt32LE(header.length - 8 + data.length, 4);
  header.writeUInt32LE(data.length, header.length - 4);
  writeFileSync(out, Buffer.concat([header, data]));
  const worst = summary(runs, pcm.rate).sort((a, b) => b[1].s - a[1].s)[0];
  log(
    `sound: ${runs.length} dropouts filled (${total.toFixed(1)} s), worst at ` +
      `${worst[0]}-${worst[0] + 30} s (${worst[1].n}, ${worst[1].s.toFixed(1)} s) → ${out}`,
  );
  return { wav: out, runs: runs.length, seconds: total };
}

// --- CLI -------------------------------------------------------------------------------------------
if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const target = resolve(process.argv[2] ?? '');
  const fix = process.argv.includes('--fix');
  const wavs = target.endsWith('.wav')
    ? [target]
    : existsSync(join(target, 'video'))
      ? readdirSync(join(target, 'video'))
          .map((t) => join(target, 'video', t, 'game.wav'))
          .filter((f) => existsSync(f))
      : [];
  if (!wavs.length) throw new Error(`no game.wav under ${target}`);
  for (const wav of wavs) {
    const take = basename(dirname(wav));
    if (fix) {
      repairWav(wav, { log: (s) => console.log(`${take}: ${s}`) });
      continue;
    }
    const pcm = readPcm(wav);
    const runs = findDropouts(pcm.samples, pcm.channels, pcm.rate);
    const total = runs.reduce((t, [s, e]) => t + (e - s), 0) / pcm.rate;
    console.log(
      `${take}: ${runs.length} dropouts, ${total.toFixed(1)} s of ${(pcm.samples.length / pcm.channels / pcm.rate).toFixed(0)} s`,
    );
    for (const [b, v] of summary(runs, pcm.rate))
      if (v.s >= 0.5) console.log(`  ${b}-${b + 30} s: ${v.n} dropouts, ${v.s.toFixed(1)} s`);
  }
}

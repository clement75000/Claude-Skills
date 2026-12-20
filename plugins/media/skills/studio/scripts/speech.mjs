// Find the spoken lines in a video's sound (the captain's PA, the callouts, ATC), offline, with
// ffmpeg's whisper filter (whisper.cpp), then tighten each line's times on the speech-band
// envelope. Also the intelligibility check of a finished mix: transcribe it and read the lines.
//
//   node speech.mjs <video|audio> --out <file.srt> [--from s] [--to s] [--model <ggml.bin>]
//                   [--queue 20]
//
// Writes <file.srt> (whisper's lines, relative to --from) and <file>.json, in the media's time:
//   [{ "from", "to", "text", "whisper": [from, to], "level": dB, "utterance": [from, to], "doubt": "…" }]
// Lines less than 0.8 s apart form an utterance (one PA); its first line carries "utterance", the
// refined span of the whole of it.
// and prints them. "from"/"to" are refined: whisper's times are coarse (±1–2 s, chunked by
// --queue seconds); the refinement finds where the 250–3500 Hz band rises above the floor around
// each line. Feed them to the music skill (aerial.py --voice / --insert) and to captions.mjs.
//
// Whisper invents text in music, engine noise and silence. "doubt" flags a line with no speech
// energy above the floor, or a repeat of the line before. Never use a line you have not checked:
// cut the window out (ffmpeg -ss/-to) and transcribe it again with --queue 3, or ask the user.
//
// Needs ffmpeg built with whisper (8.0+) and a model: by default out/media/models/ggml-base.en.bin
// under the current folder (keep out/media/ out of git). Get it once:
//   curl -L -o out/media/models/ggml-base.en.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin
// It runs on the CPU: about 1/10 of real time for base.en on 4 cores. Never while recording.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { FFMPEG, esc, opt, run } from './ff.mjs';

const media = process.argv[2];
const out = opt('--out');
if (!media || media.startsWith('--') || !out) {
  console.log('node speech.mjs <video|audio> --out <file.srt> [--from s] [--to s] [--model <ggml.bin>] [--queue 20]');
  process.exit(1);
}
const from = Number(opt('--from', '0'));
const to = opt('--to') ? Number(opt('--to')) : null;
const model = resolve(opt('--model', 'out/media/models/ggml-base.en.bin'));
const queue = Number(opt('--queue', '20'));
if (!existsSync(model)) {
  console.log(`no whisper model at ${model}: download ggml-base.en.bin (see this script's header)`);
  process.exit(1);
}
mkdirSync(dirname(resolve(out)), { recursive: true });

const cut = [...(from ? ['-ss', String(from)] : []), ...(to !== null ? ['-to', String(to)] : [])];
run([...cut, '-i', media, '-vn', '-af',
  `aresample=16000,whisper=model='${esc(model)}':language=en:queue=${queue}:destination='${esc(resolve(out))}':format=srt`, '-f', 'null', '-']);

// Parse the SRT (times relative to --from) into the media's time.
const sec = (s) => { const [h, m, r] = s.split(':'); return +h * 3600 + +m * 60 + Number(r.replace(',', '.')); };
const lines = readFileSync(out, 'utf8').split(/\r?\n\r?\n/).map((b) => b.trim().split(/\r?\n/)).filter((b) => b.length >= 3)
  .map((b) => { const [a, z] = b[1].split(' --> '); return { w: [sec(a) + from, sec(z) + from], text: b.slice(2).join(' ').trim() }; })
  .filter((l) => l.text && !/^\[.*\]$|^\(.*\)$/.test(l.text));

// The speech-band envelope (20 ms RMS) around a window.
function envelope(a, b) {
  const buf = execFileSync(FFMPEG, ['-v', 'error', '-ss', String(a), '-to', String(b), '-i', media, '-vn', '-ac', '1',
    '-af', 'highpass=f=250,lowpass=f=3500,aresample=8000', '-f', 'f32le', '-'], { maxBuffer: 1 << 28 });
  const f = new Float32Array(buf.buffer, buf.byteOffset, Math.floor(buf.length / 4));
  const n = 160, env = [];
  for (let i = 0; i + n <= f.length; i += n) { let s = 0; for (let k = i; k < i + n; k++) s += f[k] * f[k]; env.push(10 * Math.log10(s / n + 1e-12)); }
  return env;
}
const pct = (v, p) => [...v].sort((x, y) => x - y)[Math.floor(p * (v.length - 1))];

// Lines closer than 0.8 s form one utterance (a PA reads as several lines). Only an utterance's
// outer edges are refined; inside it, whisper's boundaries stand.
const groups = [];
for (const l of lines) {
  const g = groups.at(-1);
  if (g && l.w[0] - g.at(-1).w[1] < 0.8) g.push(l); else groups.push([l]);
}
function refine(w0s, w1s) {
  const a = Math.max(0, w0s - 1.5), b = w1s + 1.5;
  const env = envelope(a, b);
  const floor = pct(env, 0.2), peak = pct(env, 0.98);
  const thr = Math.max(floor + 8, peak - 18);
  const k0 = Math.round((w0s - a) / 0.02), k1 = Math.min(env.length - 1, Math.round((w1s - a) / 0.02));
  // Walk out from whisper's edges: back to the start of the speech run, on to its end (pauses up to 0.4 s).
  let first = -1, last = -1;
  for (let k = k0, gap = 0; k >= 0 && gap <= 20; k--) { if (env[k] > thr) { first = k; gap = 0; } else gap++; }
  for (let k = k0; k <= k1 && first < 0; k++) if (env[k] > thr) first = k;
  for (let k = k1, gap = 0; k < env.length && gap <= 20; k++) { if (env[k] > thr) { last = k; gap = 0; } else gap++; }
  for (let k = k1; k >= k0 && last < 0; k--) if (env[k] > thr) last = k;
  const level = Math.round(peak - floor);
  return { r: first < 0 || last < first ? null : [a + first * 0.02, a + (last + 1) * 0.02], level };
}
const result = [];
for (const g of groups) {
  const { r, level } = refine(g[0].w[0], g.at(-1).w[1]);
  g.forEach((l, i) => {
    const doubt = [];
    if (!r || level < 8) doubt.push('no speech energy');
    const prev = result.at(-1);
    if (prev && prev.text === l.text) doubt.push('repeat');
    const f = i === 0 && r ? r[0] : l.w[0], t = i === g.length - 1 && r ? r[1] : Math.min(l.w[1], g[i + 1]?.w[0] ?? l.w[1]);
    result.push({ from: +f.toFixed(2), to: +t.toFixed(2), text: l.text, whisper: l.w.map((x) => +x.toFixed(2)), level,
      ...(i === 0 ? { utterance: [+(r ? r[0] : l.w[0]).toFixed(2), +(r ? r[1] : g.at(-1).w[1]).toFixed(2)] } : {}),
      ...(doubt.length ? { doubt: doubt.join(', ') } : {}) });
  });
}
writeFileSync(out.replace(/\.srt$/i, '') + '.json', JSON.stringify(result, null, 1));
for (const r of result) console.log(`${r.utterance ? `utterance ${r.utterance[0]}–${r.utterance[1]}\n` : ''}${r.from.toFixed(2).padStart(8)}–${r.to.toFixed(2).padEnd(8)} ${String(r.level).padStart(3)} dB  ${r.doubt ? `[${r.doubt}] ` : ''}${r.text}`);
console.log(`${result.length} line(s) → ${out}`);

// Joins rendered clips with a soft transition at every join (no raw cuts): the picture dissolves
// or dips to black (ffmpeg xfade) while the sound crossfades over the same time (equal power).
//
// Clips overlap, so nothing past a clip's end is needed: with camera takes, what follows is the
// next camera. A clip starts on the timeline at the sum of (length - next join) before it.
import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { FFMPEG, run } from './ff.mjs';

export const FPS = 30;
const CHUNK = 8; // clips in one picture graph: more decoders at once run out of memory
const JOBS = 2; // ffmpeg runs at once
const RATE = 48000;

/** Start of each clip on the timeline, and the total, in frames. items: [{ n, join }]. */
export function timeline(items) {
  let at = 0;
  const starts = items.map((it, k) => {
    if (k) at -= it.join.n;
    const start = at;
    at += it.n;
    return start;
  });
  return { starts, total: at };
}

/** Frames of the join from a to b: `want` seconds, at most 40 % of the shorter clip. */
export const joinFrames = (want, a, b) =>
  Math.max(1, Math.min(Math.round(want * FPS), Math.floor(0.4 * Math.min(a, b))));

/** Runs ffmpeg without blocking, so two can run at once. */
export const ffmpeg = (args) =>
  new Promise((ok, fail) => {
    spawn(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-y', ...args], { stdio: 'inherit' })
      .on('error', fail)
      .on('exit', (code) => (code ? fail(new Error(`ffmpeg failed: ${args.at(-1)}`)) : ok()));
  });

/** Runs the jobs (functions returning a promise), JOBS at a time. */
export async function pool(jobs) {
  let next = 0;
  await Promise.all(
    Array.from({ length: JOBS }, async () => {
      while (next < jobs.length) await jobs[next++]();
    }),
  );
}

/**
 * items: [{ file, n (frames), join: { type (xfade transition), n (frames) } }]; the first one's
 * join is not used. The picture is joined in chunks that begin and end in the middle of a clip,
 * so they are put end to end without another encode.
 */
export async function joinSoft(items, out, work, { cq = 20 } = {}) {
  const last = items.length - 1;
  const mid = (k) => {
    const from = k ? items[k].join.n : 0;
    const to = items[k].n - (k < last ? items[k + 1].join.n : 0);
    return Math.floor((from + to) / 2);
  };
  const chunks = [];
  for (let a = 0; a === 0 || a < last; a += CHUNK) chunks.push([a, Math.min(a + CHUNK, last)]);
  const files = chunks.map((_, c) => join(work, `join-${String(c).padStart(2, '0')}.mp4`));
  const picture = ([a, b], c) => {
    const ins = [];
    const graph = [];
    let label = 'v0';
    let at = 0;
    for (let k = a; k <= b; k++) {
      const s = k === a && a > 0 ? mid(k) : 0;
      const e = k === b && b < last ? mid(k) : items[k].n;
      const i = k - a;
      ins.push('-i', items[k].file);
      graph.push(
        `[${i}:v]trim=start_frame=${s}:end_frame=${e},setpts=PTS-STARTPTS,fps=${FPS},format=yuv420p,settb=1/${FPS}[v${i}]`,
      );
      if (i) {
        const j = items[k].join;
        at -= j.n;
        graph.push(
          `[${label}][v${i}]xfade=transition=${j.type}:duration=${(j.n / FPS).toFixed(5)}:offset=${(at / FPS).toFixed(5)}[x${i}]`,
        );
        label = `x${i}`;
      }
      at += e - s;
    }
    return ffmpeg([
      ...ins,
      ...['-filter_complex', graph.join(';'), '-map', `[${label}]`, '-an'],
      ...['-c:v', 'h264_nvenc', '-preset', 'p6', '-cq', String(cq), '-pix_fmt', 'yuv420p'],
      ...['-r', String(FPS), files[c]],
    ]);
  };
  const sound = () => {
    const graph = items.map((it, k) => {
      const n = Math.round((it.n * RATE) / FPS);
      return `[${k}:a]aresample=${RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=end_sample=${n},apad=whole_len=${n},asetpts=PTS-STARTPTS[a${k}]`;
    });
    let label = 'a0';
    for (let k = 1; k <= last; k++) {
      const n = Math.round((items[k].join.n * RATE) / FPS);
      graph.push(`[${label}][a${k}]acrossfade=ns=${n}:c1=qsin:c2=qsin[y${k}]`);
      label = `y${k}`;
    }
    return ffmpeg([
      ...items.flatMap((it) => ['-vn', '-i', it.file]),
      ...['-filter_complex', graph.join(';'), '-map', `[${label}]`, '-c:a', 'pcm_s16le'],
      join(work, 'join.wav'),
    ]);
  };
  await pool([sound, ...chunks.map((c, i) => () => picture(c, i))]);
  const list = join(work, 'join.txt');
  writeFileSync(list, files.map((f) => `file '${f.replaceAll('\\', '/')}'`).join('\n'));
  run([
    ...['-f', 'concat', '-safe', '0', '-i', list, '-i', join(work, 'join.wav')],
    ...['-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k'],
    ...['-movflags', '+faststart', out],
  ]);
}

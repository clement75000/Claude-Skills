// Assembles a sim-session's recorded takes into segments for edit.mjs: per take the preview (game full
// frame with its sound, the app as a picture-in-picture bottom right) and the .game / .pip layers.
// Usage: node compose.mjs <sessionDir> [--skip a,b] [--out preview.mp4]
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { repairWav } from './dropouts.mjs';

function findFfmpeg() {
  if (process.env.FFMPEG) return process.env.FFMPEG;
  try {
    return execFileSync('where', ['ffmpeg'], { encoding: 'utf8' }).split(/\r?\n/)[0].trim();
  } catch {
    /* best effort */
  }
  const pkgs = join(process.env.LOCALAPPDATA ?? '', 'Microsoft', 'WinGet', 'Packages');
  for (const d of existsSync(pkgs) ? readdirSync(pkgs) : [])
    if (d.startsWith('Gyan.FFmpeg'))
      for (const b of readdirSync(join(pkgs, d))) {
        const exe = join(pkgs, d, b, 'bin', 'ffmpeg.exe');
        if (existsSync(exe)) return exe;
      }
  throw new Error('ffmpeg not found: winget install --id Gyan.FFmpeg -e');
}
const FFMPEG = findFfmpeg();
const FFPROBE = FFMPEG.replace(/ffmpeg(\.exe)?$/, (_, ext) => `ffprobe${ext ?? ''}`);

const dir = resolve(process.argv[2] ?? '.');
const arg = (name, fallback) => {
  const i = process.argv.indexOf(name);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const skip = new Set((arg('--skip', '') ?? '').split(',').filter(Boolean));
const out = arg('--out', join(dir, 'preview.mp4'));
const W = 1920;
const H = 1080;
const PIP_W = 576;
const MARGIN = 28;
const BORDER = 3;

const marks = new Map();
if (existsSync(join(dir, 'marks.jsonl')))
  for (const line of readFileSync(join(dir, 'marks.jsonl'), 'utf8').split('\n').filter(Boolean)) {
    const m = JSON.parse(line);
    marks.set(m.step, m);
  }

const duration = (file) =>
  Number(
    execFileSync(FFPROBE, [
      '-v',
      'error',
      '-show_entries',
      'format=duration',
      '-of',
      'csv=p=0',
      file,
    ])
      .toString()
      .trim(),
  );

const segDir = join(dir, 'segments');
mkdirSync(segDir, { recursive: true });
const parts = [];
for (const step of readdirSync(join(dir, 'video')).sort()) {
  if (skip.has(step)) continue;
  const sd = join(dir, 'video', step);
  let game = ['game-fixed.mkv', 'game.mkv'].map((f) => join(sd, f)).find(existsSync);
  // A capture that was killed has no index: remux it once so its duration is known.
  if (game?.endsWith('game.mkv')) {
    const fixed = join(sd, 'game-fixed.mkv');
    spawnSync(FFMPEG, [
      '-hide_banner',
      '-loglevel',
      'error',
      '-y',
      '-fflags',
      '+genpts',
      '-i',
      game,
      '-c',
      'copy',
      fixed,
    ]);
    if (existsSync(fixed)) game = fixed;
  }
  // app.mkv (NVENC screencast, starts at appStartMs) or, in older takes, Playwright's page@*.webm.
  const app = existsSync(join(sd, 'app.mkv'))
    ? 'app.mkv'
    : readdirSync(sd).find((f) => f.startsWith('page@') && f.endsWith('.webm'));
  if (!game || !app) {
    console.log(`skip ${step}: no game or app video`);
    continue;
  }
  let dur;
  try {
    dur = duration(game);
  } catch {
    console.log(`skip ${step}: unreadable game video`);
    continue;
  }
  if (!(dur > 1)) continue;
  const m = marks.get(step);
  const appOffset = m?.gameStartMs ? ((m.appStartMs ?? m.startMs) - m.gameStartMs) / 1000 : 0;
  // Sound dropouts (silence runs written when the PC was overloaded) are filled first, into
  // game.fixed.wav; the raw game.wav is kept as recorded. See dropouts.mjs.
  const rawWav = join(sd, 'game.wav');
  const wav = existsSync(rawWav)
    ? repairWav(rawWav, { log: (t) => console.log(`${step} ${t}`) }).wav
    : rawWav;
  const audioOffset =
    m?.audioStartMs && m?.gameStartMs ? (m.audioStartMs - m.gameStartMs) / 1000 : 0;
  const audioIn = existsSync(wav)
    ? ['-itsoffset', String(audioOffset), '-i', wav]
    : ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo'];
  const seg = join(segDir, `${step}.mp4`);
  // Three outputs in one pass: the preview (PiP always on), and for edit.mjs the game alone
  // (<step>.game.mp4, with sound) and the PiP layer alone (<step>.pip.mp4, bordered, on the game's
  // timeline: fps start_time=0 pads or trims the app video so t=0 is the game's first frame), so the
  // final cut can show the app only while it is used.
  const filter =
    `[0:v]scale=${W}:${H},setsar=1,fps=30,split[bg][bgc];` +
    `[1:v]scale=${PIP_W}:-2,pad=iw+${2 * BORDER}:ih+${2 * BORDER}:${BORDER}:${BORDER}:color=0x3a4250,fps=fps=30:start_time=0,split[pip][pipc];` +
    `[bg][pip]overlay=W-w-${MARGIN}:H-h-${MARGIN}:eof_action=pass[v];` +
    `[2:a]aresample=48000,apad,asplit[a][ac]`;
  const video = ['-c:v', 'h264_nvenc', '-preset', 'p5', '-cq', '23', '-pix_fmt', 'yuv420p'];
  const sound = ['-c:a', 'aac', '-b:a', '160k'];
  const args = [
    '-hide_banner',
    '-loglevel',
    'error',
    '-y',
    '-i',
    game,
    '-itsoffset',
    String(appOffset),
    '-i',
    join(sd, app),
    ...audioIn,
    '-filter_complex',
    filter,
    '-map',
    '[v]',
    '-map',
    '[a]',
    '-t',
    String(dur),
    ...video,
    ...sound,
    seg,
    ...['-map', '[bgc]', '-map', '[ac]', '-t', String(dur), ...video, ...sound],
    join(segDir, `${step}.game.mp4`),
    ...['-map', '[pipc]', '-t', String(dur), ...video],
    join(segDir, `${step}.pip.mp4`),
  ];
  const r = spawnSync(FFMPEG, args, { stdio: 'inherit' });
  if (r.status !== 0) {
    console.log(`FAILED ${step}`);
    continue;
  }
  console.log(`segment ${step}: ${dur.toFixed(0)} s`);
  parts.push(seg);
}

const list = join(segDir, 'list.txt');
writeFileSync(list, parts.map((p) => `file '${p.replaceAll('\\', '/')}'`).join('\n'));
spawnSync(
  FFMPEG,
  [
    '-hide_banner',
    '-loglevel',
    'error',
    '-y',
    '-f',
    'concat',
    '-safe',
    '0',
    '-i',
    list,
    '-c',
    'copy',
    out,
  ],
  {
    stdio: 'inherit',
  },
);
console.log(`preview: ${out}`);

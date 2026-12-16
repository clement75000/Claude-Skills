// Brings any video (OBS, ShadowPlay, a phone…) into a media project so edit.mjs can cut it like a
// sim-session take. Writes segments/<name>.game.mp4 (1920×1080, 30 fps, AAC 48 kHz) and the
// preview segments/<name>.mp4. With --app, also the app inset layer (<name>.pip.mp4), the app
// video starting --app-offset seconds after the main one (negative: before).
//
//   node import.mjs <project dir> <video> [--name <seg>] [--app <app video>] [--app-offset <s>]
//
// No logs come with an imported video: the inset then follows "pip": "on"/"off" per clip, and
// "auto" finds no use (hidden) unless you write logs/<seg>.log lines like "[12.0s] tap › …".
import { copyFileSync, mkdirSync } from 'node:fs';
import { basename, extname, join, resolve } from 'node:path';
import { duration, opt, run } from './ff.mjs';

const project = resolve(process.argv[2] ?? '');
const src = resolve(process.argv[3] ?? '');
if (!process.argv[3]) throw new Error('usage: node import.mjs <project dir> <video> [--name seg]');
const name = opt('--name', basename(src, extname(src)).replace(/[^\w.-]+/g, '-'));
const segDir = join(project, 'segments');
mkdirSync(segDir, { recursive: true });

const dur = duration(src);
const video = ['-c:v', 'h264_nvenc', '-preset', 'p5', '-cq', '21', '-pix_fmt', 'yuv420p'];
const game = join(segDir, `${name}.game.mp4`);
run([
  '-i',
  src,
  '-f',
  'lavfi',
  '-i',
  'anullsrc=r=48000:cl=stereo',
  '-filter_complex',
  // Letterbox anything that is not 16:9; a source without sound gets silence.
  '[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v]',
  '-map',
  '[v]',
  '-map',
  '0:a:0?',
  '-map',
  '1:a',
  '-shortest',
  '-t',
  String(dur),
  ...video,
  '-c:a',
  'aac',
  '-b:a',
  '192k',
  '-ar',
  '48000',
  '-ac',
  '2',
  game,
]);
copyFileSync(game, join(segDir, `${name}.mp4`));

const app = opt('--app');
if (app) {
  const offset = Number(opt('--app-offset', '0'));
  run([
    '-itsoffset',
    String(offset),
    '-i',
    resolve(app),
    '-filter_complex',
    '[0:v]scale=576:-2,pad=iw+6:ih+6:3:3:color=0x3a4250,fps=fps=30:start_time=0[p]',
    '-map',
    '[p]',
    '-t',
    String(dur),
    ...video,
    join(segDir, `${name}.pip.mp4`),
  ]);
}
console.log(`imported ${name}: ${dur.toFixed(0)} s → ${segDir}`);

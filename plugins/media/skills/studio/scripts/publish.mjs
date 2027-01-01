#!/usr/bin/env node
// A project's publish/ folder: what the user posts, and nothing else (references/publish-layout.md).
//
//   node publish.mjs <project> --init     make the tree: publish/{videos,miniatures,screenshots}
//   node publish.mjs <project> --write    make each <id>.md from its <id>.json, and measure its video
//   node publish.mjs <project>            check it (exit 1 on a fault), and list what is left to fill in
//
// The check:
//   - the three folders and README.md exist; the root holds only .md and .json files and the three folders;
//   - every <id>.json and posted.json is what references/publish-schema/ says, is still about the same video
//     (sha256), and its .md is what --write makes of it. A kit from before the .json files passes, with a note;
//   - every copy file (*.md other than README.md) is named in README.md;
//   - every `videos/…`, `miniatures/…` or `screenshots/…` path named in a copy file exists;
//   - every file in videos/, miniatures/ and screenshots/ is named in some .md file;
//   - videos are .mp4/.mov/.srt/.vtt, miniatures and screenshots .jpg/.png;
//   - a thumbnail (*-thumb-*) is a .jpg under 2 MB (YouTube's upload limit);
//   - placeholders ([SOMETHING IN CAPS], or an UPPER_SNAKE word ending in _LINK) are listed as to-dos,
//     not faults: the user fills them in before posting.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createReadStream, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, statSync, writeFileSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { checkPosted, checkVideo, copyFile, madeFrom } from './publish-json.mjs';

const DIRS = ['videos', 'miniatures', 'screenshots'];
const TYPES = { videos: ['.mp4', '.mov', '.srt', '.vtt'], miniatures: ['.jpg', '.png'], screenshots: ['.jpg', '.png'] };

const args = process.argv.slice(2);
const project = args.find((a) => !a.startsWith('--'));
if (!project) {
  console.error('usage: node publish.mjs <project> [--init | --write]');
  process.exit(2);
}
const P = resolve(project, 'publish');

if (args.includes('--init')) {
  for (const d of DIRS) mkdirSync(join(P, d), { recursive: true });
  console.log(`publish tree ready: ${P}`);
  process.exit(0);
}

const faults = [];
const todos = [];
const notes = [];
if (!existsSync(P)) {
  console.error(`no ${P}: run with --init first`);
  process.exit(1);
}
for (const d of DIRS) if (!existsSync(join(P, d))) faults.push(`missing folder ${d}/`);

/** The file's own text, without what Windows editors add. */
const textOf = (f) => readFileSync(join(P, f), 'utf8').replace(/^\uFEFF/, '').replaceAll('\r\n', '\n');
function put(f, text) {
  const part = join(P, `${f}.part`);
  writeFileSync(part, text);
  renameSync(part, join(P, f));
  console.log(`  wrote ${f}`);
}
async function sha256(file) {
  const hash = createHash('sha256');
  for await (const part of createReadStream(file)) hash.update(part);
  return hash.digest('hex');
}
async function measure(file) {
  // ff.mjs stops without ffmpeg, and only this needs it.
  const probe = process.env.FFPROBE ?? (await import('./ff.mjs').then((m) => m.FFPROBE, () => 'ffprobe'));
  const out = execFileSync(probe, ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', file]);
  const { streams: [{ width, height }], format } = JSON.parse(out);
  return { sha256: await sha256(file), seconds: Math.round(Number(format.duration) * 10) / 10, width, height };
}

const writing = args.includes('--write');
/** One <id>.json: made whole with --write, then checked with the .md that belongs to it. */
async function video(f) {
  const stem = f.slice(0, -'.json'.length);
  const wrong = (list) => faults.push(...list.map((x) => `${f}: ${x}`));
  let x;
  try {
    x = JSON.parse(textOf(f));
  } catch (e) {
    return wrong([`not valid JSON: ${e.message}`]);
  }
  const named = typeof x?.video?.file === 'string' && /^videos\/[\w.-]+$/.test(x.video.file) ? join(P, x.video.file) : null;
  const there = named !== null && existsSync(named);
  if (named !== null && !there) return wrong([`${x.video.file} does not exist`]);
  if (there && !writing && x.video.sha256 === undefined) return wrong([`${x.video.file} is not measured yet: run --write`]);
  const fill = writing && there && x.video.sha256 === undefined;
  if (fill)
    try {
      Object.assign(x.video, await measure(named));
    } catch (e) {
      return wrong([`${x.video.file} could not be measured with ffprobe: ${e.message.split('\n')[0]}`]);
    }
  const { faults: found, unknown } = checkVideo(x, stem);
  if (unknown.length) notes.push(`${f}: nobody reads ${unknown.join(', ')}. Check the spelling`);
  if (found.length) return wrong(found);
  if (!fill && (await sha256(named)) !== x.video.sha256)
    return wrong([`${x.video.file} is not the video these words were written for. Read them against it, take "sha256" out, then run --write`]);
  const md = `${stem}.md`;
  const wanted = copyFile(x);
  const has = existsSync(join(P, md)) ? textOf(md) : null;
  if (has === wanted) {
    if (fill) put(f, `${JSON.stringify(x, null, 2)}\n`);
    return;
  }
  if (has !== null && !has.includes(madeFrom(stem)))
    return wrong([`${md} was written by hand. Move its words into ${f}, delete it, then run --write`]);
  if (!writing) return wrong([`${md} is ${has === null ? 'missing' : 'not what this file says'}: run --write`]);
  if (fill) put(f, `${JSON.stringify(x, null, 2)}\n`);
  put(md, wanted);
}
const jsons = readdirSync(P).filter((f) => extname(f) === '.json');
for (const f of jsons) {
  if (f !== 'posted.json') {
    await video(f);
    continue;
  }
  try {
    const { faults: found, unknown } = checkPosted(JSON.parse(textOf(f)));
    faults.push(...found.map((x) => `${f}: ${x}`));
    if (unknown.length) notes.push(`${f}: nobody reads ${unknown.join(', ')}`);
  } catch (e) {
    faults.push(`${f}: not valid JSON: ${e.message}`);
  }
}

const root = readdirSync(P);
for (const f of root) {
  const isDir = statSync(join(P, f)).isDirectory();
  if (isDir ? !DIRS.includes(f) : !['.md', '.json'].includes(extname(f))) faults.push(`stray ${isDir ? 'folder' : 'file'} in publish/: ${f}`);
}
const mds = root.filter((f) => extname(f) === '.md');
if (!mds.includes('README.md')) faults.push('missing README.md (the index)');
const readme = mds.includes('README.md') ? readFileSync(join(P, 'README.md'), 'utf8') : '';
for (const f of mds) if (f !== 'README.md' && !readme.includes(f)) faults.push(`README.md does not name ${f}`);

for (const f of mds)
  if (/^(youtube|short|highlight)-/.test(f) && !jsons.includes(f.replace(/\.md$/, '.json')))
    notes.push(`${f} has no .json: fine for a kit made before them, missing in a new one`);

const named = new Set();
const PATH = /\b((?:videos|miniatures|screenshots)\/[\w.…-]+)/g;
const HOLE = /\[[A-Z0-9][A-Z0-9 .'/-]{2,}\]|\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_LINK\b/g;
for (const f of mds) {
  const text = readFileSync(join(P, f), 'utf8');
  for (const [, p] of text.matchAll(PATH)) {
    named.add(p);
    // "thumb-1…5.jpg" style ranges name a set: check the folder has at least one match
    if (p.includes('…')) {
      const [dir, pat] = p.split('/');
      const [a, b] = pat.split('…');
      if (!existsSync(join(P, dir)) || !readdirSync(join(P, dir)).some((x) => x.startsWith(a.replace(/\d+$/, '')) && x.endsWith(b.replace(/^\d+/, ''))))
        faults.push(`${f}: no file matches ${p}`);
    } else if (!existsSync(join(P, p)) && !/\.$/.test(p)) faults.push(`${f}: ${p} does not exist`);
  }
  const holes = [...new Set(text.match(HOLE) ?? [])];
  if (holes.length) todos.push(`${f}: ${holes.join(', ')}`);
}

const mentioned = (dir, file) =>
  [...named].some((p) => p === `${dir}/${file}` || (p.includes('…') && p.startsWith(`${dir}/`) &&
    file.startsWith(p.slice(dir.length + 1).split('…')[0].replace(/\d+$/, ''))));
const sizes = [];
for (const d of DIRS) {
  if (!existsSync(join(P, d))) continue;
  for (const f of readdirSync(join(P, d))) {
    const ext = extname(f).toLowerCase();
    if (!TYPES[d].includes(ext)) faults.push(`${d}/${f}: not a ${TYPES[d].join('/')} file`);
    if (!mentioned(d, f)) faults.push(`${d}/${f} is not named in any .md file`);
    const size = statSync(join(P, d, f)).size;
    if (/-thumb-/.test(f) && (ext !== '.jpg' || size > 2 * 1024 * 1024)) faults.push(`${d}/${f}: a thumbnail must be a .jpg under 2 MB`);
    sizes.push(`  ${d}/${f}  ${(size / 1048576).toFixed(1)} MB`);
  }
}

console.log(`publish: ${P}`);
console.log(sizes.join('\n') || '  (no media files)');
console.log(mds.length ? `copy: ${mds.join(', ')}` : 'copy: none');
for (const n of notes) console.log(`  NOTE  ${n}`);
for (const t of todos) console.log(`  TODO  ${t}`);
for (const f of faults) console.log(`  FAULT ${f}`);
console.log(faults.length ? `${faults.length} fault(s)` : 'ok');
process.exit(faults.length ? 1 : 0);

// Offline tests of the publish/ standard:  node --test publish.test.mjs
// The same examples are for the apps that read or write these files, so that all agree on them.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { checkPosted, checkVideo, copyFile, SCHEMAS, tagCount } from './publish-json.mjs';

const script = join(dirname(fileURLToPath(import.meta.url)), 'publish.mjs');
const examples = (kind) =>
  readdirSync(join(SCHEMAS, 'examples', kind)).map((n) => [n.replace(/\.json$/, ''), JSON.parse(readFileSync(join(SCHEMAS, 'examples', kind, n), 'utf8'))]);
const ID = 'short-2-madeira-wind';
const good = () => structuredClone(Object.fromEntries(examples('good'))[ID]);

for (const [name, x] of examples('good'))
  test(`good: ${name}`, () => assert.deepEqual(checkVideo(x, name), { faults: [], unknown: [] }));

const WRONG = {
  'credit-missing': /lacks the credit/,
  'kids-not-answered': /madeForKids is missing/,
  'next-version': /must be "publish\/1"/,
  'path-outside': /video\.file does not match/,
  'pick-not-listed': /pictures\.pick must be one of/,
  'platform-not-allowed': /rights\.platforms does not allow/,
  'prefix-of-another-kind': /must begin with youtube-/,
  'short-on-its-side': /upright/,
  'tags-too-long': /at most 500/,
  'title-too-long': /101 characters, at most 100/,
};
test('every bad example is known here', () => assert.deepEqual(examples('bad').map(([n]) => n).sort(), Object.keys(WRONG)));
for (const [name, x] of examples('bad'))
  test(`bad: ${name}`, () => assert.match(checkVideo(x).faults.join('\n'), WRONG[name]));

test('an unknown field is kept and named', () => {
  const x = good();
  x.youtube.titel = 'a';
  assert.deepEqual(checkVideo(x), { faults: [], unknown: ['youtube.titel'] });
});
test('a value of the wrong kind never throws', () => {
  for (const x of [null, [], 'a', {}, { ...good(), youtube: null }, { ...good(), posts: 'x' }, { ...good(), rights: [] }])
    assert.notEqual(checkVideo(x).faults.length, 0);
});
test('a line that would end the description early is refused', () => {
  for (const line of ['---', '* * *', '# Chapters']) {
    const x = good();
    x.youtube.description += `\n${line}\nmore`;
    assert.match(checkVideo(x).faults.join(), /Markdown line/);
  }
});
test('tags are counted as YouTube does', () => assert.equal(tagCount(['msfs', 'two words']), 4 + 1 + 9 + 2));
test('the chosen title comes first, once', () => {
  const x = good();
  x.youtube.titles = ['Another', x.youtube.title];
  assert.match(copyFile(x), /1\. This Runway Gives You One Chance\n2\. Another\n\n/);
});
test('only YouTube has a heading about titles', () => {
  const x = Object.fromEntries(examples('good'))['youtube-madeira-tenerife'];
  assert.deepEqual(copyFile(x).match(/^#{2,} .*title.*$/gim), ['## Titles']);
});
test('posted.json', () => {
  const of = (one) => checkPosted({ schema: 'posted/1', posted: { [ID]: { youtube: one } } }).faults;
  assert.deepEqual(of({ at: '2027-01-05T18:00:00+01:00', url: 'https://youtu.be/x' }), []);
  assert.deepEqual(of({ at: '2027-01-05T18:00:00Z' }), []);
  assert.equal(of({ at: '5 January' }).length, 1);
  assert.equal(of({ at: '2027-01-05T18:00:00Z', url: 'javascript:alert(1)' }).length, 1);
});

/** A project with one Short, and a stand-in for ffprobe. */
function project(t, x = good()) {
  const dir = mkdtempSync(join(tmpdir(), 'publish-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const P = join(dir, 'publish');
  for (const d of ['videos', 'miniatures', 'screenshots']) mkdirSync(join(P, d), { recursive: true });
  for (const f of x.pictures.all) writeFileSync(join(P, f), 'picture');
  writeFileSync(join(P, x.video.file), 'video');
  for (const k of ['sha256', 'seconds', 'width', 'height']) delete x.video[k];
  writeFileSync(join(P, `${ID}.json`), JSON.stringify(x));
  writeFileSync(join(P, 'README.md'), `| Short | \`${ID}.md\` |\n`);
  const probe = join(dir, 'ffprobe');
  writeFileSync(probe, `#!/bin/sh\necho '{"streams":[{"width":1080,"height":1920}],"format":{"duration":"28.41"}}'\n`, { mode: 0o755 });
  const run = (...args) => {
    const r = spawnSync(process.execPath, [script, dir, ...args], { encoding: 'utf8', env: { ...process.env, FFPROBE: probe } });
    return { code: r.status, out: r.stdout + r.stderr };
  };
  return { P, run, json: () => JSON.parse(readFileSync(join(P, `${ID}.json`), 'utf8')) };
}
// Windows can't run the stand-in, which is a shell script.
const skip = process.platform === 'win32';

test('--write measures the video and makes the copy file, and the check then passes', { skip }, (t) => {
  const { P, run, json } = project(t, { ...good(), later: 1 });
  assert.match(run().out, /not measured yet: run --write/);
  assert.equal(run('--write').code, 0);
  assert.equal(json().video.seconds, 28.4);
  assert.equal(json().later, 1);
  const r = run();
  assert.equal(r.code, 0, r.out);
  assert.match(r.out, /TODO {2}short-2-madeira-wind\.md: \[LINK TO THE FULL FLIGHT\]/);
  assert.match(r.out, /NOTE .*nobody reads later/);
  const before = readFileSync(join(P, `${ID}.md`), 'utf8');
  assert.doesNotMatch(run('--write').out, /wrote/);
  writeFileSync(join(P, `${ID}.md`), before.replaceAll('\n', '\r\n'));
  assert.equal(run().code, 0);
});
test('a changed JSON asks for --write, and another video for another look', { skip }, (t) => {
  const { P, run, json } = project(t);
  run('--write');
  const x = json();
  x.youtube.title = 'Another title';
  writeFileSync(join(P, `${ID}.json`), JSON.stringify(x));
  assert.match(run().out, /not what this file says/);
  assert.equal(run('--write').code, 0);
  writeFileSync(join(P, x.video.file), 'rendered again');
  for (const args of [[], ['--write']]) {
    const r = run(...args);
    assert.equal(r.code, 1);
    assert.match(r.out, /not the video these words were written for/);
  }
});
test('a copy file written by hand is never replaced', { skip }, (t) => {
  const { P, run } = project(t);
  writeFileSync(join(P, `${ID}.md`), '# Mine\n');
  const r = run('--write');
  assert.equal(r.code, 1);
  assert.match(r.out, /written by hand/);
  assert.equal(readFileSync(join(P, `${ID}.md`), 'utf8'), '# Mine\n');
});
test('a kit from before the JSON files still passes', { skip }, (t) => {
  const { P, run, json } = project(t);
  run('--write');
  const { video } = json();
  rmSync(join(P, `${ID}.json`));
  const r = run();
  assert.equal(r.code, 0, r.out);
  assert.match(r.out, /NOTE .*has no \.json/);
  copyFileSync(join(P, video.file), join(P, 'notes.txt'));
  assert.match(run().out, /stray file/);
});

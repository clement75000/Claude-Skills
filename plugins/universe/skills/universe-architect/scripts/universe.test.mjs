// Acceptance tests of universe.mjs, on a throwaway copy of examples/plumb. Run: node --test <this file>
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const TOOL = join(HERE, 'universe.mjs');
const EXAMPLE = join(HERE, '..', 'examples', 'plumb');

function lab(t, { empty = false } = {}) {
  const root = mkdtempSync(join(tmpdir(), 'universe-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const env = { ...process.env, UNIVERSES_DIR: join(root, 'universes') };
  const dir = join(root, 'universes', 'plumb');
  if (!empty) cpSync(EXAMPLE, dir, { recursive: true });
  const run = (...args) => {
    const r = spawnSync(process.execPath, [TOOL, ...args], { cwd: root, env, encoding: 'utf8' });
    return { ok: r.status === 0, out: r.stdout + r.stderr, json: () => JSON.parse(r.stdout) };
  };
  const good = (...args) => { const r = run(...args); assert.ok(r.ok, `${args.join(' ')}\n${r.out}`); return r; };
  const bad = (re, ...args) => { const r = run(...args); assert.ok(!r.ok, `should fail: ${args.join(' ')}`); assert.match(r.out, re); return r; };
  const get = (f) => JSON.parse(readFileSync(join(dir, f), 'utf8'));
  const put = (f, v) => writeFileSync(join(dir, f), JSON.stringify(v, null, 2));
  const edit = (f, fn) => { const v = get(f); fn(v); put(f, v); };
  return { root, dir, run, good, bad, get, put, edit };
}

test('the example is sound, released, and its generated files are current', (t) => {
  const { good } = lab(t);
  const { out } = good('check', 'plumb');
  assert.match(out, /0 error\(s\)/);
  assert.doesNotMatch(out, /out of date/);
  assert.match(good('diff', 'plumb').out, /nothing changed since 1\.1\.0/);
});

test('a skeleton can be made, but not released with its TODOs', (t) => {
  const { good, bad } = lab(t, { empty: true });
  good('init', 'plumb', '--name', 'Plumb');
  for (const r of ['characters/a', 'locations/b', 'objects/c', 'episodes/d', 'assets/e']) good('new', 'plumb', r);
  assert.match(good('check', 'plumb').out, /still to write/);
  bad(/not released/, 'release', 'plumb', '--summary', 'x');
  bad(/not an id/, 'init', '../out');
  bad(/not an id/, 'new', 'plumb', 'characters/..');
});

test('the Bible has its 20 sections and comes only from the records', (t) => {
  const { good, dir, edit } = lab(t);
  const read = () => readFileSync(join(dir, 'BIBLE.md'), 'utf8');
  assert.equal(read().match(/^## \d+\. /gm).length, 20);
  edit('characters/dram.json', (c) => { c.personality = 'Changed on purpose'; });
  assert.match(good('check', 'plumb').out, /BIBLE\.md is out of date/);
  good('bible', 'plumb');
  assert.match(read(), /Changed on purpose/);
  assert.match(read(), /draft after 1\.1\.0/);
});

test('packages are deterministic, scoped and different per client', (t) => {
  const { good, get } = lab(t);
  const pack = (client, ...more) => good('extract', 'plumb', '--for', client, '--episode', 'ep02', '--scene', 's1', ...more).json();
  const story = pack('screenwriting');
  const motion = pack('motion');
  assert.deepEqual(pack('motion'), motion);

  assert.ok(story.entities.characters.dram.motivation && story.global.rules.narrative && !story.global.rules.motion);
  assert.ok(motion.entities.characters.dram.performance && motion.global.rules.motion && !motion.global.rules.narrative);
  assert.ok(!motion.entities.characters.dram.motivation);

  const u = get('universe.json');
  const essential = Object.keys(u.anchors).filter((a) => u.anchors[a].level === 'essential');
  for (const client of ['screenwriting', 'motion', 'image', 'video', 'sound', 'full']) {
    const p = pack(client);
    assert.deepEqual(Object.keys(p.entities.characters), ['dram', 'tod']);
    assert.deepEqual(p.omitted.characters, ['quintal', 'scruple']);
    for (const a of essential) assert.ok(p.global.anchors[a], `${client} lost the anchor ${a}`);
    assert.deepEqual(p.global.forbidden, u.forbidden);
    assert.ok(p.entities.characters.dram.forbidden['point-up'], `${client} lost a character's rule`);
    assert.equal(p.universe.version, '1.1.0');
  }
});

test('image packages carry prompts, references, the right light and only the colors in scope', (t) => {
  const { good } = lab(t);
  const at = (scene, ep = 'ep01') => good('extract', 'plumb', '--for', 'image', '--episode', ep, '--scene', scene).json();
  const market = at('s1');
  const shed = at('s3');
  assert.match(market.guidance.prompts['characters/dram'], /cobalt #2B4C9B/);
  assert.equal(market.guidance.references[0].id, 'cast-lineup');
  assert.match(market.production.lighting, /rising/);
  assert.ok(market.guidance.negative.every((n) => !/\bnever\b/i.test(n)));
  assert.ok(!market.global.rules.visual.color.palette.tar && shed.global.rules.visual.color.palette.tar);
  assert.match(shed.guidance.prompts['characters/scruple'], /State: without the Tally Cord/);
});

test('continuity follows the story: facts start, end and never come from the future', (t) => {
  const { good } = lab(t);
  const facts = (ep, scene) => Object.keys(good('extract', 'plumb', '--for', 'screenwriting', '--episode', ep, '--scene', scene).json().production.continuity);
  assert.ok(facts('ep01', 's1').includes('quintal-center'));
  assert.ok(!facts('ep01', 's1').includes('quintal-red-knot'));
  assert.ok(facts('ep01', 's3').includes('quintal-moves') && !facts('ep01', 's3').includes('quintal-center'));
  assert.ok(facts('ep02', 's2').includes('quintal-red-knot'));
  assert.ok(!facts('ep02', 's1').includes('tod-shares'));
});

test('a deliberate inconsistency is found and ranked', (t) => {
  const { bad, good, root } = lab(t);
  const file = join(root, 'proposal.json');
  const say = (v) => writeFileSync(file, JSON.stringify(v));
  say({ visual: { shape: 'sphere', height: 1.02, colors: { body: '#EDE4D4', band: 'oxblood' }, wings: 'two' }, performance: { limits: 'Too heavy to be hooked across' } });
  const res = JSON.parse(bad(/reject/, 'compare', 'plumb', 'characters/dram', file).out);
  const severity = Object.fromEntries(res.findings.map((f) => [f.path, f.severity]));
  assert.deepEqual(severity, { 'visual.shape': 'critical', 'visual.colors.band': 'critical', 'performance.limits': 'major', 'visual.wings': 'minor' });
  assert.deepEqual(res.matches, ['visual.height', 'visual.colors.body']);
  assert.ok(res.notCovered.includes('visual.eyes') && res.lookFor.length > 5);

  say({ visual: { shape: 'cone', colors: { body: 'slip' } } });
  assert.equal(good('compare', 'plumb', 'characters/dram', file).json().verdict, 'no measured deviation');
});

test('check finds broken references, colors, times, outfits and facts', (t) => {
  const { bad, edit } = lab(t);
  edit('characters/tod.json', (c) => { c.visual.colors.band = 'tar'; c.visual.colors.cap = 'pink'; c.relationships.nobody = 'x'; });
  edit('episodes/ep02.json', (e) => { e.scenes[0].time = 'midnight'; e.scenes[1].characters.dram.outfit = 'cape'; e.facts['tod-shares'].replaces = 'nothing'; });
  edit('universe.json', (u) => { u.visual.color.palette.copper = { hex: '#FF0000', role: 'accent', use: 'x' }; u.visual.color.contrast[0].min = 9; });
  const { out } = bad(/error/, 'check', 'plumb');
  for (const re of [/"tar" is reserved/, /"pink" is not in the palette/, /characters\/nobody, which does not exist/, /"midnight"/, /"cape"/, /not an earlier fact/, /saturation/, /under 9/]) assert.match(out, re);
});

test('two characters that look alike are reported', (t) => {
  const { good, edit } = lab(t);
  edit('characters/tod.json', (c) => { c.status = 'experimental'; });
  good('new', 'plumb', 'characters/twin');
  edit('characters/twin.json', (c) => { c.visual.shape = 'Cone'; c.visual.height = 1.1; c.visual.colors = { body: 'slip', band: 'mustard' }; });
  assert.match(good('check', 'plumb').out, /dram and characters\/twin: same shape/);
});

test('a new character joins without touching the others', (t) => {
  const { good, get, put, dir } = lab(t);
  const files = () => Object.fromEntries(readdirSync(join(dir, 'characters')).map((f) => [f, readFileSync(join(dir, 'characters', f), 'utf8')]));
  const before = files();
  const grain = { ...get('characters/tod.json'), id: 'grain', name: 'Grain', relationships: {} };
  grain.visual = { ...grain.visual, shape: 'bead', height: 0.4 };
  put('characters/grain.json', grain);
  assert.match(good('diff', 'plumb').out, /at least a minor version/);
  good('release', 'plumb', '--summary', 'Grain joins');
  assert.equal(get('universe.json').version, '1.2.0');
  const { 'grain.json': added, ...others } = files();
  assert.ok(added);
  assert.deepEqual(others, before);
});

test('a locked decision changes only on purpose, and the change is recorded and passed on', (t) => {
  const { good, bad, get, edit } = lab(t);
  edit('characters/dram.json', (c) => { c.visual.height = 1.3; });
  bad(/locked: visual/, 'check', 'plumb');
  bad(/nothing was generated/, 'extract', 'plumb', '--for', 'image', '--characters', 'dram');
  bad(/--unlock/, 'release', 'plumb', '--summary', 'Dram grows');
  bad(/matches no locked change/, 'release', 'plumb', '--summary', 'x', '--unlock', 'characters/tod:visual');
  assert.match(good('impact', 'plumb', 'characters/dram').out, /episodes\/ep01: scene s1/);
  bad(/need a major version/, 'release', 'plumb', '--summary', 'x', '--unlock', 'characters/dram:visual.height', '--bump', 'patch');
  good('release', 'plumb', '--summary', 'Dram grows', '--unlock', 'characters/dram:visual.height');
  assert.equal(get('universe.json').version, '2.0.0');
  assert.deepEqual(get('changelog.json').at(-1).unlocked, [{ record: 'characters/dram', path: 'visual.height', from: 1, to: 1.3 }]);
  const saved = get('contexts/motion-ep02-s1.json');
  assert.equal(saved.universe.version, '2.0.0');
  assert.equal(saved.entities.characters.dram.visual.height, 1.3);
});

test('locks cannot be slipped off: anchors, bans, lock lists, deletions, versions, the release itself', (t) => {
  const cases = [
    ['universe.json', (u) => { delete u.anchors.hanging; }, /essential anchor/],
    ['universe.json', (u) => { u.anchors.hanging.level = 'supporting'; }, /essential anchor/],
    ['universe.json', (u) => { u.forbidden.ground.rule = 'Floors are fine'; }, /forbidden rule/],
    ['universe.json', (u) => { u.version = '3.0.0'; }, /set by hand/],
    ['characters/dram.json', (c) => { c.locks = []; }, /unlocks canonical, visual/],
    ['characters/dram.json', (c) => { c.visual.colors.hat = 'mustard'; }, /locked: visual/],
    ['released.json', (r) => { r.characters.dram.visual.height = 2; }, /edited by hand/],
  ];
  for (const [file, change, re] of cases) {
    const { bad, edit } = lab(t);
    edit(file, change);
    bad(re, 'check', 'plumb');
  }
  const { bad, dir } = lab(t);
  rmSync(join(dir, 'locations', 'long-line.json'));
  bad(/released record/, 'check', 'plumb');
});

test('a frozen episode keeps the packages it was made with', (t) => {
  const { good, bad, get, edit } = lab(t);
  good('extract', 'plumb', '--for', 'motion', '--episode', 'ep01', '--save');
  good('freeze', 'plumb', 'episodes/ep01');
  edit('characters/scruple.json', (c) => { c.motivation = 'To lose count, once'; });
  good('release', 'plumb', '--summary', 'ep01 is out');
  assert.equal(get('contexts/motion-ep01.json').universe.version, '1.1.0');
  assert.equal(get('contexts/motion-ep02-s1.json').universe.version, '1.2.0');
  edit('episodes/ep01.json', (e) => { e.logline = 'x'; });
  bad(/the record is frozen/, 'check', 'plumb');
});

test('an exported universe is imported elsewhere, and work goes on with its locks', (t) => {
  const a = lab(t);
  const b = lab(t, { empty: true });
  const file = join(a.root, 'plumb.json');
  a.good('export', 'plumb', '--out', file);
  assert.match(b.good('import', file).out, /version 1\.1\.0/);
  cpSync(join(a.dir, 'assets'), join(b.dir, 'assets'), { recursive: true });
  b.good('check', 'plumb');
  assert.deepEqual(b.get('characters/dram.json'), a.get('characters/dram.json'));
  b.edit('characters/scruple.json', (c) => { c.motivation = 'To lose count, once'; });
  b.good('release', 'plumb', '--summary', 'Scruple relents');
  assert.equal(b.get('universe.json').version, '1.2.0');
  b.edit('characters/scruple.json', (c) => { c.visual.shape = 'square'; });
  b.bad(/locked/, 'check', 'plumb');
  b.edit('characters/scruple.json', (c) => { c.visual.shape = 'disc'; c.role = 'Clerk'; });
  b.bad(/unreleased changes/, 'export', 'plumb', '--out', file);

  const evil = JSON.parse(readFileSync(file, 'utf8'));
  evil.characters['../../evil'] = evil.characters.dram;
  writeFileSync(file, JSON.stringify(evil));
  lab(t, { empty: true }).bad(/not a universe bundle/, 'import', file);
  assert.ok(!existsSync(join(a.root, 'evil.json')));
});

test('a universe without characters, story or sound is complete', (t) => {
  const { good, get, put } = lab(t, { empty: true });
  good('init', 'plumb', '--name', 'Slow Weather');
  const off = { applies: false, reason: 'Abstract loops' };
  const u = JSON.parse(JSON.stringify(get('universe.json')).replaceAll(/TODO[^"]*/g, 'Bands of color drift'));
  Object.assign(u, { characterDesign: off, costume: off, objectDesign: off, narrative: off, sound: off });
  put('universe.json', u);
  assert.match(good('release', 'plumb', '--summary', 'First').out, /1\.0\.0/);
  const p = good('extract', 'plumb', '--for', 'video').json();
  assert.deepEqual(p.entities, { characters: {}, locations: {}, objects: {} });
  assert.equal(p.global.rules.sound.applies, false);
});

test('mistakes in a request are explained', (t) => {
  const { bad } = lab(t);
  bad(/must be one of/, 'extract', 'plumb', '--for', 'poetry');
  bad(/There are: dram/, 'extract', 'plumb', '--for', 'image', '--characters', 'nobody');
  bad(/no scene "s9"/, 'extract', 'plumb', '--for', 'image', '--episode', 'ep01', '--scene', 's9');
  bad(/unknown option/, 'extract', 'plumb', '--fro', 'image');
  bad(/no universe/, 'check', 'nowhere');
});

#!/usr/bin/env node
// Keeps a universe's canonical data: one JSON file per record, in the user's repository. Everything else (BIBLE.md,
// contexts/, released.json, changelog.json) is generated from it. No dependency; works on the current folder.
// `node universe.mjs help` lists the commands. The rules it applies are in references/context-contract.md and
// references/consistency-validation.md.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const read = (file) => {
  try {
    return JSON.parse(readFileSync(file, 'utf8'));
  } catch (e) {
    throw new Stop(`${file}: ${e.message}`);
  }
};
const write = (file, value) => {
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, typeof value === 'string' ? value : `${JSON.stringify(value, null, 2)}\n`);
};
class Stop extends Error {}

const SCHEMA = read(join(HERE, '..', 'schemas', 'universe.schema.json'));
const PACKAGE_SCHEMA = read(join(HERE, '..', 'schemas', 'context-package.schema.json'));
const CLIENTS = read(join(HERE, 'clients.json'));
const KINDS = ['characters', 'locations', 'objects', 'episodes', 'assets'];
const DESIGN = ['characters', 'locations', 'objects'];
const ID = /^[a-z][a-z0-9-]*$/;

// ---------------------------------------------------------------- JSON Schema: the subset that schemas/ uses

function schemaErrors(schema, value, root = schema, at = '') {
  const out = [];
  const err = (msg) => out.push(`${at || '(root)'}: ${msg}`);
  if (schema.$ref) out.push(...schemaErrors(root.$defs[schema.$ref.replace('#/$defs/', '')], value, root, at));
  if (schema.anyOf) {
    const tries = schema.anyOf.map((s) => schemaErrors(s, value, root, at));
    if (tries.every((t) => t.length)) out.push(...tries.reduce((a, b) => (b.length < a.length ? b : a)));
  }
  const type = Array.isArray(value) ? 'array' : value === null ? 'null' : typeof value;
  if ('const' in schema && value !== schema.const) err(`must be ${JSON.stringify(schema.const)}`);
  if (schema.enum && !schema.enum.includes(value)) err(`"${value}" is not one of ${schema.enum.join(', ')}`);
  if (schema.type && schema.type !== type) return [...out, `${at || '(root)'}: must be ${schema.type}, is ${type}`];
  if (type === 'string') {
    if (value.length < (schema.minLength ?? 0)) err('is empty');
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) err(`"${value}" does not match ${schema.pattern}`);
  }
  if (type === 'number') {
    if (value < schema.minimum) err(`${value} is under ${schema.minimum}`);
    if (value > schema.maximum) err(`${value} is over ${schema.maximum}`);
  }
  if (type === 'array') {
    if (value.length < (schema.minItems ?? 0)) err(`needs at least ${schema.minItems} item(s)`);
    if (schema.items) value.forEach((v, i) => out.push(...schemaErrors(schema.items, v, root, `${at}[${i}]`)));
  }
  if (type === 'object') {
    const keys = Object.keys(value);
    if (keys.length < (schema.minProperties ?? 0)) err('is empty');
    for (const k of schema.required ?? []) if (!Object.hasOwn(value, k)) err(`"${k}" is missing`);
    for (const k of keys) {
      const p = at ? `${at}.${k}` : k;
      const known = schema.properties && Object.hasOwn(schema.properties, k);
      if (schema.propertyNames && !new RegExp(schema.propertyNames.pattern).test(k)) err(`bad id "${k}"`);
      if (known) out.push(...schemaErrors(schema.properties[k], value[k], root, p));
      else if (schema.additionalProperties === false) err(`unknown field "${k}"`);
      else if (schema.additionalProperties) out.push(...schemaErrors(schema.additionalProperties, value[k], root, p));
    }
  }
  return out;
}

// ---------------------------------------------------------------- data helpers

const isMap = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const same = (a, b) => stable(a) === stable(b);
const under = (path, prefix) => prefix === '*' || path === prefix || path.startsWith(`${prefix}.`);
const get = (o, path) => path.split('.').reduce((v, k) => (isMap(v) && Object.hasOwn(v, k) ? v[k] : undefined), o);
const uniq = (list) => [...new Set(list)];
const text = (v) => (isMap(v) ? Object.values(v) : [v].flat()).join('; ');

function stable(v) {
  if (Array.isArray(v)) return `[${v.map(stable).join(',')}]`;
  if (isMap(v)) return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${stable(v[k])}`).join(',')}}`;
  return JSON.stringify(v) ?? 'null';
}

// Leaves by dotted path. An array is one leaf: its order can carry meaning (scenes).
function leaves(o, prefix = '', out = {}) {
  for (const [k, v] of Object.entries(o)) {
    if (isMap(v) && Object.keys(v).length) leaves(v, `${prefix}${k}.`, out);
    else out[prefix + k] = v;
  }
  return out;
}

function pick(o, paths) {
  if (!paths) return o;
  const out = {};
  for (const path of paths) {
    const v = get(o, path);
    if (v === undefined) continue;
    const keys = path.split('.');
    let at = out;
    for (const k of keys.slice(0, -1)) at = at[k] ??= {};
    at[keys.at(-1)] = v;
  }
  return out;
}

const records = (b) => ({
  universe: b.universe,
  ...Object.fromEntries(KINDS.flatMap((k) => Object.entries(b[k]).map(([id, r]) => [`${k}/${id}`, r]))),
});

function digest(b) {
  const { version, ...universe } = b.universe;
  const canon = { universe, ...Object.fromEntries(KINDS.map((k) => [k, b[k]])) };
  return createHash('sha256').update(stable(canon)).digest('hex').slice(0, 16);
}

function rgb(hex) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
}
const linear = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
function contrast(a, b) {
  const [x, y] = [a, b].map((h) => rgb(h).map(linear).reduce((s, c, i) => s + c * [0.2126, 0.7152, 0.0722][i], 0));
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}
function saturation(hex) {
  const c = rgb(hex);
  const [hi, lo] = [Math.max(...c), Math.min(...c)];
  return hi === lo ? 0 : (100 * (hi - lo)) / (1 - Math.abs(hi + lo - 1));
}
function lab(hex) {
  const [r, g, b] = rgb(hex).map(linear);
  const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047);
  const y = f(0.2126 * r + 0.7152 * g + 0.0722 * b);
  const z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}
const distance = (a, b) => Math.hypot(...lab(a).map((v, i) => v - lab(b)[i]));

// ---------------------------------------------------------------- disk

function locate(name) {
  if (!name) throw new Stop('which universe? Give its folder or its id');
  const dir = [resolve(name), resolve(process.env.UNIVERSES_DIR || 'universes', name)].find((d) => existsSync(join(d, 'universe.json')));
  if (!dir) throw new Stop(`no universe "${name}" (looked for ${name}/universe.json and ${process.env.UNIVERSES_DIR || 'universes'}/${name}/universe.json)`);
  return dir;
}

function load(dir) {
  const b = { format: 'universe-bundle/1', universe: read(join(dir, 'universe.json')) };
  for (const kind of KINDS) {
    const files = existsSync(join(dir, kind)) ? readdirSync(join(dir, kind)).filter((f) => f.endsWith('.json')).sort() : [];
    b[kind] = Object.fromEntries(files.map((f) => [f.slice(0, -5), read(join(dir, kind, f))]));
  }
  b.changelog = existsSync(join(dir, 'changelog.json')) ? read(join(dir, 'changelog.json')) : [];
  return b;
}
const released = (dir) => (existsSync(join(dir, 'released.json')) ? read(join(dir, 'released.json')) : null);

// ---------------------------------------------------------------- what changed since the release

// Locks count from the moment they are released: a draft can still move.
function lockOf(base, record, path) {
  const r = records(base)[record];
  if (!r || r.status === 'experimental') return null;
  if (r.status === 'frozen') return 'the record is frozen';
  if (record === 'universe') {
    const anchor = /^anchors\.([^.]+)/.exec(path)?.[1];
    if (anchor && r.anchors[anchor]?.level === 'essential') return 'essential anchor';
  }
  const rule = /^forbidden\.([^.]+)/.exec(path)?.[1];
  if (rule && r.forbidden && Object.hasOwn(r.forbidden, rule)) return 'forbidden rule';
  const lock = r.locks.find((l) => under(path, l));
  return lock ? `locked: ${lock}` : null;
}

function changes(base, now) {
  const [A, B] = [records(base), records(now)];
  const out = [];
  for (const record of uniq([...Object.keys(A), ...Object.keys(B)])) {
    const [a, b] = [A[record], B[record]];
    const minorKind = !/^(episodes|assets)\//.test(record);
    if (!a) out.push({ record, path: '', kind: 'added', bump: minorKind && b.status !== 'experimental' ? 'minor' : 'patch' });
    else if (!b) {
      const firm = a.status !== 'experimental';
      const lock = !firm ? null : a.status === 'frozen' ? 'the record is frozen' : minorKind ? 'released record' : null;
      out.push({ record, path: '', kind: 'removed', lock, bump: lock ? 'major' : 'patch' });
    } else {
      const [x, y] = [leaves(a), leaves(b)];
      for (const path of uniq([...Object.keys(x), ...Object.keys(y)])) {
        if ((record === 'universe' && path === 'version') || same(x[path], y[path])) continue;
        const kind = !(path in x) ? 'added' : !(path in y) ? 'removed' : 'changed';
        let lock = lockOf(base, record, path);
        let bump = minorKind && a.status !== 'experimental' ? 'minor' : 'patch';
        if (path === 'locks' && !lock) {
          const gone = x.locks.filter((l) => !y.locks.includes(l));
          if (gone.length && a.status !== 'experimental') lock = `unlocks ${gone.join(', ')}`;
          bump = 'patch';
        }
        // Approving a proposal adds canon; freezing changes none.
        if (path === 'status' && x.status === 'experimental' && minorKind) bump = 'minor';
        if (path === 'status' && y.status === 'frozen') bump = 'patch';
        out.push({ record, path, kind, from: x[path], to: y[path], lock, bump: lock ? 'major' : bump });
      }
    }
  }
  return out;
}

const heaviest = (list) => ['major', 'minor', 'patch'].find((b) => list.some((c) => c.bump === b)) ?? null;
const show = (v) => (v === undefined ? 'nothing' : ((s) => (s.length > 90 ? `${s.slice(0, 87)}…` : s))(JSON.stringify(v)));
const line = (c) => `${c.record}${c.path ? `: ${c.path}` : ''} ${c.kind}${c.path ? ` (${show(c.from)} → ${show(c.to)})` : ''}`;

// Every record that names another one, with the place where it does.
function links(b) {
  const out = [];
  const add = (from, to, why) => out.push({ from, to, why });
  for (const [id, c] of Object.entries(b.characters)) for (const to of Object.keys(c.relationships ?? {})) add(`characters/${id}`, `characters/${to}`, 'relationships');
  for (const [id, l] of Object.entries(b.locations)) for (const to of Object.keys(l.near ?? {})) add(`locations/${id}`, `locations/${to}`, 'near');
  for (const [id, o] of Object.entries(b.objects)) for (const to of o.belongsTo ?? []) add(`objects/${id}`, to, 'belongsTo');
  for (const [id, a] of Object.entries(b.assets)) for (const to of a.of) add(`assets/${id}`, to, 'of');
  for (const [token, c] of Object.entries(b.universe.visual.color.palette)) for (const to of c.only ?? []) add('universe', to, `visual.color.palette.${token}.only`);
  for (const [id, e] of Object.entries(b.episodes)) {
    for (const s of e.scenes) {
      const at = `scene ${s.id}`;
      if (s.location) add(`episodes/${id}`, `locations/${s.location}`, at);
      for (const c of Object.keys(s.characters)) add(`episodes/${id}`, `characters/${c}`, at);
      for (const o of s.objects ?? []) add(`episodes/${id}`, `objects/${o}`, at);
    }
    for (const [f, fact] of Object.entries(e.facts)) for (const to of fact.about) add(`episodes/${id}`, to, `fact ${f}`);
  }
  return out;
}

// ---------------------------------------------------------------- check

const TODO = /^TODO\b/;

function check(dir, b = load(dir)) {
  const errors = [];
  const warnings = [];
  const all = records(b);
  const shape = schemaErrors(SCHEMA, b);
  // Everything after this reads fields the schema guarantees.
  if (shape.length) return { b, errors: shape, warnings };
  const u = b.universe;
  if (basename(dir) !== u.id) warnings.push(`universe: id "${u.id}" ≠ folder "${basename(dir)}"`);

  for (const [record, r] of Object.entries(all)) {
    if (record !== 'universe' && r.id !== record.split('/')[1]) errors.push(`${record}: id "${r.id}" ≠ file name`);
    const todo = Object.entries(leaves(r)).filter(([, v]) => [v].flat().some((s) => TODO.test(s))).map(([p]) => p);
    if (todo.length) warnings.push(`${record}: still to write: ${todo.join(', ')}`);
    for (const lock of r.locks) if (lock !== '*' && get(r, lock) === undefined) errors.push(`${record}: lock "${lock}" names no field`);
    for (const [path, v] of Object.entries(r.variations ?? {})) {
      const value = get(r, path);
      if (value === undefined) errors.push(`${record}: variation "${path}" names no field`);
      const lock = r.locks.find((l) => under(path, l) || under(l, path));
      if (lock) errors.push(`${record}: "${path}" is both locked (${lock}) and allowed to vary`);
      if (typeof value === 'number' && (value < v.min || value > v.max)) errors.push(`${record}: ${path} is ${value}, outside its own range`);
      if (v.allowed && value !== undefined && !v.allowed.some((a) => same(a, value))) errors.push(`${record}: ${path} is not in its own allowed list`);
    }
  }

  for (const { from, to, why } of links(b)) {
    if (!all[to]) errors.push(`${from}: ${why} names ${to}, which does not exist`);
    else if (all[to].status === 'deprecated' && all[from].status !== 'deprecated' && from.startsWith('episodes/')) warnings.push(`${from}: ${why} uses ${to}, which is deprecated`);
    else if (all[to].status === 'experimental' && ['approved', 'frozen'].includes(all[from].status) && from.startsWith('episodes/')) warnings.push(`${from}: ${why} uses ${to}, which is still experimental`);
  }

  // Colors
  const color = u.visual.color;
  const tokensOf = (r) => [r.colors, r.visual?.colors, ...Object.values(r.wardrobe ?? {}).map((w) => w.colors)].flatMap((m) => Object.values(m ?? {}));
  for (const kind of DESIGN)
    for (const [id, r] of Object.entries(b[kind]))
      for (const token of uniq(tokensOf(r))) {
        const c = Object.hasOwn(color.palette, token) && color.palette[token];
        if (!c) errors.push(`${kind}/${id}: color "${token}" is not in the palette`);
        else if (c.only && !c.only.includes(`${kind}/${id}`)) errors.push(`${kind}/${id}: color "${token}" is reserved for ${c.only.join(', ')}`);
      }
  for (const [token, c] of Object.entries(color.palette)) {
    const s = saturation(c.hex);
    if (s > (color.maxSaturation ?? 100) + 0.5) errors.push(`universe: color "${token}" ${c.hex} has ${Math.round(s)} % saturation, over the limit of ${color.maxSaturation} %`);
  }
  for (const { a, b: other, min } of color.contrast ?? []) {
    const missing = [a, other].find((t) => !Object.hasOwn(color.palette, t));
    if (missing) errors.push(`universe: contrast names "${missing}", which is not in the palette`);
    else {
      const got = contrast(color.palette[a].hex, color.palette[other].hex);
      if (got < min) errors.push(`universe: contrast of ${a} on ${other} is ${got.toFixed(2)}, under ${min}`);
    }
  }

  // Recognition
  const essential = Object.values(u.anchors).filter((a) => a.level === 'essential');
  if (!essential.length) errors.push('universe: no essential anchor, so nothing makes it recognizable');
  if (essential.length > 7) warnings.push(`universe: ${essential.length} essential anchors; past 7, some are conventions`);
  if (essential.length && uniq(essential.flatMap((a) => a.domains)).length < 2) warnings.push('universe: every essential anchor is in one domain; it is lost as soon as a tool ignores that domain');
  if (!Object.keys(u.variables).length) warnings.push('universe: no creative variable, so every episode will look the same');
  const cast = Object.entries(b.characters).filter(([, c]) => c.status !== 'deprecated');
  cast.forEach(([id, c], i) => {
    for (const [other, d] of cast.slice(i + 1)) {
      const lead = (x) => Object.values(x.visual.colors)[0];
      if (c.visual.shape.toLowerCase() === d.visual.shape.toLowerCase() && lead(c) === lead(d) && Math.abs(c.visual.height - d.visual.height) <= 0.15 * Math.max(c.visual.height, d.visual.height))
        warnings.push(`characters/${id} and characters/${other}: same shape, lead color and height; they will be confused in silhouette`);
    }
    if (c.status !== 'experimental') {
      if (!c.locks.some((l) => l === '*' || l.startsWith('visual')) && c.status !== 'frozen') warnings.push(`characters/${id}: nothing in "visual" is locked, so its look can drift`);
      if (!Object.keys(c.forbidden).length) warnings.push(`characters/${id}: no forbidden change`);
      if (!Object.values(b.assets).some((a) => a.of.includes(`characters/${id}`) && (a.file || a.url) && ['approved', 'frozen'].includes(a.status))) warnings.push(`characters/${id}: no approved reference picture; words alone will not hold its look from one image model to another`);
    }
  });
  for (const [id, a] of Object.entries(b.assets)) {
    if (a.file && !existsSync(join(dir, a.file))) errors.push(`assets/${id}: file ${a.file} is missing`);
    if (!a.file && !a.url && !a.brief) errors.push(`assets/${id}: no file, no url and no brief to make it from`);
    if (!a.file && !a.url && a.status !== 'experimental') errors.push(`assets/${id}: ${a.status}, but there is no picture yet`);
  }

  // Episodes
  const facts = {};
  const numbers = {};
  for (const [id, e] of Object.entries(b.episodes)) {
    if (numbers[e.number]) errors.push(`episodes/${id}: number ${e.number} is taken by ${numbers[e.number]}`);
    numbers[e.number] = id;
    const sceneIds = e.scenes.map((s) => s.id);
    if (uniq(sceneIds).length < sceneIds.length) errors.push(`episodes/${id}: two scenes share an id`);
    for (const s of e.scenes) {
      const place = s.location && b.locations[s.location];
      if (place && s.time && !Object.hasOwn(place.lighting, s.time)) errors.push(`episodes/${id}: scene ${s.id} is at "${s.time}", but locations/${s.location} only defines ${Object.keys(place.lighting).join(', ')}`);
      for (const [c, how] of Object.entries(s.characters))
        if (how.outfit && b.characters[c] && !Object.hasOwn(b.characters[c].wardrobe, how.outfit)) errors.push(`episodes/${id}: scene ${s.id} gives ${c} the outfit "${how.outfit}", which is not in the wardrobe`);
    }
    for (const [f, fact] of Object.entries(e.facts)) {
      if (facts[f]) errors.push(`episodes/${id}: fact "${f}" is already in ${facts[f].id}`);
      facts[f] = { id, number: e.number, replaces: fact.replaces };
      if (fact.scene && !sceneIds.includes(fact.scene)) errors.push(`episodes/${id}: fact "${f}" names scene "${fact.scene}", which does not exist`);
    }
  }
  for (const [f, { id, number, replaces }] of Object.entries(facts))
    if (replaces && (!facts[replaces] || replaces === f || facts[replaces].number > number)) errors.push(`episodes/${id}: fact "${f}" replaces "${replaces}", which is not an earlier fact`);

  // Against the last release
  const base = released(dir);
  if (base) {
    if (base.digest !== digest(base)) errors.push('released.json was edited by hand; restore it from git');
    if (base.universe.version !== u.version) errors.push(`universe: version ${u.version} was set by hand (released: ${base.universe.version}); only \`release\` changes it`);
    for (const c of changes(base, b)) if (c.lock) errors.push(`${line(c)}: ${c.lock}`);
    const last = b.changelog.at(-1)?.version;
    if (last !== base.universe.version) errors.push(`changelog.json ends at ${last ?? 'nothing'}, released.json at ${base.universe.version}`);
  }
  if (!errors.length) for (const s of stale(dir, b)) warnings.push(`${s} is out of date: run \`${s === 'BIBLE.md' ? 'bible' : 'extract … --save'}\` or \`release\``);
  return { b, errors, warnings };
}

// ---------------------------------------------------------------- context packages

const HOW = [
  'This package is the authority on the universe for this piece of work. Do not reinterpret or restyle it.',
  'Keep every essential anchor and every forbidden rule, universe-wide and per entity, even when a brief suggests otherwise: report the conflict instead.',
  'Supporting anchors are the default; leave one only for a reason you can state. `variables` and `guidance.variations` are free within their notes.',
  'Do not invent canon. If a needed character, place or fact is missing, see `omitted`, or ask the universe\'s owner to add it.',
  'Paths in `guidance.references` are relative to the universe folder (universes/<universe.id>/ by default). Look at the pictures: they outrank the words on what an entity looks like.',
  'Before you deliver, answer `guidance.criteria` on the finished work, and quote `universe.id` and `universe.version`.',
];

function scope(b, req) {
  const s = { characters: [], locations: [], objects: [], scenes: [] };
  const known = (kind, id) => {
    if (!Object.hasOwn(b[kind], id)) throw new Stop(`no ${kind}/${id}. There are: ${Object.keys(b[kind]).join(', ') || 'none'}`);
    if (b[kind][id].status === 'deprecated') throw new Stop(`${kind}/${id} is deprecated`);
    return id;
  };
  if (req.scene && !req.episode) throw new Stop('--scene needs --episode');
  if (req.episode) {
    known('episodes', req.episode);
    s.episode = b.episodes[req.episode];
    s.scenes = s.episode.scenes.filter((x) => !req.scene || x.id === req.scene);
    if (req.scene && !s.scenes.length) throw new Stop(`episodes/${req.episode} has no scene "${req.scene}". There are: ${s.episode.scenes.map((x) => x.id).join(', ')}`);
    for (const x of s.scenes) {
      if (x.location) s.locations.push(known('locations', x.location));
      s.characters.push(...Object.keys(x.characters).map((id) => known('characters', id)));
      s.objects.push(...(x.objects ?? []).map((id) => known('objects', id)));
    }
  }
  for (const kind of DESIGN) {
    const asked = req[kind] ?? [];
    s[kind].push(...(asked.includes('all') ? Object.keys(b[kind]).filter((id) => ['approved', 'frozen'].includes(b[kind][id].status)) : asked.map((id) => known(kind, id))));
  }
  const refs = [...s.characters.map((id) => `characters/${id}`), ...s.locations.map((id) => `locations/${id}`)];
  for (const [id, o] of Object.entries(b.objects)) if (['approved', 'frozen'].includes(o.status) && (o.belongsTo ?? []).some((r) => refs.includes(r))) s.objects.push(id);
  for (const kind of DESIGN) s[kind] = uniq(s[kind]).sort();
  return s;
}

// Facts true at the end of the scope: earlier settled episodes, then this one up to its last scene in scope.
function continuity(b, s) {
  const refs = ['universe', ...DESIGN.flatMap((k) => s[k].map((id) => `${k}/${id}`))];
  if (s.episode) refs.push(`episodes/${s.episode.id}`);
  const out = {};
  for (const e of Object.values(b.episodes).sort((x, y) => x.number - y.number)) {
    const here = s.episode?.id === e.id;
    if (!here && (!['approved', 'frozen'].includes(e.status) || (s.episode && e.number > s.episode.number))) continue;
    const order = e.scenes.map((x) => x.id);
    const until = here && s.scenes.length ? order.indexOf(s.scenes.at(-1).id) : Infinity;
    const known = Object.entries(e.facts).filter(([, f]) => !f.scene || order.indexOf(f.scene) <= until);
    known.sort(([, x], [, y]) => (x.scene ? order.indexOf(x.scene) : -1) - (y.scene ? order.indexOf(y.scene) : -1));
    for (const [id, f] of known) {
      delete out[f.replaces];
      out[id] = { fact: f.fact, about: f.about, since: `${e.id}${f.scene ? `/${f.scene}` : ''}` };
    }
  }
  return Object.fromEntries(Object.entries(out).filter(([, f]) => f.about.some((r) => refs.includes(r))));
}

const colorWords = (b, map) => Object.entries(map ?? {}).map(([part, t]) => `${part} ${t} ${b.universe.visual.color.palette[t].hex}`).join(', ');

function prompt(b, record, scene) {
  const [kind, id] = record.split('/');
  const r = b[kind][id];
  const parts = [r.canonical];
  if (kind === 'characters') {
    const v = r.visual;
    const how = scene?.characters[id] ?? {};
    const outfit = r.wardrobe[how.outfit ?? 'default'];
    parts.push(`Silhouette: ${v.silhouette}`, `Proportions: ${v.proportions}`, `Face: ${v.face}`, `Eyes: ${v.eyes}`);
    if (v.hair) parts.push(`Hair: ${v.hair}`);
    parts.push(`Surface: ${v.surface}`, `Always visible: ${text(v.features)}`, `Colors: ${colorWords(b, v.colors)}`);
    if (outfit) parts.push(`Wears: ${[outfit.description, outfit.materials, outfit.accessories && text(outfit.accessories), colorWords(b, outfit.colors)].filter(Boolean).join('; ')}`);
    if (how.state) parts.push(`State: ${how.state}`);
  } else {
    parts.push(...Object.entries(r.visual).map(([k, v]) => `${k[0].toUpperCase()}${k.slice(1)}: ${text(v)}`));
    if (r.landmarks) parts.push(`Landmarks: ${text(r.landmarks)}`);
    parts.push(`Colors: ${colorWords(b, r.colors)}`);
    if (scene?.time && r.lighting) parts.push(`Light: ${r.lighting[scene.time]}`);
  }
  return parts.map((p) => p.trim().replace(/[.;]?$/, '.')).join(' ');
}

function extract(b, req, isReleased) {
  const client = CLIENTS[req.for];
  if (!client) throw new Stop(`--for must be one of ${Object.keys(CLIENTS).join(', ')}`);
  const u = b.universe;
  const s = scope(b, req);
  const one = req.scene ? s.scenes[0] : null;
  const mine = (o) => o.domains.some((d) => client.domains.includes(d));
  const keep = (map, test) => Object.fromEntries(Object.entries(map ?? {}).filter(([, v]) => test(v)));
  const refs = DESIGN.flatMap((k) => s[k].map((id) => `${k}/${id}`));
  const anchors = keep(u.anchors, (a) => a.level === 'essential' || mine(a));

  const rules = structuredClone(pick(u, client.universe));
  // A color reserved for a place out of scope is noise, and an invitation to use it.
  if (rules.visual?.color) rules.visual.color.palette = keep(rules.visual.color.palette, (c) => !c.only || c.only.some((r) => refs.includes(r)));

  const entities = {};
  for (const kind of DESIGN)
    entities[kind] = Object.fromEntries(s[kind].map((id) => {
      const r = structuredClone(pick(b[kind][id], client[kind]));
      const worn = one?.characters[id]?.outfit;
      if (kind === 'characters' && worn && r.wardrobe) r.wardrobe = { [worn]: r.wardrobe[worn] };
      return [id, r];
    }));

  const production = { continuity: continuity(b, s) };
  if (s.episode) {
    const { id, number, name, status, logline, constraints } = s.episode;
    production.episode = { id, number, name, status, logline, ...(constraints && { constraints }) };
    if (one) production.scene = one;
    else production.scenes = s.scenes;
    if (one?.location && one.time) production.lighting = b.locations[one.location].lighting[one.time];
  }

  const banned = [['universe', u.forbidden], ...refs.map((r) => [r, records(b)[r].forbidden])].flatMap(([r, map]) => Object.values(map).map((f) => ({ r, ...f })));
  const visual = Boolean(client.prompts);
  const wanted = Object.values(b.assets).filter((a) => ['approved', 'frozen'].includes(a.status) && (a.file || a.url) && (!client.assets || client.assets.includes(a.kind)) && a.of.some((r) => r === 'universe' || refs.includes(r)));
  const guidance = {
    ...(visual && { style: u.visual.style }),
    positive: Object.values(anchors).map((a) => a.rule),
    ...(visual && { prompts: Object.fromEntries(refs.map((r) => [r, prompt(b, r, one)])) }),
    // Generators want keywords, and would draw what a sentence forbids; the sentences are in `forbidden` and `criteria`.
    negative: uniq(visual ? banned.flatMap((f) => f.negative ?? []) : banned.map((f) => f.rule)),
    references: wanted.map(({ id, kind, of, shows, file, url }) => ({ id, kind, of, shows, ...(file ? { file } : { url }) })),
    variations: Object.fromEntries(refs.map((r) => [r, keep(records(b)[r].variations, () => true)]).filter(([, v]) => Object.keys(v).length)),
    criteria: [...Object.values(anchors).map((a) => a.check), ...banned.map((f) => `Is this respected${f.r === 'universe' ? '' : ` (${f.r})`}: ${f.rule}`)],
  };
  // Fields a client does not receive must not come back through the list of what may vary.
  for (const [r, v] of Object.entries(guidance.variations)) {
    const fields = client[r.split('/')[0]];
    if (fields) guidance.variations[r] = Object.fromEntries(Object.entries(v).filter(([p]) => fields.some((f) => under(p, f) || under(f, p))));
    if (!Object.keys(guidance.variations[r]).length) delete guidance.variations[r];
  }

  const warnings = refs.filter((r) => records(b)[r].status === 'experimental').map((r) => `${r} is experimental: not approved canon yet`);
  if (!isReleased) warnings.unshift(`Made from an unreleased draft that differs from version ${u.version}.`);
  const request = Object.fromEntries(['for', 'episode', 'scene', ...DESIGN].filter((k) => req[k]?.length).map((k) => [k, req[k]]));
  const pkg = {
    format: 'universe-context/1',
    howToUse: HOW,
    client: req.for,
    universe: { id: u.id, name: u.name, version: u.version, released: isReleased, digest: digest(b) },
    request,
    global: { identity: u.identity, anchors, forbidden: u.forbidden, variables: keep(u.variables, mine), motifs: u.motifs ?? {}, rules },
    entities,
    production,
    guidance,
    omitted: Object.fromEntries(DESIGN.map((k) => [k, Object.keys(b[k]).filter((id) => !s[k].includes(id) && b[k][id].status !== 'deprecated')])),
    warnings,
  };
  const bad = schemaErrors(PACKAGE_SCHEMA, pkg);
  if (bad.length) throw new Error(`the package breaks its own schema:\n${bad.join('\n')}`);
  return pkg;
}

const isClean = (dir, b) => released(dir)?.digest === digest(b);

// Saved packages, and the Bible, that no longer match the canonical data. The ones of a frozen episode are kept as they
// were: they document what it was made with.
function saved(dir, b) {
  const folder = join(dir, 'contexts');
  if (!existsSync(folder)) return [];
  return readdirSync(folder).filter((f) => f.endsWith('.json')).sort()
    .map((f) => ({ file: `contexts/${f}`, pkg: read(join(folder, f)) }))
    .filter(({ pkg }) => b.episodes[pkg.request?.episode]?.status !== 'frozen');
}
function stale(dir, b) {
  const out = saved(dir, b).filter(({ pkg }) => pkg.universe.digest !== digest(b) || pkg.universe.version !== b.universe.version).map((s) => s.file);
  const file = join(dir, 'BIBLE.md');
  if (existsSync(file) && readFileSync(file, 'utf8').replaceAll('\r\n', '\n') !== bible(b, isClean(dir, b))) out.unshift('BIBLE.md');
  return out;
}

// ---------------------------------------------------------------- the Bible

const title = (k) => ((s) => s[0].toUpperCase() + s.slice(1))(k.replace(/([A-Z])/g, ' $1').replaceAll('-', ' ').toLowerCase());
const cell = (v) => String(v ?? '').replaceAll('|', '\\|').replaceAll('\n', ' ');
const table = (head, rows) => (rows.length ? [`| ${head.join(' | ')} |`, `| ${head.map(() => '---').join(' | ')} |`, ...rows.map((r) => `| ${r.map(cell).join(' | ')} |`)].join('\n') : '_None._');
function md(v, depth = 0) {
  if (v?.applies === false) return `_Not used in this universe: ${v.reason}_`;
  const pad = '  '.repeat(depth);
  return Object.entries(v).map(([k, x]) => {
    if (Array.isArray(x)) return `${pad}- **${title(k)}**:${x.length ? `\n${x.map((i) => `${pad}  - ${isMap(i) ? stable(i) : i}`).join('\n')}` : ' none'}`;
    if (isMap(x)) return Object.keys(x).length ? `${pad}- **${title(k)}**:\n${md(x, depth + 1)}` : `${pad}- **${title(k)}**: none`;
    return `${pad}- **${title(k)}**: ${x}`;
  }).join('\n');
}

function bible(b, isReleased) {
  const u = b.universe;
  const { vision, philosophy, ...identity } = u.identity;
  const { palette, contrast: pairs, ...color } = u.visual.color;
  const { color: _, ...visual } = u.visual;
  const ruleTable = (map) => table(['Id', 'Rule', 'Why'], Object.entries(map).map(([id, f]) => [id, f.rule, f.why]));
  const anchorTable = (level) => table(['Id', 'Rule', 'Check', 'Domains'], Object.entries(u.anchors).filter(([, a]) => a.level === level).map(([id, a]) => [id, a.rule, a.check, a.domains.join(', ')]));
  const entity = (kind, r, extra = '') => {
    const { id, name, status, canonical, ...rest } = r;
    const p = DESIGN.includes(kind) ? `\n\n**Generation prompt** (after the universe's style sentence):\n\n> ${prompt(b, `${kind}/${id}`)}` : '';
    const neg = Object.values(r.forbidden ?? {}).map((f) => f.negative).filter(Boolean).join(', ');
    return `### ${name}\n\n\`${kind}/${id}\` · ${status}\n\n${canonical}\n\n${md(rest)}${p}${neg ? `\n\n**Negative prompt**: ${neg}` : ''}${extra}`;
  };
  const registry = (kind) => Object.values(b[kind]).map((r) => entity(kind, r)).join('\n\n') || '_None._';
  const varies = [...DESIGN.flatMap((k) => Object.values(b[k]).flatMap((r) => Object.entries(r.variations).map(([p, v]) => [`${k}/${r.id}`, p, v.allowed ? v.allowed.join(', ') : v.min !== undefined || v.max !== undefined ? `${v.min ?? '…'} to ${v.max ?? '…'}` : 'free', v.note])))];
  const facts = Object.values(b.episodes).sort((x, y) => x.number - y.number).flatMap((e) => Object.entries(e.facts).map(([id, f]) => [id, f.fact, f.about.join(', '), `${e.id}${f.scene ? `/${f.scene}` : ''}`, f.replaces]));
  const parts = [
    ['Universe identity', md({ id: u.id, status: u.status, ...identity })],
    ['Creative vision', md({ vision, philosophy })],
    ['Recognition anchors', `Essential: always true.\n\n${anchorTable('essential')}\n\nSupporting: true by default, with controlled variation.\n\n${anchorTable('supporting')}\n\nMotifs:\n\n${table(['Id', 'Meaning', 'Use'], Object.entries(u.motifs ?? {}).map(([id, m]) => [id, m.meaning, m.use]))}`],
    ['Visual language', md(visual)],
    ['Color system', `${table(['Token', 'Hex', 'Role', 'Use', 'Reserved for'], Object.entries(palette).map(([id, c]) => [id, c.hex, c.role, c.use, c.only?.join(', ')]))}\n\n${md(color)}\n\n${table(['Contrast', 'Minimum', 'Actual'], (pairs ?? []).map((p) => [`${p.a} on ${p.b}`, p.min, contrast(palette[p.a].hex, palette[p.b].hex).toFixed(2)]))}`],
    ['Character registry', `${md(u.characterDesign)}\n\n${registry('characters')}`],
    ['Costume conventions', md(u.costume)],
    ['Location registry', registry('locations')],
    ['Environment rules', md(u.environment)],
    ['Object and prop conventions', `${md(u.objectDesign)}\n\n${registry('objects')}`],
    ['Animation language', md(u.motion)],
    ['Cinematography conventions', md(u.camera)],
    ['Sound identity', md(u.sound)],
    ['Narrative rules', md(u.narrative)],
    ['Continuity constraints', `${table(['Episode', 'Status', 'Logline'], Object.values(b.episodes).sort((x, y) => x.number - y.number).map((e) => [`${e.number}. ${e.name} (\`${e.id}\`)`, e.status, e.logline]))}\n\n${table(['Fact', 'What is true', 'About', 'Since', 'Replaces'], facts)}`],
    ['Allowed variations', `Free in every production:\n\n${table(['Id', 'Freedom', 'Domains'], Object.entries(u.variables).map(([id, v]) => [id, v.rule, v.domains.join(', ')]))}\n\nPer record:\n\n${table(['Record', 'Field', 'Values', 'Note'], varies)}`],
    ['Forbidden deviations', `${ruleTable(u.forbidden)}\n\nPer record:\n\n${table(['Record', 'Rule', 'Why'], DESIGN.flatMap((k) => Object.values(b[k]).flatMap((r) => Object.values(r.forbidden).map((f) => [`${k}/${r.id}`, f.rule, f.why]))))}\n\nLocked fields:\n\n${table(['Record', 'Fields'], Object.entries(records(b)).filter(([, r]) => r.locks.length || r.status === 'frozen').map(([id, r]) => [id, r.status === 'frozen' ? 'all (frozen)' : r.locks.join(', ')]))}`],
    ['Canonical references', table(['Id', 'Kind', 'Of', 'Shows', 'Where', 'Status'], Object.values(b.assets).map((a) => [a.id, a.kind, a.of.join(', '), a.shows, a.file ?? a.url ?? '(to make)', a.status]))],
    ['Version information', md({ version: isReleased ? u.version : `draft after ${u.version}`, digest: digest(b), format: u.format })],
    ['Change history', [...b.changelog].reverse().map((r) => `### ${r.version} · ${r.date}\n\n${r.summary}\n\n${r.changes.map((c) => `- ${c}`).join('\n')}${r.unlocked?.length ? `\n\nLocked decisions changed on purpose:\n\n${md(Object.fromEntries(r.unlocked.map((x) => [`${x.record}: ${x.path || 'record'}`, `${show(x.from)} → ${show(x.to)}`])))}` : ''}`).join('\n\n') || '_Not released yet._'],
  ];
  return `<!-- Generated by universe-architect from the JSON records in this folder. Edit those, not this file. -->\n\n# ${u.name}: universe bible\n\n${u.identity.premise}\n\n${parts.map(([h, body], i) => `## ${i + 1}. ${h}\n\n${body}`).join('\n\n')}\n`;
}

// ---------------------------------------------------------------- compare a proposal with the canon

// `proposal` is a partial record: what a new design says, or what somebody read off a picture.
function compare(b, record, proposal) {
  const r = records(b)[record];
  if (!r || record.startsWith('episodes/') || record.startsWith('assets/')) throw new Stop(`${record} is not a character, location, object or "universe" of this one. For a new design, add the record and run \`check\``);
  const { palette, tolerance = 10 } = b.universe.visual.color;
  const hexOf = (v) => (/^#[0-9A-Fa-f]{6}$/.test(v) ? v : Object.hasOwn(palette, v) ? palette[v].hex : null);
  const canon = leaves(r);
  const said = leaves(proposal);
  const findings = [];
  const matches = [];
  for (const [path, got] of Object.entries(said)) {
    if (['id', 'status', 'locks'].includes(path)) continue;
    const want = get(r, path);
    const isColor = record === 'universe' ? path.endsWith('.hex') : path.split('.').includes('colors');
    const push = (severity, note, judge = false) => findings.push({ severity, path, canonical: want, proposed: got, note, ...(judge && { judge }) });
    if (isColor && typeof got === 'string') {
      const hex = hexOf(got);
      if (!hex) { push('major', 'not a palette color'); continue; }
      if (typeof want === 'string') {
        const d = distance(hex, hexOf(want));
        if (d <= tolerance && (got.startsWith('#') || got === want)) { matches.push(path); continue; }
        const near = Object.entries(palette).map(([t, c]) => [distance(hex, c.hex), t]).sort((x, y) => x[0] - y[0])[0];
        const lock = lockOf(b, record, path);
        const vary = variation(r, path);
        if (vary?.allowed?.some((a) => got === a || (got.startsWith('#') && hexOf(a) && distance(hex, hexOf(a)) <= tolerance))) { matches.push(path); continue; }
        if (vary && !vary.allowed && !lock) { push('minor', `may vary: ${vary.note}`, true); continue; }
        push(lock ? 'critical' : 'major', `${d.toFixed(0)} away from ${want} ${hexOf(want)} (tolerance ${tolerance}); nearest palette color: ${near[1]}${lock ? `; ${lock}` : ''}`);
        continue;
      }
    }
    if (want === undefined) { push('minor', 'the canon says nothing about this: add it, or drop it'); continue; }
    if (same(want, got) || (typeof want === 'number' && typeof got === 'number' && Math.abs(want - got) <= 0.05 * Math.abs(want))) { matches.push(path); continue; }
    const vary = variation(r, path);
    if (vary) {
      const inside = vary.allowed ? vary.allowed.some((a) => same(a, got)) : typeof got === 'number' ? !(got < vary.min || got > vary.max) : null;
      if (inside) matches.push(path);
      else push(inside === null ? 'minor' : 'major', inside === null ? `may vary: ${vary.note}` : `outside the allowed variation: ${vary.note}`, inside === null);
      continue;
    }
    const lock = lockOf(b, record, path);
    const prose = [want, got].every((v) => typeof v !== 'number' && /\s/.test([v].flat().join(' ')));
    push(lock ? 'critical' : 'major', `${lock ?? 'approved canon'}${prose ? '; decide whether the meaning differs or only the words' : ''}`, prose);
  }
  const order = ['critical', 'major', 'minor'];
  findings.sort((x, y) => order.indexOf(x.severity) - order.indexOf(y.severity));
  const firm = findings.filter((f) => !f.judge);
  const fields = record === 'universe' ? [] : Object.keys(canon).filter((p) => /^(visual|colors)\b/.test(p));
  return {
    format: 'universe-comparison/1',
    record,
    version: b.universe.version,
    verdict: firm.some((f) => f.severity === 'critical') ? 'reject' : firm.some((f) => f.severity === 'major') ? 'correct' : findings.length ? 'judge' : 'no measured deviation',
    findings,
    matches,
    notCovered: fields.filter((p) => !Object.keys(said).some((q) => under(q, p) || under(p, q))),
    lookFor: [...Object.values(b.universe.anchors).filter((a) => a.level === 'essential').map((a) => a.check), ...Object.values({ ...b.universe.forbidden }).map((f) => `Universe: ${f.rule}`), ...(record === 'universe' ? [] : Object.values(r.forbidden).map((f) => `${r.name}: ${f.rule}`))],
  };
}
const variation = (r, path) => Object.entries(r.variations ?? {}).find(([p]) => under(path, p))?.[1];

// ---------------------------------------------------------------- commands

function ensureSound(dir) {
  const res = check(dir);
  if (res.errors.length) throw new Stop(`${res.errors.length} error(s), so nothing was generated:\n- ${res.errors.join('\n- ')}`);
  return res;
}
function loadValid(dir) {
  const b = load(dir);
  const bad = schemaErrors(SCHEMA, b);
  if (bad.length) throw new Stop(`${bad.length} error(s):\n- ${bad.join('\n- ')}`);
  return b;
}

const HELP = `universe.mjs <command>. <universe> is a folder, or an id in ./universes (or $UNIVERSES_DIR).

  init <id> [--name <name>]            a skeleton in universes/<id>, to fill in
  new <universe> <kind>/<id>           a record to fill in (${KINDS.join(', ')})
  check <universe>                     structure, references, colors, continuity, locks
  compare <universe> <record> <file>   a proposed or observed record (partial JSON) against the canon
  impact <universe> <record>           everything that names a record
  diff <universe>                      changes since the last release, and the version they need
  freeze <universe> <record>[:<path>]… lock a field, or the whole record
  release <universe> --summary <text>  record the changes: version, changelog, released.json, Bible, saved packages
      [--bump major|minor|patch] [--unlock <record>[:<path>]]… [--date YYYY-MM-DD]
  extract <universe> --for <client>    a context package (${Object.keys(CLIENTS).join(', ')})
      [--episode <id> [--scene <id>]] [--characters a,b|all] [--locations …] [--objects …] [--save [name]]
  bible <universe>                     write BIBLE.md again
  export <universe> --out <file>       the whole canon in one portable file
  import <file> [--as-draft]           a bundle into universes/<id>`;

function parse(argv) {
  const opts = {};
  const rest = [];
  const flags = ['as-draft'];
  const optional = ['save'];
  const values = ['name', 'summary', 'bump', 'unlock', 'date', 'for', 'episode', 'scene', 'characters', 'locations', 'objects', 'out'];
  for (let i = 0; i < argv.length; i++) {
    if (!argv[i].startsWith('--')) { rest.push(argv[i]); continue; }
    const key = argv[i].slice(2);
    const next = argv[i + 1];
    const has = next !== undefined && !next.startsWith('--');
    if (flags.includes(key)) opts[key] = true;
    else if (optional.includes(key)) opts[key] = has ? argv[++i] : true;
    else if (!values.includes(key)) throw new Stop(`unknown option --${key}`);
    else if (!has) throw new Stop(`--${key} needs a value`);
    else if (key === 'unlock') (opts.unlock ??= []).push(argv[++i]);
    else if (DESIGN.includes(key)) opts[key] = argv[++i].split(',').map((s) => s.trim()).filter(Boolean);
    else opts[key] = argv[++i];
  }
  return { opts, rest };
}
const recordFile = (dir, record) => join(dir, record === 'universe' ? 'universe.json' : `${record}.json`);
const needId = (id) => { if (!ID.test(id ?? '')) throw new Stop(`"${id ?? ''}" is not an id: lowercase letters, digits and dashes, starting with a letter`); return id; };
const template = (name) => read(join(HERE, '..', 'templates', `${name}.json`));

const commands = {
  help: () => console.log(HELP),

  init({ rest: [id], opts }) {
    const dir = resolve(process.env.UNIVERSES_DIR || 'universes', needId(id));
    if (existsSync(dir)) throw new Stop(`${dir} already exists`);
    write(join(dir, 'universe.json'), { ...template('universe'), id, name: opts.name ?? 'TODO' });
    console.log(`${dir}/universe.json: replace every TODO, then run \`check\``);
  },

  new({ rest: [name, record] }) {
    const dir = locate(name);
    const [kind, id] = (record ?? '').split('/');
    if (!KINDS.includes(kind)) throw new Stop(`<kind>/<id>, where kind is ${KINDS.join(', ')}`);
    const file = recordFile(dir, `${kind}/${needId(id)}`);
    if (existsSync(file)) throw new Stop(`${kind}/${id} already exists`);
    const r = { ...template(kind.slice(0, -1)), id };
    if (kind === 'episodes') r.number = Math.max(0, ...Object.values(load(dir).episodes).map((e) => e.number)) + 1;
    write(file, r);
    console.log(`${file}: replace every TODO, then run \`check\``);
  },

  check({ rest: [name] }) {
    const { b, errors, warnings } = check(locate(name));
    for (const w of warnings) console.log(`warning  ${w}`);
    for (const e of errors) console.log(`error    ${e}`);
    console.log(`${errors.length} error(s), ${warnings.length} warning(s) in ${b.universe.id} ${b.universe.version}. These are structural checks: whether it looks and feels right needs eyes.`);
    if (errors.length) process.exitCode = 1;
  },

  compare({ rest: [name, record, file] }) {
    const { b } = ensureSound(locate(name));
    if (!record || !file) throw new Stop('compare <universe> <record> <proposal.json>');
    const res = compare(b, record, read(file));
    console.log(JSON.stringify(res, null, 2));
    if (['reject', 'correct'].includes(res.verdict)) process.exitCode = 1;
  },

  impact({ rest: [name, record] }) {
    const b = loadValid(locate(name));
    if (!records(b)[record]) throw new Stop(`no ${record}`);
    const found = links(b).filter((l) => l.to === record);
    for (const l of found) console.log(`${l.from}: ${l.why}`);
    if (!found.length) console.log(`nothing names ${record}`);
    if (record === 'universe') console.log('Every record inherits from universe: review them all against the changed rule.');
  },

  diff({ rest: [name] }) {
    const dir = locate(name);
    const base = released(dir);
    if (!base) return console.log('not released yet: everything is still a draft');
    const b = loadValid(dir);
    const list = changes(base, b);
    for (const c of list) console.log(`${c.lock ? 'LOCKED ' : c.bump.padEnd(7)} ${line(c)}${c.lock ? `: ${c.lock}` : ''}`);
    const touched = uniq(list.filter((c) => c.kind !== 'added' || c.path).map((c) => c.record));
    for (const l of links(b).filter((l) => touched.includes(l.to) && !touched.includes(l.from))) console.log(`review  ${l.from}: ${l.why} names ${l.to}`);
    console.log(list.length ? `${list.length} change(s) since ${base.universe.version}: at least a ${heaviest(list)} version` : `nothing changed since ${base.universe.version}`);
  },

  freeze({ rest: [name, ...targets] }) {
    const dir = locate(name);
    if (!targets.length) throw new Stop('freeze what? <record> or <record>:<path>');
    const b = loadValid(dir);
    const touched = {};
    for (const t of targets) {
      const [record, path] = t.split(':');
      const r = records(b)[record];
      if (!r) throw new Stop(`no ${record}`);
      if (path && get(r, path) === undefined) throw new Stop(`${record} has no field "${path}"`);
      if (r.status !== 'approved' && r.status !== 'frozen') throw new Stop(`${record} is ${r.status}: approve it first`);
      if (!path) r.status = 'frozen';
      else if (!r.locks.includes(path)) r.locks.push(path);
      touched[record] = r;
    }
    for (const [record, r] of Object.entries(touched)) write(recordFile(dir, record), r);
    console.log(`frozen: ${targets.join(', ')}. It binds from the next release`);
  },

  release({ rest: [name], opts }) {
    const dir = locate(name);
    if (!opts.summary) throw new Stop('--summary: what changed and why');
    if (opts.bump && !['major', 'minor', 'patch'].includes(opts.bump)) throw new Stop('--bump is major, minor or patch');
    const date = opts.date ?? new Date().toISOString().slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Stop('--date is YYYY-MM-DD');
    const base = released(dir);
    const { b, errors, warnings } = check(dir);
    const list = base && !schemaErrors(SCHEMA, b).length ? changes(base, b) : [];
    const locked = list.filter((c) => c.lock);
    const asked = (opts.unlock ?? []).map((t) => ({ t, record: t.split(':')[0], path: t.split(':')[1] ?? '*' }));
    const opens = (a, c) => a.record === c.record && (c.path ? under(c.path, a.path) : a.path === '*');
    for (const a of asked) if (!locked.some((c) => opens(a, c))) throw new Stop(`--unlock ${a.t} matches no locked change`);
    const allowed = new Set(locked.filter((c) => asked.some((a) => opens(a, c))).map((c) => `${line(c)}: ${c.lock}`));
    const left = errors.filter((e) => !allowed.has(e));
    if (left.length) throw new Stop(`not released, ${left.length} error(s):\n- ${left.join('\n- ')}${locked.length > allowed.size ? '\nA locked decision changes only with --unlock <record>:<path>, on the owner\'s word.' : ''}`);
    const todo = warnings.filter((w) => w.includes(': still to write: '));
    if (todo.length) throw new Stop(`not released:\n- ${todo.join('\n- ')}`);
    if (base && !list.length) throw new Stop(`nothing changed since ${base.universe.version}`);

    const need = base ? heaviest(list) : 'first';
    const rank = ['patch', 'minor', 'major'];
    if (base && opts.bump && rank.indexOf(opts.bump) < rank.indexOf(need)) throw new Stop(`these changes need a ${need} version`);
    const bump = base ? (opts.bump ?? need) : 'first';
    const [x, y, z] = b.universe.version.split('.').map(Number);
    b.universe.version = { first: '1.0.0', major: `${x + 1}.0.0`, minor: `${x}.${y + 1}.0`, patch: `${x}.${y}.${z + 1}` }[bump];
    const unlocked = locked.map(({ record, path, from, to }) => ({ record, path, from, to }));
    b.changelog.push({
      version: b.universe.version, date, summary: opts.summary, bump, digest: digest(b),
      changes: base ? list.map((c) => `${c.record}${c.path ? `: ${c.path}` : ''} ${c.kind}`) : ['first release'],
      ...(unlocked.length && { unlocked }),
    });
    const bundle = { format: b.format, digest: digest(b), ...Object.fromEntries(['universe', ...KINDS, 'changelog'].map((k) => [k, b[k]])) };
    // Make the views before anything is written: a failure here must leave the release undone.
    const contexts = saved(dir, b).map(({ file, pkg }) => {
      try {
        return [file, extract(b, pkg.request, true)];
      } catch (e) {
        throw e instanceof Stop ? new Stop(`not released. ${file}: ${e.message}. Delete that file, or fix its request`) : e;
      }
    });
    const views = [['BIBLE.md', bible(b, true)], ...contexts];
    write(join(dir, 'universe.json'), b.universe);
    write(join(dir, 'changelog.json'), b.changelog);
    write(join(dir, 'released.json'), bundle);
    for (const [file, v] of views) write(join(dir, file), v);
    console.log(`${b.universe.id} ${b.universe.version} (${bump}): ${b.changelog.at(-1).changes.length} change(s); wrote ${views.map(([f]) => f).join(', ')}`);
  },

  extract({ rest: [name], opts }) {
    const dir = locate(name);
    const { b } = ensureSound(dir);
    const { save, ...req } = opts;
    const pkg = extract(b, req, isClean(dir, b));
    if (!save) return console.log(JSON.stringify(pkg, null, 2));
    const id = needId(save === true ? [req.for, req.episode, req.scene, ...DESIGN.flatMap((k) => (req[k] ?? []).map((x) => (x === 'all' ? `all-${k}` : x)))].filter(Boolean).join('-') : save);
    write(join(dir, 'contexts', `${id}.json`), pkg);
    for (const w of pkg.warnings) console.log(`warning  ${w}`);
    console.log(join(dir, 'contexts', `${id}.json`));
  },

  bible({ rest: [name] }) {
    const dir = locate(name);
    const { b } = ensureSound(dir);
    write(join(dir, 'BIBLE.md'), bible(b, isClean(dir, b)));
    console.log(join(dir, 'BIBLE.md'));
  },

  export({ rest: [name], opts }) {
    const dir = locate(name);
    const { b } = ensureSound(dir);
    if (!opts.out) throw new Stop('--out <file>');
    // Its locks could not follow it: they live in the release.
    if (released(dir) && !isClean(dir, b)) throw new Stop('there are unreleased changes: run `release` first');
    write(resolve(opts.out), { format: b.format, digest: digest(b), ...Object.fromEntries(['universe', ...KINDS, 'changelog'].map((k) => [k, b[k]])) });
    const files = Object.values(b.assets).filter((a) => a.file).map((a) => a.file);
    console.log(`${resolve(opts.out)}${files.length ? `. Send these files with it: ${files.join(', ')}` : ''}`);
    if (!isClean(dir, b)) console.log('warning  this universe was never released: it will be imported as a draft');
  },

  import({ rest: [file], opts }) {
    if (!file) throw new Stop('import <bundle.json>');
    const b = read(resolve(file));
    // The ids become file names, so the schema goes first.
    const bad = schemaErrors(SCHEMA, b);
    if (bad.length) throw new Stop(`not a universe bundle:\n- ${bad.slice(0, 20).join('\n- ')}`);
    if (b.digest !== digest(b) && !opts['as-draft']) throw new Stop('the bundle was changed after it was exported. Use --as-draft to take it as unreleased work');
    const dir = resolve(process.env.UNIVERSES_DIR || 'universes', b.universe.id);
    if (existsSync(dir)) throw new Stop(`${dir} already exists`);
    const { digest: _, ...bundle } = b;
    // Without a release behind it (a draft), there is nothing to protect yet.
    const isRelease = !opts['as-draft'] && b.changelog.at(-1)?.version === b.universe.version && b.changelog.at(-1).digest === digest(b);
    if (!isRelease) bundle.changelog = [];
    for (const [record, r] of Object.entries(records(bundle))) write(recordFile(dir, record), r);
    if (isRelease) {
      write(join(dir, 'changelog.json'), bundle.changelog);
      write(join(dir, 'released.json'), { format: b.format, digest: digest(b), ...bundle });
      write(join(dir, 'BIBLE.md'), bible(bundle, true));
    }
    const files = Object.values(b.assets).filter((a) => a.file).map((a) => a.file);
    console.log(`${dir}: ${isRelease ? `version ${b.universe.version}` : 'a draft, not released'}${files.length ? `. Copy these files there too: ${files.join(', ')}` : ''}`);
  },
};

try {
  const [name = 'help', ...argv] = process.argv.slice(2);
  if (!Object.hasOwn(commands, name)) throw new Stop(`unknown command "${name}"\n\n${HELP}`);
  commands[name](parse(argv));
} catch (e) {
  if (!(e instanceof Stop)) throw e;
  console.error(e.message);
  process.exitCode = 1;
}

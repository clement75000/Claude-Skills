// What a publish/<id>.json must be (references/publish-schema/), and the copy file made from it.
// publish.mjs runs it; an app can import it too.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const SCHEMAS = join(dirname(fileURLToPath(import.meta.url)), '..', 'references', 'publish-schema');
const load = (name) => JSON.parse(readFileSync(join(SCHEMAS, name), 'utf8'));
const VIDEO = load('video.schema.json');
const POSTED = load('posted.schema.json');

const typeOf = (v) => (v === null ? 'null' : Array.isArray(v) ? 'array' : typeof v);
const isType = (v, t) => (t === 'integer' ? Number.isInteger(v) : typeOf(v) === t);
const length = (s) => [...s].length;
const SAID = new Set(['$schema', '$defs', 'title', 'description', 'type', 'required', 'properties', 'additionalProperties']);

/** Each keyword the schemas use: what is wrong with a value, or nothing. */
const RULES = {
  const: (v, x) => v !== x && `must be ${JSON.stringify(x)}`,
  enum: (v, x) => !x.includes(v) && `must be one of ${x.join(', ')}`,
  pattern: (v, x) => typeof v === 'string' && !new RegExp(x, 'u').test(v) && `does not match ${x}`,
  minLength: (v, x) => typeof v === 'string' && length(v) < x && 'is empty',
  maxLength: (v, x) => typeof v === 'string' && length(v) > x && `has ${length(v)} characters, at most ${x}`,
  minimum: (v, x) => typeof v === 'number' && v < x && `must be at least ${x}`,
  exclusiveMinimum: (v, x) => typeof v === 'number' && v <= x && `must be more than ${x}`,
  minItems: (v, x) => Array.isArray(v) && v.length < x && `needs at least ${x}`,
  uniqueItems: (v, x) => x && Array.isArray(v) && new Set(v).size < v.length && 'names one twice',
};

/** Checks a value against the part of JSON Schema used here. `unknown` gets fields the schema does not have. */
function against(schema, v, root, at, faults, unknown) {
  if (schema.$ref) schema = schema.$ref.slice(2).split('/').reduce((s, k) => s[k], root);
  const say = (what) => faults.push(`${at || 'the file'} ${what}`);
  if (schema.type && ![schema.type].flat().some((t) => isType(v, t)))
    return say(`must be ${[schema.type].flat().join(' or ')}`);
  for (const [k, x] of Object.entries(schema)) {
    if (k === 'items') v.forEach?.((y, i) => against(x, y, root, `${at}[${i}]`, faults, unknown));
    else if (RULES[k]) {
      const wrong = RULES[k](v, x);
      if (wrong) say(wrong);
    } else if (!SAID.has(k)) throw new Error(`publish-json.mjs does not know the schema keyword ${k}`);
  }
  if (typeOf(v) !== 'object') return;
  const inside = (k) => (at ? `${at}.${k}` : k);
  for (const k of schema.required ?? []) if (!Object.hasOwn(v, k)) faults.push(`${inside(k)} is missing`);
  for (const [k, y] of Object.entries(v)) {
    const own = schema.properties && Object.hasOwn(schema.properties, k) ? schema.properties[k] : schema.additionalProperties;
    if (own) against(own, y, root, inside(k), faults, unknown);
    else if (schema.properties) unknown.push(inside(k));
  }
}

/** YouTube counts the commas between tags, and quotes around a tag of several words. */
export const tagCount = (tags) =>
  tags.reduce((n, t) => n + length(t) + (/\s/.test(t) ? 2 : 0), 0) + Math.max(0, tags.length - 1);

const flat = (s) => s.replace(/\s+/g, ' ').trim();
const PREFIX = { video: 'youtube', highlight: 'highlight', short: 'short' };
const PLATFORMS = { tiktok: 'TikTok', instagram: 'Instagram Reels', facebook: 'Facebook Reels' };
const LONGEST_SHORT = 180;

/** What is wrong with one video's file, and the fields nobody knows. `stem`: its name without .json. */
export function checkVideo(x, stem) {
  const faults = [];
  const unknown = [];
  against(VIDEO, x, VIDEO, '', faults, unknown);
  // The rest reads across fields, so each has to be what it should.
  if (faults.length) return { faults, unknown };
  const { id, kind, video, pictures, youtube, rights } = x;
  if (stem !== undefined && id !== stem) faults.push(`id is ${id}, but the file is ${stem}.json`);
  if (!id.startsWith(`${PREFIX[kind]}-`)) faults.push(`id must begin with ${PREFIX[kind]}-, as its kind is ${kind}`);
  if (kind === 'short' && video.width > video.height) faults.push('a short must be upright or square');
  if (kind === 'short' && video.seconds > LONGEST_SHORT) faults.push(`a short has at most ${LONGEST_SHORT} seconds`);
  if (pictures.pick === null ? pictures.all.length : !pictures.all.includes(pictures.pick))
    faults.push('pictures.pick must be one of pictures.all');
  if (tagCount(youtube.tags) > 500) faults.push(`youtube.tags has ${tagCount(youtube.tags)} characters, at most 500`);
  // These would end the text early in the copy file.
  if (/^(\s*([-*_])(\s*\2){2,}\s*|#{1,6}\s.*)$/m.test(youtube.description))
    faults.push('youtube.description has a Markdown line (--- or # …), which YouTube shows as it is');
  for (const [at, text] of [...Object.keys(PLATFORMS).map((p) => [`${p}.caption`, x[p]?.caption]), ...(x.posts ?? []).map((p, i) => [`posts[${i}].text`, p.text])])
    if (/^\s*```/m.test(text ?? '')) faults.push(`${at} has a line of \`\`\``);
  for (const p of ['youtube', ...Object.keys(PLATFORMS)])
    if (x[p] && !rights.platforms.includes(p)) faults.push(`${p} has words, but rights.platforms does not allow it`);
  for (const c of rights.credits)
    if (!c.split('\n').every((line) => flat(youtube.description).includes(flat(line))))
      faults.push(`youtube.description lacks the credit "${flat(c)}"`);
  return { faults, unknown };
}

export function checkPosted(x) {
  const faults = [];
  const unknown = [];
  against(POSTED, x, POSTED, '', faults, unknown);
  return { faults, unknown };
}

/** How a copy file made here says so. One without it was written by hand, and is never replaced. */
export const madeFrom = (id) => `Made from \`${id}.json\`: change that file, then run publish.mjs --write.`;

const time = (s) => `${Math.floor(Math.round(s) / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`;
const block = (text) => ['```text', text.replace(/^\n+|\s+$/g, ''), '```'];

/** The copy file: what the user reads and pastes. Flight-Studio and Sim-Pilot read these headings. */
export function copyFile(x) {
  const { youtube: y, video: v, pictures: p, rights } = x;
  const short = x.kind === 'short';
  const on = short ? 'YouTube Shorts ' : '';
  const others = p.all.filter((f) => f !== p.pick);
  const files = (list) => list.map((f) => `\`${f}\``).join(', ');
  const yes = (b) => (b ? 'yes' : 'no');
  const section = (name, lines) => ['', `## ${name}`, '', ...lines];
  return [
    `# ${{ video: 'YouTube', highlight: 'Highlight', short: 'Short' }[x.kind]}: ${y.title}`,
    '',
    madeFrom(x.id),
    '',
    `- Video: \`${v.file}\` (${time(v.seconds)}, ${v.width} × ${v.height})`,
    ...(v.subtitles?.length ? [`- Subtitles: ${v.subtitles.map((s) => `\`${s.file}\` (${s.language})`).join(', ')}`] : []),
    ...(p.pick ? [`- Thumbnail: \`${p.pick}\``] : []),
    ...(others.length ? [`- Other thumbnails: ${files(others)}`] : []),
    `- YouTube settings: category ${y.category}; made for kids: ${yes(y.madeForKids)}; altered or synthetic content: ${yes(y.isAiGeneratedContent)}`,
    `- May be posted on: ${rights.platforms.join(', ')}`,
    ...(x.notes?.trim() ? ['', x.notes.trim()] : []),
    // The bold line is what Sim-Pilot reads, the list what Flight-Studio reads.
    ...section(`${on}${short ? 'titles' : 'Titles'}`, [
      `**Title:** \`${y.title}\``,
      '',
      ...[...new Set([y.title, ...y.titles])].map((t, i) => `${i + 1}. ${t}`),
    ]),
    ...section(`${on}${short ? 'description' : 'Description'}`, ['---', y.description.replace(/^\n+|\s+$/g, ''), '---']),
    ...(y.tags.length ? section(`${on}${short ? 'tags' : 'Tags'}`, ['Tags:', '', ...block(y.tags.join(', '))]) : []),
    ...Object.entries(PLATFORMS).flatMap(([k, name]) => (x[k] ? section(`${name} caption`, block(x[k].caption)) : [])),
    // No heading with "title" in it: Flight-Studio would offer it as a title for YouTube.
    ...(x.posts ?? []).flatMap((q) => section(q.where, [...(q.title ? [`**Title:** \`${q.title}\``, ''] : []), ...block(q.text)])),
    '',
  ].join('\n');
}

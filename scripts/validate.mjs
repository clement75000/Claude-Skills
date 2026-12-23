#!/usr/bin/env node
// Checks the marketplace before it ships (CI runs it on every push and pull request):
//   - .claude-plugin/marketplace.json and every plugin.json parse, and name only plugins that exist;
//   - every SKILL.md has front matter with a name that matches its folder and a description
//     (≤ 1024 characters: longer is cut in the skill listing);
//   - no skill points back into a repository's .claude/skills folder or climbs out of the plugin
//     (`../../../..`): plugins are copied to a cache, so such paths break;
//   - every .mjs passes `node --check`, every .py compiles, every .json parses.
// Usage: node scripts/validate.mjs   (exit 1 on any problem; Python: $PYTHON, else python3, python, py)
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { basename, dirname, join, relative } from 'node:path';

const root = join(dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')), '..');
const problems = [];
const fail = (file, msg) => problems.push(`${relative(root, file).replaceAll('\\', '/')}: ${msg}`);

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    if (name === '.git' || name === 'node_modules' || name === '__pycache__') continue;
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p, out);
    else out.push(p);
  }
  return out;
}

// The first Python that runs: $PYTHON alone when set, else python3, python, py. Windows' Store shortcuts named
// python3 and python exist but fail, so each one is tried rather than looked up.
let found;
function python() {
  if (found === undefined) {
    found = (process.env.PYTHON ? [process.env.PYTHON] : ['python3', 'python', 'py']).find((cmd) => {
      try {
        execFileSync(cmd, ['-c', 'import sys; sys.exit(sys.version_info < (3,))'], { stdio: 'pipe' });
        return true;
      } catch {
        return false;
      }
    }) ?? null;
  }
  return found;
}

function json(file) {
  try {
    return JSON.parse(readFileSync(file, 'utf8'));
  } catch (e) {
    fail(file, `invalid JSON: ${e.message}`);
    return null;
  }
}

const NAME = /^[a-z0-9][a-z0-9-]*$/;
const marketplaceFile = join(root, '.claude-plugin', 'marketplace.json');
const marketplace = json(marketplaceFile);
if (marketplace) {
  if (!NAME.test(marketplace.name ?? '')) fail(marketplaceFile, 'name must be kebab-case');
  if (!marketplace.owner?.name) fail(marketplaceFile, 'owner.name is required');
  const listed = new Set();
  for (const p of marketplace.plugins ?? []) {
    if (!NAME.test(p.name ?? '')) fail(marketplaceFile, `plugin name "${p.name}" must be kebab-case`);
    if (listed.has(p.name)) fail(marketplaceFile, `plugin "${p.name}" listed twice`);
    listed.add(p.name);
    if (typeof p.source !== 'string' || !p.source.startsWith('./') || p.source.includes('..')) {
      fail(marketplaceFile, `plugin "${p.name}": source must be ./… inside the repo`);
      continue;
    }
    const dir = join(root, p.source);
    const manifest = join(dir, '.claude-plugin', 'plugin.json');
    if (!existsSync(manifest)) {
      fail(marketplaceFile, `plugin "${p.name}": ${p.source}/.claude-plugin/plugin.json missing`);
      continue;
    }
    const pj = json(manifest);
    if (pj && pj.name !== p.name) fail(manifest, `name "${pj.name}" ≠ marketplace entry "${p.name}"`);
    if (pj?.version) fail(manifest, 'no "version": it pins users to it until bumped');
    if (!existsSync(join(dir, 'skills'))) fail(manifest, 'plugin has no skills/ folder');
  }
  for (const d of readdirSync(join(root, 'plugins')))
    if (!listed.has(d)) fail(join(root, 'plugins', d), 'plugin folder not listed in marketplace.json');
}

const files = walk(root);
for (const file of files) {
  const rel = relative(root, file).replaceAll('\\', '/');
  if (basename(file) === 'SKILL.md') {
    const text = readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
    const fm = /^---\n([\s\S]*?)\n---\n/.exec(text);
    if (!fm) {
      fail(file, 'no YAML front matter');
      continue;
    }
    const field = (k) => new RegExp(`^${k}:\\s*(.+)$`, 'm').exec(fm[1])?.[1].trim();
    const name = field('name');
    const description = field('description');
    if (name !== basename(dirname(file))) fail(file, `name "${name}" ≠ folder "${basename(dirname(file))}"`);
    if (!description) fail(file, 'description is required');
    else if (description.length > 1024)
      fail(file, `description is ${description.length} characters (max 1024)`);
  }
  if (/\.(md|mjs|js|py|json|html)$/.test(file) && rel.startsWith('plugins/')) {
    const text = readFileSync(file, 'utf8');
    if (/\.claude[\\/]skills[\\/]/.test(text)) fail(file, 'points into a repo .claude/skills folder');
    if (/\.\.[\\/]\.\.[\\/]\.\.[\\/]\.\./.test(text) || /"\.\.", "\.\.", "\.\."/.test(text))
      fail(file, 'climbs out of the plugin (../../../..): use the current folder or ${CLAUDE_SKILL_DIR}');
  }
  try {
    if (file.endsWith('.mjs')) execFileSync(process.execPath, ['--check', file], { stdio: 'pipe' });
    if (file.endsWith('.py'))
      if (python()) execFileSync(python(), ['-c', 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())', file], { stdio: 'pipe' });
      else fail(file, process.env.PYTHON ? `PYTHON (${process.env.PYTHON}) does not run` : 'no Python found (tried python3, python, py; or set PYTHON)');
  } catch (e) {
    fail(file, String(e.stderr || e.message).trim().split('\n').slice(-3).join(' | '));
  }
  if (file.endsWith('.json') && !file.includes('.claude-plugin')) json(file);
}

if (problems.length) {
  console.error(`${problems.length} problem(s):\n- ${problems.join('\n- ')}`);
  process.exit(1);
}
console.log(`ok: ${files.length} files, ${marketplace?.plugins?.length ?? 0} plugins`);

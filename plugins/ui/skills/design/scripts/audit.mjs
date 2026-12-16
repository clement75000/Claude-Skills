#!/usr/bin/env node
/**
 * UI audit: screenshots one route at every size class and measures layout defects.
 *
 *   node <skill dir>/scripts/audit.mjs <url-or-path> [--out dir] [--base http://localhost:5173]
 *     [--code 424242] [--sizes xs,md,lg] [--theme dark|light|night] [--density comfortable|compact|cockpit]
 *
 * Run it from the repository of the app. Needs the page served (how: the repo's
 * .claude/skill-notes/design.md) and @playwright/test installed in the repo: it is resolved from
 * PLAYWRIGHT_FROM (a folder with a package.json), the current folder, or apps/* / packages/*.
 * --code <pairing code> fills an input with placeholder 000000 if the app asks to pair first.
 * Writes <out>/<size>.png and <out>/report.json (+ report.md) — default out:
 * <OS temp>/ui-audit/<slug>/<timestamp>.
 */
// `measure()` runs inside the browser page (page.evaluate), where these are defined.
/* global document, getComputedStyle, innerWidth, innerHeight */
import { createRequire } from 'node:module';
import { existsSync, mkdirSync, readdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const root = process.cwd();
/** @playwright/test from the app's own install, so the browser build matches its e2e tests. */
function loadPlaywright() {
  const dirs = [process.env.PLAYWRIGHT_FROM, root];
  for (const group of ['apps', 'packages'])
    if (existsSync(join(root, group)))
      for (const d of readdirSync(join(root, group))) dirs.push(join(root, group, d));
  for (const d of dirs.filter(Boolean)) {
    try {
      return createRequire(join(resolve(d), 'package.json'))('@playwright/test');
    } catch {
      /* next */
    }
  }
  console.error('@playwright/test not found: install it in the repo or set PLAYWRIGHT_FROM');
  process.exit(2);
}
const { chromium } = loadPlaywright();

const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback;
};
const target = args.find((a, i) => !a.startsWith('--') && !args[i - 1]?.startsWith('--'));
if (!target) {
  console.error('usage: audit.mjs <url-or-path> [--out dir] [--base url] [--sizes xs,md,...]');
  process.exit(2);
}
const base = opt('base', 'http://localhost:5173');
const url = new URL(target, base);
const code = opt('code', process.env.PAIR_CODE ?? '');

/** Size classes from docs/architecture/17-pilot-ux-redesign.md §7, plus a short landscape phone. */
const ALL_SIZES = {
  xs: { width: 360, height: 740 },
  'xs-land': { width: 800, height: 375 },
  sm: { width: 600, height: 960 },
  md: { width: 820, height: 1180 },
  lg: { width: 1180, height: 820 },
  xl: { width: 1440, height: 900 },
  xxl: { width: 2560, height: 1080 },
};
const sizes = opt('sizes', Object.keys(ALL_SIZES).join(','))
  .split(',')
  .filter((s) => s in ALL_SIZES);

const slug = url.pathname.replace(/^\/|\/$/g, '').replace(/[^\w-]+/g, '_') || 'home';
const stamp = new Date().toISOString().replace(/[:.]/g, '-');
const out = resolve(opt('out', join(tmpdir(), 'ui-audit', slug, stamp)));
mkdirSync(out, { recursive: true });

/** Runs in the page: returns measured defects and layout facts. */
function measure() {
  const main = document.querySelector('main');
  const vw = innerWidth;
  const vh = innerHeight;
  const describe = (el) => {
    const name = el.getAttribute('aria-label') || el.textContent?.trim().slice(0, 30) || '';
    const cls = typeof el.className === 'string' ? el.className.split(' ')[0] : '';
    return `${el.tagName.toLowerCase()}${cls ? '.' + cls : ''}${name ? ` "${name}"` : ''}`;
  };
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return (
      r.width > 0 &&
      r.height > 0 &&
      s.visibility !== 'hidden' &&
      s.display !== 'none' &&
      Number(s.opacity) > 0
    );
  };
  const inScroller = (el) => {
    for (let p = el.parentElement; p && p !== main; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (/(auto|scroll)/.test(s.overflowX) && p.scrollWidth > p.clientWidth) return true;
    }
    return false;
  };
  const scope = main ?? document.body;
  const mr = scope.getBoundingClientRect();
  const all = [...scope.querySelectorAll('*')].filter(visible);

  // Horizontal overflow outside a deliberate sideways scroller.
  const overflow = all
    .filter((el) => el.getBoundingClientRect().right > mr.right + 1 && !inScroller(el))
    .slice(0, 15)
    .map(describe);

  // Touch targets below the 44 px floor (§6.4).
  const interactive = all.filter((el) =>
    el.matches(
      'button, a[href], input, select, textarea, [role=button], [role=tab], [role=switch], [role=slider], [tabindex]:not([tabindex="-1"])',
    ),
  );
  const smallTargets = interactive
    .map((el) => ({ el, r: el.getBoundingClientRect() }))
    .filter(({ el, r }) => (r.width < 44 || r.height < 44) && !el.closest('p, li > a'))
    .slice(0, 25)
    .map(({ el, r }) => `${describe(el)} ${Math.round(r.width)}×${Math.round(r.height)}`);

  // Text under 13 px anywhere; under 16 px is flagged separately for review (in-flight readability).
  const textEls = all.filter((el) =>
    [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()),
  );
  const sizeOf = (el) => parseFloat(getComputedStyle(el).fontSize);
  const tinyText = textEls
    .filter((el) => sizeOf(el) < 13)
    .slice(0, 20)
    .map((el) => `${describe(el)} ${sizeOf(el)}px`);
  const fontSizes = {};
  for (const el of textEls) fontSizes[sizeOf(el)] = (fontSizes[sizeOf(el)] ?? 0) + 1;

  // Clipped text (ellipsis or overflow hidden cutting content).
  const clipped = textEls
    .filter(
      (el) => el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX !== 'visible',
    )
    .slice(0, 15)
    .map(describe);

  // Vertical scroll: main must not scroll (§7); report scroll regions instead.
  const mainScrolls = main
    ? main.scrollHeight > main.clientHeight + 1
    : document.documentElement.scrollHeight > vh + 1;
  const scrollRegions = all
    .filter(
      (el) =>
        /(auto|scroll)/.test(getComputedStyle(el).overflowY) &&
        el.scrollHeight > el.clientHeight + 1,
    )
    .slice(0, 10)
    .map((el) => `${describe(el)} content ${el.scrollHeight}px in ${el.clientHeight}px`);

  // Coverage: share of main's area painted by leaf content (rough wasted-space signal).
  const step = 24;
  let filled = 0;
  let total = 0;
  for (let x = mr.left + step / 2; x < Math.min(mr.right, vw); x += step) {
    for (let y = mr.top + step / 2; y < Math.min(mr.bottom, vh); y += step) {
      total++;
      const hit = document.elementFromPoint(x, y);
      if (
        hit &&
        hit !== main &&
        hit !== document.body &&
        !(hit.children.length > 3 && !hit.textContent?.trim())
      ) {
        const r = hit.getBoundingClientRect();
        if (
          r.width * r.height < mr.width * mr.height * 0.6 ||
          hit.matches('canvas, svg, img, video')
        )
          filled++;
      }
    }
  }

  // Alignment: left edges of the page's cards/panels/sections, clustered — many distinct edges = ragged layout.
  const blocks = all.filter((el) => {
    const r = el.getBoundingClientRect();
    return (
      r.width > 120 &&
      r.height > 48 &&
      el.parentElement &&
      getComputedStyle(el.parentElement).display.match(/grid|flex/)
    );
  });
  const edges = [...new Set(blocks.map((el) => Math.round(el.getBoundingClientRect().left)))].sort(
    (a, b) => a - b,
  );
  const nearMisses = edges.filter((e, i) => i > 0 && e - edges[i - 1] > 0 && e - edges[i - 1] < 6);
  const gaps = {};
  for (const el of blocks) {
    const s = getComputedStyle(el.parentElement);
    for (const g of [s.rowGap, s.columnGap]) if (g && g !== 'normal') gaps[g] = (gaps[g] ?? 0) + 1;
  }
  const offGrid = Object.keys(gaps).filter((g) => parseFloat(g) % 4 !== 0);

  // The window itself must never scroll: content escaping every scroll region (e.g. absolutely
  // positioned labels with no positioned ancestor) stretches the document.
  const docOverflow = document.documentElement.scrollHeight - vh;
  const escaping = all
    .filter(
      (el) =>
        el.getBoundingClientRect().bottom > vh + 1 && getComputedStyle(el).position === 'absolute',
    )
    .slice(0, 5)
    .map(describe);

  return {
    viewport: `${vw}×${vh}`,
    document: { overflow: Math.max(0, docOverflow), escaping },
    main: { width: Math.round(mr.width), height: Math.round(mr.height), scrolls: mainScrolls },
    coverage: total ? Math.round((filled / total) * 100) : 0,
    overflow,
    smallTargets,
    tinyText,
    clipped,
    scrollRegions,
    fontSizes,
    gaps,
    offGridGaps: offGrid,
    leftEdges: edges.length,
    edgeNearMisses: nearMisses,
    interactiveCount: interactive.length,
  };
}

const browser = await chromium.launch({
  args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'],
});
const context = await browser.newContext({ viewport: ALL_SIZES.lg, hasTouch: true }); // touch first
const page = await context.newPage();

// Apps that pair first (Remote Cockpit): pair once through the UI with --code; the token persists
// in localStorage for this context.
await page.goto(base);
const pairing = page.getByPlaceholder('000000');
if (code && (await pairing.isVisible({ timeout: 5000 }).catch(() => false))) {
  await pairing.fill(code);
  await page.getByRole('button', { name: 'Pair device' }).click();
  await page.waitForLoadState('networkidle').catch(() => undefined);
}

const report = { url: url.href, at: new Date().toISOString(), sizes: {} };
for (const size of sizes) {
  await page.setViewportSize(ALL_SIZES[size]);
  await page.goto(url.href);
  const theme = opt('theme');
  const density = opt('density');
  if (theme || density) {
    await page.evaluate(
      ([t, d]) => {
        if (t) document.documentElement.dataset.theme = t;
        if (d) document.documentElement.dataset.density = d;
      },
      [theme, density],
    );
  }
  await page.waitForLoadState('networkidle').catch(() => undefined);
  await page.waitForTimeout(1200); // telemetry snapshot + map tiles settle
  await page.screenshot({ path: join(out, `${size}.png`) });
  report.sizes[size] = await page.evaluate(measure);
  const r = report.sizes[size];
  console.log(
    `${size.padEnd(8)} ${r.viewport}  coverage ${r.coverage}%  overflow ${r.overflow.length}  small ${r.smallTargets.length}  tiny ${r.tinyText.length}  window-scroll ${r.document.overflow}px`,
  );
}
await browser.close();

writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 2));
const md = [`# Page audit — ${url.pathname}`, '', `${report.at}`, ''];
for (const [size, r] of Object.entries(report.sizes)) {
  md.push(`## ${size} (${r.viewport}) — ![${size}](${size}.png)`, '');
  md.push(
    `- main ${r.main.width}×${r.main.height}, scrolls: **${r.main.scrolls}**, content coverage ≈ ${r.coverage}%`,
  );
  if (r.document.overflow > 0) {
    md.push(
      `- **WINDOW SCROLLS** by ${r.document.overflow}px (content escapes every scroll region): ${r.document.escaping.join(', ') || 'see positioned elements'}`,
    );
  }
  md.push(
    `- distinct block left edges: ${r.leftEdges}${r.edgeNearMisses.length ? `, near-misses (<6 px): ${r.edgeNearMisses.join(', ')}` : ''}`,
  );
  md.push(
    `- gaps in use: ${Object.keys(r.gaps).join(', ') || '—'}${r.offGridGaps.length ? ` (off 4 px grid: ${r.offGridGaps.join(', ')})` : ''}`,
  );
  md.push(
    `- font sizes (px: count): ${Object.entries(r.fontSizes)
      .map(([k, v]) => `${k}:${v}`)
      .join(' ')}`,
  );
  for (const [label, list] of [
    ['Horizontal overflow', r.overflow],
    ['Targets < 44 px', r.smallTargets],
    ['Text < 13 px', r.tinyText],
    ['Clipped text', r.clipped],
    ['Scroll regions', r.scrollRegions],
  ]) {
    if (list.length) md.push(`- ${label}:`, ...list.map((l) => `  - ${l}`));
  }
  md.push('');
}
writeFileSync(join(out, 'report.md'), md.join('\n'));
console.log(`\nreport: ${join(out, 'report.md')}`);

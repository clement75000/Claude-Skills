---
name: design
description: Senior UX architect and frontend lead for one page, screen, panel or component of a web app, in two modes. Review produces a scored, prioritized report: critical issues, quick wins, detailed refactoring, a benchmark against GitHub, Linear, Vercel and Fluent UI, implementation notes and a scorecard. Redesign measures the page at every screen size (overflow, wasted space, alignment, type and target sizes, touch use, fitting the viewport without scrolling), critiques it, rewrites its components, and verifies the result before and after. It knows cockpit and second-screen use (Remote Cockpit, Shot Director's Coherent GT panel) and adapts to the repo through CLAUDE.md and the optional `.claude/skill-notes/design.md`. Use when the user asks to review, audit, critique, modernize, redesign, polish, clean up or fix the UI/UX or layout of a page, route, panel, dashboard or component, mentions wasted space, misalignment or things too big or small, or gives a page URL to design.
argument-hint: '[review | redesign] <page url, route, component path or screenshot> [focus notes]'
---

# Design: evidence → critique → (refactor → verify)

`$ARGUMENTS`: an optional mode, then the target, then the user's focus ("too much empty space on
tablet", "make it work one-handed").

- **review**: a written report only. Don't change code unless the user asks for fixes. This is the
  default when they ask to review, audit, critique or assess.
- **redesign**: measure, critique, refactor, verify. This is the default when they ask to redesign,
  polish, clean up, tidy, or fix the layout or the look.
- No target → ask which page, or pick the main entry screen and say so.

`D` = this skill's folder, `${CLAUDE_SKILL_DIR}`. Write it out in full in commands, and run them
from the repo root.

## 1. Learn the project's rules

1. Read `CLAUDE.md`, and **`.claude/skill-notes/design.md`** if the repo has one. The notes say
   where the design source of truth is (a UX doc, design tokens, theme files), how routes map to
   code, how to serve the page without disturbing the user's own servers, the audit flags, the
   project's extra checklist, its styling rules and its verify commands. **Where the notes and this
   skill differ, the notes win.**
2. Note the constraints: the rendering engine (Coherent GT in MSFS has no CSS `gap`, so use
   margins), browser targets, the minimum target size, the colour rules, component size limits.
   A recommendation that breaks a project rule is wrong, however "modern" it is.
3. Read the page's code: every component it renders, its styles, its state handling (loading, empty,
   error, stale), keyboard handling and ARIA, and the shell around it, so you know what space is
   really the page's.
4. Name the page's **dominant element** and its job: what the user needs from it, when, at a glance
   or while working it.

## 2. Measure: look at it rendered

Never start a server on the user's own ports; a leftover server can hijack their session. Reuse a
server only if the user started it. Otherwise start your own on isolated ports (the notes give the
commands) in the background, note the PIDs, and **stop them when you are done**. On Windows the
pnpm/cmd tree outlives the shell that started it.

```sh
node $D/scripts/audit.mjs <route or url> --base http://localhost:<port> [--sizes xs,xs-land,sm,md,lg,xl,xxl] [--theme <t>] [--density <d>] [--code <pairing code>] [--out <dir>]
```

In Git Bash, prefix it with `MSYS_NO_PATHCONV=1`, or a route like `/flight/fcu` is rewritten into a
Windows path. The audit loads `@playwright/test` from the repo (`PLAYWRIGHT_FROM=<package dir>` to
choose which). It screenshots the page in a touch context at each size class: xs 360×740, xs-land
800×375, sm 600×960, md 820×1180, lg 1180×820, xl 1440×900, xxl 2560×1080. `--theme` and `--density`
set `data-theme` and `data-density` on `<html>`. `--code` pairs first, for apps that ask for a
pairing code. It writes `report.md` and `report.json`, in the OS temp folder unless you pass
`--out`. They cover:

- horizontal overflow, targets under 44 px, text under 13 px, clipped text;
- whether the **window** scrolls (content escaping every scroll region, usually `position: absolute`
  elements with no positioned ancestor; this must always be 0), and whether `main` scrolls;
- scroll regions, the font-size and gap inventory, off-grid gaps;
- distinct left edges and near-miss alignments, and rough content coverage.

**Look at every screenshot** with Read. The numbers are hints; the pictures are the evidence. Check
empty, loading, error and populated states, light and dark themes when colour is in scope, and the
densest density mode if the app has one. When the page can't be served (for example a panel only
the simulator renders), use the project's preview or test script for screenshots (the notes say
which). If nothing renders, say the review is code-only. Measure instead of guessing: contrast
ratios from the real colour values, target sizes from the CSS, tab order from the DOM order.

**Use data shaped like the user's.** Test fixtures are tidier than real files: a page can look complete
with them while a real file's content lands in the wrong place, or nowhere. If the user has real data on
this machine, read it (never write to it), and compare what it holds with what the page shows. Content
that was expected and is missing must be said on the page, not left out silently.

Note each page's full height at the desktop and phone sizes before you change it. That number says
which pages are too long, and it is the "before" of the report.

## 3. Critique

Ground every finding in evidence: a `file:line`, a screenshot observation or a measured value, with
the size class. No generic advice that would apply to any app.

**Design system and hierarchy**

- Consistency of spacing, typography, colour, components, buttons and icons. Use the project's
  tokens (a 4 px grid: 4/8/12/16/24/32/48), no more than ~4 font sizes on a page, one card style per
  page, and the same size for elements with the same role.
- One glance, one meaning: the dominant element is the biggest, highest-contrast thing, and the rest
  is quieter. Primary vs secondary actions, competing CTAs, cognitive overload.
- Colour carries meaning only, and never alone (a glyph or word too). Status colours are not
  decoration.

**Layout and space**

- Wasted space: empty columns, cards stretched with nothing in them, max-width columns leaving half
  a large screen blank, oversized padding on small screens. Use the space (more columns, side-by-side
  panels, a secondary pane on wide screens), or centre deliberately and say why.
- Cramped space: overflow, clipped text, controls squeezed below their target size, chips wrapping
  onto two rows.
- Alignment: shared edges and baselines across cards. Near-miss edges (< 6 px apart) are bugs.
  Equal-height cards in a row; labels and values on one grid.
- Short landscape (under 500 px tall): readouts shrink, panels go beside rather than below. Use
  container queries for components and media queries only for the shell.

**Fit without vertical scrolling (the goal at every size class, when possible)**

The whole page should fit its viewport with no vertical scroll, so the user sees everything at a
glance. For each size class, state "fits", "fits after …", or "scrolls: <region>, because …", with
the pixels to win back. Win height in this order, and stop as soon as it fits:

1. Remove waste: padding, redundant headings, duplicate readouts, empty rows, help text that can
   become `aria-describedby`.
2. Use the width: columns, a denser grid (`auto-fit, minmax(…)`), label and value side by side.
3. Tighten within the rules: one spacing step down, the next smaller size for secondary values.
   Never go below the readability floors or the target size for a control's role.
4. Progressive disclosure: accordions, tabs (see below), a details sheet. Keep primary content visible.
5. Move a large secondary feature to its own page. Ask the user first.

Scrolling is acceptable for inherently long lists (logs, flight plans, checklists, tables), and then
in **one** clearly bounded region. Controls and the dominant element never scroll.

**Tabs instead of a long page**

- Use tabs when a page is long because it holds **separate subjects** (settings, a report's parts).
  Don't when things must be seen together (an editor and its preview, anything live), and not on a page that
  already fits. A row of links to anchors on a long page is a sign that it wants tabs.
- Keep what the user works towards (the preview, the list of what to do) in sight beside the tabs.
- A closed tab must not hide that something on it needs the user: mark it with a glyph, and say why in
  text for screen readers.
- The open tab is in the address, so reload, back and links work. Find every old link and `#anchor` to the
  page, in the server's messages too, and make each open the right tab.
- What was typed stays when the tab changes, and the save bar shows on every tab. The browser can't show its
  message on an invalid field in a closed tab: open that tab first, then report it.
- Real semantics: `tablist`, `tab`, `tabpanel`, `aria-selected`, arrow keys, Home and End. One shared
  component, not a copy per page. Buttons that filter or set a mode are not tabs: they keep `aria-pressed`.
- A panel with `display: flex` or `grid` ignores the `hidden` attribute unless a rule for `[hidden]` wins.

**Touch first (every size class, desktop included)**

- Assume a finger, not a mouse. Nothing should be revealed, explained or clickable only on
  `:hover`. Use `@media (hover: hover)` only to add polish.
- The whole visible key is the hit area. Keep 8 px between targets (12 px between critical ones),
  and never put a destructive key next to a routine one.
- No precision gestures (tiny sliders, drag handles, double-tap, a small close ×). Prefer steppers,
  segmented keys and big toggles. Guard irreversible actions.
- Instant pressed state, and pending or confirmed state next to the finger. Nothing important
  hidden under the hand.
- Set `touch-action` on maps and steppers, `user-select: none` on keys, and `inputMode` on inputs.
  Make sure the on-screen keyboard doesn't cover the field being edited.

**Files that leave the page (downloads, dragging to another site)**

- Offer every file that is shown, not only the chosen one, and on every device: "Show in folder" means
  nothing on a phone. The server should send `Content-Disposition: attachment`, or a browser may play a video
  instead of saving it.
- To drag a picture to another site, use a plain `<img>` whose `src` is the original file: Chrome and Edge hand
  it over as a file. A file added by script in `dragstart` may arrive as a name only, and Firefox gives a link.
  Check that nothing invisible (a radio, an overlay) lies on top of the picture and takes the mouse.
- Dragging is an extra. Show its hint only under `@media (hover: hover)`, and keep a key that does the same.

**Accessibility (WCAG 2.2 AA; cite the criterion)**

Keyboard order follows the visual order. Focus is visible (2.4.7, 2.4.11). Contrast: text 4.5:1
(1.4.3), UI 3:1 (1.4.11). Target size (2.5.8, or the project's stricter rule). Landmarks and
semantic structure, accessible names, status messages (4.1.3), no information by colour alone.

**States and feedback**

Empty states with instructive copy and a CTA (propose the copy). Loading: skeletons, optimistic
updates. Success, failure, save and connection state: toasts, badges, inline validation. Real-time
data shows its freshness (connected, stale, lost), and degraded states are explicit, never silent.

**Cockpit and second-screen use (flight-sim pages: Remote Cockpit, Shot Director, MSFS panels)**

- The most frequent in-flight actions are one interaction away; no hunting through menus while
  flying.
- State readable at a glance from arm's length, in a dark room, often one-handed: dark theme first,
  no white flashes. In-flight values are at least 16 px, with labels above values and units visible.
- Spatial stability: controls don't move with phase or data, and values don't reflow when digits
  change (tabular figures, fixed-width readouts).
- Primary actions where the hands are: the bottom third and the edges on handheld sizes.
- Flight-affecting or destructive actions are hard to trigger by accident (confirmation, undo,
  hold-to-confirm).
- Embedded renderers (Coherent GT): respect their CSS/JS limits and small viewport.

**Power-user features**: a command palette, shortcuts, contextual menus and bulk actions, but only
where they fit the page's real workflows.

## 4a. Review: the report

Always produce these sections, in this order, issues ordered by impact on the user, most severe
first. Each item says what, where, why, and the fix.

```
# Executive Summary
2-5 sentences: overall state, the biggest problem, the biggest opportunity.

# Critical Issues
Numbered, by importance. Each: issue, evidence, user impact, fix.

# Quick Wins
Changes that take minutes to an hour each. Each with the exact change.

# Recommended Refactoring
Grouped by category (layout, hierarchy, disclosure, a11y, states, feedback, density,
touch, power-user), per size class where it matters, with before/after descriptions or
small ASCII layout sketches.

# Modern SaaS Benchmark Comparison
Table: aspect | this page | GitHub | Linear | Vercel | Fluent UI apps — and what
specifically to borrow from each (pattern names, not vague praise).

# Developer Implementation Notes
Concrete guidance in the project's own stack: tokens to add, components to extract,
CSS to change, ARIA attributes, state handling, tests to add. Respect the project rules.

# UX Scorecard
| Category | Score /10 | Justification (one line) |
Visual Design, UX, Accessibility, Consistency, Information Density,
Mobile/Touch Support, Overall Modernity.
```

Scoring guide: 9–10 best-in-class, 7–8 solid with minor gaps, 5–6 usable with clear problems, 3–4
significant problems, 1–2 broken. Justify every score, and don't inflate. Then offer to implement
the quick wins, or to run the redesign.

## 4b. Redesign: findings → refactor → verify

1. **Findings first.** Present a short ranked list (worst first), with the proposed layout per size
   class; a small ASCII sketch per class is best. If the redesign changes what is on the page or
   moves features between pages, ask before implementing. Pure layout, spacing and sizing fixes can
   go ahead.
2. **Refactor** within the project's rules (CLAUDE.md and the notes):
   - Keep component size limits, pure layout logic out of the view, and feature boundaries.
   - Style only with the project's tokens, with no colour literals outside the theme. A new reusable
     layout primitive goes in the shared UI package, not copied between features.
   - Grids use `minmax(0, 1fr)`. Use `container-type: inline-size` with `@container`, `100dvh` for
     the shell, and `env(safe-area-inset-*)` at screen edges, all where the engine supports them.
   - Keep accessibility: keyboard order, names, and contrast in every theme.
   - Don't change behaviour, commands or data flow while redesigning. If a change is needed, call
     it out.
3. **Verify.** Re-run the audit on the same route and compare it with the first report. Overflow,
   small targets, tiny text and window scrolling must be zero (or justified). Coverage and the edge
   count should improve. Scroll regions remain only where the findings justified them. Look at the
   new screenshots side by side with the old ones. Then run the notes' checks (lint, typecheck, the
   page's tests and e2e specs), and update tests that assert on structure.
   - A key or picture added to a row can break it at one width only: look at that row at every size.
   - After merging other work on the same page, look at the screenshots again. Two changes that each fit
     may not fit together, and a rule merged into the middle of a selector list (`a, summary { … }`) quietly
     restyles something else. Read the merged CSS, and check computed styles when in doubt.
   - Playwright can't drag to another window, and emulated phones are not phones. Say what was not proven, and
     give the user the exact steps to try by hand.
4. **Report**: what changed per size class, page heights before and after, the pages you left alone
   and why, the absolute paths of the before and after screenshots, and the remaining issues you
   chose not to fix and why. Don't commit unless asked.

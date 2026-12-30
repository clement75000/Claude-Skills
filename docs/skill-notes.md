# Repository notes for the skills

The skills here are generic. A repository tells them what they can't guess in
`.claude/skill-notes/<skill>.md`, committed with the code. The skill reads the file at the start; where
the notes and the skill differ, **the notes win**. Keep each file short: only what is specific to the
repository and not already in its `CLAUDE.md` (the skills read that too).

## `issue.md` (read by `issues:issue` and `issues:issue-reviewer`)

Headings, all optional:

- **Branches**: the base branch for fix PRs and, with an integration branch, the release branch
  (`dev` → `main`). Without this section the skill uses `dev` if it exists, else the default branch.
- **Untrusted data**: special data in issues (share codes, report zips) and the only safe way to
  open it.
- **Triage**: extra kinds and labels, where "small" ends, the always-valid won't-fix reasons, what to
  ask a reporter, what a large-feature design comment covers, who reads the comments.
- **Code map**: the data path from what the user sees to where the data comes from; where the
  intended behaviour is documented.
- **Tests and fix rules**: where tests go, how to reproduce without the real environment, rules a
  fix must follow beyond CLAUDE.md.
- **Verify**: the exact commands, in order, and when each applies.
- **Not verifiable here**: what only a device, simulator or live service can show, and how the user
  re-tests it.
- **Review**: extra checks for the reviewer (correctness traps, project rules, severity specifics,
  extra read-only commands it may run).
- **Commits and PR**: commit scopes, the PR template.

## `design.md` (read by `ui:design`)

The design source of truth (UX doc, tokens, theme), how routes map to code, how to serve a page on
isolated ports (and the audit's `--base`, `--code`, `--theme`, `--density`), the project's extra
checklist (domain rules, colour semantics, components), styling rules, and the verify commands.

## `verify.md` (read by `ui:verify`)

Where a throwaway spec goes, the fixtures (pairing, mock data), the command that runs it on isolated
ports, the viewport projects, the routes, and the gotchas.

## `art-director.md` (read by `media:art-director`)

Where the style guides are, how to get pictures of a video, what may never be shown, and where the
project keeps its lessons.

## `motion-video-design.md` (read by `motion:motion-video-design`)

The motion tokens (durations, curves, staggers) and where they live, the animation library or renderer,
the frame rate and formats of the videos, brand rules for motion, what the target renderer can't do, and
the command that renders or previews a change.

## `screenwriting-storytelling.md` (read by `story:screenwriting-storytelling`)

The audience, the voice and tone, the formats and lengths the project makes, recurring characters and
rules of the world, names and facts that must not change, subjects to avoid, and where scripts are kept.

## `universe-architect.md` (read by `universe:universe-architect`)

Where the universes are if not in `universes/` (`UNIVERSES_DIR`), the image, video and sound tools the project
uses and their limits, who approves canon, and universes that must not be changed. The canon itself goes in the
universe's records, not here.

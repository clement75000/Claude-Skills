# CLAUDE.md

A Claude Code plugin marketplace: the skills shared by clement75000's repositories. Start with
`README.md`. The convention for per-repository notes is `docs/skill-notes.md`.

## Layout

- `.claude-plugin/marketplace.json`: the marketplace (`claude-skills`) and its plugins.
- `plugins/<plugin>/.claude-plugin/plugin.json` and `plugins/<plugin>/skills/<skill>/SKILL.md`, with
  the skill's scripts, references and templates beside it.
- `scripts/validate.mjs`: the checks CI runs.

## Rules

- **Plugins run from a cache copy.** In a SKILL.md, the skill's own files are
  `${CLAUDE_SKILL_DIR}/…` or `${CLAUDE_PLUGIN_ROOT}/…`; these are substituted in the skill text only,
  not in the shell. Scripts take the repository the user is in from the current folder (or an env
  override), never from `../../..` relative to the script.
- **Skills are generic.** What only one repository knows goes in that repository's
  `.claude/skill-notes/<skill>.md`, not here. The exceptions are the `media` products (their brand
  kits live in `plugins/media/skills/studio/products/`) and `sim-session`, which is Remote Cockpit's.
- **No `version`** in plugin.json: users follow the latest commit of `main`.
- A description says what the skill does and when to use it, in ≤ 1024 characters.
- `node scripts/validate.mjs` must pass. Also run `npx @anthropic-ai/claude-code plugin validate .`
  after changing a manifest.
- `publish/1`, what the apps hand over to post, is `plugins/media/skills/studio/references/publish-schema/`. It is the
  standard for Flight-Studio, Sim-Pilot and Shorts-Studio: a breaking change is a new version. After changing it, run
  `node --test plugins/media/skills/studio/scripts/publish.test.mjs`.
- Never commit secrets, tokens, email addresses or local paths. Dependencies of scripts must be
  GPL-3.0-compatible.
- **Commits and branches**: Conventional Commits with a scope (`feat(issues): …`,
  `fix(media): …`). Branch from `origin/main`; PRs go to `main` (it is protected: no direct push).

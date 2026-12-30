# Claude Skills

Claude Code skills shared by [clement75000](https://github.com/clement75000)'s repositories
(Shot Director, Remote Cockpit, Repo-monitor, Shorts Studio…), published as a Claude Code **plugin marketplace**.
Each repository enables the plugins it needs, and every Claude Code session in it gets the same,
up-to-date skills, without copies in each repository.

| Plugin   | Skill                               | What it does                                                                                                                                                                                                                                                                                                                                                                                 |
| -------- | ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `issues` | `/issues:issue`                     | Processes GitHub issues end to end in any repository: triage, labels, root cause, failing test, fix, verification, independent review loop, pull request.                                                                                                                                                                                                                                    |
| `issues` | `/issues:issue-reviewer`            | The independent, read-only checker of a fix. `issue` runs it in a separate agent; it can also review a branch on its own.                                                                                                                                                                                                                                                                    |
| `media`  | `/media:studio`                     | Promotional media for MSFS add-ons: concept, storyboard, filming with Shot Director takes, narration, teasers and flight cuts, thumbnails, cards, covers, publish copy (music via `music`).                                                                                                                                                                                                  |
| `media`  | `/media:music`                      | Original licence-free music, natural by default (modelled piano, strings, harp, guitars, winds in a hall; electronic styles on request): samples first, a full track fitted to the cut only from the one the user picks; or Creative Commons tracks from free APIs: Openverse, Internet Archive, Wikimedia Commons, Jamendo (or one the user downloads) fitted to the cut with their credit. |
| `media`  | `/media:sim-session`                | Records the pilot flying MSFS with the Remote Cockpit app (game, sound, app window, inputs, best camera takes) as raw footage for `studio`.                                                                                                                                                                                                                                                  |
| `media`  | `/media:art-director`               | Art direction for a short video series: writes its style guide, then scores pictures of a video before the full render and gives fixes that can be carried out. Shorts Studio uses it in its preview step.                                                                                                                                                                                   |
| `ui`     | `/ui:design`                        | Reviews a page (scored report) or redesigns it at every screen size (audit, critique, refactor, verify). Knows cockpit and second-screen use.                                                                                                                                                                                                                                                |
| `ui`     | `/ui:verify`                        | Checks a UI change in a real browser on isolated servers, with screenshots.                                                                                                                                                                                                                                                                                                                  |
| `motion` | `/motion:motion-video-design`       | Directs motion in any project and any tool: animation, timing and easing, choreography, camera and shots, editing and transitions, interface motion, sync to music. Gives specs, storyboards, shot lists, critiques or code.                                                                                                                                                                 |
| `story`  | `/story:screenwriting-storytelling` | Writes and fixes stories in any audiovisual format: premise, structure, characters, scenes, dialogue, cinematic videos, shorts and trailers. Gives loglines, treatments, scene breakdowns, screenplays, AV scripts, script coverage and rewrites. Hands movement and timing to `motion`.                                                                                                     |
| `universe` | `/universe:universe-architect`      | Invents original universes for video series and keeps them consistent: identity, visual language, characters, places, motion, sound and story rules as versioned data in the repository, a generated Universe Bible, checks, and context packages for writing, motion, image, video and sound tools.                                                                                       |

Claude also loads a skill on its own when a request matches its description.

## Use it in a repository

Add to the repository's `.claude/settings.json` (committed, so everyone working on it gets it):

```json
{
  "extraKnownMarketplaces": {
    "claude-skills": {
      "source": { "source": "github", "repo": "clement75000/Claude-Skills" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "issues@claude-skills": true,
    "ui@claude-skills": true
  }
}
```

Claude Code offers to install the marketplace and the plugins when the folder is trusted. By hand:
`/plugin marketplace add clement75000/Claude-Skills`, then `/plugin install issues@claude-skills`.
`/plugin marketplace update claude-skills` fetches the latest skills.

## Repository notes

The skills are generic; what they can't guess about a repository lives in that repository, in
`.claude/skill-notes/<skill>.md`: branches, issue kinds and labels, the code map, test layout and
verify commands for `issue`; the design source of truth and how to serve a page for `design`; the
throwaway-spec recipe for `verify`; the motion tokens and how to preview for `motion-video-design`;
the audience, voice and facts for `screenwriting-storytelling`; the folder, tools and approver for
`universe-architect`.
The notes win over the skill where they differ. The format is in
[docs/skill-notes.md](docs/skill-notes.md).

The `media` skills keep each product's brand kit and rules in
`plugins/media/skills/studio/products/<product>/`, picked from the repository the skill runs in.

## Working on the skills

- One folder per plugin in `plugins/`, listed in `.claude-plugin/marketplace.json`; one folder per
  skill in its `skills/`, with a `SKILL.md`.
- Plugins run from a cache copy, not from this checkout. A skill names its own files as
  `${CLAUDE_SKILL_DIR}/…` (or `${CLAUDE_PLUGIN_ROOT}/…`), and its scripts work on the current
  folder (the repository the user is in), never on paths relative to the script.
- Try changes locally before pushing: `claude --plugin-dir plugins/<plugin>` in the repository you
  test in, or `/plugin marketplace add <path to this checkout>`.
- `node scripts/validate.mjs` runs the checks CI runs.

## Licence

[GPL-3.0](LICENSE). The scripts came from Shot Director and Remote Cockpit, both GPL-3.0.

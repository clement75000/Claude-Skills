---
name: sim-pilot
description: Invents a new flight in Microsoft Flight Simulator, flies it by itself with real physics, films it and hands over a YouTube video and Shorts. Every scenario is a story for the viewer (a question, a turn, a payoff) set in a spectacular place, and must differ from the ones already filmed. It sets the scene off camera (aircraft, place, time, weather), then taxis, takes off, flies a route, approaches, lands and parks while Shot Director takes and a cockpit view with natural head movement are filmed, only when the aircraft is steady. The cut, thumbnails and copy come from the studio skill, the score from the music skill. It keeps every solved problem as a lesson for the next run. Use when the user asks to fly, pilot or take the controls, for a cinematic flight, a new scenario or "another one", or for flight footage they don't want to fly themselves.
argument-hint: '[new | another | scenario.json | fly | film | lessons] [place, aircraft or idea]'
---

# Sim pilot: invent it, fly it, film it

`P` = this skill's folder, `${CLAUDE_SKILL_DIR}`. Write it out in full in commands. Run every
command from the repository the user is in: output goes to its `out/media/<date>-<slug>/`.
Run Python as `python -B -I`.

## Before anything

1. Read [references/lessons.md](references/lessons.md), and `.claude/skill-notes/sim-pilot.md` in
   the user's repository if it exists. They hold every problem already solved.
2. The simulator must run with Shot Director installed, and nobody on the controls. Dev Mode is only
   needed to start from the main menu. `sim.py` prints the state.

## Hard rules

- **A story for the viewer, first.** No story, no flight: [references/scenarios.md](references/scenarios.md).
- **Real physics on film.** Repositioning, freezing, time and weather changes happen off camera.
- **Film steady flight.** Use cues and `"stable": true`. Setup and wobbles are cut, unless they
  serve the story.
- **Learn.** When a problem is solved, fix the script, then write the lesson, before going on.
- **Safety.** Never wrap `pilot.py` in a short timeout: a killed pilot leaves the aircraft flying.
  Stop it with a file named `STOP` in its `--out` folder. Check that terrain clearance passes.
- Never close the simulator, never upload or post anything, never encode while filming.
- Run unattended. Stop only for the **music pick**, then for the user's review of the finals.
- Say what is true: name only what was flown, credit livery authors, and ask when one is unknown.
  Every description (long form and Shorts) says the aircraft was flown by an automated pilot
  script, not by hand, and any scripted formation aircraft too.

## A run

| Step | Command |
| --- | --- |
| 1. What exists, what was done | `scenario.py inventory [words]`, `scenario.py history` |
| 2. Invent `scenario.json`, check it | `scenario.py check <scenario.json>` until it passes |
| 3. Keep the user's flight | `stage.py backup <dir>` |
| 4. Set the scene, off camera | `stage.py load <scene.json> <dir>`; `stage.py jump` to re-fly |
| 5. Film (start this first, in the background) | `studio/scripts/director.py <shots.json> --record` |
| 6. Fly (in the background) | `pilot.py <flight.json> --out <project>/pilot` |
| 7. Review | contact sheets, `logs/*.shots.jsonl` (`steady`, `flight`), then re-fly bad phases, 3 tries at most |
| 8. Cut, thumbnails, copy | the `studio` skill: one 16:9 video, at least two 9:16 Shorts |
| 9. Music | the `music` skill: samples, **the user picks**, full score on the story's beats |
| 10. Close | `scenario.py remember`, `stage.py restore <dir>`, lessons written |
| 11. Take pack | the takes you made this session go to the product repo (below) |

`scenario.json` holds the scene, the flight's `legs`, the `shots` and the `story`. Each script's
docstring gives its format.

## Shots

A shot waits for a cue from the pilot (`roll`, `rotate`, `wp-<name>`, `final-500ft`, `touchdown`…),
then plays a Shot Director take, or films **from the pilot's seat**:

```json
{ "name": "climb", "take": "side-arc", "cue": "flaps-up", "delaySec": 2, "stable": true }
{ "name": "roll-cockpit", "cue": "roll", "sec": 22,
  "head": { "aircraft": "c172", "looks": [{ "at": 9, "look": "panel", "sec": 1 }] } }
```

Use the product's built-in takes and your own. Make a new take when no preset gives the move
(`takes/epic-*.json` are the first ones); check it against the take format before filming it.

**Your takes become a pack.** At the end of the session, add every take you made (never the
built-in presets) to the product repo as a take pack, in its own folder: an installer will ship
it to users later. The folder and the repo's rules are in its `.claude/skill-notes/sim-pilot.md`;
without one, ask where. Validate each take and commit on a branch with a Conventional Commit. The
pack takes the licence of the built-in presets (Shot Director: CC0), unless the note says otherwise. Give each take a title no built-in take
uses: the library lists both, and two of one name can't be told apart.

**Viewers must be able to import what the video shows.** When the video names the product, every
take on screen is a built-in preset or in the pack, and the description carries a **download link**
to the pack file as an asset of the latest release (`gh release upload <tag> <file>`, after asking;
link `…/releases/download/<tag>/<file>`; check it answers `Content-Disposition: attachment`: a
`raw/` link only shows the file as text in the browser) with how to import it, not the share code (a long `SD1.…` line buries the
description; the user's call, 2026-12-22). The Shorts' pinned comments carry the same link. Write
the pack at the **oldest released format version that holds its takes**, then check that the
released version's own take-format code reads it (`git archive <tag> packages/take-format`): a
dev-only version won't import in what viewers have.

**A cockpit view is never perfectly still**, because a real pilot's head isn't. Every cockpit
shot is a `head` shot. Never film the sim's own fixed cockpit view, or `head.py --still`, which is
only for checking `seat`. The head always moves, whatever it does: it drifts and breathes, leads
into a roll and looks into the turn, stays partly level in a bank, sags with g, shakes on the
ground and buzzes slightly in the air. Every look, at the instruments, out of a window or at a
place, turns in and out on a smooth curve, never a snap. Between your looks it makes small ones of
its own, as a pilot scans (`"scan": false` turns those off). `strength` scales it all but never
goes to zero. Add one or two looks of your own where a pilot would look (airspeed before rotation,
the runway before turning final). More than that looks nervous. The looks are listed in
`head.py`'s docstring, a place by `lat`/`lon` among them.

*Advice, not a rule:* a **scenic look**, a glance toward a peak, a coast, a city or a sunset off to
one side, can lift a cockpit shot. A look at its `lat`/`lon` keeps the eyes on it as the aircraft
moves. It tends to work when the aircraft is steady and the moment is
calm (cruise, an orbit, a long turn), and less well on the takeoff roll or on final. Picking the
side of an orbit or circuit can put the view on the pilot's side, so the turn's own head movement
shows it. A slow turn of the head, a moment on the view, then back to the front usually reads as
natural. Whether to add one, and its angle and timing, is your call for each shot.

## Aircraft

A profile in `aircraft/<name>.json` holds speeds, gains, seat and limits. `tested` says when it was
flown live. Fly each phase once before filming with an untested one, and say so to the user.

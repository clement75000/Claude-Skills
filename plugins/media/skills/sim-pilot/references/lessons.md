# Lessons: problems already solved

Read this file at the start of a run, and search it first when something goes wrong.

**Every solved problem is written down before the work goes on.** One entry per problem:

- **Symptom**: what was seen, with numbers. **Cause**: what the evidence showed, not a guess.
- **Fix**: the change, and where it is. **Guard**: the test or check that would catch it again.
  Fix the script or the profile first; a lesson that is only text has to be remembered each time.
- Not explained yet? Write it under *Open*, with what was ruled out.
- A lesson that turns out wrong or out of date is corrected, not contradicted further down.

Where to write it: here, when working in the Claude-Skills repository. An installed plugin is
replaced at each update, so in any other repository write it to `.claude/skill-notes/sim-pilot.md`
(same format, read at the start of a run too), and offer the user a PR to move it here.
Aircraft numbers go into `aircraft/<name>.json`, with the date it was tested in `tested`.

Everything below was seen in MSFS 2020 (Steam) with the Asobo C172 G1000, December 2026.

## Loading and staging

| Symptom | Cause | Fix | Guard |
| --- | --- | --- | --- |
| `FlightLoad` does nothing, and no error comes back | A short hand-written `.FLT` is ignored | Save the current flight, edit that full file, load it (`stage.py load`) | `wait_ready` gives up if no loading screen shows |
| Every load is ignored at the main menu | The menu refuses them (camera state 15) | Start any flight first by clicking World Map and Fly through the Dev Mode debugger (`leave_menu`) | same |
| "Ready" was reported before the new flight had loaded | The old position was close to the new one | A loading screen must have been seen first | `wait_ready` |
| After a pilot was killed, the repositioned aircraft drove off at 64 kt | Its climb power stays set | `stage.py jump` to the ground closes the throttle | speed shown after the jump |
| The aircraft took off again after it was put back on the runway | It was moved while its pilot was still flying | `stage.py` refuses while the pilot's heartbeat file is fresh | message from `stage.py` |
| The aircraft flew on with nobody at the controls | A `timeout` around the pilot killed it before it could hand back | Never wrap `pilot.py` in a short timeout. End it with the plan or a `STOP` file | none: a rule |

## Flying

| Symptom | Cause | Fix | Guard |
| --- | --- | --- | --- |
| "Controls taken" at take-off, with nobody touching them | The pitch loop oscillated, so the surfaces lagged the last command | Lower pitch gains; compare with the last 16 commands | offline tests |
| Throttle cut just after lift-off when the pilot stopped | The hand-back set cruise power | Climb power below 150 m above ground | `hand_back` |
| The flare ballooned; the nose then dropped and bounced to 70 ft | Pitch was commanded directly; the elevator jumped at touchdown | Flare on flight path plus angle of attack; lower the nose with the pitch loop | touchdown rate in the log |
| No braking, whatever is written | `BRAKE LEFT POSITION` can't be set | `AXIS_LEFT_BRAKE_SET` and `AXIS_RIGHT_BRAKE_SET`, -16383 to 16383 | landing ends in `stopped` |

## Taxiing

| Symptom | Cause | Fix | Guard |
| --- | --- | --- | --- |
| It weaves, 297° to 343° | The gain on heading error overshot | Steer the arc through the aim point, from the measured `turn_radius_m` | `off_m` in the log |
| It never leaves the stand | Differential brake at a standstill, against low power | No differential brake below 2.5 kt; power builds up until it moves | `gs` in the log |
| It stops in mid-turn at the runway | The path doubles back, and the nearest point was on the wrong leg | Search only the next 6 points | backtrack test |
| It steers hard after the last point | It aimed at a point it had passed | Straight ahead while stopping | backtrack test |
| The taxiway joins 350 m past the threshold (Innsbruck 26) | That's the real airport: you backtrack | `onto_runway` turns around, or lines up there on a narrow runway | backtrack test |

## Filming and cutting

| Symptom | Cause | Fix | Guard |
| --- | --- | --- | --- |
| The cockpit flashes at the end of the last shot | The take ends before `t1` in the log | Cut 0.4 to 0.9 s inside `t0` and `t1` | look at the last second, frame by frame |
| Cockpit head moves look at the wrong place | `CameraSetRelative6DOF` starts from the aircraft's centre point, not the pilot's seat | Add the seat offset | a still at rest |
| `xfade` refuses its duration | It wants `0.5`, not `.5` | Write the zero | ffmpeg error |

## Open

- Livery packages without a type show as "?" in `scenario.py inventory`.

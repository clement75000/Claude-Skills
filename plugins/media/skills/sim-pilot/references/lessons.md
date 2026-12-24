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
| The World Map opens, but Fly does nothing | A fresh session has no departure airport, and the button is disabled | `ui.departure` picks one from the page's own suggestions; the scene replaces it anyway | `stage.py load` right after a start |
| `load` fails during the start-up screens | The simulator doesn't answer for several minutes while it starts | `load` waits up to 5 minutes for it | same |
| `time` lands an hour off after a date change | The time-zone offset was read before the date moved across summer time | Set the date, then read the offset | live check in `set_time` |
| A shot skipped ("cue never came") or filmed 80 s late | A cue was used up by the shot before, and a cue long gone still started its shot | Shots share cues; a moment more than 2 s gone is skipped | director log "too late" |
| The cockpit shot films from on top of the wing | The point cockpit moves start from moved by 0.35 m and 0.4 m between two sessions (21 December 2026, flight from a file, then from the World Map) | Check `seat` with `head.py --still` and a screenshot at the start of every session | the still screenshot |
| The pilot aborts "too low" over a crest | The route crossed the ridge 200 ft above it at 8,300 ft, where a C172 climbs poorly and slows to 62 kt | Cross ridges 500 ft or more above them; start the scene at that height | `agl` in the pilot log |
| A shot is "too late" | It was listed after shots longer than its cue's delay | Put shots on an early cue first | director log |
| It stalls (51 kt) holding height over a crest at 8,700 ft | The height loop raised the nose past what full power could hold in thin air; the only guard acted below 55 kt | `speed_cap`: below climb speed the climb is capped by airspeed, and it descends below the minimum + 10 kt | SpeedFirst test |
| Full power, nose high, 61 kt at 8,600 ft | The mixture stayed full rich: a piston engine loses much of its power high up | `lean()`: leaner by 3.5 % per 1,000 ft above 3,000 ft | Leaning test; `ias` in the pilot log |
| An airliner sat on the runway under a landing at 120 ft | Live traffic was on in the World Map, and the pilot never looked at the runway | Below 500 ft on final, `runway_busy` from `request_traffic` sends it around; 3 tries, then abort. Film with air traffic and live players off | BusyRunway test |
| A roadside camera went under the ground at a landing | `epic-threshold` (fixed, 6 s ahead) was placed from the aircraft on short final: its point ahead fell below the runway | Ground-only take (`when.onGround`), cued at `touchdown`, camera 2.2 m up | contact sheet of every landing take |
| "Don't sink" callout in the sound | The C172 G1000's terrain alert: within 5 NM of where the flight began, heading within 110° of the first one, sinking low | Can't be switched off from outside. Keep every alert the moment calls for (stall horn in the flare, "five hundred", a real sink); cut or mute only one that a real flight would not hear there. Start the session's flight facing away from most passes | listen to each kept shot |
| Four red PAPI lights on final (too low, seen from the cockpit) | The path aimed 180 m past the threshold; PAPIs and the aiming point sit about 300 m in | `aim_m` 300, 3.2° | the PAPI in the cockpit shot |
| A go-around at 200 ft for no visible reason, right after a final start | The scene placed the aircraft on 3° from the threshold; the pilot flies the profile's 3.2° aimed 300 m in, so it started 42 m under its path | A scene names its `"aircraft"`; `stage.py` puts a final start on that profile's glide and aim | final-start test; `path_m` near 0 in the first log lines |
| "Ready" was reported before the new flight had loaded | The old position was close to the new one | A loading screen must have been seen first | `wait_ready` |
| After a pilot was killed, the repositioned aircraft drove off at 64 kt | Its climb power stays set | `stage.py jump` to the ground closes the throttle | speed shown after the jump |
| "The simulator does not know" an airport it knew a minute before | SimConnect was silent for about a minute, for every program, while the picture kept moving | `Sim.wait_alive` before the first request, in every script; the director waits for Shot Director's status | "no answer" in `sim.py` |
| The aircraft took off again after it was put back on the runway | It was moved while its pilot was still flying | `stage.py` refuses while the pilot's heartbeat file is fresh | message from `stage.py` |
| The aircraft flew on with nobody at the controls | A `timeout` around the pilot killed it before it could hand back | Never wrap `pilot.py` in a short timeout. End it with the plan or a `STOP` file | none: a rule |
| The World Map's departure stayed empty though `ui.py airport` said "set" | In a new session a click on the box did not open its list, and a click on a result only closed it | Open with the arrow (`.DropButton`), pick with the result's own `Validate()`; check the box shows the airport | `ui.py airport` then read the box |

## Flying

| Symptom | Cause | Fix | Guard |
| --- | --- | --- | --- |
| "Controls taken" at take-off, with nobody touching them | The pitch loop oscillated, so the surfaces lagged the last command | Lower pitch gains; compare with the last 16 commands | offline tests |
| Throttle cut just after lift-off when the pilot stopped | The hand-back set cruise power | Climb power below 150 m above ground | `hand_back` |
| Full nose-down elevator, and the nose still at 13.7° after take-off | The autopilot engaged by an earlier hand-back had wound the trim to 81 % nose up | `Trim` in `pilot.py`: set on the ground, then unloads the elevator | trim test; `c[0]` near 0 in the log |
| The nose bobs ±1° to ±3° every 8 s, and flight is never "steady" | The measured angle of attack fed back into the pitch command too fast | `alpha_tau` 1.2 → 4 s, `vs_p` 0.8 → 0.4: spread 2.88° → 0.24° | share of steady time in a 50 s `hold` |
| A dive at 1,150 ft/min just after a waypoint | Still turning onto the next line, it aimed at that line's final height | `Route` keeps the start height until the line begins | vertical speed in the log |
| The flare ballooned; the nose then dropped and bounced to 70 ft | Pitch was commanded directly; the elevator jumped at touchdown | Flare on flight path plus angle of attack; lower the nose with the pitch loop | touchdown rate in the log |
| No braking, whatever is written | `BRAKE LEFT POSITION` can't be set | `AXIS_LEFT_BRAKE_SET` and `AXIS_RIGHT_BRAKE_SET`, -16383 to 16383 | landing ends in `stopped` |
| Crashed into the valley wall after a go-around (Innsbruck) | The go-around climbed to 650 ft above the field, then turned back to rejoin, toward the slope | Climb straight along the runway to `go_around_m` (450 m) above it; then end the plan and re-stage, unless the leg sets `"rejoin": true` (open country only). Below `join_agl_m` the pilot never turns back | go-around tests |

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
| A whole pass recorded without a sound (-90 dB), no error | After a simulator restart its sound no longer reached the recorded `audioDevice` | Check the output device and volume after every restart; until re-flown, take the sound of the same moment from a matching pass | `director.py` logs `SILENT` after recording |
| The score lurches at a section change ("raw", "weird") | The section started 0.33 s after a bar line; the bar count restarted, leaving a stub bar | Sections on the bar grid (240/bpm s), only where the energy changes; hits on beats | every interval in `music.json` `bars` is a whole bar |
| A library track "glitches" where nothing seems wrong | `library.py fit` joined two half phrases: the beat held (0.96), the melody jumped | `fit --phrases`, joins only where a phrase starts (bars from `library.py analyse`, usually every 8) | listen to 5 s around every join |

## Open


- Why SimConnect goes silent for a minute (seen twice, 21 December 2026). Not the cause: a hung
  simulator (it kept drawing, and Windows saw it responding). It came back about 8 s after the
  stuck clients were closed, which may be a coincidence.
- Livery packages without a type show as "?" in `scenario.py inventory`.
- `load` crashes the simulator (0xc0000005, `FlightSimulator.exe`, fault offset 0x13c593b) when it
  replaces the first flight of a session, a FlyByWire A320, with a C172: 3 of 3 on 21 December
  2026. Ruled out: waiting 30 s longer, and the A320's own sections in the file (`clean_base` drops
  them, and it crashed the same way). The load that worked differed in two ways, not
  told apart yet: the session was already in a C172, and the scene was on a runway (the three
  crashes were airborne, `cruise.FLT`). Until the cause is known, don't `load` across aircraft: in the World Map
  run `ui.py aircraft`, `ui.py airport` and `ui.py weather`, press Fly, then `time` and `jump`
  (worked first time, 21 December 2026). Don't retry a crash.

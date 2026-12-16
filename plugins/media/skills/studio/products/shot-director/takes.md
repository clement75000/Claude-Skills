# Shot Director for B-roll

Shot Director (clement75000/Shot-Director: an MSFS toolbar add-on with a WASM module) plays
**takes**: scripted camera moves relative to the aircraft that scale to its size. `director.py`
sends them to the module through the `ShotDirector.Command` client data area and reads
`ShotDirector.Status`. The status carries the aircraft (title, model, onGround, groundSpeedKt,
size), the take playing (takeId, elapsedSec, durationSec) and the last end (`finished`,
`stopped`, `viewPicked`, `notShown`, `replaced`, `error`, `outOfRing`).

## The presets by purpose

`node $K/scripts/presets.mjs` prints the live catalogue (id, length, when, aircraft). As of
2026-12:

| Purpose              | Ground, parked (≤ 2 kt)                                                                      | Taxi                                                     | Take-off roll (≥ 30 kt) | Air                                                                         |
| -------------------- | -------------------------------------------------------------------------------------------- | -------------------------------------------------------- | ----------------------- | --------------------------------------------------------------------------- |
| **Hook / opener**    | `crane-reveal` (16 s: from behind the tail to above the nose, reveals the apron)             |                                                          | `takeoff-chase` (14 s)  | `head-on-pass` (14 s: the aircraft overtakes the camera)                    |
| **Establishing**     | `high-arc` (18 s, 30 m up), `gate-orbit` (24 s full turn)                                    | `taxi-roadside` (14 s, 6–30 kt: rolls past a low camera) |                         | `high-orbit` (20 s, 150° arc), `side-arc` (14 s)                            |
| **Detail / texture** | `engine` (12 s, A320 family), `nose-gear` (12 s, ≤ 30 kt), `walk-around` (85 s, A320 family) | `taxi-follow` (14 s, ≥ 4 kt)                             |                         | `wing-view` (14 s, A320 family), `gear-belly` (12 s)                        |
| **Hero / speed**     |                                                                                              |                                                          | `takeoff-chase`         | `air-flyby` (12 s), `low-hang` (12 s: passes overhead), `tail-chase` (14 s) |
| **Montage / rhythm** |                                                                                              |                                                          |                         | `fixed-cuts` (42 s: 7 still cameras, cutting)                               |
| **Own views**        | `seats-and-windows`, `exterior-cams` (the aircraft's own cameras, by role)                   |                                                          |                         |                                                                             |

Presets marked "A320 family" refuse other aircraft, so don't plan them on a CJ4 or a Cessna. The
"own views" presets play each aircraft's own view of a role (seat, window, wing, engine, tail,
belly), or a still camera standing in where the aircraft has none (check those in a screenshot). Everything else fits any aircraft (it scales by wingspan or length). On aircraft much
smaller than an A320, check the framing in a screenshot: a 38 m orbit radius scales down, but
the ground clearance does not.

## Designing a shot list

- Order by phase: parked shots before pushback, taxi shots while the pilot taxis, `takeoff-chase`
  only when the pilot starts the roll, air shots after rotation. `"waitWhen": true` plus
  `maxWaitSec` makes the director wait for the phase. Tell the pilot the order.
- Plan for the cut, not the catalogue: each shot names the beat it feeds. Two different shots per
  beat give the editor a choice.
- Hero shots twice: the same `air-flyby` from a second run gives a safer take and an alternative
  angle (the light changes).
- `gapSec` 2–3 between takes gives clean handles for cuts and transitions.
- `fixed-cuts` and held shots take `holdSec` (2–30 s per still camera). `maxDistanceM` controls
  how far a fixed camera lets the aircraft fly away (default LOD-limited).
- Time and light: MSFS runs real time. For golden hour, ask the user to set the time of day
  before the B-roll pass (you can't use the sim menus). Clear or scattered weather reads best;
  overcast flattens everything.

## Custom takes

When no preset fits (a specific reveal, a slow push-in on the cockpit window for a "screen to
screen" transition), write a take JSON. The format is in `docs/take-format.md`
(schema `packages/take-format/src/schema.ts`). Kinds: `path` (keys [x, y, z] metres from the
reference point, x right, y up, z forward; `ease`; `look`: `target` point or `forward`) and
`orbit` (`radius`, `height`, `fromDeg`, `toDeg`). Start from a preset with `presets.mjs <dir> <id>`
and edit it. Keep `format`, `version`, `fit`, a unique `id` and a `title`. The take must be under
8 KB as JSON (director.py checks). The module rejects an invalid take: `refused` in the log, with
the reason in `shot-director.log`.

Transitions from camera moves (for the editor):

- **Push-in → match cut**: a path ending close on the cockpit window, cut to the app screen with
  a zoom transition: "from the cockpit to every screen".
- **Whip**: end one take on a fast pan (short `durationSec`, wide arc) and start the next one
  moving the same way, then hard-cut in the blur.
- **Overtake wipe**: `head-on-pass` / `low-hang` fill the frame with the aircraft. Cut where the
  fuselage covers the frame.

## Checks

- Run `--dry-run` before every pass (catches missing takes and oversize JSON).
- First lines of a live run: `aircraft <title> <model>`. If there is no status, the module isn't
  installed or no flight is loaded.
- Each shot ends `finished`. `viewPicked` means a view key was pressed during the take, `notShown`
  means the sim didn't show the camera, `outOfRing` means the aircraft left the camera's range.
  Re-shoot those.
- See the camera yourself: screenshot the desktop during the pass and Read it.

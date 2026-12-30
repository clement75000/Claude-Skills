# Cinematography and camera motion

For filmed, 3D, game-engine and flat 2D "cameras" alike. A camera move is a sentence: it says something
about the subject. If you can't finish "the camera moves **so that the viewer…**", lock it off.

## Framing

- **Size** sets the distance to the subject: extreme wide (place), wide (body and place), medium (action,
  talk), close (emotion, detail), extreme close (one fact). Change size by a clear step between shots:
  medium → medium reads as a mistake.
- **Placement**: thirds for relations, centre for power, symmetry or graphic impact. Leave _look room_ in
  the direction of the gaze and _lead room_ in front of movement.
- **Height**: eye level neutral, low = powerful, high = small or exposed, top-down = map, pattern,
  detachment.
- **Depth**: foreground, subject, background. Without layers, a moving camera shows nothing.
- **Lens**: wide exaggerates space and movement towards camera; long compresses, isolates, and turns small
  pans into fast ones. State a focal length (full-frame equivalent) or field of view in every plan.
- **Reframe per format**: 9:16 isn't a crop of 16:9. Restage it: stack in depth, and move the camera
  vertically or in and out, since there is no room for lateral moves. Keep faces and text out of the
  platform's overlay areas (the top and the lower part of the frame).

## The moves

| Move                | Physically                         | Use it to                                       | Watch for                                                         |
| ------------------- | ---------------------------------- | ----------------------------------------------- | ----------------------------------------------------------------- |
| **Locked off**      | Nothing                            | Let the action play; comedy; tension; UI        | Something must move or be read in the frame                       |
| **Pan / tilt**      | Rotates in place                   | Link two things, follow, reveal height          | No parallax. Strobing; start and end on a composition             |
| **Dolly / push-in** | Travels forward                    | Realisation, growing importance, intimacy       | 5–15 % change is felt; more is a statement                        |
| **Pull-out**        | Travels back                       | Reveal the context, isolation, an ending        | The reveal needs something worth revealing                        |
| **Zoom**            | Focal length only                  | Attention, documentary, a deliberate retro snap | Flat: no parallax. Not a substitute for a push-in                 |
| **Truck / track**   | Travels sideways or with a subject | Accompany, compare, travel through layers       | Match the subject's speed; needs foreground                       |
| **Orbit / arc**     | Circles at constant radius         | Show volume, a hero moment, a turning point     | 20–60° is usually enough; a full 360° needs a reason              |
| **Crane / boom**    | Vertical travel                    | From detail to scale, arrivals and endings      | Tilt against it to hold the subject                               |
| **Handheld**        | Irregular, small                   | Presence, urgency                               | Low frequency, small amplitude; random shake looks fake           |
| **Whip pan**        | Very fast pan                      | Energy, a hidden cut                            | Same direction and speed in and out                               |
| **Dolly zoom**      | Travels and zooms against it       | Vertigo, a world shifting                       | Once per film. Hold the subject: distance × tan(FOV / 2) constant |

**An establishing shot** answers where, when and what scale. Use one when the place changes or matters. A
late one (detail first, wide after) turns the place into a reveal.

**Parallax** comes from travel, never from rotation. In 2D, move layers by
`camera offset × (reference depth ÷ layer depth)`: a layer twice as far moves half as much. Three to five
layers are enough. Scale the backdrops so that no edge shows.

## Acceleration, speed, tracking

- A camera has mass: ease in over 0.5–1 s and out over at least as long, or start before the cut and leave
  after it, so the shot is all steady movement.
- **One idea per move.** Combine at most two axes, and let one lead. Every axis moving at once is a drone
  demo.
- **Pan speed**: at 24–30 fps, a detail takes about 5–7 s to cross the frame without visible strobing. Go
  slower, use blur, follow a subject (the eye locks onto it), or go fast enough for a whip.
- Interpolate the _position_ and the _look-at target_ separately, with the target slightly ahead.
  Interpolate rotations as quaternions, and pass through middle keys without stopping
  (`timing-and-easing.md`).
- Zoom and scale by _ratio_, not by addition (`scale = a × (b/a)^t`), or the speed seems to change on the
  way.
- **Subject tracking**: let the subject move inside a dead zone (~10 % of the frame) before the camera
  reacts, follow with 3–6 frames of lag, and re-centre slowly. A subject bolted to the centre kills its own
  speed.
- End on a composition: design the last frame first, then the first, then the path between them.

## Continuity between shots

- **180° rule**: keep the camera on one side of the line of action, so left stays left. Cross it only on
  screen (a move), through a neutral head-on shot, or to disorient on purpose.
- **30° rule**: change the angle by at least 30°, or the size clearly, or the cut jumps.
- **Screen direction**: exits right → enters from the left, still moving right.
- **Eyelines** meet; **eye trace**: the point of interest in the first frame of B is near where it was in
  the last frame of A.
- **Movement to movement**: cut moving → moving at a similar speed, or still → still. Moving → still works
  after the move has settled, or as an intentional stop.
- Keep light, time of day and grade consistent in a scene.

## Camera as story

Ask who is looking. _With_ the subject (tracking at their height) gives empathy; _at_ it (locked, distant)
gives judgment; _ahead_ of it (arrives first, waits) gives suspense; _behind_ gives discovery. Plan movement
over the whole piece: still scenes make the one moving shot count. As a check, mark every shot S (still) or
M (moving, with its direction). All M is restlessness; the change from S to M should fall on a turn in the
story.

For 2D explainers and product demos, the same rules: zoom from the whole interface to the control _before_
the click, hold through the result, and come back out only when the context changes. Don't zoom on each
click.

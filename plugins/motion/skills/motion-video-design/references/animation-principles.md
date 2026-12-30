# Animation principles: when to use each, when to hold back

The twelve principles (Thomas and Johnston, Disney) describe how movement reads as alive and physical. They
are tools, not a checklist: a functional interface uses four or five of them quietly, a mascot all twelve.
Decide the register first (SKILL.md, question 4).

## The twelve

| Principle                         | What it does                                    | Use it when                                                        | Hold back when                                                           |
| --------------------------------- | ----------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------ |
| **Squash and stretch**            | Shows softness, weight and speed                | Characters, toys, a playful logo, a drop landing                   | Rigid, precise or premium objects; text and photos (it reads as a bug)   |
| **Anticipation**                  | Prepares the eye, stores energy                 | A big or fast action the viewer could miss                         | Direct response to input: anything before the reaction is lag            |
| **Staging**                       | Makes one idea unmistakable                     | Always                                                             | Never                                                                    |
| **Straight-ahead / pose to pose** | Two ways to build: discover, or plan the poses  | Pose to pose by default; straight ahead for fire, cloth, particles | Straight ahead for anything that must hit a mark or a beat               |
| **Follow-through, overlap**       | Parts arrive at different times                 | Jointed or layered things, hair, cloth, grouped elements           | Dense data and tools; trailing parts delay reading                       |
| **Slow in, slow out**             | Spacing: speed changes, never jumps             | Nearly always                                                      | Constant processes: rotation, a ticker, a progress bar tied to real data |
| **Arcs**                          | Natural joints and thrown things curve          | Characters, hands, a camera on a crane, a card tossed to a pile    | Short UI moves along a grid; mechanical objects on rails                 |
| **Secondary action**              | Adds meaning to the main action                 | It supports the same idea (a shadow deepens as a card lifts)       | It competes, or starts before the main action has been read              |
| **Timing**                        | Frame count = weight, mood, scale               | Always                                                             | Never                                                                    |
| **Exaggeration**                  | Pushes the truth so it reads                    | Short, small or fast moments; comedy; social video                 | Trust, money, medicine, grief; a realistic product shot                  |
| **Solid drawing**                 | Volume, weight, balance, consistent perspective | 3D, characters, objects that turn                                  | A deliberately flat style, as long as it is flat throughout              |
| **Appeal**                        | A clear, characterful design worth watching     | Always                                                             | Never (it isn't cuteness: a villain has it too)                          |

## The ones most often got wrong

**Anticipation.** Size it to the action: 10–20 % of the main distance, opposite to it, over roughly a
quarter to a half of the main duration. In video, a look, a sound or a pause also anticipates. In an
interface the anticipation is the user's own press: show the pressed state at once, then act.

**Follow-through and overlap.** _Follow-through_ is what continues after the body stops; _overlap_ is parts
moving on different clocks. Lead with the driver (the hip, the card, the headline) and drag the passengers
2–4 frames behind at 24 fps (about 80–160 ms). The further from the driver, the later and the looser. All
parts stopping on the same frame is the most common sign of a machine-made move.

**Squash and stretch.** Keep the volume: `scaleX = 1 / scaleY` in 2D, `1 / √scaleY` on each of the two other
axes in 3D. Stretch along the direction of travel, only at speed; squash only on contact, for 1–3 frames.
The object must be its true shape at the top of the arc and at rest. Subtle is 3–8 %; cartoon is 20 % and
more.

**Staging.** Test it with the frame as a thumbnail or a silhouette: can someone tell what is happening? If
two things move at once and neither supports the other, the staging failed, whatever the easing. Contrast
stages better than motion: the one moving thing in a still frame, or the one still thing in a moving frame.

**Arcs.** For a 2D arc, give the two axes different curves (x near-linear, y easing) instead of drawing a
path. Gravity: horizontal speed constant, vertical accelerating. A zigzag in the tracked positions of one
point is a bug to fix.

**Exaggeration.** Push the _key pose_ or the _timing contrast_, not everything. If all of it is exaggerated,
nothing is.

**Secondary action, follow-through, extra motion.** A shadow that softens as the card rises explains height:
keep it. A particle burst behind it explains nothing: cut it.

## Weight and scale from timing alone

The same drawing reads heavy or light by its timing:

- **Heavy**: slow to start, slow to stop, small or no rebound, a hold before it moves. Everything else
  reacts to it (a shake of 2–4 frames, dust, the camera).
- **Light**: quick to start, quick to change direction, drifts to a stop, easily deflected.
- **Large scale**: big things look slow. Real time grows with the square root of size: a tower shot as if 4×
  larger should fall 2× slower. Fast motion makes a big model look like a toy.
- **Fall**: distance grows with t². From rest, the first half of the _time_ covers a quarter of the
  _distance_. Each bounce keeps a fixed share of height `h`, and the time between bounces shrinks by `√h`:
  0.5 kept → each hop lasts 0.71 of the previous one.

## Rhythm and visual continuity

- Alternate fast and slow, big and small, move and hold. Even spacing in time reads as mechanical.
- Keep something constant across every change: a position, a colour, a direction, a shape. The viewer hangs
  on to it.
- Give every action **a beginning** (rest, or a visible cause), **a development** (the main change) and **a
  resolution** (settle and hold). Cutting off the resolution makes work look unfinished; most drafts need a
  longer hold, not more movement.
- A moving hold (a drift of 1–3 % over the hold) keeps a video frame alive. In an interface, rest is rest.

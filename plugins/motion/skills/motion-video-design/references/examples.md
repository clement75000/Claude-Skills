# Examples: the same brief, weak and directed

Not templates to copy: look at which _decision_ changed. The values suit these briefs only.

## 1. "Animate the cards on our dashboard"

**Weak.** Every card fades up 50 px over 0.8 s with `ease`, 150 ms stagger, 12 cards, on each visit.

_Problem_: the last card settles at 2.45 s (11 × 150 + 800). People open this page twenty times a day to
read a number, and the motion says nothing.

**Directed.** Question 1: what is it for? Loading has no order worth explaining, so there is _no entrance_.
The event worth showing is a value that changes.

| Element       | Start      | Duration                     | Motion                                | Easing | Purpose                      |
| ------------- | ---------- | ---------------------------- | ------------------------------------- | ------ | ---------------------------- |
| Card content  | Data ready | 120 ms                       | Skeleton → content, opacity           | linear | No flash, no layout shift    |
| Changed value | On update  | 100 ms in, hold 600, 500 out | Background tint, digits swap in place | linear | "This one is new"            |
| Other cards   | –          | –                            | Still                                 | –      | Make the changed one visible |

Reduced motion: the same; nothing travels.

## 2. "Add a cool transition when a photo opens"

**Weak.** The grid fades out, a blank screen, then the photo zooms from 0 with a bounce, 700 ms.

_Problem_: two unrelated events. The viewer loses which photo it was, scale from 0 comes from nowhere, and a
bounce on a full-screen photo shows a gap at the edges.

**Directed.** The photo is one object that gets bigger. Morph the thumbnail's box to the full one, 350 ms,
`(0.2, 0, 0, 1)`. The grid dims to 0 over 200 ms _in place_, controls fade in over 150 ms from 250 ms.
Closing takes 260 ms back to the same thumbnail, and a drag down hands its velocity to a spring with ζ 1. A
press during the opening turns it round from where it is. Reduced motion: a 150 ms cross-fade.

## 3. "Logo intro, 3 seconds, make it epic"

**Weak.** Particles swirl, a lens flare, the logo spins in with elastic, glitches, a flash; it settles at
2.8 s of 3.

_Problem_: five ideas, no build, and the logo is readable for 0.2 s. The one thing that must be remembered
gets the least time.

**Directed.** The mark is two bars and a dot; the idea is _the dot completes it_. 24 fps, 72 frames.

| Element     | Start | Duration           | Motion                                 | Easing                       | Purpose                            |
| ----------- | ----- | ------------------ | -------------------------------------- | ---------------------------- | ---------------------------------- |
| Empty frame | f0    | 6 f                | Hold, low tone                         | –                            | Attention                          |
| Bars        | f6    | 14 f, second + 3 f | Grow from the baseline                 | `(0.22, 1, 0.36, 1)`         | Set the structure                  |
| Pause       | f23   | 5 f                | Nothing moves                          | –                            | Something is missing               |
| Dot         | f28   | 8 f                | Falls, contact f36, squash 6 % for 2 f | accelerate, `(0.4, 0, 1, 1)` | The event; the sound hit is on f36 |
| Bars        | f36   | 6 f                | Dip 3 px and return                    | spring ζ 0.7                 | They feel the weight               |
| Name        | f40   | 10 f               | Fade, 8 px from the mark               | decelerate                   | Resolution                         |
| All         | f50   | 22 f               | Hold, 1 % push                         | linear                       | Read: 0.9 s                        |

"Epic" comes from the silence before one impact, not from the number of effects.

## 4. "Thirty-second product film for a coffee grinder"

**Weak.** Twelve shots of 2.5 s: orbit, orbit, drone, zoom on the logo… Whip transitions on every join, cuts
on every beat.

_Problem_: equal lengths, all moving, no order that would break if two shots were swapped. That is the test:
if the order doesn't matter, there is no story.

**Directed.** Intent: _the viewer hears the noise stop and wants that quiet morning._ Question: noise. Turn:
this one is silent. Answer: the first sip.

| #   | Shot                                                            | Camera                          | Duration        | To next                                        | Energy |
| --- | --------------------------------------------------------------- | ------------------------------- | --------------- | ---------------------------------------------- | ------ |
| 1   | Close: old grinder screams on a counter, a cup rattles          | Handheld                        | 1.5 s           | Smash cut, sound included                      | 5      |
| 2   | Wide: dark kitchen, someone standing still, child asleep behind | Locked                          | 4.5 s           | Cut on the hand rising                         | 1      |
| 3   | Close: beans fall into the new grinder                          | Locked, 120 fps slow            | 3 s             | Match cut: beans → the dial, round, same place | 2      |
| 4   | Macro: a finger turns the dial, one click                       | Push-in 8 %                     | 2.5 s           | Cut on the click                               | 2      |
| 5   | Profile: it grinds, almost silent; we hear a bird               | Slow truck, plant in front      | 5 s             | L-cut: the bird carries on                     | 3      |
| 6   | Inserts: grounds, water, bloom                                  | Locked                          | 1.2 + 1 + 0.8 s | Cuts on action                                 | 4      |
| 7   | Medium: first sip, eyes close, the child sleeps on              | Locked, then a barely felt push | 6.5 s           | Dip to black, 10 f                             | 2      |
| 8   | Logo and line                                                   | Still                           | 4 s             | –                                              | 1      |

30 s. The camera moves in 1, 4, 5 and 7, each time for a reason, and every join carries something across.
Music enters at shot 6, not before.

## 5. "Cut this montage to the music" (120 BPM, 24 fps, 16 s)

**Weak.** 32 cuts, one on each beat. After four seconds the pattern is known, and the drop is just another
cut.

**Directed.** 16 s = 8 bars of 48 frames. The drop is at bar 5 (8 s, frame 192).

| Bars | Frames  | Cuts                                                              | Why                                                      |
| ---- | ------- | ----------------------------------------------------------------- | -------------------------------------------------------- |
| 1–2  | 0–95    | One, at f55 on a head turn, off the beat                          | Set the place; let the action lead                       |
| 3    | 96–143  | f96, f120                                                         | On the downbeat, then two beats later: the pulse appears |
| 4    | 144–191 | f144, f156, f168; then _black_ f180–191                           | Acceleration, then one beat of nothing                   |
| 5–6  | 192–287 | f192 only: the new shot opens on the jump's _landing_, then holds | The drop gets the biggest shot and the longest one       |
| 7    | 288–335 | f288, f307, f321                                                  | One on the downbeat, two on actions                      |
| 8    | 336–383 | f336, hold                                                        | Resolution                                               |

12 changes of picture instead of 32, the black included, and the drop has silence before it and space after
it.

## 6. "This drawer feels janky, can you smooth it?"

**Weak.** "Use a smoother easing and a longer duration, maybe 600 ms."

**Directed.** Measure, then find the cause:

| #   | Now                            | Viewer effect                                   | Change to                                      | Why                             | Check                     |
| --- | ------------------------------ | ----------------------------------------------- | ---------------------------------------------- | ------------------------------- | ------------------------- |
| 1   | Animates `width` 0 → 320 px    | Text re-wraps on each frame, frames of 30–40 ms | Fixed 320 px width, `translateX(-100% → 0)`    | Moves a drawn layer, no layout  | Frame times under 16.7 ms |
| 2   | `ease-in-out`, 500 ms          | Slow to answer: 13 % of the way after 125 ms    | `(0.22, 1, 0.36, 1)`, 280 ms: 76 % after 70 ms | An answer to a tap starts fast  | Screenshot at 70 ms       |
| 3   | A second tap waits for the end | It feels stuck                                  | Reverse from the current position              | The user has changed their mind | Tap twice within 150 ms   |

A longer duration would have made #1 _more_ visible: more bad frames.

## 7. "Make the camera more dynamic in this 3D scene"

**Weak.** A continuous 360° orbit with a bobbing height and a zoom, linear, looping.

**Directed.** The model is an engine, and the story is _the turbine drives the fan_. Two still views and one
move between them: hold on the fan (2 s) → truck along the shaft at 85 mm with the casing passing in front
(3.5 s, 0.7 s ease-in and 1 s ease-out, look-at target ahead by 0.3 s) → settle on the turbine as it glows
(2.5 s). The move _is_ the explanation: it follows the shaft that links the two. The orbit showed the
engine; this one explains it.

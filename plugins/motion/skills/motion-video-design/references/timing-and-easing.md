# Timing and easing

_Timing_ is how long. _Spacing_ (easing) is how the change is spread over that time. Fix the timing first:
no curve saves a move with the wrong length or no hold.

- [Frame rates](#frame-rates) · [Durations](#durations) · [Holds](#holds-pauses-hierarchy) ·
  [Choosing an easing](#choosing-an-easing) · [Curves](#curves-with-their-behaviour) · [Springs](#springs) ·
  [Bounce](#bounce) · [Velocity continuity](#velocity-continuity) ·
  [Diagnosis](#diagnosis-what-they-say-what-to-change)

## Frame rates

| Rate              | Frame        | Use                                                                       |
| ----------------- | ------------ | ------------------------------------------------------------------------- |
| 12 (24 "on twos") | 83 ms        | Hand-drawn feel, stop motion, a deliberately stylised move                |
| 24 (or 23.976)    | 41.7 ms      | Cinema and most narrative video. Fast pans judder: slow them or blur them |
| 25 / 30 (29.97)   | 40 / 33 ms   | Broadcast by region, web video, screen demos                              |
| 50 / 60 (59.94)   | 20 / 16.7 ms | Sport, games, interfaces, UI capture, source for 2× slow motion           |
| 120               | 8.3 ms       | High-refresh screens, source for 4–5× slow motion                         |

- Set the rate once, before timing anything, and keep it for the whole piece. Conforming 30 to 24 drops or
  blends frames; shoot or render at the delivery rate.
- Snap video events to whole frames: `frame = round(t × fps)`. The _round_ belongs on absolute times, never
  on accumulated durations, which drift.
- 23.976 is 24000/1001. Using 24 instead drifts 3.6 s in an hour; use the exact fraction.
- Real motion blur comes from the shutter. A 180° shutter exposes half the frame time (1/48 s at 24 fps).
  Rendered motion with no blur strobes at 24–30 fps: add blur, or keep the step per frame small against the
  object's size.

## Durations

Longer distance, bigger area, more to read or less frequent → longer. Smaller, more frequent or the answer
to a direct action → shorter.

| Motion                                            | Start from                         |
| ------------------------------------------------- | ---------------------------------- |
| Pressed state, toggle, hover, small colour change | 80–150 ms                          |
| Small element in or out, tooltip, menu            | 150–250 ms                         |
| Panel, modal, card expanding, tab content         | 200–350 ms                         |
| Full-screen change, large shared element          | 300–500 ms                         |
| Exit of the same element                          | 60–80 % of its entrance            |
| Title or logo element entering (video)            | 10–20 frames at 24 fps (0.4–0.8 s) |
| Logo resolve, whole action                        | 1.5–3 s with its hold              |
| Camera push-in that is felt, not seen             | 4–10 s                             |

- Duration grows more slowly than distance. Doubling the distance needs roughly 1.3–1.5× the time.
- Under ~100 ms a response feels immediate; past ~1 s people notice that they are waiting (Nielsen).
- The perceived length depends on the curve. A strong decelerate has covered 90 % of the distance at a third
  of its duration, so 500 ms of it _feels_ like 200 ms.

## Holds, pauses, hierarchy

- **Text on screen**: long enough to read aloud once at an easy pace, plus half a second to find it. Count
  about 0.35 s per word, never under 1.5 s. The time starts when the text has _settled_.
- **Before the important thing**: 6–12 frames of stillness make the next move land harder.
- **After it**: hold the end pose for at least as long as the move took, and longer if there is something to
  understand.
- **Hierarchy**: the most important action gets the longest time, or the cleanest space around it. Support
  gets shorter times and overlaps. If all durations are equal, nothing is important.

## Choosing an easing

Start from what the thing is doing. Never set one curve for everything.

| The motion is                               | Easing                                                  | Why                                                        |
| ------------------------------------------- | ------------------------------------------------------- | ---------------------------------------------------------- |
| Entering, or answering the user             | Decelerate (ease-out)                                   | Full speed at once, so it feels prompt; settles to be read |
| Leaving for good                            | Accelerate (ease-in), short                             | It gathers speed and goes; nobody has to read it           |
| Moving between two visible places           | Ease-in-out, asymmetric toward the end                  | It starts and ends at rest in view                         |
| Following a finger or pointer               | None while held (1:1), then a spring                    | A curve on direct manipulation is lag                      |
| Physical, interruptible, thrown             | Spring, starting from the current velocity              | It keeps its speed when the target changes                 |
| Constant process: spinner, ticker, conveyor | Linear                                                  | A steady cause has a steady speed                          |
| Colour or opacity over a short time         | Linear or a mild ease                                   | A strong curve just looks shorter                          |
| Scroll-linked                               | Linear against the scroll                               | The user's hand is the easing; add light smoothing at most |
| Camera move inside a shot                   | Long, gentle ease-in-out, or constant and cut in motion | A camera has mass                                          |
| Falling, dropping                           | Accelerate, then impact                                 | Gravity                                                    |

**Emotional intention**: calm, premium → long gentle deceleration, no overshoot. Confident, precise → short,
strong deceleration. Playful → 5–15 % overshoot. Urgent → hard starts, short holds. Heavy, solemn → slow in
and slow out. Mechanical → linear with sharp stops, on purpose. Anxious → uneven timing.

## Curves with their behaviour

Cubic Béziers `(x1, y1, x2, y2)`, the notation of CSS and most tools. Progress and peak speed are calculated
from the curves; peak speed 1 = linear.

| Name              | Bézier                  | 25 % | 50 %  | 75 % of time | Peak speed | Use                                          |
| ----------------- | ----------------------- | ---- | ----- | ------------ | ---------- | -------------------------------------------- |
| Gentle in-out     | `(0.37, 0, 0.63, 1)`    | 14 % | 50 %  | 86 %         | 1.6        | Camera, ambient, loops that reverse          |
| Strong in-out     | `(0.65, 0, 0.35, 1)`    | 7 %  | 50 %  | 93 %         | 2.9        | A decisive move between two places           |
| Dramatic in-out   | `(0.83, 0, 0.17, 1)`    | 4 %  | 50 %  | 96 %         | 5.9        | Full-frame graphic wipes; needs ≥ 0.6 s      |
| Asymmetric        | `(0.2, 0, 0, 1)`        | 61 % | 88 %  | 98 %         | 4.0        | Interface moves that start and end on screen |
| Soft decelerate   | `(0.33, 1, 0.68, 1)`    | 58 % | 87 %  | 98 %         | 3.0        | Default entrance                             |
| Strong decelerate | `(0.22, 1, 0.36, 1)`    | 76 % | 96 %  | 100 %        | 4.5        | Snappy entrance, larger panels               |
| Accelerate        | `(0.4, 0, 1, 1)`        | 10 % | 32 %  | 63 %         | 1.6        | Exits                                        |
| Overshoot         | `(0.34, 1.56, 0.64, 1)` | 82 % | 109 % | 106 %        | 4.6        | Small playful elements (peaks at +10 %)      |

- `x` must stay in 0–1; `y` may leave it, which is overshoot. One cubic Bézier can overshoot once at an end,
  and can't oscillate: use a spring for that.
- The peak speed is why a long strong curve can still strobe. Peak step per frame =
  `distance × peak ÷ frames`. 1200 px over 12 frames at peak 4.5 is 450 px in one frame.
- In editors with speed graphs, the same idea is _influence_: more influence on a keyframe = longer, softer
  ease at that end.

## Springs

A spring has no fixed duration: it has a stiffness `k`, a damping `c` and a mass `m`. `ω = √(k/m)` (speed),
`ζ = c / (2√(k·m))` (damping ratio: character). Think in ζ and ω, then convert.

| ζ   | Overshoot | Settles to 1 % after | Reads as                         |
| --- | --------- | -------------------- | -------------------------------- |
| 1.0 | none      | 6.6 / ω              | Calm, serious, default for tools |
| 0.8 | 1.5 %     | 6.4 / ω              | Natural, barely alive            |
| 0.7 | 4.6 %     | 6.6 / ω              | Responsive, friendly             |
| 0.5 | 16 %      | 8.8 / ω              | Playful, noticeable              |
| 0.3 | 37 %      | 14.3 / ω             | Wobbly: jelly, comedy            |

Example, mass 1: `k = 170, c = 26` → ω 13, ζ 1.0: no overshoot, settled in ~0.51 s. `k = 400, c = 30` → ω
20, ζ 0.75: ~3 % overshoot, settled in ~0.33 s.

To use a spring where only keyframes exist, sample it (ζ < 1, from 0 to 1 at rest, `ω_d = ω√(1−ζ²)`):
`x(t) = 1 − e^(−ζωt) · (cos ω_d t + (ζ / √(1−ζ²)) · sin ω_d t)`, one key per frame or every 2 frames.

- Spring position and scale. Clamp or use critical damping for opacity, colour, and sizes that would go
  negative or show a gap when they overshoot (a full-bleed panel, a progress bar).
- Overshoot is a share of the distance: 10 % of 12 px is charming, 10 % of 900 px is a mistake. Lower it as
  the travel grows.
- Use the same family for the related parts of a scene. Vary ω with size (small = faster), and keep ζ.

## Bounce

Overshoot passes the target and returns; bounce hits a surface and reverses. A bounce needs an obstacle the
viewer can see or infer (a floor, an edge). Height falls by a constant factor, time by its square root, one
to three hops, never on text to be read, on errors or on repeated actions.

## Velocity continuity

The eye forgives a change of speed that has a cause, and sees one that doesn't as a glitch.

- **Interrupted**: start the new move from the current _position and velocity_. Restarting an ease from zero
  speed makes a stutter; restarting from the old start value makes a jump.
- **Several keys on one path**: ease only at the ends and at real stops. Easing at every key gives a
  stop-and-go; make the middle keys pass through with matching speeds.
- **Loops**: the last frame leads to the first in position _and_ speed. Drop the duplicate frame.
- **Across a cut**: match the direction and the apparent speed on both sides (`video-editing.md`).
- **Handing over** from one element to the next: start the second while the first is still slowing down.

## Diagnosis: what they say, what to change

| "It feels…"    | Look for                                                            | Change                                                                          |
| -------------- | ------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Robotic, stiff | Linear, or all parts starting and stopping together                 | Ease per part; overlap by 2–4 frames; let one part settle late                  |
| Floaty         | Long duration with a soft ease-in, no contact                       | Cut the duration 30–40 %, decelerate instead of in-out, add a contact or shadow |
| Sluggish       | An ease-in, or a delay, on a response                               | Remove the delay, switch to decelerate, stay under 250 ms                       |
| Abrupt         | A full-speed last frame, or an end with no hold                     | Lengthen the ease at the end; hold                                              |
| Janky          | Dropped frames, or a velocity break                                 | Measure first: frame times (performance), then positions (continuity)           |
| Busy           | More than one leader, loops around the subject                      | Remove or still the rest; sequence them                                         |
| Cheap          | The same default ease and fade on all; bounces everywhere; no holds | One curve per role, holds, one signature move                                   |
| Weightless     | Same timing for big and small                                       | Slow the large, speed the small; a reaction from the surroundings               |
| Boring         | No contrast in length, size or speed                                | Contrast: a hold before a fast move, one long among shorts                      |

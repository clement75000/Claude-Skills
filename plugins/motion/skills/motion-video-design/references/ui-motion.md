# Interface motion

Interface motion explains: what changed, where it came from, whether it worked, what to do next. The user is
trying to do something, and sees the same motion a hundred times. When in doubt, shorter, smaller, or none.

If the job is mostly layout or UX, `ui:design` leads and this file covers the movement. After a change,
`ui:verify` can check it in a real browser.

## Patterns

| Pattern              | What it must explain                 | Start from                                                                                                     | Avoid                                                       |
| -------------------- | ------------------------------------ | -------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| **Microinteraction** | "I got your input"                   | Pressed state at once (≤ 100 ms), scale 0.96–0.98 or a tone change; release 120–200 ms                         | A delay, or an animation that must finish before the action |
| **State change**     | What is different now                | Cross-fade or morph in place, 120–200 ms; keep the size stable                                                 | Moving the control under the finger                         |
| **Entrance**         | Where it comes from                  | Fade + 8–16 px or scale from 0.95–0.98, decelerate, 180–280 ms                                                 | Travel from off screen for small things; scale from 0       |
| **Exit**             | It's gone, or where it went          | Fade, accelerate, 60–80 % of the entrance                                                                      | A replay of the entrance backwards at full length           |
| **Navigation**       | Where I am now                       | Deeper = towards the user, siblings = sideways, 250–400 ms. Unrelated = quick fade                             | A direction that contradicts back and forward               |
| **Shared element**   | It's the same object                 | Morph position and size over 300–450 ms, other content fades around it                                         | Morphing things that aren't the same                        |
| **Layout change**    | What moved, and why                  | Animate old → new boxes (FLIP) 200–300 ms: removed fades first, the rest closes the gap                        | Everything reflowing at once in long lists                  |
| **Loading**          | Something is happening, how long     | Nothing before ~300 ms; then skeleton or spinner, shown ≥ 400 ms; real progress past a few seconds, with text  | A fake percentage; a spinner that flashes                   |
| **Feedback**         | It worked, or it didn't              | Success: one 200–400 ms confirmation. Error: message by the field, at most 2–3 small shakes (≤ 8 px, ≤ 300 ms) | Celebrating routine actions; motion as the only signal      |
| **Scroll-driven**    | Progress, depth, a sequence to scrub | Tie to scroll position, linear; reveal once, at 10–20 % visible, ≤ 16 px                                       | Scroll-jacking; content invisible until its script runs     |
| **Dragging**         | It's in my hand                      | 1:1 with the pointer; lift (shadow, scale 1.02–1.05); spring from the release velocity                         | Lag; ignoring a flick                                       |
| **Live data**        | The value changed                    | A short highlight, or digits changing in place with tabular figures                                            | Counting up on each update; movement in a glance zone       |

**Frequency rule**: many times an hour (keyboard navigation, typing, a command palette) → no animation or ≤
100 ms. Daily → functional. First run or once a month → may be expressive.

## Rules

- **Never block.** The interface accepts input during a transition. A new action redirects the animation
  from its current position and speed, and never queues.
- **The final state is the truth.** Motion decorates a state that is already set. If the animation is
  skipped, interrupted or the tab is hidden, the interface is still right: don't depend on an "animation
  ended" event to change data.
- **Focus moves with the change.** Opening moves focus in, closing returns it. Elements that are leaving
  aren't focusable or clickable. Announce important changes to assistive technology.
- **Spatial stability.** Don't move what the user is about to press. Reserve the space of content that is
  loading.
- **Tokens.** Three or four durations and three or four curves named by role (`enter`, `exit`, `move`,
  `emphasis`), used everywhere.

## Reduced motion

Honour the platform setting (`prefers-reduced-motion` on the web, its equivalent elsewhere) in the first
version, for scripts, canvas and video as well as styles.

- **Reduced doesn't mean none.** Replace travel, scaling, parallax, spinning and auto-scroll with an instant
  change or a fade of ≤ 150–200 ms. Keep what carries information (progress, focus, a colour change).
- Large moving areas, parallax, zooming and motion that disagrees with the scroll are the worst vestibular
  triggers: avoid them for everyone, or keep them small.
- Movement that starts by itself, lasts over 5 s and sits beside other content needs a way to pause, stop or
  hide it (WCAG 2.2.2). Motion triggered by interaction must be possible to turn off unless essential
  (2.3.3, AAA). No more than three flashes per second (2.3.1).
- Test the reduced path as its own design: nothing invisible, nothing stuck waiting for an animation.

## Performance

- Budget: 16.7 ms per frame at 60 Hz, 8.3 ms at 120 Hz, _including_ the browser's or engine's own work. A
  steady 30 is better than a stuttering 60.
- On the web, animate `transform` and `opacity`, which the compositor can do alone. Size, position, margins,
  large blurs and shadows cost layout or paint: use FLIP, or fade a pre-drawn shadow. The principle
  elsewhere is the same: move what is already drawn.
- Read all measurements first, then write. Mixed reads and writes force layout again and again.
- Hint layers (`will-change`) just before, remove them after. Permanent layers cost memory.
- Stop loops that are off screen or in a hidden tab. Clean up timers, observers and frame callbacks when the
  component goes.
- Check frame times on the slowest target device, with real content. If it can't hold the rate, simplify the
  motion: fewer elements, smaller areas, then a fade.
- Embedded or old renderers support less than a browser: check the project's notes before relying on a
  feature.

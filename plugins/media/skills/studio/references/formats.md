# Formats, structures and pacing

Durations are targets. Cut to the content. Music by default (an original score from the
music skill): teasers, showcases, B-roll, Shorts and highlights. Tutorials, releases and full flight
cuts get none unless the user asks. Long form is 16:9 1920×1080 at 30 fps (record at the
monitor's native size; 1440p or 4K gives room for crop-zooms). Shorts, TikTok and Reels are 9:16
1080×1920.

## Long form (YouTube)

### Full tutorial: 5–15 min, narrated

Goal: the viewer can do it afterwards. Chapters every 30–90 s (YouTube needs ≥ 3 chapters, each
≥ 10 s, the first at 0:00).

| Beat           | Length    | Content                                                                                                                     |
| -------------- | --------- | --------------------------------------------------------------------------------------------------------------------------- |
| Hook           | 0:00–0:15 | The finished result first: the best move of the video, cut fast, one line of voice                                          |
| Problem        | 20–40 s   | Without it: the drone camera flown by hand, jerky, the aircraft drifting out of frame, menus                                |
| Demonstration  | 30–60 s   | One full pass: click in the panel → the move plays, split screen                                                            |
| Step by step   | bulk      | A chapter card per step → what to click (a callout on the control, a punch-in on the panel) → the result in the sim → a tip |
| Final result   | 20–40 s   | Everything together, cinematic, 5–10 s with no voice                                                                        |
| Call to action | 10–20 s   | Free, open source, where to get it, the next video, the outro sting                                                         |

Tutorial topics that map to real features: playing takes (Fits now / All, greyed-out reasons, hold
time, Stop); Shape (templates Orbit, Flyby, Chase, Reveal, Roadside, Walk-around, Fixed cuts,
sliders, guards); Measure (fit an aircraft, share its `.sdfit`); sharing (Share → `SD1.` code, Save
file, Import, Make a pack). Check `docs/roadmap.md` for what has shipped before you script one.

### Full showcase: 3–8 min, narrated, emotional

A product launch rather than a manual. One flight with a story (gate → taxi → takeoff → cruise),
with features revealed as the flight needs them. Per feature: a one-line promise in the voice, the
click in the panel, the move, then a hero shot. Music-led sections with no voice for 10–20 s
between features. The open and the close are pure Shot Director sequences.

### Quick showcase: 30–90 s

Every cut shows value. A 0–3 s hook, then 4–6 feature beats of 6–10 s (split screen, a label naming
the feature), a hero shot, then the logo + "A film crew in your toolbar." On-screen text can
carry it without a voice.

### Release announcement: 45 s–3 min

A version banner up front ("v0.4 is here"), 3–5 "what's new" beats each with a feature label, an
"also" montage (2 s each), a download CTA, and the version on the end card. Take the facts from
the release's changelog or merged PRs only.

### B-roll reel: 1–3 min, no voice

Pure cinematics across aircraft and phases, cut to music (a music-led score from the music skill, `music.py mix
--lead`), with the logo sting at the end. Doubles
as a stock library for the other formats.

## Shorts, TikTok, Reels: 15–60 s, vertical

| Type               | Structure                                                                                                                                       |
| ------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Feature showcase   | 0–2 s: the result as the hook, plus bold text · ×2–3: click → move · end: logo + one-line CTA                                                   |
| Tutorial           | "Cinematic MSFS camera in 3 clicks" · numbered steps on screen · each step = a panel close-up over the move                                     |
| Spectacular flight | Shot Director cinematics only (flyby, low hang, gear, golden hour, speed ramps on the music), with the panel appearing once as the "how" reveal |
| Release            | Version banner, 3 fast beats, CTA                                                                                                               |

The vertical layout stacks the sim on top (1080×608 from a 16:9 crop, or a 9:16 crop following the
aircraft) and the panel below (a crop of the toolbar panel, scaled). Exteriors fill the screen,
framed so the aircraft is whole: a 9:16 column on it when it fits, else a wider band over a
blurred fill (`short.mjs`, `"subject"`; `flight-cut.md`). Never crop into the aircraft. Keep text out of the top 130 px and the bottom 330 px, and away from the right-hand
buttons. The last frame should loop cleanly into the first. Reels covers get cropped to 4:5 in the
grid.

## Pacing rules (every format)

- No static picture over 5 s. A held shot needs motion inside it (the camera, the aircraft, the
  panel updating).
- Each beat teaches, impresses or reveals value. When a beat does none of these, cut it.
- Change the shot every 3–6 s in long form, 1.5–3 s in quick cuts and Shorts. Slow down only for
  a payoff.
- A pattern interrupt every 20–40 s in long form: a new camera angle, a graphic, a speed ramp, a
  music drop.
- Cut on the action (the click, the camera starting to move, the wheels leaving the ground),
  never a second late.
- Open loops: tease the best shot early and pay it off at the end.

## Scenario ideas

- **One move, every aircraft**: the same take (gate orbit, flyby) on a Cessna, a CJ4, an A320
  and a 747, cut on the motion so the move continues across aircraft. This is the "any aircraft"
  proof.
- **Hand-flown vs Shot Director**: a shaky manual drone pass (sped up, desaturated), then the
  same shot as a take: smooth, framed, repeatable.
- **A code from a friend**: paste an `SD1.` code, press ▶, and their move plays on your aircraft.
- **Golden-hour departure**: gate → roadside taxi → takeoff chase → flyby, all takes.
- **Make your own move**: Shape a template with sliders, guards on screen, play it, share it.

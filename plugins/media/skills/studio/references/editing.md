# Editing craft: cuts, montage, rhythm

How to cut Shot Director footage so it feels like a launch film, not a screen recording. The
ffmpeg side of each idea is in `edit-recipes.md`. The build pattern is
`templates/teaser-build.py`: a timeline as data, one file per beat, then a join.

## Shot length

Hold a shot long enough to read it, then cut before it goes flat. The user's taste on the
2026-12 showcase teaser was **longer than the usual trailer pace**: 1.3 s hook cuts were "really
too fast"; 4–5 s hook cuts and 4–10 s feature shots were right. Start there and shorten only on
request.

| Shot                                          | Length                                                         |
| --------------------------------------------- | -------------------------------------------------------------- |
| Hook montage (long form)                      | 4–5 s each, 5 shots                                            |
| Hook (Shorts)                                 | 1.5–2.5 s, the first one under 2 s                             |
| A take's hero moment (orbit, chase, flyby)    | 6–10 s: smoothness is the product, let it run                  |
| Detail / cutaway (engine fan, tail fin, wing) | 3–4.5 s                                                        |
| Panel shot (a click, a slider)                | 4–9 s: the cause has to be seen, then cut to the effect        |
| On-screen title                               | 3.6 s or more on screen (2.6 s was too short), on a ≥ 4 s shot |
| Intro card                                    | 5 s (3 s was "barely visible")                                 |
| Outro card                                    | 6 s                                                            |
| Full flight: cold open + title screen         | 20–25 s (shots 2.5–4 s each, title 8 s)                        |
| Full flight: end screen                       | 12–18 s (YouTube's elements cover the last 5–20 s)             |

Double a cut by moving its in-point earlier and its out-point later **inside the same take**
(`t0`/`t1` in `logs/<pass>.shots.jsonl`), never across the camera switch at either end. If the
take is shorter, take what it has and say so.

## Where to cut

- **Inside the take, away from its edges.** Most takes open with ~1 s of the cockpit or the last
  view before the camera moves, and close with it. Trim at least 0.5–1 s off each end (the
  "heads").
- **Check every frame you keep**, not just the middle: an orbit can pass behind a jet bridge or a
  building (the gate orbit at Athens shows only a wall for 1.5 s). Sample the whole range at 1 fps
  (`fps=1,tile=8x3`) and cut around it.
- **Cut on motion.** Cut while the camera is moving, never on a pause. A cut from one moving shot
  to another with the same screen direction reads as one move.
- **Match cuts.** End shot A and start shot B with the aircraft at the same place and size in the
  frame (gate orbit on two aircraft at the same angle, a flyby leaving left into a chase entering
  left). This is the strongest transition and costs nothing.
- **Screen direction.** Keep the aircraft travelling the same way across consecutive shots (left
  to right, say) unless you mean to signal a change (outbound/inbound, a new chapter). Flip only
  through a head-on or tail-on shot.
- **Shot size variety.** Alternate wide (high orbit, crane), medium (flyby, chase) and close
  (engine, wing, gear). Two wides in a row read as one; two closes in a row lose the aircraft.
- **Light continuity.** Don't intercut night, sunset and noon in one sequence without a reason:
  group by light (day block, sunset block), and change light at a chapter or with the join on a
  big sound. Too-dark footage (night taxi) goes, even if it's the only taxi shot.
- **Cause, then effect.** A feature beat is the panel action (click, slider, paste), then the
  camera result. Cut from the panel at the moment of the click, or a few frames after it, to the
  move it starts.

## Montage structures

- **Cold open**: 4–5 of the most striking shots right after the intro card, no text, game sound only.
  Order them so each shot is more surprising than the last; end on the widest or most beautiful.
- **Feature beats**: kicker + line (PLAY · One click.), panel cause, sim effect, 2–4 supporting
  takes, each labelled with its take name.
- **Build-up**: shot lengths that shorten as a section nears its peak (6 → 4 → 3 → 2 s), then one
  long hero shot that lets it breathe.
- **Hero run**: the best 4–5 flight shots at golden hour, longest cuts of the film, no text but the
  take labels, ending on a wide.
- **Intro and outro: always, in every video, Shorts included** (user, 2026-12-16). The intro
  opens the video at 0:00, never after the cold open (the user: "not even at the beginning of the
  video"). Teasers, tutorials and showcases: the intro card (5 s) at 0:00, the outro card at the end.
  **Full flights**: the opener of `bookends.mjs`, a cold open of ≤ 15 s that ends on the title screen,
  and its end screen (`flight-cut.md`; the user asked for it on 2026-12-25). Shorts: the intro is
  a small line with the logo and name over the moving first shot for ≤ 1.6 s from 0:00 (a separate
  card would kill the 3 s cold open, `flight-cut.md`), and the outro is a vertical end card (logo, tagline, where to get it), 3–4 s.
- **Intro and outro joins** (the 2026-12 teaser v2 and v3 dipped and glitched here):
  - The shot before a card **does not fade its sound out**. The card's sound is the same recording
    continuing from the shot's out-point, unbroken, and fades out under the card. A fade-out on
    the shot plus a fade-in on the card reads as the sound stopping and restarting.
  - **Never hard-cut from a shot to an empty card background**: the card's elements fade in after
    it, so the first frames are a bare gradient, which reads as a glitch. Fade the shot to black
    (0.3–0.5 s) and fade the card up from black, or flash both through white on a hit. The intro
    card fades up from black at 0:00 and dips to black into the first shot.
  - **A card's sound stays inside the neighbouring shot's take** (its t0..t1 in
    `logs/<pass>.shots.jsonl`). The game sound jumps 10+ dB at every camera switch (cockpit ↔
    exterior), so a lead-in that reaches back past the previous take's end steps up under the
    card. The intro's lead-in starts after the last switch, with real silence before it; the outro's
    tail fades out before the take's own end. `switches()` in the template does this.
  - **Corrupt frames in the cards themselves**: the HTML renderer sometimes captured a half-drawn or
    blank frame (a one-frame blink in a title, a blocky frame in a card: the "glitch at 2:16").
    `graphic.mjs` now re-takes unsettled captures and re-shoots any frame that jumps away from both
    neighbours; check its output anyway (`edit-recipes.md`, Motion graphics).

A teaser follows intro card → cold open → 4–6 feature beats → hero run → outro card. At 4–10 s per
shot this lands near 2:30–3:00; at 2–3 s per shot near 1:15.

## Transitions: which, when

**No raw cuts.** Every join gets a soft transition. The user asked for "smooth transitions, no raw
transition" (2026-12 tutorial): hard cuts between UI shots and cards read as jumps. The default is
a short dissolve, `fade` over 0.4–0.5 s, with the sound crossfading over the same time. Join with
`scripts/xfade_join.py`. Each beat and card is rendered `handle` seconds past its timeline length,
and the next one fades in over that tail, so every item still starts at its planned time and the
voice cues stay put. Flight cuts and shorts get the same from `edit.mjs` and `short.mjs`, which
overlap the clips instead (what follows a camera take is the next camera). Anything other than the dissolve is punctuation and needs a reason.

| Join                                         | Use                                                                                                                                                                        |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Soft cut (`fade`, 0.4–0.5 s, sound crossfaded) | Every join by default (`xfade_join.py`). Short enough to keep the pace, long enough that nothing jumps.                                                                     |
| Match cut / cut on motion                    | Between two takes with the same screen direction or framing.                                                                                                               |
| Whip (`hblur`, 0.2–0.3 s)                    | Energy between two fast exterior shots moving the same way. Never on the panel.                                                                                            |
| Fade through white (`fadewhite`, 0.1–0.15 s) | A "flash" on a hard music hit, or into the hook's first shot. Once or twice per film.                                                                                      |
| Fade through black (`fadeblack`, 0.4–0.6 s)  | Into the outro card, between chapters, or day → night.                                                                                                                     |
| Zoom (`zoomin`, ≤ 0.3 s)                     | From the panel's ▶ into the move it starts. It dives into the centre of shot A, so the ▶ must be central (punch in on it first). Longer than 0.3 s it shows a flat colour. |
| Dissolve (`dissolve` / `fade`, 0.5–1 s)      | Time passing (taxi → hold short), or a calm ending. Never in a hook.                                                                                                       |
| Directional slide (`smoothleft` etc.)        | Matching the camera's motion when no match cut exists.                                                                                                                     |
| L-cut / J-cut (sound leads or trails)        | Smooths any cut: shot B's engines start under shot A's last second (J), or A's sound trails into B (L).                                                                    |

Avoid: `pixelize`, `radial`, `circleopen` and other novelty wipes in a cinematic piece; stacking
two transitions back to back; anything showier than the dissolve on every join.

## Effects and looks

- **Grade** the whole film the same way: a little contrast and saturation, a slight warm/cool
  split, a soft vignette. It hides the sim's flat look. Check sunset footage doesn't go orange.
- **Letterbox** (2.39:1 bars) for the hero run or a whole trailer: instant "film". Keep text and
  labels inside the picture, not on the bars.
- **Bloom** (soft glow) on sunset or sun-glint shots. Blend in RGB (`format=gbrp`), or the screen
  blend turns the picture purple.
- **Film grain**: very light (`noise=alls=4..6`). It also hides banding in skies.
- **Camera shake**: only on a "spotter" or ground shot, small (≤ 12 px). Never on an orbit:
  smoothness is the selling point.
- **Slow motion** (×0.5, `minterpolate` mci) on one hero moment (rotation, a close pass). Mci
  smears propellers and text: crop them out or use blend mode.
- **Speed ramp**: B-roll only, never a take the viewer must judge for smoothness, and never the
  panel. Keep each take real-time at least once.
- **Freeze frame + title**: hold the last frame 1–1.5 s under a chapter title.
- **Ken Burns** (slow zoom on a still) for a thumbnail frame or an end card background.
- **Punch-in**: a 6-frame 1.15× zoom on a hit, on sim footage only.
- **The product's own windows (the panel, App-Installer, any app) are never cropped or zoomed.**
  The user found close zooms on them unnecessary (2026-12 tutorial). Show the whole frame and lead
  the eye instead. Soften and dim everything around the window (`gblur=sigma=7`, brightness −0.16
  to −0.2, saturation 0.7–0.75), keep the window sharp, and draw a thin accent outline around it
  (2 px #5CB2FF plus a 5 px glow at 18 %). The recipe is "Window focus" in `edit-recipes.md`. This
  also mutes airline liveries parked behind the jet. Blur any personal detail in a window (a
  user name in a path, an email, an account): check every path the window prints, letter by
  letter, on a full-size frame.

## Text on screen

- One idea per title: a blue kicker (PLAY, SHAPE, SHARE) and one short white line.
- **One animation per element.** Two CSS animations on one element (an in and an out, both with
  `fill-mode: both`) fight: the out's backward fill wins and the text pops or blinks. Use one
  keyframes animation with percentages over the whole duration (in, hold, out).
- **Cards fade**, they don't slide: logo, name, tagline and facts fade in one after another
  (0.8 s each, staggered 0.2–0.3 s); the whole card fades out at the end.
- **Take labels** advertise the product: every sim shot carries its take's name (the preset's
  `title` exactly) in a small "TAKE · Name" chip, bottom-right, fading in after 0.15 s. Label only
  shipped presets; a custom take gets no preset name.
- Bottom-left for titles, bottom-right for take labels, top-right for the logo when used: never
  two in one corner.
- No airline or livery names in text. Name the aircraft model only in a credit line.

## Sound

- Game sound carries a teaser without music: engines, wind, the gear. Cut sound with the picture,
  with 40 ms fades, or J/L-cut it.
- Under a card, use the neighbouring shot's sound, unbroken across the cut: the card takes the
  same recording from the shot's out-point (outro) or up to the next shot's in-point (intro), and
  only the far side fades. No fade on the shot's side of that cut.
- Join the sound **decoded**, not by copying AAC with the concat demuxer: each AAC file carries
  encoder padding, so copied joins leave tiny gaps and clicks ("Non-monotonic DTS" in the log).
  `scripts/xfade_join.py` decodes every beat's PCM sound and crossfades it at each join.
- Music is either the user's own track or an original score from the music skill, never
  one picked off the web. Cut on its beats and let the transitions land on hits: a score lists
  them in its `music.json`. For a user's track, find them from `ffmpeg -af "ebur128"` peaks or a
  waveform.
- **Level each shot, then master with one fixed gain.** Game sound varies by 30 dB between shots
  (a high-altitude exterior near −55 dB, a take-off near −20). Give each beat a fixed gain to
  about −16 LUFS (`seg_gain()`, clamped to −8..+24 dB), carry the neighbouring shot's gain under a
  card, then master with one fixed gain to −14 LUFS and a peak limiter (`master()`). Don't use
  `loudnorm` on the cut: on a film this dynamic it falls back to dynamic mode and rides the level,
  which ramped the intro's sound up and made it jump.

## Check before hand-over

Frames at 10 % and 90 % of every beat (catches heads, tails and occlusions), every title at mid
life, the cards at 0.3 s / 1 s / end, a 5 fps strip across one title (catches blinking), the
scene list for any shot under 1 s, loudness, and silences.

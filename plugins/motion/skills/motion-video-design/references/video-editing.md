# Editing, transitions and pacing

For an MSFS product video, the editing rules of `media:studio` win over the defaults here: it asks for a
soft join at every cut and longer shots.

## Why cut

Walter Murch's order of priority for a cut: emotion (51 %), story (23 %), rhythm (10 %), eye trace (7 %),
the 2D plane of the screen (5 %), 3D space (4 %). When a cut can't have them all, give up from the bottom. A
cut is right when the viewer wants to see the next thing, and has finished with this one.

Each shot brings new information: a place, an action, a reaction, a scale. If two shots say the same, keep
the better one.

## Cuts and joins

| Join                                | What it is                               | Use it for                                                 | How                                                                     |
| ----------------------------------- | ---------------------------------------- | ---------------------------------------------------------- | ----------------------------------------------------------------------- |
| **Straight cut**                    | Nothing between                          | The default                                                | On a movement, a look, a word's end, a sound                            |
| **Cutting on action**               | A movement starts in A and ends in B     | Hiding the cut in a scene                                  | Cut in the first third to half; overlap 2–3 frames of the action        |
| **Match cut**                       | Same shape, position, colour or movement | Linking two ideas, a time jump                             | Overlay both frames; align the position and size to ~2–3 % of the frame |
| **J-cut**                           | B's sound starts before its picture      | Pulling into a new scene, dialogue                         | 6–24 frames ahead                                                       |
| **L-cut**                           | A's sound continues over B               | Reactions, B-roll, continuity                              | 12–48 frames after, faded                                               |
| **Jump cut**                        | Same shot, time removed                  | Energy, a talking head, compression                        | Clearly deliberate: repeated, or with a ≥ 20 % punch-in                 |
| **Smash cut**                       | Loud to silent, fast to still            | Shock, comedy                                              | Cut hard, sound included                                                |
| **Dissolve**                        | A and B overlap                          | Time passing, memory, a soft montage                       | 12–24 frames; both frames must compose together                         |
| **Dip to black / white**            | Through a colour                         | End of a chapter; black closes, white flashes or remembers | 8–16 frames each way; black needs a beat of rest                        |
| **Whip, wipe, morph, zoom-through** | A movement carries over the join         | High energy, when the movement exists on both sides        | Same direction and speed; blur; cut at the peak speed                   |

**Motivation test** for anything other than a cut: what in shot A starts the transition, and what in shot B
finishes it? If the answer is "the plug-in", use a cut. A transition used once is a statement, used three
times a style, and used on every join is wallpaper. Never let one hide a shot that is too long or in the
wrong place.

## Shot length and pacing

Length = time to _read_ the frame + time for its _event_ + the intended _feeling_. Wide and complex shots
need longer than close-ups. A repeat of a known shot needs less.

| Piece                        | Typical shot                                                 |
| ---------------------------- | ------------------------------------------------------------ |
| Vertical social, high energy | 0.8–2.5 s; hook readable in the first second, with sound off |
| Trailer, promo               | 1–4 s, with one or two shots of 5 s and more to breathe      |
| Product demo                 | 3–8 s: cause, action, result; hold ≥ 1 s on the result       |
| Narrative, documentary       | 3–10 s and more                                              |
| Montage                      | 0.5–3 s, following a curve, not a constant                   |

- **Vary it.** Pacing is the _change_ of length. 6-4-3-2-1 then a 7 s hold builds and releases; 2-2-2-2-2 is
  a slideshow.
- Draw the energy curve of the whole piece before cutting: hook, dip, rise, peak, rest. Put the longest hold
  after the peak.
- Shorten by removing shots, not by trimming all of them. A rushed viewer remembers nothing.
- Cut the picture without music first when there is a story to tell; music hides pacing problems.

## Building scenes and montages

- **Scene**: question → development → turn → out, before the answer goes stale. Enter late, leave early.
- **Classic coverage**: wide → medium → close → reaction. Reversed (detail → wide), it creates curiosity.
- **Montage**: choose one organising idea (progress, contrast, repetition, place, colour) and escalate it.
  Vary the size and the direction between neighbours; group by movement direction so each shot hands over to
  the next. Finish on a shot that shows what changed.
- **Between scenes**: change at least two of place, light, size, sound and pace, so that the viewer knows it
  is new.
- **Sound carries half the continuity.** Lay room tone under every join, 1–2-frame fades on audio cuts to
  avoid clicks, and let one sound bridge a visual jump.

## Speed ramps

Slow what must be seen (impact, expression, apex), speed up the travel to it. Ramp over 6–12 frames with
eased speed, not a step. Shoot or render at a high rate: usable slowdown = capture fps ÷ delivery fps (120 →
24 is 5×). Interpolated frames smear at edges, propellers and text: check them. The source used is the
_area_ under the speed curve, so recompute the out-point. Keep one real-time pass of anything the viewer
must judge.

## Music

**Read the track** before placing anything:

- Tempo: beat = 60 ÷ BPM s; bar (4/4) = 240 ÷ BPM s; phrase = usually 4 or 8 bars.
- Structure: intro, verse, build, drop or chorus, break, outro, with times. Mark downbeats, phrase starts,
  single hits, silences, and changes of instrument or intensity.
- Take these from the project file, from an analysis tool, or from the user. If you only have estimated
  times, say so: a grid that is 1 BPM off drifts half a second in a minute at 120.

| BPM | Beat    | Frames per beat at 24 | at 30 | at 60 | Bar    | 8 bars |
| --- | ------- | --------------------- | ----- | ----- | ------ | ------ |
| 80  | 0.750 s | 18                    | 22.5  | 45    | 3.00 s | 24.0 s |
| 90  | 0.667 s | 16                    | 20    | 40    | 2.67 s | 21.3 s |
| 100 | 0.600 s | 14.4                  | 18    | 36    | 2.40 s | 19.2 s |
| 120 | 0.500 s | 12                    | 15    | 30    | 2.00 s | 16.0 s |
| 128 | 0.469 s | 11.25                 | 14.1  | 28.1  | 1.88 s | 15.0 s |
| 140 | 0.429 s | 10.3                  | 12.9  | 25.7  | 1.71 s | 13.7 s |

When a beat isn't a whole number of frames, compute each hit from the start (`round(n × 60/BPM × fps)`),
never by adding rounded beats.

**Place events by level**: phrase change → scene or section change; downbeat → an important shot or title;
other beats → movement _inside_ the shot; off-beats and melody → secondary motion. The drop gets the hero
moment.

**Don't cut on every beat.** Sync about one cut in two or three, on the strong ones, and let the others
follow the action. Cut a beat early or late sometimes; hold through a bar before the peak. Constant sync
becomes predictable after two phrases, and then the hits stop hitting.

**What is aligned** is the _impact_ (the landing, the stop, the new frame), not the start of the ease. A
move that must land on frame 48 and lasts 10 frames starts at 38. For a cut on a beat, put the first frame
of the new shot on the beat or 1 frame before. Viewers tolerate sound slightly late better than sound early,
so if you must miss, let the picture lead.

## Text and safety

- Titles start after the cut has been read (4–8 frames), and leave before the next one. Reading time:
  `timing-and-easing.md`.
- Captions: at most two lines, about 15–17 characters per second, broken at a phrase.
- Never flash more than three times in a second (WCAG 2.3.1): check strobes, glitch effects and hard-cut
  montages of light and dark.

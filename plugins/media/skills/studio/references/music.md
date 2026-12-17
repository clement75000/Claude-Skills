# Music: an original score for the cut

`scripts/aerial.py` (the default) and `scripts/music.py` compose and synthesise a track for the
video you are cutting. It has the
cut's length, changes section on its moments, hits on its cuts and ends under the outro card.
Every note and drum comes from oscillators and noise in those files. Nothing is sampled,
downloaded or made by an AI model, so the track is original and the user's. It needs no licence,
and there is no catalogue recording for Content ID to match. The only other music allowed is a
track the user supplies. Never pick one off the web.

Run it with the venv's python (numpy is its one dependency, BSD):
`out/media/.venv/Scripts/python -m pip install numpy`, then `$VENV -I $K/scripts/aerial.py …` or
`$VENV -I $K/scripts/music.py …`.

## When

| Format                                  | Music by default                                                                                |
| --------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Teaser, quick showcase, B-roll reel     | Yes: it carries the pace. B-roll and wordless teasers are music-led (`--lead`).                 |
| Full showcase                           | Yes, as a bed, and leading in the 10–20 s music-led sections between features.                 |
| Shorts / TikTok / Reels                 | Yes: `aerial`, music-led, a hit on the hook's first cut and one on the end card.                |
| Highlight cut (flight footage)          | Yes: `aerial`, music-led, the game sound under it and up for the captain's voice.               |
| Tutorial, release announcement          | No: the voice and the UI lead. Only when the user asks (then `ambient` at energy 0–1, deep under). |
| Full flight cut                         | No: the game sound is the show. Only when the user asks.                                         |

## Aerial: the default score

`aerial.py` is the modern sound: wide, airy, spatial. Supersaw chords in add9 voicings through a
4.5 s stereo hall, side-chain pumping, a sub bass, a bell pluck through a ping-pong delay, a
formant "vocal chop" lead at energy 3, half-time drums with a big snare, wind and shimmer air,
reverse swells into the hits, sub drops on them, risers into energy climbs, and mid/side widening.
Use it for Shorts, highlights, teasers and showcases. The `music.py` moods below sound dated next
to it (the user's verdict on the first flight short, 2026-12): keep them for an explicit request
or a tutorial bed.

```json
{ "duration": 94.42, "key": "D major", "bpm": [100, 116], "prog": [5, 3, 0, 4], "rt60": 4.5,
  "sections": [{ "name": "hook", "at": 0, "energy": 2 }, { "name": "welcome", "at": 4.7, "energy": 1 },
               { "name": "takeoff", "at": 33.7, "energy": 3 }, { "name": "cruise", "at": 48.1, "energy": 1 },
               { "name": "callouts", "at": 77.9, "energy": 1 }, { "name": "rollout", "at": 83.9, "energy": 3 },
               { "name": "outro", "at": 88.9, "energy": 0 }],
  "hits": [{ "at": 4.7, "soft": true }, 33.7, 68.4, 83.9, 88.9], "end": "ring", "seed": 1 }
```

`prog` is scale degrees (0 = I; `[5, 3, 0, 4]` is vi–IV–I–V), `rt60` the hall's decay. Fields
otherwise as in the spec below. **Arrange it on the story, not on the cuts**: energy 1 under each
voice (the welcome PA, the cruise PA, the callouts) so the words sit in a gap, energy 3 on the
takeoff roll and the touchdown/rollout, 2 on the scenic montages, 0 under the outro card. A hit
on the rotation, on the touchdown and on the outro card; soft hits where a voice starts.

```sh
$VENV -I $K/scripts/aerial.py compose <project>/music/short/spec.json --out <project>/music/short/a --seed 1
$VENV -I $K/scripts/aerial.py mix <cut.mp4> <project>/music/short/a/music.wav --out <cut>-music.mp4 \
      --voice 78.1-83.9 --insert 272.8-280.2@4.9,1115.2-1118.6@29.0 --source <segment.game.mp4> \
      --mute 0-4.7,14.7-18.75 --game-under 7 --music-duck 10
```

**The mix is music-led.** As a bed 8–10 LU under, the music was "barely hearable, sometimes mixing
with the game sound" (the user). Instead the music sits at −16 LUFS and the game sound
`--game-under` 7 LU below it, so engines and wind texture it without fighting it; mastered to
−14 LUFS with a peak limiter.

**The captain's voice is the spine.** Real cabin announcements and callouts from the game sound
make a flight short feel real; use as many as fit.

- Find them with `speech.mjs` (whisper, offline) on the segment's game sound, and check every
  line: whisper invents text in engine noise (a landing PA that never happened). The times are
  coarse; use the refined `utterance` span.
- `--voice a-b` (cut time): where the cut's own picture carries the voice (the callouts over the
  real touchdown), the game sound comes up `--voice-up` 7 dB and the music ducks `--music-duck`
  10 dB, with 0.4 s ramps.
- `--insert a-b@d` with `--source`: a PA lifted from the source (a-b, source time) and laid at d
  in the cut, band-passed (170 Hz–7.5 kHz) and normalised to −15 LUFS, the music ducked under
  it. Lay it on a picture of the same phase (the welcome PA on the gate shots, "prepare for
  takeoff" on the lineup); a sentence may run over two or three shots.
- `--mute a-b`: drop the game sound 18 dB where a clip carries half a sentence of a PA that is
  not the one you are telling (a fragment reads as a mistake).
- **Verify by ear's proxy**: run `speech.mjs` on the finished mix. Every intended line must
  come back readable, and no stray fragment may appear. Then burn the lines in with
  `captions.mjs` (label "CAPTAIN", the quote) so they read without sound.

Make 2–3 candidates (seeds, or a minor key: `"key": "B minor"`), and give the user their paths
to listen to.

## music.py moods (dated; on request)

`music.py moods` lists each mood's layers at energy 0–3.

| Mood        | Feel                                                           | Use for                                           |
| ----------- | -------------------------------------------------------------- | ------------------------------------------------- |
| `cinematic` | minor, i–VI–III–VII; pads, low strings, ostinato, big toms     | showcases, teasers, golden-hour flights           |
| `uplifting` | major, I–V–vi–IV; pluck arpeggio, four on the floor            | releases (when asked), Shorts, sunny departures   |
| `ambient`   | major sevenths, slow; pads, piano                              | tutorials (when asked), cruise, night             |
| `driving`   | minor electronic pulse, side-chained bass                      | Shorts, fast montages, takeoff rolls              |
| `tension`   | drones, pulses, toms; resolves only at the end                 | weather, approaches, a "will it land" hook        |

Energy: 0 = pad (or drone) only; 1 = + harmony and a sparse melody; 2 = + bass, rhythm, toms or
drums; 3 = everything, with a lead line. Climb with the film: 1 under the intro, 2 through the
features, 3 for the hero montage, 0 under the outro card.

## The spec

```json
{ "duration": 62.0, "mood": "cinematic", "key": "D minor", "bpm": [84, 100],
  "sections": [{ "name": "intro", "at": 0, "energy": 1 }, { "name": "build", "at": 5, "energy": 2 },
               { "name": "hero", "at": 29.5, "energy": 3 }, { "name": "outro", "at": 56, "energy": 0 }],
  "hits": [5.0, 29.5, { "at": 41.2, "soft": true }, 56.0], "end": "ring", "seed": 1 }
```

- `duration`: the cut's length exactly (ffprobe, or the timeline's `end`).
- `sections`: where the energy changes, at the cuts that change the film's gear: the end of the
  intro card, the start of the hero montage, the outro card. Each section restarts the bar count on
  its `at`, so a section on a cut starts on the cut.
- `hits`: 3–8 big moments, not every cut. Each gets an impact exactly on its time with a riser into
  it. `"soft": true` is a cymbal and a kick, with no riser, for a smaller accent. The tempo is
  searched inside `bpm` to put the hits on beats. A hard hit still more than 60 ms off restarts
  the bar count on itself, so the music lands on the cut. `compose` prints each hit's error, and a
  soft hit over 60 ms is a warning: widen `bpm`, move the cut to the printed beat, or harden the
  hit. A section that should start on a hit needs the hit's exact time.
- `end`: `ring` (a last section at energy 0 holds the tonic chord and rings out under the card) or
  `fade` (it plays on and fades over the last 3 s).
- `key` and `bpm` are optional (each mood has its own). `seed` picks the variation: the melody,
  voicings, detune and noise.

Where the hits come from:
- a teaser built with `templates/teaser-build.py`: set `MUSIC` to a spec with the mood and
  sections (a section's `at` may be `"intro"`, the end of the intro card, or `"outro"`, the outro
  card). Its `music` step fills in `duration`, and the `hits` (the intro's end, each text's beat
  and the outro card) unless the spec lists its own;
- `music.py cuts <timeline.json | video>`: the beats of a timeline, or a video's shot changes by
  scene detection, with a spec skeleton. Keep the big moments only;
- an `edit.mjs` cut: `<out>.chapters.txt` (each phase is a candidate section).

## Compose, check, pick

```sh
$VENV -I $K/scripts/music.py compose <project>/music/spec.json --out <project>/music/a --seed 1
$VENV -I $K/scripts/music.py compose <project>/music/spec.json --out <project>/music/b --seed 2
```

A 60 s track renders in about 15 s. Each folder gets `music.wav` (48 kHz, about −16 LUFS, peaks
under −1.5 dBFS), `music.json` (bpm, bars, beats, sections, hits with their error) and two
pictures. **You can't hear it, so look at it**:
- `music-wave.png`: the energy climbs where the sections say, the hits are spikes, the ending
  decays to nothing, and there is no hole.
- `music-spectrum.png`: the low end is dense and the highs are sparse. Broadband red to the top for
  seconds outside a riser or cymbal means hiss, so try another seed.
- `music.json`: every hit within 60 ms.

Render 2–3 candidates (seeds, or two moods), and give the user their full paths **to listen to and
pick**. Taste by ear is theirs. Keep the chosen spec and seed in the package: they reproduce the
track exactly.

## Mix

Order: picture → music → narration → master.

```sh
$VENV -I $K/scripts/music.py mix <cut.mp4> <music/a/music.wav> [--under 8] [--duck 4] [--lead] [--at s]
```

- **Bed** (default): the music sits at a fixed level `--under` LU below the cut's own sound, and
  the cut's sound ducks it `--duck` dB more, so it fills the quiet shots and steps back for the
  engines. 8–10 LU under suits a bed. Go lower (`--under 12`) when the game sound is the selling
  point.
- **Music-led** (`--lead`): for B-roll and wordless teasers. The music sits at −16 LUFS and the
  game sound 6 LU under it, with no ducking.
- `--at`: start the music later (for example after a cold open).
- It masters to −14 LUFS with one fixed gain and a peak limiter, and copies the video, giving
  `<cut>-music.mp4`. With narration to follow, `narrate.py mix` on that file ducks the music and
  the game together under the voice.
- Check: the per-second RMS (`edit-recipes.md`, "Narration and sound") shows the music level in
  the quiet shots and under the loud ones, `silencedetect` finds no gap over 2 s, and the frames
  at each hit show the cut there.

**Cut on the music.** When the picture is still open, move cuts onto `music.json` beats (the
bar starts for big changes), and let the transitions land on hits.

## Credit

The track is the user's own, so no credit is needed. The package README says how it was made
(mood, seed, spec), so it can be made again. If the user wants a line in the description: "Music:
original score made for this video."

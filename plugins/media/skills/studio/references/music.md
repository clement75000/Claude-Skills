# Music: an original score for the cut

`scripts/music.py` composes and synthesises a track for the video you are cutting. It has the
cut's length, changes section on its moments, hits on its cuts and ends under the outro card.
Every note and drum comes from oscillators and noise in that file. Nothing is sampled,
downloaded or made by an AI model, so the track is original and the user's. It needs no licence,
and there is no catalogue recording for Content ID to match. The only other music allowed is a
track the user supplies. Never pick one off the web.

Run it with the venv's python (numpy is its one dependency, BSD):
`out/media/.venv/Scripts/python -m pip install numpy`, then `$VENV -I $K/scripts/music.py …`.

## When

| Format                                  | Music by default                                                                                |
| --------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Teaser, quick showcase, B-roll reel     | Yes: it carries the pace. B-roll and wordless teasers are music-led (`--lead`).                 |
| Full showcase                           | Yes, as a bed, and leading in the 10–20 s music-led sections between features.                 |
| Shorts / TikTok / Reels                 | Yes: `driving` or `uplifting`, a hit on the hook's first cut and one on the end card.           |
| Highlight cut (flight footage)          | Yes, as a bed under the game sound.                                                             |
| Tutorial, release announcement          | No: the voice and the UI lead. Only when the user asks (then `ambient` at energy 0–1, deep under). |
| Full flight cut                         | No: the game sound is the show. Only when the user asks.                                         |

## Moods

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

---
name: music
description: Composes original, licence-free music fitted to a video cut. Every sound is synthesised by its scripts (no samples, no download, no AI model), so the track is the user's and Content ID has nothing to match. By default it is natural, acoustic music meant to carry the listener: a modelled grand piano, string sections and soloists, harp, guitars, flute, horn and soft percussion in a concert hall, played with human timing and phrasing (piano-strings, pastoral, fingerstyle, celtic, soaring, folk, jazz, waltz). Electronic and band styles (synthwave, lo-fi, trap, house, techno, dnb, rock, funk…) only on request. It always renders short samples first, in contrasting styles, and composes a full track only from the sample the user picked. The track gets the cut's exact length, sections, hits on its big cuts and a ringing end, then a music-led or bed mix with voice ducking. Use when the user asks for music, a score, a soundtrack or a bed for a video, a teaser, a Short or a highlight, or to change its style.
argument-hint: '[sample | approve | compose | mix | styles] [spec.json | folder | video]'
---

# Music: samples first, then an original score for the cut

`M` = this skill's folder, `${CLAUDE_SKILL_DIR}`. Write it out in full in commands. Run every
command from the repository the user is in: paths are relative to the current folder.

The scripts compose and synthesise everything: `instruments.py` (the sound sources), `styles.py`
(the recipes), `score.py` (the composer); `acoustic.py` holds the natural instruments and the hall. Nothing is sampled, downloaded or made by an AI model,
so the track is original and the user's. It needs no licence, and Content ID has no catalogue
recording to match. **The only other music allowed is a track the user supplies, such as one
they downloaded from the YouTube Audio Library (below). Never download or pick one off the web
yourself.**

## The rule: no full track before an approved sample

**Never compose a full piece before the user has listened to a sample and picked it.** `score.py
compose` refuses to run without an `approved.json`, and only `score.py approve` writes one. Run
`approve` only after the user names the sample they want, in their own words, in this
conversation. Never pick or approve a sample for them, not even "the best one", and not to save
time. If they want changes, render new samples (another style, seed, key or override) and ask
again.

## The sound: natural first

The user wants music that sounds **natural, easy and pleasant to listen to, and carries the
listener away**, never the feel of electronic synth music (their verdict on a first rock sample,
2026-12: "too electronic"). So:

- Offer the **natural styles** by default: `sample` without `--styles` picks only from them. Offer an
  electronic or band style only when the user names one (or set `"electronic": true` in the
  sample spec).
- Their instruments are models of real ones (`acoustic.py`): a grand piano with stretched,
  beating partials, a hammer and a soundboard; string sections where every player has their own
  vibrato, drift and bow noise, through a violin or cello body; solo cello and violin with legato
  slides; harp and guitars as plucked strings with a body; a breathy flute; a warm horn; timpani,
  a soft cymbal, bodhran and shaker. The names `piano`, `strings`, `guitar`, `flute`, `horn` now
  mean these; the old synth versions are `synth-*`.
- They are **played, not sequenced**: timing a few ms off the grid, chords rolled, velocities that
  swell and fall with each four-bar phrase (`dynamics`), lyrical melodies that move by step in an
  arch and end on a held chord tone, legato between notes.
- They sit in a **concert hall** (early reflections, a tail whose highs die first), with no
  saturation, side-chain, drops or noise risers; a hit is a timpani stroke and a soft cymbal.

Rendering the natural styles is slower: about 1 to 1.5 s of computing per second of music.

## Setup

ffmpeg/ffprobe on PATH and Python with numpy (BSD), the only dependency. The media skills share
one venv:

```sh
python -m venv out/media/.venv
out/media/.venv/Scripts/python -m pip install numpy      # bin/python outside Windows
```

`$VENV` below is that venv's python (or `MEDIA_VENV_PY`). Always run it with `-I`.

| Job                                                             | Command                                                                                |
| --------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| The styles, by family, with their meter, tempo and feel         | `$VENV -I $M/scripts/score.py styles`                                                  |
| Samples (~15–25 s each) in contrasting styles                   | `$VENV -I $M/scripts/score.py sample [spec.json] --out <dir> [--styles a,b \| --n 4]`  |
| A short sample (e.g. 5 s: the full groove, then the ending)     | `… score.py sample --out <dir> --styles rock --seconds 5`                              |
| Record the user's pick                                          | `$VENV -I $M/scripts/score.py approve <dir>/<style>-s<seed>`                           |
| The full track, from the approved sample                        | `$VENV -I $M/scripts/score.py compose <spec.json> --approved <dir>/approved.json`      |
| A track the user downloaded: tempo, beats, bars                 | `$VENV -I $M/scripts/library.py analyse <track.mp3>`                                   |
| …fitted to the cut's length, with its licence and credit        | `$VENV -I $M/scripts/library.py fit <track.mp3> <spec.json> --out <dir> --licence …`   |
| Candidate hits from a video (scene cuts) or a timeline          | `$VENV -I $M/scripts/music.py cuts <video \| timeline.json> [--min 0.8]`               |
| Mix: music-led with voice ducking, inserts, mutes               | `$VENV -I $M/scripts/aerial.py mix <cut> <music.wav> --out <file> …`                   |
| Mix: bed under the cut's sound, or `--lead`                     | `$VENV -I $M/scripts/music.py mix <cut> <music.wav> [--under 8] [--duck 4] [--lead]`   |

## Workflow

1. **Listen to the brief.** What the video is, its mood, and any style the user names. Read
   `score.py styles`. When nothing is named, offer natural styles that contrast with each other
   (instruments, tempo, meter, colour), not variations of one sound.
2. **Samples.** Render 3–4 into `<project>/music/samples/`. Without `--styles`, `sample` takes
   natural styles from different families (seeded), plus the spec's `style` if it names one. With `--styles a,b,c`, they
   are yours; a style named twice gets two seeds. `--key` fixes the key. `sample` prints each
   sample's fingerprint and the distance between every pair: **under 1.0 means too alike**, so
   swap one for a style from another family. Read each `sample-wave.png` and
   `sample-spectrum.png` (checks below).
3. **Ask.** Give the user the full path of every `sample.wav`, each with its style and one line of
   feel, and ask which one to develop, or what to change. You can't hear them; they decide. Stop
   here until they answer.
4. **Refine** when they ask: another seed of the same style (`--styles house,house,house`), another
   key, or an override (below), as new samples. Ask again.
5. **Approve** the folder they picked: `score.py approve <folder>` writes `approved.json` beside it
   (style, seed, key, tempo, progression, override).
6. **Spec.** Once the cut's timeline is fixed: duration, sections, hits (below), and
   `"approved": "<dir>/approved.json"`.
7. **Compose** the full track. It keeps the sample's style, seed, key, progression and override,
   and a tempo within 4 bpm of the sample's (fitted to the hits). Check it (below).
8. **Mix** it under the cut, then check the mix.
9. **Record** the samples offered, the pick, the spec and the mix options (the studio's
   `05b-music.md`), so the track can be made again exactly.

## Styles

**Natural (the default):**

| Style           | Sound                                                                              |
| --------------- | ---------------------------------------------------------------------------------- |
| `piano-strings` | 4/4, 64–76 bpm: grand piano arpeggios, a string section swelling, a cello line, a violin above |
| `pastoral`      | 4/4, 76–90 bpm: rippling harp, a flute melody over strings, a horn answering, pizzicato bass |
| `fingerstyle`   | 4/4, 84–98 bpm: fingerpicked steel guitar, a cello singing, shaker and frame drum   |
| `celtic`        | 6/8: a whistle-like flute over harp and nylon guitar, bodhran, a fiddle             |
| `soaring`       | 4/4, 70–84 bpm: flowing cellos, high strings, horn melody, choir, timpani swells    |
| `folk`, `jazz`, `waltz` | strummed guitar and whistle; swing trio with vibes; 3/4 piano, music box and strings |

**Electronic and band (only when asked):**

| Family           | Styles                                                                      |
| ---------------- | --------------------------------------------------------------------------- |
| retro-electronic | `synthwave` (4/4, gated snare, analog pads, arps), `chiptune` (square waves, noise drums, dry) |
| hip-hop          | `lofi` (swung boom-bap, Rhodes 9ths, vinyl, tape wobble), `trap` (half-time, 808 slides, hat rolls) |
| dance            | `house` (four on the floor, offbeat bass, organ stabs), `techno` (rumble kick, acid line), `dnb` (170+, two-step breaks, reese, rain) |
| band             | `rock` (overdriven power chords, live kit, solo), `funk` (slap bass, scratch guitar, brass) |
| atmospheric      | `ambient` (60–72 bpm, lydian pads, choir, bells, wind, 6 s hall)            |
| world            | `afro` (12/8 bell pattern, congas, kalimba, marimba), `reggae` (one-drop, skank, dub echoes) |
| orchestral       | `epic` (hybrid trailer: taiko, braams), `tension` (ticking, spiccato, drones) |
| legacy           | `aerial` (aerial.py, the former default), `mood:cinematic`, `mood:uplifting`, `mood:ambient`, `mood:driving`, `mood:tension` (music.py) |

The `aerial` and `mood:*` engines sounded alike from one track to the next (the user's verdict,
2026-12). Offer them only when the user asks for that sound.

**Blending.** Any field of a style can be overridden from the spec's `override` (deep-merged), in a
sample spec, and the approval carries it into the full track:

```json
{ "style": "lofi", "override": { "kit": "808", "bpm": [84, 92], "swing": 0.15, "texture": "rain",
  "lead": { "inst": "flute", "min": 2, "oct": 5, "rhythm": "long", "scale": "penta" } } }
```

Fields: `meter` [beats, steps a beat], `bpm`, `keys` (a note and major, minor, dorian, phrygian,
lydian, mixolydian, harmonic minor, locrian), `progs` (scale degrees), `chords` (triad, 7, 9, add9,
sus2, sus4, power), `cpb` (chords a bar), `natural`, `dynamics` (phrase swell 0–0.4), `roll` (s between
the notes of a chord), `damp` (hall brightness), `kit`, `drums` (light, main and extra patterns for energy
1, 2 and 3), `fill`, `swing`, `swing8`, `human`, `pad`, `pad2`, `comp` (layers: pad, stab, strum,
arp, ostinato, waltz, jazz, generative, fingerpick; `wide`, `ring`, `attack`), `bass` (pattern, follow a
drum, or walk), `lead` and `counter` (`rhythm`: lyrical, long, flowing, …; `legato`), `rt60`, `wet`, `delay` (dotted8, quarter, dub), `texture` (vinyl, rain, wind, tape),
`sidechain`, `drop`, `master` (tilt, lowpass, sat, crush, wobble), `mix` (bus gains), `impact`
(orchestral, boom, braam, taiko, cymbal, chip, gentle), `riser` (cym-roll, timp-roll, noise,
reverse, snare-roll, chip, swell, none). The pattern syntax, instruments and kits are listed at the top of `styles.py` and
`instruments.py`.

## When a video gets music

| Format                                  | Music by default                                                                    |
| --------------------------------------- | ----------------------------------------------------------------------------------- |
| Teaser, quick showcase, B-roll reel     | Yes: it carries the pace. B-roll and wordless teasers are music-led.                |
| Full showcase                           | Yes, as a bed, and leading in the 10–20 s music-led sections between features.      |
| Shorts / TikTok / Reels                 | Yes, music-led, a hit on the hook's first cut and one on the end card.              |
| Highlight cut                           | Yes, music-led, the game sound under it and up for spoken lines.                    |
| Tutorial, release announcement          | No: the voice and the UI lead. Only when the user asks (then a calm style, deep under). |
| Full flight / gameplay cut              | No: the game sound is the show. Only when the user asks.                            |

## The spec

```json
{ "duration": 62.0,
  "sections": [{ "name": "intro", "at": 0, "energy": 1 }, { "name": "build", "at": 5, "energy": 2 },
               { "name": "hero", "at": 29.5, "energy": 3 }, { "name": "outro", "at": 56, "energy": 0 }],
  "hits": [5.0, 29.5, { "at": 41.2, "soft": true }, 56.0], "end": "ring",
  "approved": "out/media/<project>/music/samples/approved.json" }
```

- `duration`: the cut's length exactly (ffprobe, or the timeline's `end`).
- `sections`: where the energy changes, at the cuts that change the film's gear. Each section
  restarts the bar count on its `at`, so a section on a cut starts on the cut. **Arrange on the
  story**: energy 1 under spoken lines (the words sit in a gap), 3 on the climaxes, 2 on scenic
  montages, 0 under the outro card.
- `energy` 0–3: 0 = pad or drone only; 1 = + light groove and the accompaniment; 2 = + the full
  groove and bass; 3 = everything, with the lead and the extra percussion.
- `hits`: 3–8 big moments, not every cut. A hard hit gets the style's impact on its time and its
  riser into it (and, in styles with `drop`, a beat of silence before it). `"soft": true` is a
  cymbal. The tempo is searched to put hits on beats; one still over 60 ms off restarts the bar
  count on itself. `compose` prints each hit's error; widen `bpm`, move the cut to the printed
  beat, or harden the hit.
- `end`: `ring` (the last energy-0 section rings the tonic chord out under the card) or `fade`.

Where the hits come from: `music.py cuts <timeline.json | video>` (a timeline's beats, or a video's
shot changes, with a spec skeleton; keep the big moments), a cut's chapters file, or the studio's
`templates/teaser-build.py` `music` step, which fills in `duration` and `hits` itself.

## Check by eye

You can't hear it, so look. Each sample or track folder has its `.wav`, a `.json` and two pictures:

- `*-wave.png`: the energy climbs where the sections say, the hits are spikes, the ending decays
  to nothing, and there is no hole (except a `drop` beat before a hit).
- `*-spectrum.png`: the low end is dense and the highs sparse. Broadband red up to the top for
  seconds outside a riser or cymbal means hiss: try another seed or style.
- The `.json`: every hit within 60 ms; `stems` (dB per bus) with no bus far above the others
  (drums and bass are usually loudest, within ~6 dB of each other); `fingerprint`.

The fingerprint (onsets a second, spectral centroid, low and high shares, dynamics) and the
distances `sample` prints are a proxy for how different two pieces sound, not a verdict: the user's
ears decide.

After the mix: `ffmpeg -i <mix> -af silencedetect=noise=-45dB:d=2 -f null -` finds no gap over 2 s,
and the frames at each hit show the cut there. Log renders to a file and read its end; never pipe
them through `tail`/`head`.

**Cut on the music.** When the picture is still open, move cuts onto `music.json` beats (the bar
starts for big changes), and let transitions land on hits.

## Mix

Order: picture → music → narration (the studio's `narrate.py mix` ducks the music and the game
sound together under the voice) → master.

**Music-led** (Shorts, highlights, teasers): `aerial.py mix`. The music sits at −16 LUFS and the game
sound `--game-under` 7 LU below it, mastered to −14 LUFS with a peak limiter. A bed 8–10 LU under was
"barely hearable, sometimes mixing with the game sound" (the user).

```sh
$VENV -I $M/scripts/aerial.py mix <cut.mp4> <project>/music/full/music.wav --out <cut>-music.mp4 \
      --voice 78.1-83.9 --insert 272.8-280.2@4.9 --source <source.mp4> --mute 0-4.7 \
      --game-under 7 --music-duck 10
```

- `--voice a-b` (cut time): where the cut's own sound carries a voice, the game sound comes up
  `--voice-up` 7 dB and the music ducks `--music-duck` 10 dB, with 0.4 s ramps.
- `--insert a-b@d` with `--source`: a line lifted from the source (a-b, source time) and laid at d,
  band-passed and normalised to −15 LUFS, the music ducked under it.
- `--mute a-b`: the game sound down 18 dB where a clip carries half a sentence you are not telling.

**Bed** (showcases, tutorials when asked): `music.py mix`. The music sits `--under` LU below the
cut's sound and ducks `--duck` dB more under it; `--lead` makes it music-led without ducking;
`--at` starts it later.

Finding spoken lines, checking them after the mix and captioning them belong to the studio
(`speech.mjs`, `captions.mjs`, its `flight-cut.md`).

## A track from the YouTube Audio Library

The Audio Library (YouTube Studio > Audio Library, signed in to the user's channel) has no API:
neither this skill nor a script can browse or download it, and you must not try to automate the
user's signed-in YouTube session. What the skill does is help the user choose, then use what they
download:

1. **Help them search.** From the video's brief, suggest the Studio filters to try: genre (Cinematic,
   Ambient, Classical, Country & Folk…), mood (Inspirational, Calm, Happy, Dramatic…), a duration at
   least the cut's length, and the licence. Default to natural, acoustic tracks (see above).
2. **They listen and download**, in Studio. Picking a track there is their approval of it: the
   sample-first rule is met by their listening, so fit and mix it directly.
3. **Licence.** Ask what Studio shows for it and pass it to `fit`:
   - `standard` (YouTube Audio Library licence, no attribution): for videos on YouTube. Using it
     elsewhere (TikTok, Reels, X, Discord, flightsim.to) may not be allowed: tell the user, and
     for those platforms prefer a CC BY track or an original score.
   - `cc-by` (Creative Commons Attribution): any platform, with the credit Studio gives ("Copy
     attribution") in the description of every video that uses it. `fit` requires `--credit` and
     writes `credit.txt`; put it in the publish copy.
   - `own`: a track the user owns or licensed elsewhere. Note the terms in the package.
   Terms can change: the licence shown in Studio for that track, at download, is the one that
   counts. Never tell the user a track is cleared on your own judgement.
4. **Fit** it to the cut: `library.py fit <track> <spec.json> --out <project>/music/full --licence …`.
   A longer track loses one stretch from its middle and keeps its own intro and ending; a shorter
   one repeats a stretch of its middle. Each edit lands where the groove and the sound match best,
   with a crossfade, and reports its rhythm match: **under 0.6, warn the user and have them listen
   to the edit**, or use `--end fade` (no edit, a fade-out) or another `--start`. Tempo detection
   is reliable on music with a beat and can be wrong on free-flowing music; the edits do not
   depend on it.
5. **Mix** it like a score (`aerial.py mix` or `music.py mix`). Cut the picture on its bars
   (`music.json` lists them). Hits cannot be placed in a track: move the cuts onto its strong beats
   instead.

Audio Library tracks are known to Content ID as library music; a claim on one is usually released.
If a claim appears, the user disputes it in Studio with the licence.

## Credit

An original score is the user's own, so no credit is needed (a library track: see its licence
above). The package says how it was made (style,
seed, key, override, spec) so it can be made again. If the user wants a line in a description:
"Music: original score made for this video."

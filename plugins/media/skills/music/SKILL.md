---
name: music
description: Composes original, licence-free music fitted to a video cut, or finds Creative Commons tracks through free APIs (Openverse, Internet Archive, Commons, Jamendo) or the user and edits them to the cut with their credit. A score is synthesised by its scripts (no samples, no AI model), so it is the user's. By default it is natural, acoustic music meant to carry the listener: a modelled grand piano, strings, harp, guitars, flute, horn and soft percussion in a concert hall, played with human timing and phrasing (piano-strings, pastoral, fingerstyle, celtic, soaring, folk, jazz, waltz). Electronic and band styles (lo-fi, house, rock, funk…) only on request. It always offers short samples first and makes a full track only from the one the user picked: the cut's exact length, sections, hits on its big cuts, a ringing end, then a mix with voice ducking. Use when the user asks for music, a score, a soundtrack or a bed for a video, a teaser, a Short or a highlight, or to change its style.
argument-hint: '[sample | approve | compose | search | fit | mix | styles] [spec.json | folder | video | words]'
---

# Music: samples first, then an original score for the cut

`M` = this skill's folder, `${CLAUDE_SKILL_DIR}`. Write it out in full in commands. Run every
command from the repository the user is in: paths are relative to the current folder.

Two ways to music, both samples first:

- **An original score** (the default): the scripts compose and synthesise everything:
  `instruments.py` (the sound sources), `acoustic.py` (the natural instruments and the hall),
  `styles.py` (the recipes), `score.py` (the composer). Nothing is sampled or made by an AI model, so
  the track is the user's: no licence, no credit, and Content ID has nothing to match.
- **A library track** (`library.py`): Creative Commons music found on Openverse or the Internet
  Archive, or a track the user
  downloaded themselves (YouTube Audio Library…, in `in/media/` of their repository), fitted to the cut. Offer it when the user asks
  for "real" recorded music or a library track, or when no score sample pleased them.

Any other music is off limits: never take a track from anywhere else on the web, and never one
whose licence the script did not check or the user did not state.

## The rule: no full track before an approved sample

**Never compose a full piece before the user has listened to a sample and picked it.** `score.py
compose` refuses to run without an `approved.json`, and only `score.py approve` writes one. Run
`approve` only after the user names the sample they want, in their own words, in this
conversation. Never pick or approve a sample for them, not even "the best one", and not to save
time. If they want changes, render new samples (another style, seed, key or override) and ask
again.

**The one exception** is an app that runs these scripts by itself, when its user decided that the app
chooses the music, and its own instructions say so (Shorts Studio, decided on 1 January 2027). It may
approve a short sample itself, must let the user change the music afterwards, and never says that it
judged a sample by ear. In a conversation, the rule above always holds.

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

| Job                                                         | Command                                                                               |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| The styles, by family, with their meter, tempo and feel     | `$VENV -I $M/scripts/score.py styles`                                                 |
| Samples (~15–25 s each) in contrasting styles               | `$VENV -I $M/scripts/score.py sample [spec.json] --out <dir> [--styles a,b \| --n 4]` |
| A short sample (e.g. 5 s: the full groove, then the ending) | `… score.py sample --out <dir> --styles rock --seconds 5`                             |
| Record the user's pick                                      | `$VENV -I $M/scripts/score.py approve <dir>/<style>-s<seed>`                          |
| The full track, from the approved sample                    | `$VENV -I $M/scripts/score.py compose <spec.json> --approved <dir>/approved.json`     |
| Library tracks (CC BY, CC0, public domain) as samples       | `$VENV -I $M/scripts/library.py search "<words>" --out <dir> [spec.json] [--n 4]`     |
| Record the user's pick of a library track                   | `$VENV -I $M/scripts/library.py approve <dir>/<n>-<title>`                            |
| The picked track fitted to the cut, with its credit         | `$VENV -I $M/scripts/library.py fit <dir>/<n>-<title> <spec.json> --out <dir>`        |
| A track the user downloaded, fitted to the cut              | `$VENV -I $M/scripts/library.py fit <track.mp3> <spec.json> --out <dir> --licence …`  |
| Candidate hits from a video (scene cuts) or a timeline      | `$VENV -I $M/scripts/music.py cuts <video \| timeline.json> [--min 0.8]`              |
| Mix: music-led with voice ducking, inserts, mutes           | `$VENV -I $M/scripts/aerial.py mix <cut> <music.wav> --out <file> …`                  |
| The same, with sound effects                                | `… aerial.py mix <cut> <music.wav> --out <file> --sfx <sfx.json>`                     |
| Mix: bed under the cut's sound, or `--lead`                 | `$VENV -I $M/scripts/music.py mix <cut> <music.wav> [--under 8] [--duck 4] [--lead]`  |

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

| Style                   | Sound                                                                                          |
| ----------------------- | ---------------------------------------------------------------------------------------------- |
| `piano-strings`         | 4/4, 64–76 bpm: grand piano arpeggios, a string section swelling, a cello line, a violin above |
| `pastoral`              | 4/4, 76–90 bpm: rippling harp, a flute melody over strings, a horn answering, pizzicato bass   |
| `fingerstyle`           | 4/4, 84–98 bpm: fingerpicked steel guitar, a cello singing, shaker and frame drum              |
| `celtic`                | 6/8: a whistle-like flute over harp and nylon guitar, bodhran, a fiddle                        |
| `soaring`               | 4/4, 70–84 bpm: flowing cellos, high strings, horn melody, choir, timpani swells               |
| `folk`, `jazz`, `waltz` | strummed guitar and whistle; swing trio with vibes; 3/4 piano, music box and strings           |

**Electronic and band (only when asked):**

| Family           | Styles                                                                                                                                |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| retro-electronic | `synthwave` (4/4, gated snare, analog pads, arps), `chiptune` (square waves, noise drums, dry)                                        |
| hip-hop          | `lofi` (swung boom-bap, Rhodes 9ths, vinyl, tape wobble), `trap` (half-time, 808 slides, hat rolls)                                   |
| dance            | `house` (four on the floor, offbeat bass, organ stabs), `techno` (rumble kick, acid line), `dnb` (170+, two-step breaks, reese, rain) |
| band             | `rock` (overdriven power chords, live kit, solo), `funk` (slap bass, scratch guitar, brass)                                           |
| atmospheric      | `ambient` (60–72 bpm, lydian pads, choir, bells, wind, 6 s hall)                                                                      |
| world            | `afro` (12/8 bell pattern, congas, kalimba, marimba), `reggae` (one-drop, skank, dub echoes)                                          |
| orchestral       | `epic` (hybrid trailer: taiko, braams), `tension` (ticking, spiccato, drones)                                                         |

**Blending.** Any field of a style can be overridden from the spec's `override` (deep-merged), in a
sample spec, and the approval carries it into the full track:

```json
{
  "style": "lofi",
  "override": {
    "kit": "808",
    "bpm": [84, 92],
    "swing": 0.15,
    "texture": "rain",
    "lead": {
      "inst": "flute",
      "min": 2,
      "oct": 5,
      "rhythm": "long",
      "scale": "penta"
    }
  }
}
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

| Format                              | Music by default                                                                        |
| ----------------------------------- | --------------------------------------------------------------------------------------- |
| Teaser, quick showcase, B-roll reel | Yes: it carries the pace. B-roll and wordless teasers are music-led.                    |
| Full showcase                       | Yes, as a bed, and leading in the 10–20 s music-led sections between features.          |
| Shorts / TikTok / Reels             | Yes, music-led, a hit on the hook's first cut and one on the end card.                  |
| Highlight cut                       | Yes, music-led, the game sound under it and up for spoken lines.                        |
| Tutorial, release announcement      | No: the voice and the UI lead. Only when the user asks (then a calm style, deep under). |
| Full flight / gameplay cut          | No: the game sound is the show. Only when the user asks.                                |

## The spec

```json
{
  "duration": 62.0,
  "sections": [
    { "name": "intro", "at": 0, "energy": 1 },
    { "name": "build", "at": 5, "energy": 2 },
    { "name": "hero", "at": 29.5, "energy": 3 },
    { "name": "outro", "at": 56, "energy": 0 }
  ],
  "hits": [5.0, 29.5, { "at": 41.2, "soft": true }, 56.0],
  "end": "ring",
  "approved": "out/media/<project>/music/samples/approved.json"
}
```

- `duration`: the cut's length exactly (ffprobe, or the timeline's `end`).
- `sections`: where the energy changes, at the cuts that change the film's gear. Each section
  restarts the bar count on its `at`, so a section on a cut starts on the cut. **Arrange on the
  story**: energy 1 under spoken lines (the words sit in a gap), 3 on the climaxes, 2 on scenic
  montages, 0 under the outro card.
  **When the picture is locked, put every section on the bar grid** of the sample's tempo (a bar
  is 240/bpm s): a section that starts a fraction of a bar after a bar line leaves a stub bar
  (0.3 s at 90 bpm) and the music lurches there (the user heard it as "raw" and "weird" in a
  4-minute cut). Move the section to the nearest bar, within a bar of its cut, drop sections
  that don't change the energy, and put hits on beats. **Pin the tempo** with `"bpm": 90` (the
  grid's tempo) in the spec: left to search, it drifted to 93.2 and the grid no longer held.
  Check `music.json`: every interval in `bars` is a whole bar.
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
- `--sfx <sfx.json>`: sound effects at their time in the cut (format in `aerial.py`'s docstring; sim-pilot's
  `sounds.py place` writes it). An accent sits near the music, an ambience far under it, looped to its length;
  `gain` moves one, `dip` makes the music step back for it. Listen: neither may cover the engine.
- `--mute a-b`: the game sound down 18 dB where a clip carries half a sentence you are not telling.

**Bed** (showcases, tutorials when asked): `music.py mix`. The music sits `--under` LU below the
cut's sound and ducks `--duck` dB more under it; `--lead` makes it music-led without ducking;
`--at` starts it later.

Finding spoken lines, checking them after the mix and captioning them belong to the studio
(`speech.mjs`, `captions.mjs`, its `flight-cut.md`).

## A library track

`library.py search` asks four free public APIs and mixes their results:

- **Openverse** (openverse.org, WordPress's search of openly licensed media), which indexes Creative
  Commons music from Jamendo, Freesound, ccMixter and Wikimedia;
- **the Internet Archive** (archive.org), its `netlabels` collection: releases the labels put up
  themselves. `--community` adds its community audio collections, where anyone uploads and sets the
  licence: they hold real finds and also commercial records wrongly marked CC BY (a famous 1972
  album was among the first results of a test). Use it only when the user asks, and for each such
  track (marked `COMMUNITY UPLOAD`), open its landing page with them: the uploader must be the
  artist or their label, and a known commercial record is never cleared.
- **Wikimedia Commons** (no key): audio files of 30 s or more, often classical recordings, public
  domain or CC BY. Its API also limits heavy use; set `MUSIC_SKILL_UA` to a user agent with the
  user's contact if Wikimedia asks for one (never put their address in without their say).
- **Jamendo** (independent artists, a large catalogue): only with the user's own free client ID
  (devportal.jamendo.com) in `JAMENDO_CLIENT_ID`, else skipped. Only CC BY tracks whose artist
  allows downloads; most of Jamendo is NC, so expect few.

Left out on purpose: Freesound's API (free for non-commercial use only; Openverse covers its music),
ccMixter's (its server times out; Openverse covers it too), Pixabay (no music API), the Free Music
Archive (no public API).

`--from openverse,commons` (any of `openverse`, `archive`, `commons`, `jamendo`) narrows it. All keep only music whose licence lets an edited video use it on any platform, commercial use included: **CC BY,
CC0 and public domain only**. It leaves out NC (the user's videos promote add-ons), ND (cutting a
track to a cut and syncing it to a picture is an adaptation) and SA (the video would have to be
under CC BY-SA).

1. **Search** in English, from the brief: an instrument, a mood, a genre ("calm piano", "acoustic
   guitar folk", "orchestral uplifting"). It lists the usable results, then downloads 3–4 (one per
   creator, long enough for the cut, or `--pick 2,5` from the list) into `<project>/music/library/`
   with a 20 s `sample.wav` each and a `meta.json` (title, creator, licence, links, the credit).
2. **Ask**, as for score samples: the path of every `sample.wav`, its title, creator and licence.
   Stop until the user picks one; `library.py approve <folder>` only on their words. `fit` refuses
   a track without it.
3. **Fit** the picked folder to the cut: the licence and credit come from `meta.json`.
4. **Credit.** CC BY: `credit.txt` (title, creator, link, licence) goes in the description of every
   video that uses it, on every platform. CC0 and public domain need none.

Every provider lists what the uploaders declare. If the user doubts a track, open its `landing` page
from `meta.json` with them. Anonymous searches are limited to about 10 a day; with the user's own
Openverse API credentials (registered by them, at api.openverse.org, `/v1/auth_tokens/register/`)
in `OPENVERSE_CLIENT_ID` and `OPENVERSE_CLIENT_SECRET`, far more. Never register for them on any
provider. The files
come from the providers' hosts (Jamendo's storage, Freesound's CDN, upload.wikimedia.org, the
Internet Archive's data servers `*.archive.org`, where its downloads redirect), which must be
reachable too. When one provider fails or is rate-limited, the search goes on with the others.

**A track the user downloaded** (the YouTube Audio Library in YouTube Studio, which has no API and
needs their sign-in, so you cannot browse it; or any track they hold the rights to): their picking
it there is their approval. Suggest Studio's filters from the brief (genre, mood, a duration at
least the cut's, the licence), then fit it with the licence Studio shows: `standard` (YouTube
only; on other platforms prefer a CC BY track or a score), `cc-by` with `--credit` (Studio's "Copy
attribution"), `cc0`, or `own`. Never tell the user a track is cleared on your own judgement.

**Phrases first.** The automatic edit below matches the beat, not the melody: it once cut half a phrase into
another, and the user heard a glitch. For music with a tune, number the bars with `library.py analyse`,
find where its phrases start (most often every 8 bars), and name the stretches yourself: `fit …
--phrases "0-48,16-48,48-end"` joins only there. Choose them so that the total comes just under the cut's
length and the track keeps its own ending; a Short may start at a later phrase.

**No splice when the track is long enough** (user, 2026-12-26: "bad audio (music) arrangement at 10:10"). A
fixed `--start 46`, exact for an earlier cut, left the track 3.5 s short when the cut grew: `fit` repeated 15 s
and trimmed 11 s back out, two joins in the middle of a phrase, at a rhythm match of 1.0.
- Never keep a `--start` from an earlier length of the cut: work it out, `track length − bed length` to end with
  the track. `fit` now moves a start that is too late by itself, and says so.
- In a film with several tracks, only the last needs its own ending. A track that fades under the next one is
  one uncut stretch: `--end fade`, or a computed `--start`.
- After each fit, read `edits` in `music.json`. For each edit left, add the bed's place in the film to its
  time, listen there, and give the user those times. A good rhythm match does not prove a good join.

**How fit edits it otherwise.** A longer track loses one stretch from its middle and keeps its own intro and
ending; a shorter one repeats a stretch of its middle. Each edit lands where the groove and the
sound match best, with a crossfade, and reports its rhythm match: **under 0.6, warn the user and
have them listen to the edit**, or use `--end fade` (no edit, a fade-out) or another `--start`.
Tempo detection is reliable on music with a beat and can be wrong on free-flowing music; the edits
do not depend on it. Mix it like a score; hits cannot be placed in a track, so move the cuts onto
its strong beats (`music.json` lists its bars).

## Credit

An original score is the user's own, so no credit is needed (a library track: its licence, above). The package says how it was made (style,
seed, key, override, spec) so it can be made again. If the user wants a line in a description:
"Music: original score made for this video."

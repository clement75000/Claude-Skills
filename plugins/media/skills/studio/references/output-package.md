# The output package: templates

One file per item. Items 01–08 and 12's plan go in `<project>/package/`, the making-of. The copy
(items 09–13) goes in `<project>/publish/`, one file per media (`publish-layout.md`):
- 09–11 go in `youtube-<slug>.md`;
- 12's per-platform copy goes in `short-<slug>.md`;
- 13 goes in `social.md`.

For a video, write the `.json` of the same name: `publish.mjs --write` makes the `.md` from it.

Keep each one short: the readers are the user deciding and you editing. Facts come from the footage, the logs and the repo, never invented.

## 01-concept.md

Format and target length · platform(s) · a one-sentence promise ("After this, you'll …") ·
audience (simmers who film / screenshotters / streamers / add-on reviewers / existing users) ·
features shown, each checked against the README and roadmap (✅) · aircraft, airport, time of day,
weather · the hook (what the first 3 s show) · the emotional arc (curiosity → wow → "I want
this") · the CTA.

## 02-storyboard.md

| # | t | Picture (sim / panel / split / graphic) | Voice (gist) | On-screen text | Transition in | Purpose (teach / impress / value) |
Once the footage exists, add a frame grab per beat.

## 03-recording-plan.md

Passes in order. Per pass: the setup the user does (aircraft, airport, time, weather, FXAA, panel
open or closed, the sim UI hidden), what you run (shot list, panel clicks), what the user does
and when, and the expected length. After recording: ✓/✗ per shot, with the reason and the time
in `raw/`.

## 04-shot-director-plan.md

The shot list JSON, plus a table: shot · preset or custom take · phase/condition · the beat it feeds ·
role (hook / establishing / detail / hero / transition) · alternative.

## 05-narration.md

The script by beat with time targets, the total words and the estimated length at 140 wpm, the
voice and rate. Pronunciations to check: "A32NX" ("A-thirty-two-N-X"), ICAO codes, "SD1"
("S-D-one"). Then `narration.json` for narrate.py.

## 05b-music.md

The samples offered (`music/samples/<style>-s<seed>/`: style, key, bpm, one line of feel), which one
the user picked (`approved.json`), the sections and hits with their times in the cut (and the moment
each one marks), the full track's `music.json` (bpm, hit errors), and the mix (`--under` / `--lead`,
voice windows). See the music skill. Library sounds: each file, its licence and credit, and where each effect
plays (`sfx.json`).

## 06-editing-timeline.md

| t in | t out | Source (file @ in–out) | Layer (base / split / inset / graphic) | Transition | Speed | Audio (sim / voice / music, duck) | Graphic | Purpose |

## 07-motion-graphics.md

Each graphic: id · type (intro sting / outro / lower third / feature label / chapter title /
callout / transition graphic / version banner / release banner) · text · template · in/out ·
position · file.

## 08-thumbnails.md

Five candidates (templates A–E): concept, frame used, headline, score table, recommendation,
and the A/B set.

## 09 · titles (in `youtube-<slug>.md`): 10 variants, ≤ 100 characters, aim for ≤ 60

Mix the patterns: benefit ("Cinematic Camera Moves for Any Aircraft in MSFS"), how-to ("How to
Film Your Flights Like a Pro in MSFS 2024"), curiosity ("I Stopped Flying the Drone Camera"),
showcase ("Shot Director: A Film Crew in Your Toolbar"), number ("20 Camera Moves, One Click"),
release ("Shot Director 0.4: Share Your Moves"). Name "MSFS 2020 / 2024" where it helps search.
No all-caps titles, no false claims. Mark the recommended one.

## 10 · description (in `youtube-<slug>.md`)

≤ 5000 characters. The first two lines carry the hook and the keywords (they show above "more").
Then: download (the GitHub releases page of this repo, App-Installer, and the flightsim.to page
once it's live: ask the user for its URL), what it does (from the product page's text: see `product.md`), chapters
(`0:00 …`, each ≥ 10 s, from the final cut), aircraft, livery and scenery credits (ask the user;
never invent an author), "Free and open source (GPL-3.0)", the disclaimer ("Not affiliated with
Microsoft or Asobo Studio"), then 3 hashtags at the end. Write links in full, with no trailing
punctuation.

## 11 · SEO tags (in `youtube-<slug>.md`)

The YouTube tags field (≤ 500 characters, counting commas and quotes): the product, the feature,
the sim (msfs 2020, msfs 2024, microsoft flight simulator), camera terms (cinematic camera, drone
camera, flyby, replay, showcase camera), the aircraft, long-tail phrases. Plus 3–5 hashtags.

## 12-shorts-plan.md

2–4 Shorts from the same footage. For each: type, the story (question, turn, payoff), the hook (first 3 s), its one inside sequence (app or cockpit), beats with times in the
master, layout (full / stacked), on-screen text, the loop point, length, cover idea, title (≤ 100),
caption, tags and hashtags per platform (YouTube Shorts, TikTok with 3–5 hashtags, Reels with up
to 30, minding the 4:5 grid crop).

## 13 · social teasers (`social.md`)

- X / Bluesky: 2 posts ≤ 280 characters (a hook + link; a 6–10 s clip with no link in the
  body).
- Reddit (r/flightsim, r/MicrosoftFlightSim): a title and a short, plain body. Present it as the
  user's own project and follow each subreddit's self-promotion rules.
- Discord: 2–3 lines + link. Instagram / Facebook: a caption.
- A 6–10 s teaser clip spec (in/out from the master, vertical crop) and a 1200×630 link card
  (the thumbnail template at `--size 1200x630`).

## publish/README.md and package/README.md

`publish/README.md` is the index; its template is in `publish-layout.md`. `package/README.md` is the making-of: every plan file with one line each, the builders, and the
renders left in the project.

Between them they cover: the recommended title, thumbnail and Short · what the user must
do (upload, schedule, choose, listen to the music samples and pick one) · what you could not verify · how
the music was made (an original score from the music skill: style, seed, key, override, spec; no licence needed), or
the user's track and its terms.

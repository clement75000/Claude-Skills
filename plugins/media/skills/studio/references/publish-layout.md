# Project layout: publish/ holds what gets posted

Every project has the same tree, whatever its kind (planned piece, flight cut, release, Short).
The user opens `publish/` and finds everything to post, and nothing else: no candidates,
intermediates, logs or sources.

```
<project>/
  publish/                     what gets posted, and nothing else
    README.md                  the index: one row per media → its video, miniatures, copy file;
                               what to fill in before posting; the order; licences; not verified
    videos/                    the finals only: <slug>.mp4, subtitles <slug>.<lang>.srt
    miniatures/                <slug>-thumb-N-<concept>.jpg, <slug>-cover[-N-<concept>].png,
                               card-1200x630.(png|jpg), square-1080.png
    screenshots/               stills for store pages and galleries (flightsim.to), N-<what>.png
    youtube-<slug>.json        one file per video: everything needed to post it (below)
    youtube-<slug>.md          the same to read and paste, made from the .json
    short-<slug>.json, .md     highlight-<slug>.json, .md
    posted.json                what was posted, where and when: the app's, never yours to write
    social.md
    flightsim-to.md            when the piece feeds the add-on page
  package/                     the making-of: 01–08 plans and scoring, the miniatures' sources
                               (thumbnails/: specs, frames, HTML, masters, check/), README.md
  raw/ audio/ music/ review/ logs/ rejected/ and the cut folders (cut/, trailer/, shorts/…)
```

The three folders always exist, even when empty (a release with no screenshots). In that case
the README says so and why.

## Slugs and names

A slug names one published piece: `trailer`, `tutorial`, `showcase`, `flight-lfpg-lfll`,
`launch` (for a short), `s1-any-aircraft`. Use the same slug for its video, its miniatures and
its copy file:
- `videos/trailer.mp4`, `miniatures/trailer-thumb-1-launch.jpg` and `youtube-trailer.md`;
- `videos/short-s1-any-aircraft.mp4`, `miniatures/short-s1-any-aircraft-cover.png` and
  `short-s1-any-aircraft.md`.

Number the thumbnails as in `package/08-thumbnails.md`, so the scores can be found.

## One JSON file per video

Flight-Studio, Sim-Pilot and Shorts-Studio share this format. Write `<id>.json` for each video, where the id
is `youtube-<slug>`, `highlight-<slug>` or `short-<slug>`, then run `publish.mjs --write`. It measures the
video and makes `<id>.md`. Never write or change that `.md` by hand: change the `.json` and run it again.

The fields are in `publish-schema/video.schema.json`, and whole files in `publish-schema/examples/good/`:
start from one of those. Leave `sha256`, `seconds`, `width` and `height` out: `--write` fills them in.

- `source`: the app (`studio` when none asked for the kit) and the project's folder name.
- `youtube.title` is the one to post. `youtube.titles` is the choice, the best first.
- `youtube.description` is whole, with chapters, credits and hashtags. Captions have their hashtags too.
- `rights.platforms`: where the licences of all music, sounds and pictures in it let it be posted. Give no words for
  any other platform.
- `rights.credits`: what a licence asks for, word for word. The check looks for it in the description.
- `posts`: Reddit, Discord, X and the like, when they are about this one video.
- `notes`: the Test & compare set, when to post, licences, what you could not check.

`sha256` says which render the words were written for. When the check says the video is another one, read the words
against the new video, correct them, take `sha256` out and run `--write`.

A kit from before these files has only `.md` files, and stays valid. Don't convert it unless asked: its
texts may be posted already. `posted.json` (`publish-schema/posted.schema.json`) is kept apart, so that a kit made again
never loses it. A breaking change gets a new name, `publish/2`; fields nobody knows are kept.

## What each piece has

`package/` keeps only the plans and the scoring. `social.md` and `flightsim-to.md` are not about one video: write
those two by hand.

- **`youtube-<slug>`**, a long-form video:
  - the video and subtitle files;
  - the thumbnail pick and the Test & compare set;
  - YouTube settings (category, made for kids, altered or synthetic content);
  - licences;
  - the titles (10, the pick first);
  - the description, with chapters;
  - the tags and hashtags.

  These are items 9–11 of `output-package.md`.
- **`short-<slug>`**, a vertical short:
  - the video and the cover pick;
  - when to post it;
  - the YouTube Shorts title and description;
  - the TikTok caption, Instagram Reels caption and Facebook Reels caption;
  - the hashtags per platform.

  This is item 12.
- **`social.md`**: the X/Bluesky, Reddit, Discord and Instagram/Facebook posts, the clips to cut
  for them (in/out in `videos/…`) and the link card (item 13).
- **`flightsim-to.md`**: the upload notes (the file to upload, the page video, the cover, the
  gallery screenshots in upload order, the search keywords), then the page text to paste, whole.
  It's the only copy of that text: don't point to a file in the product repo. A later piece copies
  the newest one forward and updates it.
- A flight cut also has **`highlight-<slug>`** (see `flight-publish-kit.md`).

Placeholders the user fills in are written `[FLIGHTSIM.TO LINK]`, `[LIVERY CREDITS]` and so on, in
capitals between brackets. The check lists them, and README.md repeats them in "Before posting".

A video with a sound under the YouTube Audio Library's `standard` licence is for YouTube only: say so in
"Before posting" in README.md, naming the video and the sounds, in its `notes`, and
give it only `youtube` in `rights.platforms`.

## Building into it

The builds keep writing where they always do: `cut-narrated.mp4` in the project, miniatures in
`package/thumbnails/` with their `-check.png`. When a final is approved, **copy** it into
`publish/` under its slug name. Never point a build at `publish/`, because a re-render must not
silently replace a file the user may already have uploaded. After any rebuild, copy again.

```sh
node $K/scripts/publish.mjs <project> --init   # the tree (once, at the start of the project)
node $K/scripts/publish.mjs <project> --write  # each <id>.md from its <id>.json
node $K/scripts/publish.mjs <project>          # the gate before hand-over
```

The check fails on any of these:
- a missing folder or README;
- a stray file in `publish/`;
- a `.json` that breaks the schema, is about another render, or whose `.md` is not made from it;
- a copy file the README doesn't name;
- a path named in the copy that doesn't exist;
- a media file no copy file names;
- a wrong file type;
- a thumbnail that isn't a `.jpg` under 2 MB.

It lists the placeholders left as TODOs. Run it before handing over, and say what it lists.

## README.md (the index)

```markdown
# Publish: <product> <piece>

| Media | Video | Miniatures | Copy |
|---|---|---|---|
| YouTube: <piece> | `videos/<slug>.mp4` (12:45, 16:9) | `miniatures/<slug>-thumb-1…5.jpg` (main: 4-drone) | `youtube-<slug>.md` |
| Short: <name> | `videos/short-<slug>.mp4` (20 s) | `miniatures/short-<slug>-cover.png` | `short-<slug>.md` |
| X/Bluesky, Reddit, Discord, Instagram | clips cut from the video | `miniatures/card-1200x630.jpg` | `social.md` |

## Before posting (yours)   placeholders, credits to confirm, licence limits (e.g. no monetisation)
## Order                    which piece goes first, and the gaps between them
## Not verified
```

`package/README.md` is the making-of index:
- the plan files;
- the sources and the builders that rebuild each final;
- the renders left in the project folder (candidates, `-nologo` versions);
- a line that what to post is in `../publish/`.

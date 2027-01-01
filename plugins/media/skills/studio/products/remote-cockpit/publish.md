# Publishing templates

Fill every `<…>` from the project's facts (logs, OFP, the cut's chapters). Write each file into
`<project>/publish/`, one copy file per media (`references/publish-layout.md`). For a video the words go in its `.json`, and the `.md` is made from it. Facts only: never claim something the video does not show.

Common to every post:

- **Download**: https://flightsim.to/addon/120730/remote-cockpit-tablet-companion-for-the-flybywire-a32nx
- **Thanks**: the FlyByWire Simulations team (the A32NX), and the author of each livery shown, with
  its link (ask the user which livery; never guess an author's name).
- **Credits**: flight plan SimBrief; charts with their source (e.g. AIP France / SIA, Navigraph);
  scenery add-ons the user names.
- **Disclaimer**: "Remote Cockpit is a fan-made, free add-on. It is not affiliated with FlyByWire
  Simulations, Airbus, <airline>, Navigraph or Microsoft. For flight simulation only, not for
  real-world navigation."

## youtube-<slug>.md

```
TITLE (≤ 100 characters; app name first; < 70 is safer on mobile)
Remote Cockpit: <what the video shows> | <route or phase> | MSFS FlyByWire A32NX

DESCRIPTION (≤ 5000 characters; the first 2 lines show before "…more")
<One sentence: what the viewer sees, with Remote Cockpit named.>
<One sentence: real time / what is sped up.>

⬇️ Download Remote Cockpit (installer):
<download link>

📱 What Remote Cockpit does in this video
• <feature shown, in the order seen>

📋 Chapters
<final.chapters.txt, the first line at 0:00; ≥ 3 chapters, each ≥ 10 s>

✈️ Flight
<CALLSIGN> · <FROM> → <TO> · <aircraft>
Runway <rwy> · SID <sid> · <takeoff> · cruise <FL>

🙏 Thanks
• The FlyByWire Simulations team, for the A32NX.
• <livery author / livery name>: <link>

🛠️ Setup
<sim> · FlyByWire A32NX · Remote Cockpit
Flight plan: SimBrief · Charts: <source>

<disclaimer>

#MSFS #A32NX #FlightSimulator

TAGS (≤ 500 characters, comma-separated; app tags first)
remote cockpit, msfs tablet app, msfs companion app, flight sim tablet, efb, msfs, …
```

Thumbnails: a set of at least five designed ones (`thumb.mjs`, 1920×1080; see `references/flight-publish-kit.md`), each a different moment, inset and headline. The headline names the route or a place ("LFPG → LFLL /
FULL FLIGHT", "ATHENS / GATE B7"), never a flight phase and never a claim about what the tablet does; the app is identified by its name in
the sub line and the logo.

## highlight-<slug>.md (the highlight cut, `videos/highlight-<slug>.mp4`)

One file with everything to post the 60–120 s cut on its own:

- File facts (resolution, length, size) and where it fits: Reddit (≤ 15 min, 1 GB), X (≤ 2:20,
  512 MB), Discord with Nitro only (10 MB otherwise: post the link), LinkedIn, Facebook, a regular
  YouTube video. It is landscape: Shorts, TikTok and Reels get `short.mp4`.
- A timeline: `<highlight>.chapters.txt` with what the app does and which camera take follows.
- YouTube: title (≤ 100), description with the full-flight link, the download link, chapters,
  flight line, thanks, credits, disclaimer; tags; which `miniatures/highlight-<slug>-thumb-N-<concept>.jpg` is the main one.
- Reddit title + first comment, X post (≤ 280, links count 23), Discord/forum text,
  LinkedIn/Facebook text: each with the download link, thanks and the disclaimer.

## social.md: Reddit

Reddit hosts videos up to 15 min and 1 GB: post the **highlight cut** (`highlight.mp4`, 60–120 s),
and link the full video in a comment.

```
SUBREDDITS (read each one's rules before posting: self-promotion, flair, link-in-comment)
r/flightsim · r/MicrosoftFlightSim · r/flightsimulator · r/flybywire (if allowed)

TITLE (no clickbait, no all caps; say what it is and that it is yours)
I made a free tablet companion for the FBW A32NX: <what the clip shows> (<route>)

BODY / FIRST COMMENT
<2–3 sentences: what Remote Cockpit is, what the clip shows, that it is free.>
Full departure (15 min, real time): <YouTube link>
Download: <download link>
<Thanks line>
Happy to answer questions / take feedback.
```

## social.md: Discord, X, forums

```
DISCORD / FORUM (≤ 2000 characters)
<1 line hook> · <what is shown> · <download link> · <YouTube link> · <thanks>
Attach: `miniatures/card-1200x630.png` or the highlight clip.

X (≤ 280 characters including links, which count as 23)
<hook>. <route>, flown with Remote Cockpit, free tablet companion for the @FlyByWireSim A32NX.
<YouTube link>  #MSFS #A32NX
Attach: `miniatures/square-1080.png` or the highlight clip.
```

## flightsim-to.md (the add-on page)

- New gallery images: 3–6 stills (`frames.mjs`) in `screenshots/`, 1920×1080, app screen visible where it matters.
- "What's new" / description addition: one paragraph pointing to the video, the YouTube link.

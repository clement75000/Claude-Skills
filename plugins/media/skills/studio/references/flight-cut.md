# Flight cut: raw flight footage → final cut, highlight, vertical short

From the studio skill (`$K` = the skill folder; run the scripts from the product repo's root as
`node $K/scripts/<name>.mjs`). Written for Remote Cockpit flights recorded with the sim-session
skill; it works for any long flight video (OBS, ShadowPlay) through `import.mjs`. "The app" is the
product's own UI shown as an inset (Remote Cockpit's tablet app).

A **project** is a folder: a sim-session folder (`.data/sim-sessions/<date>/`, gitignored) or a new
one under the product's media folder (`products/<product>/product.md`). Everything made goes in it:
`segments/`, `edit/`, `assets/` (the charts, OFP screenshots), `edl.json`, `final.mp4`,
`highlight.mp4`, `package/`, and `publish/`: only what gets posted, in the tree of
`publish-layout.md`. The finals are copied there as `videos/<slug>.mp4`.

Never run `compose`/`edit` (NVENC) while sim-session is recording.

## Sources

- **sim-session take** (`video/<take>/{game.mkv, app.mkv, game.wav}`, `marks.jsonl`, `logs/`):
  `compose.mjs <session>` writes per take `segments/<take>.mp4` (preview: game 1920×1080 with its
  sound, the app at 576 px bottom right), and the layers the cut needs: `<take>.game.mp4` and
  `<take>.pip.mp4` (the inset alone, on the game's timeline). Re-run after recording more takes.
  **Sound dropouts**: when the PC is overloaded while recording (drone and external views, the
  climb, long flights), `game.wav` gets short runs of digital silence, heard in the cut as a
  stutter ("the sound lags"). compose fills them first (`dropouts.mjs`: each run of 4 ms–1.5 s
  gets the steady engine/wind sound just before it, crossfaded) into `game.fixed.wav`, prints how
  many and where, and builds the segments from it; the raw `game.wav` stays as recorded. Check a
  session with `node $K/scripts/dropouts.mjs <session>`. If a user hears it in a cut made from older
  segments, re-run compose, then every render (final, highlight, short).
  The take's log (`logs/<take>.log`: taps, pages, commands, milestones; times = seconds into the
  take, ~1 s after the segment's) is the map for the cut. `logs/<take>.shots.jsonl` holds the
  **best takes** (see §2).
- **Any other video**: `import.mjs <project> <video>` → `segments/<name>.game.mp4` (letterboxed to
  1920×1080, 30 fps, its own sound). With `--app` and `--app-offset`, also the inset layer. No log
  comes with it: ask the user what happens when, or watch the contact sheets.

## Find the story

Before writing an EDL, know the footage:

- `sheet.mjs` on `game.mkv` (or the imported segment): read the sheets for camera views, exterior
  shots (intro, outro, thumbnail background) and dead stretches.
- The log: phases from commands and milestones (brake, tug, engines, airborne, AP1), checklist
  pages, `WARNING` lines (cut around failures, or tell the user).
- **Best takes** (`logs/<take>.shots.jsonl`, written by sim-session from the pilot's camera actions;
  times are take seconds like the log, so segment time ≈ `t0`/`t1` + the take's shift): list them
  before writing the EDL.
  - `"keep": "must"`: a travelling plan the pilot played from CAM › VIEWS (gate orbit, crane
    reveal, flyby, tail chase…), or a Shot Director take they played to the end from its toolbar
    panel (`"kind": "shot-director"`, `preset` = its id). They set it up for the film, so it goes in the final cut
    **whole, in real time**, with its own clip if needed. edit.mjs refuses a cut that drops one,
    cuts into it or speeds it up (even in taxi), and slides the inset out over it in `auto`.
    Only the user can let one go: list its id (`"<seg>@<t0>"`, printed by the error) in
    `edl.dropShots`. They are the first choice for the intro and outro, the highlight cut, the
    short's `full` clips and the thumbnail background.
  - `"keep": "pick"`: a view the pilot chose on the CAM page (drone, an external quickview…).
    Prefer these over other footage for exterior shots. `cutShort` = a travelling plan they
    stopped early, and a Shot Director pick (`ended`: stopped, replaced, outOfRing…) one that
    ended early: use it only if it looks good.
- Facts for titles and copy: the app's OFP / briefing pages are in `app.mkv`: grab a frame
  (`frames.mjs`) to read the callsign, route, runway, SID, cruise level. Ask the user for
  anything not on screen (callsign wording, livery author and link, scenery add-ons; "no scenery"
  means default scenery, nothing to credit).
- Time bases: segment time ≈ log time − 1.5 s; `app.mkv` time = segment time − appOffset, where
  appOffset = (appStartMs − gameStartMs) / 1000 from `marks.jsonl` (≈ −1.3 s, so app ≈ log time).
- Not every step is in the log: MCDU typing in the sim leaves no taps. Find those on the sheets or
  frames of `game.mkv`, and check that each caption appears when its page is actually on screen.
- **A stretch the user wants out** ("cut where the plane loses the GPS track"): find it in the
  log first (autopilot mode changes, HDG pulled and pushed back to NAV, a leg the FMS flew wrong),
  then confirm on `app.mkv` frames: the app's status bar shows the leg, heading and modes every
  second. Cut from the last normal moment before it to the first one after it (aircraft back on
  the route), inside the same phase with a dissolve, and name the stretch in a comment in the EDL
  source; don't caption it in the video.
- **No manual drone moves.** Outside the travelling plans, the pilot flies the drone or free
  camera by hand to set up the next shot (after a plan "gives the camera back", between plans, the
  `DRONE` picks in shots.jsonl): jerky pans, the drone HUD (compass top left, bar at the bottom).
  None of it goes in any cut. A drone hold (camera still) is fine, and so are the pilot's head
  turns in the cockpit (looking out at a turn, down at the pedestal): they stay (the user's call). Before writing the EDL, measure
  motion per half second over every clip range with `ffmpeg -ss a -to b -i <seg>.game.mp4 -an -vf "fps=2,scale=192:108,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG" -f null -`;
  sustained runs above ~4 that are not inside a must best take are camera moves (one or two
  samples are a camera cut). Confirm each on a 1 fps contact sheet, then end the clip before the
  move or split the clip around it. Clip edges go on the camera cut (`<seg>.game.mp4.cuts.json`)
  or on the log time of the plan's start or end. Taxi clips at ×6 count too: a drone sweep there
  flashes past.

## The cut (`edit.mjs`)

Write `<project>/edl.json` (start from `$K/templates/edl.example.json`), check it with `--plan` (each clip's
length, phase, title, inset windows, the total, and `final.chapters.txt`), then encode.

Think of the viewer first: someone who has never flown an A320 must always know where the flight
is, what the app just did, and never feel the film rushing. The script enforces these rules:

- **Intro and outro are mandatory** (`edl.intro`, `edl.outro`: `seg`, `in`, `out`, `title`, `sub`).
  Intro: route, callsign, aircraft over an exterior shot (~10 s). Outro: a strong closing shot
  with the credits line; it adds the phases flown unless `"recap": false`. Both titles stay up for
  the whole shot, with no inset and no strip. Titles must never cover the aircraft: check a frame
  and set `"titleAt": "top" | "middle" | "bottom"` to put them in the empty sky or ground.
- **A full flight opens and closes on designed screens** (user, 2026-12-25: "more spectacular", "a
  dedicated intro and outro designed screen"). Copy `$K/templates/bookends.example.json` into the
  project and build both with `bookends.mjs`: look at the `--still` pictures first, then build
  (about 4 min, kept until the page changes) and paste the two EDL lines it prints
  (`"drawn": true`: `edit.mjs` adds no title of its own).
  - **Opener, 20–25 s**: 4–5 best takes of 2.5–4 s under wide-screen bars, then the title screen,
    where the aircraft flies the route on a map of the real coastlines (8.3 s). Vary them (flyby,
    from above, low pass, runway) and put the most striking one first.
  - **The first shot must be smooth.** The user saw at once that a head-on pass lagged (19 % repeated
    frames, held up to 3 in a row). The tool prints both numbers for every shot and warns from a
    hold of 3; a render can't repair it, so take another shot. Single repeats at an even pace pass.
  - **The title lands on the music's drop.** Take a track that builds up, find where its level jumps
    (RMS per 0.1 s), give that second as `opener.drop` and adjust the shots until the tool
    agrees. If the track comes back later in the film, start it from another build-up.
  - **Outro, 12–18 s**: YouTube's end screen covers the last 5–20 s. Its video element goes over the
    framed picture, Subscribe under it; the frame shows the flight, so nothing looks empty without
    them. End the last track on its final chord about 3 s before the end, not in silence.
  - Leave out shots with the sim's toolbar arrow or a view change in them, and check that no label
    sits on an island (`"label"` moves it).
- **Real time, no fast-forward — except taxi.** `speed` > 1 outside a taxi clip is refused. Cut the
  dead time out instead (split the clip around the wait). Taxi straights ×4–×6, with a `» ×6`
  badge. Full cut: aim for 12–15 min; the cruise gets only a few minutes (a few cockpit and
  exterior views, the app at work), but preparation steps the user cares about (the full MCDU
  setup: INIT, fuel, departure, PERF, F-PLN review) stay complete even if the cut runs longer.
- **The phase, always on screen.** Each clip has a `phase` (carried over); the first clip of a
  phase gets a lower-third title (the phase name, or `title`; `"title": ""` for none) and a `sub`
  with what the app did and the key numbers. The progress strip top left shows `n/N PHASE` and one
  bar per phase; `edl.phases` fixes the list, `"progress": false` hides it.
- **Explain** with `notes` (`[{ "at": <segment s>, "text", "for": 4 }]`): short captions under the
  strip where the picture alone does not say it, one every 20–40 s.
- **Joins**: never a raw cut (`editing.md`). `edit.mjs` dissolves every join inside a phase
  (`edl.transition`, 0.5 s), dips to black between phases and around the intro and outro
  (`edl.phaseTransition`, 0.8 s), and crossfades the sound. A camera change inside a clip is a join
  too. Clips overlap, so each join shortens the film by its length: place music and effects from
  the `at` times `--plan` prints, never by adding up clip lengths. Not every camera change is
  found (two similar skies, the sim's quick sweep to another cockpit view): look at the change
  frame by frame and list it in `edl.cuts` (`add`; `skip` for a head movement taken for a cut).
  A shot where the camera passes through an object (walk-around, crane) flashes it: start the clip
  after it.
- **The app inset shows while the app is used, and only then.** `"pip": "auto"` reads the log
  (`pressed`, `checklist`, `page`, `tap`, `input`, `key`), slides in 2.5 s before each use and out
  4 s after; gaps under 12 s keep it up, it stays ≥ 6 s, and never slides out-and-in across a cut.
  `"on"` for a whole clip (taxi with the map following), `"off"` where it covers the action
  (takeoff roll, exterior shots). Leave `auto` unless the clip has a reason.
- **The inset never hides the aircraft.** In outside views (sky at the top, no dark cockpit
  panel at the bottom) where bottom-right holds the subject (busy with detail), edit.mjs moves the
  inset to the emptiest allowed corner, usually top-right in the sky; cockpit shots keep it
  bottom-right, and it does not jump corners across a cut without a big gain. `--plan` prints the
  corner per clip. Override with `"pipAt": "br" | "bl" | "tr"` and shrink it with `"pipSize"`
  (px, default 576). Bottom-left is never used under a lower-third title; top-right not with
  `"logo": true`. Check the exterior shots' frames after the render: at the gate and in the
  pushback the aircraft often fills the lower right and the automatic corner still lands on the
  nose or the tug; `"pipSize": 420` in br usually clears it.
- **Documents** (OFP, SID, airport chart): `"still": { "file": "assets/…png", "crop", "from",
"to" }` shows them centred over the dimmed picture, sound going on. A PDF becomes a PNG first
  (`charts.mjs picture <pdf> assets/plain/<name>.png`; `fetch` below does it too). Put each where the
  flight uses it: OFP in Planning, SID when the departure is loaded, airport chart at Taxi, then
  every arrival chart in order (STAR in Descent; initial/RNAV approach and the final ILS chart in
  Approach), the aerodrome and parking charts at Taxi in. Don't skip one: the user names them.
  - **Find the charts yourself, gate to gate**, when the user gives none (or one for another runway):
    1. *What was flown*: both airports, the runways, SID, STAR, approach and stands. Read them off the footage
       (the app's F-PLN page or the MCDU once the plan is final, the ND in the descent, the painted runway
       numbers) and the log. Not off SimBrief alone: the arrival is often changed in flight.
    2. *Where the charts are*: only the official AIP of the country (the national air navigation service, or the
       FAA's d-TPP), which is free to read. Search "<country> eAIP <ICAO> AD 2" and open the page that lists the
       airport's charts by title. Never Navigraph or Jeppesen, a pirate copy, or a page behind a sign-in.
    3. *Which ones*: departure stand or ground chart, the SID that names the procedure and the runway, the STAR, the
       approach chart of the runway (ILS Y and ILS Z are two charts), the arrival ground chart. When the list does
       not say which sheet has the procedure, take the two or three that may, look, and delete the others.
    4. `charts.mjs fetch <project> <list.json>`, names `<airport>-<kind>` (`gcts-star`). Look at each
       picture: the airport, the runway and the procedure's name must be printed on it. A PDF may have several
       pages: `"page"` picks one.
    5. Credit each source in the publish copy ("Charts: AIP España (ENAIRE)"). Say which chart could not be found
       (a site may be down): the user can give that one. Never put in another runway's chart instead.
  - A still is scaled to fit 1720×1000 and centred; it can land on the progress strip (top left,
    to y≈150 with a caption) or the logo. To move it, make a PNG with a transparent margin (ffmpeg
    `color=c=black@0` canvas + `overlay`) so the chart sits where you want: e.g. a 3440×2000
    canvas maps 2:1 onto the 1720×1000 box at (100, 40) in the frame.
  - Portrait charts whose map labels run sideways (DFS/AIP Germany SIDs): rotate them to
    landscape (`transpose=1`) so the routes read straight and the chart fills the frame.
  - Keep a caption short enough not to run into the still; check the frame.
  - **Every chart is drawn on before it goes in** (user, 2026-12-26: "the flight path is not drawn",
    on a STAR and an ILS chart, while the SID of the same cut had it). Use `chart.mjs`, for all of them:
    - **The flown route, in green, on every SID, STAR and approach chart**, up to the runway: on a STAR
      that stops at the IAF, go on along the approach to the threshold.
    - **A red ring round the landing runway, on every chart that shows it**: STAR, approach and the
      arrival airport's ground chart. Not on the departure airport's charts.
    - Take the waypoints from the plan that was flown, not from the first one loaded: the app's F-PLN
      page once it reads "this is the aircraft MCDU plan", or the MCDU. The arrival is often changed at
      the gate (this one: STAR ORTI2X in the OFP, ORTI1G flown). Check it against the app's map or the
      ND in the descent; a direct-to skips points.
    - `chart.mjs grid <chart> W:H:X:Y --scale 3` gives each point's pixels. Write
      `assets/<chart>.chart.json`, keep the plain chart in `assets/plain/`, draw, then look at the
      crop: dots on the waypoints, the ring round the right runway, headings still readable.
    - `edit.mjs --plan` prints `chart not drawn` for each one forgotten. None may be left; `"chart": false` in the
      `still` is for a picture with nothing to draw (a flight plan, a departure stand chart).
- **Brand**: `"logo": true` puts the logo small, top right, on every clip but intro and outro.
- `ambient`: a take whose sound fills takes recorded without sound.
- **No shot under a second.** A camera change just inside a clip's in or out point (or two close
  together) flashes a shot nobody can read. edit.mjs splits every clip at the simulator's camera
  changes (scene detection on `segments/<seg>.game.mp4`, once, cached in `<file>.cuts.json`) and
  cuts out each shot shorter than `edl.minShot` (1 s on screen, after speed); an edge that runs
  straight into the next clip of the same segment is not a cut. `--plan` lists what it cut. The
  short trims each clip to its longest shot. Intro and outro keep their longest shot.
- **No long silence.** Walk-arounds, crane reveals and high orbits are often near silent. Find
  silences in the render (`ffmpeg -i final.mp4 -af silencedetect=noise=-45dB:d=2 -f null -`), then
  give those clips an ambience bed: `edl.beds` names a few seconds of steady, clean sound from the
  same take (apron at the gate, wind and engines in flight, the arrival apron; measure RMS per
  second with `astats` and pick a stretch with no voice, click or camera change) with a `gain` in
  dB that sits ~10 dB under the scene's normal level, and the clip says `"bed": "<name>"` (or
  `{ "name", "gain" }`). The bed is looped with 2 s crossfades, ducked by the clip's own sound
  (sidechain), and runs on across the joins. Re-run silencedetect after the render: what remains
  should be under 2 s.

Check frames before handing over (`ffmpeg -ss <t> -i final.mp4 -frames:v 1 x.png`): the intro, a
phase title with the strip, a caption, a still, the inset up and hidden, the outro. If
`final.mp4` is open in a player the final join fails ("Permission denied"): write `--out
final-v2.mp4` (if every clip already encoded, just re-run the concat of `edit/list.txt`, but only
if no other cut, e.g. the highlight, was rendered since: they share `edit/`).
Never pipe the render through `tail`/`head`: an ffmpeg error vanishes. Log to a file and read its
end (`… > render.log 2>&1; echo "exit $?" >> render.log`). Text in titles, captions and cards is
written literally (`%` and `\` are escaped for drawtext). The video titles' font (Bahnschrift) has
no arrow: "ATHENS → CORFU" prints a box, so write "ATHENS – CORFU" in edit.mjs titles and
captions. Miniatures (`thumb.mjs`) use Segoe UI Black, whose arrow is a thin fallback: write "TO"
there too.

- **A failed join loses the clips.** If the final's join fails and another cut was rendered
  since (the highlight, the short's parts live elsewhere), `edit/` holds that cut's clips: render
  the final again in full, to `final-v2.mp4` if `final.mp4` is still open. Render cuts one after
  another, each to its end, and check each log's `exit` line.
- **Every re-render moves the chapters.** After any change to the final (a cut, a shot removed),
  copy the new `<out>.chapters.txt` times into `youtube-<slug>.md` and check the other copy files for the
  old length; the copy names the file to upload when it is not `final.mp4`.
- **Size is expected.** The cut is H.264 at constant quality (NVENC `-cq 21`), about 8–9 Mbps at
  1080p30, so ~1.9 GB for 30 min: the right master for YouTube (which recommends ~8 Mbps and
  re-encodes anyway). For Reddit (1 GB) post the highlight; for a lighter full copy, re-encode the
  final in HEVC (`hevc_nvenc`, about half the size at the same look) rather than cutting quality
  before YouTube does.

**Highlight cut** (Reddit, Discord, X, Shorts): a second EDL, `edl-highlight.json` →
`--out highlight.mp4`, 60–120 s: intro (5 s), 4–6 moments where the app visibly does something
(inset on), the takeoff, outro (5 s). **Plenty of camera takes**: each phase gets ~5 s of one of
the travelling plans the pilot played (crane reveal, gate orbit, taxi follow, high arc on the
runway, air flyby, head-on pass…), cut next to that phase's app moment with the inset off. Pick
the best 5 s of each plan on a 1 fps sheet. These are excerpts, so the plans stay in `dropShots`;
shorten the app moments (8 s is enough) to make room rather than going past 120 s. A near-silent
excerpt (crane, orbit) gets a `bed`. Then score it like the short (below): a music-led score from the music skill (samples
first), with the captain's announcements as inserts and captions (the music skill) →
`highlight-music.mp4`. The full cut gets music only when the user
asks.

**Vertical short** (YouTube Shorts, TikTok, Reels): `short.json` → `short.mjs` → `short.mp4`,
1080×1920, a 0.3 s dissolve at every join (`transition`). It must be **spectacular**: the first short of a flight that was mostly
cockpit and app was turned down ("more external view, less cockpit/app view"). What worked, the
user's rules after two rounds:

- **It tells a story** (user, 2026-12-25: "make them a stories"): a question, a turn, a payoff, in
  30–60 s ("Why is this A320 going the wrong way?" → the taxiway joins too far along → it turns
  around by the sea and takes off). Not a list of highlights. Every caption moves the story on, and
  every one is true: check it against the log, the app's screen and the chart.
- **The first 3 seconds catch the viewer** (user, 2026-12-26): a cold open of **two** shots of
  ~2 s, the most dramatic exteriors of the flight, with movement in both.
  - They may come from later in the flight. The rest is chronological.
  - The two shots contrast (still fan / spinning fan, empty ocean / low over the houses).
  - The question is on screen from **frame 0**, in big type: a white line and a yellow line
    that slams in at ~0.3 s; the second shot answers or sharpens it. No calm title, no route name.
  - The logo and name are a small line at the top for ≤ 1.6 s. They never delay the question.
  - The music starts at full power, on a downbeat of its strongest section, and plays on as **one
    uncut stretch** of the track to the final fade. Never splice two sections or drop the music out
    after the cold open: the user heard it as a "bad music arrangement at 00:03" (2026-12-26).
  - Neither shot may stutter: a picture held 3 frames or more reads as lag.
- **Only one inside sequence per short** (user, 2026-12-26: "only one remote cockpit app or cockpit
  camera sequence by short"). The app and the cockpit camera count together: one unbroken
  sequence, 4–9 s, at the moment it matters most. Everything else is exterior. A `split` clip
  shows the cockpit and the app together, so it gives both in that one sequence. Mark a cockpit
  view shown as a `full` clip with `"inside": true`; `short.mjs` refuses a second sequence.
  If the story seems to need two, tell the other step with a caption over an exterior.
  Never put it right after the cold open ("coming too soon", the user): show at least one exterior
  of 4 s or more first. Best is a **brief** (~4 s) `split` whose game half is itself an external view:
  look in the take's inputs log for app taps made while an outside camera was running.
- **4–6 s per shot after the cold open.** 2–3 s cuts were "too short" (the user): each shot holds
  long enough to see the movement. One clip per step, chronological, never two from the same take
  back to back, unless it is one continuous movement. A voice-led short (below) can run to ~90 s.
- The closing shot is a calm exterior, then the outro card.
- **The captain's voice is the spine** (the music skill, Aerial): the welcome PA on the gate shots,
  "arm doors and cross-check" on the push, "prepare for takeoff" on the lineup, the cruise PA over
  the cruise, "prepare the cabin for arrival" on the descent, the "50, 40, 30, 20, retard"
  callouts over the real touchdown (that clip's own sound, `--voice`). Find them with
  `speech.mjs`, lay them with `aerial.py mix --insert`, mute the half-sentences other clips carry
  (`--mute`), and burn them in with `captions.mjs` (label "CAPTAIN" or "A320 CALLOUTS", the exact
  quote, on screen for the whole line). Plan the clip order so each voice falls on its phase's
  picture.
- **The score is music-led** (the music skill), arranged on the voices: energy 1 under them, 3 on
  the takeoff and the rollout, a hit on the hook's first cut, the rotation, the touchdown and the
  outro. Samples in 3–4 contrasting styles first; the full score only from the one the user picks.
- **The aircraft is never cut by the frame.** In an exterior view the viewer sees the whole
  aircraft, wingtip to wingtip, fin to wheels, with air around it: a 9:16 column blindly cut out
  of a 16:9 side view loses both wings. So every `full` clip is framed by its `"subject"`, the
  aircraft's box in source pixels over the whole clip: run `short.mjs grid <project> <short.json>`,
  Read each `edit/short/grid-NN.png` (frames at 10, 50 and 90 % with a 100 px grid) and write the
  box that holds the aircraft in all three. `short.mjs` then centres a 9:16 column on it when it
  fits with a margin (≤ 86 % of the window), or shows a wider window as a band across the middle
  over a blurred fill (a side view, a wide aircraft, a pass across the frame). A clip without a
  subject is refused. Run `grid` again: the white window must hold the green box on every frame,
  with space around it. A clip where the aircraft runs off the source frame itself (enters,
  leaves, a camera too close) is trimmed to where it is whole, or replaced; a clip where the
  aircraft fills only a band of a wide shot is better as a column on a tighter take.
- **Check before handing over**: frames at 10 % and 90 % of every clip (the aircraft whole in
  every exterior), `speech.mjs` on the
  finished mix (every line readable, no stray PA fragment), no silence over 2 s.
- `"layout": "split"` where the app is used: a yellow `label` (phase · key fact) and one or two
  white `text` lines, the game at 1080×640, the full `app.mkv` below it at 920 px, the logo
  under it.
- **Words on a `full` clip**: the opening shot has a `title` with its `sub` at the top. Every other
  shot has a caption at the lower left: a small `label` in the accent colour (where, when, or a key
  fact: "MADEIRA TO TENERIFE") and a `text` of one or two lines of about 16 letters ("One runway,\n
  somewhere ahead"). `short-caption.mjs` draws it over a dark gradient that hides the edge of the
  band; a longer one is set smaller. `"accent"` in the spec sets its colour.
- Text stays out of the platform overlays (top 130 px, bottom ~330 px, right-hand buttons):
  captions end 350 px above the bottom.
- Its copy goes in `publish/short-<slug>.md`: title ≤ 100, caption with credits, then a **Tags**
  section: the YouTube tags field (≤ 500 characters, multi-word tags count their quotes), 5
  TikTok hashtags plus optional ones, up to 30 for Instagram Reels.
- **Covers** (`thumb.mjs`, `"format": "cover"`, one spec per cover in
  `package/thumbnails/specs/short-cover-N.json`, copied to `publish/miniatures/short-<slug>-cover-N-<concept>.png`): make 5, one per strong beat
  of the short, so the user picks: cover 1 is the hook's picture. Each shows the lockup (logo +
  REMOTE COCKPIT), a two-line headline naming a place or a moment ("ATHENS TO / SKIATHOS",
  "SUNSET / ARRIVAL", "CAPTAIN / SPEAKING" with the PA as a `caption`), a sub line, and the
  aircraft whole under the type, measured with `thumb.mjs grid` (layout, check and framing
  rules: `flight-publish-kit.md`). One cover may show the app as a tablet `inset` over a blurred
  exterior (`"backdrop": true`). Everything stays in the band YouTube's Shorts grid
  (~2:3, y 150–1770) and feeds (3:4, y 240–1680) keep; the script checks it.

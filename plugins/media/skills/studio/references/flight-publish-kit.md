# Publish kit for a flight cut: cards, thumbnails, covers, copy files

From the studio skill (`$K` = its folder). Everything to post goes in `<project>/publish/`, laid out
as in `publish-layout.md`:
- miniatures in `publish/miniatures/`, under the slug of the piece they belong to;
- stills in `publish/screenshots/`;
- the final cut, highlight and short in `publish/videos/`;
- one copy file per media in `publish/`. For a video, write `<id>.json`; `publish.mjs --write` makes the `.md`
  named in the table below.

Specs and `-check.png` files stay in `package/thumbnails/`. Render there, then copy the finals.
The names in the table below are the ones to give the files in `publish/`.

Make every piece; the user picks what to post. Follow the product's `publish.md` (copy templates) and `brand.md` in `products/<product>/`, and
the copy rules in its `product.md`.

| File                                        | How                                                                                                                                                            |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `miniatures/<slug>-thumb-1…N-<concept>.jpg` 1920×1080 (N ≥ 5) | `thumb.mjs`, specs `specs/thumbnail-N.json` (`"format": "thumbnail"`): a set of distinct, designed thumbnails (below). Upload the JPEG (≤ 2 MB) |
| `miniatures/card-1200x630.png`              | `thumb.mjs`, `"format": "card"`: the main thumbnail's concept (link previews, Discord, forums)                                                                 |
| `miniatures/square-1080.png`                | `thumb.mjs`, `"format": "square"`: the same concept stacked, no inset (X, Instagram, Reddit image post)                                                        |
| `screenshots/N-<what>.png`                  | `frames.mjs`: 3–6 frames for the flightsim.to gallery                                                                                                          |
| `youtube-<slug>.md`                         | title, description (download link, chapters, flight, thanks, credits, disclaimer), tags                                                                        |
| `social.md` (Reddit included), `flightsim-to.md` | from the templates                                                                                                                                             |
| `short-<slug>.md`                           | title, caption (credits, disclaimer, full links), tags and hashtags for `videos/short-<slug>.mp4`                                                                            |
| `highlight-<slug>.md`                       | everything to post `videos/highlight-<slug>.mp4`: file facts and where it fits, a timeline, a YouTube title/description/chapters/tags, Reddit, X, Discord, LinkedIn/Facebook |
| `miniatures/highlight-<slug>-thumb-1…N-<concept>.jpg` (N ≥ 4) | `thumb.mjs`, specs `specs/highlight-thumbnail-N.json`: the highlight's own set, other moments than the full flight's                                           |
| `miniatures/short-<slug>-cover-1…5-<concept>.png` 1080×1920 | `thumb.mjs`, `"format": "cover"`, specs `specs/short-cover-N.json`: five covers, one per concept of the short                                                  |

**Every miniature comes from `thumb.mjs`** (all formats; its header documents the spec). It lays
out the type by measured ink and checks it in pixels, so a set reads as a series and nothing is
eyeballed:

- **Fixed rows.** Each format has one layout. Cover and square: lockup (logo + product name)
  centred at the top of the safe band, the two headline lines (white, then the accent) at one
  size, the sub line, the picture under them. Thumbnail and card: headline, sub and inset on the
  left margin, the logo's top level with the headline's cap top. Same rows on every miniature of
  a set; the headline shrinks only if a line would not fit, so keep lines short (≤ ~12 letters
  on a cover, ≤ ~14 on a thumbnail). Write "TO", not "→" (Segoe UI Black falls back to a thin
  arrow).
- **The check is the gate.** After rendering, the script draws the type alone on black, measures
  every row of ink and fails (exit 1, `FAULT` in its report) if a centred row is off centre by
  more than 1 px, a left row is off the margin by more than 1 px, or any ink leaves the safe area
  (cover: x 72–1008, y 240–1680, the band every Shorts grid shows). Fix the spec until every row
  says `ok`, and keep the report. Then Read the PNG and its `-check.png` (feed size and 10 %).
- **The picture is framed by its subject, in source pixels.** Run `thumb.mjs grid <video> <t>
  --out <dir>` to get the frame with a 100 px grid, Read it, and write the aircraft's box
  (wingtip to wingtip, fin to wheels) as `"subject": [x0, y0, x1, y1]`. The script scales the
  frame so that box is `"width"` of the canvas (cover 0.88: never cut a wingtip) and centres it
  where the layout wants it (`"at_xy"` to move it). Scale is capped (1.0 on covers, 1.1 on
  thumbnails) because upscaled frames go soft: a "capped" note means pick a frame where the
  aircraft is bigger. Read the raw game video (`video/<take>/game.mkv`), not the compressed
  segment: it is sharper.
- **Edges.** A frame smaller than the canvas is feathered into a blurred, dimmed copy of itself.
  When that copy is the wrong colour behind the type (an orange sunset blur under white text),
  point `"fill"` at a calm window of the frame (sky, sea). On thumbnails and cards the frame
  covers the canvas when it can without moving the subject; a hard picture edge over the dark
  backdrop looks pasted on, so if you see one, choose a frame where the aircraft is smaller and
  further right, or force `"bleed": true` when the subject still sits clear of the type.
- **Insets.** `"inset": { "file": app video, "at": t, "crop": [x, y, w, h] }`: a tablet on
  covers, a flat frame on thumbnails (`"width"` 0.24–0.30). Crop to the part that reads at 10 %
  (a map with the route, two or three big controls), never a whole dense page.
- **A caption** (`"caption": { "label": "CAPTAIN", "lines": [...] }`) puts a quoted line in a
  box at the bottom of a cover: use it when the short's spine is a voice (the captain's PA).

**Thumbnails and covers: always a set of at least five, each one designed.** One thumbnail is never enough:
the user picks (and can A/B test them on YouTube). Every one is a different concept, not the same
picture with other words:

- **A different moment and background for each**: e.g. the departure (exterior at the gate or on
  the takeoff roll), a travelling plan from the best takes (crane reveal, high orbit, tail chase),
  the cruise over the scenery, the approach or landing, the arrival at the gate. Best takes
  (`"must"`, `"pick"`) first; never two backgrounds from the same shot.
- **A different inset for each**, matched to the moment: the app page that was in use then (taxi
  map at Taxi, overhead or ground services at the gate, FCU or VNAV in climb or descent, the
  moving map in cruise), cropped tight to the part that reads at small size.
- **A different headline for each**, naming the route or a place, never a flight phase
  ("LGAV → LGKR / FULL FLIGHT", "OVER ATHENS / ABOVE THE CLOUDS", "CORFU AHEAD / RUNWAY 34",
  "ATHENS / GATE B7"; not "CLIMB", "CRUISE", "APPROACH", "PUSHBACK", "TAKEOFF").
- **Designed, not just assembled**: pick frames by eye (sheets, then 5–10 candidate `frames.mjs`
  stills per concept) for light, colour and a sharp aircraft; prefer golden light, contrast
  against sky or sea, the aircraft big and centre-right with a clear diagonal or leading line;
  no motion blur, no camera mid-move, no HUD or sim UI. Reject a frame where the text side is
  busy or bright.
- **Position the aircraft, don't settle for the raw frame.** The text block is top left, the
  inset bottom left and the logo top right, so the aircraft goes centre-right on a thumbnail and
  under the type on a cover: its nose and fuselage clear of every text row and of the inset, not
  cut by the canvas edge. Measure the subject box on the grid, render, Read, adjust the box or
  `"at_xy"`, and repeat until every element sits right. An inset that doesn't read at small size
  (a dense grid, a thin strip) gets another app page.
- **A different headline for the highlight set**: its thumbnails use other moments than the full
  flight's ("ATHENS → CORFU / IN 2 MINUTES", "ATHENS / RUNWAY 21L"), so the two videos
  look different side by side; files `highlight-<slug>-thumb-N-<concept>.jpg` in `publish/miniatures/`, specs
  `specs/highlight-thumbnail-N.json`.
- **Check at the size people see it**: Read each `-check.png` (the miniature at feed size and at
  10 %): the headline must read, the aircraft must be recognisable, the inset must still say
  "app". Redo any that fail.
- **Short covers** follow the short's own story: the hook's picture as cover 1, then one cover
  per strong beat (the captain's PA with a caption, the takeoff, the arrival, the app at work).
  The text sits in the band every Shorts grid shows; the picture under it.

Hand them over side by side with one line each (concept, moment, why it works) and a score out
of 25 (`thumbnails.md`), and say which you recommend as the main one. The link card and square
reuse the recommended concept's picture and headline in their own format.

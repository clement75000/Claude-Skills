# Publish kit for a flight cut: cards, thumbnails, covers, copy files

From the studio skill (`$K` = its folder). Files go in `<project>/publish/`.

Make every piece; the user picks what to post. Follow the product's `publish.md` (copy templates) and `brand.md` in `products/<product>/`, and
the copy rules in its `product.md`.

| File                                        | How                                                                                                                                                            |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `thumbnail-1…N.png` 1280×720 (N ≥ 4)        | `card.mjs`, specs `specs/thumbnail-N.json`: a set of distinct, designed thumbnails (below)                                                                     |
| `card-1200x630.png`                         | same spec, `"size": "1200x630"` (link previews, Discord, forums)                                                                                               |
| `square-1080.png`                           | `"size": "1080x1080"` (X, Instagram, Reddit image post)                                                                                                        |
| `stills/`                                   | `frames.mjs`: 3–6 frames for the flightsim.to gallery                                                                                                          |
| `youtube.md`                                | title, description (download link, chapters, flight, thanks, credits, disclaimer), tags                                                                        |
| `reddit.md`, `social.md`, `flightsim-to.md` | from the templates                                                                                                                                             |
| `shorts.md`                                 | title, caption (credits, disclaimer, full links), tags and hashtags for `short.mp4`                                                                            |
| `highlight.md`                              | everything to post `highlight.mp4`: file facts and where it fits, a timeline, a YouTube title/description/chapters/tags, Reddit, X, Discord, LinkedIn/Facebook |
| `highlight-thumbnail-1…N.png` (N ≥ 4)       | `card.mjs`, specs `specs/highlight-thumbnail-N.json`: the highlight's own set, other moments than the full flight's                                            |
| `short-cover-1…4.png` 1080×1920             | `cover.mjs`, specs in `specs/short-cover-N.json`: four covers that showcase the product                                                                     |

**Card layout** (`card.mjs` lays it out; don't fight it in the spec): one margin on all four
sides (48 px at 1280); the headline, sub line and inset frame share the left edge; the logo's top
is level with the headline's cap top, its right edge on the margin; the headline is sized to the
room left of the logo (≤ 84 px: bigger runs into the aircraft); the inset sits bottom-left on the
margin, ≤ 34 % of the width, under the text. What the spec controls is the picture: choose a
background where the aircraft is centre-right, clear of the text and the inset, frame it with the
background's `"crop"` window, and crop the inset to what matters (the inset's `"crop"`).

**Thumbnails: always a set of at least four, each one designed.** One thumbnail is never enough:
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
- **Position the aircraft, don't settle for the raw frame.** The layout is fixed (text block top
  left, inset bottom left, logo top right), so the aircraft goes centre-right: in the right
  ~60 % of the frame, its nose and fuselage clear of the headline, sub line and inset (a wingtip
  or fin edge behind the gradient is acceptable), not cut by the frame edge except a wingtip.
  Frame it with `"background": { …, "crop": [x0, y0, x1, y1] }` (fractions of the shot; keep
  x1 − x0 = y1 − y0 so it stays 16:9): a window that starts at the left edge and ends before the
  right one moves the aircraft right and makes it bigger (e.g. `[0, 0.04, 0.84, 0.88]`); a small
  aircraft gets a tighter window around it (`[0.03, 0.18, 0.73, 0.88]`). Zoom no tighter than
  ~0.65 (the picture softens). Render, Read, adjust the window, repeat until every element
  sits right. An inset that doesn't read at small size (a dense grid, a thin strip) gets another
  app page.
- **A different headline for the highlight set**: its thumbnails use other moments than the full
  flight's ("ATHENS → CORFU / IN 2 MINUTES", "ATHENS / RUNWAY 21L"), so the two videos
  look different side by side; files `highlight-thumbnail-N.png`, specs
  `specs/highlight-thumbnail-N.json`.
- **Check at the size people see it**: scale each PNG to 320×180 (ffmpeg `scale=320:-1`) and Read
  it: the headline must read, the aircraft must be recognisable, the inset must still say "app".
  Redo any that fail.

Hand them over side by side with one line each (concept, moment, why it works) and say which you
recommend as the main one. The link card and square reuse the recommended concept's spec with
`"size"`.

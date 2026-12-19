# Thumbnails: 5 candidates, scored

1920×1080 (Shorts covers 1080×1920), uploaded as a quality-2 JPEG under 2 MB (1280×720 is
YouTube's minimum, not the target). **Sharpness first**: take the frame straight from the raw
capture at 1:1 (`crop=1880:1058:20:22,scale=1920:1080`, only the Dev Mode bar removed) and grade it
in ffmpeg (`eq` contrast/saturation, `colorbalance`, `unsharp=5:5:0.55`), then let the HTML add only
type, shading, insets and the logo. Don't zoom a 1080p frame past ~1.1×: the 2026-12 set zoomed
1.2–1.35× on a 1280 canvas and went soft. For a vertical cover, place a 1080-wide cut of the frame
at 1:1 in the middle band, fade it into the background, with the headline above it, rather than
upscaling a 9:16 crop 1.8×. The worked example is
`out/media/2026-12-14-showcase/package/thumbnails/hq/make_hq.py`. Make each one from `templates/thumbnail.html` (or a copy reworked for
templates B–E) and render it with `node $K/scripts/graphic.mjs <page>.html <out>.png --size 1280x720`.
Put the candidates in `package/thumbnails/` with their HTML and frames next to them, so any one
can be redone. Copy the chosen set (JPEG for thumbnails) into `publish/miniatures/` as
`<slug>-thumb-N-<concept>.jpg` (`publish-layout.md`).

**A photo with the product's UI as an inset and the logo** (the usual flight thumbnail, short
cover, card or square) comes from `node $K/scripts/thumb.mjs <spec.json>` instead: it lays out the
type by measured ink, places the aircraft by its measured box (`thumb.mjs grid`), and checks every
row in pixels, so the set reads as a series. Specs, layout and framing rules:
`flight-publish-kit.md`.

## Pick the frames first

The picture makes the thumbnail. Pull 5–10 candidate frames per concept from the footage
(`ffmpeg -ss <t> -i raw/<pass>.mp4 -frames:v 1 f-<t>.png`), from the contact sheets, and read
them. Prefer golden light, contrast against sky or sea, a sharp aircraft (no motion blur, not
mid-whip), a clear diagonal, and no sim UI, HUD or pointer. Reject a frame where the text side is
busy or bright.

## Templates

|       | Template            | Picture                                                                                                                                         | Headline (2–4 words)                                   | Best for          |
| ----- | ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ | ----------------- |
| **A** | Aircraft + product  | The aircraft big, centre-right. Bottom-left, a framed crop of the panel (the take list with ▶, or the Shape sliders)                            | the promise: "A FILM CREW / IN YOUR TOOLBAR"           | showcases         |
| **B** | Dramatic angle      | One extreme camera position only a take can hold: under the belly with gear down, low hang overhead, nose-wheel level. Heavy vignette, no inset | "IMPOSSIBLE / CAMERA ANGLES"                           | B-roll, Shorts    |
| **C** | Feature-focused     | One panel element huge and crisp (a share code, the Shape preview with its path), glowing, with the aircraft small behind it                    | the feature as a benefit: "SHARE A MOVE / IN ONE LINE" | tutorials         |
| **D** | Before / after      | A diagonal split: left = a blurry, badly framed manual drone shot (desaturated, red ✗); right = the take's frame (vivid, blue ✓)                | "MANUAL → CINEMATIC"                                   | value, comparison |
| **E** | Launch announcement | The aircraft at a dynamic angle (head-on pass), the version badge huge in accent blue, the motion arc sweeping through                          | "V0.4 / IS HERE"                                       | releases          |

**The first headline line is always the app name, "SHOT DIRECTOR"** (white, the largest type), with
the template's phrase below it as a smaller accent-blue line (about 0.6× the name's size) (user,
2026-12-16). The logo stays as well. Keep both lines clear of the aircraft and of any panel inset.

For a series showing "any aircraft", use a 4-up grid of the same move on four aircraft with one
word ("ANY AIRCRAFT"). This counts as template C or A.

Rules for every one:

- **One focal subject**: an aircraft or one panel element, never both at the same size.
- **Massive, short text**: ≤ 4 words, readable at 160 px wide. Segoe UI Black upper case, the
  second line in accent blue, a soft black shadow.
- **Extreme contrast**: dark text side, bright subject (`filter: contrast(1.12) saturate(1.2)` in the
  template). Never cartoonish.
- **Brand**: the logo top-right, the same type and colours across the channel, so the thumbnails
  read as a series (`products/<product>/brand.md`).
- **Place the aircraft**: frame the background with `object-position` and `transform: scale()`
  so the aircraft sits in the right ~60 %, nose and fuselage clear of the text and the inset, not
  cut by the edge (a wingtip is fine). Don't zoom past ~1.5× (it softens). Render, Read, adjust,
  repeat.
- Leave the bottom-right corner clear: YouTube's duration badge covers it.
- No third-party logos. Name aircraft only in the copy, not as artwork logos.
- Every candidate uses a different template **and** a different frame.

## Scoring (a table per video in `08-thumbnails.md`)

Read each PNG at full size, then at 10 % and at feed size (`thumb.mjs` writes both into
`<out>-check.png`; for a `graphic.mjs` page, `ffmpeg -i t.png -vf scale=128:-1 t-10.png` and
`scale=320:-1`).

| Criterion (0–5)      | What 5 means                                                                    |
| -------------------- | ------------------------------------------------------------------------------- |
| Visibility at 10 %   | Headline legible at 128 px, subject recognisable                                |
| Clickability         | A promise or a question the viewer wants answered. Curiosity without clickbait. |
| Branding consistency | Logo, palette and type match the channel's other thumbnails                     |
| Readability          | ≤ 4 words, strong contrast behind the text, nothing crossing the letters        |
| Emotional impact     | Scale, light, speed or drama: would you stop scrolling?                         |

Total out of 25. Redo anything under 18, or with a 2 or less on any line. Recommend the top
scorer as the main one and the next two for YouTube's "Test & compare" (up to 3).

# Shot Director brand kit (media)

## Name and lines

- **Shot Director**: two words, both capitalised, never "ShotDirector" in prose (that spelling is
  the code identifier). Use "the panel" for the toolbar panel and "a take" for a camera move.
- Tagline: **"A film crew in your toolbar."** (from the flightsim.to listing,
  `docs/flightsim-to.md`).
- The facts line: **Free · MSFS 2020 and 2024 · in-game toolbar · any aircraft · open source
  (GPL-3.0)**.
- The disclaimer: "Not affiliated with Microsoft or Asobo Studio." Aircraft and add-on makers
  (FlyByWire, Working Title, PMDG, Asobo…) appear only as credits or compatibility ("filmed on the
  FlyByWire A32NX"), never their logos, never as endorsement.

## Logo

- `logo.svg` / `logo-1024.png` (this folder): the toolbar icon (camera with a motion arc) in
  white on the panel's dark surface, with the arc in the accent blue. Re-render the PNG after
  editing the SVG: `node $K/scripts/graphic.mjs $K/products/shot-director/logo.html $K/products/shot-director/logo-1024.png --size 1024x1024`.
- The toolbar itself keeps its monochrome icon (`package/html_ui/icons/toolbar`): MSFS tints it.
- Use it as it is: no recolouring, outline or rotation. Keep clear space of at least a quarter
  of its width around it. Smallest size 48 px. Video watermark 84–110 px wide, 48 px from the
  edges at 1080p. Over a picture it needs no backing (its square carries itself).

## Colours (the panel's own palette, `apps/panel/src/styles.css`)

| Role               | Hex                               | Use                                                                          |
| ------------------ | --------------------------------- | ---------------------------------------------------------------------------- |
| Background         | `#0E141B`                         | dark backgrounds, gradients, card base                                       |
| Surface            | `#16202A`                         | panels, lower-third boxes                                                    |
| Line               | `#2A3846`                         | borders, dividers                                                            |
| Text               | `#EEF3F7`                         | headlines and body over dark                                                 |
| Muted              | `#9FB0BE`                         | secondary text                                                               |
| Accent (blue)      | `#5CB2FF`                         | the brand accent: the motion arc, the second headline line, bars, highlights |
| Highlight (yellow) | `#FFD166`                         | sparingly: one callout or focus ring per frame                               |
| OK / wait / stop   | `#4FD17F` / `#F5B13D` / `#C43C3C` | only for those meanings (fits now / waiting / stop)                          |

White text with a soft black shadow over pictures. One accent line per graphic at most.

## Type

Segoe UI throughout (on every Windows PC and in the panel's look): Black (900) upper case for
headlines, Bold upper case with letter-spacing for kickers and labels (separated by `·`),
Semibold/Regular for captions. Bahnschrift for numbers in a "telemetry" style if wanted; it has
no "→" glyph, so write "–".

## Motion

Eased, quick and calm: `cubic-bezier(.2,.8,.2,1)`, 0.3–0.6 s in, 0.3 s out. Wipes and rises, no
bounces, no spins. The motion arc of the logo is the motif: a sweep left to right is the
signature transition (a blue arc wipe).

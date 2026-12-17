# Remote Cockpit brand kit

## Logo

- `logo-1024.png` (this folder): the master, 1024 × 1024, for cards, thumbnails and the video
  watermark (`thumb.mjs`, `edit.mjs` with `"logo": true`).
- `apps/web/src/shared/branding/logo.png` (288 px) and `apps/web/public/icon-*.png`: the app's own
  copies. Same design.
- The design: a tablet (light frame, dark screen) on a blue rounded square; on the screen a runway,
  a red hold-short bar, a green taxi route and a yellow aircraft.

Use it as is: no recolouring, no outline, no rotation, no crop, nothing drawn over it. Keep clear
space of at least a quarter of its width around it. Smallest size: 48 px (video watermark 84 px,
cards 150 px at 1280 wide). Over a photo it needs no backing: the blue square carries itself.

## Colours (sampled from the logo)

| Role            | Hex       | Use                                                    |
| --------------- | --------- | ------------------------------------------------------ |
| Blue (light)    | `#216DC8` | logo background top, accents                           |
| Blue (dark)     | `#0E386A` | logo background bottom, dark panels                    |
| Frame           | `#E2E7EB` | borders of framed app screenshots                      |
| Screen          | `#0C1013` | dark backgrounds                                       |
| Runway grey     | `#4A5562` | secondary shapes                                       |
| Route green     | `#3DDC84` | only for "route / go" ideas                            |
| Hold-short red  | `#FF4D4D` | only for "stop / warning" ideas                        |
| Aircraft yellow | `#FFC21A` | the headline accent (second headline line), highlights |

White text with a black shadow over photos. Yellow for one accent line at most.

## Type

- Headlines: Segoe UI Black, upper case (`thumb.mjs`). Write "TO", not "→" (the font falls back to a thin arrow).
- Sub lines and labels: Segoe UI Bold, upper case, separated by `·`.
- Video titles: Bahnschrift; captions: Segoe UI (`edit.mjs`).

## Naming

- The product is **Remote Cockpit** (two words, both capitalised); "the app" or "the tablet app"
  after the first mention. Tagline: "tablet companion for the FlyByWire A32NX".
- Never present it as made by, or endorsed by, FlyByWire, Airbus, an airline, Navigraph or
  Microsoft. Their names appear only as compatibility or credit ("for the FlyByWire A32NX",
  "thanks to the FlyByWire team"), never their logos in our artwork.

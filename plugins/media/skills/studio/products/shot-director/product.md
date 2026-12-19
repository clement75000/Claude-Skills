# Shot Director: product profile

The MSFS 2020/2024 toolbar add-on that creates, plays and shares camera moves ("takes") for any
aircraft (github.com/clement75000/Shot-Director). **The product films itself**: its takes are the
camera crew for every exterior shot, so the footage _is_ the demo. "The panel" is its toolbar panel.

- **Project folder**: `out/media/<yyyy-mm-dd>-<slug>/` in the Shot Director checkout (gitignored).
  One venv for the voice and the sound, created once:
  `python -m venv out/media/.venv && out/media/.venv/Scripts/python -m pip install edge-tts pyaudiowpatch`
  (`$VENV` = `out/media/.venv/Scripts/python`; director.py finds it there).
- **Brand**: `brand.md`, `logo.svg`, `logo-1024.png` (this folder).
- **Takes for B-roll**: `takes.md` (this folder): the presets by purpose, custom takes, camera-move
  transitions. `node $K/scripts/presets.mjs` lists the live catalogue from the checkout.

## Truth sources

Check every feature against `README.md`, `docs/roadmap.md` (✅ only) and the panel, and every number
against the code or the footage. A release video lists only what's in the release's changelog or
merged PRs.

## Known limits that shape the plan

- Takes have no field of view (ADR-0006: MSFS ignores zoom on the 6DOF camera), so "focal length"
  is a post crop-zoom on a 1080p or larger capture.
- Presets marked for the A320 family or the A32NX refuse other aircraft. Takes stay inside the LOD
  ring. Keys and controller buttons can't be sent to MSFS.

## Rules from the user

- **Aircraft diversity.** Takes scale to any aircraft, which is the point, so show it. Rotate
  airliners (A32NX), business jets (Working Title CJ4), Boeing types and GA aircraft, plus airports,
  light and weather, across videos and within one. Two videos in a row shouldn't open on the same
  aircraft and scene.
- **Cause, then effect.** A feature beat shows the action in the panel (the click on ▶, a slider in
  Shape, a pasted code), then the camera result in the sim: the whole frame with the panel in
  focus (never a crop or zoom on the panel, `editing.md`), then a soft cut to the move. No panel-only shot for more than ~5 s.
- **Long-form takes play 4–10 s** (the user found 1.3 s hook cuts far too fast).
- **Never imply endorsement** by Microsoft, Asobo, FlyByWire, Working Title, PMDG, Boeing, Airbus or
  any airline, and never use their logos. Credit aircraft and liveries by name (ask for livery
  authors, never invent one). "Like a PMDG showcase" describes the quality bar.

## Recording

```sh
node $K/scripts/presets.mjs                                              # catalogue
python -I $K/scripts/director.py out/media/<p>/shotlist.json --dry-run   # exports missing presets, checks sizes
python -I $K/scripts/director.py out/media/<p>/shotlist.json --record    # run_in_background
```

- It needs MSFS running with a flight loaded and the module installed
  (`pwsh scripts/build-local.ps1 -Install`, which takes effect after a sim restart). The first log
  line must name the aircraft. Set `outputIdx` to the sim's monitor and `audioDevice` to its output
  (`$VENV -I $K/scripts/audio_rec.py --list`). Start from `$K/scripts/shotlist.example.json`.
- director.py waits for each take's conditions (`waitWhen`), plays it, and logs it to
  `logs/<pass>.shots.jsonl` (t0/t1 in seconds of `raw/<pass>.mp4`, named after the shot list; end
  reason). It then muxes picture and sound. For a `refused` shot, read
  `%APPDATA%\Microsoft Flight Simulator\Packages\shot-director\work\shot-director.log`.
  `viewPicked` or `stopped` means the view was changed during the take: re-shoot it.
- **Panel beats**: record with the same capture while you drive the panel through the Coherent GT
  debugger (Runtime.evaluate `.click()` on the buttons, as `scripts/test-local.ps1 -Mode Sim` and
  `scripts/panel-smoke.ts` do). Log each click's time against the recording start, so the edit can
  find it. A clean UI close-up comes from the panel preview
  (`pnpm --filter @shot-director/panel dev`, :5190, fake module) in headless Edge, at 2× device
  scale for crisp punch-ins.

## Edit and publish

The teaser/showcase pipeline: `$K/templates/teaser-build.py` (a showcase teaser, kept as the worked
example; run it with `MEDIA_STUDIO=$K`), graphics from `$K/templates/` with
`graphic.mjs`, thumbnails from `$K/templates/thumbnail.html`. Publish copy follows
`references/output-package.md`; the page is flightsim.to. Its text lives in a project's `publish/flightsim-to.md`, not in the repo:
take the newest one under the project folders (`ls -t out/media/*/publish/flightsim-to.md`), and
check it against the truth sources before reusing it.

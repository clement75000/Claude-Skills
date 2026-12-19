# Remote Cockpit: product profile

The tablet / second-screen pilot companion for MSFS 2020/2024 (moving map, airport diagrams, taxi
assistant, cockpit controls), FlyByWire A32NX first (github.com/clement75000/Remote-Cockpit).
"The app" is the tablet app; in a cut it shows as a picture-in-picture inset over the game.

- **Project folder**: a sim-session folder (`.data/sim-sessions/<date>/`) or `.data/media/<name>/`
  in the Remote Cockpit checkout (both gitignored).
- **Footage**: recorded by the **sim-session** skill (game full screen with its sound, the app
  window, every input and command logged, and the pilot's best camera takes), or any other video
  imported with `import.mjs`. The pilot flies and plays the camera plans from the app's CAM page;
  nothing films itself, so there is no director.py pass.
- **Brand**: `brand.md`, `logo-1024.png` (this folder). Copy templates: `publish.md` (this folder).
- **Pipeline**: the flight cut (`references/flight-cut.md`: compose → story → EDL → final, highlight,
  vertical short) and its publish kit (`references/flight-publish-kit.md`).

## Copy rules (each one came from the user)

- **The aim is to showcase Remote Cockpit**: name it first, say what the app did in the video.
- **The thumbnail headline names the flight: the route, an airport, a gate, a runway, a place**
  ("LFPG → LFLL / FULL FLIGHT", "ATHENS / GATE B7"). Never a flight phase (climb, cruise,
  descent, approach, pushback, takeoff…) and never a claim about what the tablet does; the app is
  identified by its name in the sub line and the logo.
- **Always include** the download link (the flightsim.to page), thanks to the FlyByWire team and
  to each livery author (with the livery's link: ask the user; never invent an author's name; if
  the user says to leave the livery out, it is mentioned nowhere: no credit, no airline tags),
  the credits for charts and flight planning, and the non-affiliation disclaimer. In **every**
  copy file, `flightsim-to.md` and the `short-<slug>.md` files included (grep them for the author's name before
  handing over); write links in full, with no trailing punctuation.
- Facts come from the logs and the app's screens; a number you cannot check is left out.
- Check the limits: YouTube title ≤ 100 characters, description ≤ 5000, tags ≤ 500; Reddit video
  ≤ 15 min / 1 GB; X 280 characters.
- Never present it as made or endorsed by FlyByWire, Airbus, an airline, Navigraph or Microsoft
  (`brand.md`).

---
name: sim-session
description: Record the user flying MSFS (FlyByWire A32NX) while they use the Remote Cockpit app — game full screen with its sound, the app window filmed for a picture-in-picture, every app input and command logged with flight milestones, and the camera shots the pilot plays from the CAM page or the Shot Director add-on logged as best takes to keep in the cut — as raw footage for the media studio skill (`media:studio`) and as evidence for the repo's flight-debug skill. The session only records; it never operates the aircraft, the app or the sim camera. Use when the user asks to record, film or capture a flight, a session or a demo of the app in the sim, to record themselves flying with the app, or reuses "the sim session workflow".
argument-hint: '[record | pair | stop]'
---

# Sim session: record the pilot flying with the app

The pilot flies and uses the app; the session records. It never clicks in the app, sends a
command, or moves the sim camera. Editing the footage into a video and everything published from
it belong to the **studio** (`media:studio`) skill; root causes of what failed belong to **flight-debug**.

Scripts in `${CLAUDE_SKILL_DIR}/scripts/` (`S` below; write it out in full). Run them **from the
Remote Cockpit checkout's root** (or set `REPO_ROOT`): they load Playwright from `apps/web` and keep
sessions in its `.data/`.

```sh
PAIR_CODE=123456 node $S/run-step.mjs $S/steps/00-pair.mjs              # pair the recording browser (once)
node $S/run-step.mjs $S/steps/90-watch.mjs --record --name 91-watch-departure   # a take (run_in_background)
```

Session folder (default `.data/sim-sessions/<local date>/`, gitignored): `session.json`,
`video/<take>/{game.mkv, game.wav, app.mkv}`, `logs/<take>.log`, `logs/<take>.inputs.jsonl` and
`logs/<take>.shots.jsonl` (best takes),
`marks.jsonl` (start times for alignment), `shots/`, `STOP`. The browser profile (pairing) is
shared in `.data/sim-sessions/browser-profile/`.

## Setup (once per machine)

1. The app running and connected: `GET http://127.0.0.1:4380/api/v1/health` →
   `simulator.connection: connected`. The installed app or `pnpm dev`.
2. Pair: ask the user for the 6-digit code in the server window (it rotates every **10 min**: use
   it at once) → `PAIR_CODE=… node $S/run-step.mjs $S/steps/00-pair.mjs`. If a take opens on the pairing
   screen, the pilot can pair in that window too (the take keeps recording; the editor cuts it).
3. `winget install --id Gyan.FFmpeg -e` (found in WinGet even when not on PATH). Game sound needs a
   venv with PyAudioWPatch (not soundcard: its loopback drops half the audio and drifts):
   `python -m venv .data/sim-sessions/audio-venv && .data/sim-sessions/audio-venv/Scripts/python -m pip install pyaudiowpatch`.
   List loopback devices (`python -I -c "import pyaudiowpatch as pa; print([d['name'] for d in pa.PyAudio().get_loopback_device_info_generator()])"`)
   and ask the user which one MSFS plays on → `capture.audioDevice`.
4. Copy `${CLAUDE_SKILL_DIR}/session.example.json` to `<session>/session.json` (older sessions: `flight.json`, still
   read). Find the monitors (`[System.Windows.Forms.Screen]::AllScreens`): MSFS on `outputIdx`,
   the app window on another monitor with `capture.appWindow` (`"x,y"`), **outside the game
   capture**, or it shows up in the game video.

## session.json

| Key            | Meaning                                                                                                                                                                                                                                                                                                                                                                                                                                |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `baseUrl`      | the app (default `http://127.0.0.1:4380`)                                                                                                                                                                                                                                                                                                                                                                                              |
| `capture`      | `outputIdx` (monitor), `crop` (`"auto"` default: the MSFS client area at record start, none when full screen; `"none"` = whole monitor; `"W:H:X:Y"` fixed), `encoder` (`h264_nvenc`; `libx264` without NVIDIA), `audioDevice`, `appWidth` (app video width, default 1080), `appWindow` (`"x,y"`: where the app window opens), `appViewport` (`"WxH"`, default `1180x820`), `drawMouse` (default `false`: no pointer in the game video) |
| `watch`        | `startPath` (default `/flight/map`), `maxMinutes` (0 = until STOP or the window closes)                                                                                                                                                                                                                                                                                                                                                |
| `shotDirector` | `log`: path of `shot-director.log` (default: found in the Steam, then the Microsoft Store work folder of MSFS 2020); `false` = don't read it                                                                                                                                                                                                                                                                                           |

## A take

`90-watch` opens the app in a **visible** window where the pilot uses it with mouse or touch, and
while they fly:

- with `--record`: the game full screen + sound (ddagrab → NVENC, WASAPI loopback), the app window
  (DevTools screencast → NVENC `app.mkv`) with the touch indicator (ring + control name) on the
  pilot's taps; no mouse pointer in either video;
- logs every app input to `logs/<take>.log` and `logs/<take>.inputs.jsonl` (`{t, kind, …}`, `t` =
  seconds into the take): `tap` (control name), `input` (typed/selected value; passwords never),
  `key`, `page` (route changes), `request` (every POST/PUT/DELETE with its body), `http-error`;
- logs each command's outcome from the server's command log (`confirmed` + round trip, or
  `WARNING … failed|rejected` + code), from any device, so a real tablet's commands appear too
  (only the window's own screen is filmed);
- logs milestones: parking brake, tug, engines running, airborne, AP1, stale data;
- logs the **best takes** for studio (`camera-shots.mjs` → `logs/<take>.shots.jsonl`): each
  confirmed camera command (from any device) opens a shot `{take, t0, t1, keep, kind, what, plan?,
from, onGround, ias, alt, ended}` that lasts until the camera changes again.
  - `keep: "must"`: a travelling plan from CAM › VIEWS › TRAVELLING (gate orbit, flyby…). It ends
    when the plan's length is up (read from the catalogue in
    `packages/domain/src/cockpit/camera-travel.ts`; held-shot plans count the pilot's hold time),
    when the server gives the camera back, or at the next camera command. studio must keep
    it whole. A plan stopped or replaced before 75 % of its length is a `pick` (`cutShort`): the
    pilot didn't want it.
  - `keep: "pick"`: a view or mode the pilot chose on the CAM page, or from another device (its
    page is unknown). It ends when the camera shows something else.
  - `keep: "follow"`: a view a deck card switched to (a camera shortcut, or Follow on a control).
    It is in the file but not reported.
  - `kind: "shot-director"`: a take the pilot played from the **Shot Director** toolbar panel
    (`shot-director.mjs`). Shot Director moves the camera inside the sim, so the app never sees
    those moves: the take tails `shot-director.log` (every 250 ms, read only) and converts its
    clock to take time (within ~0.2 s). `keep: "must"` when it played to the end (`finished`),
    `"pick"` with the reason in `ended` otherwise (stopped, replaced, outOfRing, viewPicked…);
    `preset` = its id. The log line at the start of the take says which file it reads, or that
    none was found (set `shotDirector.log`). The module recreates the file when the sim restarts:
    the take follows. A take that was already playing when the recording started is not logged.

  Log lines: `camera ★ MUST Gate orbit 812.4–836.4 s (24 s, plan over)`, `camera pick DRONE …`,
  `camera ★ MUST Shot Director Air flyby 1411.5–1423.5 s (12 s, finished)`,
  and a `best takes:` summary when the watch ends.

Before starting: the user confirms the aircraft is loaded and where MSFS is; tell them where the
app window opens. Run the take with `run_in_background` and a Monitor on the log, filtered to
`milestone|WARNING|STEP FAILED|failed|rejected|http-error|camera ★|best takes|done` (not every
request: too noisy). Relay milestones and each `camera ★` best take in one line each; relay a failure at once with what the pilot can do. A Monitor
expires after 30 min: re-arm it while the take runs.

`--name` names the take (`video/<name>/`, `logs/<name>.log`, `marks.jsonl`): keep names sorting in
flight order (91-, 92-…). If the pilot restarts, end the take and start a new name; move the
abandoned take's `video/<take>` and logs to `<session>/discarded/` (never delete them).

**Ending a take**: create `<session>/STOP`, or the pilot closes the window, or `MINUTES=` /
`watch.maxMinutes`. "Stop at TOC" or any flight event the pilot names: the session cannot read the
API without the window's own token, so ask the pilot to say the word, then STOP. **Never kill** a
take, and never `Stop-Process` by command-line match: the captures are left unindexed and the
match kills your own shell. After STOP, wait for `done` in the log.

## Hard rules (each one cost a failed take)

- **One take at a time**: all takes share one browser profile; a second browser hangs.
- **Recording must leave the sim its CPU** (4-core i7-7700: MSFS alone ~55 %). Every encoder runs on
  the GPU, the browser draws with ANGLE D3D11 (`RC_BROWSER_GPU=0` = SwiftShader, CPU), and
  run-step starts everything at below-normal priority. When the sim's sound breaks during a take,
  measure before guessing: game fps (frames ÷ duration of `game.mkv`) and exact-zero gaps in
  `game.wav`, then isolate one part at a time with the pilot listening.
- **The game video must not freeze** when MSFS takes every core (takeoff roll, external views,
  scenery loads): the ddagrab ffmpeg alone runs **above normal** (~1-2 % CPU, frames stay on the
  GPU), and the app screencast is acked on its 25 fps tick (a moving map no longer makes Chrome
  JPEG-encode ~60 frames/s on the CPU). After each take the log has a `smoothness` line (new
  frames/s, freezes ≥ 100 ms with their time; `node $S/check-take.mjs <game.mkv>` by hand). Report the
  freezes with the take time; a freeze the pilot also saw in the sim is the sim's own hitch
  (scenery, settings), not the recording.
- **The game sound must not drop out** when MSFS takes every core: `audio_rec.py` records in
  callback mode (PortAudio's audio thread queues each block, a writer thread saves it) and raises
  itself **above normal** (~1 % CPU). The old blocking read at below normal lost 50-150 ms of sound
  at a time in the climb and external views (~2.5 % of a 90 min flight, padded with silence for
  studio to patch). Silence is padded only when the device plays nothing for 200 ms. After
  each take the log has a `sound` line: gaps in `game.wav` (count, seconds, worst 30 s windows;
  `node $S/check-take.mjs <game.wav>` by hand) and the recorder's count (`overflows` = sound the
  recorder lost; gaps with `overflows=0` are the sim's own sound breaking, i.e. CPU or settings).
- **Telemetry from the API** (`tele()` in `lib.mjs`), never from the UI text (thin spaces, units).
- The window keeps drawing when MSFS covers it (no background throttling). `HEADED=0` forces a
  hidden browser (load tests only: the pilot then has no window).
- MSFS runs on real time: a long session can go from day to night.

## After a take

Report from the log: the `smoothness` line (freezes and when), the `sound` line (gaps, overflows), inputs that sent nothing, commands that failed or never settled, HTTP errors,
stale data, odd milestones (AP1 on the ground…) — with the time in the take. Then the **best takes**
for studio: each `must` shot (what, take, start–end) and the picks, and any freeze or sound
gap that falls inside one (the editor may need another take of that shot). Root causes:
`flight-debug`. Then, if the user wants a video or a post: **`media:studio`** (`compose.mjs` first,
never while a take records).

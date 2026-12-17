// Best takes from Shot Director: the camera moves the pilot played from the Shot Director toolbar
// panel during a take. Shot Director moves the camera inside the sim, so the app never sees those
// moves as commands; its WASM module logs them to shot-director.log in its work folder:
//
//   INFO command {"op":"play","take":{…,"id":"gate-orbit","title":"Gate orbit",…  -> {"id":4,"ok":true}
//   CAMERA t=867.114 read 7/1/7 (frame 3921)      the camera the sim shows (7 = Shot Director's own)
//   CAMERA t=891.101 write 2/1/7                   Shot Director gives the camera back
//   INFO take ended: finished                      finished|stopped|viewPicked|notShown|replaced|error|outOfRing
//
// This tails that file while the take records (it only reads it) and turns each played take into a
// shot for logs/<take>.shots.jsonl, through the take's shot tracker:
//
//   { take, t0, t1, dur, keep, kind: "shot-director", what, preset, ended, onGround, ias, alt }
//
//   keep "must"  the take played to the end (`finished`): media:studio keeps it whole.
//   keep "pick"  it ended early (stopped, replaced, outOfRing, a view key…): usable, not whole.
//
// Times: `t=` is the module's own clock (it starts with the sim, and drifts a few seconds an hour
// against the wall clock). The module flushes every line, and the file is read every 250 ms, so
// each CAMERA line is stamped with the take time it was read at. take − t, at its smallest over
// the last 2 minutes, is the clock offset (reading only ever adds delay), and converts every `t=`.
// The module recreates the file when the sim starts: a shorter file starts the reading over.
import { closeSync, existsSync, openSync, readSync, statSync } from 'node:fs';
import { join } from 'node:path';

/** Where Shot Director (MSFS 2020) keeps its log: Steam, then the Microsoft Store. */
export function shotDirectorLog(setting) {
  if (setting === false) return null;
  if (typeof setting === 'string') return setting;
  const candidates = [
    process.env.APPDATA &&
      join(process.env.APPDATA, 'Microsoft Flight Simulator', 'Packages', 'shot-director', 'work'),
    process.env.LOCALAPPDATA &&
      join(
        process.env.LOCALAPPDATA,
        'Packages',
        'Microsoft.FlightSimulator_8wekyb3d8bbwe',
        'LocalState',
        'packages',
        'shot-director',
        'work',
      ),
  ].filter(Boolean);
  return candidates.map((d) => join(d, 'shot-director.log')).find((f) => existsSync(f)) ?? null;
}

// Offset samples kept: the last 2 minutes (the clock drifts ~4 s an hour), and at least the last 5
// (the camera can stay put for minutes in the cruise).
const WINDOW_SEC = 120;
const MIN_SAMPLES = 5;

/**
 * Parses Shot Director log lines into shots. `feed(line, at)` takes each new line with the take
 * time it was read at; `onShot(shot)` gets each finished shot; `end(at)` closes the one still
 * playing. Pure apart from the callbacks, so it can be tested on a saved log.
 */
export function shotDirectorParser({ take, onShot, aircraft = () => null }) {
  const samples = []; // { at, offset } with offset = take time − module time
  let playing = null; // { what, preset, started, t0?, lastWrite? }
  let lastCamera = null;

  const offset = () => (samples.length ? Math.min(...samples.map((s) => s.offset)) : null);
  const toTake = (sec, at) => {
    const o = offset();
    return o === null ? at : Math.min(at, sec + o);
  };
  const round = (x) => Number(x.toFixed(1));

  const close = (ended, at, endSec) => {
    if (!playing) return;
    const p = playing;
    playing = null;
    const t0 = p.t0 ?? p.started;
    const t1 = Math.max(t0, endSec === undefined ? at : toTake(endSec, at));
    onShot({
      take,
      t0: round(t0),
      t1: round(t1),
      dur: round(t1 - t0),
      keep: ended === 'finished' ? 'must' : 'pick',
      kind: 'shot-director',
      what: p.what,
      preset: p.preset,
      ended,
      ...p.context,
    });
  };

  return {
    feed(line, at) {
      const cam = line.match(/^CAMERA t=([\d.]+) (read|write) (\d+)\//);
      if (cam) {
        const sec = Number(cam[1]);
        if (lastCamera !== null && sec < lastCamera - 1) samples.length = 0; // the sim restarted
        lastCamera = sec;
        samples.push({ at, offset: at - sec });
        while (samples.length > MIN_SAMPLES && samples[0].at < at - WINDOW_SEC) samples.shift();
        // The take's first picture: its own camera (`read 7/…`), or for the presets that play the
        // aircraft's own views, the first view it writes.
        if (playing && playing.t0 === undefined) playing.t0 = toTake(sec, at);
        if (playing && cam[2] === 'write') playing.lastWrite = sec; // the last: the camera given back
        return;
      }
      const play = line.match(/^INFO command \{"op":"play"/);
      if (play) {
        // A new take replaces the one playing: the module logs no end for the old one.
        close('replaced', at);
        const preset = line.match(/"id":"([^"]+)"/)?.[1] ?? 'take';
        const title = line.match(/"title":"([^"]+)"/)?.[1];
        if (/"ok":false/.test(line)) return; // refused: nothing played
        const a = aircraft();
        playing = {
          what: title ?? preset,
          preset,
          started: at,
          context: {
            onGround: a?.onGround ?? null,
            ias: a ? Math.round(a.ias) : null,
            alt: a ? Math.round(a.alt) : null,
          },
        };
        return;
      }
      const ended = line.match(/^INFO take ended: (\w+)/);
      if (ended && playing) close(ended[1], at, playing.lastWrite);
    },

    /** The take ends: a Shot Director take still playing is cut, so it is a pick. */
    end(at) {
      close('take ended', at);
    },
  };
}

/**
 * Tails the log during a take. `add(shot)` is the shot tracker's; `t()` the take time. Starts at
 * the end of the file (what played before the take is not in it). Returns `{ stop() }`.
 */
export function watchShotDirector({ file, take, add, t, log, aircraft }) {
  const parser = shotDirectorParser({ take, onShot: add, aircraft });
  let pos = existsSync(file) ? statSync(file).size : 0; // a missing file comes with the sim
  let rest = '';
  const read = () => {
    let size;
    try {
      size = statSync(file).size;
    } catch {
      return; // the sim is between flights: the file comes back
    }
    if (size < pos) {
      pos = 0; // the module recreated it (the sim restarted)
      rest = '';
    }
    if (size === pos) return;
    const fd = openSync(file, 'r');
    try {
      const buf = Buffer.alloc(size - pos);
      const n = readSync(fd, buf, 0, buf.length, pos);
      pos += n;
      const lines = (rest + buf.toString('utf8', 0, n)).split(/\r?\n/);
      rest = lines.pop() ?? '';
      const at = t();
      for (const line of lines) if (line) parser.feed(line, at);
    } finally {
      closeSync(fd);
    }
  };
  const timer = setInterval(() => {
    try {
      read();
    } catch (e) {
      log(`shot director: ${String(e.message).split('\n')[0]}`);
    }
  }, 250);
  log(`shot director: reading ${file}`);
  return {
    stop() {
      clearInterval(timer);
      try {
        read();
      } catch {
        /* best effort */
      }
      parser.end(t());
    },
  };
}

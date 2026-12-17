// Best takes for media:studio: what the pilot did with the sim camera from the app during a take.
// Every confirmed camera command (CAM › VIEWS, a card's camera shortcut, any device) opens a shot
// that lasts until the camera changes again; each closed shot goes to logs/<take>.shots.jsonl:
//
//   { take, t0, t1, keep, kind, what, plan?, from, onGround, ias, alt }   (t = seconds into the take)
//
//   keep "must"   a travelling plan (CAM › VIEWS › TRAVELLING): a cinematic move the pilot set up
//                 for the film; media:studio keeps it whole, in real time (edit.mjs refuses a cut
//                 that drops one).
//   keep "pick"   a view or mode the pilot chose on the CAM page (or from another device: the page
//                 is unknown there): a framing they wanted, preferred for exterior shots.
//   keep "follow" a view a deck card switched to (a camera shortcut, or Follow on a control): kept
//                 in the file for the record, not a best take.
//
// A travelling plan ends when its time is up (from the catalogue in packages/domain), when the
// server gives the camera back (it leaves the 6DOF state), on STOP, or on the next camera command.
// A view ends when the camera shows something else (the pilot changed it in the sim) or on the
// next camera command. A travelling plan stopped or replaced before 75 % of its length is a pick
// ("cutShort": true), not a must. The camera state is only read: this never moves the camera.
// Shot Director's takes (played from its own toolbar panel, so the app never sees them) come in
// through add(), from its log (shot-director.mjs): kind "shot-director", must when finished.
import { appendFileSync, existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const REPO = resolve(process.env.REPO_ROOT ?? process.cwd()); // the Remote Cockpit checkout
const CATALOGUE = join(REPO, 'packages/domain/src/cockpit/camera-travel.ts');

/**
 * The travelling plans from the domain catalogue (labels, length): read as text, because the
 * catalogue is TypeScript. id → { label, holds, sequence, shots, sec } (sec = the plan's own
 * length; a plan of held shots lasts shots × the hold time the pilot sent).
 */
export function loadTravelPlans(file = CATALOGUE) {
  const plans = new Map();
  if (!existsSync(file)) return plans;
  for (const chunk of readFileSync(file, 'utf8')
    .split(/\bplan\(\{/)
    .slice(1)) {
    const id = chunk.match(/\bid: '(\w+)'/)?.[1];
    if (!id) continue;
    const durations = [...chunk.matchAll(/durationSec: (\d+(?:\.\d+)?)/g)].map((m) => Number(m[1]));
    plans.set(id, {
      label: chunk.match(/\blabel: '([^']+)'/)?.[1] ?? id,
      holds: /\bholds: true/.test(chunk),
      sequence: /\bviews: \[/.test(chunk), // the sim's own views in turn, not the 6DOF camera
      shots: durations.length,
      sec: durations.reduce((a, b) => a + b, 0),
    });
  }
  return plans;
}

const MODE = {
  cockpit: 'COCKPIT',
  external: 'EXTERNAL',
  drone: 'DRONE',
  fixed: 'FIXED',
  environment: 'ENVIRONMENT',
  showcase: 'SHOWCASE',
};
const VIEW = {
  pilot: 'SEAT',
  instrument: 'INSTR',
  quickview: 'QUICK',
  externalQuickview: 'EXT',
  fixed: 'CAM',
};
const viewLabel = (v, i) => (v === 'pilot' ? `SEAT ${i}` : `${VIEW[v] ?? v} ${i + 1}`);
const stateKey = (cam) =>
  cam ? `${cam.mode}|${cam.view ? `${cam.view.type}:${cam.view.index}` : ''}` : '';

/**
 * Tracks the shots of one take. `request()` is told about this window's camera requests (with the
 * page they came from), `command()` about each settled camera command from the server's log,
 * `poll()` about the camera state and aircraft on each loop, `end()` once the take ends.
 */
export function shotTracker({ jsonl, take, log, t }) {
  const plans = loadTravelPlans();
  const asked = []; // this window's camera requests: { type, path, at }
  let open = null;
  const shots = [];

  const close = (at, why) => {
    if (!open) return;
    const { shot } = open;
    const t1 = Math.max(shot.t0, Math.min(at, open.until ?? at));
    const dur = t1 - shot.t0;
    // A move the pilot stopped or replaced early is one they did not want: a pick, not a must.
    const cutShort = open.sec !== null && dur < 0.75 * open.sec;
    const s = {
      ...shot,
      ...(shot.keep === 'must' && cutShort ? { keep: 'pick', cutShort: true } : {}),
      t1: Number(t1.toFixed(1)),
      dur: Number(dur.toFixed(1)),
      ended: why,
    };
    open = null;
    keep(s);
  };

  /** Saves a closed shot (from the app, or from Shot Director) and logs a best take. */
  const keep = (s) => {
    shots.push(s);
    appendFileSync(jsonl, `${JSON.stringify(s)}\n`);
    if (s.keep !== 'follow')
      log(
        `camera ${s.keep === 'must' ? '★ MUST' : 'pick'} ${s.kind === 'shot-director' ? 'Shot Director ' : ''}${s.what} ${s.t0}–${s.t1} s (${s.dur} s, ${s.ended}${s.cutShort ? ', cut short' : ''})`,
      );
  };

  return {
    /** A shot made elsewhere (Shot Director's log), already closed. */
    add: keep,

    /** A camera command this window sent, from `path` (the app page). */
    request(type, path) {
      asked.push({ type, path, at: t() });
      while (asked.length > 20) asked.shift();
    },

    /** A camera command the server settled (any device). `at` = take seconds of settling. */
    command(c, at, aircraft) {
      const cmd = c.command;
      if (c.status !== 'confirmed') return;
      // Whose: this window's last matching request within 10 s, else another device.
      const mine = asked.findLast((a) => a.type === cmd.type && at - a.at < 10 && at >= a.at - 1);
      const from = mine ? mine.path : 'another device';
      const onCamPage = !mine || /^\/camera\b/.test(mine.path);
      close(at, cmd.type === 'camera.stopTravel' ? 'stopped' : 'next camera');
      if (cmd.type === 'camera.stopTravel' || cmd.type === 'camera.reset') return;
      const base = {
        take,
        t0: Number(at.toFixed(1)),
        from,
        onGround: aircraft?.onGround ?? null,
        ias: aircraft ? Math.round(aircraft.ias) : null,
        alt: aircraft ? Math.round(aircraft.alt) : null,
      };
      if (cmd.type === 'camera.travel') {
        const p = plans.get(cmd.plan);
        const sec = p ? (p.holds && cmd.holdSec ? p.shots * cmd.holdSec : p.sec) : null;
        open = {
          shot: {
            ...base,
            keep: 'must',
            kind: 'travel',
            plan: cmd.plan,
            what: p?.label ?? cmd.plan,
          },
          until: sec ? at + sec : null,
          sec,
          sixDof: !p?.sequence,
          state: null,
        };
      } else if (cmd.type === 'camera.selectView' || cmd.type === 'camera.setMode') {
        open = {
          shot: {
            ...base,
            keep: onCamPage ? 'pick' : 'follow',
            kind: cmd.type === 'camera.setMode' ? 'mode' : 'view',
            what:
              cmd.type === 'camera.setMode'
                ? (MODE[cmd.mode] ?? cmd.mode)
                : viewLabel(cmd.view, cmd.index),
          },
          until: null,
          sec: null,
          sixDof: false,
          state: null,
        };
      }
    },

    /** Each loop: the camera state (systems.camera) ends a shot the sim moved away from. */
    poll(camera) {
      if (!open || !camera) return;
      const now = t();
      if (open.until && now >= open.until) return close(open.until, 'plan over');
      const key = stateKey(camera);
      if (open.state === null) {
        open.state = key; // what the shot shows, read once it is on screen
        return;
      }
      if (key === open.state) return;
      // A 6DOF plan shows 'other' until the server gives the camera back; a view sequence and a
      // plain view end when the picture changes outside the plan.
      if (open.shot.kind !== 'travel') return close(now, 'camera changed in the sim');
      if (open.sixDof && camera.mode !== 'other') return close(now, 'camera given back');
    },

    /** The take ends: close the open shot and sum up the best takes. */
    end() {
      close(t(), 'take ended');
      const must = shots.filter((s) => s.keep === 'must');
      const picks = shots.filter((s) => s.keep === 'pick');
      if (must.length || picks.length)
        log(
          `best takes: ${must.length} must keep (${must.map((s) => `${s.what} ${s.t0}–${s.t1}`).join(', ') || '—'}), ` +
            `${picks.length} picks → logs/${take}.shots.jsonl`,
        );
      return shots;
    },
  };
}

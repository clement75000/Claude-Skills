/* global window, document, location, Element, HTMLInputElement, HTMLSelectElement -- in the page */
// Watch take: the PILOT flies the aircraft and uses the app; this step touches nothing. It opens
// the app in a visible window (run-step runs `watch` steps headed), and while the pilot works it:
//   - records like any step with --record (game full screen + sound, this window → the PiP), with
//     the touch indicator on the pilot's own taps;
//   - logs every app input: taps (control name), typed values, page changes, and each request the
//     app sends (POST/PUT/DELETE: commands with their body);
//   - logs every command outcome from the server's command log (confirmed + round trip, failed or
//     rejected + code) — from ANY device, so commands sent from a real tablet show up too;
//   - logs flight milestones (brake, tug, engines, airborne, AP1) as cut points for media:studio;
//   - logs the best takes: each camera action (CAM › VIEWS travelling plans and picked views) as a
//     shot with its start and end, in logs/<take>.shots.jsonl, for media:studio to keep in the cut
//     (camera-shots.mjs), and each Shot Director take the pilot played from its toolbar panel, read
//     from shot-director.log (shot-director.mjs; session.json "shotDirector": false turns it off).
// Never moves the sim camera, never sends a command, never stops the tug.
// Ends on <session>/STOP, when the pilot closes the window, or after MINUTES (env).
// Inputs also go to logs/<take>.inputs.jsonl ({t, kind, …}, t = seconds into the take).
import { appendFileSync } from 'node:fs';
import { join } from 'node:path';
import { shotTracker } from '../camera-shots.mjs';
import { helpers } from '../lib.mjs';
import { shotDirectorLog, watchShotDirector } from '../shot-director.mjs';

export const watch = true;

/** Runs in the page (serialised by Playwright): reports inputs to window.__rcInput. */
function installInputCapture() {
  if (window.__rcInputCapture) return;
  window.__rcInputCapture = true;
  const NAMED =
    'button,a,input,select,textarea,[role=button],[role=radio],[role=switch],[role=checkbox],' +
    '[role=tab],[role=menuitem],[role=option],[role=slider],[role=spinbutton],[aria-label]';
  const nameOf = (target) => {
    const el = target instanceof Element ? target.closest(NAMED) : null;
    if (!el) return '';
    const labelledBy = el.getAttribute('aria-labelledby');
    const byId = labelledBy
      ? labelledBy
          .split(/\s+/)
          .map((id) => document.getElementById(id)?.textContent ?? '')
          .join(' ')
      : '';
    const label = el.id ? document.querySelector(`label[for="${el.id}"]`)?.textContent : '';
    return (
      el.getAttribute('aria-label') ||
      byId ||
      label ||
      el.getAttribute('placeholder') ||
      el.textContent ||
      el.getAttribute('title') ||
      el.tagName.toLowerCase()
    )
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 80);
  };
  const report = (e) => window.__rcInput?.(e)?.catch?.(() => undefined);
  document.addEventListener(
    'pointerdown',
    (e) => report({ kind: 'tap', control: nameOf(e.target), x: e.clientX, y: e.clientY }),
    true,
  );
  document.addEventListener(
    'change',
    (e) => {
      const el = e.target;
      if (!(el instanceof HTMLInputElement || el instanceof HTMLSelectElement)) return;
      if (el instanceof HTMLInputElement && el.type === 'password') return;
      const value =
        el instanceof HTMLInputElement && (el.type === 'checkbox' || el.type === 'radio')
          ? String(el.checked)
          : el.value;
      report({ kind: 'input', control: nameOf(el), value });
    },
    true,
  );
  document.addEventListener(
    'keydown',
    (e) => {
      if (['Enter', 'Escape', 'Tab'].includes(e.key) || e.key.startsWith('Arrow'))
        report({ kind: 'key', key: e.key, control: nameOf(e.target) });
    },
    true,
  );
  let path = location.pathname + location.search;
  setInterval(() => {
    const now = location.pathname + location.search;
    if (now !== path) report({ kind: 'page', from: path, to: (path = now) });
  }, 400);
}

export default async (ctx) => {
  const { page, context, log, wait, session, config, name, startMs } = ctx;
  const { api, tele, stopRequested } = helpers(ctx);
  const jsonl = join(session, 'logs', `${name}.inputs.jsonl`);
  const t = () => Number(((Date.now() - startMs) / 1000).toFixed(1));
  const record = (entry) => appendFileSync(jsonl, `${JSON.stringify({ t: t(), ...entry })}\n`);
  const shots = shotTracker({
    jsonl: join(session, 'logs', `${name}.shots.jsonl`),
    take: name,
    log,
    t,
  });
  const takeSec = (ms) => (ms - startMs) / 1000;

  // --- The pilot's inputs -------------------------------------------------------------------------
  await context.exposeBinding('__rcInput', (_source, e) => {
    record(e);
    if (e.kind === 'tap') log(`tap › ${e.control || `(${e.x},${e.y})`}`);
    else if (e.kind === 'input') log(`input › ${e.control} = ${e.value}`);
    else if (e.kind === 'key') log(`key ${e.key}${e.control ? ` › ${e.control}` : ''}`);
    else if (e.kind === 'page') log(`page ${e.to}`);
  });
  await context.addInitScript(installInputCapture);
  // A plain load, not go(): go() dismisses toasts by clicking, and this step must click nothing.
  if (!page.url().startsWith(ctx.BASE))
    await page.goto(ctx.BASE + (config.watch?.startPath ?? '/flight/map'), {
      waitUntil: 'domcontentloaded',
    });
  await page.evaluate(installInputCapture).catch(() => undefined);

  // What the app sends: every write request, with its body (commands, pairing, perf…).
  page.on('request', (r) => {
    if (r.method() === 'GET' || !r.url().includes('/api/v1/')) return;
    const path = new URL(r.url()).pathname.replace('/api/v1', '');
    let body = r.postData() ?? '';
    try {
      const json = JSON.parse(body);
      body = JSON.stringify(json.command ?? json);
    } catch {
      /* not JSON */
    }
    record({ kind: 'request', method: r.method(), path, body });
    const type = body.match(/"type":"(camera\.\w+)"/)?.[1];
    if (type) shots.request(type, new URL(page.url()).pathname);
    log(`→ ${r.method()} ${path} ${body.slice(0, 160)}`);
  });
  page.on('response', (r) => {
    const req = r.request();
    if (req.method() === 'GET' || !r.url().includes('/api/v1/') || r.status() < 400) return;
    const path = new URL(r.url()).pathname.replace('/api/v1', '');
    record({ kind: 'http-error', method: req.method(), path, status: r.status() });
    log(`WARNING ${req.method()} ${path} → HTTP ${r.status()}`);
  });

  // --- Command outcomes and flight milestones, polled from the API -----------------------------
  const seen = new Map(); // command id → last logged status
  const first = await api('/commands');
  for (const c of first.json?.recent ?? []) seen.set(c.id, c.status);
  let prev = null;
  let aircraft = null; // the last telemetry, for the shots' context
  const maxMs = Number(process.env.MINUTES ?? config.watch?.maxMinutes ?? 0) * 60_000;
  log(`watching: the pilot has the aircraft and the app${maxMs ? ` (${maxMs / 60_000} min)` : ''}`);

  // Shot Director's takes: from its own log, since it moves the camera without the app.
  const sdFile = shotDirectorLog(
    config.shotDirector?.log ?? (config.shotDirector === false ? false : undefined),
  );
  const shotDirector = sdFile
    ? watchShotDirector({
        file: sdFile,
        take: name,
        add: shots.add,
        t,
        log,
        aircraft: () => aircraft,
      })
    : null;
  if (!sdFile && config.shotDirector !== false)
    log(
      'shot director: no shot-director.log found (set "shotDirector": { "log": "<path>" } in session.json)',
    );

  while (!stopRequested() && !page.isClosed() && !(maxMs && Date.now() - startMs > maxMs)) {
    const r = await api('/commands').catch(() => null);
    for (const c of [...(r?.json?.recent ?? [])].reverse()) {
      if (seen.get(c.id) === c.status) continue;
      seen.set(c.id, c.status);
      const what = `${c.command.type} (${c.target})`;
      record({
        kind: 'command',
        id: c.id,
        type: c.command.type,
        status: c.status,
        outcome: c.outcome,
      });
      if (c.command.type.startsWith('camera.'))
        shots.command(c, takeSec(c.settledAt ?? Date.now()), aircraft);
      if (c.status === 'confirmed') log(`command ${what} → confirmed ${c.roundTripMs ?? '?'} ms`);
      else if (c.status !== 'pending')
        log(
          `WARNING command ${what} → ${c.status} ${c.outcome?.code ?? ''} ${c.outcome?.detail ?? ''}`,
        );
    }

    const s = await tele().catch(() => null);
    if (s?.ok) {
      aircraft = s;
      shots.poll(s.camera);
      const now = {
        brake: s.parkingBrake,
        tug: s.tug?.status ?? null,
        engines: s.enginesRunning,
        airborne: !s.onGround,
        ap1: s.ap1,
        stale: s.stale,
      };
      if (prev)
        for (const [k, v] of Object.entries(now))
          if (prev[k] !== v) {
            record({ kind: 'milestone', [k]: v, ias: s.ias, alt: s.alt });
            log(
              `${k === 'stale' && v ? 'WARNING ' : ''}milestone ${k} → ${v} (IAS ${s.ias.toFixed(0)}, ALT ${s.alt.toFixed(0)})`,
            );
          }
      prev = now;
    }
    await wait(2).catch(() => undefined); // throws once the pilot closed the window
  }
  shotDirector?.stop();
  shots.end();
  log(
    stopRequested()
      ? 'watch ended: STOP'
      : page.isClosed()
        ? 'watch ended: window closed'
        : 'watch ended: time',
  );
};

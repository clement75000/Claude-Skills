// Helpers for a recorded take: read the app's own REST API with the paired device token, and the
// aircraft state as numbers. Nothing here sends a command or touches the sim camera: the session
// only records what the pilot does.
import { existsSync } from 'node:fs';
import { join } from 'node:path';

export function helpers(ctx) {
  const { page, BASE, log, wait, session } = ctx;

  /** First load of the app in this browser (retried: the profile may still be restoring a page). */
  const ensureApp = async (path = '/') => {
    for (let i = 0; i < 3 && !page.url().startsWith(BASE); i++)
      await page.goto(BASE + path, { waitUntil: 'domcontentloaded' }).catch(async (e) => {
        log(`load retry: ${String(e.message).split('\n')[0]}`);
        await wait(1);
      });
    if (!page.url().startsWith(BASE)) throw new Error(`cannot open ${BASE}`);
  };

  /** GET from the REST API with the paired device token. */
  const api = async (path) => {
    await ensureApp();
    return page.evaluate(async (path) => {
      const token = JSON.parse(localStorage.getItem('rc.pairing') ?? '{}')?.state?.token;
      const r = await fetch(`/api/v1${path}`, {
        headers: { authorization: `Bearer ${token}` },
      });
      const text = await r.text();
      let json = null;
      try {
        json = JSON.parse(text);
      } catch {
        /* best effort */
      }
      return { status: r.status, json, text: text.slice(0, 200) };
    }, path);
  };

  /** Aircraft state as numbers: never parse the UI text for this. */
  const tele = async () => {
    const [s, sys, af] = await Promise.all([
      api('/aircraft/state'),
      api('/aircraft/systems'),
      api('/aircraft/autoflight'),
    ]);
    const p = s.json?.position;
    const g = sys.json?.ground;
    const eng = sys.json?.engines;
    const ageMs = s.json ? Date.now() - s.json.sampledAt : Infinity;
    return {
      ok: Boolean(p),
      stale: ageMs > 5000,
      ias: p?.indicatedAirspeed ?? NaN,
      alt: p?.indicatedAltitude ?? NaN,
      vs: p?.verticalSpeed ?? NaN,
      onGround: p?.onGround ?? true,
      parkingBrake: g?.parkingBrake ?? null,
      tug: g?.tug ?? null,
      enginesRunning: ['engine1', 'engine2'].filter((e) => eng?.[e]?.state === 'running').length,
      ap1: af.json?.ap1 ?? false,
      /** What the sim camera shows: { mode, view } (`null` when not read). */
      camera: sys.json?.camera ?? null,
    };
  };

  const stopRequested = () => existsSync(join(session, 'STOP'));

  return { api, tele, stopRequested };
}

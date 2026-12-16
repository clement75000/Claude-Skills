// Lists Shot Director's preset takes, or writes them as take JSON files for director.py.
//
//   node presets.mjs                       # catalogue: id, length, when it applies, aircraft
//   node presets.mjs <out dir> [id …]      # writes <out dir>/<id>.json (all presets if no id)
//
// Reads the presets from the Shot Director checkout it is run from (or SD_REPO), which
// must have had `pnpm install` (zod). Node >= 22.18 runs its .ts sources directly.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const repo = process.env.SD_REPO ?? process.cwd();
const { PRESETS } = await import(
  pathToFileURL(join(repo, 'packages/take-format/src/index.ts')).href
);

const length = (take) => take.shots.reduce((s, shot) => s + shot.durationSec, 0);
const when = (w) =>
  [
    w.onGround === true ? 'ground' : w.onGround === false ? 'air' : 'any',
    w.minGroundSpeedKt != null ? `>=${w.minGroundSpeedKt}kt` : '',
    w.maxGroundSpeedKt != null ? `<=${w.maxGroundSpeedKt}kt` : '',
  ]
    .filter(Boolean)
    .join(' ');

const [outDir, ...ids] = process.argv.slice(2);
if (!outDir) {
  for (const t of PRESETS) {
    const air = t.when.aircraft ? ` only ${t.when.aircraft.join(',')}` : '';
    console.log(
      `${t.id.padEnd(18)} ${String(length(t)).padStart(4)} s  ${when(t.when).padEnd(20)}${air}  ${t.description ?? t.title}`,
    );
  }
} else {
  mkdirSync(outDir, { recursive: true });
  const wanted = ids.length ? ids : PRESETS.map((t) => t.id);
  for (const id of wanted) {
    const take = PRESETS.find((t) => t.id === id);
    if (!take) {
      console.error(`unknown preset: ${id}`);
      process.exitCode = 1;
      continue;
    }
    writeFileSync(join(outDir, `${id}.json`), JSON.stringify(take, null, 2));
    console.log(`${id}.json`);
  }
}

// Fetches the charts of a flight and makes a picture of each, for chart.mjs to draw on.
//
//   node charts.mjs fetch <project> <list.json>   download each chart of the list ("-": the list is on stdin)
//   node charts.mjs picture <chart.pdf> <out.png> [--page 1]   a PDF, or a picture, from this computer
//
// list.json: [ { "name": "gcts-star",             // <airport>-<kind>: the name of its files
//                "url": "https://…/chart.pdf",    // the publisher's own PDF, PNG or JPEG
//                "page": 1 }, … ]                 // optional: the page of a PDF
//
// Each goes to <project>/assets/charts/<name>.pdf as it was published, and to <project>/assets/plain/<name>.png
// at 200 dpi. Nothing is overwritten: a name that is taken gets a number. The last line printed is JSON, one entry
// for each chart in the order of the list: { name, ok, file, picture, pages, page } or { name, ok: false, error }.
//
// Links are often found on the web by a machine, so they are not trusted: https only, public addresses only
// (checked again at each redirect), and only what really is a PDF, a PNG or a JPEG.
import { spawnSync } from 'node:child_process';
import { lookup } from 'node:dns';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { request } from 'node:https';
import { BlockList, isIP } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const MAX_BYTES = 40 << 20;
const MAX_CHARTS = 40;
const REDIRECTS = 5;
const TIMEOUT = 45_000;
const DPI = 200;
const LONGEST = 6000;

const inside = new BlockList();
for (const [net, bits] of [
  ['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16], ['172.16.0.0', 12],
  ['192.0.0.0', 24], ['192.168.0.0', 16], ['198.18.0.0', 15], ['224.0.0.0', 3],
])
  inside.addSubnet(net, bits, 'ipv4');
for (const [net, bits] of [['::', 127], ['64:ff9b::', 96], ['fc00::', 7], ['fe80::', 10], ['ff00::', 8]])
  inside.addSubnet(net, bits, 'ipv6');
export function isPublic(address) {
  const mapped = /^::ffff:([\d.]+)$/i.exec(address)?.[1];
  if (mapped) return isPublic(mapped);
  if (/^::ffff:/i.test(address)) return false;
  const kind = isIP(address);
  return kind !== 0 && !inside.check(address, kind === 4 ? 'ipv4' : 'ipv6');
}
/** The address that was checked is the one that is connected to. */
const publicOnly = (host, options, done) => {
  lookup(host, { ...options, all: true }, (e, list) => {
    if (e) return done(e);
    if (!list.length || list.some((a) => !isPublic(a.address)))
      return done(new Error(`${host} is not a public address`));
    if (options.all) done(null, list);
    else done(null, list[0].address, list[0].family);
  });
};

export function checkUrl(text, from) {
  let url;
  try {
    url = new URL(text, from);
  } catch {
    throw new Error('that is not a link');
  }
  if (url.protocol !== 'https:') throw new Error('only https links are fetched');
  if (url.username || url.password) throw new Error('the link holds a sign-in');
  if (url.port && url.port !== '443') throw new Error('the link names a port');
  if (isIP(url.hostname.replace(/^\[|\]$/g, ''))) throw new Error('the link has a number for an address');
  return url;
}

/** What a file is, by its content. A site that is down answers with a web page. */
export function kindOf(data) {
  if (data.subarray(0, 1024).includes('%PDF-')) return 'pdf';
  if (data.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))) return 'png';
  if (data[0] === 0xff && data[1] === 0xd8 && data[2] === 0xff) return 'jpg';
  return null;
}

function get(url, left = REDIRECTS) {
  return new Promise((done, fail) => {
    const r = request(
      url,
      { lookup: publicOnly, headers: { 'user-agent': 'Mozilla/5.0 (compatible; flight-charts)', accept: 'application/pdf,image/*' }, signal: AbortSignal.timeout(TIMEOUT) },
      (a) => {
        const to = a.headers.location;
        if (a.statusCode >= 300 && a.statusCode < 400 && to) {
          a.resume();
          if (left === 0) return fail(new Error('the link goes round in circles'));
          try {
            get(checkUrl(to, url), left - 1).then(done, fail);
          } catch (e) {
            fail(e);
          }
          return;
        }
        if (a.statusCode !== 200) {
          a.resume();
          return fail(new Error(a.statusCode === 503 ? 'the site is not available now (503)' : `the site answered ${a.statusCode}`));
        }
        const parts = [];
        let size = 0;
        a.on('data', (d) => {
          size += d.length;
          if (size > MAX_BYTES) a.destroy(new Error(`it is larger than ${MAX_BYTES >> 20} MB`));
          else parts.push(d);
        });
        a.on('end', () => done(Buffer.concat(parts)));
        a.on('error', fail);
      },
    );
    r.on('error', (e) => fail(e.name === 'TimeoutError' || e.name === 'AbortError' ? new Error('the site did not answer in time') : e));
    r.end();
  });
}

// Windows' own PDF renderer. It needs Windows PowerShell: PowerShell 7 can't load it.
const RENDER = `
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
[void][Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$ext = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$of = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation\`1' })[0]
$do = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Wait-Of($op, $type) { $t = $of.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(); $t.Result }
$file = Wait-Of ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:CHART_IN)) ([Windows.Storage.StorageFile])
$pdf = Wait-Of ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$n = [int]$env:CHART_PAGE
if ($n -gt $pdf.PageCount) { throw "it has only $($pdf.PageCount) pages" }
$page = $pdf.GetPage($n - 1)
$scale = [Math]::Min([double]$env:CHART_DPI / 96, [double]$env:CHART_LONGEST / [Math]::Max($page.Size.Width, $page.Size.Height))
$o = New-Object Windows.Data.Pdf.PdfPageRenderOptions
$o.DestinationWidth = [uint32][Math]::Round($page.Size.Width * $scale)
$o.DestinationHeight = [uint32][Math]::Round($page.Size.Height * $scale)
$mem = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
$do.Invoke($null, @($page.RenderToStreamAsync($mem, $o))).Wait()
$in = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($mem.GetInputStreamAt(0))
$to = [System.IO.File]::Create($env:CHART_OUT)
$in.CopyTo($to); $to.Dispose()
Write-Output "pages=$($pdf.PageCount)"
`;

/** Makes the picture of one page. Returns how many pages there are. */
export function picture(from, out, page = 1) {
  const kind = kindOf(readFileSync(from));
  if (!kind) throw new Error('it is not a PDF, a PNG or a JPEG');
  if (!Number.isInteger(page) || page < 1) throw new Error(`there is no page ${page}`);
  mkdirSync(dirname(resolve(out)), { recursive: true });
  if (kind === 'png') {
    copyFileSync(from, out);
    return 1;
  }
  if (kind === 'jpg') {
    const r = spawnSync(process.env.FFMPEG ?? 'ffmpeg', ['-v', 'error', '-y', '-i', resolve(from), '-frames:v', '1', '-update', '1', resolve(out)], { encoding: 'utf8', windowsHide: true });
    if (r.status !== 0) throw new Error(`the picture can't be read: ${(r.stderr || r.error?.message || '').trim()}`);
    return 1;
  }
  if (process.platform !== 'win32') throw new Error('a PDF is turned into a picture on Windows only');
  const r = spawnSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-EncodedCommand', Buffer.from(RENDER, 'utf16le').toString('base64')], {
    encoding: 'utf8',
    windowsHide: true,
    timeout: 60_000,
    env: { ...process.env, CHART_IN: resolve(from), CHART_OUT: resolve(out), CHART_PAGE: String(page), CHART_DPI: String(DPI), CHART_LONGEST: String(LONGEST) },
  });
  const pages = Number(/pages=(\d+)/.exec(r.stdout ?? '')?.[1] ?? 0);
  if (r.status !== 0 || !pages || !existsSync(out)) {
    rmSync(out, { force: true });
    const only = /it has only \d+ pages/.exec(r.stderr ?? '')?.[0];
    throw new Error(only ?? 'the PDF can\'t be read');
  }
  return pages;
}

const NAME = /^[a-z0-9][a-z0-9-]{0,60}$/;
async function fetchAll(project, listFile) {
  const list = JSON.parse(readFileSync(listFile === '-' ? 0 : listFile, 'utf8'));
  if (!Array.isArray(list) || list.length > MAX_CHARTS) throw new Error(`the list is not a list of up to ${MAX_CHARTS} charts`);
  const root = resolve(project);
  if (!existsSync(root)) throw new Error(`no project ${root}`);
  const kept = join(root, 'assets', 'charts');
  const plain = join(root, 'assets', 'plain');
  for (const d of [kept, plain]) mkdirSync(d, { recursive: true });
  const tmp = mkdtempSync(join(tmpdir(), 'charts-'));
  const out = [];
  try {
    for (const c of list) {
      const asked = String(c?.name ?? '');
      try {
        if (!NAME.test(asked)) throw new Error('its name may have small letters, digits and "-" only');
        const data = await get(checkUrl(String(c.url ?? '')));
        const kind = kindOf(data);
        if (!kind) throw new Error('the site sent a web page or something else, not a chart');
        let name = asked;
        const taken = (n) => ['pdf', 'png', 'jpg'].some((e) => existsSync(join(kept, `${n}.${e}`))) || existsSync(join(plain, `${n}.png`)) || existsSync(join(root, 'assets', `${n}.png`));
        for (let n = 2; taken(name); n++) name = `${asked}-${n}`;
        const raw = join(tmp, `chart.${kind}`);
        const png = join(tmp, 'chart.png-out');
        writeFileSync(raw, data);
        const page = c.page ?? 1;
        const pages = picture(raw, png, page);
        copyFileSync(raw, join(kept, `${name}.${kind}`));
        copyFileSync(png, join(plain, `${name}.png`));
        out.push({ name, ok: true, file: `assets/charts/${name}.${kind}`, picture: `assets/plain/${name}.png`, pages, page });
        console.log(`${name}: ${relative(root, join(plain, `${name}.png`)).replaceAll('\\', '/')}${pages > 1 ? ` (page ${page} of ${pages})` : ''}`);
      } catch (e) {
        out.push({ name: asked, ok: false, error: e.message });
        console.log(`${asked}: not fetched, ${e.message}`);
      }
    }
  } finally {
    rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
  console.log(JSON.stringify(out));
  if (out.length && out.every((c) => !c.ok)) process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [what, a, b, ...rest] = process.argv.slice(2);
  try {
    if (what === 'fetch' && a && b) await fetchAll(a, b);
    else if (what === 'picture' && a && b) {
      const pages = picture(a, b, rest[0] === '--page' ? Number(rest[1]) : 1);
      console.log(JSON.stringify({ picture: b, pages }));
    } else {
      console.log(readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\nimport')[0]);
      process.exitCode = 2;
    }
  } catch (e) {
    console.error(e.message);
    process.exitCode = 1;
  }
}

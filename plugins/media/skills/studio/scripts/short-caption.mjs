// The caption over a "full" clip of a vertical short, drawn with graphic.mjs (short.mjs uses it):
// an accent bar, a small line in the accent colour, and one to three large white lines at the left,
// over a dark gradient that hides the lower edge of the game's band. It ends above the platforms'
// own text (the bottom 350 px) and clear of their right-hand buttons.
//
// Type is 88 px. A caption that does not fit in 880 px and three lines is set smaller, never cut.
import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const GRAPHIC = join(dirname(fileURLToPath(import.meta.url)), 'graphic.mjs');
const html = (s) => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');

/** The page: `label` is the small line, `text` the large ones, `accent` a colour as 0xRRGGBB. */
export function captionPage({ label = '', text = '', accent }) {
  const color = `#${accent.replace(/^(0x|#)/i, '')}`;
  return `<!doctype html><meta charset="utf-8"><style>
html,body{margin:0;width:1080px;height:1920px;overflow:hidden;background:transparent;color:#fff;font-family:'Segoe UI',sans-serif}
.shade{position:absolute;left:0;right:0;top:1060px;height:860px;background:linear-gradient(transparent,rgba(6,14,28,.78) 45%,rgba(6,14,28,.85))}
.words{position:absolute;left:72px;width:880px;bottom:350px;text-shadow:0 3px 14px rgba(0,0,0,.7)}
.bar{width:96px;height:8px;margin-bottom:18px;background:${color}}
.label{font-size:38px;font-weight:700;letter-spacing:3px;line-height:50px;color:${color};text-transform:uppercase;white-space:nowrap}
.text{font-family:'Segoe UI Black','Segoe UI',sans-serif;font-weight:900;font-size:88px;line-height:1.09;white-space:${text.includes('\n') ? 'pre' : 'normal'};text-wrap-style:balance}
</style><div class="shade"></div><div class="words"><div class="bar"></div>${label ? `<div class="label">${html(label)}</div>` : ''}${text ? `<div class="text">${html(text)}</div>` : ''}</div>
<script>
const fit = (el, size, least, rows) => {
  if (!el) return;
  for (; size > least; size -= 2) {
    el.style.fontSize = size + 'px';
    const high = parseFloat(getComputedStyle(el).lineHeight) * rows + 2;
    if (el.scrollWidth <= 880 && el.offsetHeight <= high) return;
  }
};
fit(document.querySelector('.text'), 88, 40, 3);
fit(document.querySelector('.label'), 38, 20, 1);
</script>`;
}

const draw = (page, png) =>
  new Promise((ok, fail) => {
    let said = '';
    const p = spawn(process.execPath, [GRAPHIC, page, png, '--size', '1080x1920']);
    p.stdout.on('data', (d) => (said += d));
    p.stderr.on('data', (d) => (said += d));
    p.on('error', fail);
    p.on('exit', (code) => (code ? fail(new Error(`caption ${png}: ${said.slice(-800)}`)) : ok()));
  });

/** Draws each `{ file, label, text, accent }` to its PNG `file`, three at a time. */
export async function drawCaptions(captions) {
  const left = [...captions];
  const work = async () => {
    for (let c = left.shift(); c; c = left.shift()) {
      const page = c.file.replace(/\.png$/, '.html');
      writeFileSync(page, captionPage(c));
      // Edge sometimes fails to start while another one is closing: once more, then it is an error.
      await draw(page, c.file).catch(() => draw(page, c.file));
    }
  };
  await Promise.all([work(), work(), work()]);
}

/* global window, document, Element -- installTouchOverlay runs in the page */
// Touch indicator for recorded takes: every tap the step makes on the tablet shows a ring at the
// touch point and a label with the control's name ("Battery 1", "Seat belt signs: move up"), so the
// viewer of the video sees what was touched. Injected into the recording browser only, never into
// the app. Sized for the PiP (tablet 1180 px wide → 576 px in the video, ≈ ×0.5).
// Playwright clicks dispatch real pointer events, so a capture-phase listener sees every tap.
// Actions sent straight to the API (fallbacks) are not taps and show nothing.

/** Runs in the page (serialised by Playwright): no closures over module scope. */
function installTouchOverlay() {
  if (window.__rcTouchOverlay) return;
  window.__rcTouchOverlay = true;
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
    const raw =
      el.getAttribute('aria-label') || byId || el.textContent || el.getAttribute('title') || '';
    // Toggle names carry the state BEFORE the tap ("Battery 1, off"): show the control only.
    const name = raw
      .replace(/\s+/g, ' ')
      .trim()
      .replace(/,\s*(on|off|auto|open|closed|armed|disarmed)$/i, '');
    return name.length > 42 ? `${name.slice(0, 40)}…` : name;
  };
  const install = () => {
    const style = document.createElement('style');
    style.textContent = `
      .rc-touch { position: fixed; z-index: 2147483647; pointer-events: none;
        width: 72px; height: 72px; margin: -36px 0 0 -36px; border-radius: 50%;
        background: rgba(255, 255, 255, 0.28); border: 4px solid rgba(255, 255, 255, 0.95);
        box-shadow: 0 0 0 3px rgba(0, 0, 0, 0.55), 0 0 18px rgba(0, 0, 0, 0.6);
        animation: rc-touch 1s ease-out forwards; }
      @keyframes rc-touch { 0% { transform: scale(0.35); opacity: 1 }
        55% { transform: scale(1); opacity: 0.95 } 100% { transform: scale(1.5); opacity: 0 } }
      .rc-touch-label { position: fixed; z-index: 2147483647; pointer-events: none;
        padding: 6px 14px; border-radius: 8px; background: rgba(0, 0, 0, 0.82);
        border: 2px solid rgba(255, 255, 255, 0.9); color: #fff;
        font: 700 26px/1.2 system-ui, 'Segoe UI', sans-serif; white-space: nowrap;
        animation: rc-touch-label 1.8s ease-out forwards; }
      @keyframes rc-touch-label { 0%, 75% { opacity: 1 } 100% { opacity: 0 } }`;
    document.documentElement.appendChild(style);
    document.addEventListener(
      'pointerdown',
      (e) => {
        const ring = document.createElement('div');
        ring.className = 'rc-touch';
        ring.style.left = `${e.clientX}px`;
        ring.style.top = `${e.clientY}px`;
        document.documentElement.appendChild(ring);
        setTimeout(() => ring.remove(), 1100);
        const name = nameOf(e.target);
        if (!name) return;
        document.querySelectorAll('.rc-touch-label').forEach((l) => l.remove());
        const label = document.createElement('div');
        label.className = 'rc-touch-label';
        label.textContent = name;
        document.documentElement.appendChild(label);
        // Above the finger, kept inside the viewport (below it near the top edge).
        const w = label.offsetWidth;
        const h = label.offsetHeight;
        const x = Math.min(Math.max(8, e.clientX - w / 2), window.innerWidth - w - 8);
        const above = e.clientY - 48 - h;
        label.style.left = `${x}px`;
        label.style.top = `${above > 8 ? above : e.clientY + 48}px`;
        setTimeout(() => label.remove(), 1900);
      },
      true,
    );
  };
  if (document.documentElement) install();
  else document.addEventListener('DOMContentLoaded', install, { once: true });
}

/** Shows the indicator on this context's pages: future loads, and the page already open. */
export async function addTouchOverlay(context, page) {
  await context.addInitScript(installTouchOverlay);
  await page.evaluate(installTouchOverlay).catch(() => undefined);
}

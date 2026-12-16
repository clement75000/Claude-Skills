---
name: verify
description: Check a UI change in a real browser. Serve the app on isolated ports, drive the changed page with Playwright, screenshot it at the sizes that matter, look at the screenshots, then clean up. It adapts to the repo through `.claude/skill-notes/verify.md` (Remote Cockpit: the web app with its mock A32NX API). Use after changing a page or component, when the user asks to check, capture or screenshot a UI change, or to confirm a change works in the running app rather than only in tests.
argument-hint: '<route or component> [what to check]'
---

# Verify a web UI change

1. **Read `.claude/skill-notes/verify.md`** if the repo has one. It gives where a throwaway spec
   goes, the fixtures to use (pairing, fake data), the command that starts isolated servers, the
   viewport projects, the routes, and the gotchas. It wins over the defaults below. Without notes,
   use the repo's Playwright config (`playwright.config.*`) and its existing e2e specs as the model.
2. **Write a throwaway spec** where the Playwright config looks for tests (its `testDir`). It goes
   to `$ARGUMENTS`'s route with `page.goto(<route>)`, brings the page into the state the change is
   about, and takes `page.screenshot({ path, fullPage: true })`. Write the screenshots **outside the
   repo**, in the scratchpad.
3. **Run it on isolated servers**, never on the user's own ports, so the API, the mock and the dev
   server start fresh. Use the notes' command, or the config's `webServer` with its port env vars
   set to free ports.
4. **Look at every screenshot** with Read: the change is there, nothing else moved, no overflow or
   clipped text, and no console errors (`page.on('console')`). Check the sizes that matter for the
   change (phone, tablet portrait/landscape, desktop).
5. **Clean up**: delete the spec and the runner's output folder (`test-results/`), and stop
   anything you started. Report what you saw, with the screenshots' absolute paths.

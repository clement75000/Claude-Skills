# Deliverables: templates

Use the one the task needs. Drop columns that would be empty, and never invent footage, a tempo or a
measurement to fill a cell: write "to confirm". State the frame rate, the size and the total length at the
top.

## Motion specification

```
Purpose    The viewer sees that …
Register   functional | expressive | cinematic      Frequency  …
Canvas     1920×1080, 24 fps (or viewport / device)   Envelope  0–900 ms
Primary    …            Stays still  …
```

| Element  | Start         | Duration | From → to                  | Easing               | Purpose                   | Transition out                           | Depends on |
| -------- | ------------- | -------- | -------------------------- | -------------------- | ------------------------- | ---------------------------------------- | ---------- |
| Sheet    | 0 ms          | 280 ms   | y 24 → 0 px, opacity 0 → 1 | `(0.22, 1, 0.36, 1)` | Comes from the bottom bar | y 0 → 16, fade, 190 ms, `(0.4, 0, 1, 1)` | Tap        |
| Backdrop | 0 ms          | 200 ms   | opacity 0 → 0.4            | linear               | Focus on the sheet        | 150 ms                                   | Sheet      |
| Title    | Sheet + 60 ms | 200 ms   | opacity 0 → 1              | linear               | Read after arrival        | with the sheet                           | Sheet      |

Then: **Interrupted** (what happens) · **Reduced motion** (the replacement) · **Tokens** (new or reused) ·
**Check** (how to see that it works). For video, replace the first two by **Sound** and **Hold**.

### Keyframe description

When the target is a tool with keyframes, list them per property:
`frame | value | ease in | ease out | note`. Mark contact, extreme and hold frames.

### Timeline sketch

Shows overlap better than a table. One column = a fixed time, stated.

```
50 ms/col   0         500
Sheet       ██████
Backdrop    ████
Title        ·████
```

## Storyboard

| #   | Time | Frame (what we see, size, subject position) | Camera | Action | Sound / voice | On-screen text | Purpose | To next |
| --- | ---- | ------------------------------------------- | ------ | ------ | ------------- | -------------- | ------- | ------- |

Add small ASCII or SVG frames when the composition matters. Describe what is _in the frame_, not the idea
("close on hands, left third, cup steaming right", not "a cosy feeling").

## Shot list

| #   | Shot | Size · lens · angle | Movement and its reason | Start | Duration | Energy 1–5 | Direction | Needs | Priority |
| --- | ---- | ------------------- | ----------------------- | ----- | -------- | ---------- | --------- | ----- | -------- |

_Priority_: must / should / extra. Order the list by story, then add the shooting or rendering order if it
is different.

## Camera movement plan

Per moving shot: first frame · last frame · path (type, distance or angle) · speed and easing (ease-in,
steady, ease-out, in seconds) · look-at target · lens · foreground for parallax · the sentence "The camera
moves so that the viewer …".

## Edit plan

| #   | In–out (timeline) | Source in–out | Shot | Speed | Transition in, with its reason | Audio (J / L, music cue) | Graphic | Purpose |
| --- | ----------------- | ------------- | ---- | ----- | ------------------------------ | ------------------------ | ------- | ------- |

Above it: energy curve, runtime, frame rate. Below it: missing shots, music and licence, the frames to
check.

## Cue sheet

| Time | Frame | Musical event | Visual event | Move starts at | Strength 1–3 |
| ---- | ----- | ------------- | ------------ | -------------- | ------------ |

## Motion review

```
Verdict      Two sentences: what it does for the viewer now, and the biggest problem.
Seen         What was inspected (strip, code, running page), and what wasn't.
Keep         What works, and why.
Findings     Ranked table below.
Remove       Movements to delete.
Next pass    The one change to make first, and how to check it.
```

| #   | Element, `file:line` or timecode | Now | Viewer effect | Change to | Why | Check |
| --- | -------------------------------- | --- | ------------- | --------- | --- | ----- |

Don't add a score unless asked: a ranked list is more useful.

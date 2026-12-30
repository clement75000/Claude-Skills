# Workflows

Each step ends with something written or visible. Scale it: a button takes a minute, a film keeps every
step. Ask the user only what you can't decide (brand rules, footage they have, length, a licence); otherwise
choose, and say what you assumed. The templates are in `deliverables.md`.

## A. Design an animation

1. **Objective.** Answer the ten questions of SKILL.md. Write the purpose in one sentence with the viewer in
   it: "The viewer sees that…". Stop here if no motion is the better answer.
2. **Visual hierarchy.** Primary, secondary, still. One primary per moment.
3. **Key poses or states.** Start, end, and the extremes between them (anticipation, contact, overshoot).
   Each pose must be a good still. For interfaces add: interrupted, reversed, reduced motion, empty and
   error.
4. **Timing.** Total envelope, then the main action, then the holds. Block it with stepped or plain keys and
   check that it reads _before_ adding curves.
5. **Easing.** One choice per role, each with its reason (`timing-and-easing.md`).
6. **Secondary motion.** Overlap, stagger, settle, reactions (`choreography.md`). Each one names what it
   supports.
7. **Implement** in the project's stack. Numbers in one place.
8. **Review and refine.** SKILL.md's review: strip, spacing, key moments. Change one thing at a time, and do
   at least one subtraction pass.

**Output**: the motion spec table, the code or keyframes, and what was checked.

## B. Plan a cinematic sequence

1. **Narrative intent.** One line: at the end, the viewer _knows / feels / wants_ … What is the question at
   the start, the turn, the answer?
2. **Essential shots.** The three to five without which the story fails. Everything else must support one of
   them.
3. **Order.** Cause before effect, or effect first to create a question. Write the energy (1–5) of each
   shot.
4. **Framing and camera.** For each: size, angle, lens, subject's screen position, the move _and its
   reason_, first and last frame (`cinematography.md`). Mark S or M.
5. **Durations.** Read + event + feeling. Sum them against the target length and _remove shots_ if it is
   over.
6. **Transitions.** Cut by default. For each join, write what carries over: movement, shape, sound, idea
   (`video-editing.md`).
7. **Rhythm.** Look at the list of durations and energies. Is there contrast, a peak, a rest after it?
8. **Continuity.** Walk through each pair: direction, side of the line, size step, eye trace, light, speed.
   Fix it in the plan, where it is free.

When footage already exists, start with a log (clip, usable in–out, size, direction, energy), and write the
plan from what is really there. Name the missing shots instead of assuming them.

**Output**: storyboard or shot list, camera plan, edit plan, with the total runtime and the risks.

## C. Improve existing motion

1. **Observe.** Watch through frames, read the code or the keys. Write the facts first: values, curves,
   order, frame times. Restate the purpose; if nobody knows it, that is the first finding.
2. **Timing and easing.** Durations against distance, frequency and register. A curve per role? Holds? Use
   the diagnosis table in `timing-and-easing.md`.
3. **Unnecessary movement.** Mentally remove each one. What is lost? List what to delete before what to add.
4. **Continuity.** Speed at interruptions and joins, direction, origin, sound.
5. **Choreography.** One leader? Overlap? The total envelope?
6. **Corrections.** Rank by effect on the viewer. Each: element, current → new value, reason, how to check.
   Keep what works, and name it, so that nobody "fixes" it.
7. **Explain** the cause, not only the symptom: one cause (a global `all 0.5s ease`) often explains five
   findings.

If asked to fix, apply from the top, then compare the strips before and after. If asked to review, change
nothing.

**Output**: the review template. Three to seven findings that matter, not thirty.

## D. Design motion to music

1. **Structure.** Tempo, meter, sections with times. Say how you know them, and with what precision.
2. **Beats, phrases, transitions.** Mark the downbeats, phrase starts, the drop, hits and silences on the
   timeline in frames (`video-editing.md`, Music).
3. **Rhythmic pattern.** Choose what follows the music at each level: sections = scenes, downbeats = main
   events, beats = movement inside the shot, texture = ambient. Choose one motif (a push on the bar, say)
   and vary it.
4. **Main events first.** Place the three to five hits that must land: the impact frame on the beat, and the
   start counted back from it.
5. **Natural pacing.** Fill between the hits from the action and the story. Text keeps its reading time even
   if the beat says otherwise.
6. **Thin it out.** Count the synced cuts. If more than about half fall on a beat, move or remove some. Keep
   one passage without sync before the peak.

Check with frames at each marked hit (the frame before and the impact frame), and ask the user to listen:
you can't hear the result.

**Output**: a cue sheet (time, frame, musical event, visual event, strength), then the edit plan or the
motion spec.

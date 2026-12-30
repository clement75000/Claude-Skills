# Validation: what a script can prove, what needs eyes

## Structural checks: `U check <id>`

Errors: a broken schema or reference; a color outside the palette, reserved for someone else, or over the saturation
limit; a contrast that is too low; a scene at an undefined time or in an unknown outfit; a fact that replaces
nothing; a field both locked and variable; a locked decision, essential anchor or prohibition changed since the release;
a missing file.

Warnings: unfinished fields, look-alikes, nothing locked in a character's look, no reference picture, anchors all
in one domain, too many of them, generated files that are out of date.

**It doesn't say that the universe is good, original or beautiful.** Never present a clean check as that.

## Validate an asset (workflow E)

1. **Open it**: the picture, a strip of frames, the script. From a description alone, say that it is only that.
2. **Observe before you compare.** Write what you see as a partial record, in a temporary file, before you
   reread the canon, or you will see what you expect. Leave out what isn't visible.

   ```json
   { "visual": { "shape": "cone", "colors": { "body": "#EDE4D4", "band": "#8E2F2A" }, "eyes": "two round holes, one eye-width apart" } }
   ```

   Colors: measure them on a lit, flat area if a tool is available (`ffmpeg`, an image library), and don't
   guess a hex by eye. Give a palette token when you recognise it but can't measure it.
3. `U compare <id> <record> <file>`.
4. **Judge** the findings marked `judge` (the words differ: does the meaning?), the `notCovered` fields, and the
   `lookFor` questions, one by one.
5. **Report** in the form below.

| Severity       | Meaning                                                                       | Do                                     |
| -------------- | ----------------------------------------------------------------------------- | -------------------------------------- |
| **critical**   | Breaks a lock, an essential anchor or a prohibition                           | Reject, and make it again              |
| **major**      | Differs from approved canon, or outside an allowed variation                  | Correct before use                     |
| **minor**      | The canon is silent, or the variation is allowed but not listed               | Accept, or add to the canon            |

`compare` ranks single fields. Raise the severity yourself when an anchor or a prohibition is broken in the picture
as a whole, whatever its verdict. "No measured deviation" covers only what you wrote down.

```markdown
**<asset>** against <record>, <universe> <version>: reject | correct | accept
Seen in: <picture, frames, text>. Not checkable here: <what>

| Severity | What differs | Canon | Seen | Fix |
| -------- | ------------ | ----- | ---- | --- |

Judgement: <what a script can't say, with the reason>
```

A fix is an instruction that can be carried out: "band: cobalt #2B4C9B, one eye-hole high, under the eyes; add `red
band` to the negatives". Not "make it more on-model". When the same deviation comes back three times, the canon is
probably at fault: the feature is too weak or too hard to draw. Propose a change (workflow F).

For a scene or a script: read it with its `screenwriting` package. Check world rules, behavior, who knows what,
continuity and prohibitions, and quote the line.

## Judgement: evaluate a universe

Use it before the first release, and when a series tires. Give a sentence of evidence for each, then the most useful
change. Don't average them: a number would hide the one that fails.

| Criterion                     | Ask                                                                            | A script can help with      |
| ----------------------------- | ------------------------------------------------------------------------------ | --------------------------- |
| **Originality**               | Swap test: what else could this be? What did you see first, and reject?        | –                           |
| **Recognizability**           | Without the logo, the lead and the color, is it still this universe?           | Number and spread of anchors |
| **Visual coherence**          | Can you derive the shape, light and material rules from the law?               | Palette, contrast           |
| **Narrative coherence**       | Do the conflicts come from the law? Do the rules cost something?               | Facts, references           |
| **Character consistency**     | Do two pictures from two tools show the same person?                           | `compare`, look-alikes      |
| **Environmental consistency** | Without people, is it still this world, and this place?                        | Colors, times               |
| **Motion consistency**        | As shadows, who is who? Does the signature behavior appear?                    | –                           |
| **Extensibility**             | Invent a character, a place and an episode now. Did the rules help, or block?  | Variables, locks            |
| **Production usability**      | Can the user's tools make this forty times? What did the first try get wrong?  | Missing references          |
| **Portability**               | Give one package to a fresh reader or tool: what did it get wrong?             | Schema, size of the package |

You designed it, so you are its worst judge. Say so, prefer evidence (a real picture, a real episode) to your
opinion, and suggest that the user or `media:art-director` look at the frames.

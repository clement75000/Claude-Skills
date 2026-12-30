# Characters

Look at the existing cast first: `extract <id> --for image --characters all`. You are designing a population,
and the newcomer's job is to be impossible to confuse with anyone in it.

## Population

- Decide what is **shared** (construction, face system, materials) and what **differs** (form, height, lead
  color, one feature). `characterDesign` says it once for everyone.
- Two characters differ in at least two of: form, height, lead color. `check` warns when all three match.
- Line everyone up in silhouette at the same scale. Contrast of size and rhythm makes a cast.
- Name them by a rule that belongs to the world.

## The person

Role, personality, motivation, relationships, behaviors, traits. Give each a **want that a camera could see**,
a contradiction, and one habit that nobody else has. A relationship is written from this character's side: the
other one may see it differently. For depth, `story:screenwriting-storytelling` can develop them.

Then make the design say it. A form that contradicts the personality is interesting; one that ignores it is
decoration.

## The visual record

Write each field so that it can be pasted in a prompt, and measured on a picture:

| Field          | Write                                                          | Not                    |
| -------------- | -------------------------------------------------------------- | ---------------------- |
| `canonical`    | One paragraph that fits this character and no other            | A biography            |
| `shape`        | One or two words: `cone`, `bent reed`                          | "Dynamic"              |
| `height`       | A number, in the unit of `characterDesign.unit`                | "Tall"                 |
| `proportions`  | Ratios: "head is one quarter of the body"                      | "Well proportioned"    |
| `eyes`, `face` | Count, form, spacing in eye-widths, position                   | "Expressive"           |
| `colors`       | Part to palette token, lead color first                        | Hex values             |
| `features`     | One to three marks, each with its side and place               | A list of ten          |

Three strong features survive an image model; ten don't. Avoid what the user's tool draws badly (counts above
five, small text, exact patterns) in anything you intend to lock.

## Costume

`wardrobe` holds outfits by id; `default` is the usual one. Each says when it is worn, its silhouette,
materials, accessories and colors. Clothes change, so identity can't rest on them: features that a coat would
hide are not enough. Universe-wide rules (what clothes mean here, seasons, forbidden cuts) go to `costume`.

## Performance

How this one expresses joy, doubt and anger **with this body**: range, gestures, posture, movement, limits.
Give numbers when it moves in a particular way (seconds per step, largest angle). Say what they never do.

## What is locked, what may vary

- `locks`: usually `canonical` and `visual`, or the single fields of `visual` when one of them may vary.
- `variations`: a path, a note, and when possible the values: `"allowed": [...]` or `"min"`/`"max"`.
- `forbidden`: the mistakes that will happen, not the ones that can't. Look at the form and ask what a model
  or a tired artist will take it for (a cone becomes a party hat), then ban that, with keywords in `negative`.

A character must stay the same through pose, angle, outfit, place and light. Test it: imagine it from
behind, in the dark, in close-up. What still identifies it? If nothing does, add a feature that is visible there.

## Prompts and pictures

The generation prompt is **built from the record** (`guidance.prompts` in an image package, and the Bible), so
it can't disagree with it. Adapt the wording to a tool if you must, but don't store the adapted text as canon.

Reference pictures, most useful first: front view at rest on a plain ground; turnaround; expression sheet; line-up
with the cast; outfits. Give the tool pictures and prompt together. Register each one as an asset whose
`shows` says what to take from it and what to ignore.

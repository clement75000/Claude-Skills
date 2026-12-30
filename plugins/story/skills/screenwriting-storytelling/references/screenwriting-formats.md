# Formats: from logline to script

Give the one that answers the request, at the length its reader expects. Before a script: title, format, target length.

**Contents**: [Which](#which-document) · [Development](#development-documents) · [Screenplay](#screenplay) ·
[Two-column AV](#two-column-av-script) · [Visual script](#visual-script) · [Storyboard](#storyboard-descriptions) ·
[Trailer and short](#trailer-and-short-form)

## Which document

| The user needs to…                      | Give                                | Size                                        |
| --------------------------------------- | ----------------------------------- | ------------------------------------------- |
| Test or compare ideas                   | Story concepts, or loglines         | A few lines each, 3 options at most         |
| Sell it to someone                      | Creative pitch                      | Half a page to two pages                    |
| See the whole story                     | Synopsis (with the ending)          | One paragraph to one page                   |
| Feel the film before the script         | Treatment                           | 1–2 pages for a short, 5–15 for a feature   |
| Check the mechanics                     | Beat sheet, or outline              | A line per beat / a paragraph per scene     |
| Plan production                         | Scene breakdown (in SKILL.md)       | A row per scene                             |
| Shoot fiction                           | Screenplay                          | About one page a minute                     |
| Work on voices                          | Dialogue script                     | Dialogue, with the minimum of action        |
| Make a corporate, web, tutorial or documentary piece | Two-column AV script   | Timed rows                                  |
| Make a film with no words               | Visual script                       | One line or paragraph per image             |
| Draw it                                 | Storyboard descriptions             | A frame per beat                            |
| Know if a script is good, or fix it     | Coverage, or a revision plan        | `script-review.md`                          |

## Development documents

- **Logline**: see `dramatic-construction.md`. Offer variants only if they change the angle.
- **Concept**: title, format and length, logline, tone in one sentence, the central tension, why it isn't the version
  everyone has made, one image.
- **Pitch**: opening image or question → the person and the trouble → how it develops → what it is really about → why
  now, for whom. Give the ending to a producer; hold it back for an audience. No "it's X meets Y" on its own.
- **Synopsis**: present tense, cause and effect, ending included. Names in capitals at first mention. No praise.
- **Treatment**: present-tense prose that reads like the film: scenes, tone, key moments, little or no dialogue.
- **Beat sheet**: `# | what happens | what it changes | what the audience feels or knows`. No framework labels unless
  they help.
- **Outline**: for each scene, heading, the action in a few sentences, and the turn.

## Screenplay

Standard spec-script conventions (US; the usual reference in international production):

- Courier 12 pt, US Letter or A4, one page ≈ one minute on average. Left margin 1.5 in, others about 1 in. From the
  left edge of the page: dialogue at about 2.5 in, parentheticals 3.1, character names 3.7.
- **Scene heading**: `INT.` / `EXT.` / `INT./EXT.` + `PLACE` + `- DAY` / `NIGHT` (`CONTINUOUS`, `LATER` when needed). One
  for each change of place or time.
- **Action**: present tense, short paragraphs (up to 3–4 lines), only what is seen and heard. A character's name in
  CAPITALS at the first appearance, with an age and one telling detail. Capitals for a sound or prop only when it is
  crucial.
- **Character** cue, with `(V.O.)` for a voice from outside the scene's space or time, `(O.S.)` for someone present but
  out of frame, `(CONT'D)` for a speech resumed after an action.
- **Transitions**: the cut is understood. `CUT TO:`, `SMASH CUT TO:`, `MATCH CUT TO:` only when they carry meaning.
- No scene numbers, camera directions, music titles or credits in a spec script. Those are added for production.
- **Television**: sitcoms and series vary (teaser, act breaks, double-spaced multi-camera). Follow the show's bible or
  sample; if there is none, say which convention you used.
- Other countries differ (French scripts often number the scenes and describe less technically). Follow the
  user's market if they give it.

Write files in **Fountain** (`.fountain`): plain text that most screenwriting software imports, and that prints in the
right layout. Essentials: a blank line before headings, cues and action; a cue in capitals on its own line with the
dialogue directly beneath; `(parenthetical)`; `CUT TO:` on its own line, in capitals, ending in `TO:`; `!` forces action,
`@` a cue that isn't in capitals, `.` a heading; `[[note]]` for comments; `Title:`, `Credit:`, `Author:`, `Draft date:`
at the top. In chat, put it in a code block.

```
INT. BUS DEPOT, LOST PROPERTY - NIGHT

Shelves to the ceiling. Umbrellas, by length. Crutches. A wedding cake in a box marked TUESDAY.

IRMA (58), cardigan over the uniform, writes a label. She has beautiful handwriting and presses too hard.

A tap on the glass. DARIO (30s), out of breath, empty-handed.

                    DARIO
          You're closed.

                    IRMA
          What did you lose?

He looks at the shelves. Too long.

                    DARIO
          Do people come back for the crutches?
```

(The indents are for reading here; in a `.fountain` file they aren't needed.)

## Two-column AV script

For anything where picture and voice are planned side by side. Each row is one idea. The columns must not say the same
thing.

| #   | Time      | Picture                                               | Sound                                             |
| --- | --------- | ----------------------------------------------------- | ------------------------------------------------- |
| 1   | 0:00–0:06 | A hand stops above a red valve. The label is worn off. | Pumps. **V.O.** Nobody has turned this since 1974. |

Mark the sound: **V.O.** narration, **SYNC** speech in the picture, **SFX**, **MUSIC** (its job, not a title), **TEXT**
in the picture column. Check that the words of each row fit in its time (`short-form-storytelling.md`). Times are the
writer's estimate until there is a cut: say so.

## Visual script

For wordless work. Numbered images, present tense, with sound as an actor:

```
3. The hangar door is open the width of a man. The light stops at the wheels.
   Sound: a chain, somewhere, still swinging.
   So: someone has just left.
```

The `So` line is what the audience understands. It is for the team and never appears on screen. Put the narrative
sentence and the first and last images at the top (`cinematic-narratives.md`).

## Storyboard descriptions

A frame per beat: **what is in it** (subject, size, position, what is behind), **what changes during it**, **what we
must notice**, **the narrative link to the next**. Describe the frame, not the idea of the frame. If a motion or
production skill is available, stop there and hand it over for lenses, moves and lengths. Otherwise propose framing
and a rough duration, marked as suggestions.

## Trailer and short-form

- **Trailer structure**: `# | what we see and hear | the question it raises | what it hides`, with the line of
  dialogue or text in full.
- **Short video script**: the promise in a line, then a two-column or visual script, then the text on screen, and the
  last image. For a presenter, write the spoken words in full with the actions in brackets.

# The contract with client skills and tools

Skills don't call each other and don't share state. What they share is the repository. So the contract is a
file: a **Universe Context Package**, `universes/<id>/contexts/<name>.json`, described by
`schemas/context-package.schema.json`. It is plain JSON with no reference to a model or a tool, so any agent,
script or person can use it.

## Ask for a package

```sh
node "$D/scripts/universe.mjs" extract <id> --for <client> [scope] [--save [name]]
```

| Scope                                        | Gives                                                                              |
| -------------------------------------------- | ---------------------------------------------------------------------------------- |
| `--episode ep03 --scene s2`                  | The people, place and objects of the scene, the outfits worn, its light, the facts true by then |
| `--episode ep03`                             | The same for all its scenes                                                        |
| `--characters a,b --locations c --objects d` | These, without an episode. `all` takes every approved one                          |
| nothing                                      | The global rules only                                                              |

Objects that belong to someone in scope come along. Without `--save` the package goes to the standard output.
An error in the canon stops the extraction, so a broken rule can't spread.

## Who receives what

Every package has the identity, **all essential anchors, all universe prohibitions**, the prohibitions of
each entity in scope, the motifs, and the continuity. Then, by client (`scripts/clients.json` is the exact list):

| Client          | Global rules                                         | Of each character                                   | Of each place             |
| --------------- | ---------------------------------------------------- | --------------------------------------------------- | ------------------------- |
| `screenwriting` | narrative, population, environment                   | role, personality, motivation, relationships, performance, voice | purpose, times, landmarks, layout, links |
| `motion`        | motion, camera, composition, light                   | form, height, proportions, performance              | look, landmarks, layout   |
| `image`         | all visual, characters, costume, environment, objects | full look, outfit, expressions; prompt              | full look; prompt         |
| `video`         | visual, costume, environment, motion, camera, sound  | full look, outfit, performance, voice; prompt       | full look, ambience; prompt |
| `sound`         | sound, materials                                     | size, surface, voice                                | ambience                  |
| `full`          | everything                                           | everything                                          | everything                |

A new kind of client is usually `full` with a narrow scope. If it returns often, add an entry to
`clients.json` and to the schema.

## What is in it

| Part            | Content                                                                                                     |
| --------------- | ----------------------------------------------------------------------------------------------------------- |
| `howToUse`      | The rules for the reader, so the file makes sense alone                                                     |
| `universe`      | Id, version, `released` (false: made from a draft), and a digest of the canon                               |
| `request`       | The scope. `release` uses it to make the package again                                                      |
| `global`        | `identity`, `anchors`, `forbidden`, `variables`, `motifs`, `rules`                                          |
| `entities`      | `characters`, `locations`, `objects` in scope                                                               |
| `production`    | The episode, the scene, its light, and `continuity`                                                         |
| `guidance`      | `positive`, `negative`, `references`, `variations`, `criteria`; for image and video also `style` and `prompts` |
| `omitted`       | Ids that exist but are out of scope                                                                         |
| `warnings`      | Drafts and unapproved entities                                                                              |

The same canon and the same request always give the same file: there is no date in it. Compare `digest` to know whether
a package is current. `check` reports the saved ones that are not, and `release` makes them again, except those of a frozen
episode.

For an image tool: `style`, then the `prompts` of what is in the frame, then the action; `negative` in the negative
prompt if the tool has one, otherwise state the opposite in positive words; attach the pictures in `references`.
In `image` and `video` packages, `negative` has only the prohibitions that come with keywords; all of them are
in `criteria`.

## What a client does

1. Look for a package given in the brief, then in `universes/*/contexts/`.
2. Follow `howToUse`. The user's direct request wins over the package, but say what it contradicts.
3. Don't edit the package or the canon. If something is missing, ask for it, or propose it as new.
4. When done, answer `criteria`, and give back: universe and version used, deviations with their reason, and
   **new facts** for the canon.

A client that knows nothing of universes still works: paste the package, or its path, in the brief.

## What comes back

The keeper (this skill) checks the result (workflow E), then records what is new: facts in the episode, new entities as
`experimental` records, then a release. Nothing becomes canon because it appeared in a picture.

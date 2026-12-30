# Workflows

`U` = `node "$D/scripts/universe.mjs"`. Each step names what must be true before the next one.

## A. Create a universe

1. **Brief.** Audience, format, length, how many episodes, tools and budget, what the user loves and refuses. Ask only
   for what would change the law; otherwise state your assumptions.
2. **Explore.** Three directions with different laws (`universe-identity.md`). _Done when_ one is chosen: by the user,
   or by you if they asked you to decide.
3. **Identity.** `U init <id> --name "<Name>"`. Write `identity`, `anchors`, `variables`, `motifs`, `forbidden`. _Done
   when_ the swap test passes.
4. **Rules.** Visual, then environment and objects, characters and costume, motion and camera, sound, narrative. Mark
   what isn't used. _Done when_ each section follows from the law and has at least one number or prohibition.
5. **Entities.** A small first cast and one or two places (workflows B and C): the fewest that make an episode
   possible. Characters are designed together, for contrast.
6. **Test.** Outline one episode, write one key frame, and invent a new object with the rules alone. Fix the rules that
   didn't help. _Done when_ `U check` has no error and no unfinished field.
7. **Judge** with the ten criteria of `consistency-validation.md`. Show the user the law, the anchors and the cast.
8. **Release.** `U release <id> --summary "…"`, once approved. Then the packages the user needs next.

## B. New character

1. `U check <id>`, then `U extract <id> --for full --characters all`: rules and cast.
2. What does the cast lack: a form, a size, a temperament, somebody who says no? Three one-line concepts, keep one.
3. `U new <id> characters/<id>`. Role, want, form, features, colors, outfit, performance, voice, variations,
   prohibitions, locks (`character-design.md`).
4. Relationships: write the new side. Leave the others' records alone, unless the user wants their feelings to change.
5. Picture: make it, or write the asset's brief.
6. `U check`, the silhouette line-up, then `approved`, then `U diff`: only the expected records may appear. Release.

## C. New location or object

The same path: rules (`U extract <id> --for full --locations all`), purpose, what it inherits and bends,
architecture, colors, lighting by time, landmarks, layout, links (`environment-design.md`). `U new <id>
locations/<id>` or `objects/<id>`. Add the way back in the neighbour's `near` when that record isn't locked. Check, approve,
release.

## D. New episode

1. `U check <id>`. Then a package for the writer. Before the scenes exist, give the likely cast and places:

   ```sh
   node "$D/scripts/universe.mjs" extract <id> --for screenwriting --characters all --locations all --save ep03-writing
   ```
2. **Write** the episode with it: `story:screenwriting-storytelling` if available, given the path of the package;
   otherwise write it yourself.
3. `U new <id> episodes/ep03`. Enter the scenes (place, time, who, outfit and state, objects) and the facts.
   New people and places go through B and C first. `U check` finds unknown times, outfits and names.
4. **Scene packages** for production, one for each client and scene that needs it:
   `U extract <id> --for motion --episode ep03 --scene s2 --save`, and the same with `image`, `video` or `sound`.
5. **Produce**, then validate the results (E).
6. Set the episode to `approved` when the story is settled: its facts then count for later episodes. Release. When it is
   published, `U freeze <id> episodes/ep03` and release.

## E. Validate an asset, a scene or a script

Load the record → observe → `U compare` → judge → severity → fixes → report. The steps and the form of the report are in
`consistency-validation.md`.

## F. Evolve

Impact → proposal → the user's word for anything locked → edit → `U diff` → `U check` → `U release`. The details, and what is
major or minor, are in `universe-bible.md`. Before you touch an essential anchor, say what the audience would no
longer recognize, and offer the change that keeps it: a new place, a new season, an exception with a date.

## G. Import and go on

`U import <bundle>`, copy the pictures, `U check`, read `BIBLE.md`, then B to F. For a document in prose, see
`universe-bible.md`, _Import_.

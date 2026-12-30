# Narrative identity

Not the stories: the kind of story that this world makes. A writer who has only the `screenwriting` package
should be able to invent an episode that nobody planned, and that fits.

| Field         | Decide                                                                                                  |
| ------------- | ------------------------------------------------------------------------------------------------------- |
| `tone`        | How the narrator looks at people: amused, exact, tender. And what it never does to them                 |
| `scale`       | What is big here? A lost key or a lost planet, not both                                                 |
| `themes`      | Two or three questions that the series keeps asking without answering                                    |
| `humor`       | Its mechanism (delay, literalness, politeness under pressure), not "funny"                              |
| `emotions`    | The range, and its two ends                                                                             |
| `conflict`    | Where trouble comes from. Tie it to the law: that is what makes it impossible elsewhere                 |
| `boundaries`  | What the stories never do or show                                                                       |
| `worldRules`  | Laws with consequences, stated as facts: "a weight that leaves a beam tilts it for everyone else"       |
| `behavior`    | How people here usually react: what is polite, shameful, ordinary                                       |
| `patterns`    | The usual shape of an episode, and which part may be broken                                             |

- **World rules cost something.** A rule that never prevents anyone from doing anything is scenery.
- Three to six rules. Each new one has to be checked against every existing episode.
- Say what is **deliberately unexplained**, so that nobody explains it by accident.
- Test: write three loglines in different tones (a farce, a quiet one, a mystery). If one of them could happen in
  our world without loss, the law isn't used. If all three have the same turn, the rules are too narrow.
- No story? Set `narrative` to not used. A teaching or abstract universe may still have `patterns` (how an
  idea is opened, turned and closed) and `boundaries` (what it never simplifies).
- `story:screenwriting-storytelling` writes no violence. If the universe allows some, tell the user about this
  difference before handing over.

## Continuity

An episode's `facts` record what it makes true for later: about whom, from which scene, and which earlier
fact it `replaces`. Write only what could be contradicted: "her cord has a red knot", not "they had a nice
day". A package gives a scene the facts that are already true at that point, never those of the future.
Order comes from `number`, which is story order. Facts of an `experimental` episode stay in that episode.

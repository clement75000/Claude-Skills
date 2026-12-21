# Inventing a scenario

A finished video is a **story for the viewer**, not a reel of nice shots. Write the story first,
then choose the flight and the shots that tell it. `scenario.py check` refuses a scenario without one.

## The story

Two sentences come before anything else:

- **question**: what the viewer wants to find out. "Can a two-seater get out of this valley before
  the storm closes it?"
- **answer**: what they get at the end. If the last shot doesn't answer the question, change one of them.

Then five beats, in this order. Each one names its shots and says what the viewer learns or feels.

| Beat | Its job | Typical shots |
| --- | --- | --- |
| `promise` | The first 3 seconds: the best image, or the problem | the ridge, the cloud wall, the tiny strip |
| `world` | Who, where, when, and what is at stake | parked aircraft at dawn, the airport in its valley |
| `effort` | The flight works towards the goal | taxi, take-off, climb, the route |
| `turn` | Something changes: the weather, the terrain, a second aircraft, the light | cloud ahead, the pass, a tight turn |
| `payoff` | The answer, then a quiet last image | touchdown, engine off, the view from the stand |

- A shot that serves no beat is dropped, however beautiful it is.
- Consecutive shots are linked by cause ("so", "but"), not only by time ("and then").
- The aircraft is the character: show it small against the obstacle, then close when it matters.
- Keep screen direction: an aircraft flying left keeps flying left until the turn.
- Light, music and pace follow the beats. The score's big moments land on `turn` and `payoff`.
- On-screen words or narration say only what the picture can't: the place, the stakes. A few words.
- Each Short is a small story too, with its own question and answer. It isn't a slice of the long video.
- Don't invent facts. The premise can be fiction; airport, terrain and aircraft facts must be true.

```json
"story": {
  "question": "…", "answer": "…",
  "beats": [
    { "beat": "promise", "viewer": "This valley has only one way out", "shots": ["ridge-wide"] },
    { "beat": "world", "viewer": "…", "shots": ["stand-dawn"] },
    { "beat": "effort", "viewer": "…", "shots": ["roll", "climb"] },
    { "beat": "turn", "viewer": "…", "shots": ["cloud-wall"] },
    { "beat": "payoff", "viewer": "…", "shots": ["touchdown", "engine-off"] }
  ]
}
```

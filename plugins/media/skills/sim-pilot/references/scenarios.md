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

## The sounds: few, and true

The engine, the wind and the tyres the simulator recorded are the film's sound. Library sounds help them;
they don't replace them.

- **One music track** for the film and its Shorts. Ask for its feel, its build and its length, not a title: a
  steady beat and clear sections are easier to fit. No vocals over a story told in captions.
- **Three to six effects**, each with a job in a beat: `ambience` for the size of a place (wind over a
  canyon, surf, birds at a quiet stand), an `accent` on the one or two cuts that carry the turn or the
  payoff. A sound on every cut is noise.
- **Never fake the flight.** No stall horn, alert, radio call, engine failure or thunder that did not happen in
  it. The viewer would take it for the simulator's.
- Leave the take-off roll and the touchdown to the aircraft.
- Search words are plain English nouns ("wind", "waves", "whoosh"), the simplest first; the library is small.

## The shots: many, varied, on a grand scale

The user's verdict on the first test (December 2026): more takes, and spectacular ones.

- Film **at least 14 different takes** and cut the best: `check` refuses fewer. At least 5 are
  large-scale (`takes/epic-*.json`), and at most a third are from the cockpit. Shot Director's own
  presets give the rest (`presets.mjs` in studio lists them).
- **Fly beside something big.** A ridge as high as the aircraft, a river, a coast, a city. The best
  test frame was `epic-wide-orbit` from 160 m, along a ridge at sunset, with the river below.
- **Change the scale at every cut**: vast, close, medium. Never two alike in a row.
- **Light**: the sun low, to the side or behind the subject. An hour before sunset beats midday.
- Film take-off and landing on **several passes** (re-stage, fly again) and cut between the angles on
  the same action. Light, weather and livery stay the same, so the cut is honest.
- In a leg, run the takes back to back with `"gapSec": 0.3`, on a straight steady `hold` or `route`.
- A shot stays 4 to 6 s on screen. Keep its best part, not its whole length.

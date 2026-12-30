# Choreography: many elements, one movement

Independent triggers give activity. Choreography gives one readable action with parts. Design the group
first, then the parts.

## Method

1. **Rank** the elements: one _primary_ (carries the message), a few _secondary_ (support or explain it),
   the rest _ambient_ or still. If two are primary, they take turns.
2. **Find the driver**: the cause the others react to. The press opens the menu, the headline pushes the
   image, the kick drum moves the title.
3. **Draw the relations**: what starts _because of_ what. Write starts as offsets from the driver ("B: A +
   80 ms"), not as absolute times. A retime then keeps the choreography.
4. **Set the envelope**: the time from the first move to the last rest. Fit everything in it. Adding
   elements compresses the stagger, it doesn't stretch the envelope.
5. **Give the eye a path**: say where the viewer looks at each moment, and make consecutive points near each
   other or linked by a direction.

## Sequencing, overlap, sync

| Relation     | Timing                                       | Says                                               |
| ------------ | -------------------------------------------- | -------------------------------------------------- |
| Synchronous  | Same start, same duration, same curve        | "We are one object"                                |
| Overlapped   | Next starts at 30–70 % of the previous one   | "One gesture, several parts" (default)             |
| Sequential   | Next starts when the previous has settled    | "First this, _then_ that": steps, cause and effect |
| Counterpoint | Opposite directions, same time               | Tension, an opening, an exchange                   |
| Unison hit   | Different starts, same _end_ or impact frame | Emphasis, a chord                                  |

- Things that are glued together (a card, its text and its shadow) share one transform. Separate curves on
  them look like parts coming loose.
- Lining up the _ends_ on a hit is usually stronger than lining up the starts.

## Stagger

- Interface lists: 20–40 ms per item. Graphic elements in video: 2–4 frames. Letters: 1–2 frames, words: 2–4
  frames.
- **Cap the total**: an interface list within ~300 ms (`step = min(30, 300 / n)`), or stagger the first 6–8
  and bring the rest in together. Item 40 must not wait 1.2 s.
- Order by meaning: from the point of touch, from the subject outward, or in reading order. Random order
  only for texture (particles, rain, a crowd).
- Even steps feel mechanical in expressive work. Ease the stagger itself: starts at 0, 4, 7, 9, 10 frames
  accelerate; 0, 1, 3, 6, 10 slow down.
- Exits: together, or in reverse with half the step.

## Hierarchy of movement

- **Primary**: largest distance, scale or contrast, on its own for its first 100–200 ms (3–5 frames).
- **Secondary**: 30–60 % of the primary's distance, starts after it, ends before or with it.
- **Ambient**: under ~5 % of change, slow, stops or dims when the primary moves.
- One element that stays still is an anchor. Keep one in every busy moment.

## Space and direction

- **Direction means something and is kept.** Forward = left, back = right, deeper = towards the viewer: pick
  the mapping and never use the opposite for the same idea. What enters from the right leaves to the right
  when dismissed, or to the left when replaced by the next one.
- **Things come from where they live.** A menu grows from its button, a detail from its row, a new shot's
  graphic from the last one's exit side.
- **Depth**: near moves more and faster than far. Keep one light direction, so shadows agree.
- **Paths don't cross** at the same time unless the crossing is the point (a swap).
- **Shared axis**: move a group along one axis. Mixed axes only for one element at a time.

## Transitions between actions

One action ends as the next begins. Options, strongest first: the _same object_ continues (it becomes the
next thing); the _same movement_ continues (another object picks up its direction and speed); the _same
place_ stays in focus; a clean hold, then a new start. If none applies, the sequence probably has two
scenes: separate them with a pause or a cut.

## Check

- Hide everything but the primary: does the message survive? Hide the primary: does the rest look pointless?
  Both should be yes.
- At any frame, count the elements moving fast. More than three unrelated ones is noise.
- List the starts and ends on a timeline. All equal → mechanical. No overlap → a slideshow. All overlapped →
  mud.

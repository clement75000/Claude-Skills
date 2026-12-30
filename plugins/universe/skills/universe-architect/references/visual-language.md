# Visual language

Every rule answers: what does the law look like? Fill the sections of `visual` in this order; each one limits
the next. `U new` and `U init` give the fields, and you may add others.

## Style sentence

`visual.style` opens every image prompt, so write it for a stranger: medium, finish, light, in two or three
sentences. No artist, studio or film name. No quality words ("stunning", "highly detailed"): they add nothing
and pull every model toward the same average.

## Shape

- Choose **one dominant form family and one counter-form**, with what each means.
- Say where the weight is, where detail is allowed, and what is left out. Simplification is a rule ("no
  limbs"), not a degree ("simple").
- Then apply it in one line each to characters, objects, architecture and environment. This is what lets
  somebody else design the next chair.
- Silhouette test: filled in flat black at 40 pixels high, are two elements still different?

## Color

- `palette`: named tokens with a hex, a role and a **use**. Ten to fifteen are plenty. Records refer to
  tokens, never to hex values, so one change goes everywhere.
- A color for one place or person gets `"only": ["locations/…"]`. It stays out of all other packages.
- Reserve at least one color for one meaning, and forbid it elsewhere.
- `contrast`: the pairs that must stay readable (body on background, text on ground) with a minimum ratio.
  Around 2 separates two masses, 3 a symbol, 4.5 small text.
- `maxSaturation` holds the palette together. `tolerance` is how far a measured color may drift (CIE76, 10 by
  default): light changes pixels, so 12 to 20 is normal for lit 3D or generated pictures.
- Emotions: say what color does for feeling, or say that it does nothing and what does it instead.

## Materials

Two or three materials, and how each one ages. Texture has a distance ("visible in close-up only").
Imperfections have a rule: how many, where, always the same on a given character. Say explicitly what happens
to outlines and to shading, because image models put them in by default.

## Light

Where it comes from, how hard, how dark the shadows are, the temperature of key and fill. A fixed direction
is one of the strongest and cheapest anchors: it survives every change of tool. Give the variations by time of
day in each location's `lighting`; its keys are the only times that scenes there can use.

## Composition

Usual framing, height and distance; where the subject goes; how depth is made; how busy the background is;
what stays empty and why. One recurring figure (a tilt, a frame within the frame, a diagonal) does more than
ten rules. Leave safe zones for captions if the format needs them.

`typography` is optional: a family, its use on screen, and what it never does.

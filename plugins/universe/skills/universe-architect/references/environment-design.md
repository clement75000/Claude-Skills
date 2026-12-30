# Places, objects and technology

## The environment

`environment` in `universe.json` says how _any_ place is made: geography, climate, architecture, proportions,
interiors, vegetation, weather, transport, technology, how wear and use tell stories, how much there is in a
background. Derive each line from the law. Two questions find most of them: what do people here have to fight
or save (heat, height, silence, water)? And what do they never think about, because it is normal?

## A location

A place earns a record when it returns, or when a scene depends on where things are in it. For the rest, the
global rules are enough.

1. **Purpose**: what can happen here that can't happen elsewhere? A place with no answer is a background.
2. **Inherit**: name the global rule that this place shows best, and the one that it bends. A bend is
   deliberate: say it in the record.
3. **Differ** from its neighbours in two of: scale, density, light, dominant direction, sound.
4. **Landmarks**: one to three, with their position. They are what makes two shots the same place. Lock them.
5. **Layout** from the usual camera side: left, right, near, far. This prevents the door that changes walls.
6. **Lighting**: one line per time of day. No line, no scene at that time.
7. **Near**: how it connects with other places, and how one goes there.
8. **Colors**: palette tokens. If it needs a new one, add it to the palette with `only`.

Check: with the characters taken out, is it clearly this universe? With the global style removed, is it
clearly this place?

## Objects

`objectDesign` holds the rules: silhouettes, scale, materials, level of technology, visible mechanics,
interfaces, and a **native test**: one question that tells whether an object belongs.

To design one: what need does this world have that ours doesn't? What is it made of, given what is available?
How does one see that it works? What does it look like after ten years? Then apply the shape and color
rules last.

An object gets a record when it returns, carries meaning, or passes from hand to hand. `belongsTo` makes it follow
a character or a place into their context packages; without it, a scene must name it.

Technology: set the ceiling (what is impossible) and the floor (what everybody has). Most contradictions
between episodes come from an object that would have solved an earlier one.

Motifs are not objects: a motif is a sign with one meaning (`motifs` in `universe.json`), and it loses its force
each time it appears without that meaning.

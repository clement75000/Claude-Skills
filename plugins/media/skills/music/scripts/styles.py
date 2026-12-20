"""The styles of score.py: each one a full recipe (meter, groove, harmony, instruments, space, master).

Patterns are one step per character, `meter` = (beats per bar, steps per beat); a pattern may span
several bars (it loops). Spaces are ignored.
  drums: X accent, x normal, o ghost, r roll of 3, R roll of 4, . rest
  bass:  R root, r soft root, O octave up, 5 fifth, 3 third, 7 seventh, A approach (a half step under
         the next chord's root), - hold the previous note, . rest; "walk": a walking line
  comp:  any non-. character plays (X/x/o velocities); strum: D down, U up, d/u soft
A style may set, per energy, which layers play: `min` is the lowest energy a layer plays at.
Every field can be overridden from the spec (`"override": {...}`), which is how styles are blended.
"""

F4 = "X...X...X...X..."

NATURAL = dict(natural=True, human=0.012, roll=0.025, dynamics=0.25, damp=0.4, sidechain=0.0, drop=False,
               texture=None, delay=None, swing=0.0, fill="none")

STYLES = {
    # --- natural: acoustic and orchestral, the default ---------------------------------------------------
    "piano-strings": dict(NATURAL,
        family="cinematic", feel="emotional film score: grand piano arpeggios, a string section swelling, a cello line",
        meter=(4, 4), bpm=(64, 76), keys=["D major", "Bb major", "E minor", "F major", "C minor"],
        progs=[[0, 4, 5, 3], [5, 3, 0, 4], [0, 5, 3, 4], [0, 2, 5, 4]], chords="add9", cpb=1,
        kit="soft", drums=dict(light={}, main={}, extra=dict(timp="X...............")),
        pad=dict(inst="strings", min=1, oct=4, gain=0.55, attack=0.9),
        comp=[dict(type="arp", inst="piano", rate=2, order=[0, 1, 2, 4, 5, 4, 2, 1], wide=True, ring=2.2,
                   spread=0.2, oct=3, min=0, gain=0.7)],
        bass=dict(inst="low-strings", pattern="R---------------", min=2, oct=2),
        lead=dict(inst="cello", min=2, oct=3, rhythm="lyrical", legato=True, gain=0.8),
        counter=dict(inst="violin", min=3, oct=5, rhythm="long", legato=True),
        rt60=2.8, wet=0.32, master=dict(), mix=dict(lead=0.5, pad=0.4, bass=0.4),
        impact="orchestral", riser="cym-roll"),

    "pastoral": dict(NATURAL,
        family="orchestral", feel="pastoral orchestra: rippling harp, a flute melody over strings, a horn answering",
        meter=(4, 4), bpm=(76, 90), keys=["G major", "D major", "F lydian", "A major"],
        progs=[[0, 3, 0, 4], [0, 4, 5, 3], [0, 1, 4, 0], [3, 4, 0, 0]], chords="triad", cpb=1,
        kit="soft", drums=dict(light={}, main=dict(timp="X..............."), extra=dict(timp="X.......X.......")),
        pad=dict(inst="strings", min=1, oct=4, gain=0.5, attack=0.7),
        comp=[dict(type="arp", inst="harp", rate=4, order=[0, 1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 1], wide=True, ring=3.0,
                   oct=3, min=0, gain=0.55)],
        bass=dict(inst="pizz", pattern="R.......5.......", min=2, oct=2),
        lead=dict(inst="flute", min=1, oct=5, rhythm="lyrical", legato=True),
        counter=dict(inst="horn", min=3, oct=4, rhythm="long", legato=True),
        rt60=3.0, wet=0.34, master=dict(tilt=-0.08), mix=dict(lead=0.45),
        impact="orchestral", riser="cym-roll"),

    "fingerstyle": dict(NATURAL,
        family="acoustic", feel="intimate fingerpicked guitar, a cello singing over it, a soft shaker and frame drum",
        meter=(4, 4), bpm=(84, 98), keys=["C major", "G major", "A minor", "E minor", "D major"],
        progs=[[0, 4, 5, 3], [5, 3, 0, 4], [0, 3, 4, 4], [0, 5, 1, 4]], chords="triad", cpb=1,
        kit="soft", drums=dict(light={}, main=dict(shaker="x.o.x.o.x.o.x.o."),
                               extra=dict(shaker="x.o.x.o.x.o.x.o.", frame="X.......x..x....")),
        pad=dict(inst="strings", min=3, oct=4, gain=0.35, attack=1.0),
        comp=[dict(type="fingerpick", inst="guitar-steel", oct=4, min=0, gain=0.8)],
        bass=None,
        lead=dict(inst="cello", min=2, oct=3, rhythm="lyrical", legato=True, gain=0.8),
        rt60=1.7, wet=0.22, master=dict(), mix=dict(lead=0.45),
        impact="orchestral", riser="none"),

    "celtic": dict(NATURAL,
        family="world", feel="celtic 6/8: a whistle-like flute dancing over harp and nylon guitar, bodhran, fiddle",
        meter=(2, 3), bpm=(58, 68), keys=["D major", "G major", "E dorian", "A mixolydian"],
        progs=[[0, 6, 0, 4], [0, 3, 4, 0], [0, 6, 5, 6]], chords="triad", cpb=1,
        kit="soft", drums=dict(light={}, main=dict(frame="X.xX.x"), extra=dict(frame="X.xX.x", shaker="xoxxox")),
        pad=None,
        comp=[dict(type="arp", inst="harp", rate=3, order=[0, 1, 2, 3, 2, 1], wide=True, ring=2.0, oct=3, min=0, gain=0.5),
              dict(type="strum", inst="guitar-nylon", pattern="D..D.u", oct=3, min=2, gain=0.45)],
        bass=dict(inst="upright", pattern="R..5..", min=2, oct=2),
        lead=dict(inst="flute", min=1, oct=6, rhythm="flowing", legato=True),
        counter=dict(inst="violin", min=3, oct=5, rhythm="long", legato=True),
        rt60=2.0, wet=0.25, master=dict(), mix=dict(lead=0.45),
        impact="orchestral", riser="none"),

    "soaring": dict(NATURAL,
        family="orchestral", feel="soaring film orchestra: flowing cellos, high strings, horns, choir, timpani swells",
        meter=(4, 4), bpm=(70, 84), keys=["D major", "Eb major", "C major", "Bb major"],
        progs=[[0, 4, 5, 3], [5, 3, 0, 4], [0, 5, 3, 4], [3, 4, 5, 0]], chords="triad", cpb=1,
        kit="soft", drums=dict(light={}, main=dict(timp="X..............."), extra=dict(timp="X.......X.....x.")),
        pad=dict(inst="strings", min=1, oct=4, gain=0.5, attack=0.8),
        pad2=dict(inst="choir", min=3, oct=4, gain=0.3),
        comp=[dict(type="arp", inst="low-strings", rate=2, order=[0, 2, 1, 2], oct=3, min=1, gain=0.5, ring=1.2),
              dict(type="arp", inst="harp", rate=4, order=[0, 1, 2, 3, 4, 5, 4, 3], wide=True, ring=2.5, oct=4, min=2, gain=0.35)],
        bass=dict(inst="low-strings", pattern="R---------------", min=1, oct=2),
        lead=dict(inst="horn", min=2, oct=4, rhythm="lyrical", legato=True),
        counter=dict(inst="violin", min=3, oct=5, rhythm="long", legato=True),
        rt60=3.4, wet=0.36, master=dict(), mix=dict(lead=0.5, bass=0.45),
        impact="orchestral", riser="timp-roll"),

    # --- electronic and band styles: only when asked ---------------------------------------------------------
    "synthwave": dict(
        family="retro-electronic", feel="80s night drive: pulsing bass, gated snare, analog pads, neon arps",
        meter=(4, 4), bpm=(100, 116), keys=["A minor", "F# minor", "C minor", "E minor"],
        progs=[[0, 5, 2, 6], [0, 5, 3, 4], [0, 3, 5, 4]], chords="triad", cpb=1,
        kit="gated", drums=dict(
            light=dict(kick="X.......X.......", hat="..x...x...x...x."),
            main=dict(kick=F4, snare="....X.......X...", hat="x.x.x.x.x.x.x.x."),
            extra=dict(hat="xoxoxoxoxoxoxoxo", ohat="..............x.")),
        fill="toms", swing=0.0, human=0.0,
        pad=dict(inst="analog", min=0, oct=4),
        comp=[dict(type="arp", inst="square-pluck", rate=1, order=[0, 1, 2, 3, 2, 1, 2, 3], oct=5, min=1, gain=0.5, delay=True)],
        bass=dict(inst="synthbass", pattern="RRRRRRRRRRRRRRRR".replace("R", "R."), min=1, oct=2),
        lead=dict(inst="saw-lead", min=3, oct=5, rhythm="flowing", chorus=True),
        rt60=2.6, wet=0.32, delay="dotted8", texture=None, sidechain=0.25,
        master=dict(tilt=0.0, sat=1.3), impact="boom", riser="noise", drop=False),

    "lofi": dict(
        family="hip-hop", feel="lo-fi study beat: swung boom-bap, dusty jazz chords on a Rhodes, vinyl and tape",
        meter=(4, 4), bpm=(72, 88), keys=["C dorian", "F dorian", "Eb major", "A minor"],
        progs=[[1, 4, 0, 0], [3, 2, 1, 0], [0, 5, 1, 4], [0, 3]], chords="9", cpb=1,
        kit="lofi", drums=dict(
            light=dict(hat="x.o.x.o.x.o.x.o."),
            main=dict(kick="X......x..X.....X.......x.X....x", snare="....X.......X...", hat="x.o.x.o.x.o.x.oo"),
            extra=dict(shaker="..x...x...x...x.")),
        fill="none", swing=0.28, human=0.008,
        pad=dict(inst="warm", min=0, oct=3, gain=0.6),
        comp=[dict(type="stab", inst="epiano", pattern="X.........x.....X.......x.....x.", hold=True, oct=4, min=1, voicing="shell")],
        bass=dict(inst="upright", pattern="R.....R...5.....R.....R.......A.", min=2, oct=2),
        lead=dict(inst="vibes", min=3, oct=5, rhythm="sparse", scale="penta"),
        rt60=1.5, wet=0.22, delay=None, texture="vinyl", sidechain=0.0,
        master=dict(lowpass=6800, wobble=0.0018, crush=12, sat=1.4), impact="gentle", riser="reverse", drop=False),

    "trap": dict(
        family="hip-hop", feel="dark trap: half-time 808 slides, rolling hats, eerie bells and a choir",
        meter=(4, 4), bpm=(136, 150), keys=["F minor", "C# minor", "G harmonic minor", "E phrygian"],
        progs=[[0, 5], [0, 0, 5, 6], [0, 1]], chords="triad", cpb=0.5,
        kit="808", drums=dict(
            light=dict(hat="x.x.x.x.x.x.x.x."),
            main=dict(kick="X......X..X.....X.....X...x.....", snare="........X.......",
                      hat="x.x.x.x.x.xrx.x.x.x.x.x.R.x.x.rx"),
            extra=dict(ohat="......x.........", clap="........X......."), ),
        fill="none", swing=0.0, human=0.0,
        pad=dict(inst="choir", min=0, oct=3, gain=0.5),
        comp=[dict(type="arp", inst="bell", rate=2, order=[0, 2, 1, 2], oct=5, min=1, gain=0.45, delay=True)],
        bass=dict(inst="808", follow="kick", min=2, oct=1, glide=True),
        lead=dict(inst="bell", min=3, oct=5, rhythm="syncopated", scale=None),
        rt60=2.2, wet=0.25, delay="quarter", texture=None, sidechain=0.0,
        master=dict(sat=1.2), mix=dict(echo=0.22, lead=0.32), impact="boom", riser="reverse", drop=True),

    "house": dict(
        family="dance", feel="deep house: four on the floor, offbeat bass, syncopated organ/Rhodes chords",
        meter=(4, 4), bpm=(118, 124), keys=["A dorian", "D dorian", "F minor", "G dorian"],
        progs=[[0, 3], [0, 6, 5, 3], [0, 4, 3, 3]], chords="7", cpb=0.5,
        kit="deep", drums=dict(
            light=dict(kick="X...X...X...X...", hat=".o.o.o.o.o.o.o.o"),
            main=dict(kick=F4, clap="....X.......X...", ohat="..x...x...x...x.", hat=".o.o.o.o.o.o.o.o"),
            extra=dict(shaker="xoxoxoxoxoxoxoxo", rim="...x......x..x..")),
        fill="none", swing=0.08, human=0.0,
        pad=dict(inst="warm", min=0, oct=4, gain=0.5),
        comp=[dict(type="stab", inst="organ-stab", pattern="X..X..X...X..X..", oct=4, min=1, voicing="close", delay=True)],
        bass=dict(inst="synthbass", pattern="..R...R...R..5R.", min=1, oct=2),
        lead=dict(inst="epiano", min=3, oct=5, rhythm="syncopated", scale="penta"),
        rt60=1.8, wet=0.2, delay="dotted8", texture=None, sidechain=0.35,
        master=dict(sat=1.1), impact="cymbal", riser="noise", drop=True),

    "techno": dict(
        family="dance", feel="dark warehouse techno: rumbling kick, squelchy acid line, metallic stabs",
        meter=(4, 4), bpm=(128, 134), keys=["A minor", "F# phrygian", "D minor"],
        progs=[[0], [0, 0, 0, 1]], chords="triad", cpb=0.5,
        kit="rumble", drums=dict(
            light=dict(kick=F4, hat="..x...x...x...x."),
            main=dict(kick=F4, hat="xoxoxoxoxoxoxoxo", ohat="..x...x...x...x.", clap="....x.......x..."),
            extra=dict(rim="..x..x....x..x.x")),
        fill="none", swing=0.0, human=0.0,
        pad=dict(inst="drone", min=0, oct=3, gain=0.45),
        comp=[dict(type="stab", inst="stab", pattern="...x.....x...x..", oct=4, min=2, gain=0.5, delay=True)],
        bass=dict(inst="acid", pattern="RR.RO.R.R.5R.RO.", min=1, oct=2, accent="X.......x...X..."),
        lead=None,
        rt60=1.3, wet=0.18, delay="dotted8", texture=None, sidechain=0.3,
        master=dict(sat=1.6), impact="boom", riser="noise", drop=True),

    "dnb": dict(
        family="dance", feel="liquid drum & bass: fast two-step breaks, rolling reese, lush pads and rain",
        meter=(4, 4), bpm=(170, 176), keys=["F minor", "D minor", "A minor"],
        progs=[[0, 5, 3, 4], [0, 6, 5, 6]], chords="9", cpb=0.5,
        kit="breaks", drums=dict(
            light=dict(hat="x.x.x.x.x.x.x.x.", shaker="..x...x...x...x."),
            main=dict(kick="X.........X.....", snare="....X..o....X..o", hat="x.x.x.x.x.x.x.x."),
            extra=dict(ride="x.x.x.x.x.x.x.x.", ohat="..............x.")),
        fill="snare16", swing=0.0, human=0.004,
        pad=dict(inst="strings", min=0, oct=4, gain=0.55),
        comp=[dict(type="stab", inst="epiano", pattern="X.......x.....x.", hold=True, oct=4, min=1, voicing="shell", gain=0.5)],
        bass=dict(inst="reese", pattern="R---------R-----R-------5-----O-", min=2, oct=2),
        lead=dict(inst="flute", min=3, oct=5, rhythm="long", scale="penta"),
        rt60=3.0, wet=0.3, delay="dotted8", texture="rain", sidechain=0.15,
        master=dict(sat=1.1), impact="boom", riser="noise", drop=True),

    "rock": dict(
        family="band", feel="anthem rock: driving 8ths, overdriven power chords, live kit, a singing solo",
        meter=(4, 4), bpm=(124, 146), keys=["E major", "A major", "D major", "E minor"],
        progs=[[0, 4, 5, 3], [0, 3, 4, 3], [5, 3, 0, 4]], chords="power", cpb=1,
        kit="acoustic", drums=dict(
            light=dict(kick="X.......X.......", hat="x.x.x.x.x.x.x.x."),
            main=dict(kick="X.......X.X.....", snare="....X.......X...", hat="x.x.x.x.x.x.x.x."),
            extra=dict(kick="X.....x.X.X.....", ride="X.x.X.x.X.x.X.x.")),
        fill="snare16", swing=0.0, human=0.006,
        pad=dict(inst="organ", min=3, oct=4, gain=0.35),
        comp=[dict(type="arp", inst="guitar", rate=2, order=[0, 1, 2, 1], oct=4, min=1, max=1, gain=0.55),
              dict(type="stab", inst="guitar-dist", pattern="X.x.X.x.X.x.X.x.", oct=3, min=2, voicing="power", gain=0.7)],
        bass=dict(inst="finger", pattern="R.R.R.R.R.R.R.R.", min=1, oct=2),
        lead=dict(inst="drive-lead", min=3, oct=5, rhythm="flowing", scale="penta"),
        rt60=1.4, wet=0.15, delay=None, texture=None, sidechain=0.0,
        master=dict(sat=1.4), impact="cymbal", riser="snare-roll", drop=False),

    "folk": dict(natural=True, dynamics=0.2, roll=0.02, damp=0.4,
        family="acoustic", feel="warm indie folk: strummed steel guitar, stomps and claps, a whistle tune",
        meter=(4, 4), bpm=(96, 112), keys=["G major", "D major", "C major", "A major"],
        progs=[[0, 4, 5, 3], [0, 3, 0, 4], [0, 5, 3, 4]], chords="triad", cpb=1,
        kit="acoustic", drums=dict(
            light=dict(shaker="x.o.x.o.x.o.x.o."),
            main=dict(stomp="X.......X.......", clap="....X.......X...", shaker="x.o.x.o.x.o.x.o."),
            extra=dict(tamb="....x.......x...", stomp="X.......X.x.....")),
        fill="none", swing=0.05, human=0.01,
        pad=None,
        comp=[dict(type="strum", inst="guitar", pattern="D...D.U...U.D.U.", oct=3, min=0),
              dict(type="arp", inst="piano", rate=2, order=[0, 2, 1, 2], oct=5, min=2, gain=0.35)],
        bass=dict(inst="upright", pattern="R.......5.......", min=2, oct=2),
        lead=dict(inst="flute", min=3, oct=6, rhythm="flowing", scale="penta"),
        rt60=1.8, wet=0.2, delay=None, texture=None, sidechain=0.0,
        master=dict(), impact="gentle", riser="swell", drop=False),

    "jazz": dict(natural=True, dynamics=0.2, roll=0.02, damp=0.4,
        family="acoustic", feel="swing lounge: walking bass, ride and brushes, comping piano, vibraphone",
        meter=(4, 3), bpm=(120, 150), keys=["Bb major", "F major", "Eb major"],
        progs=[[1, 4, 0, 0], [0, 5, 1, 4], [2, 5, 1, 4]], chords="7", cpb=1,
        kit="brush", drums=dict(
            light=dict(ride="X..X.xX..X.x"),
            main=dict(ride="X..X.xX..X.x", hat="...X.....X..", snare="..o.....o..o", kick="o.....o....."),
            extra=dict(snare="..o..x..o.xo")),
        fill="none", swing=0.0, human=0.008,
        pad=None,
        comp=[dict(type="jazz", inst="piano", oct=4, min=1, voicing="shell", gain=0.5)],
        bass=dict(inst="upright", walk=True, min=1, oct=2),
        lead=dict(inst="vibes", min=2, oct=5, rhythm="swing", scale=None),
        rt60=1.3, wet=0.18, delay=None, texture=None, sidechain=0.0,
        master=dict(), mix=dict(comp=1.0), impact="cymbal", riser="none", drop=False),

    "ambient": dict(
        family="atmospheric", feel="weightless ambient: slow lydian pads, choir, glassy bells, wind, a vast hall",
        meter=(4, 4), bpm=(60, 72), keys=["D lydian", "F lydian", "A major", "E major"],
        progs=[[0, 1], [0, 4], [0, 3, 4, 1]], chords="add9", cpb=0.5,
        kit="hand", drums=dict(light=dict(), main=dict(), extra=dict(shaker="x.o.x.o.x.o.x.o.")),
        fill="none", swing=0.0, human=0.0,
        pad=dict(inst="warm", min=0, oct=4),
        pad2=dict(inst="choir", min=2, oct=4, gain=0.45),
        comp=[dict(type="generative", inst="bell", oct=5, min=1, density=0.25, gain=0.4, delay=True)],
        bass=dict(inst="sub", pattern="R---------------", min=2, oct=2),
        lead=dict(inst="flute", min=3, oct=5, rhythm="long", scale="penta"),
        rt60=6.0, wet=0.5, delay="dotted8", texture="wind", sidechain=0.0,
        master=dict(), mix=dict(bass=0.35), impact="gentle", riser="swell", drop=False),

    "chiptune": dict(
        family="retro-electronic", feel="8-bit game music: square leads, rapid arpeggios, noise drums, no reverb",
        meter=(4, 4), bpm=(140, 160), keys=["C major", "A minor", "E minor", "G major"],
        progs=[[0, 4, 5, 3], [5, 3, 0, 4], [0, 5, 3, 4]], chords="triad", cpb=1,
        kit="chip", drums=dict(
            light=dict(hat="x.x.x.x.x.x.x.x."),
            main=dict(kick="X...X..xX...X...", snare="....X.......X..x", hat="x.x.x.x.x.x.x.x."),
            extra=dict(ohat="..x...x...x...x.")),
        fill="snare16", swing=0.0, human=0.0,
        pad=None,
        comp=[dict(type="arp", inst="square", rate=4, order=[0, 1, 2, 3], oct=5, min=1, gain=0.35)],
        bass=dict(inst="chip-tri", pattern="R.O.R.O.R.O.R.O.", min=1, oct=2),
        lead=dict(inst="square", min=2, oct=5, rhythm="busy", scale=None),
        rt60=0.4, wet=0.05, delay=None, texture=None, sidechain=0.0,
        master=dict(crush=8), mix=dict(bass=0.45), impact="chip", riser="chip", drop=False),

    "afro": dict(
        family="world", feel="12/8 afro groove: bell pattern, congas and shakers in 3 against 2, kalimba and marimba",
        meter=(4, 3), bpm=(96, 110), keys=["G mixolydian", "D mixolydian", "A minor"],
        progs=[[0, 3], [0, 6, 3, 0], [0, 4]], chords="triad", cpb=0.5,
        kit="hand", drums=dict(
            light=dict(bell="X.X.XX.X.X.X", shaker="xoo" * 4),
            main=dict(bell="X.X.XX.X.X.X", shaker="xoo" * 4, **{"conga-lo": "..x.....x...", "conga-hi": ".....X.x...X"}, kick="X.....X..x.."),
            extra=dict(bongo="x.ox.ox.ox.o", rim="...x.....x..")),
        fill="none", swing=0.0, human=0.008,
        pad=None,
        comp=[dict(type="arp", inst="kalimba", rate=3, order=[0, 2, 1, 3, 2, 1], oct=5, min=0, gain=0.5),
              dict(type="stab", inst="marimba", pattern="x..x.xx..x.x", oct=4, min=2, gain=0.45)],
        bass=dict(inst="finger", pattern="R..R.5R..O..", min=1, oct=2),
        lead=dict(inst="flute", min=3, oct=5, rhythm="flowing", scale="penta"),
        rt60=1.2, wet=0.15, delay=None, texture=None, sidechain=0.0,
        master=dict(), impact="taiko", riser="swell", drop=False),

    "reggae": dict(
        family="world", feel="dub reggae one-drop: offbeat organ skank, deep melodic bass, echo-drenched rims",
        meter=(4, 4), bpm=(68, 80), keys=["A minor", "G major", "D minor"],
        progs=[[0, 3], [0, 6], [0, 5, 6, 0]], chords="triad", cpb=0.5,
        kit="acoustic", drums=dict(
            light=dict(hat="x.x.x.x.x.x.x.x."),
            main=dict(kick="........X.......", rim="........X.......", hat="x.x.x.x.x.x.x.x."),
            extra=dict(rim="........X.....x.", ohat="..............x.")),
        fill="none", swing=0.2, swing8=True, human=0.006,
        pad=None,
        comp=[dict(type="stab", inst="organ-stab", pattern="....X.......X...", oct=4, min=0, voicing="close", delay=True),
              dict(type="stab", inst="guitar-mute", pattern="....x.......x...", oct=4, min=1, gain=0.5)],
        bass=dict(inst="sub", pattern="R...-..5O...R.3.", min=1, oct=2),
        lead=dict(inst="flute", min=3, oct=5, rhythm="sparse", scale="penta"),
        rt60=1.6, wet=0.15, delay="dub", texture=None, sidechain=0.0,
        master=dict(sat=1.2), mix=dict(echo=1.0, comp=1.1, bass=0.45), impact="cymbal", riser="reverse", drop=True),

    "funk": dict(
        family="band", feel="disco-funk: four on the floor, slap bass, 16th scratch guitar, brass hits, strings",
        meter=(4, 4), bpm=(110, 122), keys=["E dorian", "A dorian", "G mixolydian"],
        progs=[[0, 3], [0, 0, 3, 3], [0, 6, 5, 6]], chords="9", cpb=0.5,
        kit="disco", drums=dict(
            light=dict(hat="x.x.x.x.x.x.x.x."),
            main=dict(kick=F4, snare="....X..o.o..X..o", hat="xoxoxoxoxoxoxoxo", ohat="..x...x...x...x."),
            extra=dict(tamb="....x.......x...")),
        fill="snare16", swing=0.05, human=0.005,
        pad=dict(inst="strings", min=3, oct=5, gain=0.4),
        comp=[dict(type="stab", inst="guitar-mute", pattern="x.Xx.x.Xx.xxX.x.", oct=4, min=1, gain=0.5),
              dict(type="stab", inst="brass", pattern="..........X.X...", oct=4, min=3, gain=0.6)],
        bass=dict(inst="slap", pattern="R..O..R.5..R.O.R", min=1, oct=2),
        lead=dict(inst="brass", min=3, oct=5, rhythm="syncopated", scale="penta"),
        rt60=1.1, wet=0.15, delay=None, texture=None, sidechain=0.0,
        master=dict(sat=1.2), mix=dict(comp=0.9), impact="cymbal", riser="snare-roll", drop=False),

    "epic": dict(
        family="orchestral", feel="hybrid trailer: string ostinato, taiko and timpani, brass chords, choir, braams",
        meter=(4, 4), bpm=(84, 100), keys=["D minor", "C minor", "E minor"],
        progs=[[0, 5, 2, 6], [0, 5, 3, 4], [0, 6, 5, 6]], chords="triad", cpb=1,
        kit="orch", drums=dict(
            light=dict(timp="X..............."),
            main=dict(taiko="X..x..X.X..x..X.", timp="X.......X......."),
            extra=dict(snare="x.xxx.xxx.xxx.xx", **{"tom-lo": "X..X..X.X.X.X..."})),
        fill="toms", swing=0.0, human=0.004,
        pad=dict(inst="choir", min=2, oct=4, gain=0.45),
        comp=[dict(type="ostinato", inst="low-strings", oct=3, min=1, gain=0.6),
              dict(type="pad", inst="brass-pad", oct=3, min=3, gain=0.55)],
        bass=dict(inst="low-strings", pattern="R---------------", min=1, oct=1),
        lead=dict(inst="horn", min=3, oct=4, rhythm="long", scale=None),
        rt60=3.5, wet=0.35, delay=None, texture=None, sidechain=0.0,
        master=dict(sat=1.1), mix=dict(drums=0.42, comp=0.7), impact="braam", riser="snare-roll", drop=True),

    "tension": dict(
        family="orchestral", feel="thriller: ticking clock, spiccato pulse, drones, dissonant piano, braams",
        meter=(4, 4), bpm=(90, 108), keys=["E phrygian", "C harmonic minor", "F# minor"],
        progs=[[0, 1], [0, 0, 5, 1], [0, 6]], chords="triad", cpb=0.5,
        kit="tick", drums=dict(
            light=dict(tick="x.o.x.o.x.o.x.o."),
            main=dict(tick="x.o.x.o.x.o.x.o.", taiko="X.........x....."),
            extra=dict(taiko="X.....x...x.x...", snare="............x.x.")),
        fill="none", swing=0.0, human=0.0,
        pad=dict(inst="drone", min=0, oct=3),
        comp=[dict(type="ostinato", inst="stab", oct=3, min=1, gain=0.45, sixteenths=True),
              dict(type="generative", inst="piano", oct=6, min=2, density=0.15, gain=0.35, cluster=True)],
        bass=dict(inst="sub", pattern="R---------------", min=2, oct=1),
        lead=None,
        rt60=3.0, wet=0.3, delay=None, texture=None, sidechain=0.0,
        master=dict(), mix=dict(bass=0.35, pad=0.35, comp=0.65), impact="braam", riser="reverse", drop=True),

    "waltz": dict(natural=True, dynamics=0.2, roll=0.02, damp=0.4,
        family="orchestral", feel="fairytale waltz in 3/4: oom-pah piano, music box, sweeping strings",
        meter=(3, 4), bpm=(84, 100), keys=["G major", "F major", "Eb major"],
        progs=[[0, 3, 4, 0], [0, 5, 3, 4], [0, 1, 4, 0]], chords="triad", cpb=1,
        kit="brush", drums=dict(light=dict(), main=dict(kick="X...........", shaker="....x...x..."),
                                extra=dict(tamb="....x...x...")),
        fill="none", swing=0.0, human=0.008,
        pad=dict(inst="strings", min=2, oct=4, gain=0.5),
        comp=[dict(type="waltz", inst="piano", oct=4, min=0, gain=0.6)],
        bass=None,
        lead=dict(inst="musicbox", min=1, oct=6, rhythm="waltz", scale=None),
        counter=dict(inst="flute", min=3, oct=5, rhythm="long", scale=None),
        rt60=2.4, wet=0.28, delay=None, texture=None, sidechain=0.0,
        master=dict(), impact="gentle", riser="swell", drop=False),
}

# The engines that came before score.py, reachable from it by name.
LEGACY = {
    "aerial": "future-bass score (aerial.py): supersaws, sub, bell pluck, half-time drums, vocal chop",
    "mood:cinematic": "music.py mood", "mood:uplifting": "music.py mood", "mood:ambient": "music.py mood",
    "mood:driving": "music.py mood", "mood:tension": "music.py mood",
}

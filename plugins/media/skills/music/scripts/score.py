"""Score: original music in many styles, fitted to a cut. Samples first; a full track only from a
sample the user approved.

    <venv python> -I score.py styles                                    # the styles, by family
    <venv python> -I score.py sample [spec.json] --out <dir> [--styles a,b,c | --n 4] [--seed N] [--key K]
                                     [--seconds S]   # a short sample: the full groove, then the ending
    <venv python> -I score.py approve <dir>/<sample>                    # ONLY after the user picked it
    <venv python> -I score.py compose <spec.json> --approved <dir>/approved.json [--out <dir>]

sample: short excerpts (about 15-25 s: an intro, a hit, the full groove, the ending) in contrasting
  styles (from different families unless --styles names them; a style named twice gets two seeds),
  each in <dir>/<style>-s<seed>/: sample.wav, sample.json (style, seed, key, bpm, its fingerprint),
  sample-wave.png and sample-spectrum.png. It prints how far apart the samples are.
approve: records the sample the user chose -> <dir>/approved.json (style, seed, key, bpm, override).
compose: the full track, refused without an approval: the style, seed, key and override come from
  it, and the tempo stays within 4 bpm of the sample's. Writes music.wav, music.json, the pictures.
  spec: {"duration": 62, "sections": [{"at": 0, "energy": 1}, ...], "hits": [5.0, {"at": 41, "soft": true}],
         "end": "ring" | "fade", "approved": "<dir>/approved.json"}
  plus, in a sample spec, "style", "key", "seed" and "override": any style field to change, e.g.
  {"override": {"kit": "808", "swing": 0.2, "lead": {"inst": "flute", "min": 2, "oct": 5, "rhythm": "long"}}}

The legacy engines are styles here too: "aerial" (aerial.py) and "mood:<name>" (music.py moods).
Nothing is sampled or downloaded: instruments.py synthesises every sound.
"""
import copy
import datetime
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acoustic as A  # noqa: E402
import instruments as I  # noqa: E402
import music as M  # noqa: E402
import numpy as np  # noqa: E402
from styles import LEGACY, STYLES  # noqa: E402

SR = M.SR

MODES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10], "dorian": [0, 2, 3, 5, 7, 9, 10],
         "phrygian": [0, 1, 3, 5, 7, 8, 10], "lydian": [0, 2, 4, 6, 7, 9, 11], "mixolydian": [0, 2, 4, 5, 7, 9, 10],
         "harmonic minor": [0, 2, 3, 5, 7, 8, 11], "locrian": [0, 1, 3, 5, 6, 8, 10]}


def parse_key(s):
    m = re.match(r"\s*([A-Ga-g])([#b]?)\s*(.*?)\s*$", s)
    mode = (m.group(3) if m else "").lower() or "major"
    mode = {"min": "minor", "m": "minor", "maj": "major", "aeolian": "minor", "ionian": "major"}.get(mode, mode)
    if not m or mode not in MODES:
        sys.exit(f"key {s!r}? a note and one of: {', '.join(MODES)}")
    return M.NOTES[(m.group(1) + m.group(2)).upper()], mode


class Harmony:
    def __init__(self, key):
        self.pc, self.mode = parse_key(key)
        self.sc = MODES[self.mode]
        third = self.sc[2] - self.sc[0]
        # pentatonic: drop the 4th and 7th over a major third, the 2nd and 6th over a minor one
        self.penta = [0, 1, 2, 4, 5] if third == 4 else [0, 2, 3, 4, 6]

    def midi(self, deg, octave=4):
        o, i = divmod(int(deg), 7)
        return 12 * (octave + 1 + o) + self.pc + self.sc[i]

    def penta_midi(self, k, octave=4):
        o, i = divmod(int(k), 5)
        return self.midi(self.penta[i] + 7 * o, octave)

    def tones(self, deg, kind):
        """The chord's notes as semitones above its root (root first)."""
        r = self.midi(deg, 4)
        if kind == "power":
            return [0, 7, 12]
        steps = {"triad": (0, 2, 4), "7": (0, 2, 4, 6), "9": (0, 2, 4, 6, 8), "add9": (0, 2, 4, 8),
                 "sus2": (0, 1, 4), "sus4": (0, 3, 4)}[kind]
        return [self.midi(deg + s, 4) - r for s in steps]

    def root(self, deg, octave):
        """The chord root's pitch class placed in `octave` (C of that octave up to B)."""
        return 12 * (octave + 1) + (self.pc + self.sc[int(deg) % 7]) % 12


def voice(H, deg, kind, octave, prev=None, style="close"):
    """The chord on `deg` near `octave`; inversions chosen to move least from `prev` (voice leading)."""
    root = H.root(deg, octave)
    iv = H.tones(deg, kind)
    if style == "power":
        return [root, root + 7, root + 12]
    if style == "shell" and len(iv) >= 4:
        iv = [iv[0], iv[1], iv[3]] + iv[4:]
    if style == "open":
        return [root - 12] + [root + x for x in iv[1:]] + [root + 12]
    cands = []
    for inv in range(len(iv)):
        notes = sorted(root + x + (12 if k < inv else 0) for k, x in enumerate(iv))
        for sh in (-12, 0):
            cands.append([m + sh for m in notes])
    lo = 12 * (octave + 1) - 3
    cands = [c for c in cands if c[0] >= lo - 2] or cands
    if prev:
        pc = np.mean(prev)
        return min(cands, key=lambda c: abs(np.mean(c) - pc) + 0.1 * (c[-1] - c[0]))
    return min(cands, key=lambda c: abs(c[0] - (lo + 3)))


# --- Style resolution ---------------------------------------------------------------------------------

def merge(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def resolve(spec):
    name = spec.get("style")
    if not name:
        sys.exit(f"style? one of: {', '.join(list(STYLES) + list(LEGACY))}")
    if name in LEGACY:
        return name, None
    if name not in STYLES:
        sys.exit(f"style {name!r}? one of: {', '.join(list(STYLES) + list(LEGACY))}")
    return name, merge(STYLES[name], spec.get("override"))


# --- Timeline (sections, hits, beat grid), as music.py does it -----------------------------------------

def timeline(spec, lo, hi, beats_per_bar):
    dur = float(spec["duration"])
    hits = []
    for h in spec.get("hits", []):
        h = h if isinstance(h, dict) else {"at": h}
        if 0 < float(h["at"]) < dur:
            hits.append({"at": float(h["at"]), "soft": bool(h.get("soft"))})
    hits.sort(key=lambda h: h["at"])
    ss = sorted(spec.get("sections") or [{"at": 0, "energy": 2}], key=lambda s: float(s["at"]))
    ss = [s for i, s in enumerate(ss) if i == 0 or 0.5 < float(s["at"]) < dur - 0.5]
    ats = [0.0] + [float(s["at"]) for s in ss[1:]]
    bpm = M.fit_tempo(ats, [h["at"] for h in hits], lo, hi)
    beat = 60 / bpm
    starts, _ = M.place_sections(ats, beat)
    sections = []
    for i, s in enumerate(ss):
        if sections and starts[i] - sections[-1]["start"] < beat:
            sections.pop()
        sections.append({"name": s.get("name", f"s{i + 1}"), "at": float(s["at"]), "start": round(starts[i], 3),
                         "energy": int(np.clip(s.get("energy", 2), 0, 3))})
    sections[0]["start"] = 0.0
    for h in hits:
        if h["soft"]:
            continue
        cur = max((s for s in sections if s["start"] <= h["at"] + 1e-6), key=lambda s: s["start"])
        if cur is sections[-1] and cur["energy"] == 0:
            continue
        off = (h["at"] - cur["start"]) % beat
        if min(off, beat - off) > M.SNAP and h["at"] - cur["start"] >= beat:
            nxt = [s for s in sections if s["start"] > h["at"]]
            if not nxt or nxt[0]["start"] - h["at"] >= beat:
                sections.append(dict(cur, at=h["at"], start=round(h["at"], 3), rephase=True))
                sections.sort(key=lambda s: s["start"])
    return dur, hits, sections, bpm, beat


# --- Melody -------------------------------------------------------------------------------------------------

RHYTHMS = {  # (lengths in steps to pick from, weights, rest probability), for 4 steps a beat
    "sparse": ([4, 6, 8, 12], [3, 2, 3, 1], 0.45),
    "long": ([8, 12, 16], [3, 1, 2], 0.2),
    "flowing": ([2, 4, 6], [4, 4, 1], 0.12),
    "busy": ([1, 2, 3, 4], [3, 5, 1, 2], 0.08),
    "syncopated": ([1, 2, 3, 4, 6], [2, 3, 4, 2, 1], 0.2),
    "swing": ([2, 3, 4, 6], [3, 3, 2, 1], 0.2),
    "waltz": ([4, 8, 12, 2], [4, 3, 1, 1], 0.1),
    "lyrical": ([4, 6, 8, 12], [4, 2, 4, 2], 0.08),
}
STEPS = {  # melodic moves (scale steps) and their weights: lyrical lines move mostly by step
    "lyrical": ([-2, -1, 1, 2, 3, -3, 0], [.12, .33, .33, .1, .04, .04, .04]),
    "long": ([-2, -1, 1, 2, 3, -3, 0], [.15, .3, .3, .15, .04, .04, .02]),
}


def make_motif(rng, kind, steps_per_bar, sub):
    lens, w, rest = RHYTHMS.get(kind, RHYTHMS["flowing"])
    scale = sub / 4.0
    lens = [max(1, int(round(x * scale))) for x in lens]
    w = np.array(w, float) / sum(w)
    total, pos, out = 2 * steps_per_bar, 0, []
    rel = int(rng.choice([0, 2, 4]))
    if kind == "syncopated":
        pos = int(rng.choice([0, max(1, sub // 2)]))
    while pos < total:
        d = min(int(rng.choice(lens, p=w)), total - pos)
        if out and rng.random() < rest:
            pos += d
            continue
        if out:
            mv, pw = STEPS.get(kind, ([-2, -1, 1, 2, 3, -3], [.2, .25, .25, .2, .05, .05]))
            # an arch: rise through the first half of the phrase, fall back in the second
            bias = 0.12 if pos < total / 2 else -0.12
            pw = np.array(pw) * (1 + bias * np.sign(mv))
            rel = int(np.clip(rel + rng.choice(mv, p=pw / pw.sum()), -2, 9))
        if pos % sub == 0 and (pos // sub) % 2 == 0:
            rel = min((0, 2, 4, 7), key=lambda c: abs(c - rel))
        out.append((pos, rel, d))
        pos += d
    if out and kind in ("lyrical", "long"):  # the phrase ends on a chord tone, held to its end
        p, r, _ = out[-1]
        out[-1] = (p, min((0, 2, 4, 7), key=lambda c: abs(c - r)), total - p)
    return out


def phrase_form(rng, kind, spb, sub):
    a = make_motif(rng, kind, spb, sub)
    a2 = list(a)
    if a2:
        p, _, d = a2[-1]
        a2[-1] = (p, 0, d)  # the answer resolves to the root
    b = make_motif(rng, kind, spb, sub)
    return [a, a2, a, b]


# --- Rendering ----------------------------------------------------------------------------------------------

BUSES = ("pad", "comp", "echo", "bass", "drums", "lead", "fx", "tex")
GAIN = {"pad": 0.42, "comp": 0.5, "echo": 0.45, "bass": 0.62, "drums": 0.8, "lead": 0.45, "fx": 0.55, "tex": 0.25}
SEND = {"pad": 0.5, "comp": 0.3, "echo": 0.35, "bass": 0.02, "drums": 0.1, "lead": 0.35, "fx": 0.55, "tex": 0.2}
VEL = {"X": 1.0, "x": 0.72, "o": 0.42, "r": 0.6, "R": 0.6, "D": 1.0, "U": 0.8, "d": 0.7, "u": 0.55}
VOICE_GAIN = {"timp": 0.55, "frame": 0.8, "soft-cym": 0.5, "ride": 0.4, "hat": 0.6, "ohat": 0.5, "shaker": 0.6, "tamb": 0.5, "tick": 0.6, "bell": 0.7, "clave": 0.7}
CRASH_KITS = {"909", "acoustic", "breaks", "disco", "gated", "orch", "deep", "rumble"}


class Out:
    def __init__(self, n):
        self.n = n
        self.b = {k: np.zeros((2, n), np.float32) for k in BUSES}

    def add(self, bus, t, sig, pan=0.0, gain=1.0):
        sig = I.pan2(np.asarray(sig, float), pan)
        i = int(round(t * SR))
        if i < 0:
            sig, i = sig[:, -i:], 0
        if i >= self.n or sig.shape[1] == 0:
            return
        k = min(sig.shape[1], self.n - i)
        self.b[bus][:, i:i + k] += (sig[:, :k] * gain).astype(np.float32)


def render(st, spec, seed, out_dir, stem="music"):
    t_start = time.time()
    rng = np.random.default_rng(seed)
    beats, sub = st["meter"]
    spb = beats * sub
    ki = int(rng.integers(len(st["keys"])))  # always drawn, so a given key keeps the rest of the seed's choices
    key = spec.get("key") or st["keys"][ki]
    H = Harmony(key)
    b = spec.get("bpm", st["bpm"])
    lo, hi = (float(b), float(b)) if isinstance(b, (int, float)) else (float(b[0]), float(b[1]))
    dur, hits, sections, bpm, beat = timeline(spec, lo, hi, beats)
    bar, step = beats * beat, beat / sub
    n = int(round(dur * SR))
    out = Out(n)
    pi = int(rng.integers(len(st["progs"])))
    prog = spec.get("prog") or st["progs"][pi]
    cpb = st.get("cpb", 1)
    slot = bar / cpb
    end = spec.get("end", "ring")
    ring = sections[-1]["start"] if end == "ring" and sections[-1]["energy"] == 0 and len(sections) > 1 else None
    stop = ring if ring is not None else dur
    swing, human = float(st.get("swing", 0)), float(st.get("human", 0))
    kit = st["kit"]
    cache = {}

    def hit_of(voice_):
        if voice_ not in cache:
            cache[voice_] = [I.drum(voice_, kit, np.random.default_rng(seed * 101 + k + len(cache) * 7)) for k in range(3)]
        return cache[voice_][int(rng.integers(3))]

    def at_step(t0, i):
        t = t0 + i * step
        if swing:
            if st.get("swing8") and sub == 4 and i % 4 == 2:
                t += swing * 2 * step
            elif not st.get("swing8") and i % 2 == 1:
                t += swing * step
        if human:
            t += rng.normal(0, human)
        return t

    # chord slots and bars
    slots, bars = [], []
    for si, s in enumerate(sections):
        t0, t1 = s["start"], sections[si + 1]["start"] if si + 1 < len(sections) else dur
        k, tb = 0, t0
        while tb < t1 - 1e-6:
            bars.append((tb, min(tb + bar, t1), s, len([x for x in bars if x[2] is s])))
            tb += bar
        tc = t0
        while tc < t1 - 1e-6:
            deg = 0 if (ring is not None and tc >= ring) else prog[k % len(prog)]
            slots.append((tc, min(tc + slot, t1), deg, s))
            tc, k = tc + slot, k + 1

    def chord_at(t):
        cur = slots[0]
        for c in slots:
            if c[0] <= t + 1e-6:
                cur = c
        return cur

    def live(t, t_end):
        return 0 <= t < min(stop, t_end) - 0.01

    kind = st.get("chords", "triad")
    bright = lambda e: 0.2 + 0.25 * e  # noqa: E731
    shape = float(st.get("dynamics", 0.0))  # phrase arcs: swell to the middle of every 4 bars and back

    def arc(kb, i):
        if not shape:
            return 1.0
        pos = ((kb % 4) * spb + i) / (4 * spb)
        return (1 - shape) + shape * 1.3 * np.sin(np.pi * pos)

    roll = float(st.get("roll", 0.0))

    # --- pads (sustained, per chord slot)
    for key_ in ("pad", "pad2"):
        p = st.get(key_)
        if not p:
            continue
        prev = None
        for t0, t1, deg, s in slots:
            if s["energy"] < p["min"] or t0 >= stop:
                continue
            ch = voice(H, deg, kind if kind != "power" else "triad", p.get("oct", 4), prev)
            prev = ch
            ctx = dict(bright=bright(s["energy"]), roll=roll)
            if p.get("attack"):
                ctx["attack"] = p["attack"]
            out.add("pad", t0, I.play(p["inst"], ch, min(t1, stop) - t0, 0.8, rng, **ctx), gain=p.get("gain", 1.0))

    # --- comp layers
    for L in st.get("comp", []):
        bus = "echo" if L.get("delay") else "comp"
        g = L.get("gain", 1.0)
        prev = None
        typ = L["type"]
        for t0, t1, s, kb in bars:
            e = s["energy"]
            if e < L["min"] or e > L.get("max", 3) or t0 >= stop:
                continue
            for i in range(spb):
                t = at_step(t0, i)
                if not live(t, t1):
                    continue
                c0, c1, deg, _ = chord_at(t0 + i * step)
                ch = voice(H, deg, kind, L.get("oct", 4), prev, L.get("voicing", "close"))
                if typ == "stab" or typ == "strum":
                    pat = L["pattern"].replace(" ", "")
                    c = pat[(kb * spb + i) % len(pat)]
                    if c == ".":
                        continue
                    j = 1
                    while j < spb and pat[(kb * spb + i + j) % len(pat)] == ".":
                        j += 1
                    d = j * step if L.get("hold") or typ == "strum" else min(j, 2) * step * 0.9
                    v = VEL.get(c, 0.8) * (0.7 + 0.1 * e) * arc(kb, i)
                    stroke = "D" if c in "Dd" else "U"
                    notes = ch if typ == "stab" else voice(H, deg, kind, 3, None, "close") + [ch[0] + 12, ch[1] + 12]
                    out.add(bus, t, I.play(L["inst"], notes, d, v, rng, bright=bright(e), stroke=stroke, roll=roll),
                            pan=0.15 if typ == "stab" else -0.15, gain=g)
                    prev = ch
                elif typ == "arp":
                    rate = L.get("rate", 2)
                    every = max(1, int(round(sub / rate)))
                    if i % every:
                        continue
                    tones = ch + [m + 12 for m in ch] + ([m + 24 for m in ch] if L.get("wide") else [])
                    order = L.get("order", [0, 1, 2, 3])
                    k = (kb * spb + i) // every
                    m = tones[order[k % len(order)] % len(tones)]
                    ring_ = L.get("ring", 1.0) * every * step * 0.95
                    v = (0.65 + 0.1 * e) * arc(kb, i) * (rng.uniform(0.9, 1.05) if human else 1.0)
                    out.add(bus, t, I.play(L["inst"], m, ring_, v, rng, bright=bright(e)),
                            pan=L.get("spread", 0.35) * np.sin(k * 1.3), gain=g)
                    prev = ch
                elif typ == "ostinato":
                    every = 1 if L.get("sixteenths") else max(1, sub // 2)
                    if i % every:
                        continue
                    k = i // every
                    r = H.root(deg, L.get("oct", 3))
                    m = r + [0, 0, 7, 0, 0, 7, 0, 12][k % 8]
                    out.add(bus, t, I.play(L["inst"], m, every * step * 0.8, 0.9 if k % 3 == 0 else 0.6, rng,
                                           bright=bright(e)), pan=-0.2, gain=g)
                elif typ == "pad":
                    if i == 0:
                        ctx = dict(bright=bright(e), roll=roll)
                        if L.get("attack"):
                            ctx["attack"] = L["attack"]
                        out.add(bus, t0, I.play(L["inst"], ch, min(t1, stop) - t0, 0.8, rng, **ctx), gain=g)
                        prev = ch
                elif typ == "waltz" and beats == 3:
                    if i == 0:
                        out.add(bus, t, I.play(L["inst"], H.root(deg, 2) + 12, beat * 0.95, 0.8, rng), gain=g)
                    elif i % sub == 0:
                        out.add(bus, t, I.play(L["inst"], ch, beat * 0.6, 0.55, rng), pan=0.1, gain=g)
                elif typ == "fingerpick":
                    # Travis picking: the thumb alternates root and fifth on the beats, the fingers
                    # pick the upper chord tones between them
                    half = max(1, sub // 2)
                    if i % half:
                        continue
                    k = i // half
                    r = H.root(deg, L.get("oct", 3) - 1)
                    up = sorted(ch)
                    if k % 2 == 0:
                        m = r if (k // 2) % 2 == 0 else r + 7
                        v = 0.8
                    else:
                        m = up[[1, 2, 0, 2][(k // 2) % 4] % len(up)] + 12
                        v = 0.6
                    out.add(bus, t, I.play(L["inst"], m, 2 * half * step, v * arc(kb, i) * rng.uniform(0.9, 1.05), rng),
                            pan=-0.15 if k % 2 == 0 else 0.2, gain=g)
                    prev = ch
                elif typ == "jazz":
                    if i == 0:
                        pats = [[(0, 3)], [(5, 1), (9, 2)], [(2, 1), (8, 3)], [(3, 2), (11, 1)], [(0, 1), (6, 3)]]
                        for p0, d in pats[int(rng.integers(len(pats)))]:
                            if p0 < spb:
                                tj = at_step(t0, p0)
                                if live(tj, t1):
                                    out.add(bus, tj, I.play(L["inst"], ch, d * step, 0.6 + 0.1 * rng.random(), rng),
                                            pan=0.1, gain=g)
                        prev = ch
                elif typ == "generative":
                    every = max(1, sub // 2)
                    if i % every or rng.random() > L.get("density", 0.3) * (0.6 + 0.2 * e):
                        continue
                    if L.get("cluster"):
                        m = H.root(deg, L.get("oct", 5)) + int(rng.choice([1, 6, 11, 13]))
                    else:
                        m = H.midi(deg + int(rng.choice([0, 2, 4, 7, 9])), L.get("oct", 5))
                    out.add(bus, t, I.play(L["inst"], m, 2 * beat, 0.5 + 0.3 * rng.random(), rng),
                            pan=rng.uniform(-0.6, 0.6), gain=g)

    # --- bass
    bs = st.get("bass")
    if bs:
        prev_note = None
        for t0, t1, s, kb in bars:
            e = s["energy"]
            if e < bs["min"] or t0 >= stop:
                continue
            octv = bs.get("oct", 2)
            if bs.get("walk"):
                for q in range(beats):
                    t = at_step(t0, q * sub)
                    if not live(t, t1):
                        continue
                    deg = chord_at(t0 + q * beat)[2]
                    r = H.root(deg, octv)
                    if q == 0:
                        m = r
                    elif q == beats - 1:
                        nxt = H.root(chord_at(t0 + bar + 1e-3)[2], octv)
                        m = nxt + int(rng.choice([-1, 1]))
                    else:
                        m = H.midi(deg + int(rng.choice([1, 2, 4, 5])), octv)
                        m -= 12 if m - r > 9 else 0
                    out.add("bass", t, I.play(bs["inst"], m, beat * 0.9, 0.85, rng))
                continue
            if bs.get("follow"):
                lay = st["drums"]["extra" if e >= 3 else "main"]
                pat = (lay.get(bs["follow"]) or st["drums"]["main"].get(bs["follow"], "X")).replace(" ", "")
            else:
                pat = bs["pattern"].replace(" ", "")
            acc = bs.get("accent", "").replace(" ", "")
            for i in range(spb):
                c = pat[(kb * spb + i) % len(pat)]
                if c in ".-":
                    continue
                j = 1
                while j < 4 * sub and pat[(kb * spb + i + j) % len(pat)] == "-":
                    j += 1
                if j == 1:
                    while j < sub and pat[(kb * spb + i + j) % len(pat)] == ".":
                        j += 1
                t = at_step(t0, i)
                if not live(t, t1):
                    continue
                deg = chord_at(t0 + i * step)[2]
                r = H.root(deg, octv)
                if c in "XxoRr":
                    m = r
                elif c == "O":
                    m = r + 12
                elif c == "5":
                    m = r + 7
                elif c == "3":
                    m = H.midi(deg + 2, octv)
                    m -= 12 if m - r >= 12 else 0
                elif c == "7":
                    m = H.midi(deg + 6, octv)
                    m -= 12 if m - r >= 12 else 0
                elif c == "A":
                    m = H.root(chord_at(t0 + (i + 1) * step)[2], octv) - 1
                else:
                    m = r
                if bs.get("follow") and kb % 2 == 1 and i > spb // 2 and rng.random() < 0.3:
                    m += 12
                v = VEL.get(c, 0.85) if c in "Xxo" else (0.6 if c == "r" else 0.85)
                if acc:
                    v = 1.0 if acc[(kb * spb + i) % len(acc)] in "Xx" else 0.7
                ctx = dict(bright=bright(e), glide=prev_note if bs.get("glide") and prev_note != m else None)
                out.add("bass", t, I.play(bs["inst"], m, j * step * 0.92, v, rng, **ctx))
                prev_note = m

    # --- drums
    dr = st["drums"]
    for t0, t1, s, kb in bars:
        e = s["energy"]
        if e == 0 or t0 >= stop:
            continue
        lay = dict(dr.get("light", {})) if e == 1 else dict(dr.get("main", {}))
        if e == 3:
            lay.update(dr.get("extra", {}))
        for voice_, pat in lay.items():
            pat = pat.replace(" ", "")
            for i in range(spb):
                c = pat[(kb * spb + i) % len(pat)]
                if c == ".":
                    continue
                t = at_step(t0, i)
                if not live(t, t1):
                    continue
                rolls = {"r": 3, "R": 4}.get(c, 1)
                for q in range(rolls):
                    tq = t + q * step / rolls
                    sig = I.drum("timp", kit, rng, root=H.root(chord_at(tq)[2], 2)) if voice_ == "timp" else hit_of(voice_)
                    out.add("drums", tq, sig, pan={"hat": 0.3, "ohat": 0.3, "shaker": -0.3, "ride": 0.35, "tamb": -0.25,
                                                    "conga-lo": -0.35, "conga-hi": 0.35, "bongo": 0.4, "bell": -0.2,
                                                    "clave": 0.2, "tom-lo": -0.3, "tom-hi": 0.3}.get(voice_, 0.0),
                            gain=VEL.get(c, 0.7) * (0.85 if e == 1 else 1.0) * VOICE_GAIN.get(voice_, 1.0))
        # fills: the last beat of a bar before a climb, and every 8th bar at full energy
        nxt = [x for x in sections if x["start"] > t0 + 1e-6]
        climbing = nxt and nxt[0]["start"] - t1 < 1e-3 and nxt[0]["energy"] > e
        if e >= 2 and st.get("fill", "none") != "none" and (climbing or kb % 8 == 7):
            for q in range(sub):
                t = t0 + bar - beat + q * step
                if not live(t, t1 + beat):
                    continue
                v = st["fill"]
                sig = hit_of("snare") if v == "snare16" else hit_of("tom-hi" if q < sub // 2 else "tom-lo")
                out.add("drums", t, sig, gain=0.45 + 0.5 * q / sub)
    for s in sections:
        if s["energy"] >= 2 and kit in CRASH_KITS and not st.get("natural") and s["start"] < stop and not any(abs(h["at"] - s["start"]) < 0.05 for h in hits):
            out.add("drums", s["start"], I.drum("crash", kit, rng), gain=0.55)

    # --- lead and counter-melody: a phrase form (A A' A B) over the chords
    for key_ in ("lead", "counter"):
        ld = st.get(key_)
        if not ld:
            continue
        forms = {}
        last = None
        for t0, t1, s, kb in bars:
            e = s["energy"]
            if e < ld["min"] or t0 >= stop:
                continue
            fk = s["name"]
            if fk not in forms:
                forms[fk] = phrase_form(rng, ld.get("rhythm", "flowing"), spb, sub)
            motif = forms[fk][(kb // 2) % 4]
            half = kb % 2
            for pos, rel, d in motif:
                if not (half * spb <= pos < (half + 1) * spb):
                    continue
                t = at_step(t0, pos - half * spb)
                if not live(t, t1 + bar):
                    continue
                deg = chord_at(t + 1e-3)[2]
                if ld.get("scale") == "penta":
                    m = H.penta_midi(H.penta.index(min(H.penta, key=lambda p: abs(p - deg % 7))) + rel, ld.get("oct", 5))
                else:
                    m = H.midi(deg + rel, ld.get("oct", 5))
                glide = last[0] if ld.get("legato") and last and abs(t - last[1]) < 0.06 and last[0] != m else None
                v = (0.75 + 0.1 * rng.random()) * arc(kb, pos - half * spb)
                out.add("lead", t, I.play(ld["inst"], m, d * step * (1.02 if ld.get("legato") else 0.95), v, rng,
                                          bright=bright(e), glide=glide),
                        pan=0.12 if key_ == "lead" else -0.2, gain=ld.get("gain", 1.0) * (1.0 if key_ == "lead" else 0.6))
                last = (m, t + d * step)

    # --- the ending rings on the tonic
    if ring is not None:
        src = st.get("pad") or (st.get("comp") or [{}])[0]
        inst = src.get("inst", "piano") if src.get("type", "pad") in ("pad", "stab", "strum", "waltz", "jazz") or "type" not in src else "piano"
        ch = voice(H, 0, kind if kind != "power" else "triad", 4)
        out.add("pad", ring, I.play(inst if inst in I.INSTRUMENTS else "piano", ch, dur - ring, 0.8, rng, bright=0.3))
        if st.get("bass"):
            out.add("bass", ring, I.play(st["bass"]["inst"], H.root(0, st["bass"].get("oct", 2)), min(3.0, dur - ring), 0.8, rng))

    # --- hits: impact and riser in the style; soft hits a cymbal (or the style's gentle sound)
    for h in hits:
        t = h["at"]
        if h["soft"]:
            out.add("fx", t, I.drum("soft-cym" if st.get("natural") else "crash", "acoustic", rng), pan=0.15, gain=0.5)
            continue
        out.add("fx", t, I.impact(st.get("impact", "boom"), rng, H.root(0, 2)), gain=0.6 if st.get("natural") else 0.9)
        length = min(bar if st.get("natural") else 2 * bar, 4.0, t - 0.1)
        if length > 0.8 and st.get("riser", "noise") != "none":
            out.add("fx", t - length, I.riser(st.get("riser", "noise"), length, rng, beat, H.root(0, 2)),
                    gain=0.45 if st.get("natural") else 0.8)

    # --- side-chain pump and the drop (a beat of silence before a hard hit into energy 2+)
    if st.get("sidechain"):
        env = np.ones(n, np.float32)
        w = int(beat * SR)
        dip = (1 - st["sidechain"] * np.exp(-np.arange(w) / (0.11 * SR))).astype(np.float32)
        kick_pat = st["drums"].get("main", {}).get("kick", "")
        for t0, t1, s, kb in bars:
            if s["energy"] < 2 or not kick_pat:
                continue
            for i in range(spb):
                if kick_pat[(kb * spb + i) % len(kick_pat)] != "." and live(t0 + i * step, t1):
                    a = int((t0 + i * step) * SR)
                    k = min(w, n - a)
                    env[a:a + k] = np.minimum(env[a:a + k], dip[:k])
        for k_ in ("pad", "comp", "echo", "bass"):
            out.b[k_] *= env
    if st.get("drop"):
        g = np.ones(n, np.float32)
        for h in hits:
            nxt = [s for s in sections if abs(s["start"] - h["at"]) < 0.05]
            if h["soft"] or not nxt or nxt[0]["energy"] < 2 or h["at"] < 2 * beat:
                continue
            a, z = int((h["at"] - beat) * SR), int(h["at"] * SR)
            r = int(0.02 * SR)
            g[a:z] = 0.0
            g[a - r:a] = np.minimum(g[a - r:a], np.linspace(1, 0, r))
        for k_ in BUSES:
            if k_ != "fx":
                out.b[k_] *= g

    # --- texture bed
    if st.get("texture"):
        out.b["tex"] += I.texture(st["texture"], n, rng).astype(np.float32)

    # --- effects and space
    B = {k: out.b[k].astype(float) for k in BUSES}
    dly = st.get("delay")
    if dly:
        d, fb, taps = {"dotted8": (0.75 * beat, 0.38, 6), "quarter": (beat, 0.35, 5), "dub": (0.75 * beat, 0.58, 9)}[dly]
        B["echo"] = I.delay(B["echo"], d, fb, taps, dark=400 if dly == "dub" else 600)
        B["lead"] = I.delay(B["lead"], d, fb * 0.7, 4)
        if dly == "dub":
            B["drums"] = B["drums"] + (I.delay(B["drums"], d, 0.5, 6) - B["drums"]) * 0.35
    if (st.get("lead") or {}).get("chorus"):
        B["lead"] = I.chorus(B["lead"])
    mix = merge(GAIN, st.get("mix"))
    dry = sum(B[k] * mix[k] for k in BUSES)
    wet_amt = float(st.get("wet", 0.25))
    rt = float(st.get("rt60", 2.0))
    if rt > 0.2 and wet_amt > 0:
        send = sum(B[k] * mix[k] * SEND[k] for k in BUSES)
        irL, irR = A.hall_ir(rt, rng, damp=float(st.get("damp", 0.45)))
        mono = send.mean(axis=0)
        wet = np.stack([M.fftconv(send[0] * 0.7 + mono * 0.3, irL), M.fftconv(send[1] * 0.7 + mono * 0.3, irR)])
        x = dry + wet * wet_amt * 2.2
    else:
        x = dry
    stems = {k: round(20 * np.log10(max(np.sqrt(np.mean((B[k] * mix[k]) ** 2)), 1e-9)), 1) for k in BUSES}

    # --- master: tilt, low-pass, saturation, crush, tape wobble, width
    ms_ = st.get("master", {})
    if ms_.get("tilt"):
        tl = float(ms_["tilt"])
        low = np.stack([M.filt(x[0], hi=1500), M.filt(x[1], hi=1500)])
        x = x + tl * (x - low) if tl > 0 else x + (-tl) * (low - x) * 0.6
    if ms_.get("lowpass"):
        x = np.stack([M.filt(x[0], hi=ms_["lowpass"], order=2), M.filt(x[1], hi=ms_["lowpass"], order=2)])
    x /= max(np.max(np.abs(x)), 1e-9)
    if ms_.get("sat"):
        x = I.sat(x * 0.9, float(ms_["sat"]))
    if ms_.get("crush"):
        x = 0.5 * x + 0.5 * I.crush(x, int(ms_["crush"]), 2 if ms_["crush"] <= 8 else 1)
    if ms_.get("wobble"):
        x = I.wobble(x, float(ms_["wobble"]), 0.5, rng)
    mid, side = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2
    side = M.filt(side, lo=200) * float(st.get("width", 1.25))
    x = np.stack([mid + side, mid - side])
    fi = int(0.01 * SR)
    x[:, :fi] *= np.linspace(0, 1, fi)
    tail = int((3.0 if ring is None else min(2.0, max(0.5, (dur - ring) / 2))) * SR)
    tail = min(tail, n)
    x[:, -tail:] *= np.linspace(1, 0, tail) ** 1.5

    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, f"{stem}.wav")
    x /= max(np.sqrt(np.mean(x ** 2)), 1e-9) * 8
    M.write_wav(wav, M.limit(x))
    lufs, _ = M.loudness(wav)
    x *= 10 ** ((-16.0 - lufs) / 20)
    x = M.limit(x)
    M.write_wav(wav, x)
    lufs, pk = M.loudness(wav)
    pictures(wav, out_dir, stem)

    grid = [tb + q * beat for tb, t1, _, _ in bars for q in range(beats) if tb + q * beat < t1 - 1e-6]
    grid = [g for g in grid if 0 <= g < dur] or [0.0]
    hit_rep = []
    for h in hits:
        g = min(grid, key=lambda v: abs(v - h["at"]))
        hit_rep.append({"at": h["at"], "beat": round(g, 3), "errMs": round((h["at"] - g) * 1000),
                        "downbeat": any(abs(tb - g) < 0.002 for tb, *_ in bars), "soft": h["soft"]})
    return dict(key=key, bpm=round(bpm, 2), beat=round(beat, 4), meter=list(st["meter"]), prog=prog,
                duration=dur, lufs=lufs, peak=pk, sections=sections, hits=hit_rep, stems=stems,
                bars=[round(tb, 3) for tb, *_ in bars], beats=[round(g, 3) for g in grid],
                fingerprint=fingerprint(x), seconds=round(time.time() - t_start, 1))


def pictures(wav, out_dir, stem):
    for name, fc in ((f"{stem}-wave.png", "showwavespic=s=1800x300:colors=0x5CB2FF"),
                     (f"{stem}-spectrum.png", "showspectrumpic=s=1600x512:legend=1")):
        M.subprocess.run([M.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", wav, "-filter_complex", fc,
                          "-frames:v", "1", os.path.join(out_dir, name)], check=True)


def fingerprint(x):
    """What sets a track apart, in numbers you can compare without hearing it: note onsets per
    second, the brightness (spectral centroid), the share of low and high energy, the dynamics."""
    mono = x.mean(axis=0)
    N, hop = 2048, 1024
    nf = max(1, (len(mono) - N) // hop)
    fr = np.lib.stride_tricks.sliding_window_view(mono, N)[::hop][:nf] * np.hanning(N)
    S = np.abs(np.fft.rfft(fr, axis=1))
    f = np.fft.rfftfreq(N, 1 / SR)
    flux = np.maximum(np.diff(np.log1p(S * 10), axis=0), 0).sum(axis=1)
    thr = np.convolve(flux, np.ones(9) / 9, mode="same") * 1.4 + 1e-9
    peaks = (flux > thr) & (flux > np.roll(flux, 1)) & (flux >= np.roll(flux, -1))
    P = S ** 2
    tot = P.sum() + 1e-12
    rms = np.sqrt(np.mean(fr ** 2, axis=1)) + 1e-9
    return {"onsetsPerSec": round(float(peaks.sum() / (len(mono) / SR)), 2),
            "centroidHz": round(float((P.sum(axis=0) * f).sum() / tot)),
            "low": round(float(P[:, f < 150].sum() / tot), 3), "high": round(float(P[:, f > 4000].sum() / tot), 3),
            "dynamicsDb": round(float(20 * np.log10(np.percentile(rms, 95) / np.percentile(rms, 30))), 1)}


def distance(a, b):
    fa, fb = a["fingerprint"], b["fingerprint"]
    d = [np.log2(a["bpm"] / b["bpm"]) * 2, np.log2((fa["onsetsPerSec"] + 0.5) / (fb["onsetsPerSec"] + 0.5)),
         np.log2(fa["centroidHz"] / max(fb["centroidHz"], 1)), (fa["low"] - fb["low"]) * 4, (fa["high"] - fb["high"]) * 6,
         (fa["dynamicsDb"] - fb["dynamicsDb"]) / 6, 0.0 if a["meter"] == b["meter"] else 1.0,
         0.0 if a.get("family") == b.get("family") else 0.7]
    return float(np.sqrt(sum(v * v for v in d)))


# --- The legacy engines, as styles ---------------------------------------------------------------------------

def render_legacy(name, spec, seed, out_dir, stem):
    import shutil
    tmp = out_dir if stem == "music" else os.path.join(out_dir, ".legacy")
    if isinstance(spec.get("bpm"), (int, float)):
        spec = dict(spec, bpm=[spec["bpm"], spec["bpm"]])
    if name == "aerial":
        import aerial
        aerial.compose(spec, tmp, seed)
    else:
        M.compose(dict(spec, mood=name.split(":", 1)[1]), tmp, seed)
    if tmp != out_dir:
        for a, b_ in (("music.wav", f"{stem}.wav"), ("music-wave.png", f"{stem}-wave.png"),
                      ("music-spectrum.png", f"{stem}-spectrum.png")):
            shutil.move(os.path.join(tmp, a), os.path.join(out_dir, b_))
        rep = json.load(open(os.path.join(tmp, "music.json"), encoding="utf-8"))
        shutil.rmtree(tmp)
    else:
        rep = json.load(open(os.path.join(out_dir, "music.json"), encoding="utf-8"))
    wav = os.path.join(out_dir, f"{stem}.wav")
    from aerial import decode
    rep.update(meter=[4, 4], fingerprint=fingerprint(decode(wav)), key=rep.get("key", spec.get("key")),
               duration=float(spec["duration"]), bpm=rep.get("bpm"))
    return rep


# --- Commands ---------------------------------------------------------------------------------------------------

METER_NAMES = {(4, 4): "4/4", (3, 4): "3/4", (4, 3): "12/8", (2, 3): "6/8", (5, 4): "5/4"}


def list_styles():
    fam = {}
    for k, s in STYLES.items():
        fam.setdefault(s["family"], []).append(k)
    for f, ks in fam.items():
        print(f"{f}:")
        for k in ks:
            s = STYLES[k]
            print(f"  {k:<10} {METER_NAMES.get(tuple(s['meter']), s['meter']):<9} {s['bpm'][0]}-{s['bpm'][1]} bpm  {s['feel']}")
    print("legacy:")
    for k, v in LEGACY.items():
        print(f"  {k:<15} {v}")


def sample_spec(st, bpm, seconds=None):
    beats = st["meter"][0] if st else 4
    bar = beats * 60 / bpm
    if seconds:  # a short sample: the full groove straight away, then the ending
        ring = min(max(1.2, 0.3 * seconds), bar)
        return {"duration": round(seconds, 3), "bpm": bpm, "end": "ring", "hits": [],
                "sections": [{"name": "groove", "at": 0, "energy": 3},
                             {"name": "ending", "at": round(seconds - ring, 3), "energy": 0}]}
    nb3 = 4 if bar < 3 else 2
    intro = 2 * bar
    groove = intro + nb3 * bar
    dur = groove + max(1.5 * bar, 3.0)
    return {"duration": round(dur, 3), "bpm": bpm,
            "sections": [{"name": "intro", "at": 0, "energy": 1}, {"name": "groove", "at": round(intro, 3), "energy": 3},
                         {"name": "ending", "at": round(groove, 3), "energy": 0}],
            "hits": [round(intro, 3), {"at": round(groove, 3), "soft": True}], "end": "ring"}


def pick_styles(n, seed, first=None, electronic=False):
    """n styles from different families: the natural ones, unless electronic is asked for."""
    rng = np.random.default_rng(seed)
    fams = {}
    for k, s in STYLES.items():
        if electronic or s.get("natural"):
            fams.setdefault(s["family"], []).append(k)
    order = list(fams)
    rng.shuffle(order)
    out = [first] if first else []
    used = {STYLES[first]["family"]} if first in STYLES else set()
    for f in order:
        if len(out) >= n:
            break
        if f in used:
            continue
        out.append(str(rng.choice(fams[f])))
        used.add(f)
    pool = [k for f in fams.values() for k in f if k not in out]
    while len(out) < n and pool:
        out.append(str(pool.pop(int(rng.integers(len(pool))))))
    return out


def cmd_sample(spec, out_dir, names, n, seed, key, seconds=None):
    names = names or pick_styles(n, seed, spec.get("style"), bool(spec.get("electronic")))
    seen, made = {}, []
    for name in names:
        k = seen.get(name, 0)
        seen[name] = k + 1
        s_seed = seed + 17 * k
        st = resolve(dict(spec, style=name))[1]
        rng = np.random.default_rng(s_seed)
        lo, hi = st["bpm"] if st else M.MOODS[name.split(":", 1)[1]]["bpm"] if name.startswith("mood:") else (100, 116)
        bpm = float(spec["bpm"]) if isinstance(spec.get("bpm"), (int, float)) else round(float(rng.uniform(lo, hi)), 1)
        sp = sample_spec(st, bpm, seconds)
        if key or spec.get("key"):
            sp["key"] = key or spec["key"]
        elif name == "aerial":
            sp["key"] = "D major"
        d = os.path.join(out_dir, f"{name.replace(':', '-')}-s{s_seed}")
        if st is None:
            rep = render_legacy(name, sp, s_seed, d, "sample")
        else:
            rep = render(st, sp, s_seed, d, "sample")
        rep.update(style=name, seed=s_seed, family=(st or {}).get("family", "legacy"), override=spec.get("override"),
                   feel=(st or {}).get("feel", LEGACY.get(name, "")), sample=os.path.join(d, "sample.wav"))
        json.dump(rep, open(os.path.join(d, "sample.json"), "w", encoding="utf-8"), indent=1)
        made.append((d, rep))
        fp = rep["fingerprint"]
        print(f"{d}  {name}, {rep['key']}, {rep['bpm']} bpm, {rep['duration']:.1f} s: {rep.get('feel', '')}")
        print(f"    onsets {fp['onsetsPerSec']}/s, centroid {fp['centroidHz']} Hz, low {fp['low']}, high {fp['high']}, "
              f"dynamics {fp['dynamicsDb']} dB; {rep['lufs']:.1f} LUFS, peak {rep['peak']:.1f} dBFS")
    if len(made) > 1:
        print("distance between samples (under 1.0 = too alike, render another style or seed):")
        for i in range(len(made)):
            for j in range(i + 1, len(made)):
                dd = distance(made[i][1], made[j][1])
                flag_ = "  TOO ALIKE" if dd < 1.0 else ""
                print(f"    {made[i][1]['style']:>12} - {made[j][1]['style']:<12} {dd:4.2f}{flag_}")
    print("Give the user these paths to listen to. Compose nothing until they pick one; then "
          "`score.py approve <that folder>`.")


def cmd_approve(d):
    sj = os.path.join(d, "sample.json")
    if not os.path.exists(sj) or not os.path.exists(os.path.join(d, "sample.wav")):
        sys.exit(f"{d} is not a sample folder (no sample.json / sample.wav)")
    rep = json.load(open(sj, encoding="utf-8"))
    ap = {"style": rep["style"], "seed": rep["seed"], "key": rep["key"], "bpm": rep["bpm"], "prog": rep.get("prog"),
          "override": rep.get("override"), "sample": os.path.abspath(os.path.join(d, "sample.wav")),
          "approvedAt": datetime.datetime.now().isoformat(timespec="seconds")}
    path = os.path.join(os.path.dirname(os.path.abspath(d)), "approved.json")
    json.dump(ap, open(path, "w", encoding="utf-8"), indent=1)
    print(f"approved {rep['style']} (seed {rep['seed']}, {rep['key']}, {rep['bpm']} bpm) -> {path}")


def require_approval(spec, path):
    """The approval of a sample the user listened to; exits without one. Returns the spec with the
    approved style, seed, key, override and a tempo range around the sample's."""
    path = path or spec.get("approved")
    if not path:
        sys.exit("no approved sample: render samples first (score.py sample), let the user listen and pick, "
                 "then score.py approve <folder>; pass --approved <dir>/approved.json")
    if not os.path.exists(path):
        sys.exit(f"approval {path} not found")
    ap = json.load(open(path, encoding="utf-8"))
    if not os.path.exists(ap.get("sample", "")):
        sys.exit(f"the approved sample {ap.get('sample')} is gone: render and approve a sample again")
    out = dict(spec, style=ap["style"], seed=ap["seed"], key=ap["key"])
    if ap.get("prog") and not str(ap["style"]).startswith("mood:") and ap["style"] != "aerial":
        out["prog"] = ap["prog"]
    if ap.get("override") is not None:
        out["override"] = ap["override"]
    if "bpm" not in spec:
        out["bpm"] = [ap["bpm"] - 4, ap["bpm"] + 4]
    return out, ap


def cmd_compose(spec, out_dir, approved):
    spec, ap = require_approval(spec, approved)
    name, st = resolve(spec)
    seed = int(spec["seed"])
    if st is None:
        rep = render_legacy(name, spec, seed, out_dir, "music")
    else:
        rep = render(st, spec, seed, out_dir, "music")
    rep.update(style=name, seed=seed, approvedSample=ap["sample"], override=spec.get("override"))
    json.dump(rep, open(os.path.join(out_dir, "music.json"), "w", encoding="utf-8"), indent=1)
    print(f"{name}, {rep['key']}, {rep['bpm']} bpm, {rep['duration']:.2f} s, seed {seed} (from {ap['sample']})")
    for s in rep.get("sections", []):
        if "start" in s:
            print(f"  {s.get('name', ''):<10} energy {s['energy']}  at {s['at']:7.2f} -> bar {s['start']:7.2f}"
                  f"{'  (bar count restarted on a hit)' if s.get('rephase') else ''}")
    for h in rep.get("hits", []):
        if "errMs" in h:
            warn = "  WARNING > 60 ms off the beat" if abs(h["errMs"]) > 60 else ""
            print(f"  hit {h['at']:7.2f}  beat {h['beat']:7.2f}  {h['errMs']:+4d} ms{'  soft' if h['soft'] else ''}{warn}")
    print(f"  {rep['lufs']:.1f} LUFS, peak {rep['peak']:.1f} dBFS -> {os.path.join(out_dir, 'music.wav')}")


if __name__ == "__main__":
    out = M.opt("--out")
    seed = M.opt("--seed")
    names = M.opt("--styles")
    nn = int(M.opt("--n", "4"))
    key = M.opt("--key")
    approved = M.opt("--approved")
    seconds = M.opt("--seconds")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    mode = sys.argv[1]
    if mode == "styles":
        list_styles()
    elif mode == "sample":
        spec = json.load(open(sys.argv[2], encoding="utf-8")) if len(sys.argv) > 2 else {}
        if not out:
            sys.exit("--out <dir> for the samples")
        cmd_sample(spec, out, names.split(",") if names else None, nn, int(seed or spec.get("seed", 1)), key,
                   float(seconds) if seconds else None)
    elif mode == "approve" and len(sys.argv) == 3:
        cmd_approve(sys.argv[2])
    elif mode == "compose" and len(sys.argv) == 3:
        spec = json.load(open(sys.argv[2], encoding="utf-8"))
        cmd_compose(spec, out or os.path.dirname(os.path.abspath(sys.argv[2])), approved)
    else:
        sys.exit(__doc__)

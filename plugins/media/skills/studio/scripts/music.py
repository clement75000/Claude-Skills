"""Music: an original score, composed and synthesised here, fitted to the cut, then laid under it.

    <venv python> -I music.py moods                                     # the moods and their layers
    <venv python> -I music.py cuts <video | timeline.json> [--min 0.8]  # candidate hits
    <venv python> -I music.py compose <spec.json> [--out <dir>] [--seed N]
    <venv python> -I music.py mix <video> <music.wav> [--out <file>] [--under 8] [--duck 4] [--lead]
                                                       [--at 0] [--no-master]

Venv (once, shared with narrate.py): out/media/.venv/Scripts/python -m pip install numpy

Nothing is sampled, downloaded or made by a model: every note and drum is synthesised by this file
from oscillators and noise, from the spec and a seed. The track is original and the user's: it
needs no licence and no credit (a credit line is optional).

cuts: the shot changes of a video (scene detection), or the beats of teaser-build's timeline.json,
  as candidate hits -> <input>.cuts.json {duration, cuts}, and a spec skeleton on stdout.
compose: spec.json -> in --out (default: the spec's folder)
  music.wav (48 kHz stereo, exactly `duration` long, about -16 LUFS, peaks under -1.5 dBFS),
  music.json (bpm, key, beat and bar times, sections, hits and how far each is off the beat grid),
  music-wave.png and music-spectrum.png (to check its shape by eye).
  spec: {"duration": 62, "mood": "cinematic", "key": "D minor", "bpm": [84, 100] (or 92),
         "sections": [{"at": 0, "energy": 1}, {"at": 5, "energy": 2}, ..., {"at": 56, "energy": 0}],
         "hits": [5.0, 29.5, {"at": 41.2, "soft": true}, 56.0], "end": "ring" | "fade", "seed": 1}
  energy 0-3 adds layers. A hit gets an impact exactly at its time and a riser into it ("soft": a
  cymbal and a kick, no riser). The tempo is searched inside `bpm` so the hits fall on the beat grid
  (a warning when one is more than 60 ms off). Each section restarts the bar count at its `at`
  (snapped to the beat when one is within 60 ms; else the bar before it is short), so a section
  that starts on a hit starts exactly on the cut. A hard hit the grid still misses by more than
  60 ms restarts the bar count on itself in the same way.
  "end": "ring": a last section with energy 0 holds the tonic chord and rings out to the end;
  "fade": the music plays on and fades over the last 3 s.
mix: the music under the cut's own sound, at a fixed level `--under` LU below it, lightly ducked by
  it (`--duck` dB); `--lead`: the music leads and the game sound sits 6 LU under it; `--at`: the
  music starts that many seconds in. Then one fixed master gain to -14 LUFS and a peak limiter
  (unless --no-master); the video is copied -> <video>-music.mp4.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave

import numpy as np

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
SR = 48000
CEIL = 0.84  # -1.5 dBFS


def opt(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        val = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return val
    return default


def flag(name):
    if name in sys.argv:
        sys.argv.remove(name)
        return True
    return False


def probe_duration(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def has_audio(path):
    return bool(subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip())


def loudness(path):
    """(integrated LUFS, sample peak dBFS) of a file's sound."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=sample",
                        "-f", "null", "-"], capture_output=True, text=True, errors="replace")
    i = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    p = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r.stderr)
    if not i:
        sys.exit(f"no loudness for {path}:\n{r.stderr[-1500:]}")
    return float(i[-1]), float(p[-1]) if p else 0.0


# --- Harmony ---------------------------------------------------------------------------------------

NOTES = {"C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "F": 5, "F#": 6, "GB": 6, "G": 7,
         "G#": 8, "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11}
SCALES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10]}


def parse_key(s):
    m = re.match(r"\s*([A-Ga-g])([#b]?)\s*(major|minor|maj|min|m)?\s*$", s)
    if not m:
        sys.exit(f"key {s!r}? e.g. 'D minor', 'G major'")
    pc = NOTES[(m.group(1) + m.group(2)).upper()]
    return pc, "minor" if (m.group(3) or "major").lower() in ("minor", "min", "m") else "major"


class Harmony:
    def __init__(self, pc, mode):
        self.pc, self.sc = pc, SCALES[mode]

    def midi(self, deg, octave=4):
        """Scale degree (0 = tonic; any integer) -> MIDI note; octave 4 puts the tonic at C4..B4."""
        o, i = divmod(deg, 7)
        return 12 * (octave + 1 + o) + self.pc + self.sc[i]

    def chord(self, deg, sevenths=False, lo=52):
        """The diatonic chord on `deg`, voiced upwards from a root in [lo, lo+12)."""
        ms = [self.midi(deg + k) for k in ((0, 2, 4, 6) if sevenths else (0, 2, 4))]
        shift = 12 * int(np.floor((lo - ms[0]) / 12 + 1)) if ms[0] < lo else -12 * int((ms[0] - lo) // 12)
        return [m + shift for m in ms]

    def root(self, deg, lo=36):
        m = self.midi(deg, 2)
        while m < lo:
            m += 12
        while m >= lo + 12:
            m -= 12
        return m


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# --- Moods: key, tempo, progression (scale degrees), and the layers at each energy 0-3 ------------

MOODS = {
    "cinematic": dict(key="D minor", bpm=(80, 100), prog=[0, 5, 2, 6], bpc=1, sevenths=False, rt60=3.0,
                      layers=[{"pad"}, {"pad", "strings", "piano"},
                              {"pad", "strings", "ostinato", "bass_hold", "toms"},
                              {"pad", "strings", "ostinato", "bass_hold", "toms_full", "clap", "kick13", "lead"}]),
    "uplifting": dict(key="G major", bpm=(112, 126), prog=[0, 4, 5, 3], bpc=1, sevenths=False, rt60=2.2,
                      layers=[{"pad"}, {"pad", "arp8", "bass_hold"},
                              {"pad", "arp8", "bass8", "kick13", "clap", "hat_off"},
                              {"pad", "arp16", "bass8", "kick4", "clap", "hat16", "lead"}]),
    "ambient": dict(key="F major", bpm=(66, 80), prog=[0, 3, 5, 3], bpc=2, sevenths=True, rt60=3.6,
                    layers=[{"pad"}, {"pad", "piano"}, {"pad", "piano", "bass_hold", "arp8"},
                            {"pad", "piano", "bass_hold", "arp8", "kick_soft", "hat_off"}]),
    "driving": dict(key="A minor", bpm=(118, 132), prog=[0, 3, 5, 6], bpc=1, sevenths=False, rt60=2.0,
                    layers=[{"pad", "pulse"}, {"pad", "pulse", "bass_off"},
                            {"pad", "pulse", "bass_off", "kick4", "hat_off", "pump"},
                            {"pad", "arp16", "bass_off", "kick4", "clap", "hat16", "lead", "pump"}]),
    "tension": dict(key="E minor", bpm=(84, 100), prog=[0, 5, 0, 1], bpc=1, sevenths=False, rt60=2.8,
                    layers=[{"drone"}, {"drone", "pulse"}, {"drone", "pulse", "ostinato", "toms"},
                            {"drone", "pulse", "ostinato", "toms_full", "tremolo", "kick13"}]),
}

# bus: (gain, reverb send)
BUSES = {"pad": (0.5, 0.35), "strings": (0.45, 0.35), "keys": (0.5, 0.3), "bass": (0.65, 0.03),
         "drums": (0.8, 0.1), "fx": (0.7, 0.4)}


# --- Synthesis ---------------------------------------------------------------------------------------

def adsr(gate, a, d, s, r):
    ng, nr, na = max(1, int(gate * SR)), max(1, int(r * SR)), max(1, int(a * SR))
    t = np.arange(ng, dtype=float)
    e = s + (1 - s) * np.exp(-np.maximum(t - na, 0) / max(d * SR, 1))
    e[:na] *= t[:na] / na
    k = np.arange(nr) / nr
    return np.concatenate([e, e[-1] * np.exp(-5 * k) * (1 - k)])


def phase_of(freq, n, phase):
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    dt = f / SR
    return (phase + np.cumsum(dt) - dt[0]) % 1.0, dt


def saw(freq, n, phase=0.0):
    """Band-limited (polyBLEP) sawtooth."""
    p, dt = phase_of(freq, n, phase)
    y = 2 * p - 1
    m = p < dt
    x = p[m] / dt[m]
    y[m] -= x + x - x * x - 1
    m = p > 1 - dt
    x = (p[m] - 1) / dt[m]
    y[m] -= x * x + x + x + 1
    return y


def sine(freq, n, phase=0.0):
    return np.sin(2 * np.pi * phase_of(freq, n, phase)[0])


def filt(x, lo=None, hi=None, order=2):
    """Zero-phase Butterworth-shaped low/high/band-pass in the frequency domain."""
    pad = 4096
    n = len(x) + pad
    X = np.fft.rfft(x, n)
    f = np.fft.rfftfreq(n, 1 / SR)
    H = np.ones_like(f)
    if hi:
        H /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        H /= np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    return np.fft.irfft(X * H, n)[:len(x)]


def secs(n):
    return np.arange(n) / SR


class Synth:
    def __init__(self, rng):
        self.rng = rng

    def noise(self, n):
        return self.rng.standard_normal(n)

    def pad(self, ms, gate, cutoff, attack=0.5, release=1.2, detune=(-8, 0, 7)):
        e = adsr(gate, attack, 0.4, 0.85, release)
        n = len(e)
        out = np.zeros((2, n))
        for m in ms:
            for ch in (0, 1):
                for c in detune:
                    c += self.rng.uniform(-3, 3)
                    out[ch] += saw(hz(m) * 2 ** (c / 1200), n, self.rng.random())
        out = np.stack([filt(out[0], hi=cutoff), filt(out[1], hi=cutoff)])
        return out * e / (len(ms) * len(detune)) * 1.6

    def bass(self, m, gate, cutoff=420):
        e = adsr(gate, 0.006, 0.25, 0.75, 0.08)
        n = len(e)
        f = hz(m)
        y = 0.8 * sine(f, n) + 0.12 * sine(2 * f, n) + 0.3 * filt(saw(f, n), hi=cutoff)
        return y * e

    def additive(self, m, dur, nh, amp_pow, d0, d1, inharm, tail, damp):
        n = int((dur + tail) * SR)
        t = secs(n)
        f = hz(m)
        y = np.zeros(n)
        for k in range(1, nh + 1):
            fk = f * k * np.sqrt(1 + inharm * k * k)
            if fk > 15000:
                break
            y += np.sin(2 * np.pi * fk * t + self.rng.random() * 0.3) * k ** -amp_pow * np.exp(-(d0 + d1 * k) * t)
        y *= np.minimum(1, t / 0.003)
        y *= np.where(t > dur, np.exp(-(t - dur) * damp), 1.0)
        return y

    def pluck(self, m, dur):
        return self.additive(m, dur, 10, 1.2, 3.0, 1.5, 0.0, 0.3, 12)

    def piano(self, m, dur):
        return self.additive(m, dur, 12, 1.4, 0.7, 0.45, 0.0004, 1.2, 6)

    def lead(self, m, gate):
        e = adsr(gate, 0.05, 0.3, 0.7, 0.35)
        n = len(e)
        t = secs(n)
        vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.25) / 0.3, 0, 1)
        f = hz(m) * vib
        y = saw(f, n, self.rng.random()) + saw(f * 1.004, n, self.rng.random())
        return filt(y, hi=2600) * e * 0.5

    def stab(self, m, gate, cutoff=1400):
        e = adsr(gate * 0.6, 0.003, 0.08, 0.15, 0.06)
        return filt(saw(hz(m), len(e), self.rng.random()), hi=cutoff) * e

    def kick(self):
        n = int(0.5 * SR)
        t = secs(n)
        f = 45 + 110 * np.exp(-t / 0.03)
        y = sine(f, n) * np.exp(-t / 0.28)
        y += filt(self.noise(n), lo=2000) * np.exp(-t / 0.003) * 0.3
        return y

    def clap(self):
        n = int(0.4 * SR)
        t = secs(n)
        env = np.exp(-t / 0.12) * 0.6
        for d in (0.0, 0.011, 0.022):
            env += np.where(t >= d, np.exp(-(t - d) / 0.006), 0)
        return filt(self.noise(n), lo=800, hi=5000) * env * 0.5

    def hat(self, open_=False):
        n = int((0.35 if open_ else 0.12) * SR)
        t = secs(n)
        return filt(self.noise(n), lo=7000, hi=13000) * np.exp(-t / (0.25 if open_ else 0.04)) * 0.5

    def tom(self, f0):
        n = int(1.2 * SR)
        t = secs(n)
        y = sine(f0 * (1 + 0.6 * np.exp(-t / 0.05)), n) * np.exp(-t / 0.5)
        y += filt(self.noise(n), hi=1200) * np.exp(-t / 0.08) * 0.3
        return y

    def crash(self):
        n = int(2.5 * SR)
        t = secs(n)
        return filt(self.noise(n), lo=3500, hi=9000, order=3) * np.exp(-t / 0.7) * 0.22 * np.minimum(1, t / 0.002)

    def impact(self):
        n = int(3.0 * SR)
        t = secs(n)
        y = sine(30 + 40 * np.exp(-t / 0.25), n) * np.exp(-t / 1.1)
        y += sine(80 * (1 + 0.5 * np.exp(-t / 0.04)), n) * np.exp(-t / 0.3) * 0.5
        y += filt(self.noise(n), hi=2000) * np.exp(-t / 0.35) * 0.5
        return y * np.minimum(1, t / 0.001)

    def riser(self, length):
        n = int(length * SR)
        t = secs(n)
        x = t / length
        nz = self.noise(n)
        y = (filt(nz, hi=800) * (1 - x) + filt(nz, lo=2500, hi=8000, order=3) * x * 0.6) * x ** 2.5
        y += sine(300 * 5 ** x, n) * x ** 3 * 0.15
        y[-int(0.002 * SR):] *= np.linspace(1, 0, int(0.002 * SR))
        return y * 0.45


def fftconv(x, h):
    n = len(x) + len(h) - 1
    N = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(h, N), N)[:len(x)]


def impulse(rt60, rng):
    n = int(rt60 * SR)
    t = secs(n)
    out = []
    for _ in range(2):  # decorrelated left and right: width
        h = filt(rng.standard_normal(n) * np.exp(-6.9 * t / rt60), lo=150, hi=5500)
        h[:int(0.012 * SR)] = 0  # pre-delay
        out.append(h / np.sqrt(np.sum(h * h)))
    return out


class Mix:
    def __init__(self, n):
        self.n = n
        self.bus = {b: np.zeros((2, n)) for b in BUSES}

    def add(self, bus, t, sig, pan=0.0, gain=1.0):
        i = int(round(t * SR))
        if i >= self.n:
            return
        if sig.ndim == 1:
            a = (pan + 1) * np.pi / 4
            sig = np.stack([sig * np.cos(a), sig * np.sin(a)]) * np.sqrt(2)
        if i < 0:
            sig, i = sig[:, -i:], 0
        k = min(sig.shape[1], self.n - i)
        self.bus[bus][:, i:i + k] += sig[:, :k] * gain


# --- Time: the beat grid fitted to the hits ----------------------------------------------------------

SNAP = 0.06  # a section starts on the previous section's beat grid when one is this close (s)


def place_sections(ats, beat):
    """Each section's start: on the previous section's beat grid when a beat is within SNAP of its
    `at`, else exactly at `at` (the bar before it is then short; the hit's impact masks it). Returns
    the starts and, per section, how far its `at` was from the grid (s)."""
    starts, errs = [0.0], [0.0]
    for at in ats[1:]:
        k = round((at - starts[-1]) / beat)
        near = starts[-1] + k * beat
        errs.append(at - near)
        starts.append(near if abs(at - near) <= SNAP and near > starts[-1] else at)
    return starts, errs


def fit_tempo(ats, hits, lo, hi):
    """The bpm in [lo, hi] whose grid, restarted at each section, puts the hits nearest to beats and
    the section changes on beats of the section before (the hits weigh twice as much)."""
    mid = (lo + hi) / 2
    best = None
    for bpm in np.arange(lo, hi + 1e-9, 0.05):
        beat = 60 / bpm
        starts, errs = place_sections(ats, beat)
        cost = 0.5 * sum(e * e for e in errs if abs(e) <= 3 * SNAP)  # far ones start exactly at `at`
        for h in hits:
            s0 = max(s for s in starts if s <= h + 1e-6)
            if abs(h - s0) < 1e-3:
                continue  # on a section start
            k = round((h - s0) / beat)
            cost += (h - s0 - k * beat) ** 2
        cost += 1e-7 * (bpm - mid) ** 2
        if best is None or cost < best[0]:
            best = (cost, bpm)
    return best[1]


MOTIF_RHYTHMS = [[(0, 2), (2, 1), (3, 1), (4, 3), (7, 1)], [(0, 1.5), (1.5, 1.5), (3, 1), (4, 4)],
                 [(0, 1), (1, 1), (2, 2), (4, 2), (6, 2)], [(0, 3), (3, 1), (4, 2), (6, 2)]]
SPARSE_RHYTHMS = [[(0, 3), (4, 4)], [(0, 2), (2, 2), (4, 4)], [(1, 3), (4, 4)]]


def motif(rng, sparse):
    """Two bars: [(beat, scale steps above the chord root, length in beats)]. Notes on strong beats
    are chord tones; the walk moves by steps and small leaps."""
    rhythm = (SPARSE_RHYTHMS if sparse else MOTIF_RHYTHMS)[rng.integers(0, 3 if sparse else 4)]
    rel, out = int(rng.choice([0, 2, 4])), []
    for pos, d in rhythm:
        if out:
            rel = int(np.clip(rel + rng.choice([-2, -1, 1, 2], p=[0.25, 0.25, 0.25, 0.25]), 0, 7))
        if pos % 2 == 0:
            rel = min((0, 2, 4, 7), key=lambda c: abs(c - rel))
        out.append((pos, rel, d))
    return out


# --- Compose -----------------------------------------------------------------------------------------

def compose(spec, out_dir, seed):
    t_start = time.time()
    mood = spec.get("mood", "cinematic")
    if mood not in MOODS:
        sys.exit(f"mood {mood!r}? one of {', '.join(MOODS)}")
    M = MOODS[mood]
    rng = np.random.default_rng(seed)
    syn = Synth(rng)
    dur = float(spec["duration"])
    n = int(round(dur * SR))
    key = spec.get("key", M["key"])
    H = Harmony(*parse_key(key))
    b = spec.get("bpm", M["bpm"])
    lo, hi = (float(b), float(b)) if isinstance(b, (int, float)) else (float(b[0]), float(b[1]))

    hits = []
    for h in spec.get("hits", []):
        h = h if isinstance(h, dict) else {"at": h}
        if 0 < float(h["at"]) < dur:
            hits.append({"at": float(h["at"]), "soft": bool(h.get("soft"))})
    hits.sort(key=lambda h: h["at"])
    # Sections restart the bar count, as a film cue does: the music starts with the first at 0, and
    # each later one starts on its `at` (or the beat a hair from it, see place_sections).
    secs_spec = sorted(spec.get("sections") or [{"at": 0, "energy": 2}], key=lambda s: float(s["at"]))
    secs_spec = [s for i, s in enumerate(secs_spec) if i == 0 or 0.5 < float(s["at"]) < dur - 0.5]
    ats = [0.0] + [float(s["at"]) for s in secs_spec[1:]]
    bpm = fit_tempo(ats, [h["at"] for h in hits], lo, hi)
    beat, bar = 60 / bpm, 240 / bpm
    starts, _ = place_sections(ats, beat)
    sections = []
    for i, s in enumerate(secs_spec):
        if sections and starts[i] - sections[-1]["start"] < beat:
            sections.pop()  # two sections within a beat: the later one wins
        sections.append({"name": s.get("name", f"s{i + 1}"), "at": float(s["at"]), "start": round(starts[i], 3),
                         "energy": int(np.clip(s.get("energy", 2), 0, 3))})
    sections[0]["start"] = 0.0
    # A hard hit the grid still misses by more than SNAP restarts the bar count on itself (the same
    # section carries on): the cut lands exactly and its impact masks the short bar before it.
    for h in hits:
        if h["soft"]:
            continue
        cur = max((s for s in sections if s["start"] <= h["at"] + 1e-6), key=lambda s: s["start"])
        if cur is sections[-1] and cur["energy"] == 0:
            continue  # the ending rings on
        off = (h["at"] - cur["start"]) % beat
        if min(off, beat - off) > SNAP and h["at"] - cur["start"] >= beat:
            nxt = [s for s in sections if s["start"] > h["at"]]
            if not nxt or nxt[0]["start"] - h["at"] >= beat:
                sections.append(dict(cur, at=h["at"], start=round(h["at"], 3), rephase=True))
                sections.sort(key=lambda s: s["start"])

    def section_at(t):
        cur = sections[0]
        for s in sections:
            if s["start"] <= t + 1e-6:
                cur = s
        return cur

    end = spec.get("end", "ring")
    ring = sections[-1]["start"] if end == "ring" and sections[-1]["energy"] == 0 and len(sections) > 1 else None
    stop = ring if ring is not None else dur
    mix = Mix(n)
    pump = []

    # per bar: its start, its section, its index in the section, the chord degree
    info, bars = [], []
    for si, s in enumerate(sections):
        t0 = s["start"]
        t_end = sections[si + 1]["start"] if si + 1 < len(sections) else dur
        k = 0
        while t0 < t_end - 1e-6:
            deg = M["prog"][(k // M["bpc"]) % len(M["prog"])]
            info.append((t0, min(t0 + bar, t_end), s, k, deg))
            bars.append(t0)
            t0, k = t0 + bar, k + 1

    # sustained layers, one note per run of bars with the same chord and energy
    runs = []
    for t0, t1, s, _, deg in info:
        if t0 >= stop:
            break
        if runs and runs[-1][2] == deg and runs[-1][3] is s:
            runs[-1][1] = t1
        else:
            runs.append([t0, t1, deg, s])
    cutoff = [700, 1100, 1700, 2600]
    for t0, t1, deg, s in runs:
        a, gate = max(t0, 0.0), min(t1, stop) - max(t0, 0.0)
        if gate <= 0.05:
            continue
        e, f = s["energy"], M["layers"][s["energy"]]
        ms = H.chord(deg, M["sevenths"])
        if "pad" in f:
            mix.add("pad", a, syn.pad(ms, gate, cutoff[e]), gain=[0.8, 0.9, 0.85, 0.8][e])
        if "strings" in f:
            mix.add("strings", a, syn.pad([ms[0] - 12, ms[2] - 12, ms[0]], gate, 1400, attack=0.9,
                                          release=1.5, detune=(-5, 5)))
        if "drone" in f:
            r = H.root(0, 38)
            mix.add("pad", a, syn.pad([r, r + 7, r + 12], gate, 500 + 250 * e, attack=1.5, release=2.0))
        if "bass_hold" in f:
            mix.add("bass", a, syn.bass(H.root(deg), gate))

    # rhythmic layers, bar by bar
    motifs = {}
    for t0, t1, s, rel_bar, deg in info:
        if t0 >= stop:
            break
        e, f = s["energy"], M["layers"][s["energy"]]
        ms = H.chord(deg, M["sevenths"])
        root = H.root(deg)

        def ok(t):
            return 0 <= t < min(stop, t1) - 0.02

        def hit(bus, t, sig, pan=0.0, gain=1.0):
            if ok(t):
                mix.add(bus, t, sig, pan, gain)

        for i in range(4):
            t = t0 + i * beat
            if "kick4" in f or ("kick13" in f and i in (0, 2)):
                hit("drums", t, syn.kick())
            if "kick_soft" in f and i == 0:
                hit("drums", t, syn.kick(), gain=0.5)
            if "clap" in f and i in (1, 3):
                hit("drums", t, syn.clap(), pan=0.05)
            if "pump" in f and ok(t):
                pump.append(t)
        for i in range(8):
            t = t0 + i * beat / 2
            if "hat_off" in f and i % 2:
                hit("drums", t, syn.hat(), pan=0.3, gain=0.6)
            if "toms" in f and i in (0, 3, 6):
                hit("drums", t, syn.tom(72 if i else 62), pan=-0.15 if i else 0.0, gain=0.8)
            if "toms_full" in f and i in (0, 2, 3, 5, 6, 7):
                hit("drums", t, syn.tom(62 if i in (0, 3) else 88), pan=-0.2 if i % 2 else 0.2,
                    gain=1.0 if i in (0, 3, 6) else 0.6)
            if "ostinato" in f:
                m = root + 12 + [0, 0, 7, 0, 0, 7, 0, 12][i]
                hit("strings", t, syn.stab(m, beat / 2, 1600), pan=-0.25, gain=0.9 if i in (0, 3, 6) else 0.6)
            if "pulse" in f:
                hit("keys", t, syn.stab(H.root(deg, 48), beat / 2, 1200), pan=0.2, gain=0.5)
            if "bass8" in f or ("bass_off" in f and i % 2):
                hit("bass", t, syn.bass(root, beat / 2 * 0.8), gain=0.9)
            if "arp8" in f:
                tones = [m + 12 for m in ms] + [ms[0] + 24]
                hit("keys", t, syn.pluck(tones[[0, 1, 2, 3, 2, 1, 2, 1][i] % len(tones)], beat / 2 * 0.9),
                    pan=(-0.35 if i % 2 else 0.35), gain=0.55)
        for i in range(16):
            t = t0 + i * beat / 4
            if "hat16" in f:
                hit("drums", t, syn.hat(), pan=0.3, gain=0.5 if i % 2 else 0.3)
            if "arp16" in f:
                tones = [m + 12 for m in ms] + [ms[0] + 24]
                hit("keys", t, syn.pluck(tones[[0, 1, 2, 3, 2, 1, 0, 1][i % 8] % len(tones)], beat / 4 * 0.9),
                    pan=(-0.35 if i % 2 else 0.35), gain=0.45)
            if "tremolo" in f:
                hit("strings", t, syn.stab(ms[i % len(ms)] + 12, beat / 4, 2400), pan=0.3, gain=0.25)
        for layer, sparse, octave, bus, gain in (("piano", True, 4, "keys", 0.55), ("lead", False, 5, "keys", 0.45)):
            if layer not in f:
                continue
            mk = (s["name"], layer)
            if mk not in motifs:
                motifs[mk] = motif(rng, sparse or e < 2)
            for pos, rel, d in motifs[mk]:
                if 4 * (rel_bar % 2) <= pos < 4 * (rel_bar % 2) + 4:
                    t = t0 + (pos - 4 * (rel_bar % 2)) * beat
                    m = H.midi(deg + rel, octave)
                    sig = syn.piano(m, d * beat) if layer == "piano" else syn.lead(m, d * beat * 0.95)
                    hit(bus, t, sig, pan=-0.1 if layer == "piano" else 0.1, gain=gain)

    # fills into a section that lifts the energy
    for prev, s in zip(sections, sections[1:]):
        if s["energy"] > prev["energy"] and s["energy"] >= 2 and prev["energy"] >= 1:
            fl = M["layers"][s["energy"]]
            for i in range(4):
                t = s["start"] - beat + i * beat / 4
                if t >= 0:
                    sig = syn.tom(80 + 8 * i) if ("toms" in fl or "toms_full" in fl) else syn.clap()
                    mix.add("drums", t, sig, gain=0.4 + 0.2 * i)

    # the ending: the tonic chord rings from the last (energy 0) section to the end
    if ring is not None:
        gate = dur - ring
        ms = H.chord(0, M["sevenths"])
        struck = any(abs(h["at"] - ring) < 0.3 for h in hits)
        mix.add("pad", ring, syn.pad(ms, gate, 900, attack=0.05 if struck else 0.8, release=0.5))
        mix.add("strings", ring, syn.pad([ms[0] - 12, ms[2] - 12], gate, 1100, attack=0.6, release=0.5,
                                         detune=(-5, 5)))
        mix.add("bass", ring, syn.bass(H.root(0), gate * 0.9))
        for j, m in enumerate([ms[0] - 12] + ms):
            mix.add("keys", ring + 0.012 * j, syn.piano(m, gate), gain=0.35)

    # hits: an impact exactly on the cut, a riser into it, a cymbal; soft hits: a cymbal and a kick
    for h in hits:
        t = h["at"]
        if not h["soft"]:
            mix.add("fx", t, syn.impact())
            length = min(2 * bar, 4.0, t - 0.2)
            if length > 1.0:
                mix.add("fx", t - length, syn.riser(length))
        if section_at(t)["energy"] >= 1 or h["soft"] or t == ring:
            mix.add("fx", t, syn.crash(), pan=0.15, gain=0.7 if h["soft"] else 1.0)
        mix.add("drums", t, syn.kick(), gain=0.8 if h["soft"] else 1.0)

    # side-chain pump (driving): pads and bass dip on every kick beat
    if pump:
        env = np.ones(n)
        w = int(beat * SR)
        dip = 1 - 0.5 * np.exp(-secs(w) / 0.1)
        for t in pump:
            i = int(t * SR)
            k = min(w, n - i)
            env[i:i + k] *= dip[:k]
        mix.bus["pad"] *= env
        mix.bus["bass"] *= env

    # buses, reverb, fades
    dry, send = np.zeros((2, n)), np.zeros(n)
    for name, (g, s) in BUSES.items():
        dry += mix.bus[name] * g
        send += mix.bus[name].sum(axis=0) * g * s
    irs = impulse(M["rt60"], rng)
    out = dry + 0.35 * np.stack([fftconv(send, irs[0]), fftconv(send, irs[1])])
    fade_in = int(0.01 * SR)
    out[:, :fade_in] *= np.linspace(0, 1, fade_in)
    tail = int((3.0 if ring is None else min(2.0, max(0.5, (dur - ring) / 2))) * SR)
    out[:, -tail:] *= np.linspace(1, 0, tail) ** 1.5

    # level: about -16 LUFS, then a look-ahead peak limiter under -1.5 dBFS
    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, "music.wav")
    peak = np.max(np.abs(out)) or 1.0
    out *= CEIL / peak
    write_wav(wav, out)
    lufs, _ = loudness(wav)
    out *= 10 ** ((-16 - lufs) / 20)
    out = limit(out)
    write_wav(wav, out)
    lufs, pk = loudness(wav)

    # the report
    played = [b0 + i * beat for b0, b1, *_ in info for i in range(4) if b0 + i * beat < b1 - 1e-6]
    played = [g for g in played if 0 <= g < dur]
    hit_rep = []
    for h in hits:
        g = min(played, key=lambda x: abs(x - h["at"]))
        hit_rep.append({"at": h["at"], "beat": round(g, 3), "errMs": round((h["at"] - g) * 1000),
                        "downbeat": any(abs(x - g) < 0.002 for x in bars), "soft": h["soft"]})
    grid = played
    report = {"seed": seed, "mood": mood, "key": key, "bpm": round(bpm, 2), "beat": round(beat, 4),
              "duration": dur, "lufs": lufs, "peak": pk, "end": end if ring is not None or end == "fade" else "fade",
              "sections": sections, "hits": hit_rep,
              "bars": [round(x, 3) for x in bars if x >= 0], "beats": [round(x, 3) for x in grid]}
    json.dump(report, open(os.path.join(out_dir, "music.json"), "w", encoding="utf-8"), indent=1)
    pictures(wav, out_dir)

    print(f"{mood}, {key}, {bpm:.2f} bpm, {len(report['bars'])} bars, {dur:.2f} s, seed {seed}")
    for s in sections:
        print(f"  {s['name']:<10} energy {s['energy']}  at {s['at']:7.2f} -> bar {s['start']:7.2f}"
              f"{'  (bar count restarted on a hit)' if s.get('rephase') else ''}")
    for h in hit_rep:
        warn = "  WARNING > 60 ms off the beat" if abs(h["errMs"]) > 60 else ""
        print(f"  hit {h['at']:7.2f}  beat {h['beat']:7.2f}  {h['errMs']:+4d} ms"
              f"{'  downbeat' if h['downbeat'] else ''}{'  soft' if h['soft'] else ''}{warn}")
    print(f"  {lufs:.1f} LUFS, peak {pk:.1f} dBFS, rendered in {time.time() - t_start:.1f} s -> {wav}")


def limit(x):
    """Look-ahead peak limiter: gain per 5 ms block, attack one block early, 80 ms release."""
    blk = int(0.005 * SR)
    nb = -(-x.shape[1] // blk)
    a = np.abs(x).max(axis=0)
    a = np.pad(a, (0, nb * blk - len(a)))
    need = np.minimum(1.0, CEIL / np.maximum(a.reshape(nb, blk).max(axis=1), 1e-9))
    need = np.minimum(need, np.append(need[1:], 1.0))
    g = np.empty(nb)
    cur, step = 1.0, blk / (0.08 * SR)
    for i in range(nb):
        cur = min(need[i], cur + step * (1 - cur) + 1e-4)
        g[i] = cur
    gs = np.interp(np.arange(x.shape[1]), np.arange(nb) * blk + blk / 2, np.minimum(g, np.append(g[1:], 1)))
    return np.clip(x * gs, -CEIL, CEIL)


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes())


def pictures(wav, out_dir):
    for name, fc in (("music-wave.png", "showwavespic=s=1800x300:colors=0x5CB2FF"),
                     ("music-spectrum.png", "showspectrumpic=s=1600x512:legend=1")):
        subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", wav, "-filter_complex", fc,
                        "-frames:v", "1", os.path.join(out_dir, name)], check=True)


# --- Cuts ----------------------------------------------------------------------------------------------

def cuts(src, min_gap):
    if src.lower().endswith(".json"):
        tl = json.load(open(src, encoding="utf-8"))
        ts = [b["at"] for b in tl.get("beats", [])] + ([tl["stingAt"]] if "stingAt" in tl else [])
        dur = tl.get("end")
    else:
        r = subprocess.run([FFMPEG, "-hide_banner", "-i", src, "-an", "-vf",
                            "scale=320:-2,select='gt(scene,0.3)',showinfo", "-f", "null", "-"],
                           capture_output=True, text=True, errors="replace")
        ts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]
        dur = probe_duration(src)
    kept = []
    for t in sorted(ts):
        if t > 0 and (not kept or t - kept[-1] >= min_gap):
            kept.append(round(t, 3))
    out = os.path.splitext(src)[0] + ".cuts.json"
    json.dump({"duration": dur, "cuts": kept}, open(out, "w", encoding="utf-8"), indent=1)
    print(f"{len(kept)} cuts, duration {dur} -> {out}")
    print("  " + ", ".join(f"{t:.2f}" for t in kept))
    print("spec skeleton (keep 3-8 of them as hits: the big moments, not every cut):")
    print(json.dumps({"duration": dur, "mood": "cinematic", "sections": [{"at": 0, "energy": 1}],
                      "hits": kept[:3], "end": "ring"}))


# --- Mix -------------------------------------------------------------------------------------------------

def mix(video, music, out, under, duck, lead, at, master_on):
    audio = has_audio(video)
    lm, _ = loudness(music)
    lc = loudness(video)[0] if audio else -16.0
    if lead or not audio:  # music-led, or the only sound there is
        mg, gg, duck = -16.0 - lm, -22.0 - lc, 0.0
    else:
        mg, gg = (lc - under) - lm, 0.0
    vdur = probe_duration(video)
    ms = int(round(at * 1000))
    parts = [f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={mg:.2f}dB"
             + (f",adelay={ms}|{ms}" if ms else "") + ",apad[m]"]
    if audio:
        parts.append(f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={gg:.2f}dB" +
                     (",asplit=2[g][k]" if duck > 0 else "[g]"))
        if duck > 0:
            ratio = min(20, max(1.5, 10 ** (duck / 20)))
            parts.append(f"[m][k]sidechaincompress=threshold=0.05:ratio={ratio:.1f}:attack=60:release=900[md]")
        parts.append(f"[g][{'md' if duck > 0 else 'm'}]amix=inputs=2:normalize=0:duration=first[a]")
    else:
        parts.append(f"[m]atrim=end={vdur:.3f}[a]")
    tmp = out + ".mix.wav"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-i", music,
                    "-filter_complex", ";".join(parts), "-map", "[a]", "-t", f"{vdur:.3f}", "-c:a", "pcm_s16le", tmp],
                   check=True)
    af = "anull"
    if master_on:
        li, _ = loudness(tmp)
        af = f"volume={-14.0 - li:.2f}dB,alimiter=limit={CEIL}:attack=2:release=60:level=false,aresample=48000"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-i", tmp, "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k", "-shortest", out],
                   check=True)
    os.remove(tmp)
    lo, pk = loudness(out)
    levels = f"cut {lc:.1f} LUFS -> {gg:+.1f} dB, " if audio else "cut without sound, "
    ducked = f", ducked {duck:g} dB" if duck > 0 and audio else ""
    print(f"{levels}music {lm:.1f} LUFS -> {mg:+.1f} dB{ducked}; out {lo:.1f} LUFS, peak {pk:.1f} dBFS")
    print("wrote", out)


if __name__ == "__main__":
    out = opt("--out")
    seed = opt("--seed")
    min_gap = float(opt("--min", "0.8"))
    under = float(opt("--under", "8"))
    duck = float(opt("--duck", "4"))
    at = float(opt("--at", "0"))
    lead = flag("--lead")
    no_master = flag("--no-master")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    mode = sys.argv[1]
    if mode == "moods":
        for name, m in MOODS.items():
            print(f"{name:<10} {m['key']:<8} {m['bpm'][0]}-{m['bpm'][1]} bpm")
            for e, layers in enumerate(m["layers"]):
                print(f"    energy {e}: {', '.join(sorted(layers))}")
    elif mode == "cuts" and len(sys.argv) == 3:
        cuts(sys.argv[2], min_gap)
    elif mode == "compose" and len(sys.argv) == 3:
        spec = json.load(open(sys.argv[2], encoding="utf-8"))
        s = int(seed) if seed is not None else int(spec.get("seed", 1))
        compose(spec, out or os.path.dirname(os.path.abspath(sys.argv[2])), s)
    elif mode == "mix" and len(sys.argv) == 4:
        mix(sys.argv[2], sys.argv[3], out or os.path.splitext(sys.argv[2])[0] + "-music.mp4",
            under, duck, lead, at, not no_master)
    else:
        sys.exit(__doc__)

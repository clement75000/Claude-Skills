"""Acoustic instruments for score.py: the natural sound (piano, string section, solo strings, horn,
flute, harp, guitars, pizzicato, soft orchestral percussion) and a concert-hall reverb.

They are physical-ish models, not oscillators through a filter: a piano's partials are stretched
(inharmonicity), doubled strings beat, a hammer thumps, a soundboard and an instrument body
resonate; every bowed voice of a section has its own vibrato, drift and bow noise; the hall has
early reflections and a tail whose highs die first. numpy only, nothing sampled.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music as M  # noqa: E402
import numpy as np  # noqa: E402

SR = M.SR
filt, hz = M.filt, M.hz


def secs(n):
    return np.arange(n) / SR


def n_of(s):
    return max(1, int(round(s * SR)))


def body(x, peaks, lo=None, hi=None):
    """An instrument body or soundboard: resonant boosts (or cuts) at (Hz, dB, Q), applied in the
    frequency domain; optional gentle high-pass and low-pass."""
    n = x.shape[-1]
    N = n + 4096
    X = np.fft.rfft(x, N, axis=-1)
    f = np.fft.rfftfreq(N, 1 / SR)
    H = np.ones_like(f)
    for f0, g, q in peaks:
        H *= 1 + (10 ** (g / 20) - 1) / (1 + ((f - f0) / (f0 / q / 2)) ** 2)
    if hi:
        H /= np.sqrt(1 + (f / hi) ** 4)
    if lo:
        H /= np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 4)
    return np.fft.irfft(X * H, N, axis=-1)[..., :n]


def drift(n, rng, depth, rate=0.6):
    """Slow random pitch wander (a player is never exactly on pitch): smoothed noise, +-depth."""
    k = max(2, int(n / SR * rate * 4) + 2)
    pts = rng.standard_normal(k)
    return 1 + depth * np.interp(np.linspace(0, k - 1, n), np.arange(k), pts) / 2


def vib(n, rng, rate=5.6, depth=0.0035, onset=0.35):
    """Natural vibrato: it starts after the attack, its rate and depth wander a little."""
    t = secs(n)
    r = rate * (1 + 0.06 * np.sin(2 * np.pi * 0.3 * t + rng.random() * 6))
    ph = 2 * np.pi * np.cumsum(r) / SR + rng.random() * 6
    grow = np.clip((t - onset) / 0.5, 0, 1)
    return 1 + depth * grow * np.sin(ph) * (0.8 + 0.2 * rng.random())


def bowed_env(n, att, rel_at, rel=0.35):
    t = secs(n)
    a = 1 - np.exp(-t / max(att / 3, 1e-3))
    return a * np.where(t > rel_at, np.exp(-(t - rel_at) / rel), 1.0)


def saw_bl(f, n, phase):
    return M.saw(f, n, phase)


VIOLIN_BODY = [(290, 6, 2.0), (480, 3, 2.5), (1100, -4, 1.5), (2800, 6, 1.6), (4500, -3, 1.2)]
CELLO_BODY = [(110, 5, 2.0), (220, 4, 2.5), (600, -3, 1.5), (1500, 4, 1.6), (3200, -4, 1.0)]
GUITAR_BODY = [(100, 7, 3.0), (205, 5, 3.0), (400, 3, 2.0), (1200, -3, 1.0), (3000, 2, 1.0)]
PIANO_BOARD = [(90, 2, 1.5), (500, 1.5, 1.0), (2500, 1, 1.0)]


# --- Strings ------------------------------------------------------------------------------------------------

def section(ms, dur, vel, rng, ctx, voices=6, solo=False):
    """A bowed string section (or a soloist): per voice its own tuning, vibrato and drift, the bow
    noise, a body resonance; the attack and release of a bow, not of a synth envelope."""
    att = ctx.get("attack", 0.35 if not solo else 0.12)
    rel = 0.5 if not solo else 0.3
    n = n_of(dur + rel * 3)
    out = np.zeros((2, n))
    low = min(ms) < 55
    for m in ms:
        f0 = hz(m)
        glide = ctx.get("glide")
        for v in range(voices if not solo else 2):
            off = 0 if solo else int(rng.uniform(0, 0.05) * SR)
            k = n - off
            f = f0 * 2 ** (rng.uniform(-6, 6) / 1200 if not solo else 0)
            f = f * vib(k, rng, rng.uniform(5.0, 6.2), (0.003 if not solo else 0.005) * rng.uniform(0.7, 1.2),
                        0.25 if not solo else 0.4) * drift(k, rng, 0.0012)
            if glide and solo:
                f = f * (hz(glide) / f0) ** np.exp(-secs(k) / 0.05)
            y = saw_bl(f, k, rng.random())
            bow = filt(rng.standard_normal(k), lo=f0 * 2, hi=min(9000, f0 * 12)) * 0.05
            env = bowed_env(k, att * rng.uniform(0.8, 1.2), dur - off / SR, rel)
            pan = 0.0 if solo else rng.uniform(-0.6, 0.6) + (-0.3 if low else 0.3)
            a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
            s = (y + bow) * env
            out[0, off:] += s * np.cos(a)
            out[1, off:] += s * np.sin(a)
    shape = CELLO_BODY if low else VIOLIN_BODY
    bright = ctx.get("bright", 0.5)
    return body(out, shape, lo=60, hi=3500 + 3000 * bright * vel)


def i_strings(ms, dur, vel, rng, ctx):
    return section(ms, dur, vel, rng, ctx, voices=6)


def i_low_strings(ms, dur, vel, rng, ctx):
    return section(ms[:1] + [ms[0] + 12], dur, vel, rng, dict(ctx, attack=ctx.get("attack", 0.12), bright=0.25), voices=5)


def i_violin(ms, dur, vel, rng, ctx):
    return section(ms[:1], dur, vel, rng, ctx, solo=True)


def i_cello(ms, dur, vel, rng, ctx):
    return section(ms[:1], dur, vel, rng, dict(ctx, bright=ctx.get("bright", 0.4)), solo=True)


def i_pizz(ms, dur, vel, rng, ctx):
    y = sum(pluck(hz(m), min(dur, 0.5), rng, bright=0.45, t60=0.7, tail=0.25, pos=0.18) for m in ms)
    return body(y, CELLO_BODY if min(ms) < 55 else VIOLIN_BODY, lo=60, hi=5000)


# --- Plucked strings -----------------------------------------------------------------------------------------

def pluck(f, dur, rng, bright=0.5, t60=2.5, tail=0.3, pos=0.2):
    """Karplus-Strong with a fractional delay (in tune), a pick position and a damped release."""
    n = n_of(dur + tail)
    P = SR / f
    N = int(P - 0.5)
    frac = P - 0.5 - N  # first-order allpass-ish: blend the two taps for the fraction
    exc = rng.uniform(-1, 1, N)
    k = max(1, int(round((1 - bright) * 10)))
    if k > 1:
        exc = np.convolve(exc, np.ones(k) / k, mode="same")
    exc = exc - np.roll(exc, max(1, int(N * pos)))  # plucked at `pos` of the string
    d = 10 ** (-3 / (t60 * f))
    z = np.zeros(n + N + 2)
    z[2:N + 2] = exc
    i = N + 2
    while i < len(z):
        j = min(i + N, len(z))
        a = z[i - N:j - N]
        b = z[i - N - 1:j - N - 1]
        c = z[i - N - 2:j - N - 2]
        z[i:j] = d * ((1 - frac) * 0.5 * (a + b) + frac * 0.5 * (b + c))
        i = j
    y = z[2:n + 2]
    t = secs(n)
    return y * np.where(t > dur, np.exp(-(t - dur) * 14), 1.0)


def i_harp(ms, dur, vel, rng, ctx):
    roll = ctx.get("roll", 0.0)
    n = n_of(dur + 2.0 + roll * len(ms))
    out = np.zeros((2, n))
    for k, m in enumerate(sorted(ms)):
        y = pluck(hz(m), dur + 1.5, rng, bright=0.55 + 0.25 * vel, t60=3.5, tail=0.4, pos=0.45)
        i = int(k * roll * SR)
        p = np.clip((m - 66) / 30, -0.7, 0.7)
        a = (p + 1) * np.pi / 4
        k2 = min(len(y), n - i)
        out[0, i:i + k2] += y[:k2] * np.cos(a)
        out[1, i:i + k2] += y[:k2] * np.sin(a)
    return body(out, [(180, 3, 1.5), (900, 2, 1.0)], lo=50, hi=7000)


def guitar(ms, dur, vel, rng, ctx, nylon):
    stroke = ctx.get("stroke", "D")
    order = sorted(ms) if stroke == "D" else sorted(ms, reverse=True)
    gap = ctx.get("strum", ctx.get("roll", 0.014))
    n = n_of(dur + 0.6 + gap * len(order))
    out = np.zeros((2, n))
    for k, m in enumerate(order):
        y = pluck(hz(m), dur, rng, bright=(0.3 if nylon else 0.55) + 0.25 * vel, t60=2.8 if nylon else 3.2,
                  tail=0.5, pos=0.13 if nylon else 0.1)
        i = int(k * gap * SR * rng.uniform(0.7, 1.3))
        k2 = min(len(y), n - i)
        g = rng.uniform(0.8, 1.0)
        out[0, i:i + k2] += y[:k2] * g
        out[1, i + int(0.0007 * SR):i + k2] += y[:k2 - int(0.0007 * SR)] * g * 0.9
    return body(out, GUITAR_BODY, lo=70, hi=5500 if nylon else 8000)


def i_guitar_nylon(ms, dur, vel, rng, ctx):
    return guitar(ms, dur, vel, rng, ctx, True)


def i_guitar_steel(ms, dur, vel, rng, ctx):
    return guitar(ms, dur, vel, rng, ctx, False)


# --- Piano --------------------------------------------------------------------------------------------------------

def i_grand(ms, dur, vel, rng, ctx):
    """Grand piano: per note three detuned strings (beating), stretched partials, a two-stage decay
    (prompt sound, then aftersound), brighter when struck harder, a felt hammer thump, the damper
    after `dur`, a soundboard, the bass to the left and the treble to the right."""
    roll = ctx.get("roll", 0.0)
    tail = 1.6
    n = n_of(dur + tail + roll * len(ms))
    out = np.zeros((2, n))
    for k, m in enumerate(sorted(ms)):
        f = hz(m)
        i0 = int(k * roll * SR * rng.uniform(0.6, 1.4))
        ln = n - i0
        t = secs(ln)
        v = float(np.clip(vel * rng.uniform(0.92, 1.05), 0.05, 1))
        B = 0.00004 * 2 ** ((m - 48) / 14)
        base = 5.0 * 2 ** (-(m - 40) / 20)  # seconds: low notes ring longer
        L, R = np.zeros(ln), np.zeros(ln)
        for p in range(1, 36):
            fp = f * p * np.sqrt(1 + B * p * p)
            if fp > 15000:
                break
            amp = p ** -(1.9 - 0.9 * v) * (abs(np.sin(np.pi * p * 0.12)) + 0.08)
            if amp < 0.004:
                continue
            tau1 = base / (1 + 0.35 * (p - 1)) / 4
            tau2 = tau1 * 5
            lp = min(ln, int(tau2 * 7 * SR) + 1)
            tt = t[:lp]
            env = 0.72 * np.exp(-tt / tau1) + 0.28 * np.exp(-tt / tau2)
            c = 0.0006 * rng.uniform(0.6, 1.4)
            ph = rng.random(3) * 0.2
            sL = np.sin(2 * np.pi * fp * (1 - c) * tt + ph[0]) + np.sin(2 * np.pi * fp * tt + ph[1])
            sR = np.sin(2 * np.pi * fp * (1 + c) * tt + ph[2]) + np.sin(2 * np.pi * fp * tt + ph[1])
            L[:lp] += sL * env * amp
            R[:lp] += sR * env * amp
        att = np.minimum(1, t / 0.0015)
        damp = np.where(t > dur, np.exp(-(t - dur) * (9 if m < 88 else 2)), 1.0)
        thump = filt(rng.standard_normal(min(ln, n_of(0.05))), hi=600 + 2500 * v) * np.exp(-secs(min(ln, n_of(0.05))) / 0.006)
        L *= att * damp
        R *= att * damp
        L[:len(thump)] += thump * 0.15 * v
        R[:len(thump)] += thump * 0.15 * v
        p_ = np.clip((m - 64) / 36, -0.8, 0.8)
        a = (p_ + 1) * np.pi / 4
        out[0, i0:] += L * np.cos(a) * 1.4
        out[1, i0:] += R * np.sin(a) * 1.4
    return body(out, PIANO_BOARD, lo=30, hi=9000)


# --- Winds -------------------------------------------------------------------------------------------------------

def i_flute(ms, dur, vel, rng, ctx):
    """Flute: a nearly pure tone with a breathy edge, a soft chiff on the attack, a vibrato that is
    mostly in the breath (amplitude), and a little pitch drift."""
    n = n_of(dur + 0.3)
    t = secs(n)
    f0 = hz(ms[0])
    glide = ctx.get("glide")
    f = f0 * vib(n, rng, 5.0, 0.0025, 0.35) * drift(n, rng, 0.001)
    if glide:
        f = f * (hz(glide) / f0) ** np.exp(-t / 0.04)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph) + 0.02 * np.sin(4 * ph)
    trem = 1 + 0.08 * np.clip((t - 0.4) / 0.5, 0, 1) * np.sin(2 * np.pi * 5.0 * t)
    breath = filt(rng.standard_normal(n), lo=f0 * 0.8, hi=f0 * 6) * 0.07
    chiff = filt(rng.standard_normal(n), lo=f0 * 2, hi=f0 * 8) * np.exp(-t / 0.04) * 0.25
    env = bowed_env(n, 0.08, dur, 0.15)
    return body((y * trem + breath + chiff) * env, [(1200, 2, 1.0)], lo=200, hi=9000)


def i_horn(ms, dur, vel, rng, ctx):
    """French horn: warm harmonics rolling off fast, brighter when loud, a soft swell and a slight
    scoop into pitch, the mellow sound of a bell turned away."""
    n = n_of(dur + 0.4)
    t = secs(n)
    out = np.zeros(n)
    for m in ms:
        f0 = hz(m)
        f = f0 * (1 - 0.012 * np.exp(-t / 0.06)) * vib(n, rng, 4.8, 0.0018, 0.5) * drift(n, rng, 0.0008)
        ph = 2 * np.pi * np.cumsum(f) / SR + rng.random()
        for p in range(1, 14):
            if f0 * p > 6000:
                break
            out += np.sin(p * ph) * p ** -(2.4 - 0.9 * vel)
    env = bowed_env(n, 0.12, dur, 0.25)
    return body(out * env, [(400, 4, 1.2), (1100, 2, 1.5)], lo=60, hi=1600 + 1800 * vel)


# --- Soft orchestral percussion and the hall --------------------------------------------------------------------

def timpani(rng, f, length=2.2, vel=1.0):
    n = n_of(length)
    t = secs(n)
    y = np.zeros(n)
    for r, a, d in ((1.0, 1.0, 1.1), (1.504, 0.55, 0.8), (1.742, 0.35, 0.6), (2.0, 0.2, 0.4), (2.245, 0.12, 0.3)):
        y += a * np.sin(2 * np.pi * f * r * t * (1 + 0.01 * np.exp(-t / 0.05))) * np.exp(-t / d)
    y += filt(rng.standard_normal(n), hi=400 + 600 * vel) * np.exp(-t / 0.02) * 0.4
    return y * np.minimum(1, t / 0.003)


def timp_roll(rng, f, length, crescendo=True):
    n = n_of(length + 1.5)
    y = np.zeros(n)
    tp, k = 0.0, 0
    while tp < length:
        x = tp / max(length, 1e-3)
        v = (0.15 + 0.85 * x ** 1.5) if crescendo else 0.7
        s = timpani(rng, f, 1.5, v) * v
        i = int(tp * SR)
        k2 = min(len(s), n - i)
        y[i:i + k2] += s[:k2] * (1 if k % 2 else 0.85)
        tp += rng.uniform(0.055, 0.07)
        k += 1
    return y * 0.5


def cymbal_roll(rng, length):
    """A suspended cymbal rolled with soft mallets, swelling into the hit."""
    n = n_of(length)
    t = secs(n)
    x = t / length
    y = sum(np.sin(2 * np.pi * f * t + rng.random() * 6) for f in rng.uniform(3000, 9000, 40)) / 40
    y = y * 0.5 + filt(rng.standard_normal(n), lo=2000, hi=7000, order=3) * 0.5
    y *= (0.02 + 0.98 * x ** 2.5) * (1 + 0.25 * np.sin(2 * np.pi * 14 * t))
    return body(y, [(3500, 3, 1.0)], lo=1200, hi=7000) * 0.4


def soft_cymbal(rng, length=3.0):
    n = n_of(length)
    t = secs(n)
    y = filt(rng.standard_normal(n), lo=2000, hi=7000, order=4)
    return y * np.minimum(1, t / 0.03) * np.exp(-t / 0.8) * 0.4


def hall_ir(rt60, rng, predelay=0.022, damp=0.45):
    """A concert hall: sparse early reflections, then a diffuse tail that builds up over 30 ms and
    decays faster in the highs (damp = the highs' decay time / rt60) than in the lows."""
    n = n_of(rt60 * 1.3 + predelay)
    t = secs(n)
    out = []
    for ch in range(2):
        nz = rng.standard_normal(n)
        lo = filt(nz, hi=400)
        mid = filt(nz, lo=400, hi=2500)
        hi = filt(nz, lo=2500, hi=8000)
        tail = (lo * np.exp(-6.9 * t / (rt60 * 1.2)) + mid * np.exp(-6.9 * t / rt60)
                + 0.6 * hi * np.exp(-6.9 * t / (rt60 * damp)))
        tail *= 1 - np.exp(-t / 0.03)
        pd = n_of(predelay)
        h = np.zeros(n)
        h[pd:] = tail[:n - pd]
        h /= np.sqrt(np.sum(h * h))
        er = np.zeros(n)
        for _ in range(10):
            d = n_of(rng.uniform(0.004, predelay + 0.045))
            if d < n:
                er[d] += rng.uniform(0.05, 0.12) * rng.choice([-1, 1])
        h += filt(er, hi=5000)
        out.append(h / np.sqrt(np.sum(h * h)))
    return out


INSTRUMENTS = {
    "grand": i_grand, "strings": i_strings, "low-strings": i_low_strings, "violin": i_violin, "cello": i_cello,
    "pizz": i_pizz, "harp": i_harp, "guitar-nylon": i_guitar_nylon, "guitar-steel": i_guitar_steel,
    "flute": i_flute, "horn": i_horn,
}

"""The sound sources of score.py: melodic instruments, drum kits, hit and texture sounds, effects.

Everything is synthesised from oscillators, noise, plucked-string and modal models (numpy only):
nothing is sampled. Each function returns a mono (n,) or stereo (2, n) float array at SR.

    play(name, midi, dur, vel, rng, ...)   a note (or a chord, `midi` a list) on a melodic instrument
    drum(voice, kit, rng, ...)             a drum hit from a kit
    INSTRUMENTS, KITS                      what exists (score.py styles lists them)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # music.py, beside this file
import acoustic as A  # noqa: E402
import music as M  # noqa: E402
import numpy as np  # noqa: E402

SR = M.SR
saw, sine, filt, hz, adsr = M.saw, M.sine, M.filt, M.hz, M.adsr


def secs(n):
    return np.arange(n) / SR


def n_of(s):
    return max(1, int(round(s * SR)))


# --- Oscillators and helpers -------------------------------------------------------------------------

def pulse(freq, n, phase=0.0, pw=0.5):
    """Band-limited pulse (two polyBLEP saws), DC removed."""
    y = saw(freq, n, phase) - saw(freq, n, (phase + pw) % 1.0)
    return y - y.mean()


def tri(freq, n, phase=0.0):
    p = M.phase_of(freq, n, phase)[0]
    return 2 * np.abs(2 * p - 1) - 1


def sat(x, drive=2.0):
    return np.tanh(x * drive) / np.tanh(drive)


def crush(x, bits=8, down=1):
    if down > 1:
        x = np.repeat(x[..., ::down], down, axis=-1)[..., :x.shape[-1]]
    q = 2 ** (bits - 1)
    return np.round(x * q) / q


def pan2(x, p):
    if x.ndim == 2:
        return x
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)]) * np.sqrt(2)


def norm(x, peak):
    m = np.max(np.abs(x)) if x.size else 0
    return x * (peak / m) if m > 1e-9 else x


def sweep(x, c0, c1, q=0.9, curve=1.0):
    """A low-pass whose cutoff glides from c0 to c1 Hz over the signal, with resonance q (0.7 = none,
    4+ = squelchy), in short overlapping FFT frames (numpy only, no per-sample loop)."""
    n = len(x)
    N, hop = 1024, 256
    xp = np.concatenate([np.zeros(N), x, np.zeros(2 * N)])
    nf = (len(xp) - N) // hop + 1
    frames = np.lib.stride_tricks.sliding_window_view(xp, N)[::hop][:nf]
    win = np.hanning(N + 1)[:-1]
    F = np.fft.rfft(frames * win, axis=1)
    f = np.fft.rfftfreq(N, 1 / SR)
    pos = np.clip((np.arange(nf) * hop + N / 2 - N) / max(n, 1), 0, 1) ** curve
    c = (c0 * (c1 / c0) ** pos)[:, None]
    r = f[None, :] / c
    H = 1 / np.sqrt((1 - r * r) ** 2 + (r / q) ** 2)
    Y = np.fft.irfft(F * H, N, axis=1)
    out = np.zeros((nf + 3, hop))
    for k in range(4):
        out[k:k + nf] += Y[:, k * hop:(k + 1) * hop]
    return out.reshape(-1)[N:N + n] / 2.0


def ks(f, dur, rng, bright=0.6, t60=2.0, tail=0.25, pick=0.0):
    """Karplus-Strong plucked string: a noise burst in a delay line one period long, averaged each
    pass. bright 0..1 colours the pick; t60 the ring; after `dur` the string is damped."""
    n = n_of(dur + tail)
    P = SR / f
    N = max(2, int(P - 0.5))
    exc = rng.uniform(-1, 1, N)
    k = max(1, int(round((1 - bright) * 8)))
    if k > 1:
        exc = np.convolve(exc, np.ones(k) / k, mode="same")
    if pick:
        exc = exc - pick * np.roll(exc, int(N * 0.2))
    d = 10 ** (-3 / (t60 * f))
    z = np.zeros(n + N + 1)
    z[1:N + 1] = exc
    i = N + 1
    while i < len(z):
        j = min(i + N, len(z))
        z[i:j] = d * 0.5 * (z[i - N:j - N] + z[i - N - 1:j - N - 1])
        i = j
    y = z[1:n + 1]
    t = secs(n)
    y *= np.where(t > dur, np.exp(-(t - dur) * 18), 1.0)
    return filt(y, lo=f * 0.6)


def modal(f, dur, ratios, decays, amps, tail=0.6, strike=0.002):
    n = n_of(dur + tail)
    t = secs(n)
    y = np.zeros(n)
    for r, d, a in zip(ratios, decays, amps):
        if f * r < 16000:
            y += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / d)
    y *= np.minimum(1, t / strike)
    y *= np.where(t > dur + tail * 0.5, np.exp(-(t - dur - tail * 0.5) * 10), 1.0)
    return y


def vibrato(n, rate=5.2, depth=0.004, delay=0.25):
    t = secs(n)
    return 1 + depth * np.sin(2 * np.pi * rate * t) * np.clip((t - delay) / 0.3, 0, 1)


# --- Melodic instruments: f(m, dur, vel, rng, ctx) -> mono or stereo -----------------------------------

def i_supersaw(ms, dur, vel, rng, ctx):
    env = adsr(dur, 0.25, 0.6, 0.9, 1.6)
    n = len(env)
    L, R = np.zeros(n), np.zeros(n)
    for m in ms:
        for v in range(5):
            c = (v - 2) * 9 + rng.uniform(-3, 3)
            y = saw(hz(m) * 2 ** (c / 1200), n, rng.random())
            a = ((v - 2) / 2.2 + 1) * np.pi / 4
            L += y * np.cos(a)
            R += y * np.sin(a)
    cut = 1200 + 3500 * ctx.get("bright", 0.5)
    return np.stack([filt(L, lo=160, hi=cut), filt(R, lo=160, hi=cut)]) * env


def i_analog(ms, dur, vel, rng, ctx):
    """Two detuned pulse waves per note, slow PWM, warm low-pass: the 80s poly pad."""
    env = adsr(dur, 0.4, 0.8, 0.85, 1.4)
    n = len(env)
    t = secs(n)
    out = np.zeros((2, n))
    for m in ms:
        for ch, c in ((0, -6), (1, 6)):
            pw = 0.5 + 0.18 * np.sin(2 * np.pi * (0.3 + 0.2 * rng.random()) * t + rng.random() * 6)
            p1 = M.phase_of(hz(m) * 2 ** (c / 1200), n, rng.random())[0]
            out[ch] += np.where(p1 < pw, 1.0, -1.0) - (2 * pw - 1)
    cut = 900 + 2200 * ctx.get("bright", 0.5)
    return np.stack([filt(out[0], hi=cut, order=3), filt(out[1], hi=cut, order=3)]) * env


def i_warm(ms, dur, vel, rng, ctx):
    """Soft sine/triangle pad, slow swell: for ambient and lo-fi beds."""
    env = adsr(dur, 1.2, 1.0, 0.9, 2.2)
    n = len(env)
    t = secs(n)
    out = np.zeros((2, n))
    for m in ms:
        for ch in (0, 1):
            f = hz(m) * 2 ** (rng.uniform(-5, 5) / 1200)
            out[ch] += tri(f, n, rng.random()) * 0.7 + sine(f * 2, n) * 0.15
    trem = 0.85 + 0.15 * np.sin(2 * np.pi * 0.18 * t + rng.random() * 6)
    return np.stack([filt(out[0], hi=2400), filt(out[1], hi=2400)]) * env * trem


def i_strings(ms, dur, vel, rng, ctx):
    """String section: several detuned saws per note with independent vibrato, bowed attack."""
    att = ctx.get("attack", 0.35)
    env = adsr(dur, att, 0.5, 0.9, 0.9)
    n = len(env)
    out = np.zeros((2, n))
    for m in ms:
        for k in range(3):
            f = hz(m) * 2 ** (rng.uniform(-7, 7) / 1200) * vibrato(n, 4.8 + rng.random(), 0.003, 0.15)
            y = saw(f, n, rng.random())
            out[k % 2] += y
            out[(k + 1) % 2] += 0.4 * y
    cut = 2200 + 2500 * ctx.get("bright", 0.5)
    return np.stack([filt(out[0], lo=120, hi=cut), filt(out[1], lo=120, hi=cut)]) * env


def i_choir(ms, dur, vel, rng, ctx):
    """'Aah' voices: saws through three vowel formants, slow attack, chorus of four per note."""
    env = adsr(dur, 0.6, 0.6, 0.9, 1.4)
    n = len(env)
    src = np.zeros((2, n))
    for m in ms:
        for k in range(4):
            f = hz(m) * 2 ** (rng.uniform(-10, 10) / 1200) * vibrato(n, 4.5 + rng.random(), 0.005, 0.3)
            src[k % 2] += saw(f, n, rng.random())
    out = []
    for ch in (0, 1):
        x = src[ch] + 0.05 * rng.standard_normal(n)
        y = (filt(x, lo=650, hi=950) + 0.6 * filt(x, lo=1000, hi=1300) + 0.25 * filt(x, lo=2500, hi=3000))
        out.append(y)
    return np.stack(out) * env


def i_organ(ms, dur, vel, rng, ctx):
    """Drawbar organ (16', 8', 4', 2 2/3', 2') with a rotary-speaker wobble."""
    env = adsr(dur, 0.01, 0.1, 1.0, 0.08)
    n = len(env)
    t = secs(n)
    y = np.zeros(n)
    for m in ms:
        f = hz(m)
        for r, a in ((0.5, 0.6), (1, 1.0), (2, 0.6), (3, 0.35), (4, 0.3)):
            if f * r < 12000:
                y += a * sine(f * r, n, rng.random())
    rot = 2 * np.pi * 6.2 * t
    return np.stack([y * (0.8 + 0.2 * np.sin(rot)), y * (0.8 + 0.2 * np.cos(rot))]) * env


def i_drone(ms, dur, vel, rng, ctx):
    r = min(ms)
    return i_analog([r - 12, r - 5, r], dur, vel, rng, dict(ctx, bright=0.15))


def i_brass_pad(ms, dur, vel, rng, ctx):
    env = adsr(dur, 0.18, 0.4, 0.85, 0.5)
    n = len(env)
    out = np.zeros((2, n))
    for m in ms:
        for k in range(2):
            f = hz(m) * 2 ** (rng.uniform(-6, 6) / 1200) * vibrato(n, 5, 0.002, 0.3)
            out[k] += saw(f, n, rng.random())
    c0, c1 = 400, 900 + 2200 * ctx.get("bright", 0.5)
    return np.stack([sweep(out[0], c0, c1, 1.1, 0.3), sweep(out[1], c0, c1, 1.1, 0.3)]) * env


def i_epiano(ms, dur, vel, rng, ctx):
    """FM electric piano: a 1:1 modulator whose index decays, plus a bright tine at 14:1."""
    n = n_of(dur + 0.8)
    t = secs(n)
    y = np.zeros(n)
    for m in ms:
        f = hz(m)
        idx = (1.2 + 1.4 * vel) * np.exp(-t / 0.5) + 0.15
        y += np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t)) * np.exp(-t / (1.6 - 0.002 * m))
        y += 0.12 * vel * np.sin(2 * np.pi * f * 14 * t) * np.exp(-t / 0.03)
    y *= np.minimum(1, t / 0.003) * np.where(t > dur, np.exp(-(t - dur) * 8), 1.0)
    trem = 2 * np.pi * 4.5 * t
    return np.stack([y * (0.85 + 0.15 * np.sin(trem)), y * (0.85 - 0.15 * np.sin(trem))])


def i_piano(ms, dur, vel, rng, ctx):
    y = sum(M.Synth(rng).piano(m, dur) for m in ms)
    return y


def i_bell(ms, dur, vel, rng, ctx):
    """FM bell (3.5:1), long inharmonic ring."""
    n = n_of(dur + 1.5)
    t = secs(n)
    y = np.zeros(n)
    for m in ms:
        f = hz(m)
        idx = 2.5 * np.exp(-t / 0.4)
        y += np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t / 1.4)
    return y * np.minimum(1, t / 0.001)


def i_musicbox(ms, dur, vel, rng, ctx):
    return sum(modal(hz(m), dur, (1, 3.0, 5.98, 9.1), (1.2, 0.5, 0.2, 0.1), (1, 0.4, 0.2, 0.1), 0.8) for m in ms)


def i_marimba(ms, dur, vel, rng, ctx):
    return sum(modal(hz(m), min(dur, 0.6), (1, 3.93, 9.2), (0.45, 0.12, 0.04), (1, 0.35, 0.12), 0.3) for m in ms)


def i_kalimba(ms, dur, vel, rng, ctx):
    return sum(modal(hz(m), dur, (1, 5.9, 12.1), (0.9, 0.08, 0.03), (1, 0.3, 0.1), 0.5, 0.001) for m in ms)


def i_vibes(ms, dur, vel, rng, ctx):
    y = sum(modal(hz(m), dur, (1, 4.0, 10.0), (1.6, 0.4, 0.1), (1, 0.25, 0.08), 1.0) for m in ms)
    t = secs(len(y))
    return y * (0.75 + 0.25 * np.sin(2 * np.pi * 5.5 * t))


def i_pluck(ms, dur, vel, rng, ctx):
    """Harp-like plucked string."""
    return sum(ks(hz(m), dur, rng, bright=0.55, t60=1.6) for m in ms)


def i_guitar(ms, dur, vel, rng, ctx):
    """Clean steel-string guitar; a chord is strummed (stroke 'D' low to high, 'U' high to low)."""
    order = sorted(ms) if ctx.get("stroke", "D") == "D" else sorted(ms, reverse=True)
    gap = ctx.get("strum", 0.012)
    n = n_of(dur + 0.4 + gap * len(order))
    y = np.zeros(n)
    for k, m in enumerate(order):
        s = ks(hz(m), dur, rng, bright=0.5 + 0.3 * vel, t60=2.2, pick=0.5)
        i = int(k * gap * SR)
        y[i:i + len(s)] += s[:n - i] * (0.8 + 0.2 * rng.random())
    return filt(y, lo=90, hi=6500)


def i_guitar_mute(ms, dur, vel, rng, ctx):
    """Palm-muted / funk scratch guitar: short, bright, percussive."""
    y = sum(ks(hz(m), min(dur, 0.12), rng, bright=0.8, t60=0.25, tail=0.05) for m in ms)
    return filt(y, lo=300, hi=5000)


def i_guitar_dist(ms, dur, vel, rng, ctx):
    """Overdriven guitar: power chords through a hard clipper and a cabinet-like low-pass."""
    n = n_of(dur + 0.3)
    y = np.zeros(n)
    for k, m in enumerate(sorted(ms)):
        s = ks(hz(m), dur, rng, bright=0.7, t60=4.0, pick=0.4)
        i = int(k * 0.004 * SR)
        y[i:i + len(s)] += s[:n - i]
    y = sat(filt(y, lo=110) * 6, 3.0)
    y = filt(y, lo=80, hi=4200, order=3)
    return np.stack([y, np.roll(y, int(0.011 * SR))])


def i_square_pluck(ms, dur, vel, rng, ctx):
    n = n_of(dur + 0.2)
    t = secs(n)
    y = sum(pulse(hz(m), n, rng.random(), 0.3) for m in ms)
    c0 = 600 + 4000 * ctx.get("bright", 0.5)
    return sweep(y, c0, 400, 1.6, 0.4) * np.exp(-t / max(0.08, dur * 0.6)) * np.minimum(1, t / 0.002)


def i_stab(ms, dur, vel, rng, ctx):
    n = n_of(min(dur, 0.35) + 0.15)
    t = secs(n)
    y = sum(saw(hz(m), n, rng.random()) + saw(hz(m) * 1.006, n, rng.random()) for m in ms)
    return sweep(y, 3200, 500, 1.4, 0.5) * np.exp(-t / 0.12) * np.minimum(1, t / 0.002)


def i_organ_stab(ms, dur, vel, rng, ctx):
    return i_organ(ms, min(dur, 0.25), vel, rng, ctx)


def i_brass(ms, dur, vel, rng, ctx):
    """Brass section stab or swell: saws, a filter that opens on the attack, a scoop into pitch."""
    env = adsr(dur, 0.04, 0.2, 0.75, 0.15)
    n = len(env)
    t = secs(n)
    out = np.zeros(n)
    for m in ms:
        f = hz(m) * (1 - 0.02 * np.exp(-t / 0.04))
        out += saw(f, n, rng.random()) + saw(f * 1.004, n, rng.random())
    return sweep(out, 500, 2600 + 1600 * vel, 1.2, 0.15) * env


def i_saw_lead(ms, dur, vel, rng, ctx):
    env = adsr(dur, 0.02, 0.2, 0.8, 0.25)
    n = len(env)
    f = hz(ms[0]) * vibrato(n, 5.5, 0.005, 0.2)
    y = saw(f, n, rng.random()) + saw(f * 1.007, n, rng.random()) + 0.5 * pulse(f / 2, n, 0, 0.5)
    y = filt(y, hi=2000 + 3000 * ctx.get("bright", 0.5))
    return np.stack([y, np.roll(y, int(0.013 * SR))]) * env


def i_square(ms, dur, vel, rng, ctx):
    """Chiptune square lead: no filter, a short arpeggiated vibrato."""
    env = adsr(dur, 0.002, 0.05, 0.85, 0.02)
    n = len(env)
    f = hz(ms[0]) * vibrato(n, 6.5, 0.008, 0.18)
    return pulse(f, n, 0.0, 0.25) * env


def i_flute(ms, dur, vel, rng, ctx):
    env = adsr(dur, 0.07, 0.2, 0.85, 0.18)
    n = len(env)
    f = hz(ms[0]) * vibrato(n, 5.0, 0.006, 0.3)
    y = sine(f, n) + 0.12 * sine(2 * f, n) + 0.04 * sine(3 * f, n)
    breath = filt(rng.standard_normal(n), lo=hz(ms[0]) * 1.5, hi=hz(ms[0]) * 4) * (0.08 + 0.2 * np.exp(-secs(n) / 0.08))
    return (y + breath) * env


def i_vocal_chop(ms, dur, vel, rng, ctx):
    g = min(dur, 0.45)
    ve = adsr(g, 0.01, 0.1, 0.8, 0.12)
    n = len(ve)
    t = secs(n)
    f = hz(ms[0]) * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * t))
    src = saw(f, n, rng.random())
    y = filt(src, lo=600, hi=1000) + 0.6 * filt(src, lo=1000, hi=1400) + 0.3 * filt(src, lo=2500, hi=3200)
    return y * ve


def i_drive_lead(ms, dur, vel, rng, ctx):
    """Singing overdriven lead (rock solo): saw + sub through a clipper, wide vibrato."""
    env = adsr(dur, 0.01, 0.3, 0.85, 0.2)
    n = len(env)
    f = hz(ms[0]) * vibrato(n, 5.8, 0.012, 0.35)
    y = sat(saw(f, n) * 0.7 + 0.5 * sine(f, n), 4.0)
    y = filt(y, lo=150, hi=3800, order=3)
    return np.stack([y, np.roll(y, int(0.009 * SR))]) * env


def i_horn(ms, dur, vel, rng, ctx):
    return i_brass(ms[:1], dur, vel, rng, ctx)


# bass

def i_sub(ms, dur, vel, rng, ctx):
    env = adsr(dur, 0.008, 0.3, 0.9, 0.1)
    n = len(env)
    f = hz(ms[0])
    return (sine(f, n) + 0.12 * sine(2 * f, n)) * env


def i_808(ms, dur, vel, rng, ctx):
    """808 bass: a long sine boom that glides from the previous note, saturated for presence."""
    n = n_of(dur + 0.15)
    t = secs(n)
    f1 = hz(ms[0])
    f0 = hz(ctx["glide"]) if ctx.get("glide") else f1
    f = f1 + (f0 - f1) * np.exp(-t / 0.06)
    f *= 1 + 0.6 * np.exp(-t / 0.012)  # the click of the attack
    y = sine(f, n) * np.exp(-t / max(0.4, dur * 0.9))
    y *= np.where(t > dur, np.exp(-(t - dur) * 25), 1.0)
    return sat(y * np.minimum(1, t / 0.003), 1.8)


def i_reese(ms, dur, vel, rng, ctx):
    env = adsr(dur, 0.02, 0.5, 0.9, 0.2)
    n = len(env)
    f = hz(ms[0])
    y = saw(f * 2 ** (-14 / 1200), n, rng.random()) + saw(f * 2 ** (14 / 1200), n, rng.random())
    y = sweep(y, 350, 900, 1.3, 1.0) + 0.8 * sine(f, n)
    return y * env


def i_acid(ms, dur, vel, rng, ctx):
    """303-style: a saw through a resonant low-pass that snaps shut; accent opens it wider."""
    n = n_of(dur + 0.05)
    t = secs(n)
    y = saw(hz(ms[0]), n, rng.random())
    top = 500 + 2500 * ctx.get("bright", 0.5) * (1.4 if vel > 0.85 else 1.0)
    y = sweep(y, top, 220, 5.5, 0.35)
    return sat(y * np.exp(-t / max(0.12, dur)) * np.minimum(1, t / 0.002), 1.6)


def i_synthbass(ms, dur, vel, rng, ctx):
    n = n_of(dur + 0.05)
    t = secs(n)
    f = hz(ms[0])
    y = pulse(f, n, 0, 0.5) + 0.6 * sine(f, n)
    return sweep(y, 1500 * (0.6 + ctx.get("bright", 0.5)), 300, 1.2, 0.4) * np.exp(-t / max(0.15, dur * 1.2)) * np.minimum(1, t / 0.003)


def i_upright(ms, dur, vel, rng, ctx):
    f = hz(ms[0])
    y = ks(f, dur, rng, bright=0.25, t60=1.2, tail=0.1)
    n = len(y)
    y = filt(y, hi=1400) + 0.6 * sine(f, n) * np.exp(-secs(n) / 0.6)
    return y


def i_finger(ms, dur, vel, rng, ctx):
    f = hz(ms[0])
    y = ks(f, dur, rng, bright=0.45, t60=2.5, tail=0.08)
    n = len(y)
    return filt(y, hi=2200) + 0.5 * sine(f, n) * np.exp(-secs(n) / 1.0) * np.where(secs(n) > dur, np.exp(-(secs(n) - dur) * 20), 1)


def i_slap(ms, dur, vel, rng, ctx):
    f = hz(ms[0])
    y = ks(f, dur, rng, bright=0.9, t60=1.0, tail=0.06, pick=0.6)
    n = len(y)
    return filt(y, hi=5000) + 0.5 * sine(f, n) * np.exp(-secs(n) / 0.4)


def i_chip_tri(ms, dur, vel, rng, ctx):
    env = adsr(dur, 0.002, 0.05, 1.0, 0.01)
    n = len(env)
    return crush(tri(hz(ms[0]), n), 4) * env


def i_low_strings(ms, dur, vel, rng, ctx):
    return i_strings(ms[:1] + [ms[0] + 12], dur, vel, rng, dict(ctx, attack=0.05, bright=0.3))


INSTRUMENTS = {
    # pads and sustained chords
    "supersaw": i_supersaw, "analog": i_analog, "warm": i_warm, "strings": i_strings, "choir": i_choir,
    "organ": i_organ, "drone": i_drone, "brass-pad": i_brass_pad,
    # struck and plucked
    "epiano": i_epiano, "piano": i_piano, "bell": i_bell, "musicbox": i_musicbox, "marimba": i_marimba,
    "kalimba": i_kalimba, "vibes": i_vibes, "pluck": i_pluck, "guitar": i_guitar, "guitar-mute": i_guitar_mute,
    "guitar-dist": i_guitar_dist, "square-pluck": i_square_pluck, "stab": i_stab, "organ-stab": i_organ_stab,
    "brass": i_brass,
    # leads
    "saw-lead": i_saw_lead, "square": i_square, "flute": i_flute, "vocal-chop": i_vocal_chop,
    "drive-lead": i_drive_lead, "horn": i_horn,
    # bass
    "sub": i_sub, "808": i_808, "reese": i_reese, "acid": i_acid, "synthbass": i_synthbass, "upright": i_upright,
    "finger": i_finger, "slap": i_slap, "chip-tri": i_chip_tri, "low-strings": i_low_strings,
}


# The acoustic models replace the synth piano, strings, flute, horn and guitar under the same names;
# the synth versions stay reachable as synth-*.
INSTRUMENTS.update({"synth-strings": i_strings, "synth-flute": i_flute, "synth-piano": i_piano,
                    "synth-guitar": i_guitar, "synth-horn": i_horn})
INSTRUMENTS.update(A.INSTRUMENTS)
INSTRUMENTS.update({"piano": A.i_grand, "guitar": A.i_guitar_steel})
NATURAL = set(A.INSTRUMENTS) | {"piano", "guitar", "choir", "organ", "marimba", "kalimba", "vibes", "musicbox",
                                "upright", "finger", "epiano"}


def play(name, ms, dur, vel, rng, peak=0.8, **ctx):
    """A note or chord (`ms` a MIDI note or a list) on an instrument, scaled to `peak` * vel."""
    if name not in INSTRUMENTS:
        sys.exit(f"instrument {name!r}? one of {', '.join(INSTRUMENTS)}")
    ms = [ms] if np.isscalar(ms) else list(ms)
    y = INSTRUMENTS[name](ms, max(dur, 0.03), vel, rng, ctx)
    return norm(y, peak * vel)


# --- Drums: one-shots per kit ---------------------------------------------------------------------------

def _kick(rng, f0, f1, tau_f, decay, click=0.25, length=0.6, drive=1.0):
    n = n_of(length)
    t = secs(n)
    y = sine(f1 + (f0 - f1) * np.exp(-t / tau_f), n) * np.exp(-t / decay)
    y += filt(rng.standard_normal(n), lo=2500) * np.exp(-t / 0.003) * click
    return sat(y, drive) if drive > 1 else y


def _snare(rng, tone, tdec, ndec, lo=1200, hi=9000, mix=0.7):
    n = n_of(0.5)
    t = secs(n)
    y = (sine(tone * (1 + 0.25 * np.exp(-t / 0.01)), n) * np.exp(-t / tdec) * (1 - mix)
         + filt(rng.standard_normal(n), lo=lo, hi=hi) * np.exp(-t / ndec) * mix)
    return y * np.minimum(1, t / 0.0008)


def _metal(rng, length, decay, lo=7000):
    n = n_of(length)
    t = secs(n)
    y = sum(pulse(f, n, rng.random()) for f in (205.3, 304.4, 369.6, 522.7, 540.0, 800.0))
    y = filt(y * 0.5 + 0.15 * rng.standard_normal(n), lo=lo, hi=11000, order=4)
    return y * np.exp(-t / decay)


def _clap(rng):
    return M.Synth(rng).clap()


def _membrane(f, decay, bend=0.4, slap=0.2, rng=None, length=0.8):
    n = n_of(length)
    t = secs(n)
    y = sine(f * (1 + bend * np.exp(-t / 0.02)), n) * np.exp(-t / decay)
    if rng is not None and slap:
        y += filt(rng.standard_normal(n), lo=1500, hi=6000) * np.exp(-t / 0.01) * slap
    return y


def _gated(x, rng, rt=1.6, gate=0.28):
    """The 80s gated snare: a big room cut off sharply after `gate` seconds."""
    n = n_of(gate + 0.06)
    x = np.pad(x, (0, max(0, n - len(x))))[:n]
    wet = M.fftconv(x, M.impulse(rt, rng)[0])[:n]
    t = secs(n)
    return (x + 2.5 * wet) * np.where(t < gate, 1, np.exp(-(t - gate) / 0.01))


def _brush(rng):
    n = n_of(0.28)
    env = np.concatenate([np.linspace(0, 1, n_of(0.025)), np.exp(-secs(n - n_of(0.025)) / 0.07)])
    return filt(rng.standard_normal(n), lo=2000, hi=8000) * env * 0.5


def drum(voice, kit, rng, root=None):
    """One hit. voice: kick snare clap hat ohat ride crash rim shaker tom-lo tom-hi conga-lo conga-hi
    bongo bell clave taiko timp tamb stomp. kit: 808 909 deep rumble acoustic brush lofi gated chip
    orch hand tick disco breaks."""
    k = kit
    if voice == "kick":
        y = {"808": lambda: _kick(rng, 160, 46, 0.035, 0.55, 0.1, 1.0, 1.5),
             "909": lambda: _kick(rng, 220, 52, 0.018, 0.28, 0.35, 0.5, 1.3),
             "deep": lambda: _kick(rng, 150, 44, 0.03, 0.38, 0.15, 0.6),
             "rumble": lambda: _kick(rng, 200, 48, 0.02, 0.3, 0.3, 0.5, 2.0),
             "chip": lambda: crush(_kick(rng, 300, 60, 0.02, 0.12, 0.0, 0.2), 5, 4),
             "orch": lambda: _membrane(60, 0.6, 0.5, 0.3, rng, 1.2),
             "soft": lambda: filt(_membrane(52, 0.5, 0.3, 0.1, rng, 1.0), hi=900),
             "lofi": lambda: filt(_kick(rng, 140, 52, 0.02, 0.22, 0.3, 0.4), hi=2500),
             "brush": lambda: _kick(rng, 120, 55, 0.02, 0.18, 0.05, 0.35) * 0.6,
             }.get(k, lambda: _kick(rng, 130, 56, 0.016, 0.22, 0.4, 0.45))()
        if k == "rumble":
            ir = M.impulse(1.2, rng)[0]
            y = y + filt(M.fftconv(np.pad(y, (0, n_of(0.6))), ir)[:len(y) + n_of(0.6)], hi=220)[:len(y)] * 1.2
    elif voice == "snare":
        y = {"808": lambda: _snare(rng, 185, 0.08, 0.14, 1500, 8000, 0.6),
             "909": lambda: _snare(rng, 200, 0.06, 0.18, 1800, 11000, 0.75),
             "brush": lambda: _brush(rng),
             "lofi": lambda: crush(filt(_snare(rng, 190, 0.07, 0.16, 1200, 7000, 0.7), hi=4500), 10, 2),
             "gated": lambda: _gated(_snare(rng, 190, 0.08, 0.15, 1000, 9000, 0.7), rng),
             "chip": lambda: crush(filt(rng.standard_normal(n_of(0.15)), lo=1500) * np.exp(-secs(n_of(0.15)) / 0.05), 4, 6),
             "orch": lambda: _snare(rng, 240, 0.05, 0.12, 2500, 10000, 0.85),
             }.get(k, lambda: _snare(rng, 195, 0.09, 0.17, 1200, 9500, 0.65))()
    elif voice == "clap":
        y = _clap(rng)
    elif voice == "hat":
        y = {"chip": lambda: crush(filt(rng.standard_normal(n_of(0.05)), lo=8000) * np.exp(-secs(n_of(0.05)) / 0.015), 4, 3),
             "808": lambda: _metal(rng, 0.12, 0.035),
             "lofi": lambda: filt(_metal(rng, 0.1, 0.03), hi=7000),
             "brush": lambda: filt(rng.standard_normal(n_of(0.08)), lo=5000, hi=10000) * np.exp(-secs(n_of(0.08)) / 0.02) * 0.6,
             }.get(k, lambda: _metal(rng, 0.12, 0.04) * 0.5 + filt(rng.standard_normal(n_of(0.12)), lo=7000) * np.exp(-secs(n_of(0.12)) / 0.03) * 0.5)()
    elif voice == "ohat":
        y = _metal(rng, 0.5, 0.18)
        if k == "chip":
            y = crush(filt(rng.standard_normal(n_of(0.25)), lo=7000) * np.exp(-secs(n_of(0.25)) / 0.1), 4, 3)
    elif voice == "ride":
        n = n_of(1.6)
        y = _metal(rng, 1.6, 0.9, 5000) * 0.6 + sine(3200, n) * np.exp(-secs(n) / 0.4) * 0.08
    elif voice == "crash":
        y = M.Synth(rng).crash()
    elif voice == "rim":
        n = n_of(0.08)
        y = filt(sine(1700, n) + 0.5 * rng.standard_normal(n), lo=900, hi=4000) * np.exp(-secs(n) / 0.012)
    elif voice == "shaker":
        n = n_of(0.12)
        t = secs(n)
        y = filt(rng.standard_normal(n), lo=4500, hi=11000) * np.minimum(1, t / 0.012) * np.exp(-t / 0.035)
    elif voice == "tamb":
        y = _metal(rng, 0.25, 0.08, 6000) + 0.3 * filt(rng.standard_normal(n_of(0.25)), lo=6000) * np.exp(-secs(n_of(0.25)) / 0.06)
    elif voice in ("tom-lo", "tom-hi"):
        y = M.Synth(rng).tom(85 if voice == "tom-lo" else 125)
    elif voice in ("conga-lo", "conga-hi"):
        y = _membrane(190 if voice == "conga-lo" else 280, 0.18, 0.12, 0.25, rng, 0.5)
    elif voice == "bongo":
        y = _membrane(420, 0.09, 0.1, 0.3, rng, 0.3)
    elif voice == "bell":
        n = n_of(0.3)
        y = filt(pulse(540, n) + pulse(800, n), lo=500, hi=3500) * np.exp(-secs(n) / 0.07)
    elif voice == "clave":
        n = n_of(0.08)
        y = sine(2500, n) * np.exp(-secs(n) / 0.018)
    elif voice == "taiko":
        y = _membrane(68, 0.7, 0.6, 0.35, rng, 1.6)
        y += filt(rng.standard_normal(len(y)), hi=700) * np.exp(-secs(len(y)) / 0.12) * 0.4
    elif voice == "timp":
        y = A.timpani(rng, hz(root if root is not None else 38))
    elif voice == "stomp":
        y = _kick(rng, 110, 60, 0.02, 0.12, 0.2, 0.3) + 0.4 * filt(rng.standard_normal(n_of(0.3)), hi=900) * np.exp(-secs(n_of(0.3)) / 0.04)
    elif voice == "frame":  # bodhran / frame drum, played with a tipper
        y = _membrane(95, 0.16, 0.25, 0.15, rng, 0.5)
        y[:n_of(0.3)] += 0.3 * _membrane(210, 0.05, 0.1, 0.0, None, 0.3)
    elif voice == "soft-cym":
        y = A.soft_cymbal(rng)
    elif voice == "tick":
        n = n_of(0.03)
        y = filt(rng.standard_normal(n), lo=3000, hi=9000) * np.exp(-secs(n) / 0.004)
    else:
        sys.exit(f"drum voice {voice!r}?")
    if k == "lofi" and voice not in ("snare", "kick"):
        y = crush(filt(y, hi=6500), 10, 2)
    if k == "chip" and voice not in ("kick", "snare", "hat", "ohat"):
        y = crush(y, 5, 4)
    return norm(y, 0.9)


KITS = ["soft", "808", "909", "deep", "rumble", "acoustic", "brush", "lofi", "gated", "chip", "orch", "hand", "tick",
        "disco", "breaks"]


# --- Hits, risers, textures --------------------------------------------------------------------------------

def impact(kind, rng, root=38):
    """The sound on a hard hit. boom | braam | taiko | cymbal | chip | gentle."""
    S = M.Synth(rng)
    if kind == "boom":
        return S.impact()
    if kind == "braam":
        n = n_of(3.5)
        t = secs(n)
        y = np.zeros(n)
        for m in (root - 12, root - 5, root, root + 3):
            y += saw(hz(m) * (1 + 0.002 * rng.standard_normal()), n, rng.random())
        y = norm(sat(sweep(y, 1800, 250, 1.4, 0.5) * 1.5, 2.0) * np.exp(-t / 1.4), 0.9)
        b = S.impact()
        y[:min(n, len(b))] += 0.6 * b[:n]
        return y
    if kind == "taiko":
        a = drum("taiko", "orch", rng)
        b = drum("taiko", "orch", rng)
        n = len(a) + n_of(0.06)
        y = np.zeros(n)
        y[:len(a)] += a
        y[n_of(0.06):n_of(0.06) + len(b)] += 0.8 * b
        return y
    if kind == "cymbal":
        c = S.crash()
        k = drum("kick", "acoustic", rng)
        c[:len(k)] += k
        return c
    if kind == "chip":
        n = n_of(0.6)
        t = secs(n)
        return crush(filt(rng.standard_normal(n), hi=3000) * np.exp(-t / 0.18) + pulse(110 * (1 + 2 * np.exp(-t / 0.05)), n) * np.exp(-t / 0.15) * 0.5, 4, 4)
    if kind == "orchestral":  # timpani and a soft cymbal: the arrival of a phrase, not a trailer hit
        a = A.timpani(rng, hz(root), 2.5)
        c = A.soft_cymbal(rng, 3.0)
        n = max(len(a), len(c))
        return np.pad(a, (0, n - len(a))) + 0.3 * np.pad(c, (0, n - len(c)))
    if kind == "gentle":
        c = S.crash() * 0.6
        b = i_bell([root + 36], 2.0, 0.7, rng, {})
        n = max(len(c), len(b))
        return np.pad(c, (0, n - len(c))) + 0.5 * np.pad(b, (0, n - len(b)))
    sys.exit(f"impact {kind!r}?")


def riser(kind, length, rng, beat=0.5, root=38):
    """Into a hard hit. noise | reverse | snare-roll | chip | swell | none."""
    n = n_of(length)
    t = secs(n)
    x = t / length
    if kind == "none" or n < 10:
        return np.zeros(n)
    if kind == "noise":
        return M.Synth(rng).riser(length)
    if kind == "reverse":
        c = M.Synth(rng).crash()[::-1]
        c = c[-n:] if len(c) >= n else np.pad(c, (n - len(c), 0))
        return c * 1.6
    if kind == "cym-roll":
        return A.cymbal_roll(rng, length)
    if kind == "timp-roll":
        y = A.timp_roll(rng, hz(root), length)
        return y[:n] if len(y) >= n else np.pad(y, (0, n - len(y)))
    if kind == "swell":
        return filt(rng.standard_normal(n), lo=400, hi=5000) * x ** 3 * 0.35
    if kind == "snare-roll":
        y = np.zeros(n)
        s = drum("snare", "orch", rng)
        tp = 0.0
        while tp < length:
            i = int(tp * SR)
            k = min(len(s), n - i)
            y[i:i + k] += s[:k] * (0.15 + 0.85 * (tp / length) ** 2)
            step = beat / (2 if tp < length / 2 else 4 if tp < 0.85 * length else 8)
            tp += step
        return y * 0.6
    if kind == "chip":
        y = np.zeros(n)
        step = max(0.04, beat / 4)
        tp, k = 0.0, 0
        while tp < length:
            i = int(tp * SR)
            ln = n_of(step)
            s = pulse(hz(60 + k), ln, 0, 0.25) * 0.3
            y[i:i + ln] += s[:max(0, min(ln, n - i))]
            tp += step
            k += 1
        return y
    sys.exit(f"riser {kind!r}?")


def texture(kind, n, rng):
    """A bed under everything. vinyl | rain | wind | tape | none."""
    t = secs(n)
    if kind == "vinyl":
        hiss = filt(rng.standard_normal(n), lo=2000, hi=9000) * 0.04
        pops = np.zeros(n)
        for i in rng.integers(0, n, max(1, n // (SR // 6))):
            k = min(n_of(0.002), n - i)
            pops[i:i + k] += rng.uniform(0.3, 1.0) * np.hanning(k + 2)[1:-1] * rng.choice([-1, 1])
        return np.stack([hiss + filt(pops, lo=800) * 0.5, np.roll(hiss, 997) + filt(pops, lo=800) * 0.5])
    if kind == "rain":
        drops = np.zeros(n)
        for i in rng.integers(0, n, n // 40):
            drops[i] += rng.uniform(-1, 1)
        bed = filt(rng.standard_normal(n), lo=600, hi=7000) * 0.15
        y = filt(drops, lo=1500, hi=9000) * 0.6 + bed
        return np.stack([y, np.roll(y, 1511)]) * 0.5
    if kind == "wind":
        w = filt(rng.standard_normal(n), lo=300, hi=2500)
        lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.06 * t + rng.random() * 6)
        return np.stack([w * lfo, np.roll(w, 1103) * (1 - 0.6 * lfo)]) * 0.5
    if kind == "tape":
        h = filt(rng.standard_normal(n), lo=3000, hi=12000) * 0.05
        return np.stack([h, np.roll(h, 733)])
    return np.zeros((2, n))


# --- Effects on a whole bus -----------------------------------------------------------------------------------

def delay(x, d, fb=0.4, taps=6, pingpong=True, dark=600):
    """Feedback echo (d seconds), each repeat darker; ping-pong across the stereo field."""
    n = x.shape[1]
    out = x.copy()
    tap = x.mean(axis=0)
    di = n_of(d)
    for k in range(1, taps + 1):
        if k * di >= n:
            break
        tap = filt(tap, hi=max(1200, 7000 - dark * k))
        sh = np.zeros(n)
        sh[k * di:] = tap[:n - k * di]
        if pingpong:
            out[k % 2] += sh * fb ** k
        else:
            out += sh * fb ** k
    return out


def chorus(x, depth=0.003, rate=0.8):
    n = x.shape[1]
    t = secs(n)
    out = np.empty_like(x)
    for ch in (0, 1):
        d = (0.012 + depth * np.sin(2 * np.pi * rate * t + ch * np.pi / 2)) * SR
        idx = np.clip(np.arange(n) - d, 0, n - 1)
        out[ch] = 0.6 * x[ch] + 0.5 * np.interp(idx, np.arange(n), x[ch])
    return out


def wobble(x, depth=0.0015, rate=0.5, rng=None):
    """Tape wow and flutter: a slowly drifting delay (pitch bends a few cents)."""
    n = x.shape[1]
    t = secs(n)
    ph = rng.random() * 6 if rng is not None else 0
    d = (depth * (np.sin(2 * np.pi * rate * t + ph) + 0.3 * np.sin(2 * np.pi * 7.3 * t))) * SR + depth * 2 * SR
    idx = np.clip(np.arange(n) - d, 0, n - 1)
    return np.stack([np.interp(idx, np.arange(n), x[c]) for c in (0, 1)])

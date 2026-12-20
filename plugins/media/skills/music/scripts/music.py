"""Music: the shared toolkit of the music skill (synthesis, reverb, tempo fit, loudness, limiter,
pictures, decoding), candidate hits from a cut, and the bed mix. Composing is score.py's.

    <venv python> -I music.py cuts <video | timeline.json> [--min 0.8]  # candidate hits
    <venv python> -I music.py mix <video> <music.wav> [--out <file>] [--under 8] [--duck 4] [--lead]
                                                       [--at 0] [--no-master]

cuts: the shot changes of a video (scene detection), or the beats of teaser-build's timeline.json,
  as candidate hits -> <input>.cuts.json {duration, cuts}, and a spec skeleton on stdout.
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
def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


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
    if mode == "cuts" and len(sys.argv) == 3:
        cuts(sys.argv[2], min_gap)
    elif mode == "mix" and len(sys.argv) == 4:
        mix(sys.argv[2], sys.argv[3], out or os.path.splitext(sys.argv[2])[0] + "-music.mp4",
            under, duck, lead, at, not no_master)
    else:
        sys.exit(__doc__)

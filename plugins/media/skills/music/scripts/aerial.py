"""Music-led mix: the music leads, the cut's game sound under it, voices brought up through it.

    <venv python> -I aerial.py mix <video> <music.wav> --out <file> [--voice t0-t1,...]
                                   [--insert a-b@d,... --source <video with the lines>] [--mute t0-t1,...]
                                   [--game-under 7] [--voice-up 7] [--music-duck 10]
                                   [--sfx <sfx.json>]

The music leads at -16 LUFS; the game sound sits --game-under LU below it. In each --voice window
(the captain's announcements) the game sound comes up --voice-up dB and the music ducks --music-duck dB,
with 0.4 s ramps. --insert lays a line lifted from --source (a-b, source time) at d. --mute takes the
game sound down 18 dB. --sfx adds sound effects: a list of {"file", "at" (cut time), "for" (seconds; none: to the
file's end), "from", "role", "gain" (dB), "dip" (dB the music steps back)}, as sim-pilot's sounds.py place
writes it. An "accent" sits at -18 LUFS (by its peak when under 1 s: too short to measure); an "ambience" at
-30, looped with crossfades to its length. Mastered to -14 LUFS with a peak limiter; the video is copied.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # music.py, beside this file
import music as M  # noqa: E402
import numpy as np  # noqa: E402

SR = M.SR
SFX_LUFS = {"accent": -18.0, "ambience": -30.0}
SFX_PEAK = 10 ** (-6 / 20)  # no effect peaks above this before the master


def decode(path, n=None):
    r = subprocess.run([M.FFMPEG, "-hide_banner", "-loglevel", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, check=True)
    a = np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2).T.astype(float)
    if n is not None:
        a = a[:, :n] if a.shape[1] >= n else np.pad(a, ((0, 0), (0, n - a.shape[1])))
    return a


def looped(y, n):
    """y repeated to n samples, each repeat crossfaded over the last (equal power)."""
    xf = min(SR, y.shape[1] // 4)
    if y.shape[1] >= n or xf < 1:
        return y[:, :n]
    up = np.sin(np.linspace(0, np.pi / 2, xf))
    step = y.shape[1] - xf
    out = np.zeros((2, n + y.shape[1]))
    i = 0
    while i < n:
        part = y.copy()
        if i:
            part[:, :xf] *= up
        part[:, -xf:] *= up[::-1]
        out[:, i:i + y.shape[1]] += part
        i += step
    return out[:, :n]


def effects(cues, n, tmp):
    """(their sound over the whole cut, how far the music steps back in dB at each sample)"""
    out, dips = np.zeros((2, n)), np.zeros(n)
    for c in cues:
        role = c.get("role", "accent")
        i = int(round(c["at"] * SR))
        y = decode(c["file"])[:, int(c.get("from", 0) * SR):]
        if not 0 <= i < n or not y.shape[1]:
            sys.exit(f"effect {c.get('id', c['file'])}: nothing to play at {c['at']} s")
        if c.get("for"):
            want = int(c["for"] * SR)
            y = looped(y, want) if role == "ambience" else y[:, :want]
        y = y[:, :n - i]
        k = y.shape[1]
        peak = np.abs(y).max()
        if peak < 1e-5:
            sys.exit(f"effect {c.get('id', c['file'])} is silent there: another \"from\"?")
        gain = SFX_PEAK / peak
        if k >= SR:
            M.write_wav(tmp, y)
            lufs, _ = M.loudness(tmp)
            os.remove(tmp)
            if np.isfinite(lufs) and lufs > -70:
                gain = min(gain, 10 ** ((SFX_LUFS[role] - lufs) / 20))
        elif role == "ambience":
            gain *= 10 ** (-12 / 20)
        fade_in, fade_out = (1.0, 1.5) if role == "ambience" else (0.005, 0.08)
        s = np.arange(k) / SR
        shape = np.clip(s / min(fade_in, k / SR / 3), 0, 1) * np.clip((k / SR - s) / min(fade_out, k / SR / 3), 0, 1)
        out[:, i:i + k] += y * gain * 10 ** (c.get("gain", 0) / 20) * shape
        if c.get("dip"):
            t = np.arange(n) / SR
            a, b = i / SR, (i + k) / SR
            dips = np.maximum(dips, abs(c["dip"]) * np.minimum(np.clip((t - a + 0.3) / 0.3, 0, 1), np.clip((b + 0.6 - t) / 0.6, 0, 1)))
    return out, dips


def mix(video, music, out, voice, game_under, voice_up, music_duck, inserts=(), source=None, mute=(), sfx=()):
    vdur = M.probe_duration(video)
    n = int(round(vdur * SR))
    g = decode(video, n)
    m = decode(music, n)
    lg, _ = M.loudness(video)
    lm, _ = M.loudness(music)
    g *= 10 ** (((-16.0 - game_under) - lg) / 20)
    m *= 10 ** ((-16.0 - lm) / 20)
    t = np.arange(n) / SR
    w = np.zeros(n)  # 0..1: inside a voice window
    ramp = 0.4
    for a, b in voice:
        up = np.clip((t - (a - ramp)) / ramp, 0, 1)
        down = np.clip(((b + ramp) - t) / ramp, 0, 1)
        w = np.maximum(w, np.minimum(up, down))
    wi = np.zeros(n)  # inside an inserted line
    vox = np.zeros((2, n))
    for a, b, d in inserts:
        r = subprocess.run([M.FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", str(a), "-to", str(b), "-i", source,
                            "-vn", "-ac", "2", "-ar", str(SR), "-af", "highpass=f=170,lowpass=f=7500,afade=t=in:d=0.06,"
                            f"afade=t=out:st={b - a - 0.12:.3f}:d=0.12", "-f", "f32le", "-"], capture_output=True, check=True)
        y = np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2).T.astype(float)
        tmpv = out + ".vox.wav"
        M.write_wav(tmpv, np.clip(y, -1, 1))
        lv, _ = M.loudness(tmpv)
        os.remove(tmpv)
        y *= 10 ** ((-15.0 - lv) / 20)
        i = int(round(d * SR))
        k = min(y.shape[1], n - i)
        vox[:, i:i + k] += y[:, :k]
        up = np.clip((t - (d - ramp)) / ramp, 0, 1)
        down = np.clip(((d + (b - a) + ramp) - t) / ramp, 0, 1)
        wi = np.maximum(wi, np.minimum(up, down))
    wm = np.zeros(n)  # game muted (a PA cut mid-sentence in a shot's own sound)
    for a, b in mute:
        wm = np.maximum(wm, np.minimum(np.clip((t - a) / 0.15, 0, 1), np.clip((b - t) / 0.15, 0, 1)))
    g *= 10 ** ((voice_up * w - 5 * wi - 18 * wm) / 20)
    m *= 10 ** (-music_duck * np.maximum(w, wi) / 20)
    tmp = out + ".mix.wav"
    if sfx:
        fx, dips = effects(sfx, n, tmp)
        m *= 10 ** (-dips / 20)
        vox += fx
    x = g + m + vox
    M.write_wav(tmp, np.clip(x, -1, 1))
    li, _ = M.loudness(tmp)
    x *= 10 ** ((-14.0 - li) / 20)
    M.write_wav(tmp, M.limit(x))
    subprocess.run([M.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-i", tmp, "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    os.remove(tmp)
    lo, pk = M.loudness(out)
    print(f"game {lg:.1f} LUFS -> {-16 - game_under:.1f}, music {lm:.1f} -> -16.0, voice windows {voice}, {len(sfx)} effects; "
          f"out {lo:.1f} LUFS, peak {pk:.1f} dBFS -> {out}")


if __name__ == "__main__":
    out = M.opt("--out")
    seed = M.opt("--seed")
    voice = M.opt("--voice", "")
    gu = float(M.opt("--game-under", "7"))
    vu = float(M.opt("--voice-up", "7"))
    md = float(M.opt("--music-duck", "10"))
    ins = M.opt("--insert", "")
    mut = M.opt("--mute", "")
    src = M.opt("--source")
    fx = M.opt("--sfx")
    if len(sys.argv) >= 4 and sys.argv[1] == "mix":
        win = [tuple(float(v) for v in p.split("-")) for p in voice.split(",") if p]
        insl = []
        for p in ins.split(","):
            if p:
                rng_, d = p.split("@")
                a, b = rng_.split("-")
                insl.append((float(a), float(b), float(d)))
        mix(sys.argv[2], sys.argv[3], out or os.path.splitext(sys.argv[2])[0] + "-music.mp4", win, gu, vu, md, insl, src,
            [tuple(float(v) for v in p.split("-")) for p in mut.split(",") if p],
            json.load(open(fx, encoding="utf-8")) if fx else ())
    else:
        sys.exit(__doc__)

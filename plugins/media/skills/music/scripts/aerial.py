"""Music-led mix: the music leads, the cut's game sound under it, voices brought up through it.

    <venv python> -I aerial.py mix <video> <music.wav> --out <file> [--voice t0-t1,...]
                                   [--insert a-b@d,... --source <video with the lines>] [--mute t0-t1,...]
                                   [--game-under 7] [--voice-up 7] [--music-duck 10]

The music leads at -16 LUFS; the game sound sits --game-under LU below it. In each --voice window
(the captain's announcements) the game sound comes up --voice-up dB and the music ducks --music-duck dB,
with 0.4 s ramps. --insert lays a line lifted from --source (a-b, source time) at d. --mute takes the
game sound down 18 dB. Mastered to -14 LUFS with a peak limiter; the video is copied.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # music.py, beside this file
import music as M  # noqa: E402
import numpy as np  # noqa: E402

SR = M.SR


def decode(path, n=None):
    r = subprocess.run([M.FFMPEG, "-hide_banner", "-loglevel", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, check=True)
    a = np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2).T.astype(float)
    if n is not None:
        a = a[:, :n] if a.shape[1] >= n else np.pad(a, ((0, 0), (0, n - a.shape[1])))
    return a


def mix(video, music, out, voice, game_under, voice_up, music_duck, inserts=(), source=None, mute=()):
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
    x = g + m + vox
    tmp = out + ".mix.wav"
    M.write_wav(tmp, np.clip(x, -1, 1))
    li, _ = M.loudness(tmp)
    x *= 10 ** ((-14.0 - li) / 20)
    M.write_wav(tmp, M.limit(x))
    subprocess.run([M.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-i", tmp, "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    os.remove(tmp)
    lo, pk = M.loudness(out)
    print(f"game {lg:.1f} LUFS -> {-16 - game_under:.1f}, music {lm:.1f} -> -16.0, voice windows {voice}; "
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
    if len(sys.argv) >= 4 and sys.argv[1] == "mix":
        win = [tuple(float(v) for v in p.split("-")) for p in voice.split(",") if p]
        insl = []
        for p in ins.split(","):
            if p:
                rng_, d = p.split("@")
                a, b = rng_.split("-")
                insl.append((float(a), float(b), float(d)))
        mix(sys.argv[2], sys.argv[3], out or os.path.splitext(sys.argv[2])[0] + "-music.mp4", win, gu, vu, md, insl, src,
            [tuple(float(v) for v in p.split("-")) for p in mut.split(",") if p])
    else:
        sys.exit(__doc__)

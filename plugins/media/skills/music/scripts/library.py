"""Library: a track the user downloaded (YouTube Audio Library, or any track they hold the rights
to), fitted to the cut: its tempo and bars found, its length matched with edits on the bars, its
licence and credit recorded.

    <venv python> -I library.py analyse <track.mp3|wav>
    <venv python> -I library.py fit <track.mp3|wav> (<spec.json> | --duration S) --out <dir>
                                    --licence standard|cc-by|own [--credit "text"] [--source "text"]
                                    [--start S] [--end fade|natural]

The skill never downloads a track: the user picks and downloads it (in YouTube Studio > Audio
Library, by listening to it there), which is their approval of it. Then:
analyse: tempo, beats and downbeats (bar starts), loudness.
fit: the track at the cut's exact `duration`. Longer than the cut: one edit takes the excess out of
  the middle, cutting on a beat and resuming where the rhythm pattern and the sound match best
  (aligned to the frame, 0.15 s crossfade), so the track keeps its own intro and ending. Shorter: a
  stretch of the middle whose end flows back into its start is repeated, the surplus trimmed the
  same way. Each edit reports its rhythm match (1 = the same groove on both sides). `--end fade` fades the last 3 s instead of
  keeping the track's ending. -> <dir>/music.wav (-16 LUFS), music.json (bpm, beats, bars, the
  edits, the licence and credit), the pictures, and credit.txt when the licence needs a credit.
  `--licence` is required: `cc-by` needs `--credit` (the attribution text Studio gives).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music as M  # noqa: E402
import numpy as np  # noqa: E402
from aerial import decode  # noqa: E402

SR = M.SR
HOP = 512


def onset_env(x):
    """Spectral-flux onset strength, one value per HOP samples."""
    mono = x.mean(axis=0)
    N = 2048
    nf = max(1, (len(mono) - N) // HOP)
    fr = np.lib.stride_tricks.sliding_window_view(mono, N)[::HOP][:nf] * np.hanning(N)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1)) * 20)
    flux = np.maximum(np.diff(S, axis=0, prepend=S[:1]), 0).sum(axis=1)
    flux -= np.convolve(flux, np.ones(16) / 16, mode="same")
    flux = np.maximum(flux, 0)
    f = np.fft.rfftfreq(N, 1 / SR)
    low = np.maximum(np.diff(S[:, f < 150], axis=0, prepend=S[:1, f < 150]), 0).sum(axis=1)
    return flux / (flux.max() + 1e-9), low / (low.max() + 1e-9)


def tempo(env, lo=60, hi=180):
    """The beat period (in frames) from the onset envelope's autocorrelation, favouring 80-140 bpm."""
    fps = SR / HOP
    e = env - env.mean()
    ac = np.correlate(e, e, mode="full")[len(e) - 1:]
    best, bp = None, None
    for bpm in np.arange(lo, hi, 0.25):
        p = fps * 60 / bpm
        idx = [p, 2 * p, 4 * p]
        v = sum(np.interp(i, np.arange(len(ac)), ac) for i in idx if i < len(ac))
        v *= np.exp(-0.5 * (np.log2(bpm / 110) / 0.9) ** 2)
        if best is None or v > best:
            best, bp = v, bpm
    return bp


def beats(env, low, bpm, n_samples):
    """The beat grid: the tempo (refined) and phase with the most onset energy on the beats, the
    low-end attacks (the kick) weighing most so an offbeat bass or hat does not pull the grid onto
    the offbeats; downbeats: the phase of four whose beats carry the most low-end attacks."""
    fps = SR / HOP
    w = env + 2.0 * low
    idx = np.arange(len(w))
    best = None
    for b in np.arange(bpm - 0.6, bpm + 0.61, 0.05):
        p = fps * 60 / b
        for ph in np.arange(0, p, 0.25):
            s = np.interp(np.arange(ph, len(w), p), idx, w).mean()
            if best is None or s > best[0]:
                best = (s, b, ph)
    _, bpm, ph = best
    p = fps * 60 / bpm
    bt = (np.arange(ph, len(w), p) * HOP + 1024) / SR  # a frame's time is its window's centre
    bt = bt[bt < n_samples / SR]
    lows = np.interp((bt * SR - 1024) / HOP, idx, low)
    k = int(np.argmax([lows[i::4].sum() for i in range(4)]))
    return bpm, bt, bt[k::4]


def analyse(path):
    x = decode(path)
    env, low = onset_env(x)
    bpm = tempo(env)
    bpm, bt, bars = beats(env, low, bpm, x.shape[1])
    lufs, pk = M.loudness(path)
    return x, {"bpm": round(float(bpm), 2), "duration": round(x.shape[1] / SR, 3), "beats": [round(float(b), 3) for b in bt],
               "bars": [round(float(b), 3) for b in bars], "lufs": lufs, "peak": pk}


def likeness(x, a, b, w=0.5):
    """How alike the music sounds just before a and just before b (lower is better): an edit from
    a to b keeps what precedes a and continues with what follows b."""
    def spec(t):
        i = int(t * SR)
        seg = x[:, max(0, i - int(w * SR)):i].mean(axis=0)
        if len(seg) < 256:
            return None
        S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 4096))
        return np.log1p(S[:400])
    sa, sb = spec(a), spec(b)
    if sa is None or sb is None:
        return 1e9
    return float(np.mean((sa - sb) ** 2))


def xfade_join(a, b, n):
    n = min(n, a.shape[1], b.shape[1])
    r = np.linspace(0, 1, n)
    mid = a[:, -n:] * np.cos(r * np.pi / 2) + b[:, :n] * np.sin(r * np.pi / 2)
    return np.concatenate([a[:, :-n], mid, b[:, n:]], axis=1)


def align(env, a, b, fps, w=2.0, slack=0.4):
    """Where the music after b lines up best with the music after a (the rhythm continues across
    the edit): b moved by up to `slack` s to maximise the onset-pattern correlation. -> (b, corr)."""
    fa, fb, W, S = int(a * fps), int(b * fps), int(w * fps), int(slack * fps)
    if fa - W < 0 or fa + W >= len(env):
        return b, -1.0
    ref = env[fa - W:fa + W] - env[fa - W:fa + W].mean()
    best = (-2.0, fb)
    for lag in range(-S, S + 1):
        j = fb + lag
        if j - W < 0 or j + W >= len(env):
            continue
        seg = env[j - W:j + W] - env[j - W:j + W].mean()
        c = float(np.dot(ref, seg) / (np.linalg.norm(ref) * np.linalg.norm(seg) + 1e-9))
        if c > best[0]:
            best = (c, j)
    return best[1] / fps, best[0]


def fit(path, dur, out_dir, licence, credit, source, start, end):
    x, info = analyse(path)
    if start:
        x = x[:, int(start * SR):]
    env, low = onset_env(x)
    fps = SR / HOP
    L = x.shape[1] / SR
    xf = int(0.15 * SR)
    edits = []
    grid = [b - start for b in info["beats"] if b >= start]
    if abs(L - dur) < 0.05 or end == "fade":
        y = x[:, :int(dur * SR)]
        if y.shape[1] < int(dur * SR):
            y = np.pad(y, ((0, 0), (0, int(dur * SR) - y.shape[1])))
    elif L > dur:
        # one edit in the middle: cut at a (a beat), resume at b ~ a + excess where the rhythm and
        # the sound match best; what is left over is trimmed from the end's silence or faded
        excess = L - dur
        cands = []
        for a in grid:
            if a < 0.2 * L or a + excess > 0.85 * L:
                continue
            b, c = align(env, a, a + excess, fps)
            cands.append((likeness(x, a, b) - 4 * c + 2 * abs(b - a - excess), a, b, c))
        if cands:
            _, a, b, c = min(cands)
            y = xfade_join(x[:, :int(a * SR) + xf // 2], x[:, int(b * SR) - xf // 2:], xf)
            edits.append({"cut": round(a, 3), "resume": round(b, 3), "removed": round(b - a, 3), "rhythmMatch": round(c, 2)})
        else:
            y = x[:, :int(dur * SR)]
            end = "fade"
            edits.append({"note": "no edit point matched: kept the start and faded out"})
    else:
        # repeat a stretch of the middle: its end must flow back into its start
        need = dur - L
        best = None
        mids = [g for g in grid if 0.2 * L < g < 0.8 * L]
        for i, a in enumerate(mids[::2]):
            for b0 in mids[i * 2 + 1:]:
                if b0 - a < 4:
                    continue
                b, c = align(env, a, b0, fps, slack=0.25)
                if b - a < 4:
                    continue
                k = int(np.ceil(need / (b - a)))
                sc = likeness(x, b, a) - 4 * c + 0.02 * k
                if best is None or sc < best[0]:
                    best = (sc, a, b, k, c)
        if best:
            _, a, b, k, c = best
            head = x[:, :int(b * SR) + xf // 2]
            loop = x[:, int(a * SR) - xf // 2:int(b * SR) + xf // 2]
            tail = x[:, int(b * SR) - xf // 2:]
            y = head
            for _ in range(k - 1):
                y = xfade_join(y, loop, xf)
            y = xfade_join(y, x[:, int(a * SR) - xf // 2:], xf)
            edits.append({"repeat": [round(a, 3), round(b, 3)], "times": k, "rhythmMatch": round(c, 2)})
            over = y.shape[1] / SR - dur
            if over > 0.05:  # one more edit takes the surplus out of the repeated stretch
                cut = b + (k - 1) * (b - a)
                y = xfade_join(y[:, :int((cut - over) * SR) + xf // 2], y[:, int(cut * SR) - xf // 2:], xf)
                edits.append({"trimmed": round(over, 3), "at": round(cut - over, 3)})
        else:
            y = np.pad(x, ((0, 0), (0, int(need * SR))))
            edits.append({"note": "too short and no repeatable stretch: padded with silence"})
    n = int(round(dur * SR))
    y = y[:, :n] if y.shape[1] >= n else np.pad(y, ((0, 0), (0, n - y.shape[1])))
    if end == "fade":
        f = min(n, int(3 * SR))
        y[:, -f:] *= np.linspace(1, 0, f) ** 1.5
    else:
        f = min(n, int(0.3 * SR))
        y[:, -f:] *= np.linspace(1, 0, f)
    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, "music.wav")
    M.write_wav(wav, np.clip(y, -1, 1))
    lufs, _ = M.loudness(wav)
    y *= 10 ** ((-16 - lufs) / 20)
    y = M.limit(y)
    M.write_wav(wav, y)
    lufs, pk = M.loudness(wav)
    M.pictures(wav, out_dir)
    rep = {"style": "library", "source": source or os.path.basename(path), "file": os.path.abspath(path),
           "licence": licence, "credit": credit, "bpm": info["bpm"], "duration": dur, "start": start, "end": end,
           "edits": edits, "trackBars": info["bars"], "lufs": lufs, "peak": pk}
    json.dump(rep, open(os.path.join(out_dir, "music.json"), "w", encoding="utf-8"), indent=1)
    if credit:
        open(os.path.join(out_dir, "credit.txt"), "w", encoding="utf-8").write(credit.strip() + "\n")
    print(f"{rep['source']}: {info['bpm']} bpm, {L:.1f} s -> {dur:.2f} s, edits {edits}")
    print(f"  {lufs:.1f} LUFS, peak {pk:.1f} dBFS -> {wav}")
    weak = [e for e in edits if e.get("rhythmMatch", 1) < 0.6]
    if weak:
        print("  WARNING: an edit's rhythm match is under 0.6 (free tempo, or music that never repeats): "
              "have the user listen to it, or use --end fade (no edit, a fade at the end) or another --start")
    if licence == "standard":
        print("  licence: YouTube Audio Library standard: for videos on YouTube; check the track's terms in "
              "Studio before using it on another platform")
    if licence == "cc-by":
        print(f"  licence: CC BY: put the credit in the description of every video that uses it ({os.path.join(out_dir, 'credit.txt')})")


if __name__ == "__main__":
    out = M.opt("--out")
    durs = M.opt("--duration")
    licence = M.opt("--licence")
    credit = M.opt("--credit")
    source = M.opt("--source")
    start = float(M.opt("--start", "0"))
    end = M.opt("--end", "natural")
    if len(sys.argv) == 3 and sys.argv[1] == "analyse":
        _, info = analyse(sys.argv[2])
        print(f"{info['bpm']} bpm, {info['duration']} s, {len(info['bars'])} bars, {info['lufs']:.1f} LUFS")
        print("  bars: " + ", ".join(f"{b:.2f}" for b in info["bars"]))
    elif len(sys.argv) >= 3 and sys.argv[1] == "fit":
        if licence not in ("standard", "cc-by", "own"):
            sys.exit("--licence standard | cc-by | own: the track's licence, as YouTube Studio shows it")
        if licence == "cc-by" and not credit:
            sys.exit("a CC BY track needs --credit: the attribution text YouTube Studio gives for it")
        if not out:
            sys.exit("--out <dir>")
        if durs:
            dur = float(durs)
        elif len(sys.argv) == 4:
            dur = float(json.load(open(sys.argv[3], encoding="utf-8"))["duration"])
        else:
            sys.exit("the cut's length: a spec.json or --duration S")
        if end not in ("natural", "fade"):
            sys.exit("--end natural | fade")
        fit(sys.argv[2], dur, out, licence, credit, source, start, end)
    else:
        sys.exit(__doc__)

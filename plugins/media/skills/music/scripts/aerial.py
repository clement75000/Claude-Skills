"""Aerial: a modern, wide, airy score (the default for Shorts, highlights and showcases), synthesised
from oscillators and noise. The moods of music.py sound dated next to it (user, 2026-12-17).

    (compose: through score.py, style "aerial", from a sample the user approved)
    <venv python> -I aerial.py mix <video> <music.wav> --out <file> [--voice t0-t1,...]
                                   [--insert a-b@d,... --source <video with the lines>] [--mute t0-t1,...]
                                   [--game-under 7] [--voice-up 7] [--music-duck 10]

Built on music.py beside it (oscillators, filters, tempo fit, reverb, limiter); nothing sampled.
Layers: supersaw chords with add9 voicings in a long stereo hall, side-chain pumping, a sub bass,
a bell pluck through a ping-pong delay, a formant "vocal chop" lead, half-time drums with a big
snare, wind and shimmer air, reverse swells into the hits and sub drops on them.

spec: {"duration": 62, "key": "D major", "bpm": [96, 112], "prog": [5, 3, 0, 4],
       "sections": [{"at": 0, "energy": 1}, ...], "hits": [3, {"at": 34, "soft": true}],
       "end": "ring", "seed": 1}

mix: the music leads at -16 LUFS; the game sound sits --game-under LU below it. In each --voice window
(the captain's announcements) the game sound comes up --voice-up dB and the music ducks --music-duck dB,
with 0.4 s ramps. Mastered to -14 LUFS with a peak limiter; the video is copied.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # music.py, beside this file
import music as M  # noqa: E402
import numpy as np  # noqa: E402

SR = M.SR
saw, sine, filt, hz, adsr = M.saw, M.sine, M.filt, M.hz, M.adsr


def pan2(x, p):
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)]) * np.sqrt(2)


class Bus:
    def __init__(self, n):
        self.n = n
        self.x = np.zeros((2, n))

    def add(self, t, sig, pan=0.0, gain=1.0):
        if sig.ndim == 1:
            sig = pan2(sig, pan)
        i = int(round(t * SR))
        if i < 0:
            sig, i = sig[:, -i:], 0
        if i >= self.n:
            return
        k = min(sig.shape[1], self.n - i)
        self.x[:, i:i + k] += sig[:, :k] * gain


def compose(spec, out_dir, seed):
    rng = np.random.default_rng(seed)
    dur = float(spec["duration"])
    n = int(round(dur * SR))
    pc, mode = M.parse_key(spec.get("key", "D major"))
    H = M.Harmony(pc, mode)
    prog = spec.get("prog", [5, 3, 0, 4] if mode == "major" else [0, 5, 2, 6])
    secs_ = sorted(spec["sections"], key=lambda s: s["at"])
    hits = [h if isinstance(h, dict) else {"at": h} for h in spec.get("hits", [])]
    lo, hi = spec.get("bpm", [96, 112])
    ats = [s["at"] for s in secs_]
    bpm = M.fit_tempo(ats, [h["at"] for h in hits if not h.get("soft")], lo, hi)
    beat = 60 / bpm
    starts, _ = M.place_sections(ats, beat)
    ends = starts[1:] + [dur]

    pad, sub, pluck, lead, drums, fx, air, hitbus = (Bus(n) for _ in range(8))
    pump = np.ones(n)  # side-chain gain for pad and sub

    def energy_at(t):
        e = secs_[0]["energy"]
        for s, st in zip(secs_, starts):
            if t + 1e-6 >= st:
                e = s["energy"]
        return e

    # Motif for the lead: two bars, scale steps above the chord root.
    motif = M.motif(rng, sparse=False)
    arp_order = [0, 2, 1, 3, 2, 1, 3, 2] if rng.random() < 0.5 else [0, 1, 2, 3, 1, 2, 3, 1]

    def voicing(deg):
        # root, fifth, ninth, tenth: open and airy (add9)
        return [H.midi(deg, 3), H.midi(deg + 4, 3), H.midi(deg + 8, 3), H.midi(deg + 9, 3), H.midi(deg + 2, 4)]

    for si, (s, st, en) in enumerate(zip(secs_, starts, ends)):
        e = s["energy"]
        last = si == len(secs_) - 1 and spec.get("end", "ring") == "ring" and e == 0
        bar = 4 * beat
        nbars = int(np.ceil((en - st) / bar - 1e-6))
        for b in range(nbars):
            t0 = st + b * bar
            blen = min(bar, en - t0)
            if blen <= 0.05:
                continue
            deg = 0 if last else prog[b % len(prog)]
            gate = (dur - t0 - 0.2) if last else blen
            # --- supersaw pad
            cutoff = [1100, 1900, 3200, 5200][e]
            ch = voicing(deg)
            env = adsr(max(gate, 0.1), 0.35 if b else 0.15, 0.6, 0.9, 1.8)
            m = len(env)
            L = np.zeros(m)
            R = np.zeros(m)
            for note in ch:
                for v in range(5):
                    c = (v - 2) * 9 + rng.uniform(-3, 3)
                    y = saw(hz(note) * 2 ** (c / 1200), m, rng.random())
                    p = (v - 2) / 2.2
                    a = (p + 1) * np.pi / 4
                    L += y * np.cos(a)
                    R += y * np.sin(a)
            # slow filter breath inside the bar
            L = filt(L, lo=180, hi=cutoff)
            R = filt(R, lo=180, hi=cutoff)
            pad.add(t0, np.stack([L, R]) * env / (len(ch) * 5) * 2.2)
            # shimmer: the chord two octaves up, sine, slow tremolo
            tt = np.arange(m) / SR
            sh = sum(sine(hz(x + 24), m, rng.random()) for x in ch[1:4]) * env
            sh *= 0.5 + 0.5 * np.sin(2 * np.pi * (0.25 + 0.1 * rng.random()) * tt)
            pad.add(t0, np.stack([sh * 0.6, np.roll(sh, int(0.017 * SR)) * 0.6]) * (0.05 + 0.03 * e))
            # --- sub bass
            if e >= 1 and not last:
                root = H.root(deg, 33)
                be = adsr(blen, 0.01, 0.4, 0.85, 0.15)
                y = sine(hz(root), len(be)) + 0.15 * sine(hz(root + 12), len(be))
                sub.add(t0, y * be * (0.5 if e == 1 else 0.9))
            # --- bell pluck through ping-pong delay (dry here, delay below)
            if e >= 1 and not last:
                step = beat / 2 if e >= 2 else beat
                k = 0
                tp = t0
                tones = [H.midi(deg, 5), H.midi(deg + 2, 5), H.midi(deg + 4, 5), H.midi(deg + 7, 5)]
                while tp < t0 + blen - 1e-6:
                    note = tones[arp_order[k % len(arp_order)] % len(tones)]
                    ln = int(1.2 * SR)
                    t_ = np.arange(ln) / SR
                    f = hz(note)
                    y = (sine(f, ln) + 0.45 * sine(2 * f, ln) * np.exp(-t_ / 0.08)
                         + 0.2 * sine(3.01 * f, ln) * np.exp(-t_ / 0.05)) * np.exp(-t_ / 0.32)
                    y *= np.minimum(1, t_ / 0.002)
                    vel = 0.8 + 0.2 * rng.random()
                    pluck.add(tp, y * vel, pan=0.35 * np.sin(k * 1.3))
                    tp += step
                    k += 1
            # --- vocal-chop lead (energy 3)
            if e >= 3 and not last:
                for pos, rel, d in motif:
                    if b % 2 == 1:
                        pos += 8
                    if pos >= 8 * (b % 2 + 1):
                        continue
                    tn = t0 + (pos - 8 * (b % 2)) * beat / 2 if b % 2 else t0 + pos * beat / 2
                    if tn >= t0 + blen:
                        continue
                    note = H.midi(deg + rel, 5)
                    g = min(d * beat / 2, 0.45)
                    ve = adsr(g, 0.01, 0.1, 0.8, 0.12)
                    ln = len(ve)
                    t_ = np.arange(ln) / SR
                    f = hz(note) * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * t_)) * (1 - 0.03 * np.clip((t_ - g) / 0.1, 0, 1))
                    src = saw(f, ln, rng.random())
                    y = (filt(src, lo=600, hi=1000, order=2) * 1.0 + filt(src, lo=1000, hi=1400, order=2) * 0.6
                         + filt(src, lo=2500, hi=3200, order=2) * 0.3)
                    lead.add(tn, y * ve * 1.4)
            # --- drums: half-time
            if e >= 2 and not last:
                kicks = [0, 2.5] if e == 2 else [0, 1.5, 2.5]
                for kb in kicks:
                    tk = t0 + kb * beat
                    if tk >= t0 + blen:
                        continue
                    ln = int(0.45 * SR)
                    t_ = np.arange(ln) / SR
                    y = sine(48 + 90 * np.exp(-t_ / 0.025), ln) * np.exp(-t_ / 0.22)
                    y += filt(rng.standard_normal(ln), lo=3000) * np.exp(-t_ / 0.002) * 0.25
                    drums.add(tk, y * 1.1)
                    i = int(tk * SR)
                    depth = 0.55 if e == 3 else 0.45
                    ln2 = min(int(beat * SR), n - i)
                    if ln2 > 0:
                        pump[i:i + ln2] = np.minimum(pump[i:i + ln2],
                                                     1 - depth * np.exp(-np.arange(ln2) / (0.11 * SR)))
                ts = t0 + 2 * beat
                if ts < t0 + blen:
                    ln = int(0.5 * SR)
                    t_ = np.arange(ln) / SR
                    y = filt(rng.standard_normal(ln), lo=1500, hi=8000) * np.exp(-t_ / 0.14) * 0.6
                    y += sine(185 * (1 + 0.3 * np.exp(-t_ / 0.02)), ln) * np.exp(-t_ / 0.08) * 0.5
                    fx.add(ts, y * 0.9)  # big reverb send
                    drums.add(ts, y * 0.5)
                hstep = beat / 4 if e == 3 else beat / 2
                th = t0
                k = 0
                while th < t0 + blen - 1e-6:
                    ln = int(0.08 * SR)
                    t_ = np.arange(ln) / SR
                    acc = 1.0 if k % 2 else 0.55
                    y = filt(rng.standard_normal(ln), lo=6000, hi=12000) * np.exp(-t_ / 0.025) * 0.22 * acc
                    drums.add(th, y, pan=0.4 if k % 2 else -0.3)
                    th += hstep
                    k += 1
            elif e == 1 and not last:
                # breathing: a soft pump on each half bar, no drums
                for kb in (0, 2):
                    i = int((t0 + kb * beat) * SR)
                    ln2 = min(int(2 * beat * SR), n - i)
                    if ln2 > 0:
                        pump[i:i + ln2] = np.minimum(pump[i:i + ln2],
                                                     1 - 0.18 * np.exp(-np.arange(ln2) / (0.25 * SR)))

    # --- air: wind noise with slow movement, under everything
    t_ = np.arange(n) / SR
    wind = filt(rng.standard_normal(n), lo=400, hi=3000, order=2)
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t_ + rng.random() * 6)
    air.x += np.stack([wind * lfo, np.roll(wind, int(0.023 * SR)) * (1 - lfo * 0.6)]) * 0.035

    # --- hits: reverse swell into them, sub drop and wash on them; risers into energy climbs
    for h in hits:
        th = h["at"]
        soft = h.get("soft", False)
        ln = int((beat * (2 if not soft else 1)) * SR)
        sw = filt(rng.standard_normal(ln), lo=2500, hi=11000, order=2)
        sw *= (np.arange(ln) / ln) ** 2.5
        fx.add(th - ln / SR, np.stack([sw, sw[::-1][::-1] * 0.9]) * (0.35 if not soft else 0.22))
        ln = int(2.5 * SR)
        tt = np.arange(ln) / SR
        if not soft:
            y = sine(55 * (0.55 + 0.45 * np.exp(-tt / 0.4)), ln) * np.exp(-tt / 0.9) * 1.6
            y *= np.minimum(1, tt / 0.002)
            hitbus.add(th, y)
            boom = filt(rng.standard_normal(ln), hi=900) * np.exp(-tt / 0.25) * 0.9
            boom += sine(110 * (1 + 0.8 * np.exp(-tt / 0.03)), ln) * np.exp(-tt / 0.18) * 0.8
            hitbus.add(th, boom)
            fx.add(th, boom * 0.6)
        wash = filt(rng.standard_normal(ln), lo=3000, hi=10000, order=3) * np.exp(-tt / 0.8)
        fx.add(th, np.stack([wash, np.roll(wash, 311)]) * (0.25 if not soft else 0.15))
    for i in range(1, len(secs_)):
        if secs_[i]["energy"] > secs_[i - 1]["energy"]:
            ln = int(min(2 * 4 * beat, starts[i] - starts[i - 1]) * SR)
            x = np.arange(ln) / ln
            nz = rng.standard_normal(ln)
            y = filt(nz, lo=1500, hi=9000, order=2) * x ** 3 * 0.18
            fx.add(starts[i] - ln / SR, np.stack([y, np.roll(y, 173)]))

    # --- delay for the pluck: dotted eighth ping-pong with a darkening feedback
    d = int(0.75 * beat * SR)
    p = pluck.x.copy()
    echo = np.zeros_like(p)
    tap = (p[0] + p[1]) * 0.5
    g = 0.42
    for k in range(1, 7):
        tap = filt(tap, hi=6000 - 600 * k)
        sh = np.zeros(n)
        sh[k * d:] = tap[:n - k * d] if k * d < n else 0
        echo[(k + 1) % 2] += sh * g ** k
    pluck.x = p + echo * 0.9

    # --- vocal lead delay (quarter) for space
    d = int(beat * SR)
    lx = lead.x.copy()
    for k in (1, 2, 3):
        if k * d < n:
            lead.x[k % 2, k * d:] += (lx[0, :n - k * d] + lx[1, :n - k * d]) * 0.5 * 0.35 ** k

    # --- side-chain
    pad.x *= pump
    sub.x *= pump

    # --- reverb: long hall, decorrelated, sends per bus
    irL, irR = M.impulse(float(spec.get("rt60", 4.5)), rng)
    send = pad.x * 0.55 + pluck.x * 0.6 + lead.x * 0.6 + fx.x * 1.0 + drums.x * 0.12 + air.x * 0.5
    mono = send.mean(axis=0)
    wet = np.stack([M.fftconv(send[0] * 0.7 + mono * 0.3, irL), M.fftconv(send[1] * 0.7 + mono * 0.3, irR)])

    dry = pad.x * 0.55 + sub.x * 0.75 + pluck.x * 0.35 + lead.x * 0.42 + drums.x * 0.8 + fx.x * 0.25 + air.x + hitbus.x * 0.8
    x = dry + wet * 0.9
    # width: mid/side, a little more side above 300 Hz
    mid, side = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2
    side = filt(side, lo=250) * 1.35
    x = np.stack([mid + side, mid - side])
    # ending: fade the last 2.5 s to silence
    fl = int(min(2.5, dur) * SR)
    x[:, -fl:] *= np.linspace(1, 0, fl) ** 1.5

    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, "music.wav")
    x /= max(np.sqrt(np.mean(x ** 2)), 1e-9) * 8
    M.write_wav(wav, M.limit(x))
    lufs, _ = M.loudness(wav)
    x *= 10 ** ((-16.0 - lufs) / 20)
    x = M.limit(x)
    M.write_wav(wav, x)
    lufs, pk = M.loudness(wav)
    M.pictures(wav, out_dir)
    info = {"bpm": round(bpm, 2), "beat": beat, "key": spec.get("key", "D major"), "seed": seed,
            "sections": [{"at": a, "start": round(s, 3), "energy": sc["energy"]} for a, s, sc in zip(ats, starts, secs_)],
            "hits": [{"at": h["at"], "soft": h.get("soft", False)} for h in hits], "lufs": lufs, "peak": pk}
    json.dump(info, open(os.path.join(out_dir, "music.json"), "w"), indent=1)
    print(f"aerial, {spec.get('key', 'D major')}, {bpm:.2f} bpm, {dur:.2f} s, seed {seed}: {lufs:.1f} LUFS, peak {pk:.1f} dBFS -> {wav}")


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
    if len(sys.argv) >= 2 and sys.argv[1] == "compose":
        sys.exit("compose through score.py: samples first (score.py sample --styles aerial), the user picks "
                 "one, score.py approve, then score.py compose --approved")
    elif len(sys.argv) >= 4 and sys.argv[1] == "mix":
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

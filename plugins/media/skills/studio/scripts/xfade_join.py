"""Join beat files with a soft transition at every join (no raw cuts), keeping the timeline exact.

    python -I xfade_join.py <joins.json> <out.mkv> [--chunk 12]

joins.json:
  {"handle": 0.5,                       # crossfade length (s), the same at every join
   "items": [{"file": "beats/000.mkv", "dur": 3.0},
             {"file": "beats/001.mkv", "dur": 5.0, "transition": "fade"}, ...]}

`dur` is the beat's length on the timeline. Every file except the last must run `handle` seconds
longer than its `dur`: that tail is the overlap the next beat fades in over. Beat k+1 then starts
at exactly the sum of the `dur`s before it, so voice cues and titles placed on the timeline stay
right, and the output lasts sum(dur) (+ whatever the last file has past its `dur`).

`transition` is how the join into this item looks: any ffmpeg xfade transition (`fade` = dissolve,
the default; `fadeblack` through black for a chapter or the outro; see edit-recipes.md). The sound
crossfades over the same `handle` (equal-power).

Picture and sound are joined in chunks of `--chunk` files (one ffmpeg graph decoding ~100 1080p
files at once runs out of memory), then the chunks are joined the same way. Intermediates are
x264 CRF 14 + PCM; the output is .mkv (x264 + PCM) for the next step to encode once.
"""
import json
import os
import subprocess
import sys
import tempfile


def opt(name, default):
    if name in sys.argv:
        i = sys.argv.index(name)
        v = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return v
    return default


def run(args, log):
    with open(log, "w", encoding="utf-8") as f:
        r = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        print(open(log, encoding="utf-8").read()[-2500:])
        sys.exit(f"xfade_join: ffmpeg failed, see {log}")


def join(items, handle, out, last_keeps_tail, log):
    """items: [{file, dur, transition}]. Every file but the last has dur + handle. The output lasts
    sum(dur), plus the last file's tail when `last_keeps_tail` (a chunk that is not the end)."""
    args = ["ffmpeg", "-y", "-hide_banner"]
    for it in items:
        args += ["-i", it["file"]]
    n = len(items)
    parts = []
    for k, it in enumerate(items):
        keep = it["dur"] + (handle if (k < n - 1 or last_keeps_tail) else 0)
        parts.append(f"[{k}:v]trim=duration={keep:.3f},setpts=PTS-STARTPTS,fps=30,format=yuv420p,settb=1/30[v{k}]")
        parts.append(f"[{k}:a]atrim=duration={keep:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
                     f"aformat=channel_layouts=stereo[a{k}]")
    v, a, t = "v0", "a0", 0.0
    for k in range(1, n):
        t += items[k - 1]["dur"]
        tr = items[k].get("transition", "fade")
        parts.append(f"[{v}][v{k}]xfade=transition={tr}:duration={handle}:offset={t:.3f}[x{k}]")
        parts.append(f"[{a}][a{k}]acrossfade=d={handle}:c1=qsin:c2=qsin[y{k}]")
        v, a = f"x{k}", f"y{k}"
    fc = os.path.join(os.path.dirname(out), os.path.basename(out) + ".fc.txt")
    open(fc, "w", encoding="utf-8").write(";\n".join(parts))
    run(args + ["-/filter_complex", fc, "-map", f"[{v}]", "-map", f"[{a}]", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "14", "-c:a", "pcm_s16le", out], log)


def main():
    chunk = int(opt("--chunk", "12"))
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    out = os.path.abspath(sys.argv[2])
    handle = float(spec.get("handle", 0.5))
    items = spec["items"]
    if len(items) <= chunk:
        join(items, handle, out, False, out + ".log")
        print(out)
        return
    work = tempfile.mkdtemp(prefix="xjoin-", dir=os.path.dirname(out))
    chunks = []
    for c, s in enumerate(range(0, len(items), chunk)):
        grp = items[s:s + chunk]
        f = os.path.join(work, f"c{c:03}.mkv")
        last = s + chunk >= len(items)
        join(grp, handle, f, not last, f + ".log")
        chunks.append({"file": f, "dur": sum(i["dur"] for i in grp),
                       "transition": grp[0].get("transition", "fade")})
        print(f"chunk {c + 1}/{(len(items) + chunk - 1) // chunk}", flush=True)
    join(chunks, handle, out, False, out + ".log")
    for f in os.listdir(work):
        os.remove(os.path.join(work, f))
    os.rmdir(work)
    print(out)


if __name__ == "__main__":
    main()

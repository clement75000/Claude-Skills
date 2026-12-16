"""Narration: neural voice lines from a script, then mixed over a cut with the game sound ducked.

    <venv python> -I narrate.py voices [en-]                        # list voices (locale prefix)
    <venv python> -I narrate.py tts <narration.json> [--out <dir>]   # lines -> <dir>/<id>.mp3, cues.json, .srt
    <venv python> -I narrate.py mix <video> <cues.json> [--out <file>] [--duck 12] [--gain 0]

Venv (once, shared with audio_rec.py): python -m venv out/media/.venv
             out/media/.venv/Scripts/python -m pip install edge-tts pyaudiowpatch

edge-tts uses Microsoft's online neural voices (the text is sent to Microsoft; only the script's
lines are). narration.json:
  {"voice": "en-US-AvaMultilingualNeural", "rate": "-4%", "pitch": "+0Hz",
   "lines": [{"id": "01-hook", "at": 1.5, "text": "..."}, {"id": "02", "after": "01-hook", "gap": 0.6, "text": "..."}]}
  `at` = seconds in the cut; or `after` another line (+ `gap`); with neither, it follows the previous
  line by 0.6 s. A line may set its own voice/rate/pitch.
cues.json: [{id, at, end, dur, file, text}] in cut seconds; warns when two lines overlap.
mix: each line placed at `at`; the cut's own sound ducks under the voice (sidechain, `--duck` dB
deeper), voice loudness-normalised to -16 LUFS; video copied; writes <video>-narrated.mp4.
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def opt(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        val = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return val
    return default


def duration(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


async def tts(script_path, out_dir):
    import edge_tts

    script = json.load(open(script_path, encoding="utf-8"))
    os.makedirs(out_dir, exist_ok=True)
    cues, by_id, prev_end = [], {}, 0.0
    for line in script["lines"]:
        path = os.path.join(out_dir, f"{line['id']}.mp3")
        voice = line.get("voice", script.get("voice", "en-US-AvaMultilingualNeural"))
        comm = edge_tts.Communicate(line["text"], voice, rate=line.get("rate", script.get("rate", "+0%")),
                                    pitch=line.get("pitch", script.get("pitch", "+0Hz")))
        await comm.save(path)
        dur = duration(path)
        if "at" in line:
            at = float(line["at"])
        elif "after" in line:
            at = by_id[line["after"]]["end"] + float(line.get("gap", 0.6))
        else:
            at = prev_end + float(line.get("gap", 0.6)) if cues else 0.0
        cue = {"id": line["id"], "at": round(at, 2), "end": round(at + dur, 2), "dur": round(dur, 2),
               "file": os.path.abspath(path), "text": line["text"]}
        if cues and at < cues[-1]["end"]:
            print(f"WARNING {line['id']} starts at {at:.2f}, before {cues[-1]['id']} ends ({cues[-1]['end']:.2f})")
        cues.append(cue)
        by_id[line["id"]] = cue
        prev_end = cue["end"]
        print(f"{cue['id']:<16} {cue['at']:7.2f} -> {cue['end']:7.2f}  ({dur:.1f} s)  {voice}")
    json.dump(cues, open(os.path.join(out_dir, "cues.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "narration.srt"), "w", encoding="utf-8") as f:
        for i, c in enumerate(cues, 1):
            f.write(f"{i}\n{srt_time(c['at'])} --> {srt_time(c['end'])}\n{c['text']}\n\n")
    words = sum(len(c["text"].split()) for c in cues)
    speech = sum(c["dur"] for c in cues)
    print(f"{len(cues)} lines, {speech:.0f} s of speech, {words / speech * 60:.0f} words/min, ends at {cues[-1]['end']:.1f} s")


def mix(video, cues_path, out, duck_db, gain_db):
    cues = json.load(open(cues_path, encoding="utf-8"))
    has_audio = bool(subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                     "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip())
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", video]
    for c in cues:
        cmd += ["-i", c["file"]]
    parts = []
    for i, c in enumerate(cues, 1):
        ms = int(round(c["at"] * 1000))
        parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{i}]")
    labels = "".join(f"[v{i}]" for i in range(1, len(cues) + 1))
    parts.append(f"{labels}amix=inputs={len(cues)}:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=7,volume={gain_db}dB,apad[voice]")
    if has_audio:
        # Ratio from the duck depth: a threshold low enough that any speech triggers it.
        ratio = min(20, max(2, 10 ** (duck_db / 20)))
        parts.append("[voice]asplit=2[vk][vo]")
        parts.append(f"[0:a]aresample=48000,aformat=channel_layouts=stereo[game]")
        parts.append(f"[game][vk]sidechaincompress=threshold=0.02:ratio={ratio:.1f}:attack=80:release=600[ducked]")
        parts.append("[ducked][vo]amix=inputs=2:normalize=0:duration=first[aout]")
    else:
        parts.append("[voice]anull[aout]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-shortest", out]
    subprocess.run(cmd, check=True)
    print("wrote", out)


if __name__ == "__main__":
    out = opt("--out")
    duck = float(opt("--duck", "12"))
    gain = float(opt("--gain", "0"))
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    mode = sys.argv[1]
    if mode == "voices":
        import edge_tts
        prefix = sys.argv[2] if len(sys.argv) > 2 else "en-"
        for v in asyncio.run(edge_tts.list_voices()):
            if v["ShortName"].startswith(prefix):
                print(v["ShortName"], v["Gender"], ", ".join(v.get("VoiceTag", {}).get("VoicePersonalities", [])))
    elif mode == "tts" and len(sys.argv) == 3:
        asyncio.run(tts(sys.argv[2], out or os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), "narration")))
    elif mode == "mix" and len(sys.argv) == 4:
        mix(sys.argv[2], sys.argv[3], out or os.path.splitext(sys.argv[2])[0] + "-narrated.mp4", duck, gain)
    else:
        sys.exit(__doc__)

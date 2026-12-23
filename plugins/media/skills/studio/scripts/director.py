"""Shot Director, driven from outside: plays a shot list in MSFS and (optionally) films it.

    python -I director.py <shotlist.json> [--record] [--dry-run]

The shot list (see shotlist.example.json):
  {
    "project": "out/media/<name>",                # everything goes in here (repo-relative or absolute)
    "takesDir": "<dir of take JSON files>",       # default <project>/takes (presets.mjs writes them)
    "outputIdx": 0, "audioDevice": "Speakers",    # --record: monitor and loopback device
    "leadSec": 3, "gapSec": 3,                    # recorded before the first shot / between shots
    "shots": [
      {"name": "intro-orbit", "take": "gate-orbit"},
      {"name": "roll", "take": "takeoff-chase", "waitWhen": true, "maxWaitSec": 900},
      {"name": "hold", "take": "fixed-cuts", "holdSec": 4, "maxDistanceM": 600}
    ]
  }

With "pilot": "<dir>" in the shot list (the --out folder of sim-pilot's pilot.py), a shot can also have
  "cue": "rotate", "delaySec": 1    wait for that cue from the pilot (one that came earlier counts,
                                    and several shots may use the same one), then this much longer;
                                    skipped when that moment is more than 2 s gone
  "stable": true                    wait until the pilot reports the aircraft steady
and its log entry gets "flight": the worst bank/pitch rates, g and lowest frame rate during the shot,
and "steady": the share of the shot the pilot called steady.

A shot from the pilot's seat, with a head that moves (sim-pilot's head.py), has no take:
  {"name": "roll-cockpit", "sec": 14, "head": {"aircraft": "c172", "looks": [{"at": 3, "look": "panel"}]}}
  (head.py's docstring lists the looks; "strength" and "scan": false are passed on to it)

For each shot: wait (waitWhen) until the aircraft matches the take's `when` (ground/air, ground
speed, aircraft type), send `play` to the "ShotDirector.Command" client data area, see it start in
"ShotDirector.Status", wait for it to end, and log it. Client data gets no reply: a take that never
shows as playing within 4 s was refused (the module's shot-director.log says why).

Files are named after the shot list (`"name"`, default the shot list's file name), so each pass
keeps its own: <project>/logs/<name>.shots.jsonl, one line per shot:
  {name, take, t0, t1, reason, aircraft, onGround, groundSpeedKt}
  t0/t1 = seconds into raw/<name>.mp4 (with --record) or into the run; reason = finished | stopped
  | viewPicked | notShown | replaced | error | outOfRing | refused | skipped (when never met).
With --record: raw/<name>.mkv (ddagrab + NVENC, above-normal priority, no mouse), raw/<name>.wav
(audio_rec.py, if the venv out/media/.venv exists), muxed to raw/<name>.mp4.

It never touches the aircraft. It moves the camera through Shot Director, or head.py for a head shot. Stop early with
Ctrl+C: the take in progress is stopped and the recording closed properly.
"""
import ctypes as C
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

def find_simconnect():
    """SimConnect.dll: SIMCONNECT_DLL, else under MSFS_SDK, else the SDK's default install folders."""
    if os.environ.get("SIMCONNECT_DLL"):
        return os.environ["SIMCONNECT_DLL"]
    roots = [os.environ.get("MSFS_SDK"), os.environ.get("MSFS2024_SDK")]
    roots += [os.path.join(d + "\\", n) for d in ("C:", "D:") for n in ("MSFS SDK", "MSFS 2024 SDK")]
    for root in filter(None, roots):
        p = os.path.join(root, "SimConnect SDK", "lib", "SimConnect.dll")
        if os.path.isfile(p):
            return p
    sys.exit("SimConnect.dll not found: set SIMCONNECT_DLL, or MSFS_SDK to the SDK folder.")


HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("MEDIA_REPO") or os.getcwd()  # run from the Shot Director checkout
AUDIO_PY = os.environ.get("MEDIA_VENV_PY") or os.path.join(REPO, "out", "media", ".venv", "Scripts", "python.exe")
AREA = 8192
CD_COMMAND, CD_STATUS, DEF_AREA, REQ_STATUS = 1, 2, 10, 3

args = [a for a in sys.argv[1:] if not a.startswith("--")]
RECORD = "--record" in sys.argv
DRY = "--dry-run" in sys.argv
if len(args) != 1:
    sys.exit(__doc__)
plan = json.load(open(args[0], encoding="utf-8"))
project = plan["project"]
if not os.path.isabs(project):
    project = os.path.join(REPO, project)
name = plan.get("name") or os.path.splitext(os.path.basename(args[0]))[0]
takes_dir = plan.get("takesDir") or os.path.join(project, "takes")
os.makedirs(os.path.join(project, "logs"), exist_ok=True)
os.makedirs(os.path.join(project, "raw"), exist_ok=True)


def load_take(ref):
    path = ref if ref.endswith(".json") else os.path.join(takes_dir, f"{ref}.json")
    if not os.path.exists(path):  # sim-pilot's large-scale takes, by name
        own = os.path.join(HERE, "..", "..", "sim-pilot", "takes", f"{ref}.json")
        path = own if os.path.exists(own) else path
    if not os.path.exists(path) and not ref.endswith(".json"):
        # A preset id: export it from the repo's take-format package.
        subprocess.run(["node", os.path.join(HERE, "presets.mjs"), takes_dir, ref], check=True,
                       stdout=subprocess.DEVNULL)
    return json.load(open(path, encoding="utf-8"))


HEAD = os.path.join(HERE, "..", "..", "sim-pilot", "scripts", "head.py")
shots = plan["shots"]
for s in shots:
    if "head" in s:
        s["_take"] = {"id": "head", "when": s.get("when", {}), "shots": [{"durationSec": s["sec"]}]}
        continue
    s["_take"] = load_take(s["take"])
    text = json.dumps({"v": 1, "id": 0, "op": "play", "take": s["_take"]}, separators=(",", ":"))
    if len(text.encode()) >= AREA:
        sys.exit(f"{s['name']}: take too large for client data ({len(text.encode())} B)")
if DRY:
    for s in shots:
        t = s["_take"]
        print(s["name"], t["id"], sum(x["durationSec"] for x in t["shots"]), "s", json.dumps(t["when"]))
    sys.exit(0)

dll = C.WinDLL(find_simconnect())
h = C.c_void_p()
if dll.SimConnect_Open(C.byref(h), b"Media director", None, 0, None, 0) != 0:
    sys.exit("SimConnect_Open failed: is MSFS running?")
dll.SimConnect_MapClientDataNameToID(h, b"ShotDirector.Command", CD_COMMAND)
dll.SimConnect_MapClientDataNameToID(h, b"ShotDirector.Status", CD_STATUS)
dll.SimConnect_AddToClientDataDefinition(h, DEF_AREA, 0, AREA, C.c_float(0), C.c_uint32(0xFFFFFFFF))
dll.SimConnect_RequestClientData(h, CD_STATUS, REQ_STATUS, DEF_AREA, 3, 0, 0, 0, 0)  # ON_SET

t0 = time.time()
status = {}
cmd_id = [1000]


def now():
    return time.time() - t0


def log(*a):
    print(f"{now():7.1f}", *a, flush=True)


def pump(seconds):
    """Reads SimConnect messages for `seconds`, keeping the latest status."""
    global status
    end = time.time() + seconds
    pp, cb = C.c_void_p(), C.c_uint32()
    while time.time() < end:
        if dll.SimConnect_GetNextDispatch(h, C.byref(pp), C.byref(cb)) != 0:
            time.sleep(0.02)
            continue
        raw = C.string_at(pp, cb.value)
        rid = int.from_bytes(raw[8:12], "little")
        if rid == 1:
            log("SimConnect exception", int.from_bytes(raw[12:16], "little"))
        elif rid == 3:
            sys.exit("the simulator closed")
        elif rid == 16:
            text = raw[40:].split(b"\0")[0].decode(errors="replace")
            try:
                status = json.loads(text)
            except ValueError:
                pass


def send(cmd):
    cmd_id[0] += 1
    text = json.dumps({"v": 1, "id": cmd_id[0], **cmd}, separators=(",", ":")).encode()
    dll.SimConnect_SetClientData(h, CD_COMMAND, DEF_AREA, 0, 0, AREA, C.create_string_buffer(text, AREA))


# The pilot (sim-pilot's pilot.jsonl) --------------------------------------------------------------
pilot_path = os.path.join(REPO, plan["pilot"], "pilot.jsonl") if plan.get("pilot") else None
pilot_pos = os.path.getsize(pilot_path) if pilot_path and os.path.exists(pilot_path) else 0
pilot_cues, pilot_states = [], []


def read_pilot():
    """New lines of the pilot's log: cues not used yet, and its states."""
    global pilot_pos
    if not pilot_path or not os.path.exists(pilot_path):
        return
    with open(pilot_path, "rb") as f:
        f.seek(pilot_pos)
        data = f.read()
    end = data.rfind(b"\n") + 1  # a line may be half written
    pilot_pos += end
    for line in data[:end].splitlines():
        rec = json.loads(line)
        if "cue" in rec:
            pilot_cues.append(rec)
        elif "stable" in rec:
            pilot_states.append(rec)


def pilot_over():
    return any(c["cue"] == "plan-end" or c["cue"].startswith("abort-") for c in pilot_cues)


def wait_pilot(s):
    """Waits for the shot's cue and a steady aircraft. False: they never came."""
    deadline = time.time() + s.get("maxWaitSec", 600)
    if s.get("cue"):
        while True:
            read_pilot()
            hit = next((c for c in reversed(pilot_cues) if c["cue"] == s["cue"]), None)
            if hit is not None:
                at = hit["t"] + s.get("delaySec", 0)
                if at < time.time() - 2:
                    log(s["name"], f"too late: its moment was {time.time() - at:.0f} s ago")
                    return False
                pump(max(0.0, at - time.time()))
                break
            if pilot_over() or time.time() > deadline:
                return False
            pump(0.05)
    while s.get("stable"):
        read_pilot()
        if pilot_states and pilot_states[-1]["stable"] and time.time() - pilot_states[-1]["t"] < 2:
            break
        if pilot_over() or time.time() > deadline:
            return False
        pump(0.1)
    return True


def flight_during(a, b):
    """What the aircraft did between two times (epoch seconds)."""
    read_pilot()
    r = [x for x in pilot_states if a <= x["t"] <= b]
    if not r:
        return {}
    return {"steady": round(sum(x["stable"] for x in r) / len(r), 2),
            "flight": {"pitchRate": max(abs(x["rates"][0]) for x in r), "bankRate": max(abs(x["rates"][1]) for x in r),
                       "gMin": min(x["g"] for x in r), "gMax": max(x["g"] for x in r), "fpsMin": min(x["fps"] for x in r)}}


def matches(when):
    a = status.get("aircraft") or {}
    if not a:
        return False
    if "onGround" in when and bool(a.get("onGround")) != when["onGround"]:
        return False
    gs = a.get("groundSpeedKt", 0)
    if gs < when.get("minGroundSpeedKt", 0) or gs > when.get("maxGroundSpeedKt", 1e9):
        return False
    types = when.get("aircraft")
    return not types or a.get("model") in types


# Recording -----------------------------------------------------------------------------------
video = audio = None
video_start = audio_start = None
deadline = time.time() + 90  # the simulator can go silent for a minute: don't film that
while not status and time.time() < deadline:
    pump(0.5)
raw = os.path.join(project, "raw")
if RECORD:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    grab = f"ddagrab=output_idx={plan.get('outputIdx', 0)}:framerate=30:draw_mouse=0"
    video = subprocess.Popen(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", grab,
         "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "21", "-bf", "0", os.path.join(raw, f"{name}.mkv")],
        stdin=subprocess.PIPE, creationflags=0x8000)  # ABOVE_NORMAL_PRIORITY_CLASS
    video_start = time.time()
    rec = os.path.join(HERE, "audio_rec.py")
    if os.path.exists(AUDIO_PY) and os.path.exists(rec):
        audio = subprocess.Popen([AUDIO_PY, "-I", rec, os.path.join(raw, f"{name}.wav"),
                                  plan.get("audioDevice", "Speakers")],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        def read_audio():  # "audio-start <epoch ms>" comes with the first sound, maybe late
            global audio_start
            for line in audio.stdout:
                if line.startswith("audio-start "):
                    audio_start = int(line.split()[1]) / 1000
                elif line.startswith("audio-stats "):
                    log("sound:", line.strip())

        threading.Thread(target=read_audio, daemon=True).start()
    else:
        log("no venv with pyaudiowpatch at out/media/.venv: recording picture only")
    t0 = video_start  # shot times = seconds into the video


def stop_recording():
    if not RECORD:
        return
    for p in (video, audio):
        if p and p.poll() is None:
            p.stdin.write(b"q" if p is video else "q\n")
            p.stdin.close()
    for p in (video, audio):
        if p:
            p.wait(timeout=60)
    mkv, wav, mp4 = (os.path.join(raw, f"{name}.{x}") for x in ("mkv", "wav", "mp4"))
    cmd = [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", mkv]
    if audio and os.path.exists(wav):
        offset = (audio_start - video_start) if audio_start else 0
        cmd += ["-itsoffset", f"{offset:.3f}", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "copy", mp4]
    subprocess.run(cmd, check=True)
    log("recorded", mp4)
    if audio and os.path.exists(wav):
        warn_if_silent(wav)


def warn_if_silent(wav):
    """A capture can run without an error and hear nothing (the simulator restarted on another
    output, or muted): say so now, while the pass can still be flown again."""
    r = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostdin", "-i", wav,
                        "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
    if m and float(m.group(1)) < -60:
        log(f"SILENT: the sound peaks at {m.group(1)} dB. Check the simulator's output device and "
            "volume against audioDevice, then record this pass again")


# The shots ------------------------------------------------------------------------------------
out = open(os.path.join(project, "logs", f"{name}.shots.jsonl"), "a", encoding="utf-8")
pump(2)
if not status:
    log("no status from Shot Director: is the module installed and a flight loaded?")
a = status.get("aircraft") or {}
log("aircraft", a.get("title"), a.get("model"))
try:
    pump(plan.get("leadSec", 3))
    for s in shots:
        take = s["_take"]
        a = status.get("aircraft") or {}
        entry = {"name": s["name"], "take": take["id"], "aircraft": a.get("title")}
        if not wait_pilot(s):
            log(s["name"], "skipped: its cue never came")
            out.write(json.dumps({**entry, "reason": "skipped"}) + "\n"); out.flush()
            continue
        if not matches(take["when"]):
            if not s.get("waitWhen"):
                log(s["name"], "skipped: aircraft not in", json.dumps(take["when"]))
                out.write(json.dumps({**entry, "reason": "skipped"}) + "\n"); out.flush()
                continue
            log(s["name"], "waiting for", json.dumps(take["when"]))
            deadline = time.time() + s.get("maxWaitSec", 600)
            while not matches(take["when"]) and time.time() < deadline:
                pump(0.5)
            if not matches(take["when"]):
                log(s["name"], "skipped: never met")
                out.write(json.dumps({**entry, "reason": "skipped"}) + "\n"); out.flush()
                continue
        if "head" in s:
            started = now()
            log(s["name"], "playing head")
            p = subprocess.Popen([sys.executable, "-B", "-I", HEAD, "--aircraft", s["head"]["aircraft"],
                                  "--sec", str(s["sec"]), "--looks", json.dumps(s["head"].get("looks", [])),
                                  "--strength", str(s["head"].get("strength", 1.0))]
                                 + ([] if s["head"].get("scan", True) else ["--no-scan"]),
                                 stdout=subprocess.DEVNULL)
            while p.poll() is None:
                pump(0.1)
            ended = now()
            a = status.get("aircraft") or {}
            entry.update(t0=round(started, 2), t1=round(ended, 2), reason="error" if p.returncode else "finished",
                         onGround=a.get("onGround"), groundSpeedKt=round(a.get("groundSpeedKt", 0)),
                         **flight_during(t0 + started, t0 + ended))
            log(s["name"], "ended", entry["reason"], f"{ended - started:.1f} s")
            out.write(json.dumps(entry) + "\n"); out.flush()
            pump(plan.get("gapSec", 3))
            continue
        cmd = {"op": "play", "take": take}
        for k in ("holdSec", "maxDistanceM"):
            if k in s:
                cmd[k] = s[k]
        send(cmd)
        started = None
        deadline = time.time() + 4
        while time.time() < deadline and not started:
            pump(0.1)
            p = status.get("playing")
            if p and p.get("takeId") == take["id"]:
                started = now()
        if started is None:
            log(s["name"], "refused (see shot-director.log)")
            out.write(json.dumps({**entry, "reason": "refused"}) + "\n"); out.flush()
            continue
        log(s["name"], "playing", take["id"])
        length = sum(x["durationSec"] for x in take["shots"]) + s.get("holdSec", 0)
        deadline = time.time() + length * 3 + 30
        while time.time() < deadline:
            pump(0.1)
            p = status.get("playing")
            if not p or p.get("takeId") != take["id"]:
                break
        ended = now()
        last = status.get("last") or {}
        a = status.get("aircraft") or {}
        entry.update(t0=round(started, 2), t1=round(ended, 2), reason=last.get("reason", "?"),
                     onGround=a.get("onGround"), groundSpeedKt=round(a.get("groundSpeedKt", 0)),
                     **flight_during(t0 + started, t0 + ended))
        log(s["name"], "ended", entry["reason"], f"{ended - started:.1f} s")
        out.write(json.dumps(entry) + "\n"); out.flush()
        pump(plan.get("gapSec", 3))
except KeyboardInterrupt:
    send({"op": "stop"})
    log("interrupted: take stopped")
finally:
    out.close()
    stop_recording()
    dll.SimConnect_Close(h)

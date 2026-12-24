"""Music and sound effects the user downloads for a scenario: what to look for, what arrived, and where it goes in a cut.

    python -I sounds.py list <scenario.json>                       writes sounds.md beside it: what to search, for the user
    python -I sounds.py scan <scenario.json>                       what is in the folder, and which requests are ready
    python -I sounds.py assign <scenario.json> <id> <file> --licence standard|cc-by|cc0|own [--credit "text"]
    python -I sounds.py skip <scenario.json> <id>                  the user does without it
    python -I sounds.py place <scenario.json> <timeline.json> --out <sfx.json>    effects in cut time, for `aerial.py mix --sfx`

The files go in in/media in the repository you run it from (MEDIA_IN overrides), under the names YouTube gives them.
The YouTube Audio Library has no API and needs the user's sign-in: only the user can search it and download.

scenario.json:
  "sounds": [
    {"id": "music", "kind": "music", "why": "what it does for the story", "search": ["cinematic", "desert"],
     "filters": {"genre": "Cinematic", "mood": "Dramatic"}, "length": [120, 300], "listen": "a slow build, no vocals"},
    {"id": "canyon-wind", "kind": "effect", "role": "ambience", "why": "…", "search": ["wind", "desert wind"],
     "filters": {"category": "Weather"}, "length": [20, 180], "use": [{"shot": "canyon-wide", "at": 0, "for": 8}]}]
  role: "ambience" (low, looped, to the end of its shot unless `for`) or "accent" (default: played once).
  use: `at` seconds into the shot, `for` seconds, `from` seconds into the file, `gain` dB more or less, `dip` dB the music steps back.
  Once chosen, a sound has "file", "licence" and, for cc-by, "credit"; or "skip": true.

place reads the shot names of the cut's timeline ("beats" or "clips", each with "shot", "at", "dur"). An accent plays the first
time its shot comes; an ambience each time, running on over neighbouring shots that share it. A sound whose shot is not in the
cut is left out.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

AUDIO = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus")
LICENCES = ("standard", "cc-by", "cc0", "own")
KINDS, ROLES = ("music", "effect"), ("accent", "ambience")
LEDGER = "sounds.json"  # the licences of the files, kept beside them for the next flights
COMMON = {"the", "and", "for", "with", "sound", "sounds", "effect", "music"}
number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)


class SoundError(Exception):
    pass


def folder(repo="."):
    return os.path.abspath(os.environ.get("MEDIA_IN") or os.path.join(repo, "in", "media"))


# The requests ---------------------------------------------------------------------------------------

def requests(scenario):
    got = scenario.get("sounds")
    return [s for s in got if isinstance(s, dict)] if isinstance(got, list) else []


def uses(sound):
    got = sound.get("use")
    return [u for u in got if isinstance(u, dict)] if isinstance(got, list) else []


def sound_problems(scenario):
    """What is wrong in the `sounds` of a scenario. None at all is not a problem."""
    if "sounds" not in scenario:
        return []
    if not isinstance(scenario["sounds"], list) or len(requests(scenario)) != len(scenario["sounds"]):
        return ["sounds should be a list of requests"]
    bad, seen, music = [], set(), 0
    shots = [s.get("name") for s in scenario.get("shots") or [] if isinstance(s, dict)]
    for n, s in enumerate(scenario["sounds"]):
        name = s.get("id")
        if not name or not isinstance(name, str):
            bad.append(f"sound {n + 1} has no id")
            continue
        if name in seen:
            bad.append(f"sound {name!r} is there twice")
        seen.add(name)
        if s.get("kind") not in KINDS:
            bad.append(f"sound {name!r}: kind is music or effect")
        if s.get("role", "accent") not in ROLES:
            bad.append(f"sound {name!r}: role is accent or ambience")
        words = s.get("search")
        if not (isinstance(words, list) and words and all(isinstance(w, str) and w.strip() for w in words)):
            bad.append(f"sound {name!r} has no search words")
        size = s.get("length")
        if size is not None and not (isinstance(size, list) and len(size) == 2 and all(map(number, size)) and 0 <= size[0] <= size[1]):
            bad.append(f"sound {name!r}: length is [shortest, longest] in seconds")
        if s.get("skip"):
            continue
        if s.get("licence") is not None and s["licence"] not in LICENCES:
            bad.append(f"sound {name!r}: licence is one of {', '.join(LICENCES)}")
        if s.get("kind") == "music":
            music += 1
            continue
        if not uses(s):
            bad.append(f"sound {name!r} is used in no shot")
        for u in uses(s):
            if u.get("shot") not in shots:
                bad.append(f"sound {name!r} is for {u.get('shot')!r}, which is not in the shot list")
            if any(k in u and not number(u[k]) for k in ("at", "for", "from", "gain", "dip")):
                bad.append(f"sound {name!r}: at, for, from, gain and dip are numbers")
    if music > 1:
        bad.append("more than one music track: a film has one, fitted to each cut")
    return bad


def state(sound, names):
    """ready | skipped | missing (chosen, but not in the folder) | licence (chosen, its licence not said) | wanted"""
    if sound.get("skip"):
        return "skipped"
    if not sound.get("file"):
        return "wanted"
    if sound["file"] not in names:
        return "missing"
    if sound.get("licence") not in LICENCES or (sound["licence"] == "cc-by" and not str(sound.get("credit") or "").strip()):
        return "licence"
    return "ready"


# The files ------------------------------------------------------------------------------------------

_seconds = {}


def seconds(path):
    """The length of a sound, or None when ffprobe can't tell."""
    try:
        info = os.stat(path)
    except OSError:
        return None
    key = (path, info.st_size, info.st_mtime)
    if key not in _seconds:
        try:
            more = {"creationflags": 0x08000000} if os.name == "nt" else {}  # no window
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                               capture_output=True, text=True, timeout=20, **more)
            _seconds[key] = round(float(r.stdout.strip()), 2)
        except FileNotFoundError:
            return None  # no ffprobe yet
        except (OSError, ValueError, subprocess.TimeoutExpired):
            _seconds[key] = None  # still downloading, or not a sound
    return _seconds[key]


def ledger(where):
    try:
        with open(os.path.join(where, LEDGER), encoding="utf-8") as f:
            got = json.load(f)
        return {k: v for k, v in got.items() if isinstance(v, dict)}
    except (OSError, ValueError, AttributeError):
        return {}


def files(where):
    """The sounds in the folder, newest first, with the licence an earlier flight gave them."""
    known, out = ledger(where), []
    for name in os.listdir(where) if os.path.isdir(where) else []:
        path = os.path.join(where, name)
        if name.lower().endswith(AUDIO) and os.path.isfile(path):
            old = known.get(name, {})
            out.append({"name": name, "title": os.path.splitext(name)[0], "seconds": seconds(path), "at": os.path.getmtime(path),
                        "kind": old.get("kind"), "licence": old.get("licence"), "credit": old.get("credit")})
    return sorted(out, key=lambda f: -f["at"])


def words(text):
    """Its words, a plural counted as its singular."""
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in COMMON}


def suggest(sound, found):
    """The files that may answer a request, the likeliest first: a hint from the title and the length, never a choice."""
    asked = words(" ".join([*(w for w in sound.get("search") or [] if isinstance(w, str)), str(sound.get("id") or "").replace("-", " ")]))
    size, out = sound.get("length"), []
    for f in found:
        if f["kind"] and f["kind"] != sound.get("kind"):
            continue
        score = len(asked & words(f["title"]))
        fits = bool(f["seconds"] and isinstance(size, list) and len(size) == 2 and size[0] <= f["seconds"] <= size[1])
        if score or (sound.get("kind") == "music" and fits):
            out.append((score + 0.5 * fits, f["name"]))
    return [n for _, n in sorted(out, key=lambda x: -x[0])][:5]


def keep_licences(scenario, where):
    """Notes the licences said in this scenario beside the files, so a later flight can use them again."""
    known, names = ledger(where), {f["name"] for f in files(where)}
    new = dict(known)
    for s in requests(scenario):
        if state(s, names) == "ready":
            new[s["file"]] = {k: s[k] for k in ("kind", "licence", "credit") if s.get(k)}
    if new != known:
        write(os.path.join(where, LEDGER), new)


# Reading and writing --------------------------------------------------------------------------------

def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def write(path, data):
    """Whole or not at all: the Sim Pilot app may be reading it."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def change(path, name, **new):
    """Sets keys of one request (None removes one). Everything else in the file stays."""
    scenario = read(path)
    sound = next((s for s in requests(scenario) if s.get("id") == name), None)
    if not sound:
        raise SoundError(f"no sound {name!r} (there are: {', '.join(str(s.get('id')) for s in requests(scenario)) or 'none'})")
    for k, v in new.items():
        if v is None:
            sound.pop(k, None)
        else:
            sound[k] = v
    write(path, scenario)
    return scenario


def assign(path, name, file, licence, credit, where):
    if file not in {f["name"] for f in files(where)}:
        raise SoundError(f"no sound file {file!r} in {where}")
    old = ledger(where).get(file, {})
    licence, credit = licence or old.get("licence"), credit or old.get("credit")
    if licence not in LICENCES:
        raise SoundError(f"--licence {' | '.join(LICENCES)}: as YouTube Studio shows it")
    if licence == "cc-by" and not credit:
        raise SoundError("a CC BY sound needs --credit: the attribution text Studio gives")
    keep_licences(change(path, name, file=file, licence=licence, credit=credit if licence == "cc-by" else None, skip=None), where)


# For the user ---------------------------------------------------------------------------------------

def clock(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def shopping_list(scenario, where):
    """sounds.md: what to look for, in plain words."""
    found = files(where)
    names = {f["name"] for f in found}
    out = [f"# Sounds for {scenario.get('name') or scenario.get('slug') or 'this flight'}", "",
           "Find these in the YouTube Audio Library (YouTube Studio, **Audio library**), or skip the ones you don't want.", "",
           f"1. Download into `{where}`. Keep the names YouTube gives the files.",
           "2. Search in English: the titles are in English, whatever language Studio is in.",
           "3. For music, filter on **Attribution not required**. For any other track, copy the attribution text Studio shows.", ""]
    for s in requests(scenario):
        now = state(s, names)
        out += [f"## {s.get('id')}" + {"ready": " (ready)", "skipped": " (skipped)"}.get(now, ""), ""]
        if now == "ready":
            out += [f"`{s['file']}`", ""]
            continue
        if now == "skipped":
            continue
        out.append(f"- **Tab:** {'Music' if s.get('kind') == 'music' else 'Sound effects'}")
        out.append("- **Search:** " + ", then ".join(f"`{w}`" for w in s.get("search") or []))
        if isinstance(s.get("filters"), dict) and s["filters"]:
            out.append("- **Filters:** " + ", ".join(f"{k}: {v}" for k, v in s["filters"].items()))
        if isinstance(s.get("length"), list) and len(s["length"]) == 2:
            out.append(f"- **Length:** {clock(s['length'][0])} to {clock(s['length'][1])}")
        if s.get("why"):
            out.append(f"- **What for:** {s['why']}")
        if s.get("listen"):
            out.append(f"- **Listen for:** {s['listen']}")
        shots = list(dict.fromkeys(str(u.get("shot")) for u in uses(s)))
        out.append("- **Heard in:** " + (", ".join(shots) if shots else "the whole film and the Shorts"))
        again = suggest(s, found)
        if again:
            out.append("- **Already in the folder, may do:** " + ", ".join(f"`{n}`" for n in again))
        out.append("")
    return "\n".join(out)


# In a cut -------------------------------------------------------------------------------------------

def place(scenario, timeline, where):
    """(cues, left out, credits). The cues are in cut time, in the order they play."""
    parts = timeline.get("beats") or timeline.get("clips") or []
    if not any(p.get("shot") for p in parts):
        raise SoundError("no shot names in this timeline: each of its beats or clips needs \"shot\", as in scenario.json")
    names, cues, left, credits = {f["name"] for f in files(where)}, [], [], []
    for s in requests(scenario):
        now = state(s, names)
        if now == "skipped":
            continue
        if now != "ready":
            raise SoundError(f"sound {s.get('id')!r} is not ready ({now}): assign its file, or skip it")
        if s.get("kind") == "music":
            continue
        mine, ambience = [], s.get("role") == "ambience"
        for u in uses(s):
            here = [p for p in parts if p.get("shot") == u.get("shot")]
            for p in here if ambience else here[:1]:
                offset = u.get("at", 0)
                last = u.get("for") or (p["dur"] - offset if ambience else None)
                if offset >= p["dur"] or (last is not None and last <= 0):
                    left.append(f"{s['id']}: {u['shot']} ends before second {offset:g}")
                    continue
                if ambience:
                    last = min(last, p["dur"] - offset)
                mine.append({"id": s["id"], "file": os.path.join(where, s["file"]), "role": s.get("role", "accent"), "at": round(p["at"] + offset, 3),
                             "for": last if last is None else round(last, 3), "from": u.get("from", 0), "gain": u.get("gain", 0), "dip": u.get("dip", 0)})
        mine.sort(key=lambda c: c["at"])
        joined = []
        for c in mine:
            before = joined[-1] if joined else None
            if ambience and before and c["at"] - (before["at"] + before["for"]) < 0.1 and c["gain"] == before["gain"] and c["dip"] == before["dip"]:
                before["for"] = round(max(before["for"], c["at"] + c["for"] - before["at"]), 3)
            else:
                joined.append(c)
        if not mine:
            left.append(f"{s['id']}: its shots are not in this cut")
        elif s.get("licence") == "cc-by":
            credits.append(s["credit"])
        cues += joined
    return sorted(cues, key=lambda c: c["at"]), left, credits


def main():
    args = sys.argv[1:]

    def opt(name):
        if name not in args:
            return None
        i = args.index(name)
        if i + 1 >= len(args):
            raise SoundError(f"{name} needs a value")
        v = args[i + 1]
        del args[i:i + 2]
        return v

    licence, credit, out = opt("--licence"), opt("--credit"), opt("--out")
    where, cmd = folder(), args[0] if args else None
    sizes = {"list": 2, "scan": 2, "assign": 4, "skip": 3, "place": 3}
    if len(args) != sizes.get(cmd):
        sys.exit(__doc__)
    os.makedirs(where, exist_ok=True)
    if cmd == "assign":
        assign(args[1], args[2], args[3], licence, credit, where)
        print(f"{args[2]}: {args[3]}")
        return
    if cmd == "skip":
        change(args[1], args[2], skip=True)
        print(f"{args[2]}: skipped")
        return
    scenario = read(args[1])
    bad = sound_problems(scenario)
    if bad:
        raise SoundError("\n".join(bad))
    if cmd == "list":
        if not requests(scenario):
            raise SoundError("the scenario asks for no sounds")
        path, text = os.path.join(os.path.dirname(os.path.abspath(args[1])), "sounds.md"), shopping_list(scenario, where)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(text)
        print("->", path)
    elif cmd == "scan":
        keep_licences(scenario, where)
        found = files(where)
        names, used = {f["name"] for f in found}, {s.get("file") for s in requests(scenario)}
        print(f"{where}: {len(found)} files")
        for f in found:
            print(f"  {f['name']}  {'?' if f['seconds'] is None else clock(f['seconds'])}  {f['licence'] or 'licence not said'}"
                  + ("" if f["name"] in used else "  (not used here)"))
        open_ = 0
        for s in requests(scenario):
            now = state(s, names)
            open_ += now not in ("ready", "skipped")
            may = suggest(s, found) if now in ("wanted", "missing") else []
            print(f"{now:8} {s['id']}" + (f": {s['file']}" if s.get("file") else "") + (f"  may be: {', '.join(may)}" if may else ""))
        print(f"{open_} still open" if open_ else "all settled")
    else:
        if not out:
            raise SoundError("--out <sfx.json>")
        cues, left, credits = place(scenario, read(args[2]), where)
        write(out, cues)
        for c in cues:
            print(f"{c['at']:8.2f} s  {c['id']} ({c['role']})" + (f" for {c['for']:g} s" if c["for"] else ""))
        for x in left:
            print("left out:", x)
        for x in credits:
            print("credit:", x)
        print("->", out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (SoundError, OSError, ValueError) as e:
        sys.exit(str(e))

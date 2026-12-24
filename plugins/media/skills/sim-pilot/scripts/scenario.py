"""Keeps scenarios possible and different from each other. Claude invents them; this checks them.

    python -I scenario.py inventory [words]        installed aircraft (title, type) and detailed airports
    python -I scenario.py history                  what was already filmed, and which axes are worn out
    python -I scenario.py check <scenario.json>    can it be flown, and is it new enough? (exit 1 if not)
    python -I scenario.py remember <scenario.json> adds it to the history, once it is filmed

The history is out/media/scenarios.jsonl in the repository you run it from (MEDIA_LEDGER overrides).
`check` reads runways from the running simulator, and ground heights from open-meteo.com (it sends
route coordinates only). Without the simulator or the network it says what it could not check.
"""
import glob
import json
import math
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import FT, Sim, SimError, along, bearing_dist, runway_ends
from sounds import sound_problems

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.environ.get("MEDIA_LEDGER") or os.path.join("out", "media", "scenarios.jsonl")
AXES = ("terrain", "light", "weather", "story", "season")
BEATS = ("promise", "world", "effort", "turn", "payoff")
MIN_TAKES, MIN_EPIC = 14, 5
RECENT = 8  # how far back a scenario must differ


# History ------------------------------------------------------------------------------------------

def ledger(path=None):
    path = path or LEDGER
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def remember(scenario, path=None):
    path = path or LEDGER
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    keep = {k: scenario[k] for k in ("slug", "title", "aircraft", "place", "axes", "premise", "date") if k in scenario}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(keep, ensure_ascii=False) + "\n")


def too_close(new, past):
    """Why it repeats a recent scenario; empty when it is new enough.

    Against each of the last few: a different place (100 km) and at least three of the axes and the
    aircraft changed. Against the very last one, the aircraft or the story must also change."""
    why = []
    for i, old in enumerate(reversed(past[-RECENT:])):
        km = bearing_dist(old["place"]["lat"], old["place"]["lon"], new["place"]["lat"], new["place"]["lon"])[1] / 1000
        if km < 100:
            why.append(f"same place as {old['slug']} ({km:.0f} km away)")
        changed = [a for a in AXES if old["axes"].get(a) != new["axes"].get(a)]
        if old["aircraft"] != new["aircraft"]:
            changed.append("aircraft")
        if len(changed) < 3:
            why.append(f"too much like {old['slug']}: only {', '.join(changed) or 'nothing'} changed")
        if i == 0 and "aircraft" not in changed and "story" not in changed:
            why.append(f"same aircraft and same story as the last one, {old['slug']}")
    return why


# What is installed ----------------------------------------------------------------------------------

def package_roots():
    if os.environ.get("MSFS_PACKAGES"):
        return [os.environ["MSFS_PACKAGES"]]
    found = []
    for cfg in (os.path.expandvars(r"%APPDATA%\Microsoft Flight Simulator\UserCfg.opt"),
                os.path.expandvars(r"%LOCALAPPDATA%\Packages\Microsoft.FlightSimulator_8wekyb3d8bbwe\LocalCache\UserCfg.opt")):
        if os.path.exists(cfg):
            with open(cfg, encoding="utf-8", errors="replace") as f:
                m = re.search(r'InstalledPackagesPath\s+"([^"]+)"', f.read())
            if m:
                found.append(m.group(1))
    return found


def aircraft():
    """[(title, icao type, package)] of every aircraft one can fly here."""
    out = []
    for root in package_roots():
        for cfg in glob.glob(os.path.join(root, "Community", "*", "SimObjects", "Airplanes", "*", "aircraft.cfg")) \
                + glob.glob(os.path.join(root, "Official", "*", "*", "SimObjects", "Airplanes", "*", "aircraft.cfg")):
            package = os.path.relpath(cfg, root).split(os.sep)[1 if "Community" in cfg else 2]
            if "traffic" in package.lower() or "generic" in package:
                continue
            with open(cfg, encoding="utf-8", errors="replace") as f:
                text = f.read()
            icao = re.search(r'(?im)^\s*icao_type_designator\s*=\s*"?([^";\r\n]*)', text)
            for m in re.finditer(r'(?im)^\s*title\s*=\s*"?([^";\r\n]+)', text):
                title = m.group(1).strip()
                if "AirTraffic" not in title:
                    out.append((title, icao.group(1).strip() if icao else "", package))
    return sorted(set(out))


def places():
    """Packages of hand-made airports and points of interest: the places that look best."""
    names = set()
    for root in package_roots():
        for d in glob.glob(os.path.join(root, "Official", "*", "*")):
            n = os.path.basename(d)
            if re.search(r"-airport-|-poi|point-of-interest|-city-|-wu\d", n) and "generic" not in n:
                names.add(n)
    return sorted(names)


# Can it be flown? -------------------------------------------------------------------------------------

def route_points(scenario):
    """The points of its flight in the air, every ~700 m: (lat, lon, alt_ft, name)."""
    out, last = [], None
    start = scenario["start"]
    if start["at"] == "air":
        last = (start["lat"], start["lon"], start["alt_ft"])
    for leg in scenario["legs"]:
        if leg["do"] == "route":
            for p in leg["points"]:
                here = (p["lat"], p["lon"], p.get("alt_ft", last[2] if last else 0))
                if last:
                    brg, d = bearing_dist(last[0], last[1], here[0], here[1])
                    n = max(1, int(d // 700))
                    for i in range(1, n + 1):
                        q = along(last[0], last[1], brg, d * i / n)
                        out.append((*q, last[2] + (here[2] - last[2]) * i / n, p.get("name", "route")))
                last = here
        elif leg["do"] == "orbit":
            for deg in range(0, 360, 20):
                q = along(leg["lat"], leg["lon"], deg, leg["radius_m"])
                out.append((*q, leg.get("alt_ft", last[2] if last else 0), "orbit"))
            last = (leg["lat"], leg["lon"], leg.get("alt_ft", last[2] if last else 0))
        elif leg["do"] == "takeoff":
            last = None
    return out


def ground_heights(points):
    """Metres above sea level at each (lat, lon), 100 per request."""
    out = []
    for i in range(0, len(points), 100):
        part = points[i:i + 100]
        url = ("https://api.open-meteo.com/v1/elevation?latitude=" + ",".join(f"{p[0]:.4f}" for p in part)
               + "&longitude=" + ",".join(f"{p[1]:.4f}" for p in part))
        with urllib.request.urlopen(url, timeout=20) as r:
            out += json.loads(r.read())["elevation"]
    return out


def story_problems(scenario):
    """A video tells a story: beats in order, a turn, a payoff, and no shot outside a beat."""
    story, bad = scenario.get("story") or {}, []
    for k in ("question", "answer"):
        if not story.get(k):
            bad.append(f"story.{k} is empty: what makes the viewer stay, and what they get at the end")
    beats = story.get("beats") or []
    kinds = [b.get("beat") for b in beats]
    for k in BEATS:
        if k not in kinds:
            bad.append(f"story has no {k!r} beat")
    if kinds != sorted(kinds, key=lambda k: BEATS.index(k) if k in BEATS else -1):
        bad.append(f"story beats must be some of {', '.join(BEATS)}, in that order")
    used = [n for b in beats for n in b.get("shots", [])]
    names = [s.get("name") for s in scenario.get("shots", [])]
    for b in beats:
        if not b.get("viewer"):
            bad.append(f"beat {b.get('beat')!r} does not say what the viewer learns or feels")
        if not b.get("shots"):
            bad.append(f"beat {b.get('beat')!r} has no shot")
    bad += [f"shot {n!r} serves no beat: give it one or drop it" for n in names if n not in used]
    bad += [f"story uses {n!r}, which is not in the shot list" for n in used if n not in names]
    return bad


def shot_problems(scenario):
    """Spectacle needs choice: many different takes, most of them outside, several on a grand scale."""
    shots, bad = scenario.get("shots", []), []
    takes = [s["take"] for s in shots if s.get("take")]
    if len(set(takes)) < MIN_TAKES:
        bad.append(f"{len(set(takes))} different takes: plan at least {MIN_TAKES}, the cut keeps the best")
    if sum(t.startswith("epic-") for t in set(takes)) < MIN_EPIC:
        bad.append(f"plan at least {MIN_EPIC} large-scale takes (../takes/epic-*.json)")
    if len(shots) - len(takes) > len(shots) / 3:
        bad.append("more than a third of the shots are from the cockpit")
    bad += [f"take {t!r} is used more than twice" for t in sorted(set(takes)) if takes.count(t) > 2]
    return bad


def check(scenario):
    """(problems, notes)"""
    bad, notes = [], []
    for k in ("slug", "premise", "title", "aircraft", "place", "axes", "start", "legs", "shots", "hook", "shorts", "story"):
        if k not in scenario:
            bad.append(f"missing {k!r}")
    if bad:
        return bad, notes
    for a in AXES:
        if not scenario["axes"].get(a):
            bad.append(f"axes.{a} is empty")
    if len(scenario["shorts"]) < 2:
        bad.append("plan at least two Shorts")
    bad += story_problems(scenario) + shot_problems(scenario) + sound_problems(scenario)
    if not scenario.get("sounds"):
        notes.append("no sounds asked for: music and effects the user could download (sounds.py)")
    bad += too_close(scenario, ledger())
    titles = {t for t, _, _ in aircraft()}
    for t in [scenario["title"]] + [o["title"] for o in scenario.get("others", [])]:
        if titles and t not in titles:
            bad.append(f"not installed: {t!r}")
    path = os.path.join(HERE, "..", "aircraft", f"{scenario['aircraft']}.json")
    if not os.path.exists(path):
        bad.append(f"no aircraft profile {scenario['aircraft']!r}")
        return bad, notes
    with open(path, encoding="utf-8") as f:
        profile = json.load(f)
    if not profile.get("tested"):
        notes.append(f"profile {scenario['aircraft']} is not tested live: fly the phases once before filming")

    legs = [leg for leg in scenario["legs"] if leg.get("airport")]
    try:
        sim = Sim("Sim pilot check")
        try:
            for leg in legs:
                ends = {e["id"].lstrip("0"): e for e in runway_ends(sim.airport(leg["airport"]))}
                rwy = leg.get("runway") or (leg.get("to") if leg.get("to") != "parking" else None)
                if rwy is None:
                    continue
                e = ends.get(str(rwy).upper().lstrip("0"))
                if not e:
                    bad.append(f"{leg['airport']} has no runway {rwy} (it has {', '.join(sorted(ends))})")
                    continue
                need = profile.get("needs_m", {}).get({"takeoff": "takeoff", "land": "land"}.get(leg["do"]), 0)
                if e["length_m"] < need:
                    bad.append(f"{leg['airport']} {rwy}: {e['length_m']:.0f} m, needs {need} m to {leg['do']}")
                if e["water"]:
                    bad.append(f"{leg['airport']} {rwy} is water")
        finally:
            sim.close()
    except SimError as e:
        notes.append(f"runways not checked: {e}")

    points = route_points(scenario)
    if points:
        try:
            floor = profile["limits"]["min_agl_m"] + 40  # the height data is coarse
            worst = {}
            for (lat, lon, alt, name), ground in zip(points, ground_heights(points)):
                clear = alt * FT - ground
                if clear < floor and clear < worst.get(name, (1e9,))[0]:
                    worst[name] = (clear, lat, lon, ground)
            for name, (clear, lat, lon, ground) in worst.items():
                bad.append(f"terrain near {name!r}: {clear:.0f} m clear at {lat:.4f} {lon:.4f} "
                           f"(ground {ground / FT:.0f} ft), needs {floor:.0f} m")
        except (OSError, ValueError, KeyError) as e:
            notes.append(f"terrain not checked ({e}): look at the route yourself")
    return bad, notes


def main():
    args = sys.argv[1:]
    if args[:1] == ["inventory"]:
        words = [w.lower() for w in args[1:]]
        show = lambda s: all(w in s.lower() for w in words)
        by_type = {}
        for title, icao, package in aircraft():
            if show(f"{title} {icao} {package}"):
                by_type.setdefault(icao or "?", []).append(title)
        for icao, titles in sorted(by_type.items()):
            print(f"{icao:6} {' · '.join(titles[:4])}{f' · +{len(titles) - 4} more' if len(titles) > 4 else ''}")
        spots = [p for p in places() if show(p)]
        print(f"\n{len(spots)} detailed places: " + ", ".join(re.sub(r"^(asobo|microsoft)-", "", p) for p in spots))
    elif args == ["history"]:
        past = ledger()
        if not past:
            print("nothing filmed yet: anything goes")
        for s in past:
            print(f"{s['slug']}: {s['aircraft']} · {s['place']['name']} · " + " · ".join(str(s["axes"].get(a)) for a in AXES))
        for a in AXES:
            used = [s["axes"].get(a) for s in past[-RECENT:]]
            if used:
                print(f"  {a}: recently {', '.join(dict.fromkeys(map(str, used)))}")
    elif len(args) == 2 and args[0] in ("check", "remember"):
        with open(args[1], encoding="utf-8") as f:
            scenario = json.load(f)
        if args[0] == "remember":
            remember(scenario)
            print("remembered", scenario["slug"])
            return
        bad, notes = check(scenario)
        for n in notes:
            print("note:", n)
        for b in bad:
            print("✗", b)
        if bad:
            sys.exit(1)
        print("ok")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

"""Sets the scene, off camera: aircraft, place, time, weather, engine running.

    python -I stage.py backup <dir>                 saves the flight that is loaded, to restore later
    python -I stage.py load <scene.json> <dir>      writes the flight in <dir> and loads it
    python -I stage.py jump <scene.json>            moves the aircraft that is loaded to the scene's start
    python -I stage.py time <HH:MM> [YYYY-MM-DD]    local time, and the date (season, sun, snow)
    python -I stage.py restore <dir>                loads the flight that `backup` saved

scene.json (scenario.json has the same keys, so it can be given as is):
  {"title": "Cessna Skyhawk G1000 Asobo", "aircraft": "c172",   the profile: a final start sits on its glide path
   "start": {"at": "runway", "airport": "LOWI", "runway": "26"}
          | {"at": "parking", "airport": "LOWI", "index": 3}
          | {"at": "air", "lat": 47.2, "lon": 11.4, "alt_ft": 6500, "heading": 260, "kt": 100}
          | {"at": "final", "airport": "LOWI", "runway": "26", "metres": 6000, "kt": 80},
   "time": "17:40", "date": "2026-09-20",
   "weather": {"clouds": [{"bottom_m": 2500, "top_m": 3200, "cover": 0.3, "density": 0.8}],
               "wind": {"from": 250, "kt": 5}, "temp_c": 15, "haze": 1.0, "rain": 0, "snow_m": 0,
               "thunder": 0}}          leave weather out to keep live weather

`load` replaces the flight in the simulator: back it up first. It waits until the aircraft stands
where it should and the cockpit view is up, then prints the state. From the main menu it starts a
flight first, which needs Dev Mode on (ui.py). Exit code 1 if it never does.
"""
import json
import math
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui
from pilot import load_profile
from sim import FT, STATE, Sim, SimError, along, bearing_dist, being_flown, runway_ends, wrap180

BACKUP = "user-flight"


def dms(value, pos, neg):
    v = abs(value)
    d = int(v)
    m = int((v - d) * 60)
    return f"{pos if value >= 0 else neg}{d}\xb0 {m}' {((v - d) * 60 - m) * 60:.2f}\""


def scene_profile(scene):
    """The aircraft profile a scene names ("aircraft": "c172"), so a final start sits on its glide path."""
    return load_profile(scene["aircraft"]) if scene.get("aircraft") else None


def start_point(sim, start, cg_ft=4.0, profile=None):
    """Where a scene starts: lat, lon, alt_ft, heading (true), kt, on the ground or not."""
    at = start["at"]
    if at == "air":
        return {"lat": start["lat"], "lon": start["lon"], "alt_ft": start["alt_ft"],
                "heading": start["heading"], "kt": start.get("kt", 100), "ground": False}
    a = sim.airport(start["airport"])
    if at == "parking":
        spot = a["TAXI_PARKING"][start["index"]]
        return {"lat": spot["LAT"], "lon": spot["LON"], "alt_ft": a["ALTITUDE"] / FT + cg_ft,
                "heading": start.get("heading", spot["HEADING"]), "kt": 0, "ground": True}
    want = str(start["runway"]).upper().lstrip("0")
    ends = [e for e in runway_ends(a) if e["id"].lstrip("0") == want]
    if not ends:
        raise SimError(f"{start['airport']} has no runway {start['runway']}")
    e = ends[0]
    if at == "runway":
        lat, lon = along(e["lat"], e["lon"], e["heading"], start.get("metres", 40))
        return {"lat": lat, "lon": lon, "alt_ft": e["alt_ft"] + cg_ft, "heading": e["heading"],
                "kt": 0, "ground": True}
    if at == "final":
        m = start.get("metres", 6000)
        lat, lon = along(e["lat"], e["lon"], e["heading"], -m)
        # On the path the pilot will fly: the profile's glide, aimed its aim_m past the threshold.
        land = (profile or {}).get("land", {})
        glide = math.tan(math.radians(start.get("glide_deg", land.get("glide_deg", 3.0))))
        aim = start.get("aim_m", land.get("aim_m", 0))
        cg = (profile or {}).get("cg_height_m", cg_ft * FT) / FT
        return {"lat": lat, "lon": lon, "alt_ft": e["alt_ft"] + cg + (m + aim) * glide / FT, "heading": e["heading"],
                "kt": start.get("kt", 80), "ground": False}
    raise SimError(f"unknown start {at!r}: runway, parking, air or final")


def weather_xml(w):
    def tag(name, value, unit):
        return f'<{name} Value="{value:.3f}" Unit="{unit}"></{name}>'

    # The simulator's own presets always carry three cloud layers.
    clouds = (list(w.get("clouds", [])) + [{"bottom_m": 9000, "top_m": 9100, "cover": 0, "density": 0}] * 3)[:3]
    layers = "".join(
        "<CloudLayer>" + tag("CloudLayerDensity", c.get("density", 0.8), "(0 - 1)")
        + tag("CloudLayerCoverage", c["cover"], "(0 - 1)") + tag("CloudLayerAltitudeBot", c["bottom_m"], "m")
        + tag("CloudLayerAltitudeTop", c["top_m"], "m")
        + tag("CloudLayerScattering", c.get("scatter", 0.5), "(0 - 1)") + "</CloudLayer>" for c in clouds)
    wind = w.get("wind", {"from": 0, "kt": 0})
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<SimBase.Document Type="WeatherPreset" version="1,4">'
            "<Descr>AceXML Document</Descr><WeatherPreset.Preset><Name>Sim pilot</Name>"
            f"<IsAltitudeAMGL>{w.get('above_ground', False)}</IsAltitudeAMGL>{layers}<WindLayer>"
            + tag("WindLayerAltitude", 0, "m") + tag("WindLayerAngle", wind["from"], "degrees")
            + tag("WindLayerSpeed", wind["kt"], "knts") + "</WindLayer>"
            + tag("MSLPressure", w.get("hpa", 1013.25) * 100, "pa") + tag("MSLTemperature", w.get("temp_c", 15) + 273.15, "k")
            + tag("AerosolDensity", w.get("haze", 1.0), "m") + tag("Pollution", w.get("pollution", 0), "(0 - 1)")
            + tag("Precipitations", w.get("rain", 0), "mm/h") + tag("SnowCover", w.get("snow_m", 0), "m")
            + tag("ThunderstormIntensity", w.get("thunder", 0), "(0 - 1)")
            + "</WeatherPreset.Preset></SimBase.Document>\n")


# A flight file is refused, without a word, unless it has the sections of a real one. So a scene is
# a save of the flight that is loaded, with these sections changed.
EDITED = ("Main", "Sim.0", "FreeFlight", "Weather", "Departure", "DateTimeSeason", "SimVars.0")


def sections(text):
    out = []
    for line in text.splitlines():
        m = re.match(r"\[(.+)\]", line)
        if m:
            out.append((m.group(1), {}))
        elif out and "=" in line:
            k, v = line.split("=", 1)
            out[-1][1][k] = v
    return out


def scene_sections(scene, p):
    start, at = scene["start"], scene["start"]["at"]
    date = time.strptime(scene.get("date", time.strftime("%Y-%m-%d")), "%Y-%m-%d")
    hour, minute = (int(x) for x in scene.get("time", "12:00").split(":"))
    live = "weather" not in scene
    out = {
        "Main": {"Title": "Sim pilot", "Description": "Sim pilot"},
        # How the cockpit is set: the aircraft's own files for each situation.
        "Sim.0": {"Sim": scene["title"], "SimFile": {"runway": "runway.FLT", "parking": "taxi.FLT", "air": "cruise.FLT",
                                                     "final": "final.FLT"}[at]},
        "FreeFlight": {"FirstFlightState": {"runway": "PREFLIGHT_TAKEOFF", "parking": "PREFLIGHT_TAXI",
                                            "air": "FLIGHT_CRUISE", "final": "LANDING_FINAL"}[at]},
        "Weather": {"UseWeatherFile": not live, "UseLiveWeather": live, "WeatherPresetFile": "", "WeatherCanBeLive": live},
        "DateTimeSeason": {"Season": ["Winter", "Spring", "Summer", "Fall"][date.tm_mon % 12 // 3], "Year": date.tm_year,
                           "Day": date.tm_yday, "Hours": hour, "Minutes": minute, "Seconds": 0, "UseZuluTime": False},
        "SimVars.0": {"Latitude": dms(p["lat"], "N", "S"), "Longitude": dms(p["lon"], "E", "W"),
                      "Altitude": f"+{p['alt_ft']:010.2f}", "Pitch": 0, "Bank": 0, "Heading": f"{p['heading']:.4f}",
                      "PVelBodyAxis": 0, "BVelBodyAxis": 0, "HVelBodyAxis": 0, "XVelBodyAxis": 0, "YVelBodyAxis": 0,
                      "ZVelBodyAxis": f"{p['kt'] * 1.68781:.2f}", "SimOnGround": p["ground"]}}
    if at == "runway":
        n = re.match(r"0*(\d+)([LRC]?)", str(start["runway"]).upper())
        out["Departure"] = {"ICAO": start["airport"], "RunwayNumber": n.group(1),
                            "RunwayDesignator": {"L": "LEFT", "R": "RIGHT", "C": "CENTER", "": "NONE"}[n.group(2)]}
    return out


def flight_text(base, scene, p):
    new, out = scene_sections(scene, p), []
    have = sections(base)
    if not {"Main", "Sim.0", "SimVars.0"} <= {k for k, _ in have}:
        raise SimError("the saved flight is not complete: save it again from inside a flight")
    for name, values in have:
        if name == "Departure":
            values = new.get("Departure")
            if values is None:
                continue
        elif name in EDITED:
            values = {**values, **new[name]}
        out.append(f"[{name}]\n" + "".join(f"{k}={v}\n" for k, v in values.items()))
    if "Departure" in new and "Departure" not in dict(have):
        out.append("[Departure]\n" + "".join(f"{k}={v}\n" for k, v in new["Departure"].items()))
    return "\n".join(out)


def wait_ready(sim, p, title, timeout=150):
    """Until the loading screen has come and gone and a view shows the aircraft at the scene's start.
    Gives up early when no loading screen comes: the simulator ignored the file."""
    began, good, loading = time.time(), 0, False
    while time.time() - began < timeout:
        s = sim.read(STATE, timeout=30)
        viewing = s["CAMERA STATE"] in range(2, 11)
        loading = loading or not viewing
        if not loading and time.time() - began > 20:
            raise SimError("the simulator ignored the flight file: is a menu open, or a section missing?")
        if s["CAMERA STATE"] in (16, 17):  # loaded, waiting for "Ready to fly"
            ui.ready_to_fly()
        near = bearing_dist(p["lat"], p["lon"], s["PLANE LATITUDE"], s["PLANE LONGITUDE"])[1] < 3000
        good = good + 1 if loading and viewing and near else 0
        if good >= 2:
            return
        if sim.on_quit:
            raise SimError("the simulator closed")
        sim.pump(0.6)
    raise SimError(f"not loaded after {timeout} s: {sim.title()!r}, camera state {s['CAMERA STATE']:.0f}, at "
                   f"{s['PLANE LATITUDE']:.4f} {s['PLANE LONGITUDE']:.4f} (wanted {title!r})")


def backup(sim, folder):
    s = sim.read(STATE)
    if s["CAMERA STATE"] not in range(2, 11):
        print("no flight is loaded (a menu is showing): nothing to back up")
        return
    os.makedirs(folder, exist_ok=True)
    base = os.path.join(os.path.abspath(folder), BACKUP)
    sim.save_flight(base, "Before sim pilot")
    end = time.time() + 15
    while not os.path.exists(base + ".FLT") and time.time() < end:
        sim.pump(0.2)
    print("saved" if os.path.exists(base + ".FLT") else "NOT saved", base + ".FLT")


def leave_menu(sim, timeout=300):
    """From the main menu into any flight, through the World Map: flight files only load from there."""
    if ui.pages() is None:
        raise SimError("the main menu is showing and Dev Mode is off: turn it on, or start any flight")
    end = time.time() + timeout
    while time.time() < end:
        s = sim.read(STATE, timeout=30)
        if s["CAMERA STATE"] in range(2, 11):
            sim.pump(30)  # a flight replaced as soon as it appears may crash the simulator
            return
        if s["CAMERA STATE"] in (16, 17):
            ui.ready_to_fly()
        elif s["CAMERA STATE"] == 12:  # the World Map
            if ui.departure():
                sim.pump(2)
            ui.fly()
        elif s["CAMERA STATE"] == 15:
            ui.world_map()
        sim.pump(3)
    raise SimError("could not start a flight from the main menu")


TEMPLATES = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "sim-pilot", "flights")
# What a saved flight says about its own aircraft's systems.
OWN = re.compile(r"\[(Engine Parameters|Fuel|FuelSystem|Propeller|InteractivePoints|Systems|Avionics|"
                 r"Payload|Controls|Gear|Electrical|Hydraulic|ATC_)[^\]]*\]", re.I)


def template(title):
    return os.path.join(TEMPLATES, re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-") + ".FLT")


def clean_base(text, title):
    """A flight file to build `title` from when another aircraft is loaded. The other one's engines
    and fuel system in a file for this aircraft crash the simulator."""
    if os.path.exists(template(title)):
        with open(template(title), encoding="latin-1") as f:
            return f.read()
    return "".join(part for part in re.split(r"(?m)^(?=\[)", text) if not OWN.match(part))


def load(sim, scene, folder):
    os.makedirs(folder, exist_ok=True)
    sim.wait_alive(600)  # the simulator may still be starting
    if sim.read(STATE)["CAMERA STATE"] not in range(2, 11):
        leave_menu(sim)
    p = start_point(sim, scene["start"], profile=scene_profile(scene))
    base = os.path.join(os.path.abspath(folder), "base")
    for ext in (".FLT", ".SPB"):
        if os.path.exists(base + ext):
            os.remove(base + ext)
    sim.save_flight(base, "base")
    end = time.time() + 15
    while not (os.path.exists(base + ".FLT") and os.path.getsize(base + ".FLT") > 2000):
        if time.time() > end:
            raise SimError("the simulator did not save its flight")
        sim.pump(0.3)
    sim.pump(0.7)
    with open(base + ".FLT", encoding="latin-1") as f:
        text = f.read()
    if f"Sim={scene['title']}" not in text:
        text = clean_base(text, scene["title"])
    path = os.path.join(os.path.abspath(folder), "scene.FLT")
    with open(path, "w", encoding="latin-1", newline="\r\n") as f:
        f.write(flight_text(text, scene, p))
    if "weather" in scene:
        with open(os.path.join(folder, "Weather.WPR"), "w", encoding="utf-8") as f:
            f.write(weather_xml(scene["weather"]))
    sim.load_flight(path)
    wait_ready(sim, p, scene["title"])
    got = sim.title()
    if got != scene["title"]:
        raise SimError(f"the simulator loaded {got!r}, not {scene['title']!r}")
    # Keep a flight of this aircraft, to load it later from another one (see clean_base).
    os.makedirs(TEMPLATES, exist_ok=True)
    sim.save_flight(template(scene["title"])[:-4], "template")
    sim.pump(3)
    return p


def set_time(sim, hhmm, date=None):
    """Local time through the zulu events, by the difference to the simulator's local time."""
    h, m = (int(x) for x in hhmm.split(":"))
    t = time.strptime(date, "%Y-%m-%d") if date else None
    if t:  # first, so the offset read next is the one of that date (summer time)
        sim.event("ZULU_YEAR_SET", t.tm_year)
        sim.event("ZULU_DAY_SET", t.tm_yday)
        sim.pump(1)
    zone = sim.read([("TIME ZONE OFFSET", "seconds")])["TIME ZONE OFFSET"]  # zulu - local
    total = (h * 60 + m) + round(zone / 60)
    day = total // 1440
    if t and day:
        sim.event("ZULU_DAY_SET", max(1, t.tm_yday + day))
    sim.event("ZULU_HOURS_SET", total // 60 % 24)
    sim.event("ZULU_MINUTES_SET", total % 60)
    sim.pump(1)
    got = sim.read([("LOCAL TIME", "seconds")])["LOCAL TIME"] / 60
    if abs(wrap180((got - (h * 60 + m)) / 4)) > 1:
        raise SimError(f"asked for {hhmm} local, the simulator says {got // 60:02.0f}:{got % 60:02.0f}")


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    sim = Sim("Sim pilot stage")
    try:
        if args[0] == "backup":
            backup(sim, args[1])
        elif args[0] == "restore":
            path = os.path.join(os.path.abspath(args[1]), BACKUP + ".FLT")
            if not os.path.exists(path):
                sys.exit("no backup there: nothing to restore")
            sim.load_flight(path)
            sim.pump(3)
            print("restoring", path)
        elif args[0] == "time":
            set_time(sim, *args[1:3])
            print("time set")
        elif args[0] in ("load", "jump"):
            if being_flown():
                raise SimError("a pilot is flying this aircraft: wait for plan-end, or put a STOP file in its --out folder")
            with open(args[1], encoding="utf-8") as f:
                scene = json.load(f)
            if args[0] == "load":
                load(sim, scene, args[2])
            else:
                sim.wait_alive()
                p = start_point(sim, scene["start"], profile=scene_profile(scene))
                if p["ground"]:
                    sim.event("THROTTLE_SET", 0)  # a pilot that was killed left its power on
                sim.place(p["lat"], p["lon"], p["alt_ft"], p["heading"], p["kt"], ground=p["ground"])
                sim.pump(2)
            print(sim.title())
            for k, v in sim.read(STATE).items():
                if k[0] != "_":
                    print(f"  {k:28} {v:.4f}")
        else:
            sys.exit(__doc__)
    finally:
        sim.close()


if __name__ == "__main__":
    try:
        main()
    except SimError as e:
        sys.exit(str(e))

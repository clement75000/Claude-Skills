"""Flies the aircraft that is loaded in MSFS along a flight plan, with real physics.

    python -I pilot.py <flight.json> --out <dir> [--max-min 30] [--quiet]

flight.json: {"aircraft": "c172",              the profile in ../aircraft/ (or a path)
              "legs": [ … ]}                    flown in order; any phase can be first or last
  {"do": "taxi", "airport": "LOWI", "to": "26"}         from where it stands to lined up on 26
  {"do": "taxi", "airport": "LOWI", "to": "parking", "index": 12}
  {"do": "takeoff", "airport": "LOWI", "runway": "26"}   from lined up to 500 ft (or "to_ft")
  {"do": "route", "points": [{"lat": , "lon": , "alt_ft": , "kt": , "name": "ridge"}]}
  {"do": "circuit", "airport": "LOWI", "runway": "26", "side": "left"}   round to the final
  {"do": "hold", "sec": 60, "heading": 210, "alt_ft": 6500, "kt": 95}   straight and level
  {"do": "orbit", "lat": , "lon": , "radius_m": 900, "alt_ft": , "kt": , "turns": 1, "dir": "left"}
  {"do": "land", "airport": "LOWI", "runway": "26", "final_m": 5000, "stop": true}
Heights are feet above sea level, headings are true. The aircraft must already be where the first
leg starts, engine running (stage.py does that).

It writes <dir>/pilot.jsonl, which director.py follows:
  {"t": <epoch s>, "cue": "rotate"}                      one line per event
  {"t": …, "phase": …, "stable": true, "lat": …, …}      about 5 per second
Cues: <phase>-start, <phase>-end, wp-<name>, lineup, roll, rotate, airborne, flaps-up,
orbit-joined, final, final-500ft, final-200ft, threshold, flare, touchdown, rolled-out, stopped,
go-around, plan-end, abort-<why>.

It stops and hands the aircraft back when a file named STOP appears in <dir>, on Ctrl+C, on an
error, or when someone moves the real controls. In the air it leaves the autopilot (if the profile
has one) holding height and heading; otherwise the aircraft is wings level at cruise power.
Exit code: 0 flown to the end · 2 aborted (the last cue says why) · 1 could not start.
"""
import collections
import heapq
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import FLYING, FT, KT, Sim, SimError, along, bearing_dist, delta, runway_ends, track_error, wrap180

G = 9.80665
HERE = os.path.dirname(os.path.abspath(__file__))

VARS = [("PLANE LATITUDE", "degrees"), ("PLANE LONGITUDE", "degrees"), ("PLANE ALTITUDE", "feet"),
        ("PLANE ALT ABOVE GROUND", "feet"), ("AIRSPEED INDICATED", "knots"), ("AIRSPEED TRUE", "knots"),
        ("GROUND VELOCITY", "knots"), ("VERTICAL SPEED", "feet per second"),
        ("PLANE PITCH DEGREES", "degrees"), ("PLANE BANK DEGREES", "degrees"),
        ("PLANE HEADING DEGREES TRUE", "degrees"), ("GPS GROUND TRUE TRACK", "degrees"),
        ("SIM ON GROUND", "bool"), ("INCIDENCE BETA", "degrees"), ("AILERON POSITION", "position"),
        ("ELEVATOR POSITION", "position"), ("MAGVAR", "degrees"), ("GENERAL ENG COMBUSTION:1", "bool"),
        ("G FORCE", "gforce"), ("CAMERA STATE", "number"), ("SIMULATION TIME", "seconds")]


class Abort(Exception):
    """A reason to stop flying the plan; its text ends the cue `abort-…`."""


def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def load_profile(name):
    path = name if name.endswith(".json") else os.path.join(HERE, "..", "aircraft", f"{name}.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def reading(d):
    """SimVars → our signs: pitch up, bank right, metres and m/s where the maths wants them."""
    hdg = d["PLANE HEADING DEGREES TRUE"]
    return {"t": d["SIMULATION TIME"], "lat": d["PLANE LATITUDE"], "lon": d["PLANE LONGITUDE"],
            "alt": d["PLANE ALTITUDE"] * FT, "agl": d["PLANE ALT ABOVE GROUND"] * FT,
            "ias": d["AIRSPEED INDICATED"], "tas": d["AIRSPEED TRUE"], "gs": d["GROUND VELOCITY"],
            "vs": d["VERTICAL SPEED"] * FT, "pitch": -d["PLANE PITCH DEGREES"],
            "bank": -d["PLANE BANK DEGREES"], "hdg": hdg,
            "track": d["GPS GROUND TRUE TRACK"] if d["GROUND VELOCITY"] > 25 else hdg,
            "ground": d["SIM ON GROUND"] > 0.5, "beta": d["INCIDENCE BETA"], "yx": d["AILERON POSITION"],
            "yy": d["ELEVATOR POSITION"], "magvar": d["MAGVAR"], "engine": d["GENERAL ENG COMBUSTION:1"] > 0.5,
            "g": d["G FORCE"], "camera": d["CAMERA STATE"]}


class Loops:
    """Inner loops: from a wanted bank, climb and speed to control positions (-1…1, throttle 0…1).

    Elevator + = nose up, aileron + = right, rudder + = right. Commands are slewed, so the picture
    never shows a jerk."""

    def __init__(self, profile):
        self.p, self.k = profile, profile["gains"]
        self.last = None
        self.rate = {"pitch": 0.0, "bank": 0.0, "hdg": 0.0}
        self.i_ele = self.i_ail = self.i_vs = 0.0
        self.i_thr = self.thr = self.alpha = None
        self.bank_cmd = self.pitch_cmd = self.vs_cmd = 0.0

    def observe(self, s):
        """Rates from the attitudes, and dt. Returns 0 when the simulation has not moved on."""
        if self.last is None:
            self.last = s
            self.bank_cmd, self.pitch_cmd, self.vs_cmd = s["bank"], s["pitch"], s["vs"]
            return 0.0
        dt = s["t"] - self.last["t"]
        if 0 <= dt <= 0.0005:
            return 0.0
        if dt < 0 or dt > 0.5:  # a load or a pause: start afresh rather than kick the controls
            self.last = s
            return 0.0
        a = clamp(dt / 0.05, 0.0, 1.0)
        for name in self.rate:
            self.rate[name] += a * (wrap180(s[name] - self.last[name]) / dt - self.rate[name])
        if s["tas"] > 25:
            gamma = math.degrees(math.asin(clamp(s["vs"] / (s["tas"] * KT), -0.7, 0.7)))
            now = s["pitch"] - gamma
            self.alpha = now if self.alpha is None else self.alpha + clamp(dt / self.k.get("alpha_tau", 1.2), 0, 1) * (now - self.alpha)
        self.last = s
        return dt

    def q(self, s):
        """Controls bite with the square of the speed."""
        return clamp((self.p["speeds"]["cruise"] / max(s["ias"], 25)) ** 2, 0.5, 4.0)

    def bank(self, s, want, dt, slew=8.0):
        want = clamp(want, -self.p["limits"]["bank"], self.p["limits"]["bank"])
        self.bank_cmd += clamp(want - self.bank_cmd, -slew * dt, slew * dt)
        err = self.bank_cmd - s["bank"]
        self.i_ail = clamp(self.i_ail + self.k["bank_i"] * err * dt, -0.3, 0.3)
        return clamp(self.q(s) * (self.k["bank_p"] * err - self.k["bank_d"] * self.rate["bank"]) + self.i_ail, -1, 1)

    def pitch(self, s, want, dt, slew=3.0):
        want = clamp(want, self.p["limits"]["pitch_min"], self.p["limits"]["pitch_max"])
        self.pitch_cmd += clamp(want - self.pitch_cmd, -slew * dt, slew * dt)
        err = self.pitch_cmd - s["pitch"]
        q = self.q(s)
        self.i_ele = clamp(self.i_ele + self.k["pitch_i"] * q * err * dt, -0.7, 0.7)
        return clamp(q * (self.k["pitch_p"] * err - self.k["pitch_d"] * self.rate["pitch"]) + self.i_ele, -1, 1)

    def climb(self, s, vs, dt, accel=0.8, slew=3.0):
        """Holds a vertical speed (m/s): the path angle it needs plus the wing's angle of attack."""
        self.vs_cmd += clamp(vs - self.vs_cmd, -accel * dt, accel * dt)
        gamma = math.degrees(math.asin(clamp(self.vs_cmd / (max(s["tas"], 30) * KT), -0.5, 0.5)))
        alpha = self.alpha if self.alpha is not None else 3.0
        want = gamma + alpha + self.k["vs_p"] * (self.vs_cmd - s["vs"])
        if s["ias"] < self.p["speeds"]["min"]:
            want = min(want, s["pitch"] - 1.5)
        return self.pitch(s, want, dt, slew)

    def speed(self, s, kt, dt, slew=0.25):
        err = kt - s["ias"]
        if self.i_thr is None:
            self.i_thr = self.thr if self.thr is not None else self.p["throttle"]["cruise"]
        raw = self.i_thr + self.k["speed_p"] * err
        if not (raw > 1 and err > 0) and not (raw < 0 and err < 0):
            self.i_thr = clamp(self.i_thr + self.k["speed_i"] * err * dt, 0, 1)
        return self.throttle(clamp(raw, 0, 1), dt, slew)

    def throttle(self, want, dt, slew=0.25):
        if self.thr is None:
            self.thr = want
        self.thr += clamp(want - self.thr, -slew * dt, slew * dt)
        return self.thr

    def rudder(self, s):
        """In the air: keep the ball in the middle."""
        return clamp(self.k["beta_p"] * s["beta"], -0.4, 0.4)


def turn_bank(s, heading_error, tau, limit):
    """The bank of a coordinated turn that closes a track error in about tau seconds."""
    rate = math.radians(heading_error) / tau
    return clamp(math.degrees(math.atan(max(s["gs"], 30) * KT * rate / G)), -limit, limit)


def speed_cap(ias, speeds):
    """The most climb (m/s) the speed allows: none at the minimum + 10 kt, and a descent below it,
    so a climb in thin air gives up height, never speed (it stalled at 51 kt over a crest at 8,700 ft)."""
    floor = speeds["min"] + 10
    return 0.3 * (ias - floor) if ias < speeds["climb"] else float("inf")


def runway_busy(traffic, e, margin_m=15.0):
    """An aircraft on the ground on the runway, from 100 m before its threshold to 100 m past its end.
    Live traffic parked an airliner on Innsbruck 26 under a landing at 120 ft (21 December 2026)."""
    for a in traffic:
        if not a.get("SIM ON GROUND"):
            continue
        x, right = track_error((e["lat"], e["lon"]), e["heading"], (a["PLANE LATITUDE"], a["PLANE LONGITUDE"]))
        if -100 < x < e["length_m"] + 100 and abs(right) < e["width_m"] / 2 + margin_m:
            return True
    return False


def line_track(right_m, gs_kt, heading, look_s=9.0, floor_m=120.0):
    """The track that brings an aircraft `right_m` off a line back onto it, without overshoot."""
    return heading - math.degrees(math.atan2(right_m, max(gs_kt * KT * look_s, floor_m)))


# Taxi routes ------------------------------------------------------------------------------------

def taxi_route(airport, start, goal):
    """Points (lat, lon) along the airport's taxi network, from the node nearest `start` to the one
    nearest `goal`. Runway segments cost more: they're used only when there is no taxiway."""
    pts = [(p["LAT"], p["LON"]) for p in airport["TAXI_POINT"]]
    n = len(pts)
    pts += [(p["LAT"], p["LON"]) for p in airport["TAXI_PARKING"]]
    graph = {}
    for p in airport["TAXI_PATH"]:
        if p["TYPE"] not in (1, 2, 3, 4):
            continue
        a, b = p["START"], p["END"] + (n if p["TYPE"] == 3 else 0)
        if a == b or not (0 <= a < len(pts) and 0 <= b < len(pts)):
            continue
        d = math.hypot(*delta(*pts[a], *pts[b])) * (6.0 if p["TYPE"] == 2 else 1.0)
        graph.setdefault(a, []).append((b, d))
        graph.setdefault(b, []).append((a, d))
    if not graph:
        raise SimError(f"{airport['icao']}: no taxi network")

    def nearest(q):
        return min(graph, key=lambda i: math.hypot(*delta(*q, *pts[i])))

    a, b = nearest(start), nearest(goal)
    best, heap, back = {a: 0.0}, [(0.0, a)], {}
    while heap:
        d, i = heapq.heappop(heap)
        if i == b:
            break
        if d > best[i]:
            continue
        for j, w in graph[i]:
            if d + w < best.get(j, 1e18):
                best[j], back[j] = d + w, i
                heapq.heappush(heap, (d + w, j))
    if b not in best:
        raise SimError(f"{airport['icao']}: the taxi network does not connect these places")
    route = [b]
    while route[-1] != a:
        route.append(back[route[-1]])
    return [pts[i] for i in reversed(route)]


def onto_runway(e, last, entry_m, radius, lineup_m, need_m):
    """From the last taxiway point to lined up on runway end `e`. When the taxiway joins well past
    the threshold: back along one side, a half circle, and onto the centreline. On a runway too
    narrow for that, it lines up where it joined."""
    at = lambda x, y: along(e["lat"], e["lon"], e["heading"], x, y)
    x, y = track_error((e["lat"], e["lon"]), e["heading"], last)
    if x < entry_m + 60:
        return [at(entry_m, 0), at(entry_m + lineup_m, 0)]
    r = radius + 3
    if e["width_m"] < 2 * (r + 4):
        if e["length_m"] - x < need_m:
            raise SimError(f"runway {e['id']}: too narrow to turn around ({e['width_m']:.0f} m), and only "
                           f"{e['length_m'] - x:.0f} m are left where the taxiway joins")
        return [at(x + 12, 0), at(x + 12 + lineup_m, 0)]
    side = 1 if y > 0 else -1
    turn = entry_m + r
    half = [at(turn - r * math.sin(math.radians(d)), side * r * math.cos(math.radians(d))) for d in range(0, 181, 30)]
    return [at(x - 25, side * r)] + half + [at(turn + 55, 0), at(turn + 55 + lineup_m, 0)]


def smooth(points, spacing=4.0, passes=6):
    """Resamples a polyline and rounds its corners, so the nose wheel can follow it."""
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        brg, d = bearing_dist(*a, *b)
        n = max(1, int(d // spacing))
        out += [along(*a, brg, d * i / n) for i in range(1, n + 1)]
    for _ in range(passes):
        out = [out[0]] + [tuple((x + 2 * y + z) / 4 for x, y, z in zip(p, q, r))
                          for p, q, r in zip(out, out[1:], out[2:])] + [out[-1]]
    return out


# Phases: step(s, dt) → controls; `done` when finished ---------------------------------------------

class Phase:
    name = "phase"

    def __init__(self, pilot, leg):
        self.pilot, self.leg, self.loops, self.p = pilot, leg, pilot.loops, pilot.profile
        self.done = False
        self.target = {}
        self.i_taxi, self.stuck = self.p["taxi"]["throttle"], 0.0

    def begin(self, s):
        pass

    def cue(self, name):
        self.pilot.cue(name)

    def runway(self, icao, ident):
        for e in runway_ends(self.pilot.airport(icao)):
            if e["id"].lstrip("0") == str(ident).upper().lstrip("0"):
                return e
        raise SimError(f"{icao} has no runway {ident}")

    def fly(self, s, dt, track, alt_m, kt, tau=5.0, limit=None, path_vs=0.0, bank_ff=0.0):
        """Holds a ground track, a height and a speed. path_vs: the slope of the wanted path."""
        lim = self.p["limits"]
        limit = limit or lim["bank_cruise"]
        err = alt_m - s["alt"]
        vs = clamp(path_vs + 0.16 * err, -lim["descent_ms"], lim["climb_ms"])
        vs = min(vs, speed_cap(s["ias"], self.p["speeds"]))
        bank = clamp(bank_ff + turn_bank(s, wrap180(track - s["track"]), tau, limit), -limit, limit)
        out = {"ele": self.loops.climb(s, vs, dt), "ail": self.loops.bank(s, bank, dt, slew=6.0),
               "rud": self.loops.rudder(s), "thr": self.loops.speed(s, kt, dt), "brake_l": 0, "brake_r": 0}
        self.target = {"ias": kt, "bank": self.loops.bank_cmd, "alt_err": err}
        return out

    def roll_rudder(self, s, right, heading, look_s, floor_m):
        """Holds a runway's centreline on the wheels; the pedals fade as the rudder takes over."""
        k = self.p["takeoff"]
        err = wrap180(line_track(right, s["gs"], heading, look_s, floor_m) - s["hdg"])
        return clamp(35 / max(s["ias"], 20), 0.3, 1.0) * (k["steer_p"] * err - k["steer_d"] * self.loops.rate["hdg"])

    def on_ground(self, s, dt, err, want_kt, reach):
        """Steering and speed while taxiing. err: degrees to the aim point (right is positive);
        reach: metres to it. Steers along the arc through that point (pure pursuit)."""
        k = self.p["taxi"]
        arc = 2 * math.sin(math.radians(clamp(err, -90, 90))) / max(reach, 4.0)
        steer = clamp(k["turn_radius_m"] * arc, -1, 1)
        slow = want_kt - s["gs"]
        if want_kt > 0:
            if self.i_taxi + 0.04 * slow < k["throttle_max"]:  # no wind-up while getting it rolling
                self.i_taxi = clamp(self.i_taxi + 0.01 * slow * dt, 0.0, k["throttle_max"])
            # Standing still takes more power than rolling: add it slowly until the wheels move.
            self.stuck = self.stuck + dt if s["gs"] < 1.0 else 0.0
            extra = clamp(0.03 * (self.stuck - 3.0), 0.0, 0.25)
            thr = clamp(self.i_taxi + 0.04 * slow, 0.0, k["throttle_max"]) + extra
            brake = clamp(-0.12 * (slow + 1.0), 0.0, 0.4)
        else:
            thr, brake = 0.0, 0.35
        turn = clamp(abs(steer) - 0.6, 0, 0.4) * k["diff_brake"] if s["gs"] > 2.5 else 0.0
        return {"ele": k["elevator"], "ail": 0.0, "rud": steer, "thr": self.loops.throttle(thr, dt, 0.3),
                "brake_l": max(brake, turn if steer < 0 else 0), "brake_r": max(brake, turn if steer > 0 else 0)}


class Taxi(Phase):
    name = "taxi"

    def begin(self, s):
        a = self.pilot.airport(self.leg["airport"])
        here = (s["lat"], s["lon"])
        self.pilot.event("PARKING_BRAKE_SET", 0)
        self.lineup = self.leg["to"] != "parking"
        self.final_heading = None
        if self.lineup:
            e = self.runway(self.leg["airport"], self.leg["to"])
            entry = along(e["lat"], e["lon"], e["heading"], self.leg.get("entry_m", 25))
            # Leave the network where it meets the runway, then turn onto the centreline.
            route = [q for q in taxi_route(a, here, entry)
                     if abs(track_error((e["lat"], e["lon"]), e["heading"], q)[1]) > e["width_m"] / 2]
            route += onto_runway(e, route[-1] if route else here, self.leg.get("entry_m", 25),
                                 self.p["taxi"]["turn_radius_m"], self.p["taxi"]["lineup_m"],
                                 self.p["needs_m"]["takeoff"])
            self.final_heading = e["heading"]
        else:
            spot = a["TAXI_PARKING"][self.leg["index"]]
            route = taxi_route(a, here, (spot["LAT"], spot["LON"]))
        # Don't turn back for a node just behind the aircraft.
        while len(route) > 2 and bearing_dist(*here, *route[0])[1] < 40 \
                and abs(wrap180(bearing_dist(*here, *route[0])[0] - s["hdg"])) > 90:
            route.pop(0)
        self.path = smooth([here] + route)
        self.i = 0
        self.still = 0.0

    def step(self, s, dt):
        here, path, last = (s["lat"], s["lon"]), self.path, len(self.path) - 1

        def dist(j):
            return math.hypot(*delta(*here, *path[j]))

        # Only the next few points: further on, the path may double back beside this one.
        self.i = min(range(self.i, min(self.i + 6, last + 1)), key=dist)
        look = self.p["taxi"]["look_m"] + s["gs"] * KT
        j = self.i
        while j < last and dist(j) < look:
            j += 1
        left = dist(last) if self.i >= last - 12 else 999.0
        aim = bearing_dist(*here, *path[j])[0]
        if j == last and dist(last) < look:
            aim = self.final_heading if self.final_heading is not None else s["hdg"]
        err = wrap180(aim - s["hdg"])
        # The bend within braking distance sets the speed.
        far = min(self.i + max(9, round((s["gs"] * KT) ** 2 / 5)), last)
        way = [bearing_dist(*path[n], *path[n + 1])[0] for n in range(self.i, far)]
        bend = max((abs(wrap180(w - way[0])) for w in way), default=0.0)
        top = self.leg.get("kt", self.p["taxi"]["kt"])
        want = min(max(top - 0.09 * max(bend, abs(err)), min(5.0, top)), 2.0 + 0.28 * left)
        if left < 3.0 or self.i >= last - 1:
            want = 0.0  # stop straight ahead: never steer back to a point that was passed
            err = wrap180(self.final_heading - s["hdg"]) if self.final_heading is not None else 0.0
        self.target = {"err": round(err, 1), "kt": round(want, 1), "off_m": round(dist(self.i), 1)}
        out = self.on_ground(s, dt, err, want, min(look, max(dist(j), 4.0)))
        self.still = self.still + dt if want == 0.0 and s["gs"] < 0.5 else 0.0
        if self.still > 1.0:
            self.done = True
            self.cue("lineup" if self.lineup else "parked")
        return out


class Takeoff(Phase):
    name = "takeoff"

    def begin(self, s):
        self.e = self.runway(self.leg["airport"], self.leg["runway"])
        self.to = self.leg.get("to_ft", 500) * FT
        self.base = s["alt"]
        self.air = self.rolling = self.rotated = self.clean = False
        self.t = 0.0
        self.pilot.flaps(self.p["flaps"]["takeoff"])
        self.pilot.event("PARKING_BRAKE_SET", 0)

    def step(self, s, dt):
        k, loops = self.p["takeoff"], self.loops
        self.t += dt
        _, right = track_error((self.e["lat"], self.e["lon"]), self.e["heading"], (s["lat"], s["lon"]))
        if self.air:
            return self.climb_out(s, dt, right)
        self.target = {"line_m": right}
        if self.t < 1.5:  # flaps running out, brakes on
            return {"ele": k["elevator_start"], "ail": 0, "rud": 0, "thr": loops.throttle(0.15, dt),
                    "brake_l": 0.5, "brake_r": 0.5}
        if not self.rolling and s["gs"] > 3:
            self.rolling = True
            self.cue("roll")
        thr = loops.throttle(1.0, dt, 0.3)
        rud = clamp(self.roll_rudder(s, right, self.e["heading"], 5.0, 40.0) + k["rudder"] * thr, -1, 1)
        loops.bank_cmd = 0.0
        ail = clamp(loops.q(s) * self.p["gains"]["bank_p"] * -s["bank"], -0.5, 0.5) if s["ias"] > 25 else 0.0
        if s["ias"] < k["elevator_free_kt"]:
            ele = k["elevator_start"]
            loops.pitch_cmd, loops.i_ele = s["pitch"], 0.0
        elif s["ias"] < self.p["speeds"]["rotate"] and not self.rotated:
            ele = loops.pitch(s, k["roll_pitch"], dt, 4.0)  # a tail-dragger lifts its tail here
        else:
            if not self.rotated:
                self.rotated = True
                self.cue("rotate")
            ele = loops.pitch(s, k["pitch"], dt, 3.5)
        if not s["ground"] and s["agl"] - self.p["cg_height_m"] > 1.5:
            self.air = True
            self.cue("airborne")
        return {"ele": ele, "ail": ail, "rud": rud, "thr": thr, "brake_l": 0, "brake_r": 0}

    def climb_out(self, s, dt, right):
        loops, climb = self.loops, self.p["speeds"]["climb"]
        # Pitch holds the climb speed at full power; the runway's line holds the track.
        want = clamp(self.p["takeoff"]["pitch"] + 0.45 * (s["ias"] - climb), 2.0, self.p["limits"]["pitch_max"])
        track = line_track(right, s["gs"], self.e["heading"])
        bank = turn_bank(s, wrap180(track - s["track"]), 4.0, 15) if s["agl"] > 15 else 0.0
        self.target = {"ias": climb}
        high = s["alt"] - self.base
        if high > 90 and not self.clean:
            self.clean = True
            self.pilot.flaps(0)
            self.cue("flaps-up")
        self.done = high > self.to
        loops.vs_cmd = s["vs"]
        return {"ele": loops.pitch(s, want, dt, 2.0), "ail": loops.bank(s, bank, dt), "rud": loops.rudder(s),
                "thr": loops.throttle(self.p["throttle"]["climb"], dt), "brake_l": 0, "brake_r": 0}


class Route(Phase):
    name = "route"

    def begin(self, s):
        self.points = self.leg["points"]
        self.i, self.a, self.a_alt = 0, (s["lat"], s["lon"]), s["alt"]

    def step(self, s, dt):
        p, lim = self.points[self.i], self.p["limits"]
        b, v = (p["lat"], p["lon"]), s["gs"] * KT
        course, length = bearing_dist(*self.a, *b)
        gone, right = track_error(self.a, course, (s["lat"], s["lon"]))
        lead = 0.0
        if self.i + 1 < len(self.points):  # start the turn early enough to roll out on the next line
            n = self.points[self.i + 1]
            turn = abs(wrap180(bearing_dist(*b, n["lat"], n["lon"])[0] - course))
            radius = v * v / (G * math.tan(math.radians(lim["bank_cruise"])))
            lead = min(radius * math.tan(math.radians(min(turn, 150) / 2)) + v * 2, length * 0.6)
        goal = p.get("alt_ft", self.a_alt / FT) * FT
        slope = (goal - self.a_alt) / max(length, 1)
        if abs(slope) * max(v, 20) < lim["climb_ms"] * 0.8 and gone < length:
            # Still turning onto the line (gone < 0): keep its starting height, don't dive to its end.
            want, path_vs = self.a_alt + slope * max(gone, 0.0), slope * v if gone > 0 else 0.0
        else:
            want, path_vs = goal, 0.0
        out = self.fly(s, dt, line_track(right, s["gs"], course), want,
                       p.get("kt", self.p["speeds"]["cruise"]), path_vs=path_vs)
        if length - gone <= lead:
            self.cue(f"wp-{p.get('name', self.i)}")
            self.i, self.a, self.a_alt = self.i + 1, b, want
            self.done = self.i == len(self.points)
        return out


class Circuit(Route):
    """A pattern round a runway: from the climb-out to abeam the start of the final."""
    name = "circuit"

    def begin(self, s):
        self.i, self.a, self.a_alt = 0, (s["lat"], s["lon"]), s["alt"]
        e = self.runway(self.leg["airport"], self.leg["runway"])
        side = -1 if self.leg.get("side", "left") == "left" else 1
        wide, alt = self.leg.get("width_m", 1500), e["alt_ft"] + self.leg.get("height_ft", 1000)
        back = self.leg.get("final_m", self.p["land"]["final_m"]) + 900
        kt = self.leg.get("kt", self.p["speeds"]["pattern"])
        gone = max(track_error((e["lat"], e["lon"]), e["heading"], (s["lat"], s["lon"]))[0], e["length_m"])
        self.points = [
            {"lat": q[0], "lon": q[1], "alt_ft": alt, "kt": kt, "name": name} for name, q in (
                (n, along(e["lat"], e["lon"], e["heading"], x, side * r)) for n, x, r in (
                    ("crosswind", gone + 700, 0), ("downwind", gone + 700, wide), ("base", -back, wide)))]


class Hold(Phase):
    name = "hold"

    def begin(self, s):
        self.a, self.t = (s["lat"], s["lon"]), 0.0
        self.heading = self.leg.get("heading", s["track"])
        self.alt = self.leg.get("alt_ft", s["alt"] / FT) * FT
        self.on = False

    def step(self, s, dt):
        self.t += dt
        self.done = self.t >= self.leg["sec"]
        track = self.heading
        if not self.on and abs(wrap180(self.heading - s["track"])) < 2:
            self.on, self.a = True, (s["lat"], s["lon"])
        if self.on:
            _, right = track_error(self.a, self.heading, (s["lat"], s["lon"]))
            track = line_track(right, s["gs"], self.heading)
        return self.fly(s, dt, track, self.alt, self.leg.get("kt", self.p["speeds"]["cruise"]))


class Orbit(Phase):
    name = "orbit"

    def begin(self, s):
        self.c, self.r = (self.leg["lat"], self.leg["lon"]), self.leg["radius_m"]
        self.dir = -1 if self.leg.get("dir", "left") == "left" else 1
        self.alt = self.leg.get("alt_ft", s["alt"] / FT) * FT
        self.swept, self.last, self.joined = 0.0, 0.0, False

    def step(self, s, dt):
        out, d = bearing_dist(*self.c, s["lat"], s["lon"])
        off = d - self.r
        # The tangent, bent toward the circle by how far off it is.
        track = out + self.dir * (90 + math.degrees(math.atan2(off, max(self.r * 0.35, 150))))
        if abs(off) < 0.1 * self.r and not self.joined:
            self.joined, self.last = True, out
            self.cue("orbit-joined")
        if self.joined:
            self.swept += self.dir * wrap180(out - self.last)
            self.last = out
            self.done = self.swept >= 360 * self.leg.get("turns", 1)
        lean = self.dir * math.degrees(math.atan((s["gs"] * KT) ** 2 / (G * self.r)))
        return self.fly(s, dt, track, self.alt, self.leg.get("kt", self.p["speeds"]["cruise"]),
                        limit=self.p["limits"]["bank"], bank_ff=lean * clamp(1 - abs(off) / (0.4 * self.r), 0, 1))


class Land(Phase):
    name = "land"

    def begin(self, s):
        k = self.p["land"]
        self.e = self.runway(self.leg["airport"], self.leg["runway"])
        self.slope = math.tan(math.radians(self.leg.get("glide_deg", k["glide_deg"])))
        self.aim = self.leg.get("aim_m", min(k["aim_m"], self.e["length_m"] * 0.2))
        self.final_m = self.leg.get("final_m", k["final_m"])
        self.zero = self.e["alt_ft"] * FT + self.p["cg_height_m"]
        self.top = self.zero + self.final_m * self.slope
        # After a go-around: straight ahead to this height, then rejoin only where the leg allows it.
        self.safe = self.zero + self.leg.get("go_around_m", k.get("go_around_m", 450))
        self.rejoin = self.leg.get("rejoin", k.get("rejoin", False))
        self.state, self.cued, self.tries, self.flaps_set = "join", set(), 0, None

    def once(self, name):
        if name not in self.cued:
            self.cued.add(name)
            self.cue(name)

    def set_flaps(self, n):
        if n != self.flaps_set:
            self.flaps_set = n
            self.pilot.flaps(n)

    def step(self, s, dt):
        at = (self.e["lat"], self.e["lon"])
        x, right = track_error(at, self.e["heading"], (s["lat"], s["lon"]))
        return getattr(self, "do_" + self.state)(s, dt, at, x, right)

    def do_join(self, s, dt, at, x, right):
        """Flies to a point before the final, then turns onto it."""
        fix = along(*at, self.e["heading"], -(self.final_m + 900))
        brg, d = bearing_dist(s["lat"], s["lon"], *fix)
        dist = self.aim - x
        behind = dist > self.final_m * 0.6 and abs(right) < dist * 0.55 \
            and abs(wrap180(self.e["heading"] - s["track"])) < 100
        if behind or d < 700:
            self.state = "final"
            self.cue("final")
        elif s["agl"] - self.p["cg_height_m"] < self.p["land"].get("join_agl_m", 150):
            return self.climb_out(s, dt, right)  # terrain guard: never turn back while low
        return self.fly(s, dt, brg, self.top, self.p["speeds"]["pattern"])

    def do_final(self, s, dt, at, x, right):
        p, v = self.p, self.p["speeds"]
        dist = self.aim - x  # metres to the aiming point
        path = self.zero + dist * self.slope
        h = s["agl"] - p["cg_height_m"]
        close = dist < self.final_m * 0.75
        self.set_flaps(p["flaps"]["land"] if close and abs(right) < 150 else p["flaps"]["approach"])
        kt = v["approach"] if close else (v["approach"] + v["pattern"]) / 2
        if h < 152 and close:
            self.once("final-500ft")
        if h < 61 and close:
            self.once("final-200ft")
        if x > 0:
            self.once("threshold")
        off = abs(right) > max(self.e["width_m"] * 0.4, 6) or abs(s["alt"] - path) > 14 or s["ias"] > kt + 15
        busy = close and 10 < h < 150 and runway_busy(self.pilot.traffic(), self.e)
        if busy and self.tries >= 2:
            raise Abort("runway-busy")
        if busy or (h < 45 and off and close and not self.leg.get("no_go_around")):
            self.tries += 1
            self.cue("go-around")
            self.pilot.note({"go_around": {"right_m": round(right, 1), "path_m": round(s["alt"] - path, 1),
                                           "ias": round(s["ias"], 1), "runway_busy": busy}})
            if self.tries > 2:
                raise Abort("unstable-approach")
            self.state = "around"
        elif s["ground"]:
            self.touch(s, x, right)
        elif h < p["land"]["flare_m"]:
            self.state = "flare"
            self.cue("flare")
            self.vs0, self.h0 = min(s["vs"], -0.8), max(h, 1.0)
        below = s["alt"] < path - 15 and dist > self.final_m  # still level, before the slope
        out = self.fly(s, dt, line_track(right, s["gs"], self.e["heading"], look_s=7.0, floor_m=90),
                       min(path, max(self.top, s["alt"])), kt, tau=3.5, limit=25 if h > 90 else 12,
                       path_vs=0.0 if below else -self.slope * s["gs"] * KT)
        self.target.update(path_m=s["alt"] - path, line_off=right)
        return out

    def do_flare(self, s, dt, at, x, right):
        """The sink dies away with the height; hold off until the wheels meet the runway."""
        k, loops = self.p["land"], self.loops
        h = s["agl"] - self.p["cg_height_m"]
        vs = -k["touch_ms"] + (self.vs0 + k["touch_ms"]) * clamp(h / self.h0, 0, 1)
        loops.vs_cmd = vs
        gamma = math.degrees(math.asin(clamp(vs / (max(s["tas"], 30) * KT), -0.5, 0.5)))
        # The angle of attack must keep growing as the speed bleeds off: lead it a little.
        want = clamp(gamma + loops.alpha + k["flare_lead"] + k["flare_p"] * (vs - s["vs"]), -1.0, k["pitch_max"])
        if s["ground"]:
            self.touch(s, x, right)
        self.target = {}
        return {"ele": loops.pitch(s, want, dt, 6.0),
                "ail": loops.bank(s, clamp(-0.5 * right, -4, 4) if h > 1 else 0.0, dt),
                "rud": clamp(k["decrab_p"] * wrap180(self.e["heading"] - s["hdg"]), -0.5, 0.5),
                "thr": loops.throttle(0.0, dt, 0.35), "brake_l": 0, "brake_r": 0}

    def touch(self, s, x, right):
        self.state = "roll"
        self.cue("touchdown")
        self.pilot.note({"touchdown": {"vs_fpm": round(s["vs"] / FT * 60), "x_m": round(x),
                                       "right_m": round(right, 1), "ias": round(s["ias"], 1),
                                       "bank": round(s["bank"], 1)}})

    def do_roll(self, s, dt, at, x, right):
        k, stop = self.p["land"], self.leg.get("stop", True)
        self.target = {"line_m": right}
        goal = 0.0 if stop else self.p["taxi"]["kt"]
        brake = k["brake"] if goal < s["gs"] < k["brake_below_kt"] else 0.0
        if s["gs"] < goal + 0.6 and s["ground"]:
            self.cue("stopped" if stop else "rolled-out")
            self.pilot.flaps(0)
            self.done = True
        # Fly the nose (or the tail) down first; the elevator only relaxes once it has no bite.
        ele = self.loops.pitch(s, k["roll_pitch"], dt, 4.0)
        if s["ias"] < k["elevator_free_kt"]:
            ele = self.ele + clamp(k["roll_elevator"] - self.ele, -0.4 * dt, 0.4 * dt)
        self.ele = ele
        return {"ele": ele, "ail": 0.0,
                "rud": clamp(self.roll_rudder(s, right, self.e["heading"], 3.5, 35.0), -1, 1),
                "thr": self.loops.throttle(0.0, dt, 0.5), "brake_l": brake, "brake_r": brake}

    def do_around(self, s, dt, at, x, right):
        """Climbs straight along the runway, the one path known clear, to a safe height."""
        self.set_flaps(self.p["flaps"]["takeoff"])
        if s["alt"] > self.safe:
            if not self.rejoin:
                raise Abort("go-around")  # hand_back holds the heading and height; re-stage the landing
            self.set_flaps(0)
            self.state, self.flaps_set = "join", None
            self.cued.clear()
        return self.climb_out(s, dt, right)

    def climb_out(self, s, dt, right):
        loops = self.loops
        self.target = {}
        track = line_track(right, s["gs"], self.e["heading"])
        return {"ele": loops.pitch(s, self.p["takeoff"]["pitch"], dt, 4.0),
                "ail": loops.bank(s, turn_bank(s, wrap180(track - s["track"]), 4, 10), dt), "rud": loops.rudder(s),
                "thr": loops.throttle(1.0, dt, 0.8), "brake_l": 0, "brake_r": 0}


PHASES = {c.name: c for c in (Taxi, Takeoff, Route, Circuit, Hold, Orbit, Land)}


class Pilot:
    """The state machine. It needs only readings in and controls out, so a fake aircraft can fly it."""

    def __init__(self, profile, legs, airport, cue=None, event=None, flaps=None, note=None, traffic=None):
        self.profile, self.legs, self.airport = profile, legs, airport
        self.loops = Loops(profile)
        self.cue = cue or (lambda name: None)
        self.event = event or (lambda name, value=0: None)
        self.flaps = flaps or (lambda n: None)
        self.note = note or (lambda d: None)
        self.traffic = traffic or (lambda: [])  # other aircraft: [{"PLANE LATITUDE", "PLANE LONGITUDE", "SIM ON GROUND"}]
        for leg in legs:
            if leg.get("do") not in PHASES:
                raise SimError(f"unknown leg {leg.get('do')!r}: one of {', '.join(PHASES)}")
        self.index, self.phase = -1, None
        self.calm = self.low = 0.0

    @property
    def done(self):
        return self.index >= len(self.legs)

    @property
    def stable(self):
        return self.calm >= self.profile["stable"]["sec"]

    def step(self, s):
        """One reading → the controls to send, or None when nothing should change."""
        dt = self.loops.observe(s)
        if dt == 0.0:
            return None
        if self.phase is None or self.phase.done:
            if self.phase:
                self.cue(f"{self.phase.name}-end")
            self.index += 1
            if self.done:
                self.phase = None
                return None
            leg = self.legs[self.index]
            self.phase = PHASES[leg["do"]](self, leg)
            self.phase.begin(s)
            self.cue(f"{self.phase.name}-start")
        self.guard(s, dt)
        out = self.phase.step(s, dt)
        self.watch_calm(s, dt)
        return out

    def guard(self, s, dt):
        """Reasons to give up rather than film a crash."""
        if abs(s["bank"]) > 65 or abs(s["pitch"]) > 40:
            raise Abort("upset")
        if not s["engine"] and not self.profile.get("glider"):
            raise Abort("engine-out")
        near_ground = isinstance(self.phase, (Takeoff, Land, Taxi))
        self.low = self.low + dt if not near_ground and s["agl"] < self.profile["limits"]["min_agl_m"] else 0.0
        if self.low > 1.0:
            raise Abort("too-low")

    def watch_calm(self, s, dt):
        """How long the aircraft has been steady enough to film."""
        r, lim, t = self.loops.rate, self.profile["stable"], self.phase.target
        ok = abs(r["bank"]) < lim["bank_rate"] and abs(r["pitch"]) < lim["pitch_rate"]
        if "ias" in t:
            ok = ok and abs(s["ias"] - t["ias"]) < lim["kt"]
        if "bank" in t:
            ok = ok and abs(s["bank"] - t["bank"]) < lim["bank"]
        if "alt_err" in t:
            ok = ok and abs(t["alt_err"]) < lim["alt_m"]
        if "line_m" in t:
            ok = ok and abs(t["line_m"]) < lim["line_m"]
        self.calm = self.calm + dt if ok else 0.0


def hand_back(sim, profile, s):
    """Leaves an aircraft someone can take over: autopilot on if it has one, else wings level."""
    if s and not s["ground"]:
        low = s["agl"] < 150  # just after lift-off or on short final: leave it climbing power
        sim.event("THROTTLE_SET", int(16383 * profile["throttle"]["climb" if low else "cruise"]))
        if profile.get("autopilot"):
            sim.event("HEADING_BUG_SET", round(s["hdg"] - s["magvar"]) % 360)
            sim.event("AP_ALT_VAR_SET_ENGLISH", round(s["alt"] / FT / 100) * 100)
            for e in profile["autopilot"]["engage"]:
                sim.event(e)
    else:
        sim.event("THROTTLE_SET", 0)
        if s and s["ground"] and s["gs"] < 2:
            sim.event("PARKING_BRAKE_SET", 1)
    for name in ("AXIS_ELEVATOR_SET", "AXIS_AILERONS_SET", "AXIS_RUDDER_SET"):
        sim.event(name, 0)
    set_brakes(sim, 0, 0)
    sim.pump(0.3)


def set_brakes(sim, left, right):
    sim.event("AXIS_LEFT_BRAKE_SET", round(-16383 + 32766 * left))
    sim.event("AXIS_RIGHT_BRAKE_SET", round(-16383 + 32766 * right))


class Trim:
    """Elevator trim in percent (nose up positive): the profile's value on the ground, then moved
    slowly in the air until the elevator rests near neutral. Whatever was left there is undone."""

    def __init__(self, now, takeoff):
        self.pct, self.takeoff, self.load = now, takeoff, 0.0

    def step(self, ground, agl_m, elevator, dt):
        self.load += clamp(dt, 0, 0.2) / 1.5 * (elevator - self.load)
        if ground:
            self.pct, self.load = self.takeoff, 0.0
        elif agl_m > 25:  # not in the flare
            self.pct = clamp(self.pct + dt * clamp(6 * self.load, -3, 3), -100, 100)
        return self.pct


def lean(alt_ft):
    """Mixture for a piston engine: full rich up to 3,000 ft, then leaner with height. Full rich at
    8,600 ft left a C172 at 61 kt on full power, nose high over a crest."""
    return clamp(1 - 0.035 * (alt_ft - 3000) / 1000, 0.6, 1.0)


def send(sim, c, last):
    for key, name in (("ele", "AXIS_ELEVATOR_SET"), ("ail", "AXIS_AILERONS_SET"), ("rud", "AXIS_RUDDER_SET")):
        sim.event(name, round(-16383 * c[key]))
    sim.event("THROTTLE_SET", round(16383 * clamp(c["thr"], 0, 1)))
    b = (round(c["brake_l"], 2), round(c["brake_r"], 2))
    if b != last.get("brakes"):
        last["brakes"] = b
        set_brakes(sim, *b)


def record(pilot, s, c, fps):
    phase = pilot.phase
    return {"phase": phase.name if phase else None, "stable": pilot.stable,
            "lat": round(s["lat"], 6), "lon": round(s["lon"], 6), "alt_ft": round(s["alt"] / FT, 1),
            "agl_ft": round(s["agl"] / FT, 1), "ias": round(s["ias"], 1), "gs": round(s["gs"], 1),
            "vs_fpm": round(s["vs"] / FT * 60), "pitch": round(s["pitch"], 2), "bank": round(s["bank"], 2),
            "hdg": round(s["hdg"], 1), "track": round(s["track"], 1), "ground": s["ground"], "g": round(s["g"], 2),
            "fps": round(fps or 0, 1), "rates": [round(pilot.loops.rate[k], 2) for k in ("pitch", "bank", "hdg")],
            "c": [round(c[k], 3) for k in ("ele", "ail", "rud", "thr")],
            "target": {k: round(v, 2) for k, v in (phase.target if phase else {}).items()}}


def main():
    args = sys.argv[1:]
    if not args or "--out" not in args:
        sys.exit(__doc__)
    with open(args[0], encoding="utf-8") as f:
        plan = json.load(f)
    out_dir = args[args.index("--out") + 1]
    max_s = float(args[args.index("--max-min") + 1]) * 60 if "--max-min" in args else 1800
    quiet = "--quiet" in args
    os.makedirs(out_dir, exist_ok=True)
    stop = os.path.join(out_dir, "STOP")
    if os.path.exists(stop):
        os.remove(stop)
    profile = load_profile(plan["aircraft"])
    sim = Sim("Sim pilot")
    sim.wait_alive()
    # Airports first: a request in the air would stall the loop.
    airports = {i: sim.airport(i) for i in {leg["airport"] for leg in plan["legs"] if leg.get("airport")}}
    log = open(os.path.join(out_dir, "pilot.jsonl"), "a", encoding="utf-8")

    def write(rec):
        log.write(json.dumps({"t": round(time.time(), 3), **rec}) + "\n")
        log.flush()

    def say(*a):
        print(time.strftime("%H:%M:%S"), *a, flush=True)

    def cue(name):
        write({"cue": name})
        say(name)

    def note(d):
        write(d)
        say("  ", json.dumps(d))

    traffic_at = [0.0]

    def traffic():
        """The latest answer; a new question every 2 s, without waiting for it."""
        if time.perf_counter() - traffic_at[0] > 2:
            traffic_at[0] = time.perf_counter()
            sim.request_traffic(6000)
        return sim.traffic

    pilot = Pilot(profile, plan["legs"], airports.__getitem__, cue=cue, event=sim.event, note=note, traffic=traffic,
                  flaps=lambda n: sim.event("FLAPS_SET", int(16383 * n / max(profile["flaps"]["positions"], 1))))
    sim.event("AUTOPILOT_OFF")
    if profile.get("mixture", True):
        sim.event("MIXTURE_SET", 16383)
    trim = Trim(sim.read([("ELEVATOR TRIM PCT", "percent")])["ELEVATOR TRIM PCT"], profile.get("trim_takeoff", 0))
    watch, trimmed = sim.watch(VARS), time.perf_counter()
    last, seen, s = {}, time.perf_counter(), None
    asked = collections.deque(maxlen=16)
    began, logged, printed, beat, fought, code = time.time(), 0.0, 0.0, 0.0, 0.0, 0
    try:
        while not pilot.done:
            if not sim.poll():
                time.sleep(0.003)
            if sim.on_quit:
                raise Abort("simulator-closed")
            if os.path.exists(stop):
                raise Abort("stop-file")
            if time.time() - began > max_s:
                raise Abort("too-long")
            d = sim.data.get(watch)
            if not d or d["_at"] == seen:
                if time.perf_counter() - seen > 20:
                    raise Abort("no-data")
                continue
            seen = d["_at"]
            s = reading(d)
            # Someone on the real controls: the surfaces are not where we put them.
            # They lag, so compare with everything asked for in the last half second.
            off = len(asked) == asked.maxlen and any(
                not min(a[i] for a in asked) - 0.3 < s[k] < max(a[i] for a in asked) + 0.3
                for i, k in enumerate(("yx", "yy")))
            fought = fought + 1 if off else max(0.0, fought - 0.5)
            if fought > 25 and not profile.get("ignore_controls"):
                note({"controls": {"sent": [round(x, 2) for x in asked[-1]], "found": [round(s["yx"], 2), round(s["yy"], 2)]}})
                raise Abort("controls-taken")
            c = pilot.step(s)
            if c is None:
                continue
            send(sim, c, last)
            if profile.get("mixture", True):
                mix = round(lean(s["alt"] / FT), 2)
                if abs(mix - last.get("mix", 1.0)) >= 0.02:
                    last["mix"] = mix
                    sim.event("MIXTURE_SET", round(16383 * mix))
            asked.append((c["ail"], c["ele"]))
            tick = time.perf_counter()
            if tick - trimmed > 0.1:
                pct = trim.step(s["ground"], s["agl"], c["ele"], tick - trimmed)
                sim.event("ELEVATOR_TRIM_SET", round(163.83 * pct))
                trimmed = tick
            now = time.time()
            if now - beat > 1:
                beat = now
                with open(FLYING, "w") as f:
                    f.write(out_dir)
            if now - logged > 0.2:
                logged = now
                r = record(pilot, s, c, sim.fps)
                write(r)
                if not quiet and now - printed > 5:
                    printed = now
                    say(f"  {r['phase']:8}{'ok' if r['stable'] else '--'} alt {r['alt_ft']:.0f} agl {r['agl_ft']:.0f} "
                        f"ias {r['ias']:.0f} vs {r['vs_fpm']:+d} pitch {r['pitch']:+.1f} bank {r['bank']:+.1f} "
                        f"trk {r['track']:.0f} c {r['c']} fps {r['fps']:.0f} {r['target']}")
        cue("plan-end")
    except Abort as e:
        cue(f"abort-{e}")
        code = 2
    except KeyboardInterrupt:
        cue("abort-interrupted")
        code = 2
    finally:
        if not sim.on_quit:
            hand_back(sim, profile, s)
        sim.close()
        log.close()
        if os.path.exists(FLYING):
            os.remove(FLYING)
    sys.exit(code)


if __name__ == "__main__":
    try:
        main()
    except SimError as e:
        sys.exit(str(e))

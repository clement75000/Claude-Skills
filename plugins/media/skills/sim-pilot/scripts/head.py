"""Films from the pilot's seat with a head that never holds still, as a real pilot's doesn't.

    python -I head.py --aircraft c172 --sec 14 [--looks '[{"at":2,"look":"panel","sec":1.2}]']
                      [--strength 1.0] [--no-scan] [--still]

Moves the camera only, never the aircraft. At the end (or on Ctrl+C) the normal cockpit view is
restored. The head always moves: it drifts and breathes, leads into a roll and looks into the turn,
stays partly level in a bank, sags with g, shakes on the ground and buzzes a little in the air.
Between your glances it makes small ones of its own, as a pilot scans (the panel, a side window);
`--no-scan` stops those. `--strength` scales it all, never below MIN_STRENGTH.

`looks` are glances, in seconds from the start, each turning the head in and out on a smooth curve:
  "look": "panel" | "left" | "right" | "left-down" | "right-down" | "up" | "throttle"
                                       (the aircraft profile's "looks" can add or replace these)
  "look": {"yaw": 20, "pitch": -5}     degrees, right and up positive
  "look": {"lat": 46.55, "lon": 7.98, "alt_ft": 13600}   a place: a peak, a town, a ship, the
                                       sunset's side; followed as the aircraft moves (alt_ft optional)
`--still` holds the seat position with no movement at all, only to check the `seat` of a profile
([right, up, forward] metres from the point the simulator measures cockpit moves from): never film it.
"""
import argparse
import ctypes as C
import json
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import FT, Sim, SimError, bearing_dist, wrap180

HERE = os.path.dirname(os.path.abspath(__file__))
LOOKS = {"panel": (4, -15), "left": (-58, -4), "right": (52, -4), "left-down": (-64, -24),
         "right-down": (58, -24), "up": (0, 14), "throttle": (22, -30)}
REACH = 125  # how far round a belted pilot turns, head and shoulders, in degrees
MIN_STRENGTH = 0.4  # a cockpit seen through a pilot's eyes is never perfectly stable
VARS = [("ROTATION VELOCITY BODY Y", "degrees per second"), ("PLANE BANK DEGREES", "degrees"),
        ("ACCELERATION BODY X", "meters per second squared"), ("ACCELERATION BODY Z", "meters per second squared"),
        ("G FORCE", "gforce"), ("GROUND VELOCITY", "knots"), ("SIM ON GROUND", "bool"),
        ("PLANE LATITUDE", "degrees"), ("PLANE LONGITUDE", "degrees"), ("PLANE ALTITUDE", "feet"),
        ("PLANE HEADING DEGREES TRUE", "degrees"), ("PLANE PITCH DEGREES", "degrees")]
AXES = ("x", "y", "z", "pitch", "bank", "yaw")


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def drift(t, seed, period):
    """A slow wander in -1…1 that doesn't repeat visibly."""
    w = 2 * math.pi / period
    return (math.sin(w * t + seed) + 0.6 * math.sin(1.71 * w * t + 2.3 * seed) + 0.35 * math.sin(3.13 * w * t + seed ** 2)) / 1.95


def ease(x):
    """Minimum-jerk 0…1: a head starts and stops a turn gently, fastest in the middle."""
    x = clamp(x, 0.0, 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def toward(d, k):
    """(yaw, pitch) from the cabin to a place on the ground or in the air."""
    brg, dist = bearing_dist(d["PLANE LATITUDE"], d["PLANE LONGITUDE"], k["lat"], k["lon"])
    yaw = clamp(wrap180(brg - d["PLANE HEADING DEGREES TRUE"]), -REACH, REACH)
    if "alt_ft" not in k:
        return yaw, -4.0
    up = (k["alt_ft"] - d["PLANE ALTITUDE"]) * FT
    nose_up = -d["PLANE PITCH DEGREES"]
    return yaw, clamp(math.degrees(math.atan2(up, max(dist, 1.0))) - nose_up, -35, 25)


def target(g, d):
    k = g["look"]
    if isinstance(k, str):
        yaw, pitch = LOOKS[k]
    elif "lat" in k:
        return toward(d, k)
    else:
        yaw, pitch = k.get("yaw", 0), k.get("pitch", 0)
    # never twice the same spot: eyes land a little off each time
    return yaw + 2.5 * math.sin(12.9898 * g["at"]), pitch + 1.5 * math.sin(78.233 * g["at"])


def glance(looks, t, d=None):
    """(yaw, pitch, weight) of the glance in progress; weight is how far the eyes left the outside."""
    for g in looks:
        a, b = g["at"], g["at"] + g.get("sec", 1.2)
        if a <= t < b + 1.1:
            yaw, pitch = target(g, d)
            ramp = 0.3 + max(abs(yaw), abs(pitch)) / 160  # a bigger turn takes longer
            w = min(ease((t - a) / ramp), 1 - ease((t - b) / ramp))
            if w > 0:
                return yaw, pitch, w
    return 0.0, 0.0, 0.0


def scan(sec, looks=(), seed=None):
    """The small glances a pilot makes unasked, one every 7 to 14 s, kept clear of the scripted ones."""
    r, out = random.Random(seed), []
    t = r.uniform(3, 7)
    while t < sec - 2:
        if not any(g["at"] - 3 < t < g["at"] + g.get("sec", 1.2) + 3 for g in looks):
            if r.random() < 0.6:  # the instruments
                look, s = {"yaw": r.uniform(-6, 8), "pitch": r.uniform(-17, -10)}, r.uniform(0.6, 1.1)
            else:  # a side window
                look, s = {"yaw": r.choice((-1, 1)) * r.uniform(18, 32), "pitch": r.uniform(-6, 0)}, r.uniform(0.8, 1.3)
            out.append({"at": round(t, 2), "look": look, "sec": round(s, 2)})
        t += r.uniform(7, 14)
    return out


def aim(d, t, looks=(), strength=1.0, phase=0.0):
    """Where the head wants to be: metres and degrees from the seat; right, up and right bank positive.
    `d["_roll"]`, the roll rate (degrees per second, right positive), lets the head lead into a turn."""
    strength = max(strength, MIN_STRENGTH)
    ground = d["SIM ON GROUND"] > 0.5
    turn, bank = d["ROTATION VELOCITY BODY Y"], -d["PLANE BANK DEGREES"]
    roll = clamp(0.5 * d.get("_roll", 0.0), -8, 8)
    into = clamp(1.6 * turn, -32, 32) if ground else clamp(0.45 * bank + 1.0 * turn + roll, -24, 24)
    gy, gp, w = glance(looks, t, d)
    into *= 1 - 0.8 * w
    u = t + phase
    return {
        "x": strength * (clamp(-0.012 * d["ACCELERATION BODY X"], -0.03, 0.03) + 0.0009 * gy * w + 0.005 * drift(u, 1.0, 7)),
        "y": strength * (clamp(-0.05 * (d["G FORCE"] - 1), -0.05, 0.03) + 0.003 * drift(u, 2.0, 4.1)),
        "z": strength * (clamp(-0.012 * d["ACCELERATION BODY Z"], -0.05, 0.05) + 0.004 * drift(u, 3.0, 9)),
        "yaw": gy * w + strength * (into + 1.6 * drift(u, 4.0, 6.3)),
        "pitch": gp * w + strength * (0.9 * drift(u, 5.0, 5.2) + (0.12 * abs(bank) if not ground else 0) * (1 - w)),
        "bank": strength * (clamp(-0.22 * bank, -7, 7) + 0.4 * drift(u, 6.0, 8.0)),
    }


class Neck:
    """Critically damped springs: quick for a glance, never a jump."""
    QUICK = {"x": 7.0, "y": 11.0, "z": 6.0, "pitch": 9.0, "bank": 4.0, "yaw": 8.0}

    def __init__(self):
        self.p = dict.fromkeys(AXES, 0.0)
        self.v = dict.fromkeys(AXES, 0.0)

    def step(self, want, dt):
        dt = clamp(dt, 0.0, 0.05)
        for k in AXES:
            w = self.QUICK[k]
            self.v[k] += dt * (w * w * (want[k] - self.p[k]) - 2 * w * self.v[k])
            self.p[k] += dt * self.v[k]
        return self.p


def film(sim, seat, sec, looks=(), strength=1.0, still=False, scanning=True):
    """Runs for `sec` seconds. Returns the frames placed."""
    move = sim.dll.SimConnect_CameraSetRelative6DOF
    move.argtypes, move.restype = [C.c_void_p] + [C.c_float] * 6, C.c_long
    looks = sorted(list(looks) + (scan(sec, looks) if scanning and not still else []), key=lambda g: g["at"])
    phase = random.uniform(0, 1000)  # each shot wanders its own way
    neck, frames = Neck(), 0
    feed = sim.watch(VARS, 3)
    sim.pump(0.3)
    if feed not in sim.data:
        raise SimError("no aircraft data")
    start = last = time.perf_counter()
    seen, prev_bank, roll = None, None, 0.0
    try:
        while True:
            sim.poll()
            d = sim.data[feed]
            if d["_at"] == seen:
                time.sleep(0.001)
                if time.perf_counter() - last > 5:
                    raise SimError("the simulator stopped sending frames")
                continue
            seen, now = d["_at"], time.perf_counter()
            t, dt, last = now - start, now - last, now
            if t >= sec:
                return frames
            bank = -d["PLANE BANK DEGREES"]
            if prev_bank is not None and dt > 0:
                roll += (clamp((bank - prev_bank) / dt, -60, 60) - roll) * min(1.0, dt / 0.25)
            prev_bank = bank
            p = dict.fromkeys(AXES, 0.0) if still else dict(neck.step(aim(dict(d, _roll=roll), t, looks, strength, phase), dt))
            if not still:
                k = max(strength, MIN_STRENGTH)
                if d["SIM ON GROUND"] > 0.5:  # wheels on concrete
                    shake = k * 0.0016 * clamp(d["GROUND VELOCITY"] / 40, 0, 1)
                else:  # engine and air through the seat
                    shake = k * 0.0004
                p["y"] += shake * drift(t, 7.0, 0.13)
                p["pitch"] += 60 * shake * drift(t, 8.0, 0.17)
            if move(sim.h, seat[0] + p["x"], seat[1] + p["y"], seat[2] + p["z"], p["pitch"], -p["bank"], p["yaw"]) != 0:
                raise SimError("the simulator refused the camera move")
            frames += 1
    finally:
        sim.set("CAMERA STATE", "number", 2)
        sim.pump(0.2)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--aircraft", default="c172")
    a.add_argument("--sec", type=float, default=10)
    a.add_argument("--looks", default="[]")
    a.add_argument("--strength", type=float, default=1.0)
    a.add_argument("--no-scan", action="store_true")
    a.add_argument("--seat")
    a.add_argument("--still", action="store_true")
    o = a.parse_args()
    with open(os.path.join(HERE, "..", "aircraft", o.aircraft + ".json"), encoding="utf-8") as f:
        profile = json.load(f)
    LOOKS.update({k: tuple(v) for k, v in profile.get("looks", {}).items()})
    seat = json.loads(o.seat) if o.seat else profile.get("seat")
    if not seat:
        sys.exit(f"{o.aircraft} has no `seat` yet: find it with --still --seat '[x,y,z]' and screenshots")
    looks = json.loads(o.looks)
    unknown = sorted({g["look"] for g in looks if isinstance(g["look"], str)} - set(LOOKS))
    if unknown:
        sys.exit(f"unknown look {', '.join(unknown)}: use {', '.join(LOOKS)}, a yaw/pitch or a lat/lon")
    sim = Sim("Sim pilot head")
    try:
        sim.wait_alive(20)
        n = film(sim, seat, o.sec, looks, o.strength, o.still, not o.no_scan)
        print(f"{n} frames in {o.sec:g} s")
    except KeyboardInterrupt:
        pass
    finally:
        sim.close()


if __name__ == "__main__":
    try:
        main()
    except SimError as e:
        sys.exit(str(e))

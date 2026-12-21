"""Films from the pilot's seat with a head that moves: looks into turns, sags with g, glances.

    python -I head.py --aircraft c172 --sec 14 [--looks '[{"at":2,"look":"panel","sec":1.2}]']
                      [--strength 1.0] [--still]

Moves the camera only, never the aircraft. At the end (or on Ctrl+C) the normal cockpit view is
restored. `looks` are glances, in seconds from the start: panel, left, right, up, throttle, or
{"yaw": 20, "pitch": -5}. `--still` holds the seat position, to check the `seat` of a profile:
[right, up, forward] metres from the point the simulator measures cockpit moves from.
"""
import argparse
import ctypes as C
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import Sim, SimError

HERE = os.path.dirname(os.path.abspath(__file__))
LOOKS = {"panel": (4, -15), "left": (-58, -4), "right": (52, -4), "up": (0, 14), "throttle": (22, -30)}
VARS = [("ROTATION VELOCITY BODY Y", "degrees per second"), ("PLANE BANK DEGREES", "degrees"),
        ("ACCELERATION BODY X", "meters per second squared"), ("ACCELERATION BODY Z", "meters per second squared"),
        ("G FORCE", "gforce"), ("GROUND VELOCITY", "knots"), ("SIM ON GROUND", "bool")]
AXES = ("x", "y", "z", "pitch", "bank", "yaw")


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def drift(t, seed, period):
    """A slow wander in -1…1 that doesn't repeat visibly."""
    w = 2 * math.pi / period
    return (math.sin(w * t + seed) + 0.6 * math.sin(1.71 * w * t + 2.3 * seed) + 0.35 * math.sin(3.13 * w * t + seed ** 2)) / 1.95


def glance(looks, t):
    """(yaw, pitch, weight) of the glance in progress; weight is how far the eyes left the outside."""
    for g in looks:
        a, b = g["at"], g["at"] + g.get("sec", 1.2)
        if a <= t < b:
            k = g["look"]
            yaw, pitch = LOOKS[k] if isinstance(k, str) else (k.get("yaw", 0), k.get("pitch", 0))
            return yaw, pitch, 1.0
    return 0.0, 0.0, 0.0


def aim(d, t, looks=(), strength=1.0):
    """Where the head wants to be: metres and degrees from the seat; right, up and right bank positive."""
    ground = d["SIM ON GROUND"] > 0.5
    turn, bank = d["ROTATION VELOCITY BODY Y"], -d["PLANE BANK DEGREES"]
    into = clamp(1.6 * turn, -32, 32) if ground else clamp(0.45 * bank + 1.0 * turn, -24, 24)
    gy, gp, w = glance(looks, t)
    into *= 1 - 0.8 * w
    return {
        "x": strength * (clamp(-0.012 * d["ACCELERATION BODY X"], -0.03, 0.03) + 0.0009 * gy * w + 0.005 * drift(t, 1.0, 7)),
        "y": strength * (clamp(-0.05 * (d["G FORCE"] - 1), -0.05, 0.03) + 0.003 * drift(t, 2.0, 4.1)),
        "z": strength * (clamp(-0.012 * d["ACCELERATION BODY Z"], -0.05, 0.05) + 0.004 * drift(t, 3.0, 9)),
        "yaw": gy + strength * (into + 1.6 * drift(t, 4.0, 6.3)),
        "pitch": gp + strength * (0.9 * drift(t, 5.0, 5.2) + (0.12 * abs(bank) if not ground else 0) * (1 - w)),
        "bank": strength * (clamp(-0.22 * bank, -7, 7) + 0.4 * drift(t, 6.0, 8.0)),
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


def film(sim, seat, sec, looks=(), strength=1.0, still=False):
    """Runs for `sec` seconds. Returns the frames placed."""
    move = sim.dll.SimConnect_CameraSetRelative6DOF
    move.argtypes, move.restype = [C.c_void_p] + [C.c_float] * 6, C.c_long
    neck, frames = Neck(), 0
    feed = sim.watch(VARS, 3)
    sim.pump(0.3)
    if feed not in sim.data:
        raise SimError("no aircraft data")
    start = last = time.perf_counter()
    seen = None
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
            p = dict.fromkeys(AXES, 0.0) if still else dict(neck.step(aim(d, t, looks, strength), dt))
            if d["SIM ON GROUND"] > 0.5 and not still:  # wheels on concrete
                shake = strength * 0.0016 * clamp(d["GROUND VELOCITY"] / 40, 0, 1)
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
    a.add_argument("--seat")
    a.add_argument("--still", action="store_true")
    o = a.parse_args()
    with open(os.path.join(HERE, "..", "aircraft", o.aircraft + ".json"), encoding="utf-8") as f:
        seat = json.load(f).get("seat")
    seat = json.loads(o.seat) if o.seat else seat
    if not seat:
        sys.exit(f"{o.aircraft} has no `seat` yet: find it with --still --seat '[x,y,z]' and screenshots")
    sim = Sim("Sim pilot head")
    try:
        sim.wait_alive(20)
        n = film(sim, seat, o.sec, json.loads(o.looks), o.strength, o.still)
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

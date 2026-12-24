"""Offline tests: the pilot flies a small fake aircraft, so no simulator is needed.

    python -I test_pilot.py

The fake is not the simulator: it catches wrong signs, stuck phases and broken maths, not tuning.
"""
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pilot as P
import head as H
import scenario as SC
import sounds as SO
import stage as ST
import sim as S
import stage as ST
from sim import FT, KT

FIELD = (45.0, 10.0)  # the runway's middle; its primary end is 09, 1200 m long, at 300 m


def airport(width=30.0):
    def point(north, east, **k):
        lat, lon = S.offset(*FIELD, north, east)
        return {"LAT": lat, "LON": lon, "TYPE": 1, **k}

    points = [point(-150, 0), point(-150, -300), point(-150, -590), point(-60, -590), point(0, -590)]
    return {"icao": "TEST", "LATITUDE": FIELD[0], "LONGITUDE": FIELD[1], "ALTITUDE": 300.0,
            "RUNWAY": [{"LATITUDE": FIELD[0], "LONGITUDE": FIELD[1], "ALTITUDE": 300.0, "HEADING": 90.0,
                        "LENGTH": 1200.0, "WIDTH": width, "SLOPE": 0.0, "SURFACE": 4, "PRIMARY_NUMBER": 9,
                        "PRIMARY_DESIGNATOR": 0, "SECONDARY_NUMBER": 27, "SECONDARY_DESIGNATOR": 0}],
            "TAXI_POINT": points, "TAXI_PARKING": [point(-200, 0, HEADING=0.0)],
            "TAXI_PATH": [{"TYPE": 1, "START": i, "END": i + 1, "WIDTH": 15} for i in range(4)]
            + [{"TYPE": 3, "START": 0, "END": 0, "WIDTH": 15}]}


class Fake:
    """A point-mass aircraft with first-order attitude response, over flat ground at 300 m."""

    def __init__(self, lat, lon, alt, hdg, kt, cg=1.17, pitch=0.0):
        self.lat, self.lon, self.alt, self.hdg, self.v = lat, lon, alt, hdg, kt * KT
        self.pitch, self.bank, self.vs, self.t, self.cg, self.engine = pitch, 0.0, 0.0, 0.0, cg, True
        self.dp = self.db = 0.0

    @property
    def ground(self):
        return self.alt - 300 <= self.cg + 0.02

    def read(self):
        kt = self.v / KT
        return {"t": self.t, "lat": self.lat, "lon": self.lon, "alt": self.alt, "agl": self.alt - 300, "ias": kt,
                "tas": kt, "gs": kt, "vs": self.vs, "pitch": self.pitch, "bank": self.bank, "hdg": self.hdg,
                "track": self.hdg, "ground": self.ground, "beta": 0.0, "yx": 0, "yy": 0, "magvar": 0,
                "engine": self.engine, "g": 1.0, "camera": 2}

    def step(self, c, dt=1 / 30):
        self.t += dt
        bite = min((self.v / (105 * KT)) ** 2, 1.5)
        self.dp += dt * (150 * bite * c["ele"] - 2.5 * self.dp)
        self.db += dt * (150 * bite * c["ail"] - 3.0 * self.db)
        self.pitch += self.dp * dt
        self.bank += self.db * dt
        thrust = 4.4 * c["thr"] * (1 - self.v / 90)
        drag = 0.00065 * self.v ** 2 + (1.2 * (c["brake_l"] + c["brake_r"]) + 0.15 if self.ground else 0)
        if self.ground:
            self.pitch, self.bank = max(self.pitch, 0.0), 0.0
            self.dp = max(self.dp, 0.0) if self.pitch <= 0 else self.dp
            self.hdg += 35 * c["rud"] * min(self.v / 6, 1) * min(1, 20 / max(self.v, 1)) * dt
        else:
            self.hdg += math.degrees(9.81 * math.tan(math.radians(self.bank)) / max(self.v, 15)) * dt
        self.v = max(0.0, self.v + dt * (thrust - drag - 9.81 * self.vs / max(self.v, 10)))
        alpha = min(12.0, 2.0 + 60 * (55 * KT / max(self.v, 5)) ** 2 / 10)  # what level flight needs
        want = self.v * math.sin(math.radians(self.pitch - alpha)) if self.v > 20 else -3.0
        self.vs += clampdt(want - self.vs, 4 * dt)
        self.alt += self.vs * dt
        if self.alt < 300 + self.cg:
            self.alt, self.vs = 300 + self.cg, 0.0
        self.hdg %= 360
        self.lat, self.lon = S.along(self.lat, self.lon, self.hdg, self.v * dt)


def clampdt(x, lim):
    return max(-lim, min(lim, x))


def fly(fake, legs, limit=900, field=airport):
    cues, notes, trace = [], [], []
    p = P.Pilot(P.load_profile("c172"), legs, lambda icao: field(), cue=cues.append, note=notes.append)
    while not p.done and fake.t < limit:
        c = p.step(fake.read())
        if c is None:
            c = {"ele": 0, "ail": 0, "rud": 0, "thr": 0.5, "brake_l": 0, "brake_r": 0}
        fake.step(c)
        trace.append((fake.read(), p.stable))
    return p, cues, notes, trace


class Geometry(unittest.TestCase):
    def test_along_and_track_error_agree(self):
        a = (47.0, 11.0)
        p = S.along(*a, 261.0, 1500, right=40)
        x, right = S.track_error(a, 261.0, p)
        self.assertAlmostEqual(x, 1500, delta=1)
        self.assertAlmostEqual(right, 40, delta=1)

    def test_across_the_date_line(self):
        self.assertAlmostEqual(S.bearing_dist(0, 179.999, 0, -179.999)[1], 222.4, delta=1)

    def test_runway_ends(self):
        ends = {e["id"]: e for e in S.runway_ends(airport())}
        self.assertEqual(set(ends), {"09", "27"})
        self.assertAlmostEqual(ends["27"]["heading"], 270)
        self.assertGreater(ends["27"]["lon"], ends["09"]["lon"])

    def test_line_track_turns_back_to_the_line(self):
        self.assertLess(P.line_track(50, 100, 90), 90)
        self.assertGreater(P.line_track(-50, 100, 90), 90)


class Flying(unittest.TestCase):
    def test_route_height_speed_and_stability(self):
        lat, lon = S.offset(*FIELD, 3000, 0)
        fake = Fake(lat, lon, 1200, 60, 100, pitch=3)
        a = S.offset(lat, lon, 1000, 6000)
        b = S.offset(lat, lon, 7000, 7000)
        p, cues, _, trace = fly(fake, [{"do": "route", "points": [
            {"lat": a[0], "lon": a[1], "alt_ft": 4300, "kt": 100, "name": "a"},
            {"lat": b[0], "lon": b[1], "alt_ft": 4300, "kt": 100, "name": "b"}]}])
        self.assertTrue(p.done)
        self.assertEqual([c for c in cues if c.startswith("wp-")], ["wp-a", "wp-b"])
        end = trace[-1][0]
        self.assertAlmostEqual(end["alt"] / FT, 4300, delta=40)
        self.assertAlmostEqual(end["ias"], 100, delta=4)
        self.assertTrue(any(stable for _, stable in trace))
        self.assertLess(max(abs(s["bank"]) for s, _ in trace), 30)

    def test_orbit_direction_and_radius(self):
        c = S.offset(*FIELD, 5000, 0)
        for way, sign in (("left", -1), ("right", 1)):
            start = S.offset(*c, 0, -sign * 1100)
            fake = Fake(*start, 1000, 0, 90, pitch=3)
            p, cues, _, trace = fly(fake, [{"do": "orbit", "lat": c[0], "lon": c[1], "radius_m": 1000,
                                           "alt_ft": 1000 / FT, "kt": 90, "dir": way}])
            self.assertTrue(p.done)
            self.assertIn("orbit-joined", cues)
            half = trace[len(trace) // 2:]
            self.assertLess(max(abs(S.bearing_dist(*c, s["lat"], s["lon"])[1] - 1000) for s, _ in half), 120)

    def test_takeoff_circuit_and_landing(self):
        e = S.runway_ends(airport())[0]
        lat, lon = S.along(e["lat"], e["lon"], 90, 30)
        fake = Fake(lat, lon, 300 + 1.17, 90, 0)
        p, cues, notes, trace = fly(fake, [{"do": "takeoff", "airport": "TEST", "runway": "09"},
                                           {"do": "circuit", "airport": "TEST", "runway": "09"},
                                           {"do": "land", "airport": "TEST", "runway": "9"}])
        self.assertTrue(p.done, cues)
        order = [c for c in cues if c in ("roll", "rotate", "airborne", "final", "flare", "touchdown", "stopped")]
        self.assertEqual(order, ["roll", "rotate", "airborne", "final", "flare", "touchdown", "stopped"])
        touch = next(n["touchdown"] for n in notes if "touchdown" in n)
        self.assertLess(abs(touch["right_m"]), 5)
        self.assertGreater(touch["x_m"], 0)
        self.assertLess(touch["x_m"], 700)
        self.assertGreater(touch["vs_fpm"], -350)

    def test_backtrack_turns_around_on_the_runway(self):
        spot = airport()["TAXI_PARKING"][0]
        fake = Fake(spot["LAT"], spot["LON"], 300 + 1.17, 0, 0)
        p, cues, _, trace = fly(fake, [{"do": "taxi", "airport": "TEST", "to": "27", "kt": 25}], field=lambda: airport(45.0))
        with self.assertRaises(S.SimError):  # 30 m is too narrow to turn, and only 10 m are left
            fly(Fake(spot["LAT"], spot["LON"], 301.17, 0, 0), [{"do": "taxi", "airport": "TEST", "to": "27"}])
        self.assertTrue(p.done)
        self.assertIn("lineup", cues)
        e = next(e for e in S.runway_ends(airport(45.0)) if e["id"] == "27")
        end = trace[-1][0]
        x, right = S.track_error((e["lat"], e["lon"]), e["heading"], (end["lat"], end["lon"]))
        self.assertAlmostEqual(right, 0, delta=2.5)
        self.assertAlmostEqual(S.wrap180(end["hdg"] - e["heading"]), 0, delta=6)
        self.assertLess(x, 160)
        widest = max(abs(S.track_error((e["lat"], e["lon"]), e["heading"], (s["lat"], s["lon"]))[1])
                     for s, _ in trace if -5 < S.track_error((e["lat"], e["lon"]), e["heading"], (s["lat"], s["lon"]))[0] < 200)
        self.assertLess(widest, e["width_m"] / 2 - 2)

    def test_taxi_reaches_the_runway_lined_up(self):
        spot = airport()["TAXI_PARKING"][0]
        fake = Fake(spot["LAT"], spot["LON"], 300 + 1.17, 0, 0)
        p, cues, _, trace = fly(fake, [{"do": "taxi", "airport": "TEST", "to": "09"}])
        self.assertTrue(p.done, cues)
        self.assertIn("lineup", cues)
        e = S.runway_ends(airport())[0]
        _, right = S.track_error((e["lat"], e["lon"]), 90, (fake.lat, fake.lon))
        self.assertLess(abs(right), 5)
        self.assertLess(abs(S.wrap180(fake.hdg - 90)), 12)


class Safety(unittest.TestCase):
    def pilot(self):
        return P.Pilot(P.load_profile("c172"), [{"do": "hold", "sec": 60}], lambda i: airport())

    def test_gives_up_when_low_or_without_engine(self):
        for alt, engine, why in ((320, True, "too-low"), (1500, False, "engine-out")):
            fake = Fake(*S.offset(*FIELD, 4000, 0), alt, 90, 100, pitch=3)
            fake.engine = engine
            p = self.pilot()
            with self.assertRaises(P.Abort) as caught:
                for _ in range(200):
                    s = fake.read()
                    s["agl"] = alt - 300
                    p.step(s)
                    fake.t += 1 / 30
            self.assertEqual(str(caught.exception), why)

    def test_unknown_leg_is_refused(self):
        with self.assertRaises(S.SimError):
            P.Pilot(P.load_profile("c172"), [{"do": "teleport"}], lambda i: None)

    def test_hand_back_releases_everything(self):
        class Rec:
            def __init__(self):
                self.sent = {}

            def event(self, name, value=0, obj=0):
                self.sent[name] = value

            def pump(self, s):
                pass

        prof = P.load_profile("c172")
        air, low, ground = Rec(), Rec(), Rec()
        s = Fake(*FIELD, 1500, 90, 100).read()
        P.hand_back(air, prof, s)
        P.hand_back(low, prof, {**s, "agl": 20})
        P.hand_back(ground, prof, {**s, "ground": True, "gs": 0})
        for r in (air, low, ground):
            self.assertEqual((r.sent["AXIS_ELEVATOR_SET"], r.sent["AXIS_AILERONS_SET"], r.sent["AXIS_RUDDER_SET"]), (0, 0, 0))
        self.assertIn("AP_MASTER", air.sent)
        self.assertGreater(low.sent["THROTTLE_SET"], 16000)  # never cut the engine just after lift-off
        self.assertEqual(ground.sent["THROTTLE_SET"], 0)
        self.assertEqual(ground.sent["PARKING_BRAKE_SET"], 1)


class Scenes(unittest.TestCase):
    BASE = "[Main]\nTitle=x\n[Sim.0]\nSim=Old\nPilot=P\n[Departure]\nICAO=LPMA\n[SimVars.0]\nLatitude=0\n[Panels]\nPanel.On=True\n"

    def test_flight_file_keeps_the_rest(self):
        scene = {"title": "New", "start": {"at": "air"}, "time": "07:05", "date": "2026-02-01", "weather": {}}
        p = {"lat": -45.5, "lon": 168.25, "alt_ft": 5000, "heading": 10, "kt": 100, "ground": False}
        out = dict(ST.sections(ST.flight_text(self.BASE, scene, p)))
        self.assertEqual(out["Sim.0"]["Sim"], "New")
        self.assertEqual(out["Sim.0"]["Pilot"], "P")
        self.assertEqual(out["Panels"], {"Panel.On": "True"})
        self.assertNotIn("Departure", out)
        self.assertTrue(out["SimVars.0"]["Latitude"].startswith("S45"))
        self.assertTrue(out["SimVars.0"]["Longitude"].startswith("E168"))

    def test_incomplete_save_is_refused(self):
        with self.assertRaises(S.SimError):
            ST.flight_text("[Main]\nTitle=x\n", {"title": "a", "start": {"at": "air"}},
                           {"lat": 0, "lon": 0, "alt_ft": 0, "heading": 0, "kt": 0, "ground": False})


class Novelty(unittest.TestCase):
    A = {"slug": "a", "title": "Cessna", "aircraft": "c172", "place": {"name": "Innsbruck", "lat": 47.26, "lon": 11.34},
         "axes": {"terrain": "alps", "light": "golden", "weather": "scattered", "story": "arrival", "season": "autumn"}}

    def test_the_same_again_is_refused(self):
        self.assertTrue(SC.too_close(self.A, [dict(self.A, slug="b")]))

    def test_a_new_place_and_story_pass(self):
        new = {"slug": "c", "title": "XCub", "aircraft": "xcub", "place": {"name": "Queenstown", "lat": -45, "lon": 168.7},
               "axes": {"terrain": "fjord", "light": "dawn", "weather": "mist", "story": "bush strip", "season": "winter"}}
        self.assertFalse(SC.too_close(new, [self.A]))

    def told(self, **change):
        beats = [{"beat": b, "viewer": "x", "shots": [b]} for b in SC.BEATS]
        return dict({"shots": [{"name": b} for b in SC.BEATS],
                     "story": {"question": "q", "answer": "a", "beats": beats}}, **change)

    def test_a_complete_story_passes(self):
        self.assertEqual(SC.story_problems(self.told()), [])

    def test_shots_without_a_story_are_refused(self):
        self.assertTrue(SC.story_problems({"shots": [{"name": "roll"}]}))
        extra = self.told(shots=[{"name": b} for b in (*SC.BEATS, "pretty")])
        self.assertTrue(any("pretty" in p for p in SC.story_problems(extra)))

    def test_beats_out_of_order_are_refused(self):
        s = self.told()
        s["story"]["beats"].reverse()
        self.assertTrue(any("in that order" in p for p in SC.story_problems(s)))

    def test_too_few_takes_are_refused(self):
        self.assertTrue(SC.shot_problems({"shots": [{"name": "a", "take": "side-arc"}, {"name": "b", "head": {}}]}))
        rich = [{"take": f"epic-{i}"} for i in range(6)] + [{"take": f"t{i}"} for i in range(9)] + [{"head": {}}] * 3
        self.assertEqual(SC.shot_problems({"shots": rich}), [])

    def test_ledger_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "scenarios.jsonl")
            SC.remember(self.A, path)
            self.assertEqual(SC.ledger(path)[0]["slug"], "a")


class SpeedFirst(unittest.TestCase):
    def test_a_slow_aircraft_stops_climbing_then_descends(self):
        v = {"min": 55, "climb": 74}
        self.assertEqual(P.speed_cap(80, v), float("inf"))
        self.assertGreater(P.speed_cap(72, v), 0)
        self.assertAlmostEqual(P.speed_cap(65, v), 0)
        self.assertLess(P.speed_cap(55, v), 0)


class Leaning(unittest.TestCase):
    def test_rich_low_leaner_high(self):
        self.assertEqual(P.lean(1900), 1.0)
        self.assertAlmostEqual(P.lean(8600), 0.804, places=3)
        self.assertEqual(P.lean(30000), 0.6)


class BusyRunway(unittest.TestCase):
    E = {"lat": 47.2600, "lon": 11.3600, "heading": 262.0, "length_m": 2000, "width_m": 45}

    def at(self, metres, right=0.0, ground=True):
        lat, lon = P.along(self.E["lat"], self.E["lon"], self.E["heading"], metres, right)
        return {"PLANE LATITUDE": lat, "PLANE LONGITUDE": lon, "SIM ON GROUND": 1.0 if ground else 0.0}

    def test_an_aircraft_on_the_runway_makes_it_busy(self):
        self.assertTrue(P.runway_busy([self.at(800)], self.E))

    def test_beside_it_flying_or_far_away_does_not(self):
        self.assertFalse(P.runway_busy([self.at(800, right=120)], self.E))
        self.assertFalse(P.runway_busy([self.at(800, ground=False)], self.E))
        self.assertFalse(P.runway_busy([self.at(2600)], self.E))
        self.assertFalse(P.runway_busy([], self.E))


class GoAround(unittest.TestCase):
    """A go-around climbs straight along the runway; it turns back only where the leg says it may."""

    def run_busy_final(self, leg):
        thr = S.offset(*FIELD, 0, -600)
        lat, lon = S.along(*thr, 90.0, -2600)
        fake = Fake(lat, lon, 300 + 1.17 + 160, 90.0, 72)
        other = S.along(*thr, 90.0, 800)  # an airliner on the runway forces the go-around
        busy = [{"PLANE LATITUDE": other[0], "PLANE LONGITUDE": other[1], "SIM ON GROUND": 1.0}]
        p = P.Pilot(P.load_profile("c172"), [{"do": "land", "airport": "TEST", "runway": "09", **leg}],
                    lambda icao: airport(), traffic=lambda: busy)
        bank = 0.0
        try:
            while fake.t < 1200 and not p.done:
                fake.step(p.step(fake.read()) or {"ele": 0, "ail": 0, "rud": 0, "thr": 0.5, "brake_l": 0, "brake_r": 0})
                if p.phase and getattr(p.phase, "state", "") == "around":
                    bank = max(bank, abs(fake.bank))
        except P.Abort as e:
            return str(e), fake, bank
        return None, fake, bank

    def test_climbs_straight_to_the_safe_height_then_stops(self):
        why, fake, bank = self.run_busy_final({})
        self.assertEqual(why, "go-around")
        self.assertGreater(fake.alt - 300, 440)
        self.assertLess(bank, 10)

    def test_rejoins_only_when_allowed(self):
        why, fake, _ = self.run_busy_final({"rejoin": True, "go_around_m": 250})
        self.assertEqual(why, "runway-busy")  # it came back round for a second try


class FinalStart(unittest.TestCase):
    """A final start sits on the path the pilot flies: its glide, aimed past the threshold."""

    class Sim:
        def airport(self, icao):
            return airport()

    def test_on_the_profiles_path(self):
        prof = P.load_profile("c172")
        p = ST.start_point(self.Sim(), {"at": "final", "airport": "TEST", "runway": "09", "metres": 2600}, profile=prof)
        k = prof["land"]
        want = 300 + prof["cg_height_m"] + (2600 + k["aim_m"]) * math.tan(math.radians(k["glide_deg"]))
        self.assertAlmostEqual(p["alt_ft"] * FT, want, delta=1)


class Staging(unittest.TestCase):
    def test_another_aircrafts_systems_are_removed(self):
        text = "\n[Main]\nTitle=x\n\n[Sim.0]\nSim=Big jet\n\n[Engine Parameters.2.0]\nA=1\n\n[FuelSystem.0]\nB=2\n\n[SimVars.0]\nC=3\n"
        out = ST.clean_base(text, "no such aircraft in the store")
        self.assertNotIn("Engine Parameters", out)
        self.assertNotIn("FuelSystem", out)
        for keep in ("[Main]", "[Sim.0]", "[SimVars.0]", "C=3"):
            self.assertIn(keep, out)


class Trimming(unittest.TestCase):
    def test_undoes_what_an_autopilot_left(self):
        trim = P.Trim(81, 15)
        self.assertEqual(trim.step(True, 1, 0, 0.1), 15)
        trim = P.Trim(81, 15)
        for _ in range(600):  # neutral at 19 %: the elevator holds the rest
            trim.step(False, 300, (19 - trim.pct) / 80, 0.1)
        self.assertAlmostEqual(trim.pct, 19, delta=6)


class Head(unittest.TestCase):
    D = {"ROTATION VELOCITY BODY Y": 0, "PLANE BANK DEGREES": 0, "ACCELERATION BODY X": 0,
         "ACCELERATION BODY Z": 0, "G FORCE": 1, "GROUND VELOCITY": 10, "SIM ON GROUND": 1}

    def test_looks_into_the_turn(self):
        right = H.aim(dict(self.D, **{"ROTATION VELOCITY BODY Y": 12}), 0)
        self.assertGreater(right["yaw"], 12)
        air = H.aim(dict(self.D, **{"PLANE BANK DEGREES": -25, "SIM ON GROUND": 0}), 0)  # banked right
        self.assertGreater(air["yaw"], 5)
        self.assertLess(air["bank"], -3)  # the head stays partly level

    def test_a_glance_arrives_without_a_jump(self):
        neck, last, top = H.Neck(), 0.0, 0.0
        for i in range(120):  # back ahead a second after the look, on its eased return
            t = i / 30
            p = neck.step(H.aim(self.D, t, [{"at": 1, "look": "left", "sec": 1.4}]), 1 / 30)
            self.assertLess(abs(p["yaw"] - last), 7)
            last, top = p["yaw"], min(top, p["yaw"])
        self.assertLess(top, -50)
        self.assertGreater(last, -12)

    def test_never_perfectly_still(self):
        level = dict(self.D, **{"SIM ON GROUND": 0})
        for strength in (1.0, 0.0):  # even asked for none, it keeps a little
            neck, yaws = H.Neck(), []
            for i in range(300):
                yaws.append(neck.step(H.aim(level, i / 30, strength=strength), 1 / 30)["yaw"])
            self.assertGreater(max(yaws) - min(yaws), 0.4)
            self.assertLess(max(abs(a - b) for a, b in zip(yaws, yaws[1:])), 0.5)

    def test_a_glance_starts_and_stops_gently(self):
        neck, speeds = H.Neck(), []
        for i in range(120):
            p = neck.step(H.aim(self.D, i / 30, [{"at": 1, "look": "right", "sec": 1.5}]), 1 / 30)
            speeds.append(p["yaw"])
        steps = [abs(b - a) for a, b in zip(speeds, speeds[1:])]
        self.assertLess(steps[30], 0.6)  # the first frame of the turn barely moves
        self.assertGreater(max(steps), 2)

    def test_looks_at_a_place_as_the_aircraft_moves(self):
        d = dict(self.D, **{"SIM ON GROUND": 0, "PLANE LATITUDE": 46.0, "PLANE LONGITUDE": 8.0,
                            "PLANE ALTITUDE": 9000, "PLANE HEADING DEGREES TRUE": 0, "PLANE PITCH DEGREES": 0})
        east, south = S.offset(46.0, 8.0, 0, 5000), S.offset(46.0, 8.0, -5000, 0)
        yaw, pitch = H.target({"at": 0, "look": {"lat": east[0], "lon": east[1], "alt_ft": 9000 + 1640}}, d)
        self.assertAlmostEqual(yaw, 90, delta=1)
        self.assertAlmostEqual(pitch, 5.7, delta=0.5)  # 500 m up, 5 km away
        yaw, _ = H.target({"at": 0, "look": {"lat": south[0], "lon": south[1]}}, d)
        self.assertEqual(abs(yaw), H.REACH)  # behind: as far round as a belted pilot turns

    def test_leads_into_a_roll(self):
        air = dict(self.D, **{"SIM ON GROUND": 0})
        self.assertGreater(H.aim(dict(air, _roll=10), 0)["yaw"], H.aim(air, 0)["yaw"] + 3)

    def test_scans_between_scripted_looks(self):
        mine = [{"at": 10, "look": "left", "sec": 2}]
        glances = H.scan(40, mine, seed=3)
        self.assertTrue(2 <= len(glances) <= 5)
        for g in glances:
            self.assertFalse(7 < g["at"] < 15)
            self.assertLess(abs(g["look"]["yaw"]), 33)
        self.assertEqual(H.scan(40, mine, seed=3), glances)


class Sounds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.media = os.path.join(self.tmp.name, "in")
        os.makedirs(self.media)
        for name in ("Desert Wind.mp3", "Camera Shutter.wav", "Dune.mp3", "notes.txt"):
            with open(os.path.join(self.media, name), "wb"):
                pass
        self.path = os.path.join(self.tmp.name, "scenario.json")
        self.sc = {"slug": "x", "mine": {"é": 1}, "shots": [{"name": "wide"}, {"name": "close"}, {"name": "last"}], "sounds": [
            {"id": "music", "kind": "music", "search": ["cinematic"], "length": [60, 200]},
            {"id": "wind", "kind": "effect", "role": "ambience", "search": ["winds"], "use": [{"shot": "wide"}, {"shot": "close"}]},
            {"id": "click", "kind": "effect", "search": ["shutter"], "use": [{"shot": "last", "at": 1, "dip": 3}]}]}
        SO.write(self.path, self.sc)

    def settle(self):
        SO.assign(self.path, "music", "Dune.mp3", "standard", None, self.media)
        SO.assign(self.path, "wind", "Desert Wind.mp3", "cc-by", "Wind by A", self.media)
        SO.assign(self.path, "click", "Camera Shutter.wav", "standard", None, self.media)
        return SO.read(self.path)

    def test_problems(self):
        self.assertEqual(SC.sound_problems(self.sc), [])
        self.assertEqual(SC.sound_problems({"shots": []}), [])
        self.assertTrue(SC.sound_problems({"sounds": {"a": 1}}))
        self.assertTrue(SC.sound_problems({"sounds": ["wind"]}))
        for n, change, word in ((1, {"use": [{"shot": "gone"}]}, "gone"), (1, {"id": "click"}, "twice"), (0, {"search": []}, "search"),
                                (0, {"kind": "noise"}, "kind"), (2, {"use": []}, "no shot"), (2, {"kind": "music"}, "one music"),
                                (1, {"length": [9, 2]}, "length"), (1, {"role": "loud"}, "role"), (1, {"use": [{"shot": "wide", "at": "2"}]}, "numbers")):
            sounds = [dict(s, **change) if i == n else s for i, s in enumerate(self.sc["sounds"])]
            self.assertTrue(any(word in p for p in SC.sound_problems(dict(self.sc, sounds=sounds))), change)

    def test_a_choice_keeps_the_rest_of_the_file(self):
        got = self.settle()
        self.assertEqual((got["mine"], got["shots"]), (self.sc["mine"], self.sc["shots"]))
        self.assertEqual(got["sounds"][1]["credit"], "Wind by A")
        SO.change(self.path, "wind", skip=True)
        self.assertEqual(SO.state(SO.read(self.path)["sounds"][1], set()), "skipped")
        with self.assertRaises(SO.SoundError):
            SO.change(self.path, "nothing", skip=True)

    def test_licences(self):
        with self.assertRaises(SO.SoundError):
            SO.assign(self.path, "wind", "Desert Wind.mp3", "cc-by", None, self.media)
        with self.assertRaises(SO.SoundError):
            SO.assign(self.path, "wind", "Desert Wind.mp3", None, None, self.media)
        with self.assertRaises(SO.SoundError):
            SO.assign(self.path, "wind", "../scenario.json", "own", None, self.media)
        self.settle()
        SO.assign(self.path, "wind", "Desert Wind.mp3", None, None, self.media)  # said once, known for the next flights
        self.assertEqual(SO.read(self.path)["sounds"][1]["credit"], "Wind by A")
        self.assertEqual(SO.state({"file": "Dune.mp3", "licence": "cc-by"}, {"Dune.mp3"}), "licence")
        self.assertEqual(SO.state({"file": "Gone.mp3", "licence": "own"}, {"Dune.mp3"}), "missing")

    def test_suggestions_and_list(self):
        found = SO.files(self.media)
        self.assertEqual(len(found), 3)
        self.assertEqual(SO.suggest(self.sc["sounds"][1], found), ["Desert Wind.mp3"])
        self.assertEqual(SO.suggest(self.sc["sounds"][0], found), [])
        text = SO.shopping_list(self.sc, self.media)
        for part in (self.media, "`cinematic`", "1:00 to 3:20", "wide, close", "`Desert Wind.mp3`"):
            self.assertIn(part, text)

    def test_place_in_a_long_cut(self):
        sc = self.settle()
        cut = {"beats": [{"shot": "wide", "at": 5, "dur": 4}, {"shot": "close", "at": 9, "dur": 6}, {"shot": "other", "at": 15, "dur": 3},
                         {"shot": "wide", "at": 18, "dur": 4}, {"shot": "last", "at": 22, "dur": 5}]}
        cues, left, credits = SO.place(sc, cut, self.media)
        self.assertEqual([(c["id"], c["at"], c["for"]) for c in cues], [("wind", 5, 10), ("wind", 18, 4), ("click", 23, None)])
        self.assertEqual((left, credits, cues[2]["dip"]), ([], ["Wind by A"], 3))

    def test_place_in_a_short(self):
        cues, left, credits = SO.place(self.settle(), {"clips": [{"shot": "last", "at": 0, "dur": 4}]}, self.media)
        self.assertEqual([(c["id"], c["at"]) for c in cues], [("click", 1)])
        self.assertEqual((len(left), credits), (1, []))
        with self.assertRaises(SO.SoundError):
            SO.place(self.settle(), {"clips": [{"at": 0, "dur": 4}]}, self.media)
        with self.assertRaises(SO.SoundError):
            SO.place(self.sc, {"clips": [{"shot": "last", "at": 0, "dur": 4}]}, self.media)


if __name__ == "__main__":
    unittest.main()

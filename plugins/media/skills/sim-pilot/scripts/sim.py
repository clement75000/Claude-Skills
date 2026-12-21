"""The SimConnect layer of sim-pilot: read and write variables, send events, place and freeze the
aircraft, read airports, create other aircraft. Imported by the other scripts; run on its own it
prints the simulator's state:

    python -I sim.py                  what is loaded, where, and the camera state
    python -I sim.py airport LOWI     its runways, parking and taxi network, from the simulator
"""
import ctypes as C
import math
import os
import struct
import sys
import tempfile
import time

UNUSED = 0xFFFFFFFF
F64, STR256, INITPOS = 4, 9, 11
GROUP_HIGHEST, EVENT_GROUP_IS_PRIORITY = 1, 16
EARTH_M = 6371008.8
FT = 0.3048
KT = 0.514444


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
    raise SimError("SimConnect.dll not found: set SIMCONNECT_DLL, or MSFS_SDK to the SDK folder.")


# A flying pilot touches this file every second, so staging can tell that the aircraft is in use.
FLYING = os.path.join(tempfile.gettempdir(), "sim-pilot.flying")


def being_flown():
    try:
        return time.time() - os.path.getmtime(FLYING) < 5
    except OSError:
        return False


class SimError(RuntimeError):
    pass


# Geometry on a sphere: good to a few cm over an airport, which is what steering needs -----------

def wrap180(a):
    return (a + 180.0) % 360.0 - 180.0


def offset(lat, lon, north_m, east_m):
    return (lat + math.degrees(north_m / EARTH_M),
            lon + math.degrees(east_m / (EARTH_M * math.cos(math.radians(lat)))))


def delta(lat0, lon0, lat, lon):
    """(north, east) metres from the first point to the second, for distances under ~100 km."""
    mid = math.radians((lat0 + lat) / 2)
    return (math.radians(lat - lat0) * EARTH_M,
            math.radians(wrap180(lon - lon0)) * EARTH_M * math.cos(mid))


def bearing_dist(lat0, lon0, lat, lon):
    n, e = delta(lat0, lon0, lat, lon)
    return math.degrees(math.atan2(e, n)) % 360.0, math.hypot(n, e)


def along(lat, lon, heading, metres, right=0.0):
    h = math.radians(heading)
    return offset(lat, lon, metres * math.cos(h) - right * math.sin(h),
                  metres * math.sin(h) + right * math.cos(h))


def track_error(a, heading, p):
    """(along, right) metres of point p in the frame of a line from a on a heading."""
    n, e = delta(a[0], a[1], p[0], p[1])
    h = math.radians(heading)
    return n * math.cos(h) + e * math.sin(h), -n * math.sin(h) + e * math.cos(h)


class Sim:
    def __init__(self, name="Sim pilot"):
        self.dll = C.WinDLL(find_simconnect())
        self.h = C.c_void_p()
        if self.dll.SimConnect_Open(C.byref(self.h), name.encode(), None, 0, None, 0) != 0:
            raise SimError("SimConnect_Open failed: is MSFS running?")
        self._next = 100
        self._reads, self._events, self._sets = {}, {}, {}
        self.data, self.strings, self.objects = {}, {}, {}
        self.exceptions = []
        self.facility = {}
        self.traffic, self._bytype = [], {}
        self.on_quit = False
        self.fps = None
        self.frames = 0
        self.dll.SimConnect_SubscribeToSystemEvent(self.h, 1, b"Frame")

    def wait_alive(self, seconds=120):
        """Waits until the simulator answers: it can go silent for a minute while still drawing."""
        end, waited = time.perf_counter() + seconds, False
        while True:
            try:
                self.read([("SIM ON GROUND", "bool")], timeout=2)
                return waited
            except SimError:
                waited = True
                if time.perf_counter() > end:
                    raise SimError(f"the simulator has not answered for {seconds} s: is a flight loaded?")

    def close(self):
        if self.h:
            self.dll.SimConnect_Close(self.h)
            self.h = None

    def _id(self):
        self._next += 1
        return self._next

    # Messages ------------------------------------------------------------------------------------
    def poll(self):
        """Handles every waiting message; returns how many there were."""
        pp, cb, n = C.c_void_p(), C.c_uint32(), 0
        while self.dll.SimConnect_GetNextDispatch(self.h, C.byref(pp), C.byref(cb)) == 0:
            n += 1
            self._handle(C.string_at(pp, cb.value))
        return n

    def pump(self, seconds):
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            if not self.poll():
                time.sleep(0.004)

    def _handle(self, r):
        kind = struct.unpack_from("<I", r, 8)[0]
        if kind == 1:
            self.exceptions.append(struct.unpack_from("<III", r, 12))  # code, sendId, index
        elif kind == 3:
            self.on_quit = True
        elif kind == 7:
            self.frames += 1
            self.fps = struct.unpack_from("<f", r, 24)[0]
        elif kind == 8:
            req = struct.unpack_from("<I", r, 12)[0]
            if req in self._reads:
                names = self._reads[req]
                if names is None:
                    self.strings[req] = r[40:].split(b"\0")[0].decode("latin-1")
                elif len(r) < 40 + 8 * len(names):
                    raise SimError(f"a variable is unknown to this simulator: {names}")
                else:
                    self.data[req] = dict(zip(names, struct.unpack_from(f"<{len(names)}d", r, 40)))
                    self.data[req]["_at"] = time.perf_counter()
        elif kind == 9:  # data on every object of a type in a radius, one message each
            req, obj = struct.unpack_from("<II", r, 12)
            entry, out_of = struct.unpack_from("<II", r, 28)
            seen = self._bytype.setdefault(req, {})
            names = self._reads.get(req) or []
            if len(r) >= 40 + 8 * len(names) and names:
                seen[obj] = dict(zip(names, struct.unpack_from(f"<{len(names)}d", r, 40)))
            if entry >= out_of:
                self.traffic = list(self._bytype.pop(req, {}).values())
        elif kind == 12:
            req, obj = struct.unpack_from("<II", r, 12)
            self.objects[req] = obj
        elif kind == 28:
            req, uid, parent, typ, _, index, _ = struct.unpack_from("<7I", r, 12)
            self.facility.setdefault(req, {"rows": [], "end": False})["rows"].append((typ, index, r[40:]))
        elif kind == 29:
            self.facility.setdefault(struct.unpack_from("<I", r, 12)[0], {"rows": []})["end"] = True

    # Other aircraft --------------------------------------------------------------------------------
    def request_traffic(self, radius_m=5000):
        """Asks for every aircraft within radius_m (the user's included); `self.traffic` holds the
        latest answer: [{"PLANE LATITUDE", "PLANE LONGITUDE", "SIM ON GROUND"}…]. Does not wait."""
        if not hasattr(self, "_traffic_def"):
            self._traffic_def = self._id()
            for name, unit in (("PLANE LATITUDE", "degrees"), ("PLANE LONGITUDE", "degrees"), ("SIM ON GROUND", "bool")):
                self.dll.SimConnect_AddToDataDefinition(self.h, self._traffic_def, name.encode(), unit.encode(), F64,
                                                        C.c_float(0), UNUSED)
        req = self._id()
        self._reads[req] = ["PLANE LATITUDE", "PLANE LONGITUDE", "SIM ON GROUND"]
        self.dll.SimConnect_RequestDataOnSimObjectType(self.h, req, self._traffic_def, int(radius_m), 1)

    # Variables -----------------------------------------------------------------------------------
    def watch(self, variables, period=3, obj=0):
        """Follows [(name, unit)…] every sim frame (period 3) or second (4). Returns an id for
        `self.data`. Each name appears in the data without its unit."""
        d = self._id()
        for name, unit in variables:
            self.dll.SimConnect_AddToDataDefinition(self.h, d, name.encode(), unit.encode(), F64,
                                                    C.c_float(0), UNUSED)
        self._reads[d] = [n for n, _ in variables]
        self.dll.SimConnect_RequestDataOnSimObject(self.h, d, d, obj, period, 0, 0, 0, 0)
        return d

    def read(self, variables, timeout=3.0, obj=0):
        d = self.watch(variables, 1, obj)
        end = time.perf_counter() + timeout
        while d not in self.data and time.perf_counter() < end:
            self.pump(0.02)
        if d not in self.data:
            raise SimError(f"no answer for {variables[0][0]}… (exceptions {self.exceptions[-3:]})")
        return self.data.pop(d)

    def title(self):
        d = self._id()
        self.dll.SimConnect_AddToDataDefinition(self.h, d, b"TITLE", None, STR256, C.c_float(0), UNUSED)
        self._reads[d] = None
        self.dll.SimConnect_RequestDataOnSimObject(self.h, d, d, 0, 1, 0, 0, 0, 0)
        end = time.perf_counter() + 3
        while d not in self.strings and time.perf_counter() < end:
            self.pump(0.02)
        return self.strings.get(d)

    def set(self, name, unit, value, obj=0):
        self.set_many([(name, unit)], [value], obj)

    def set_many(self, variables, values, obj=0):
        key = tuple(variables)
        if key not in self._sets:
            d = self._sets[key] = self._id()
            for name, unit in variables:
                self.dll.SimConnect_AddToDataDefinition(self.h, d, name.encode(), unit.encode(), F64,
                                                        C.c_float(0), UNUSED)
        buf = struct.pack(f"<{len(values)}d", *values)
        self.dll.SimConnect_SetDataOnSimObject(self.h, self._sets[key], obj, 0, 0, len(buf), buf)

    def event(self, name, value=0, obj=0):
        if name not in self._events:
            self._events[name] = self._id()
            self.dll.SimConnect_MapClientEventToSimEvent(self.h, self._events[name], name.encode())
        self.dll.SimConnect_TransmitClientEvent(self.h, obj, self._events[name],
                                                C.c_uint32(int(value) & 0xFFFFFFFF),
                                                GROUP_HIGHEST, EVENT_GROUP_IS_PRIORITY)

    # The aircraft --------------------------------------------------------------------------------
    def place(self, lat, lon, alt_ft, heading, kt, pitch=0.0, bank=0.0, ground=False, obj=0):
        """Puts the aircraft there, at that indicated speed. Pitch: nose up is positive here."""
        key = "initpos"
        if key not in self._sets:
            d = self._sets[key] = self._id()
            self.dll.SimConnect_AddToDataDefinition(self.h, d, b"Initial Position", None, INITPOS,
                                                    C.c_float(0), UNUSED)
        buf = struct.pack("<6d2I", lat, lon, alt_ft, -pitch, bank, heading % 360, int(ground), int(kt))
        self.dll.SimConnect_SetDataOnSimObject(self.h, self._sets[key], obj, 0, 0, len(buf), buf)

    def freeze(self, on, obj=0):
        for e in ("FREEZE_LATITUDE_LONGITUDE_SET", "FREEZE_ALTITUDE_SET", "FREEZE_ATTITUDE_SET"):
            self.event(e, 1 if on else 0, obj)

    def create(self, title, tail, lat, lon, alt_ft, heading, kt=0, ground=False, timeout=15):
        """Another aircraft, ours to move. Returns its object id."""
        req = self._id()

        class Init(C.Structure):
            _pack_ = 1
            _fields_ = [(n, C.c_double) for n in ("lat", "lon", "alt", "pitch", "bank", "hdg")] + [
                ("ground", C.c_uint32), ("kt", C.c_uint32)]

        self.dll.SimConnect_AICreateNonATCAircraft(
            self.h, title.encode(), tail.encode(),
            Init(lat, lon, alt_ft, 0, 0, heading % 360, int(ground), int(kt)), req)
        n = len(self.exceptions)
        end = time.perf_counter() + timeout
        while req not in self.objects and time.perf_counter() < end:
            self.pump(0.05)
            if len(self.exceptions) > n:
                raise SimError(f"could not create {title!r}: exception {self.exceptions[-1][0]}")
        if req not in self.objects:
            raise SimError(f"could not create {title!r}: no answer")
        obj = self.objects[req]
        self.dll.SimConnect_AIReleaseControl(self.h, obj, self._id())
        return obj

    def remove(self, obj):
        self.dll.SimConnect_AIRemoveObject(self.h, obj, self._id())

    # Flights -------------------------------------------------------------------------------------
    def save_flight(self, path_without_ext, title):
        return self.dll.SimConnect_FlightSave(self.h, path_without_ext.encode("mbcs"), title.encode(), b"", 0)

    def load_flight(self, path):
        return self.dll.SimConnect_FlightLoad(self.h, path.encode("mbcs"))

    # Airports ------------------------------------------------------------------------------------
    FACILITY = {
        0: ("AIRPORT", [("LATITUDE", "d"), ("LONGITUDE", "d"), ("ALTITUDE", "d"), ("MAGVAR", "f")]),
        1: ("RUNWAY", [("LATITUDE", "d"), ("LONGITUDE", "d"), ("ALTITUDE", "d"), ("HEADING", "f"),
                       ("LENGTH", "f"), ("WIDTH", "f"), ("SLOPE", "f"), ("SURFACE", "i"),
                       ("PRIMARY_NUMBER", "i"), ("PRIMARY_DESIGNATOR", "i"),
                       ("SECONDARY_NUMBER", "i"), ("SECONDARY_DESIGNATOR", "i")]),
        14: ("TAXI_POINT", [("TYPE", "i"), ("BIAS_X", "f"), ("BIAS_Z", "f")]),
        15: ("TAXI_PARKING", [("TYPE", "i"), ("NAME", "i"), ("NUMBER", "I"), ("HEADING", "f"),
                              ("RADIUS", "f"), ("BIAS_X", "f"), ("BIAS_Z", "f")]),
        16: ("TAXI_PATH", [("TYPE", "i"), ("WIDTH", "f"), ("START", "i"), ("END", "i")]),
    }

    def airport(self, icao, tries=3):
        """Runways, taxi network and stands. Asks again: a good airport is sometimes unknown once."""
        for left in reversed(range(tries)):
            try:
                return self._airport(icao)
            except SimError:
                if not left:
                    raise
                self.pump(1.5)

    def _airport(self, icao, timeout=10):
        d = self._id()

        def add(s):
            self.dll.SimConnect_AddToFacilityDefinition(self.h, d, s.encode())

        add("OPEN AIRPORT")
        for f, _ in self.FACILITY[0][1]:
            add(f)
        for t in (1, 14, 15, 16):
            name, fields = self.FACILITY[t]
            add(f"OPEN {name}")
            for f, _ in fields:
                add(f)
            add(f"CLOSE {name}")
        add("CLOSE AIRPORT")
        n = len(self.exceptions)
        self.dll.SimConnect_RequestFacilityData(self.h, d, d, icao.encode(), b"")
        end = time.perf_counter() + timeout
        while not self.facility.get(d, {}).get("end") and time.perf_counter() < end:
            self.pump(0.05)
            if len(self.exceptions) > n:
                raise SimError(f"airport {icao}: exception {self.exceptions[-1]}")
        rows = self.facility.pop(d, {"rows": []})["rows"]
        out = {"icao": icao, "RUNWAY": [], "TAXI_POINT": [], "TAXI_PARKING": [], "TAXI_PATH": []}
        for typ, index, raw in rows:
            if typ not in self.FACILITY:
                continue
            name, fields = self.FACILITY[typ]
            rec = dict(zip([f for f, _ in fields], struct.unpack_from("<" + "".join(c for _, c in fields), raw)))
            if typ == 0:
                out.update(rec)
            else:
                out[name].append((index, rec))
        if "LATITUDE" not in out:
            raise SimError(f"airport {icao}: the simulator does not know it")
        for k in ("RUNWAY", "TAXI_POINT", "TAXI_PARKING", "TAXI_PATH"):
            out[k] = [r for _, r in sorted(out[k], key=lambda x: x[0])]
        for k in ("TAXI_POINT", "TAXI_PARKING"):
            for r in out[k]:
                r["LAT"], r["LON"] = offset(out["LATITUDE"], out["LONGITUDE"], r["BIAS_Z"], r["BIAS_X"])
        return out


DESIGNATOR = {0: "", 1: "L", 2: "R", 3: "C", 4: "W", 5: "A", 6: "B"}
SOFT = {1, 3, 5, 6, 8, 9, 11, 12, 13, 14, 21, 22}


def runway_ends(airport):
    """Every runway end as {id, lat, lon, alt_ft, heading (true), length_m, width_m, soft}: the
    pavement end you start from or land on, and the heading you roll."""
    ends = []
    for r in airport["RUNWAY"]:
        for side, turn in (("PRIMARY", 0.0), ("SECONDARY", 180.0)):
            hdg = (r["HEADING"] + turn) % 360
            lat, lon = along(r["LATITUDE"], r["LONGITUDE"], hdg, -r["LENGTH"] / 2)
            ends.append({"id": f"{r[side + '_NUMBER']:02d}{DESIGNATOR.get(r[side + '_DESIGNATOR'], '')}",
                         "lat": lat, "lon": lon, "alt_ft": r["ALTITUDE"] / FT, "heading": hdg,
                         "length_m": r["LENGTH"], "width_m": r["WIDTH"], "slope": r["SLOPE"],
                         "water": r["SURFACE"] in (2, 26, 27, 28, 29, 30), "soft": r["SURFACE"] in SOFT})
    return ends


STATE = [("PLANE LATITUDE", "degrees"), ("PLANE LONGITUDE", "degrees"), ("PLANE ALTITUDE", "feet"),
         ("PLANE ALT ABOVE GROUND", "feet"), ("AIRSPEED INDICATED", "knots"),
         ("GROUND VELOCITY", "knots"), ("PLANE HEADING DEGREES TRUE", "degrees"),
         ("SIM ON GROUND", "bool"), ("GENERAL ENG COMBUSTION:1", "bool"), ("CAMERA STATE", "number"),
         ("LOCAL TIME", "seconds"), ("AMBIENT WIND VELOCITY", "knots"),
         ("AMBIENT WIND DIRECTION", "degrees"), ("AMBIENT VISIBILITY", "meters")]
IN_FLIGHT_CAMERAS = {2, 3, 4, 5, 6, 7, 8, 9, 10}

if __name__ == "__main__":
    try:
        sim = Sim()
        if sys.argv[1:2] == ["airport"]:
            a = sim.airport(sys.argv[2].upper())
            print(a["icao"], round(a["LATITUDE"], 5), round(a["LONGITUDE"], 5), f"{a['ALTITUDE'] / FT:.0f} ft")
            for e in runway_ends(a):
                print(f"  runway {e['id']:4} {e['heading']:5.1f}° true  {e['length_m']:.0f} x {e['width_m']:.0f} m"
                      f"{'  soft' if e['soft'] else ''}{'  water' if e['water'] else ''}")
            print(f"  {len(a['TAXI_PARKING'])} parking, {len(a['TAXI_POINT'])} taxi points, {len(a['TAXI_PATH'])} paths")
        else:
            print(sim.title())
            for k, v in sim.read(STATE).items():
                if k[0] != "_":
                    print(f"  {k:28} {v:.4f}")
    except SimError as e:
        sys.exit(str(e))

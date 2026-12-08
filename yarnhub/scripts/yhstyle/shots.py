"""The style's shot vocabulary as camrig specs (yarnhub skill; runs inside Blender).

Each shot of plan/shots.json has a type (what the lens shows) and a move (how the camera travels): spec(shot, ctx)
turns the two into the cinematic skill's S(...) line, placed from the subject's own size, position and heading, so
a plan written in words becomes cameras without anyone typing coordinates. Every distance, angle and speed here is a
place to start (ESTIMATE, composed to the frames reviewed), and every one can be overridden per shot:

    "subject": "tiger"            the SUBJ_ empty the shot is about ("tiger_in" for its interior set)
    "to": "is2" | "is2.front"     the second thing: what a pov or ots looks at, where a connect ends, the far force
    "look": "tiger.muzzle"        aim here instead of the type's own point
    "from": "tiger.sight"         the point a pov or ots sits at
    "side": "left" | "right"      which side of the subject the camera is on (its own left and right)
    "az", "el"                    degrees round and above the subject, instead of the type's own
    "dist": 1.3                   multiply the type's distance      "height": 0.6   lens height in metres
    "lens", "fstop", "scr": [x, y]   lens in full-frame mm; where the look point sits in the frame (0-1, from the top)
    "speed": 0.5                  multiply the move's speed         "out": true     a creep that pulls back
    "pos": [x, y, z], "pos2": [x, y, z]   skip the template: a camera at these world points, aimed at "look"
A shot a template can't say goes in scripts/<name>_cams.py as a hand-written S(...) (references/blender-route.md).

Slow moves run at the measured creep: the picture drifts config.DRIFT["mid"] % of the frame width a second. A slow
move on a subject that travels more than 1.5 m in the shot is carried along with it; lock, float and pan stay put.
"""
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

from . import bl, config

CINE = os.environ.get("CINE_SCRIPTS") or os.path.expanduser("~/.claude/skills/cinematic-3d-animation/scripts")
if CINE not in sys.path:
    sys.path.insert(0, CINE)
import camrig  # noqa: E402
from camrig import S, orb, path, pt, wld  # noqa: E402

Z = Vector((0.0, 0.0, 1.0))
PUSH = 0.05               # a creep closes 5 % of its distance a second: measured on the built cameras, the subject
                          # then drifts 1.3-2.2 % of the frame width a second, inside the reference's 1.1-2.3
FLOW = 1.5                # most of the picture lies behind the subject and moves less than it does: slides, arcs and
                          # rises run this much faster than the target so the picture as a whole drifts at it
POV_LENS = {"sight": 85, "slit": 28, "binoculars": 200, "scope": 120, "periscope": 60, "reflector": 50}
UNMAGNIFIED = ("slit", "reflector")       # the eye's own view: the lens stays as it is, however far the target
MIN_LENS = 18.0           # the widest lens the build will reach for to clear a wall: wider bends a tank out of shape
CARRIED = ("creep", "arc", "rise", "drift")


class Ctx:
    """What the templates read: the scene's subjects and points, the frame's shape, and the events."""

    def __init__(self, events=()):
        self.sc = bpy.context.scene
        self.subj = bl.subjects()
        self.pts = bl.points()
        self.extra = {}                         # key -> object, for effects the cameras follow (a shell in flight)
        self.rides = {}                         # shot name -> "smooth" or "body" when its camera travels with its subject
        r = self.sc.render
        self.aspect = (r.resolution_x * r.pixel_aspect_x) / (r.resolution_y * r.pixel_aspect_y)
        self.hs = 36.0 if self.aspect >= 1 else 36.0 * self.aspect       # the frame's width and height in sensor mm
        self.vs = 36.0 / self.aspect if self.aspect >= 1 else 36.0
        self.events = list(events)

    # ---- framing
    def frame_w(self, d, lens):
        return d * self.hs / lens

    def dist(self, width, fill, lens):
        """How far back a `width` metres wide thing fills `fill` of the frame's width."""
        return width / fill * lens / self.hs

    def dist_h(self, height, fill, lens):
        return height / fill * lens / self.vs

    # ---- where things are
    def st(self, name, t):
        if name not in self.subj:
            raise KeyError(f"no subject {name!r} in the scene (SUBJ_{name}); it has: {', '.join(sorted(self.subj))}")
        bl.set_time(t)
        return bl.state(self.subj[name])

    def ext(self, name, t):
        """(length, width, height) of the whole subject at time t, gun and all."""
        bl.set_time(t)
        return bl.extent(self.subj[name])

    def _now(self, key):
        if key in self.extra:
            return self.extra[key].matrix_world.translation.copy()
        if key in self.pts:
            return self.pts[key].matrix_world.translation.copy()
        name, _, part = key.partition(".")
        if name in self.subj and part in ("", "mid", "top"):
            s = bl.state(self.subj[name])
            return s["c"] + s["u"] * s["H"] * {"": 0.0, "mid": 0.5, "top": 1.0}[part]
        raise KeyError(f"no point {key!r}: a subject ({', '.join(sorted(self.subj))}), subject.mid, subject.top, or "
                       f"one of {', '.join(sorted(self.pts))}")

    def where(self, key, t):
        if isinstance(key, (list, tuple, Vector)):
            return Vector(key)
        bl.set_time(t)
        return self._now(key)

    def face(self, key, t):
        """(position, the level direction it faces) of a point or a subject at time t."""
        bl.set_time(t)
        if key in self.pts:
            p, f = bl.facing(self.pts[key])
        else:
            name = key.partition(".")[0]
            p, f = self._now(key), bl.state(self.subj[name])["f"]
        f = f - Z * f.dot(Z)
        return p, (f.normalized() if f.length > 1e-4 else Vector((0.0, -1.0, 0.0)))

    def snapshot(self):
        s = {}
        for name, root in self.subj.items():
            b = bl.state(root)
            s[name], s[name + ".mid"], s[name + ".top"] = b["c"], b["c"] + b["u"] * b["H"] * 0.5, b["c"] + b["u"] * b["H"]
        for k, o in self.pts.items():
            s[k] = o.matrix_world.translation.copy()
        for k, o in self.extra.items():
            s[k] = o.matrix_world.translation.copy()
        return s

    def at(self, name):
        """camrig's at(t) for a shot about `name`: its centre and heading, plus every subject and point by key."""
        root = self.subj[name]

        def at(t):
            bl.set_time(t)
            b = bl.state(root)
            s = dict(c=b["c"], f=b["f"], u=b["u"], l=b["l"], head=b["c"] + b["u"] * b["H"] * 0.5)
            s.update(self.snapshot())
            return s
        return at

    def aim(self, name, key, t, tag):
        """A point that rides with subject `name` and stands where `key` (a point's key, or a place in the world)
        is at time t (PT_<name>.aim_<tag>): what a camera bolted to an airframe aims at, so that its aim is bolted
        too, and where a man on a moving bridge looks when the shot names nothing. Returns the point's key."""
        bl.set_time(t)
        if isinstance(key, (list, tuple, Vector)):
            p = Vector(key)
        else:
            p = self._now(key if "." in key or key not in self.subj else key + ".mid")
        root = self.subj[name]
        k = f"{name}.aim_{tag}"
        e = self.pts.get(k)
        if e is None:
            e = bl.empty("PT_" + k, root.users_collection[0] if root.users_collection else None, size=0.15,
                         kind="SPHERE")
            self.pts[k] = e
        e.parent = root
        e.matrix_parent_inverse = root.matrix_world.inverted()
        e.location = p
        e.rotation_euler = (0.0, 0.0, 0.0)
        return k

    def travel(self, name, t0, t1):
        return (self.st(name, t1)["c"] - self.st(name, t0)["c"]).length

    def moved(self, name, sh):
        """How far a subject travels inside a shot, from its first frame to its last. Not to the next shot's first
        frame: a jump in time on the cut (blockout.drive(..., "cut", ...)) is not travel."""
        return self.travel(name, sh["t0"], max(sh["t0"], sh["t1"] - 1.0 / bl.fps()))


def _side(sh):
    return -1.0 if str(sh.get("side", "left")).lower() in ("right", "r", "-1") else 1.0


def _dir(f, az, el):
    """A unit vector az degrees round from the level direction f (+ toward its left) and el degrees up."""
    f = (f - Z * f.dot(Z)).normalized()
    left = Z.cross(f)
    a, e = math.radians(az), math.radians(el)
    return (f * math.cos(a) + left * math.sin(a)) * math.cos(e) + Z * math.sin(e)


def _world_orb(A, p):
    """camrig orb() numbers in the WORLD basis for a camera at p round the point A."""
    v = p - A
    d = max(v.length, 1e-3)
    return math.degrees(math.atan2(v.x, -v.y)), math.degrees(math.asin(max(-1.0, min(1.0, v.z / d)))), d


def _rel_orb(f, A, p):
    """orb() numbers round A against the level heading f (a subject's own basis)."""
    v = p - A
    d = max(v.length, 1e-3)
    f = (f - Z * f.dot(Z)).normalized()
    left = Z.cross(f)
    return math.degrees(math.atan2(v.dot(left), v.dot(f))), math.degrees(math.asin(max(-1.0, min(1.0, v.z / d)))), d


def _body_orb(b, A, p):
    """orb() numbers round A in a subject's own axes, bank and pitch included (camrig's "body" basis)."""
    v = p - A
    d = max(v.length, 1e-3)
    return (math.degrees(math.atan2(v.dot(b["l"]), v.dot(b["f"]))),
            math.degrees(math.asin(max(-1.0, min(1.0, v.dot(b["u"]) / d)))), d)


def _move(c, sh, look, A, p0, lens, name=None, center=None):
    """The camera starts at p0 aimed at `look` and travels by the shot's move round the point A (where the look
    point is mid-shot). On a subject that travels, a slow move rides along with it: round `center`, the key of the
    point A was taken from, when that is not what the lens is aimed at (an over-the-shoulder shot from a moving
    bridge sits behind the man and looks at a ship fourteen kilometres off)."""
    move, dur, side = sh["move"], sh["t1"] - sh["t0"], _side(sh)
    sp = float(sh.get("speed", 1.0))
    rate = config.DRIFT["mid"] / 100.0 * FLOW * sp
    if p0.z < 0.25:
        p0 = Vector((p0.x, p0.y, 0.25))
    da = math.degrees(rate * c.hs / lens * dur) * side
    push = min(0.35, PUSH * sp * dur) * (-1.0 if sh.get("out") else 1.0)
    de = min(18.0, 3.3 * sp * dur) * (-1.0 if sh.get("down") else 1.0)
    travel = c.moved(name, sh) if name else 0.0
    d0, near = (p0 - A).length, False
    if name:
        b = c.st(name, (sh["t0"] + sh["t1"]) / 2)
        near = d0 < 0.6 * max(b["L"], b["W"])               # within the machine's own length: the camera is on it
    carried = name and move in CARRIED and travel > 1.5
    if name and not carried and travel > 0.3:
        # A held shot from on the machine goes with it: locked to the ground, a ship at 28 knots sails out of a
        # close-up in a tenth of a second. And nothing standing still can hold a subject that covers more than
        # twice the camera's distance in the shot (a jet does 300 m in a second). Farther off and slower, it is a
        # tripod on the shore, and the head follows.
        carried = (move in ("lock", "float", "pan") and near) or travel > 2.0 * d0
    # On a tank or a ship the ride follows the heading and stays level, so the hull's rock under recoil shows. On
    # an aircraft the camera is bolted to the airframe: it climbs and banks with it, or the pilot's shoulder would
    # swing through the frame every time the nose came up.
    basis = "body" if (name and near and c.subj[name].get("air")) else "smooth"
    if carried:
        az, el, d = _body_orb(b, A, p0) if basis == "body" else _rel_orb(b["f"], A, p0)
        kw = dict(look=look, basis=basis, ease="linear", shake=config.SHAKE["ride"])
        if isinstance(center, str) and center != look:
            kw["center"] = center
        # Round a machine under way most of the picture is far off (the sea, the horizon, the sky) and sweeps at
        # the arc's full rate, where round one standing in a street most of it is near and moves less: without
        # FLOW the carried arc and rise land mid-band (measured: 2.9-3.2 % a second with it on the sea and air
        # tests, against the reference's typical 1.1-2.3).
        if move in CARRIED:
            da, de = da / FLOW, de / FLOW
    else:
        az, el, d = _world_orb(A, p0)
        kw = dict(look=look, center=A.copy(), basis="world", ease="linear")
    if move in ("lock", "pan"):
        kw.update(pos=orb(az, el, d), smooth=0.6)         # a head on a tripod follows the vehicle, not its recoil
    elif move == "float":
        kw.update(pos=orb(az, el, d), smooth=0.6, shake=(0.04, 45))
    elif move == "creep":
        kw.update(pos=orb(az, el, d), pos2=orb(az, el, d * (1.0 - push)))
    elif move in ("arc", "drift") and (carried or move == "arc"):
        kw.update(pos=orb(az - da / 2, el, d), pos2=orb(az + da / 2, el, d))
    elif move == "drift":
        right = (A - p0).cross(Z)
        right = right.normalized() if right.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        # The slide is paced by what fills the foreground, not by a subject kilometres off: a camera ten metres
        # above the sea that slid at the rate a ship on the horizon asks for would do 45 m/s over the water.
        slide = right * (rate * c.frame_w(min(d, max(8.0 * p0.z, 100.0)), lens) * dur) * side
        kw.pop("center")
        kw.pop("basis")
        kw.update(pos=wld(*(p0 - slide / 2)), pos2=wld(*(p0 + slide / 2)))
    elif move == "rise":
        kw.update(pos=orb(az, el, d), pos2=orb(az, el + de, d * 1.05))
    elif move == "crane":
        kw.update(pos=orb(az, max(el - 3.0, 1.0), d * 0.78), pos2=orb(az + 12.0 * side, el + 22.0, d * 1.4), ease="soft")
    elif move in ("track", "ride"):
        if not name:
            raise ValueError(f"shot {sh['name']}: a {move} needs one subject to travel with")
        az, el, d = _body_orb(b, A, p0) if basis == "body" else _rel_orb(b["f"], A, p0)
        kw = dict(look=look, basis=basis, ease="linear", shake=config.SHAKE["ride"], pos=orb(az, el, d),
                  pos2=orb(az - (da if move == "track" else 0.0), el, d))
        if isinstance(center, str) and center != look:
            kw["center"] = center
    else:
        raise ValueError(f"shot {sh['name']}: a {sh['type']} shot has no {move!r} move "
                         f"(try {', '.join(config.SHOT_TYPES[sh['type']]['moves'])})")
    if name and travel / max(dur, 1e-3) > 60.0 and kw.get("basis") in ("smooth", "body"):
        # The rig smooths the path it follows over a quarter of a second: nothing to a tank, a metre or two to a
        # jet whose speed is changing, and at 250 m/s a camera in the cockpit would wander through the pilot.
        kw["smooth"] = 0.0 if basis == "body" else min(kw.get("smooth", 0.25), 0.06)
    c.rides[sh["name"]] = kw.get("basis") if kw.get("basis") in ("smooth", "body") else False
    return kw


# ------------------------------------------------------------------------------------------------- the types
def t_hero(sh, c):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    s = c.st(n, tm)
    L, W, _H = c.ext(n, tm)
    # A tank is filmed three-quarter front on a wide lens. A ship is eight times as long as she is high: from
    # there she is a sliver across the frame. She is filmed from fine on the bow through a long lens, so the bow,
    # the turrets and the bridge stack up behind one another and fill the height.
    long = s["L"] >= 5.0 * max(s["W"], s["H"])
    lens = sh.get("lens", 85 if long else 28)
    az = float(sh.get("az", 14 if long else 32)) * side
    sa, ca = abs(math.sin(math.radians(az))), abs(math.cos(math.radians(az)))
    # far enough for the whole machine, gun included, measured from its near face rather than its middle
    d = (c.dist(L * sa + W * ca, 0.92, lens) + (L * ca + W * sa) / 2) * float(sh.get("dist", 1.0))
    h = float(sh.get("height", max(0.5, 0.20 * s["H"])))
    A = c.where(n + ".mid", tm)
    el = math.degrees(math.asin(max(-0.9, min(0.9, (h - A.z) / d)))) if "el" not in sh else float(sh["el"])
    return dict(_move(c, sh, sh.get("look", n + ".mid"), A, A + _dir(s["f"], az, el) * d, lens, n, n + ".mid"),
                lens=lens, scr=(0.5, 0.52))


def t_track(sh, c):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    s = c.st(n, tm)
    L, W, _H = c.ext(n, tm)
    lens = sh.get("lens", 35)
    az = float(sh.get("az", 78)) * side
    sa, ca = abs(math.sin(math.radians(az))), abs(math.cos(math.radians(az)))
    d = (c.dist(L * sa + W * ca, 0.95, lens) + (L * ca + W * sa) / 2) * float(sh.get("dist", 1.0))
    h = float(sh.get("height", max(0.45, 0.16 * s["H"])))
    A = c.where(n + ".mid", tm)
    el = math.degrees(math.asin(max(-0.9, min(0.9, (h - A.z) / d))))
    return dict(_move(c, sh, sh.get("look", n + ".mid"), A, A + _dir(s["f"], az, el) * d, lens, n, n + ".mid"),
                lens=lens, scr=(0.5, 0.52))


def t_muzzle(sh, c):
    n, tm = sh["subject"], (sh["t0"] + sh["t1"]) / 2
    key = sh.get("look") or (n + ".bore" if n + ".bore" in c.pts else n + ".muzzle")   # the bore does not recoil
    A, f = c.face(key, tm)
    s = c.st(n, tm)
    lens = sh.get("lens", 65)
    d = c.dist(s["W"] * 1.15, 0.62, lens) * float(sh.get("dist", 1.0))
    p0 = A + _dir(f, float(sh.get("az", 0.0)) * _side(sh), float(sh.get("el", 0.0))) * d
    p0.z = max(p0.z + float(sh.get("height", 0.0)), 0.3)
    return dict(_move(c, sh, key, A, p0, lens, n), lens=lens, scr=(0.5, 0.5))


def _person(sh, c, default_pt, lens, height_m, az, el, scr, fstop, fill=None):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    key = sh.get("look", f"{n}.{default_pt}")
    if key not in c.pts and key.partition(".")[0] == n:
        hint = (f" The crew inside a vehicle are filmed on a set: build blockout.interior(\"{n}_in\", ...) and "
                f"give the shot \"subject\": \"{n}_in\".") if not n.endswith("_in") else ""
        raise ValueError(f"shot {sh['name']}: no point PT_{key} for a {sh['type']} shot.{hint} Points on {n}: "
                         + (", ".join(sorted(k.partition('.')[2] for k in c.pts if k.startswith(n + "."))) or "none"))
    A, f = c.face(key, tm)
    lens = sh.get("lens", lens)
    d = c.dist_h(height_m, 1.0, lens) * float(sh.get("dist", 1.0))
    p0 = A + _dir(f, float(sh.get("az", az)) * side, float(sh.get("el", el))) * d
    kw = dict(_move(c, sh, key, A, p0, lens, n), lens=lens, scr=scr, fstop=fstop, clip_start=0.01)
    if fill:
        kw["fill"] = fill                       # the eye light: every face keeps a catchlight, even in a dark turret
    return kw


def t_hatch(sh, c):
    return _person(sh, c, "commander", 85, 1.5, 14, -4, (0.5, 0.40), 2.8, sh.get("fill", 6))


def t_eyes(sh, c):
    return _person(sh, c, "gunner", 100, 0.20, 18, 2, (0.5, 0.45), 2.0, sh.get("fill", 0.6))


def t_crew(sh, c):
    return _person(sh, c, "commander", 35, 1.25, 22, 0, (0.5, 0.42), 2.8, sh.get("fill", 1.0))


def t_insert(sh, c):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    key = sh.get("look", n + ".lever")
    if key not in c.pts and "." in key:
        raise ValueError(f"shot {sh['name']}: no point PT_{key} for an insert: give it \"look\": one of "
                         + (", ".join(sorted(k for k in c.pts if k.startswith(n + "."))) or f"(no points on {n})")
                         + (f", or film it on the set (\"subject\": \"{n}_in\")" if not n.endswith("_in") else ""))
    A, f = c.face(key, tm)
    lens = sh.get("lens", 90)
    d = 0.6 * float(sh.get("dist", 1.0))
    p0 = A + _dir(f, float(sh.get("az", 35)) * side, float(sh.get("el", 25))) * d
    return dict(_move(c, sh, key, A, p0, lens, n), lens=lens, scr=(0.5, 0.5), fstop=2.8, clip_start=0.01, insert=True)


def t_ots(sh, c):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    eye = sh.get("from", n + ".commander")
    A, f = c.face(eye, tm)
    lens = sh.get("lens", 40)
    look = sh.get("look") or sh.get("to")
    if not look:
        look = A + f * 80.0 - Z * 1.5                # down the road, where he is looking
        if c.moved(n, sh) > 1.5:                     # ... and the road moves with a ship or a tank under way
            look = c.aim(n, look, tm, sh["name"])
    elif "." not in look and look in c.subj:
        look = look + ".mid"
    left = Z.cross(f)
    p0 = A - f * 1.7 * float(sh.get("dist", 1.0)) + left * side * 0.42 + Z * 0.22
    focus = look
    if (isinstance(look, str) and c.subj[n].get("air") and look.partition(".")[0] != n
            and sh.get("aim", "airframe") != "target" and c.moved(n, sh) > 1.5):
        # In a cockpit the camera is bolted to the airframe, and so is its aim: where the other aircraft is at the
        # middle of the shot, held in the airframe's own axes. He then slides across the windscreen as the two
        # manoeuvre, which is what the pilot sees. An aim that followed him would swing the canopy frame and the
        # pilot's shoulder through the picture instead (a quarter of the frame in three seconds, in the air test).
        look = c.aim(n, look, tm, sh["name"])
    kw = dict(_move(c, sh, look, A, p0, lens, n, eye), lens=lens, scr=(0.5, 0.45), fstop=4.0)
    kw["focus"] = focus
    return kw


def t_pov(sh, c):
    n = sh["subject"]
    eye = sh.get("from", n + ".sight")
    look = sh.get("look") or sh.get("to")
    if not look:
        raise ValueError(f"shot {sh['name']}: a pov needs \"to\": what the optic is aimed at")
    if "." not in look and look in c.subj:
        look = look + ".mid"
    optic = sh.get("optic", "sight")
    lens = sh.get("lens")
    if lens is None:
        lens = POV_LENS.get(optic, 85)
        tgt = str(look).partition(".")[0] if isinstance(look, str) else None
        if optic not in UNMAGNIFIED and tgt in c.subj:
            # a magnifying optic holds its target at about two fifths of the frame, whatever the range
            tm = (sh["t0"] + sh["t1"]) / 2
            rng_m = (c.where(look, tm) - c.where(eye, tm)).length
            lens = min(400.0, max(float(lens), c.hs * rng_m * 0.38 / max(c.ext(tgt, tm)[0], 0.5)))
    # The optic trails its target by a fifth of a second, a hand on the traverse wheel. That is two metres behind a
    # tank and fifty behind a jet, which would leave the gunsight looking at empty sky: past 30 m/s the trail is
    # held to the same six metres, and the rig's own smoothing to a frame or two.
    tgt = str(look).partition(".")[0] if isinstance(look, str) else None
    v = c.moved(tgt, sh) / max(sh["t1"] - sh["t0"], 1e-3) if tgt in c.subj else 0.0
    kw = dict(pos=pt(eye), look=look, lens=lens, scr=(0.5, 0.5), ease="linear", lag=0.2 * min(1.0, 30.0 / max(v, 1e-3)),
              clip_start=0.05)
    if v > 60.0:
        kw["smooth"] = 0.06
    if sh["move"] == "float":
        kw["shake"] = (0.03, 50)
    return kw


def t_shell(sh, c):
    key = "fx.shell." + sh["name"]
    ev = next((e for e in c.events if e.get("shell") == sh["name"]), None)
    if key not in c.extra or ev is None:
        raise ValueError(f"shot {sh['name']}: a shell shot needs a fire event with \"shell\": \"{sh['name']}\"")
    target = ev["target"]
    if isinstance(target, str) and "." not in target:
        target += ".mid"
    k = float(ev.get("calibre", 88.0)) / 88.0             # a 380 mm shell is four times an 88's size: stand off by it
    back, up = 0.8 * k * float(sh.get("dist", 1.0)), float(sh.get("height", 0.11 * k))   # the round fills ~8 % of the width
    aim = c.extra[key].get("aim")
    if aim is None:                                        # an older build's round: look at the target itself
        last = {}

        def pos(s, kk):
            v = (s[target] if isinstance(target, str) else Vector(target)) - s[key]
            if v.length > 0.5:
                last["d"] = v.normalized()
            d = last.get("d", Vector((0.0, -1.0, 0.0)))
            return s[key] - d * back + Z * up
        look = target if isinstance(target, str) else Vector(target)
    else:
        # The round flies straight to where its target will be. The camera rides its line and looks down it, so
        # the view holds steady however the target moves and however close the round has come by the cut.
        aim = Vector(aim)
        d = aim - c.where(key, sh["t0"])
        d = d.normalized() if d.length > 1e-3 else Vector((0.0, -1.0, 0.0))

        def pos(s, kk):
            return s[key] - d * back + Z * up
        look = aim + Z * up - d * min(0.5, back * 0.5)     # on its line, just short of the plate it will strike
    return dict(pos=pos, look=look, lens=sh.get("lens", 24), scr=(0.5, 0.5), ease="linear", smooth=0.08,
                shake=(0.06, 8))


def t_impact(sh, c):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    ev = next((e for e in c.events if e.get("macro") == sh["name"]), None)
    key = sh.get("look") or (ev and ev.get("target")) or n + ".front"
    if "." not in key:
        key += ".mid"
    A, f = c.face(key, tm)
    lens = sh.get("lens", 100)
    # 1.7 m from the plate is the close-up of a tank gun's strike on a tank. A 380 mm shell on a battleship is a
    # bigger event on a bigger thing: stand off by the calibre and by the root of the target's length (45 m from
    # Hood, where the frame is 16 m across and holds the strike and the structure round it).
    tgt = key.partition(".")[0]
    k = math.sqrt(max(c.st(tgt, tm)["L"], 1.0) / 7.0) * float((ev or {}).get("calibre", 88.0)) / 88.0 if tgt in c.subj else 1.0
    k = k if k >= 1.3 else 1.0
    d = 1.7 * k * float(sh.get("dist", 1.0))
    p0 = A + _dir(f, float(sh.get("az", 28)) * side, float(sh.get("el", 8))) * d
    # a plate in its own shadow gives the grade nothing to work with: a soft key from the lens side
    return dict(_move(c, sh, key, A, p0, lens, n), lens=lens, scr=(0.5, 0.5), fstop=2.8, clip_start=0.02,
                fill=sh.get("fill", 14 * k * k))


def _fast(sh, c, d, lens):
    """The subject's name when it crosses more than a quarter of the frame during the shot (two jets seen from
    above cover 350 m in a second and a half): the camera then travels with it. A tank or a ship does not, and
    the camera stands where it is."""
    n = sh["subject"]
    return n if c.moved(n, sh) > 0.25 * c.frame_w(d, lens) else None


def _pair(sh, c, tm):
    """The look of a shot about two forces: a callable on both mid points, their midpoint now, and their spread."""
    n = sh["subject"]
    to = sh.get("to")
    s = c.st(n, tm)
    if not to:
        return n + ".mid", c.where(n + ".mid", tm), None, s
    b = to if "." in to else to + ".mid"
    a = n + ".mid"
    pa, pb = c.where(a, tm), c.where(b, tm)
    return (lambda st_: (st_[a] + st_[b]) / 2), (pa + pb) / 2, (pa - pb).length, s


def t_top(sh, c):
    tm, side = (sh["t0"] + sh["t1"]) / 2, _side(sh)
    look, A, spread, s = _pair(sh, c, tm)
    lens = sh.get("lens", 35)
    span = (spread + 2.5 * s["L"]) if spread else 6.0 * s["L"]
    d = c.dist(span, 0.62, lens) * float(sh.get("dist", 1.0))
    el = float(sh.get("el", 62.0))
    if "az" in sh or not spread:
        az = float(sh.get("az", 0.0)) * side
    else:
        # two forces: the map is turned so the line between them lies across the frame, the shot's own subject at
        # the left ("side": "right" puts it at the right). North is up only when "az": 0 says so.
        to = sh["to"] if "." in sh["to"] else sh["to"] + ".mid"
        ab = c.where(to, tm) - c.where(sh["subject"] + ".mid", tm)
        az = math.degrees(math.atan2(ab.y, ab.x)) + (180.0 if side < 0 else 0.0)
    a, e = math.radians(az), math.radians(el)
    p0 = A + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d
    return dict(_move(c, sh, sh.get("look", look), A, p0, lens, _fast(sh, c, d, lens)), lens=lens, scr=(0.5, 0.5))


def t_wide(sh, c, az0=40.0, el0=4.0, fill0=0.24):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    look, A, spread, s = _pair(sh, c, tm)
    lens = sh.get("lens", 28)
    width = (spread + s["L"]) if spread else max(s["L"], s["W"]) / float(sh.get("fill", fill0)) * 0.62
    d = c.dist(width, 0.62, lens) * float(sh.get("dist", 1.0))
    az, el = float(sh.get("az", az0)) * side, float(sh.get("el", el0))
    p0 = A + _dir(s["f"], az, el) * d
    if "height" in sh:
        p0.z = float(sh["height"])
    return dict(_move(c, sh, sh.get("look", look), A, p0, lens, _fast(sh, c, d, lens) if spread else n, look),
                lens=lens, scr=(0.5, 0.56))


def t_aftermath(sh, c):
    return t_wide(sh, c, az0=150.0, el0=9.0, fill0=0.30)


def t_pass(sh, c):
    n, tm, side = sh["subject"], (sh["t0"] + sh["t1"]) / 2, _side(sh)
    s = c.st(n, tm)
    lens = sh.get("lens", 50)
    p0 = s["c"] + s["l"] * side * (s["W"] / 2 + 4.0 * float(sh.get("dist", 1.0))) + s["f"] * float(sh.get("ahead", 0.0))
    p0.z = float(sh.get("height", 0.9))
    kw = dict(pos=wld(*p0), look=sh.get("look", n + ".mid"), lens=lens, scr=(0.5, 0.5), ease="linear", lag=0.12)
    return kw


def t_connect(sh, c):
    a, side = sh["subject"], _side(sh)
    to = sh.get("to")
    if not to:
        raise ValueError(f"shot {sh['name']}: a connect needs \"to\": where the move ends")
    b = to.partition(".")[0]
    sa, sb = c.st(a, sh["t0"]), c.st(b, sh["t1"])
    ab = sb["c"] - sa["c"]
    gap = ab.length
    u = ab.normalized()
    left = Z.cross(u)
    pa = sa["c"] - u * sa["L"] * 1.1 + left * side * sa["W"] * 0.9 + Z * (sa["H"] + 0.6)
    pb = sb["c"] - u * sb["L"] * 1.7 + left * side * sb["W"] * 1.1 + Z * (sb["H"] * 0.75)
    mid = (pa + pb) / 2 + Z * (2.5 + 0.05 * gap) + left * side * 0.04 * gap
    return dict(pos=path([(0.0, wld(*pa)), (0.5, wld(*mid)), (1.0, wld(*pb))]), look=a + ".top",
                look2=to if "." in to else b + ".mid", lwin=(0.05, 0.55), lens=sh.get("lens", 28), scr=(0.5, 0.5),
                ease="soft")


TYPES = dict(hero=t_hero, track=t_track, muzzle=t_muzzle, hatch=t_hatch, eyes=t_eyes, crew=t_crew, insert=t_insert,
             ots=t_ots, pov=t_pov, shell=t_shell, impact=t_impact, top=t_top, wide=t_wide, aftermath=t_aftermath,
             connect=t_connect)
TYPES["pass"] = t_pass
# who shakes when a gun fires or a round lands: shots on that vehicle (or inside it), not the far wides
SHAKEN = ("hero", "track", "muzzle", "hatch", "eyes", "crew", "insert", "ots", "pov", "impact", "pass")


def spec(sh, c):
    """One shot of plan/shots.json as a camrig S(...)."""
    for k in ("subject", "type", "move"):
        if not sh.get(k) or "TODO" in str(sh[k]):
            raise ValueError(f"shot {sh.get('name')}: \"{k}\" is not filled in")
    if sh["subject"] not in c.subj:
        raise ValueError(f"shot {sh['name']}: no subject {sh['subject']!r} in the scene (SUBJ_{sh['subject']}); "
                         f"it has: {', '.join(sorted(c.subj))}")
    if "pos" in sh:                               # explicit world points instead of a template
        if not sh.get("look"):
            raise ValueError(f"shot {sh['name']}: \"pos\" needs a \"look\"")
        kw = dict(pos=wld(*sh["pos"]), look=sh["look"], lens=sh.get("lens", 35), ease="linear")
        if "pos2" in sh:
            kw["pos2"] = wld(*sh["pos2"])
    else:
        if sh["type"] not in TYPES:
            raise ValueError(f"shot {sh['name']}: type {sh['type']!r} is not one of {', '.join(TYPES)}")
        kw = TYPES[sh["type"]](sh, c)
    if "scr" in sh:
        kw["scr"] = tuple(sh["scr"])
    if "fstop" in sh:
        kw["fstop"] = sh["fstop"]
    if not kw.get("fstop"):
        kw.pop("fstop", None)
        kw.pop("focus", None)
    base = sh["subject"][:-3] if sh["subject"].endswith("_in") else sh["subject"]
    hits = []
    if sh["type"] in SHAKEN:
        for e in c.events:
            if not sh["t0"] - 0.02 <= e["t"] < sh["t1"]:
                continue
            if e.get("kind") == "fire" and e.get("gun") == base:
                hits.append((e["t"],) + tuple(config.SHAKE["fire"]))
            if e.get("kind") == "hit" and str(e.get("target", "")).partition(".")[0] == base:
                hits.append((e["t"],) + tuple(config.SHAKE["hit"]))
    if hits:
        # four turrets fired 80 ms apart are one blow to the camera, not four added up
        hits.sort()
        kw["impacts"] = [h for i, h in enumerate(hits) if i == 0 or h[0] - hits[i - 1][0] > 0.3]
    if kw.get("shake") is None:
        kw.pop("shake", None)
    lens = kw.pop("lens")
    mv = config.MOVES.get(sh["move"], ("", sh["move"]))[1]
    kw["note"] = dict(move=f"{sh['type']}, {int(round(lens))} mm: {mv}", feel=sh.get("feel", ""))
    return S(sh["name"], sh["t0"], sh["t1"], lens, **kw)


def _owner(ob):
    """The subject an object belongs to (the SUBJ_ empty up its parent chain), or None."""
    while ob is not None:
        if ob.name.startswith("SUBJ_"):
            return ob.name[5:]
        ob = ob.parent
    return None


LENS_FIT = ("hero", "track", "muzzle", "hatch", "eyes", "crew", "top", "wide", "aftermath")   # distance follows lens


def blocked_by(sh, c, margin=0.6, every=3):
    """What of the set stands between the built camera and what it looks at, or holds the camera inside it:
    (the share of its distance the camera can keep, the object's name, the frame) on the worst frame, or None when
    the way is clear all through the shot. Only the set counts (meshes that belong to no subject, entered from
    outside): one subject in front of another is a framing choice, which check_cameras.py reads. A camera that
    swings into a wall at the end of an arc looks fine on a middle-frame still and renders the inside of a box."""
    cam = bpy.data.objects.get("Cam" + sh["name"])
    tgt = bpy.data.objects.get(f"Cam{sh['name']}.subj") or bpy.data.objects.get(f"Cam{sh['name']}.aim")
    if cam is None or tgt is None:
        return None
    sc = c.sc
    f0, f1 = sh["f0"], max(sh["f0"], sh["f1"])
    worst = None
    for f in sorted(set(range(f0, f1 + 1, every)) | {f1}):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        a, p = tgt.matrix_world.translation.copy(), cam.matrix_world.translation.copy()
        d = (p - a).length
        if d < 0.05:
            continue
        u = (p - a) / d
        start, gone = a.copy(), 0.0
        for _ in range(16):
            hit, loc, nrm, _i, ob, _m = sc.ray_cast(dg, start, u, distance=d + margin - gone)
            if not hit or ob is None:
                break
            g = (loc - a).length
            if ob.name.startswith(("FX", "Cam")) or _owner(ob) is not None or nrm.dot(u) >= 0.0:
                start, gone = loc + u * 0.01, g + 0.01           # a subject, an effect, or the way out of something
                if gone >= d + margin:
                    break
                continue
            k = max(0.0, g - margin) / d
            if worst is None or k < worst[0]:
                worst = (k, ob.name, f)
            break
    return worst if worst is not None and worst[0] < 1.0 else None


def _seen(cam, sc, grid=(13, 9)):
    """{object name: metres} to the nearest point of each object a grid of rays through the lens meets first, the
    frame's own edges included."""
    dg = bpy.context.evaluated_depsgraph_get()
    M = cam.matrix_world.copy()
    tr, br, bl_, tl = [M @ v for v in cam.data.view_frame(scene=sc)]
    o = M.translation
    out = {}
    for i in range(grid[0]):
        for j in range(grid[1]):
            u, v = i / (grid[0] - 1), j / (grid[1] - 1)
            d = (tl + (tr - tl) * u + (bl_ - tl) * v - o).normalized()
            hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, o + d * 0.01, d)
            if hit and ob is not None:
                out[ob.name] = min(out.get(ob.name, 1e9), (loc - o).length)
    return out


def nearest_of(sh, c, every=6, most=14):
    """How near anything that renders comes to the built camera over its shot, in metres: the distance to the
    nearest object's bounding box on frames spread through the shot (boxes are generous, so this errs near). The
    build sets each camera's clip_start from it: camrig's 2 cm suits a face at arm's length, but at 150 m it leaves
    the depth buffer telling surfaces apart only 7 cm at a time, and a mantlet flickers against its turret.
    The ground, the sea or a wall the camera stands on or beside is measured where the lens sees it instead: the
    sea 30 m under a ship's bridge is not what binoculars on a ship 17 km off have to resolve, and a near clip of
    2 m there leaves the depth buffer 8 m steps at her range."""
    cam = bpy.data.objects.get("Cam" + sh["name"])
    if cam is None:
        return None
    sc = c.sc
    f0, f1 = sh["f0"], max(sh["f0"], sh["f1"])
    n = max(2, min(most, (f1 - f0) // every + 1))
    best = 1e9
    # a view through an optic rides on its own vehicle: the mount under the lens is not what it has to resolve
    mount = sh["subject"] if sh["type"] == "pov" else None
    for k in range(n):
        sc.frame_set(f0 + round((f1 - f0) * k / (n - 1)))
        bpy.context.view_layer.update()
        p = cam.matrix_world.translation.copy()
        seen = None
        for ob in sc.objects:
            if ob.type != "MESH" or ob.hide_render or (mount and _owner(ob) == mount):
                continue
            M = ob.matrix_world
            if max(abs(x) for x in M.to_scale()) < 1e-4:            # an effect waiting at zero size
                continue
            q = M.inverted_safe() @ p
            bb = ob.bound_box
            lo = Vector((min(v[0] for v in bb), min(v[1] for v in bb), min(v[2] for v in bb)))
            hi = Vector((max(v[0] for v in bb), max(v[1] for v in bb), max(v[2] for v in bb)))
            near = Vector((min(max(q.x, lo.x), hi.x), min(max(q.y, lo.y), hi.y), min(max(q.z, lo.z), hi.z)))
            dist = (M @ near - p).length
            if dist < best and max(ob.dimensions) > 40.0 * max(dist, 0.5):
                if seen is None:
                    seen = _seen(cam, sc)
                dist = seen.get(ob.name, 1e9)                # out of the lens's view: it sets no limit
            best = min(best, dist)
    return None if best > 1e8 else best


def haze_of(sh, c, mist):
    """What the look's haze does to a shot's subjects: for its subject and its "to", (name, metres from the built
    camera at the shot's middle frame, how much of the haze lies between, 0-1, and its share of the frame's width).
    The haze is the mist pass, which grows with the square of the distance past its start and is whole at its end:
    set for tanks a few hundred metres apart, it turns a ship fourteen kilometres off into a flat grey shape."""
    cam = bpy.data.objects.get("Cam" + sh["name"])
    if cam is None:
        return []
    c.sc.frame_set((sh["f0"] + max(sh["f0"], sh["f1"])) // 2)
    bpy.context.view_layer.update()
    p = cam.matrix_world.translation.copy()
    start, depth = mist
    out = []
    for n in dict.fromkeys([sh["subject"]] + [str(sh[k]).partition(".")[0] for k in ("to", "look") if
                                              isinstance(sh.get(k), str)]):
        if n not in c.subj:
            continue
        b = bl.state(c.subj[n])
        d = (b["c"] + b["u"] * b["H"] * 0.5 - p).length
        size = bl.extent(c.subj[n])
        out.append((n, d, min(1.0, max(0.0, (d - start) / max(depth, 1e-6))) ** 2,
                    max(size[0], size[1]) / max(c.frame_w(d, cam.data.lens), 1e-6)))
    return out


def clip_for(near):
    """A camera's clip_start for the nearest thing it meets: a quarter of that distance, 2 cm to 2 m; past 40 m,
    a twentieth of it (a lens whose nearest ship is 13 km off starts at 650 m, and can tell her turrets apart; a
    map camera 110 m up starts at 5 m, and a mantlet 2 mm under its turret's roof is nine depth steps clear, where
    a fiftieth left it under four)."""
    return 0.02 if near is None else max(0.02, min(max(2.0, near * 0.05), near * 0.25))


def drift_of(sh, c, grid=(11, 6), riding=False):
    """How fast the built camera's picture drifts, % of the frame width a second: what a grid of points on the
    things actually in frame (found by casting rays at the shot's middle frame) does between its first and last
    frame. This is the measure the reference films' drift was taken with: features followed across a shot.
    - A camera that stands in the world is measured against the world held still as it stands on the middle
      frame: what a subject does by itself inside a held frame (a bow sliding under, a turret turning) is its own
      motion, not the camera's. None when the frame is mostly sky.
    - A camera that travels with its subject (riding: "smooth" on a ship's deck or beside a tank, "body" bolted
      to an airframe) is measured against a world carried along with that subject: the sea, the street or the
      ground streams past such a camera by nature, and the turn of a ship or the bank of an aircraft is the
      subject's doing. What is left is the move the camera itself makes round the machine. The sky counts there
      as points far off: a camera that arcs round a ship sweeps the horizon and the clouds behind her.
    Either way the figure is the larger of two medians: all the points (the motion of most of the picture), and
    the points on the shot's own subject (a long lens on a face has a far, still background and a subject that
    grows; a wide shot holds its subject on a fifth of the frame, so a finer grid is cast over it)."""
    cam = bpy.data.objects.get("Cam" + sh["name"])
    if cam is None:
        return None
    sc = c.sc
    base = sh["subject"]
    root = c.subj.get(base)
    riding = (riding if riding in ("smooth", "body") else "smooth") if (riding and root is not None) else False
    f0, f1 = sh["f0"], max(sh["f0"] + 1, sh["f1"])
    sc.frame_set((f0 + f1) // 2)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    M = cam.matrix_world.copy()
    tr, br, bl_, tl = [M @ v for v in cam.data.view_frame(scene=sc)]
    o = M.translation

    def cast(u, v):
        """(owner, world point) of what a ray through the frame at (u from the left, v from the top) meets past
        the effects; a riding camera's ray that meets nothing gives a point far off in the sky; else None."""
        d = (tl + (tr - tl) * u + (bl_ - tl) * v - o).normalized()
        start = o + d * max(cam.data.clip_start, 0.01)
        for _ in range(6):                            # through the effects (smoke stand-ins) to the scene behind
            hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, start, d)
            if not hit or ob is None:
                break
            if ob.name.startswith(("FX", "Cam")):
                start = loc + d * 0.01
                continue
            return _owner(ob), loc.copy()
        return (None, o + d * 1.0e5) if riding else None

    pts = [q for q in (cast((i + 0.5) / grid[0], (j + 0.5) / grid[1])
                       for i in range(grid[0]) for j in range(grid[1])) if q is not None]
    if len(pts) < 8:                                  # mostly sky: nothing to measure the drift on
        return None
    mine = [q for q in pts if q[0] == base]
    if len(mine) < 4 and root is not None:
        xs, ys = [], []
        for ob in sc.objects:
            if ob.type != "MESH" or _owner(ob) != base or max(abs(x) for x in ob.matrix_world.to_scale()) < 1e-4:
                continue
            for corner in ob.bound_box:
                q = world_to_camera_view(sc, cam, ob.matrix_world @ Vector(corner))
                if q.z > 0:
                    xs.append(q.x)
                    ys.append(1.0 - q.y)
        if xs:
            x0, x1, y0, y1 = max(0.0, min(xs)), min(1.0, max(xs)), max(0.0, min(ys)), min(1.0, max(ys))
            if x1 - x0 > 1e-4 and y1 - y0 > 1e-4:
                more = [cast(x0 + (x1 - x0) * (i + 0.5) / 14, y0 + (y1 - y0) * (j + 0.5) / 8)
                        for i in range(14) for j in range(8)]
                mine = [q for q in more if q is not None and q[0] == base]

    pair = None                                       # a shot about two forces rides the point midway between them
    if sh.get("to") and sh["type"] in ("top", "wide", "aftermath"):
        pair = (base + ".mid", sh["to"] if "." in sh["to"] else sh["to"] + ".mid")

    def carrier():
        """The frame a riding camera's world is carried in: the airframe itself for a camera bolted to it; for one
        that travels on a deck or beside the machine, the place it rides (the subject, or the point midway
        between two forces: two fighters closing at 70 m/s drag that point along, and that is their motion, not
        the camera's) and the subject's heading, level."""
        if riding == "body":
            return root.matrix_world.copy()
        b = bl.state(root)
        at = b["c"]
        if pair:
            try:
                at = (c._now(pair[0]) + c._now(pair[1])) / 2
            except KeyError:
                pass
        fw = b["f"] - Z * b["f"].dot(Z)
        return Matrix.Translation(at) @ Matrix.Rotation(math.atan2(fw.y, fw.x) if fw.length > 1e-6 else 0.0, 4, "Z")

    inv = carrier().inverted() if riding else None

    def proj(f, rows):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        if riding:
            F = carrier() @ inv
            return [world_to_camera_view(sc, cam, F @ wp) for _, wp in rows]
        return [world_to_camera_view(sc, cam, wp) for _, wp in rows]

    def median(rows):
        a, b = proj(f0, rows), proj(f1, rows)
        mv = sorted(math.hypot(q.x - p.x, (q.y - p.y) / c.aspect) for p, q in zip(a, b) if p.z > 0 and q.z > 0)
        return mv[len(mv) // 2] if mv else None

    med = median(pts)
    if len(mine) >= 4:
        m2 = median(mine)
        med = m2 if med is None else max(med, m2 or 0.0)
    if med is None:
        return None
    return 100.0 * med / max((f1 - f0) / bl.fps(), 1e-3)

"""Room for a whip: does the camera's path through a push, pull or orbit whip run into something? build.py shortens a
whip that would. The wing-fuel film (2026-11-24): B01's push whip-out (the default x3.63) flew the camera from 87 m
out into the 777's nose, 30 m from the plane's centre, and its last two frames rendered flat grey from inside the
fuselage; no check before the render saw it (the frames are blurred and the shell is two meshes).

    room = clearance.whip_room(scene, rig, kind, amount, depart, frames)
    # dict(amount=the amount to use, planned=amount, hit=object name or None, travel=m or deg planned,
    #      allowed=m or deg, kind=kind, end_margin=m, carry=m, gap=m or None, stop=m or None)

The path, from the shot's own framing to the whip's far end: a push or pull moves the camera along its line to the
target (the rig interpolates the distance in log space, so the path is that segment whatever the easing); an orbit
moves it round the target on its circle (checked as 24 chords). Pan and tilt turn the camera in place: always room.
The path goes on past the far end by the END MARGIN (the hyperloop film, 2026-11-28: S07's push whip-out ended
millimetres short of Pod_LA's skin, the path up to its end met nothing, and the 5.8 cm clip start cut into the pod,
a black cut frame that only cam_clearance.py's TOUCH caught): how far the cut frame's motion blur carries the camera
on (`carry`, a whip-out only: finish() extrapolates its last step and the START shutter shows f .. f + 0.5, about
0.35 m for the default push from 10 m), plus 2 x the lens's clip start (cam_clearance.py's TOUCH), plus the larger of
END_MIN (0.1 m) and END_FRAC (5 %) of the way. A push or pull goes on along its line, an orbit along its last keyed
step (where the blur takes it; a whip-in along its last chord). The clip start is read when the whip is checked: a
film that raises it after the build is covered up to END_MIN / 2 (5 cm).
What it meets: every object the render shows on the checked frames (hide_render, keyed or not), less see-through
casings (every Principled alpha under 0.5: an x-ray, so a push through an x-rayed casing goes on), as cues.py counts
them. The whip stops MARGIN (15 %) of the way short of the first surface on its path, and at least the end margin
short of it: a push into a subject still ends with that surface filling the blurred frame, from outside it and out
of the clip's reach (`gap` < 0: the path reached the surface; 0 .. end margin: its far end stopped that short of it;
`stop`: how far short of it the shortened whip ends, in m along the path).
"""
import math

import bpy
from mathutils import Vector

from . import easing
from .camera import CameraRig

MARGIN = 0.15
CHORDS = 24
END_MIN = 0.10          # m: the end margin's floor, past the blur and 2 x the clip start
END_FRAC = 0.05         # of the way (m): the end margin of a long whip
SKIP_TYPES = ("CAMERA", "LIGHT", "LIGHT_PROBE", "SPEAKER", "EMPTY")


def _see_through(ob):
    mats = [s.material for s in ob.material_slots if s.material]
    if not mats:
        return False
    for m in mats:
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) \
            if m.use_nodes and m.node_tree else None
        if b is None or b.inputs["Alpha"].default_value >= 0.5:
            return False
    return True


class RenderView:
    """with RenderView(scene) as rv: rv.at(frame) -> depsgraph whose ray casts meet what the render shows on `frame`.
    `frame` may fall between frames (612.5: where the START shutter of frame 612 closes; cam_clearance.py looks at
    each cut frame there). Viewport visibility is set from the render's (and see-through casings hidden), then put
    back. Every object is un-hidden before each frame_set: an object hidden in the viewport is out of the depsgraph
    and its keys (hide_render, alpha) would not update (cues.py found it)."""

    def __init__(self, scene):
        self.scene = scene

    def __enter__(self):
        self.keep_frame = self.scene.frame_current
        self.prev = {ob.name: ob.hide_viewport for ob in self.scene.objects}
        return self

    def at(self, frame):
        for ob in self.scene.objects:
            if ob.hide_viewport:
                ob.hide_viewport = False
        whole = math.floor(frame)
        self.scene.frame_set(int(whole), subframe=float(frame - whole))
        for ob in self.scene.objects:
            if ob.type in SKIP_TYPES:
                continue
            ob.hide_viewport = bool(ob.hide_render) or (ob.type == "MESH" and _see_through(ob))
        bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()

    def __exit__(self, *exc):
        for ob in self.scene.objects:
            if ob.name in self.prev:
                ob.hide_viewport = self.prev[ob.name]
        self.scene.frame_set(self.keep_frame)
        return False


def _first_hit(scene, dg, pts):
    """Walk the polyline pts; the first surface on it: (distance along it, object name) or (None, None)."""
    run = 0.0
    for a, b in zip(pts, pts[1:]):
        d = b - a
        L = d.length
        if L < 1e-9:
            continue
        hit, loc, _n, _i, ob, _m = scene.ray_cast(dg, a, d / L, distance=L)
        if hit:
            return run + (loc - a).length, (ob.original.name if ob is not None else "?")
        run += L
    return None, None


def _state(rig):
    return {k: (Vector(v) if isinstance(v, Vector) else v) for k, v in rig.s.items()}


def blur_frames(scene):
    """How far past a frame the render's motion blur shows the scene, in frames: the shutter with the START position
    (the engine's: frame f shows f .. f + shutter), half of it centred, none at END or with motion blur off."""
    r = scene.render
    if not r.use_motion_blur:
        return 0.0
    return r.motion_blur_shutter * {"START": 1.0, "CENTER": 0.5}.get(getattr(r, "motion_blur_position", "START"), 0.0)


def end_margin(way, clip, carry=0.0):
    """How far past a whip's far end its path is tested, and the least a shortened whip stops short of a surface (m):
    the cut frame's blur `carry`, plus 2 x the clip start, plus the larger of END_MIN and END_FRAC of the `way` (m)."""
    return carry + 2 * clip + max(END_MIN, END_FRAC * way)


def whip_room(scene, rig, kind, amount, depart, frames):
    """How much of a `kind` whip of `amount` (as CameraRig.whip_depart / whip_arrive take it: push/pull a scale, orbit
    signed degrees; resolved, not None) has room from the rig's current framing; `frames` the whip's first and last
    frames (both checked; their difference is the whip's length, which sets how far a whip-out's cut frame blurs on).
    Call it before keying the whip: for a whip-out the rig stands where the whip starts, for a whip-in where it lands."""
    out = dict(kind=kind, planned=amount, amount=amount, hit=None, travel=0.0, allowed=0.0, end_margin=0.0,
               carry=0.0, gap=None, stop=None)
    if kind not in ("push", "pull", "orbit") or not amount:
        return out
    s0 = _state(rig)
    clip = rig.cam.data.clip_start
    n = int(round(max(frames) - min(frames)))
    # a whip-out's cut frame blurs on past its last key at its last step's speed (finish(): LINEAR extrapolation); a
    # whip-in's first frame blurs from its far end toward its landing, inside the path
    blur = blur_frames(scene) if depart and n >= 1 else 0.0
    p_last = easing.ease("whip_depart")((n - 1) / n) if blur else 1.0       # progress where the last step starts
    if kind in ("push", "pull"):
        d_a = s0["dist"]
        d_b = d_a / amount if depart else d_a * amount
        travel = abs(d_b - d_a)
        if d_b <= 0 or travel < 1e-9:
            return out

        def pos(d):
            s = dict(s0)
            s["dist"] = d
            return CameraRig.pose(s)[0]
        a = pos(d_a)
        carry = blur * abs(d_b - d_a * (d_b / d_a) ** p_last)              # dist goes in log space
        ext = end_margin(travel, clip, carry)
        pts = [a, a + (pos(d_b) - a).normalized() * (travel + ext)]        # on along its line
        way = travel                                                       # m to the far end
    else:
        span = abs(amount)
        az0 = s0["az"]
        # depart: az0 -> az0 + amount; arrive: lands on az0 coming from az0 - amount, so from the framing the path
        # runs toward az0 - amount
        direction = math.copysign(1.0, amount) * (1.0 if depart else -1.0)
        travel = span

        def pos(t):
            s = dict(s0)
            s["az"] = az0 + direction * t
            return CameraRig.pose(s)[0]
        pts = [pos(span * i / CHORDS) for i in range(CHORDS + 1)]
        chord = (pts[1] - pts[0]).length              # every chord spans the same angle and length
        way = chord * CHORDS
        if chord < 1e-9:                              # on the target's vertical axis (el +-90): it turns in place
            out.update(travel=travel, allowed=travel)
            return out
        last = pos(span) - pos(span * p_last) if blur else pts[-1] - pts[-2]   # its last keyed step, or chord
        carry = blur * last.length
        ext = end_margin(way, clip, carry)
        pts.append(pts[-1] + last.normalized() * ext)
    out.update(travel=travel, end_margin=ext, carry=carry)
    best, who = None, None
    with RenderView(scene) as rv:
        for f in sorted(set(int(x) for x in frames)):
            dg = rv.at(f)
            h, ob = _first_hit(scene, dg, pts)
            if h is not None and (best is None or h < best):
                best, who = h, ob
    if best is None:
        out["allowed"] = travel
        return out
    keep = max(0.0, min(way, best * (1 - MARGIN), best - ext))            # m along the path
    if keep >= way - 1e-6:
        out["allowed"] = travel
        return out
    out.update(hit=who, gap=best - way, stop=best - keep)
    if kind == "orbit":
        allowed = keep / chord * (span / CHORDS)
        # whip_depart / whip_arrive read an orbit of 0 as "the default 70 deg": an orbit with no room keeps a sliver
        out.update(allowed=allowed, amount=math.copysign(max(allowed, 0.01), amount))
        return out
    d_b2 = d_a + math.copysign(keep, d_b - d_a)
    out.update(allowed=keep, amount=(d_a / d_b2) if depart else (d_b2 / d_a))
    return out

"""The empty world past a set's edge: how much of the picture a whip shows of nothing at all, below the horizon.

Diorama sets (a soil cross-section slab, a satellite map tile, a terrain patch, a room with no ceiling) are not closed
worlds: past their edges there is only the world background, a flat navy or grey gradient with the set's straight edge
across it. The Europe-Africa tunnel film (2026-12-08) showed it for 1-7 frames in 12 of 110 whips: tilt-downs went
under the cross-section slab, pans went past its side or past the map tile's edge, a whip out of a wide shot of a slab
showed void in every direction. whip_room and cam_clearance.py test the camera against geometry, so neither saw it,
and 308 frames had to be re-rendered.

The measure, per frame: a 9 x 16 grid of rays through the picture; a ray pointing below the horizon (its direction's
z under HORIZON) that meets nothing the render shows is void (above the horizon, nothing is the sky the set was made
to have). void_share is the share of the WHOLE picture that is such rays. A whip is judged against its own shot's
steady frames (between its whips): a whip that shows OVER (10 %) more of the picture as void than the shot ever does
there has swung past a set's edge. Shots whose steady frames already show much void (BACKDROP, 15 %) may be a model on
the void by design: their flags are judged by eye.

Multi-scene films (a master of scene strips, each shot scene with its own markers and cameras): every shot's rays must
meet ITS scene. ray_cast takes a depsgraph, and the one the context gives is the window's scene's, so in_scene() sets
the window's scene and overrides the context's scene and view layer before any frame is evaluated; without that the
rays meet the master (often nothing at all, or something else entirely) and the measure means nothing.
"""
import contextlib
import math

import bpy

from . import config
from .clearance import RenderView, blur_frames

COLS, ROWS = 9, 16          # rays across and down the 9:16 picture
HORIZON = -0.02             # a ray counts once its unit direction's z is below this (about 1.1 deg down)
OVER = 0.10                 # the scan flags a whip showing this much more of the picture as void than its steady frames
TOL = 0.03                  # the fix keeps a whip at most this much over its steady frames
BACKDROP = 0.15             # steady frames this void: the void may be the shot's designed backdrop (judge by eye)
WHIP_IN = config.PACING["whip_ramp_out"]["median"]       # frames of a whip-in (build.py: min(this, span // 2))
WHIP_OUT = config.PACING["whip_ramp_in"]["median"]       # frames of a whip-out
STEADY_AT = (0.1, 0.3, 0.5, 0.7, 0.9)                   # where in the frames between the whips the shot is sampled


def _strips(sed):
    return list(getattr(sed, "strips_all", None) or getattr(sed, "sequences_all", []))


def master_strips():
    """Every SCENE strip in every scene's sequencer: [(master scene, strip)]."""
    out = []
    for m in bpy.data.scenes:
        if m.sequence_editor is None:
            continue
        out += [(m, s) for s in _strips(m.sequence_editor) if s.type == "SCENE" and s.scene is not None]
    return out


def to_master(scene, cam, f, strips):
    """(master scene name, master frame) where local frame f of `scene` (seen through `cam`) is in the edit, or None."""
    for m, s in strips:
        if s.scene != scene or (s.scene_camera is not None and s.scene_camera != cam):
            continue
        g = s.frame_start + (f - scene.frame_start)
        if s.frame_final_start <= g < s.frame_final_end:
            return m.name, int(round(g))
    return None


def find_shots(plan=None):
    """Every shot of the built film: a camera bound to a timeline marker, in each scene whose own objects hold it
    (a single-scene film: one scene; a multi-scene film: every shot scene). A scene with no camera markers but shown
    by scene strips that pick a camera (scene_camera) gives one shot per strip. Each shot: dict(name, cam, scene, f0,
    f1, win, wout (whip frames in and out), m0 (master scene, frame) or None), in the edit's order (master frames when
    every shot has one, else scene order then frame). Whips come from the cameras' whip_in / whip_out (build.py and the
    engine's builders set them on whipped cameras only); only when no camera in the file carries either do they come
    from `plan` (transition_in "whip"): hand-made cameras."""
    strips = master_strips()
    engine = any(o.type == "CAMERA" and ("whip_in" in o or "whip_out" in o) for o in bpy.data.objects)
    by_name = {s["name"]: i for i, s in enumerate(plan["shots"])} if plan and not engine else {}
    shots = []
    for si, sc in enumerate(bpy.data.scenes):
        names = set(sc.objects.keys())
        marks = sorted(((m.frame, m.camera) for m in sc.timeline_markers
                        if m.camera is not None and m.camera.name in names), key=lambda t: t[0])
        ranges = []
        if marks:
            for i, (f0, cam) in enumerate(marks):
                f1 = marks[i + 1][0] - 1 if i + 1 < len(marks) else sc.frame_end
                ranges.append((cam, f0, f1))
        else:
            for _m, s in strips:
                if s.scene == sc and s.scene_camera is not None and s.scene_camera.name in names:
                    a = sc.frame_start + int(round(s.frame_final_start - s.frame_start))
                    ranges.append((s.scene_camera, a, a + int(round(s.frame_final_duration)) - 1))
        for cam, f0, f1 in ranges:
            if f1 < f0:
                continue
            name = cam.name[3:] if cam.name.startswith("ZD_") else cam.name
            wi, wo = bool(cam.get("whip_in")), bool(cam.get("whip_out"))
            k = by_name.get(name)
            if k is not None:
                wi = plan["shots"][k].get("transition_in") == "whip"
                wo = k + 1 < len(plan["shots"]) and plan["shots"][k + 1].get("transition_in") == "whip"
            span = f1 - f0
            shots.append(dict(name=name, cam=cam, scene=sc, f0=f0, f1=f1,
                              win=min(WHIP_IN, span // 2) if wi else 0, wout=min(WHIP_OUT, span // 2) if wo else 0,
                              m0=to_master(sc, cam, f0, strips), _order=(si, f0)))
    if shots and all(s["m0"] for s in shots):
        shots.sort(key=lambda s: s["m0"][1])
    else:
        shots.sort(key=lambda s: s["_order"])
    for s in shots:
        s.pop("_order")
    return shots


def _view_layer(scene):
    return next((v for v in scene.view_layers if v.use), scene.view_layers[0])


@contextlib.contextmanager
def in_scene(scene):
    """with in_scene(sc) as rv: rv.at(frame) -> a depsgraph of `scene` showing what the render shows on that frame.
    The window's scene and the context's scene and view layer are switched to `scene` for the block (ray casts meet
    the context's depsgraph: in a multi-scene film it is otherwise the master's) and put back after."""
    win = bpy.context.window
    keep = win.scene if win is not None else None
    if win is not None and win.scene != scene:
        win.scene = scene
    try:
        with bpy.context.temp_override(scene=scene, view_layer=_view_layer(scene)):
            with RenderView(scene) as rv:
                yield rv
    finally:
        if win is not None and keep is not None and win.scene != keep:
            win.scene = keep


def void_share(scene, cam, dg):
    """The share of the picture through `cam` (as `dg` evaluates it) whose rays point below the horizon and meet
    nothing: the empty world."""
    ce = cam.evaluated_get(dg)
    m = ce.matrix_world
    tr, br, bl, tl = [m @ v for v in ce.data.view_frame(scene=scene)]
    o = m.translation.copy()
    void = 0
    for i in range(COLS):
        u = (i + 0.5) / COLS
        top, bot = tl.lerp(tr, u), bl.lerp(br, u)
        for j in range(ROWS):
            d = (top.lerp(bot, (j + 0.5) / ROWS) - o).normalized()
            if d.z >= HORIZON:
                continue
            void += not scene.ray_cast(dg, o, d)[0]
    return void / (COLS * ROWS)


def steady_frames(sh):
    """Frames of the shot between its whips (its landing frame on): where it shows what it was framed to show."""
    lo, hi = sh["f0"] + sh["win"], sh["f1"] - sh["wout"]
    if hi < lo:
        lo = hi = sh["f0"] + sh["win"]
    return sorted({int(round(lo + (hi - lo) * t)) for t in STEADY_AT})


def whip_frames(sh, side, blur):
    """(frame, subframe) of a shot's whip-in or whip-out: every frame of it, at the frame and where its shutter
    closes (the cut frame's blur past its last key is seen there)."""
    if side == "in":
        fs = range(sh["f0"], sh["f0"] + sh["win"] + 1) if sh["win"] else []
    else:
        fs = range(sh["f1"] - sh["wout"] + 1, sh["f1"] + 1) if sh["wout"] else []
    subs = (0.0, blur) if blur > 0 else (0.0,)
    return [(f, s) for f in fs for s in subs]


def measure(shots, sides=("in", "out")):
    """Each shot's steady void and every whip frame's, scene by scene: {name: dict(steady, steady_at, in, out)}, where
    in / out are [(frame, sub, share)]. `sides`: which whips to look at, for every shot or {name: sides}."""
    res = {}
    for sc in {id(s["scene"]): s["scene"] for s in shots}.values():
        group = [s for s in shots if s["scene"] == sc]
        blur = blur_frames(sc)
        with in_scene(sc) as rv:
            for sh in group:
                r = res[sh["name"]] = dict(steady=0.0, steady_at=None, **{k: [] for k in ("in", "out")})
                for f in steady_frames(sh):
                    v = void_share(sc, sh["cam"], rv.at(f))
                    if r["steady_at"] is None or v > r["steady"]:
                        r["steady"], r["steady_at"] = v, f
                for side in (sides.get(sh["name"], ()) if isinstance(sides, dict) else sides):
                    r[side] = [(f, s, void_share(sc, sh["cam"], rv.at(f + s))) for f, s in whip_frames(sh, side, blur)]
    return res


def whip_text(sh):
    """A plan shot's whip in words: "tilt down 1.2", "push x2", "orbit left (default)"."""
    if sh.get("transition_in") != "whip":
        return sh.get("transition_in") or "cut"
    k = sh.get("whip_kind", "push")
    a = sh.get("whip_amount")
    d = sh.get("whip_dir") if k in ("pan", "tilt", "orbit") else None
    if k in ("push", "pull"):
        amt = f"x{a:g}" if a else "(default)"
    else:
        amt = f"{abs(a):g}" if a else "(default)"
    return " ".join(x for x in (k, d, amt) if x)


# ------------------------------------------------------------------------------------------------ the fix's candidates
PT = [("pan", "right"), ("pan", "left"), ("tilt", "up"), ("tilt", "down")]
OPP = {"left": "right", "right": "left", "up": "down", "down": "up"}


def _r(x):
    return float(f"{x:.3g}")


def candidates(kind, d, amount):
    """Whips to try instead of a whip that shows the empty world, in order: the same whip smaller, then the other
    directions, then a push. Each (kind, dir or None, amount or None = the engine's default), as a plan's whip_kind,
    whip_dir and whip_amount take them."""
    kind = kind or "push"
    out = []
    if kind in ("pan", "tilt"):
        a = abs(amount or 1.2)
        d = d or ("right" if kind == "pan" else "up")
        out += [(kind, d, _r(a * f)) for f in (0.8, 0.6, 0.45)]
        others = [(kind, OPP[d])] + [(k, dd) for k, dd in PT if k != kind]
        out += [(k, dd, _r(a)) for k, dd in others] + [(k, dd, _r(a * 0.6)) for k, dd in others]
    elif kind == "orbit":
        a = abs(amount or 70)
        d = d or "right"
        out += [("orbit", d, _r(a * f)) for f in (0.7, 0.5, 0.3)]
        out += [("orbit", OPP[d], _r(a)), ("orbit", OPP[d], _r(a * 0.5))]
        out += [(k, dd, 1.2) for k, dd in PT] + [(k, dd, 0.72) for k, dd in PT]
    else:                                       # push / pull: smaller is nearer x1, in log space
        base = amount or (2.0 if kind == "push" else 0.5)
        ladder = ([base] if amount is None else []) + [math.exp(math.log(base) * f) for f in (0.7, 0.45)]
        out += [(kind, None, _r(x)) for x in ladder]
        out += [(k, dd, 1.2) for k, dd in PT] + [(k, dd, 0.72) for k, dd in PT]
    if kind != "push":
        out += [("push", None, None), ("push", None, 1.6)]
    seen, uniq = set(), []
    for c in out:
        if c not in seen:
            seen.add(c)
            uniq.append(c)
    return uniq

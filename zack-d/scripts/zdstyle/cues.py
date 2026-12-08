"""Do the planned cues reach the picture? Each fx arrow, pulse and glow is projected through its shot's camera on its
frames, and ray-cast from the camera for what hides it. frame_check passes a shot whose cue never shows, so this is
checked on the scene: the lifeboat film (2026-11-24) had L06's arrows wholly above a 50 mm close-up, S06's 0.65 m
arrows starting beside an 18 mm camera (only their tips touched the frame's left edge), S06's lower arrow behind the
hero's fists, and F04's flashing tanks behind a seat column.

    warnings = cues.check(scene, cues)       # build.py runs it after the build and prints the warnings
    cue = cues.cue(shot, kind, label, obj, cam, frames)

A cue's points: an arrow's axis from tail to tip (11 points; its mesh runs along +Z from its origin), any other
object's evaluated vertices (up to 160). On each check frame a point is IN the picture when it projects inside the
frame in front of the camera, and HIDDEN when the ray from the camera to it first hits another object. Objects the
render hides on that frame (hide_render, keyed or not) and see-through casings (every material's Principled alpha
under 0.5: an x-ray) are taken out of the rays' way first. SEEN = in the picture and not hidden.
A cue is reported when its best check frame shows too little of it ("never shows"), or when another check frame does
("leaves the picture" / "is hidden" there): under 75 % of an arrow (both ends must read), under 25 % of a flashing
part (a hull or a seat reads with half of it behind something; its far side counts as seen). Check frames avoid the
shot's whip frames (the camera is meant to sweep things out there). Messages carry the frame's width at the cue's
depth, for sizing arrows.
"""
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

MIN_SEEN = dict(arrow=0.75, pulse=0.25, glow=0.25)
RENDER_HIDES = "(the render hides it)"
MAX_POINTS = 160


def cue(shot, kind, label, obj, cam, frames):
    """A cue to check: `frames` the frames it should read on (its peak or full-size span, a few of them)."""
    return dict(shot=shot, kind=kind, label=label, obj=obj, cam=cam, frames=sorted({int(f) for f in frames}))


def steady(start, last, whip_in=0, whip_out=0):
    """The shot's frames outside its whips: (first, last)."""
    lo, hi = start + whip_in, last - whip_out
    return (lo, hi) if hi >= lo else (start, last)


def check_frames(f0, f1, lo, hi, n=3):
    """Up to n frames spread over f0..f1, kept inside lo..hi (the shot's steady frames)."""
    a, b = max(lo, min(f0, f1)), min(hi, max(f0, f1))
    if b < a:
        return [max(lo, min(hi, f0))]
    if n <= 1 or a == b:
        return [a]
    return sorted({round(a + (b - a) * i / (n - 1)) for i in range(n)})


def _points(obj, kind, dg):
    if kind == "arrow" and obj.type == "MESH" and obj.data.vertices:
        top = max(v.co.z for v in obj.data.vertices)
        M = obj.matrix_world
        return [M @ Vector((0.0, 0.0, top * i / 10)) for i in range(11)]
    if obj.type == "MESH" and obj.hide_viewport:         # see-through on this frame, out of the depsgraph
        vs, M = obj.data.vertices, obj.matrix_world
        step = max(1, len(vs) // MAX_POINTS)
        pts = [M @ vs[i].co for i in range(0, len(vs), step)]
        if pts:
            return pts
    elif obj.type == "MESH":
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(me.vertices)
        step = max(1, n // MAX_POINTS)
        pts = [ev.matrix_world @ me.vertices[i].co for i in range(0, n, step)]
        ev.to_mesh_clear()
        if pts:
            return pts
    return [obj.matrix_world.translation.copy()]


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


def _frame_width(cam, scene, depth):
    """The picture's width in metres at `depth` in front of the camera."""
    tr, br, bl, tl = cam.data.view_frame(scene=scene)
    return abs(tr.x - tl.x) * depth / max(1e-9, abs(tr.z))


def _measure(scene, c, dg):
    cam, obj = c["cam"], c["obj"]
    pts = _points(obj, c["kind"], dg)
    o = cam.matrix_world.translation
    inside, hidden, by, depths = 0, 0, {}, []
    for p in pts:
        v = world_to_camera_view(scene, cam, p)
        if v.z <= cam.data.clip_start or not (0.0 <= v.x <= 1.0 and 0.0 <= v.y <= 1.0):
            continue
        inside += 1
        depths.append(v.z)
        d = p - o
        hit, loc, _n, _i, hob, _m = scene.ray_cast(dg, o, d.normalized(), distance=d.length - 1e-4)
        if hit and hob is not None and hob.name != obj.name and (loc - o).length < d.length - 2e-3:
            hidden += 1
            by[hob.name] = by.get(hob.name, 0) + 1
    n = max(1, len(pts))
    depth = sorted(depths)[len(depths) // 2] if depths else max(0.01, (obj.matrix_world.translation - o).length)
    return dict(inside=inside / n, hidden=hidden / max(1, inside), seen=(inside - hidden) / n,
                by=max(by, key=by.get) if by else None, depth=depth, width=_frame_width(cam, scene, depth),
                length=(pts[-1] - pts[0]).length if c["kind"] == "arrow" else None)


def check(scene, cues, min_seen=None, log=print):
    """Measure every cue on its frames; returns the warnings (dicts with a "message") and logs them."""
    keep_frame = scene.frame_current
    by_frame = {}
    for i, c in enumerate(cues):
        for f in c["frames"]:
            by_frame.setdefault(f, []).append(i)
    found = {i: {} for i in range(len(cues))}
    prev_vis = {ob.name: ob.hide_viewport for ob in scene.objects}
    try:
        for f in sorted(by_frame):
            # every object evaluates on this frame first: an object hidden in the viewport is left out of the
            # depsgraph and its keys (hide_render, alpha) don't update, so a cue hidden on an earlier frame stayed
            # hidden on its own
            for ob in scene.objects:
                if ob.hide_viewport:
                    ob.hide_viewport = False
            scene.frame_set(f)
            for ob in scene.objects:                       # rays meet what the render shows on this frame
                if ob.type in ("CAMERA", "LIGHT", "LIGHT_PROBE", "SPEAKER"):
                    continue
                ob.hide_viewport = bool(ob.hide_render) or (ob.type == "MESH" and _see_through(ob))
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            for i in by_frame[f]:
                c = cues[i]
                if c["obj"].hide_render:                   # the cue itself is off in the render on its own frame
                    d = max(0.01, (c["obj"].matrix_world.translation - c["cam"].matrix_world.translation).length)
                    found[i][f] = dict(inside=0.0, hidden=0.0, seen=0.0, by=RENDER_HIDES, depth=d,
                                       width=_frame_width(c["cam"], scene, d))
                else:
                    found[i][f] = _measure(scene, c, dg)
    finally:
        for ob in scene.objects:
            if ob.name in prev_vis:
                ob.hide_viewport = prev_vis[ob.name]
        scene.frame_set(keep_frame)
    warnings = []
    for i, c in enumerate(cues):
        res = found[i]
        if not res:
            continue
        need = (min_seen or MIN_SEEN).get(c["kind"], 0.25) if isinstance(min_seen or MIN_SEEN, dict) else min_seen
        best_f = max(res, key=lambda f: res[f]["seen"])
        worst_f = min(res, key=lambda f: res[f]["seen"])
        best, worst = res[best_f], res[worst_f]
        if worst["seen"] >= need:
            continue
        r, f = (best, best_f) if best["seen"] < need else (worst, worst_f)
        where = "the render hides it on that frame (hide_render)" if r["by"] == RENDER_HIDES else \
            (f"{r['inside']:.0%} of it in the picture" +
             (f", {r['hidden']:.0%} of that hidden behind {r['by']}" if r["hidden"] > 0 else ""))
        size = f"; the picture is {r['width']:.2f} m wide at its depth ({r['depth']:.2f} m)"
        if r.get("length"):
            size += f", the arrow {r['length']:.2f} m long"
        if best["seen"] < need:
            what = f"never shows: at most {best['seen']:.0%} of it seen (frame {f}: {where})"
        elif r["inside"] < need:
            what = f"leaves the picture: {r['seen']:.0%} seen on frame {f} ({where}; {best['seen']:.0%} on {best_f})"
        else:
            what = f"is hidden: {r['seen']:.0%} seen on frame {f} ({where}; {best['seen']:.0%} on {best_f})"
        msg = f"{c['shot']} {c['label']} (frames {c['frames'][0]}-{c['frames'][-1]}) {what}{size}"
        warnings.append(dict(shot=c["shot"], kind=c["kind"], label=c["label"], frames=c["frames"],
                             seen={str(k): round(v["seen"], 3) for k, v in res.items()},
                             inside={str(k): round(v["inside"], 3) for k, v in res.items()},
                             hidden_by=r["by"], message=msg))
    if log:
        log(f"cue check: {len(cues)} cues on {len(by_frame)} frames, {len(warnings)} to look at" +
            "".join(f"\n  CUE {w['message']}" for w in warnings))
    return warnings

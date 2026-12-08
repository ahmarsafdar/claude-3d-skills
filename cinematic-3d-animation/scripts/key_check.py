"""Keyed values that creep across shots, and keys lost because two were put on one frame. A check before the review
and the render.

    blender -b scene.blend --factory-startup -P key_check.py -- [--plan camera_plan.json] [--gap 45] [--all]
        [--out keys.json]

Why (2026-11-20, the Soyuz landing film's final frames): its build keyed the rocket light (6000 W) off at t - 0.3 s
and on at t - 0.27 s before the landing burst. Both times rounded onto frame 3981, so the second key replaced the
first and the off-key was lost. Nothing then held the light at 0 between its last off-key (f3162, after G03's burn)
and the burst's on-key (f3981, 4800 W), so it crept up through shots G04-G08: 158-1950 W under the capsule, a warm
patch on the grass, G08's mint altimeter washed out. A slow creep is no pop: nothing before the render saw it, and
the 8.5 h render had to be fixed and partly re-rendered. The cabin sun was the same slide by design: LINEAR keys
meant as a switch for A06 faded it 4 -> 0 over A03-A05.

What it lists, one line each, read-only ("!!" = fix it, or name it in the report as deliberate):
  RAMP    two neighbouring keys of one curve more than --gap frames apart (45), with different values, the first not
          CONSTANT: the value slides through every frame between them. Each shot of this file in the slide is named
          with the value on its first and last frame there. "!!" when the slide crosses a cut, changes the value by
          5 % or more, and (for a light) the light renders in those shots.
  SPILL   a shorter slide under way at a cut between two shots of this file, still changing after it. Soyuz: G03's
          burn faded from G03's last frame over 8 frames, so G04's first 7 frames were lit up to 5742 W, then
          snapped dark. "!!" when the value changes on both sides of the cut, or the new shot opens on the old
          event dying away; a fade-in that starts on the cut (a new shot's own event) is listed without "!!".
          Deliberate when a glow carries over a match cut; otherwise end the event on the cut with a CONSTANT key.
  EXTRAP  a curve extrapolated LINEAR keeps changing past its first or last key, through the shots there.
  DUP     two keys of one curve on the same frame (keyframe_points.add, a merge): which one plays is undefined.
  NOTE    an ID animated through NLA strips (not read).
Curves read: lights and their node trees, materials and their node trees (emission strength and colour, alpha, ...),
node groups, worlds, scenes, and every object channel that isn't a transform, a bone or visibility: custom
properties (["burn"], ["vis"]), modifier inputs, constraint influence, colour. On/off values can't creep and are
skipped, and so are sound strips. --all adds transforms, bones, cameras, shape keys and sound strips (expect
deliberate slow moves there).
Shots are the timeline markers bound to cameras. Their spans come from --plan (camrig's camera_plan.json with name,
t0 and t1 in seconds; or a list with id and f0/f1, start/end, frames, or t0/t1), else from the project's
plan/shots.json next to the scene folder when there is one, else from the markers. A scene file of a split film
needs the plan: its last marker otherwise runs on through other files' shots.

A lost key leaves no trace in the saved file: RAMP finds the creep it causes. To catch the clash itself, watch the
build script while it keys:

    import sys; sys.path.insert(0, "<skill>/scripts"); import key_check; key_check.watch()   # first, in the build
    KEY_CHECK_WATCH=1 blender -b base.blend --factory-startup -P key_check.py -P build.py     # or without editing it

  CLASH   a keyframe_insert on a frame where this run already keyed the same value (same ID, path and index) with a
          different number: the first key is lost. Printed when it happens, with the code lines that made both keys,
          and counted again when Blender exits. Keys made with fcurve.keyframe_points.insert() are not seen (Python
          can't watch that call).

The fixes: key an event on whole frames (f - 1 off, f on, as camrig's own lights do), hold a value between events with
CONSTANT keys, and key an event's light off on the cut that ends it.
"""
import atexit, json, math, os, sys

GAP = 45                    # frames between two keys before a slide counts as a creep
REL = 0.05                  # a slide that changes the value less than this share is listed without "!!"
MOTION = ("location", "rotation_", "scale", "delta_", "pose.", "matrix_", "lens", "dof.", "shift_", "ortho_scale",
          "key_blocks", "eval_time", "sequence_editor.")
SWITCH = ("hide_", "visible_", "show_", "use_", "is_")


# ------------------------------------------------------------------------------------------------ f-curves
def iter_fcurves(idb):
    """F-curves animating this ID: its own slot of a layered action (Blender 4.4+; an object and its light or shape
    keys can share one action), else a classic action's F-curves."""
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    slot = getattr(ad, "action_slot", None)
    if getattr(act, "layers", None) and slot is not None:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(slot) if hasattr(strip, "channelbag") else None
                if cb is not None:
                    out.extend(cb.fcurves)
        return out
    try:
        return list(act.fcurves)
    except Exception:
        return [fc for layer in getattr(act, "layers", []) for strip in layer.strips for cb in strip.channelbags
                for fc in cb.fcurves]


def differs(a, b):
    return abs(b - a) > max(1e-4, 1e-3 * max(abs(a), abs(b)))


def fmt(v):
    return f"{v:.4g}"


def readable(idb, dp):
    """'nodes["Principled BSDF"].inputs[28].default_value' -> '... .inputs["Emission Strength"].default_value'."""
    if ".inputs[" not in dp and ".outputs[" not in dp:
        return dp
    head, _, tail = dp.rpartition(".")
    try:
        sock = idb.path_resolve(head)
        if getattr(sock, "name", None):
            base = head[:head.rfind("[")]
            return f'{base}["{sock.name}"].{tail}'
    except Exception:
        pass
    return dp


def is_switch(idb, dp, index):
    """True for a boolean or enum value (it can't creep), or a path that no longer resolves."""
    if dp.rpartition(".")[2].startswith(SWITCH):
        return True
    try:
        v = idb.path_resolve(dp)
    except Exception:
        return True
    if hasattr(v, "__len__") and not isinstance(v, str):
        try:
            v = v[index]
        except Exception:
            return False
    return isinstance(v, (bool, str))


# ------------------------------------------------------------------------------------------------ shots
def shot_spans(sc, plan_path=None):
    """[(first, last, name)] for the shots this file renders: markers bound to cameras, spans from the plan."""
    fps = sc.render.fps / sc.render.fps_base
    marks = sorted(((m.frame, m.name) for m in sc.timeline_markers if m.camera), key=lambda t: t[0])
    spans = {}
    for k, (f, name) in enumerate(marks):
        spans[name] = (f, marks[k + 1][0] - 1 if k + 1 < len(marks) else sc.frame_end)
    used = None
    if plan_path and os.path.exists(plan_path):
        data = json.load(open(plan_path))
        rows = data.get("shots", []) if isinstance(data, dict) else data
        rows = [r for r in rows if isinstance(r, dict)]
        for k, r in enumerate(rows):
            sid = str(r.get("id") or r.get("shot") or r.get("name") or "")
            a, b = r.get("f0", r.get("start")), r.get("f1", r.get("end"))
            if (a is None or b is None) and r.get("frames"):
                a, b = r["frames"][:2]
            if (a is None or b is None) and "t0" in r:
                t1 = r.get("t1", rows[k + 1].get("t0") if k + 1 < len(rows) else None)
                a = sc.frame_start + int(round(r["t0"] * fps))
                b = sc.frame_start + int(round(t1 * fps)) - 1 if t1 is not None else sc.frame_end
            if sid and a is not None and b is not None and (not marks or sid in spans):
                spans[sid] = (int(a), int(b))
                used = plan_path
    if not spans:
        spans["SCENE"] = (sc.frame_start, sc.frame_end)
    return sorted(((a, b, n) for n, (a, b) in spans.items()), key=lambda t: t[0]), used


def overlapping(spans, a, b):
    return [(max(f0, a), min(f1, b), n) for f0, f1, n in spans if f1 >= a and f0 <= b]


# ------------------------------------------------------------------------------------------------ owners
def sources(bpy, everything):
    """(ID whose curves are read, what it is, its name for the report, the light objects that show it)."""
    D = bpy.data
    light_objs = {}
    for o in D.objects:
        if o.type == "LIGHT" and o.data is not None:
            light_objs.setdefault(o.data.name, []).append(o)
    out = []
    for o in D.objects:
        out.append((o, "object", o.name, [o] if o.type == "LIGHT" else None))
    for ld in D.lights:
        out.append((ld, "light", ld.name, light_objs.get(ld.name, [])))
        if getattr(ld, "node_tree", None) is not None:
            out.append((ld.node_tree, "light", ld.name + " nodes", light_objs.get(ld.name, [])))
    for m in D.materials:
        out.append((m, "material", m.name, None))
        if m.node_tree is not None:
            out.append((m.node_tree, "material", m.name + " nodes", None))
    for g in D.node_groups:
        out.append((g, "node group", g.name, None))
    for w in D.worlds:
        out.append((w, "world", w.name, None))
        if w.node_tree is not None:
            out.append((w.node_tree, "world", w.name + " nodes", None))
    for s in D.scenes:
        out.append((s, "scene", s.name, None))
    if everything:
        for c in D.cameras:
            out.append((c, "camera", c.name, None))
        for k in D.shape_keys:
            out.append((k, "shape keys", k.user.name if k.user else k.name, None))
    return out


def hidden(objs, f):
    """True when every one of these objects is out of the render on frame f (hide_render, keyed or not, or all its
    collections hidden). None when there is nothing to judge by (not a light); True for a light no object shows."""
    if objs is None:
        return None
    if not objs:
        return True
    for o in objs:
        h = o.hide_render
        for fc in iter_fcurves(o):
            if fc.data_path == "hide_render":
                h = fc.evaluate(f) > 0.5
        if not h and o.users_collection and all(c.hide_render for c in o.users_collection):
            h = True
        if not h:
            return False
    return True


# ------------------------------------------------------------------------------------------------ the scan
def scan(plan=None, gap=GAP, everything=False, out=None, quiet=False):
    import bpy
    sc = bpy.context.scene
    if plan is None:
        auto = bpy.path.abspath("//../plan/shots.json")
        plan = auto if bpy.data.filepath and os.path.exists(auto) else None
    spans, used = shot_spans(sc, plan)
    say = (lambda *a: None) if quiet else (lambda *a: print(*a, flush=True))
    say(f"key_check: {os.path.basename(bpy.data.filepath) or '(unsaved)'}, {len(spans)} shots "
        f"({'spans from ' + os.path.basename(used) if used else 'spans from the markers'}), gap {gap} frames")
    found, n_curves, ids = [], 0, set()
    seen_ids = set()
    # cuts between two shots of this file that follow each other: {first frame of the second: (out, in)}
    cuts = {s1[0]: (s0[2], s1[2]) for s0, s1 in zip(spans, spans[1:]) if s1[0] == s0[1] + 1}
    for idb, kind, label, lights in sources(bpy, everything):
        if idb.as_pointer() in seen_ids:
            continue
        seen_ids.add(idb.as_pointer())
        ad = getattr(idb, "animation_data", None)
        if ad and any(not t.mute and len(t.strips) for t in ad.nla_tracks):
            found.append(dict(kind="NOTE", flag=False, owner=label, owner_type=kind,
                              text="animated through NLA strips: not read"))
        for fc in iter_fcurves(idb):
            dp, ix = fc.data_path, fc.array_index
            if fc.mute or not len(fc.keyframe_points):
                continue
            if not everything and dp.startswith(MOTION):
                continue
            if is_switch(idb, dp, ix):
                continue
            n_curves += 1
            ids.add(label)
            name = f"{readable(idb, dp)}{f'[{ix}]' if _is_array(idb, dp) else ''}"
            cycled = any(m.type == "CYCLES" and not m.mute for m in fc.modifiers)
            kp = sorted(fc.keyframe_points, key=lambda k: k.co.x)
            for a, b in zip(kp, kp[1:]):
                if abs(b.co.x - a.co.x) < 0.01 and differs(a.co.y, b.co.y):
                    found.append(dict(kind="DUP", flag=True, owner=label, owner_type=kind, path=name,
                                      f0=a.co.x, v0=a.co.y, v1=b.co.y))
            for a, b in zip(kp, kp[1:]):
                fa, fb = a.co.x, b.co.x
                if a.interpolation == "CONSTANT" or cycled or not differs(a.co.y, b.co.y):
                    continue
                if fb - fa <= gap:
                    for c in cuts:                   # a short slide under way at a cut, still changing after it
                        if fa <= c - 1 and fb > c:
                            v_out, v_in = fc.evaluate(c - 1), fc.evaluate(c)
                            hid = hidden(lights, c) if lights is not None else None
                            rel = abs(v_in - b.co.y) / max(abs(a.co.y), abs(b.co.y), 1e-9)
                            # changing on both sides of the cut, or the new shot opening on the old event dying
                            # away; a fade-in that starts on the cut is a new shot's own event
                            both, dies = fa < c - 1, abs(b.co.y) < abs(a.co.y)
                            found.append(dict(kind="SPILL", flag=rel >= REL and not hid and (both or dies), owner=label,
                                              owner_type=kind, path=name, f0=fa, v0=a.co.y, f1=fb, v1=b.co.y,
                                              interp=a.interpolation, cut=c, v_out=v_out, v_in=v_in,
                                              shot_out=cuts[c][0], shot_in=cuts[c][1], hidden=hid))
                    continue
                parts = overlapping(spans, int(math.floor(fa)) + 1, int(math.ceil(fb)) - 1)
                if not parts:
                    continue
                rows = []
                for p0, p1, sn in parts:
                    hid = hidden(lights, (p0 + p1) // 2) if lights is not None else None
                    rows.append(dict(shot=sn, f0=p0, f1=p1, v0=fc.evaluate(p0), v1=fc.evaluate(p1), hidden=hid))
                shown = [r for r in rows if not r["hidden"]]
                rel = abs(b.co.y - a.co.y) / max(abs(a.co.y), abs(b.co.y), 1e-9)
                flag = len(rows) >= 2 and rel >= REL and len(shown) >= 1
                found.append(dict(kind="RAMP", flag=flag, owner=label, owner_type=kind, path=name, f0=fa, v0=a.co.y,
                                  f1=fb, v1=b.co.y, interp=a.interpolation, shots=rows))
            if fc.extrapolation == "LINEAR" and not cycled:
                for edge, step, side in ((kp[0].co.x, -1.0, "before"), (kp[-1].co.x, 1.0, "after")):
                    v_edge = fc.evaluate(edge)
                    if not differs(v_edge, fc.evaluate(edge + step)):
                        continue
                    lo, hi = (sc.frame_start, int(math.floor(edge)) - 1) if step < 0 else \
                        (int(math.ceil(edge)) + 1, sc.frame_end)
                    parts = overlapping(spans, lo, hi)
                    if not parts:
                        continue
                    rows = [dict(shot=sn, f0=p0, f1=p1, v0=fc.evaluate(p0), v1=fc.evaluate(p1),
                                 hidden=hidden(lights, (p0 + p1) // 2) if lights is not None else None)
                            for p0, p1, sn in parts]
                    far = rows[0]["v0"] if step < 0 else rows[-1]["v1"]
                    rel = abs(far - v_edge) / max(abs(far), abs(v_edge), 1e-9)
                    found.append(dict(kind="EXTRAP", flag=rel >= REL and any(not r["hidden"] for r in rows),
                                      owner=label, owner_type=kind, path=name, f0=edge, v0=v_edge, side=side,
                                      shots=rows))
    found.sort(key=lambda r: (r.get("f0", -1e9), r["owner"]))
    for r in found:
        say(line(r))
    n = {k: sum(1 for r in found if r["kind"] == k) for k in ("RAMP", "SPILL", "EXTRAP", "DUP")}
    nflag = sum(1 for r in found if r["flag"])
    say(f"key_check: {n_curves} curves on {len(ids)} IDs; {n['RAMP']} RAMP, {n['SPILL']} SPILL, {n['EXTRAP']} EXTRAP, "
        f"{n['DUP']} DUP; "
        f"{nflag} marked !!. Lost keys leave no trace in the file: watch the build (key_check.watch()) for CLASH.")
    if out:
        out = bpy.path.abspath(out)
        if os.path.dirname(out):
            os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(found, open(out, "w"), indent=1)
        say("wrote", out)
    return found


def _is_array(idb, dp):
    try:
        v = idb.path_resolve(dp)
        return hasattr(v, "__len__") and not isinstance(v, str)
    except Exception:
        return False


def line(r):
    mark = "!!" if r["flag"] else "  "
    who = f"{r['owner_type']} {r['owner']}"
    if r["kind"] == "NOTE":
        return f"{mark} NOTE   {who}: {r['text']}"
    if r["kind"] == "DUP":
        return f"{mark} DUP    {who}  {r['path']}  two keys on f{r['f0']:g}: {fmt(r['v0'])} and {fmt(r['v1'])}"

    def shots(rows):
        return ", ".join(f"{x['shot']} {fmt(x['v0'])}-{fmt(x['v1'])}" + (" (hidden)" if x["hidden"] else "")
                         for x in rows)
    if r["kind"] == "RAMP":
        return (f"{mark} RAMP   {who}  {r['path']}  f{r['f0']:g} {fmt(r['v0'])} -> f{r['f1']:g} {fmt(r['v1'])} "
                f"({r['interp']}, {r['f1'] - r['f0']:g} frames) over {shots(r['shots'])}")
    if r["kind"] == "SPILL":
        return (f"{mark} SPILL  {who}  {r['path']}  f{r['f0']:g} {fmt(r['v0'])} -> f{r['f1']:g} {fmt(r['v1'])} "
                f"({r['interp']}) runs through the cut {r['shot_out']}|{r['shot_in']}: {fmt(r['v_out'])} on "
                f"f{r['cut'] - 1}, {fmt(r['v_in'])} on f{r['cut']}, {r['shot_in']} still changing until "
                f"f{r['f1']:g}" + (" (hidden)" if r["hidden"] else ""))
    return (f"{mark} EXTRAP {who}  {r['path']}  LINEAR extrapolation {r['side']} its key at f{r['f0']:g} "
            f"({fmt(r['v0'])}) over {shots(r['shots'])}")


# ------------------------------------------------------------------------------------------------ watching a build
_WATCH = {}


def _where(skip_file):
    out, f = [], sys._getframe(2)
    while f is not None and len(out) < 3:
        fn = f.f_code.co_filename
        if os.path.abspath(fn) != skip_file:
            out.append(f"{os.path.basename(fn)}:{f.f_lineno} {f.f_code.co_name}")
        f = f.f_back
    return " <- ".join(out) or "?"


def _owner_name(bpy, idb):
    """An embedded node tree is named 'Shader Nodetree': name its material, world or light instead."""
    for coll, kind in ((bpy.data.materials, "material"), (bpy.data.worlds, "world"), (bpy.data.lights, "light")):
        for x in coll:
            if getattr(x, "node_tree", None) is not None and x.node_tree == idb:
                return f"{kind} {x.name} nodes"
    kind = {"Object": "object", "Scene": "scene", "Material": "material", "World": "world"}.get(
        type(idb).__name__, "light" if type(idb).__name__.endswith("Light") else type(idb).__name__)
    return f"{kind} {idb.name}"


def watch(verbose=False):
    """Records every keyframe_insert from now on in this Blender session, and prints CLASH when one lands on a frame
    where the same value of the same ID was already keyed by this run with a different number (the earlier key is
    replaced, so it is lost). Call it before the build keys anything. Returns the record (keys, clashes)."""
    import bpy
    if _WATCH.get("on"):
        return _WATCH
    if getattr(getattr(bpy.types.Object, "keyframe_insert", None), "_key_check", False):
        return _WATCH                        # watched already, by another copy of this module
    base = bpy.types.bpy_struct.keyframe_insert
    me = os.path.abspath(__file__)
    seen, clashes, count = {}, [], [0]

    def record(self, data_path, args, kw):
        index = kw.get("index", args[0] if len(args) > 0 else -1)
        frame = kw.get("frame", args[1] if len(args) > 1 else None)
        if frame is None:
            frame = bpy.context.scene.frame_current
        idb = self.id_data
        uid = getattr(idb, "session_uid", None) or idb.as_pointer()
        path = self.path_from_id(data_path) if self != idb else data_path
        v = self.path_resolve(data_path)
        if hasattr(v, "__len__") and not isinstance(v, str):
            vals = [(index, float(v[index]))] if index >= 0 else [(i, float(x)) for i, x in enumerate(v)]
        else:
            vals = [(0, float(v))]
        here = None
        for i, x in vals:
            key = (uid, path, i, round(float(frame), 2))
            old = seen.get(key)
            count[0] += 1
            if here is None:
                here = _where(me)
            if old is not None and differs(old[0], x):
                c = dict(owner=_owner_name(bpy, idb), path=path, index=i, frame=float(frame), lost=old[0],
                         lost_at=old[1], kept=x, kept_at=here)
                clashes.append(c)
                print(f"!! CLASH  {c['owner']}  {path}{f'[{i}]' if len(vals) > 1 or index >= 0 else ''} "
                      f"f{float(frame):g}: {fmt(old[0])} ({old[1]}) then {fmt(x)} ({here}): the first key is lost",
                      flush=True)
            seen[key] = (x, here)

    def keyframe_insert(self, data_path, *args, **kw):
        ok = base(self, data_path, *args, **kw)
        if ok:
            try:
                record(self, data_path, args, kw)
            except Exception as e:           # never break the build over the watch
                if verbose:
                    print("key_check watch: could not read", data_path, e)
        return ok
    keyframe_insert._key_check = True
    n = 0
    for name in dir(bpy.types):
        cls = getattr(bpy.types, name, None)
        if isinstance(cls, type) and bpy.types.bpy_struct in cls.__bases__:
            try:
                cls.keyframe_insert = keyframe_insert
                n += 1
            except (TypeError, AttributeError):
                pass

    def summary():
        print(f"key_check watch: {count[0]} keyed values, {len(clashes)} CLASH"
              + (": " + "; ".join(f"{c['owner']} {c['path']} f{c['frame']:g}" for c in clashes[:12]) if clashes
                 else " (no key replaced another)"), flush=True)
    atexit.register(summary)
    _WATCH.update(on=True, keys=seen, clashes=clashes, count=count, summary=summary)
    print(f"key_check watch: on ({n} key types); a key put where this run already keyed another value prints CLASH",
          flush=True)
    return _WATCH


def _main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    scan(plan=opt("--plan"), gap=float(opt("--gap", GAP)), everything="--all" in argv, out=opt("--out"))


if __name__ == "__main__":
    if os.environ.get("KEY_CHECK_WATCH"):
        watch()
    else:
        _main()

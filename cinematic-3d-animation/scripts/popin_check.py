"""Pop-ins: objects whose render visibility switches on (or off) in the middle of a shot. A part hidden until some
value passes a threshold (hide_render driven by "drift >= 0.3", a keyed hide_render, visible_camera) appears with
whatever shape and place it has on that frame, unless something covers it or it starts at nothing. On the Haramain
tunnel Short (2026-11-26) the sand inside the box tunnel's mouth (TU_BoxCreep) was hidden until drift 0.3; its side
rows waited 3 cm under walkway tops that only start 10.5 m inside the tunnel, so on U06's frame 3801 a flat sand shelf
with a 1.13 m step face popped in along both sides of the mouth and floated there. glitch_hunt (every 8th frame) and
the stills missed it; frame_check on the rendered frames found it ("pop U06 3801") and 57 frames were re-rendered.

    blender -b scene.blend --factory-startup -P popin_check.py -- OUT_DIR [--shots U05,U06] [--plan shots.json]
        [--res 360] [--min 0.05] [--no-look] [--samples 16] [--no-vanish] [--keep-modifiers]

  --plan     a JSON list (or {"shots": [...]}) with id/shot/name and f0/f1 (or start/end, or frames [a, b]): the shots'
             own spans, when a film is split over scene files (markers give the cameras)
  --res      the short side of the measuring renders (360)
  --min      the share of the frame, in %, that makes a switch "clearly visible" (0.05 = 1,037 px of 1080 x 1920)
  --no-look  stop after the object-ID renders (fast, but an object fading in from nothing counts as fully seen)
  --samples  samples for the look renders (16)
  --no-vanish  skip objects switching OFF mid-shot (by default they are measured on their last visible frame)
  --keep-modifiers  evaluate modifiers while stepping through the frames (slower; only if a visibility driver reads
             something a modifier makes)
  --debug    keep the measuring renders (their folder is printed)

How it works:
  1. Candidates: every object that renders geometry (or instances a collection) and whose hide_render or
     visible_camera has a driver, keys or an NLA strip. Nothing else can switch on or off over time.
  2. Every frame of every shot is evaluated (modifiers muted in memory, so a frame costs milliseconds; candidates
     hidden in the viewport are unhidden so their drivers run) and each candidate's render visibility read. A switch
     inside a shot (not on its first frame, where the cut hides it) is an event: POPIN measured on its first visible
     frame, VANISH on its last. On for 1-2 frames is called out as a flicker.
  3. Object-ID renders through the shot camera (Workbench, every object in its own flat colour) on the measured frame,
     with the object and with it hidden: the pixels that differ are how much of it the camera sees there, after
     everything in front of it. Nothing in view or under 0.02 % of the frame passes here.
  4. Look renders (the film's own engine at --res, --samples, no motion blur or compositor) with and without it,
     both blurred a little (5x5 at 360 px, so dither and noise average out as the eye sees them): the share of the
     frame whose picture changes by more than 48 levels (of 255) is the clear change, by more than 16 the faint one.
     A part that starts transparent, at zero size, under the floor or behind a wall changes nothing. "!!" marks a
     clear change on --min % of the frame or more; "?" a faint change only (a fade-in's first frame, a thin veil):
     look at its sheet.
Fog and other volume-only objects skip step 3 (they show only in the look renders). Missing image files are listed
first: the look renders would draw them pink (a .blend copied into another folder loses its relative paths).

Measured on the tunnel Short: the rendered U06 shelf changes 0.58 % of the frame clearly (TU_BoxCreep, frame 3801);
after the fix a slab of it still changes 0.09 % (it shows in the delivered film); the sand pouring in at 3806
(TU_BoxSpill, dithered, fading in) changes 0.00 % clearly and 1.35 % faintly. The whole film, 63 shots and 4,757
frames with 1,582 driven objects, took 7 min: 103 switches inside shots, 3 "!!" (the slab, a dust burst appearing
at full size, an exit marker appearing mid-size) and 4 "?".

Writes OUT_DIR/popins.json (every candidate switch with its numbers and what drives it) and, for every "!!" and "?",
a sheet OUT_DIR/sheets/<shot>_f<frame>_<object>.jpg: the frame without the object, with it, and with the clearly
changed pixels tinted red (faint ones yellow). Prints one line per switch measured. Fix every "!!" in the build (start the part where it can't be seen:
under the floor, at zero size, transparent, behind what covers it; or switch it on at a cut), or name it in the
report as a deliberate pop. Nothing is saved: run it on the built .blend, before the review and before the render.
"""
import bpy, json, os, re, subprocess, sys, tempfile, time
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv or argv[0].startswith("--"):
    sys.exit(__doc__)
OUT = os.path.abspath(argv[0])
opts, i = {}, 1
while i < len(argv):
    a = argv[i]
    if a.startswith("--"):
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            opts[a[2:]] = argv[i + 1]
            i += 2
        else:
            opts[a[2:]] = True
            i += 1
    else:
        i += 1
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
vl = bpy.context.view_layer
RES = int(opts.get("res", 360))
MIN_PCT = float(opts.get("min", 0.05))
ID_MIN_PCT, ID_MIN_PX = 0.02, 25
LOOK = not opts.get("no-look")
SAMPLES = int(opts.get("samples", 16))
VANISH = not opts.get("no-vanish")
KEEP_MODS = bool(opts.get("keep-modifiers"))
LEVEL, FAINT = 48, 16                          # a pixel changes clearly / faintly when a channel moves this much
WANT = {s.strip() for s in str(opts.get("shots", "")).split(",") if s.strip()}
T0 = time.time()
VIS = ("hide_render", "visible_camera")
GEOM = {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL", "GPENCIL"}
WORLD_ID = (255 << 16) | 255

# ------------------------------------------------------------------------------------------------ shots
marks = sorted(((m.frame, m.name, m.camera) for m in sc.timeline_markers if m.camera), key=lambda t: t[0])
if not marks:
    if sc.camera is None:
        sys.exit("popin_check: no timeline markers bound to cameras and no scene camera")
    marks = [(sc.frame_start, "SHOT", sc.camera)]       # one shot: the scene camera over the frame range
    print("popin check: no markers bound to cameras; one shot, the scene camera, frames "
          f"{sc.frame_start}-{sc.frame_end}", flush=True)
plan = {}
if "plan" in opts:
    data = json.load(open(opts["plan"]))
    for r in (data.get("shots", []) if isinstance(data, dict) else data):
        if not isinstance(r, dict):
            continue
        sid = r.get("id") or r.get("shot") or r.get("name")
        a, b = r.get("f0", r.get("start")), r.get("f1", r.get("end"))
        if (a is None or b is None) and r.get("frames"):
            a, b = r["frames"][:2]
        if sid and a is not None and b is not None:
            plan[str(sid)] = (int(a), int(b))
SHOTS = []
for k, (f, name, cam) in enumerate(marks):
    end = marks[k + 1][0] - 1 if k + 1 < len(marks) else sc.frame_end
    a, b = plan.get(name, (f, end))
    if (not WANT or name in WANT) and b > a:
        SHOTS.append(dict(id=name, f0=a, f1=b, cam=cam))
if not SHOTS:
    sys.exit(f"popin_check: no shots match {sorted(WANT)}")


# ------------------------------------------------------------------------------------------------ candidates
def iter_fcurves(idb):
    """F-curves animating this ID: its own slot of a layered action, else a classic action's F-curves."""
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return []
    return action_fcurves(ad.action, getattr(ad, "action_slot", None))


def action_fcurves(act, slot=None):
    if getattr(act, "layers", None):
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                if slot is not None and hasattr(strip, "channelbag"):
                    cb = strip.channelbag(slot)
                    out.extend(cb.fcurves if cb is not None else [])
                else:
                    for cb in getattr(strip, "channelbags", []):
                        out.extend(cb.fcurves)
        return out
    try:
        return list(act.fcurves)
    except Exception:
        return []


def vis_anim(o):
    """What switches the object's render visibility: [(path, 'driver' | 'keys' | 'nla', fcurve)]."""
    ad = o.animation_data
    if not ad:
        return []
    out = [(fc.data_path, "driver", fc) for fc in ad.drivers if fc.data_path in VIS and not fc.mute]
    out += [(fc.data_path, "keys", fc) for fc in iter_fcurves(o) if fc.data_path in VIS and not fc.mute]
    for tr in ad.nla_tracks:
        if tr.mute:
            continue
        for st in tr.strips:
            if not st.mute and st.action:
                out += [(fc.data_path, "nla", fc) for fc in action_fcurves(st.action, getattr(st, "action_slot", None))
                        if fc.data_path in VIS and not fc.mute]
    return out


def describe(o, anim):
    parts = []
    for path, how, fc in anim:
        if how == "driver":
            d = fc.driver
            names = []
            for v in d.variables:
                if v.type == "SINGLE_PROP":
                    t = v.targets[0]
                    sep = "" if (t.data_path or "").startswith("[") else "."
                    names.append(f"{v.name} = {t.id.name if t.id else '?'}{sep}{t.data_path}")
                else:
                    names.append(f"{v.name} = {v.type.lower()}")
            parts.append(f"{path} driver: {d.expression}" + (f" [{'; '.join(names)}]" if names else ""))
        else:
            parts.append(f"{path} {'keyed' if how == 'keys' else 'NLA strip'}: keys at "
                         + ", ".join(str(int(round(k.co.x))) for k in list(fc.keyframe_points)[:8]))
    return " | ".join(parts)


excluded = set()


def _walk(lc, off=False):
    off = off or lc.exclude or lc.collection.hide_render
    if off:
        excluded.add(lc.collection.name)
    for c in lc.children:
        _walk(c, off)


_walk(vl.layer_collection)


def in_layer(o):
    cols = o.users_collection
    return not cols or any(c.name not in excluded for c in cols)


def instancer(o):
    return o.type == "EMPTY" and o.instance_type == "COLLECTION" and o.instance_collection is not None


_vol = {}


def volume_only(o):
    """Fog and murk boxes: a volume and no surface (Workbench would draw them as solid blocks)."""
    if o.name not in _vol:
        res = o.type == "VOLUME"
        mats = [s.material for s in getattr(o, "material_slots", []) if s.material]
        if not res and mats:
            res = True
            for m in mats:
                nt = m.node_tree
                outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"] if nt else []
                out = next((n for n in outs if n.is_active_output), outs[0] if outs else None)
                surf = out.inputs.get("Surface") if out else None
                vol = out.inputs.get("Volume") if out else None
                if out is None or (surf and surf.is_linked) or not (vol and vol.is_linked):
                    res = False
                    break
        _vol[o.name] = res
    return _vol[o.name]


_missing = [im.filepath for im in bpy.data.images if im.source == "FILE" and im.filepath and not im.packed_file
            and not os.path.exists(bpy.path.abspath(im.filepath, library=im.library))]   # a linked file's own folder
if _missing and LOOK:
    print(f"popin check: WARNING {len(_missing)} image file(s) missing, e.g. {_missing[:2]}: the look renders draw them "
          f"pink (a .blend copied into another folder keeps relative paths written for its old one)", flush=True)

ANIM = {}
for o in sc.objects:
    if (o.type in GEOM or instancer(o)) and in_layer(o):
        a = vis_anim(o)
        if a:
            ANIM[o.name] = a
CANDS = [bpy.data.objects[n] for n in ANIM]
frames = sorted({f for s in SHOTS for f in range(s.get("f0"), s.get("f1") + 1)})
print(f"popin check: {len(SHOTS)} shot(s), {len(frames)} frames, {len(CANDS)} objects whose render visibility is "
      f"animated or driven", flush=True)


# ------------------------------------------------------------------------------------------------ 1. step the frames
class Saved:
    """Attribute changes made in memory, undone in reverse order."""

    def __init__(self):
        self.items = []

    def set(self, owner, attr, value):
        old = getattr(owner, attr)
        if hasattr(old, "__len__") and not isinstance(old, str):
            old = tuple(old)                      # a colour or vector is a live view: keep a copy
        if old != (tuple(value) if hasattr(value, "__len__") and not isinstance(value, str) else value):
            self.items.append((owner, attr, old))
            setattr(owner, attr, value)

    def undo(self):
        for owner, attr, old in reversed(self.items):
            try:
                setattr(owner, attr, old)
            except Exception:
                pass
        self.items.clear()


def step_visibility():
    sv = Saved()
    if not KEEP_MODS:
        for o in sc.objects:
            for md in getattr(o, "modifiers", []):
                sv.set(md, "show_viewport", False)
    hid = []
    for o in CANDS:
        ad = o.animation_data
        vp_anim = any(fc.data_path == "hide_viewport" for fc in ad.drivers) or \
            any(fc.data_path == "hide_viewport" for fc in iter_fcurves(o))
        if not vp_anim:
            sv.set(o, "hide_viewport", False)
        try:
            if o.hide_get():
                o.hide_set(False)
                hid.append(o)
        except RuntimeError:
            pass
    homes = {c.name for o in CANDS for c in o.users_collection}

    def walk(lc):
        if lc.collection.name in homes and not lc.exclude:
            sv.set(lc, "hide_viewport", False)
            sv.set(lc.collection, "hide_viewport", False)
        for c in lc.children:
            walk(c)
    walk(vl.layer_collection)
    vis = {o.name: np.zeros(len(frames), bool) for o in CANDS}
    t = time.time()
    for k, f in enumerate(frames):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for o in CANDS:
            try:
                e = o.evaluated_get(dg)
            except Exception:
                e = o
            vis[o.name][k] = (not e.hide_render) and bool(getattr(e, "visible_camera", True))
        if k and k % 500 == 0:
            print(f"popin check: frame {f} ({k}/{len(frames)}, {time.time() - t:.0f} s)", flush=True)
    for o in hid:
        o.hide_set(True)
    sv.undo()
    print(f"popin check: stepped {len(frames)} frames in {time.time() - t:.0f} s", flush=True)
    return vis


VISIB = step_visibility() if CANDS else {}
FI = {f: k for k, f in enumerate(frames)}
EVENTS = []
for s in SHOTS:
    for o in CANDS:
        v = VISIB[o.name][FI[s["f0"]]:FI[s["f1"]] + 1]
        on = [k for k in range(1, len(v)) if v[k] and not v[k - 1]]
        off = [k for k in range(1, len(v)) if v[k - 1] and not v[k]]
        for k in on:
            nxt = next((j for j in off if j > k), None)
            EVENTS.append(dict(kind="POPIN", shot=s["id"], object=o.name, frame=s["f0"] + k, measure=s["f0"] + k,
                               on_frames=(nxt - k) if nxt is not None else None, cam=s["cam"]))
        if VANISH:
            for k in off:
                prv = max((j for j in on if j < k), default=None)
                EVENTS.append(dict(kind="VANISH", shot=s["id"], object=o.name, frame=s["f0"] + k,
                                   measure=s["f0"] + k - 1, on_frames=(k - prv) if prv is not None else None,
                                   cam=s["cam"]))
for e in EVENTS:
    e["flicker"] = e["on_frames"] is not None and e["on_frames"] <= 2
    e["switch"] = describe(bpy.data.objects[e["object"]], ANIM[e["object"]])
EVENTS.sort(key=lambda e: (e["measure"], e["object"]))
print(f"popin check: {len(EVENTS)} switch(es) inside shots "
      f"({sum(e['kind'] == 'POPIN' for e in EVENTS)} on, {sum(e['kind'] == 'VANISH' for e in EVENTS)} off)", flush=True)


# ------------------------------------------------------------------------------------------------ renders
TMP = tempfile.mkdtemp(prefix="popin_")
R = sc.render
SHORT = min(R.resolution_x, R.resolution_y) * R.resolution_percentage / 100.0


def render(path):
    R.filepath = path
    bpy.ops.render.render(write_still=True)


def load_px(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1, :, :3]


class Hidden:
    """The object hidden from the render for one render: its visibility drivers and keys muted meanwhile."""

    def __init__(self, o):
        self.o = o

    def __enter__(self):
        self.muted = [fc for _, _, fc in ANIM.get(self.o.name, []) if not fc.mute]
        for fc in self.muted:
            fc.mute = True
        self.vals = (self.o.hide_render, self.o.visible_camera)
        self.o.hide_render = True
        return self

    def __exit__(self, *exc):
        self.o.hide_render, self.o.visible_camera = self.vals
        for fc in self.muted:
            fc.mute = False


def base_render_settings(sv):
    sv.set(R, "use_border", False)
    sv.set(R, "use_compositing", False)
    sv.set(R, "use_sequencer", False)
    sv.set(R, "use_motion_blur", False)
    sv.set(R, "use_stamp", False)
    sv.set(R, "resolution_percentage", max(1, min(100, round(100 * RES / max(1, min(R.resolution_x,
                                                                                    R.resolution_y))))))
    if hasattr(R.image_settings, "media_type"):
        sv.set(R.image_settings, "media_type", "IMAGE")


# -- 3. object-ID renders
ID_OF, NAME_OF = {}, {}
_decode = {}


def decode(px):
    def lin2srgb(x):
        x = np.clip(x, 0, None)
        return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)

    def ids(v):
        c = np.clip(np.rint(v * 255), 0, 255).astype(np.int64)
        return (c[..., 0] << 16) | (c[..., 1] << 8) | c[..., 2]
    if "mode" not in _decode:
        known = np.array(sorted(set(NAME_OF) | {WORLD_ID}))
        fa, fb = np.isin(ids(px), known).mean(), np.isin(ids(lin2srgb(px)), known).mean()
        _decode["mode"] = "direct" if fa >= fb else "srgb"
    return ids(px) if _decode["mode"] == "direct" else ids(lin2srgb(px))


def plain(o):
    """A mesh, curve or text whose pixels all carry its own colour (no instancing, no node or particle modifiers)."""
    return o.type in GEOM and o.instance_type == "NONE" and \
        not any(md.type in ("NODES", "PARTICLE_SYSTEM") for md in getattr(o, "modifiers", []))


def id_stage(events):
    sv = Saved()
    base_render_settings(sv)
    sv.set(R, "engine", "BLENDER_WORKBENCH")
    sv.set(R, "film_transparent", False)
    sh = sc.display.shading
    for attr, val in (("light", "FLAT"), ("color_type", "OBJECT"), ("show_xray", False), ("use_dof", False),
                      ("show_cavity", False), ("show_shadows", False), ("show_object_outline", False),
                      ("show_specular_highlight", False), ("show_backface_culling", False)):
        if hasattr(sh, attr):
            sv.set(sh, attr, val)
    sv.set(sc.display, "render_aa", "OFF")
    made_world = sc.world is None
    if made_world:
        sc.world = bpy.data.worlds.new("PopinWorld")
    sv.set(sc.world, "color", (1.0, 0.0, 1.0))
    vs = sc.view_settings
    for attr, val in (("view_transform", "Standard"), ("look", "None"), ("exposure", 0.0), ("gamma", 1.0)):
        sv.set(vs, attr, val)
    sv.set(R.image_settings, "file_format", "OPEN_EXR")
    sv.set(R.image_settings, "color_depth", "32")
    colours = []
    k = 0
    for o in bpy.data.objects:
        if o.type in GEOM or o.type == "EMPTY":
            k += 1
            colours.append((o, tuple(o.color)))
            o.color = (((k >> 16) & 255) / 255.0, ((k >> 8) & 255) / 255.0, (k & 255) / 255.0, 1.0)
            ID_OF[o.name], NAME_OF[k] = k, o.name
    fog = [o for o in sc.objects if o.type in GEOM and volume_only(o)]
    fog_hidden = []
    for o in fog:                                 # murk boxes would be solid blocks in Workbench
        hd = Hidden(o)
        hd.__enter__()
        fog_hidden.append(hd)
    cache = {}
    t = time.time()
    for e in events:
        o = bpy.data.objects[e["object"]]
        if volume_only(o):
            e["id_px"] = None
            continue
        key = (e["measure"], e["cam"].name)
        if key not in cache:
            sc.frame_set(e["measure"])
            sc.camera = e["cam"]
            p = os.path.join(TMP, f"id_{e['measure']}_{e['cam'].name}.exr")
            render(p)
            cache.clear()
            cache[key] = decode(load_px(p))
        with_ = cache[key]
        if plain(o):                              # its own colour is all of it
            diff = with_ == ID_OF[o.name]
        else:                                     # instances or generated geometry: what changes when it is hidden
            sc.camera = e["cam"]
            with Hidden(o):
                p = os.path.join(TMP, f"idx_{e['measure']}.exr")
                render(p)
                without = decode(load_px(p))
            diff = with_ != without
        n = int(diff.sum())
        e["id_px"], e["id_pct"] = n, round(100.0 * n / diff.size, 3)
        e["id_own_px"] = int((with_ == ID_OF.get(o.name, -1)).sum())
        if n:
            ys, xs = np.nonzero(diff)
            h, w = diff.shape
            e["id_box"] = [round(xs.min() / w, 3), round(ys.min() / h, 3), round((xs.max() + 1) / w, 3),
                           round((ys.max() + 1) / h, 3)]
    for hd in reversed(fog_hidden):
        hd.__exit__()
    for o, c in colours:
        o.color = c
    sv.undo()
    if made_world:
        bpy.data.worlds.remove(sc.world)
        sc.world = None
    print(f"popin check: object-ID renders done in {time.time() - t:.0f} s", flush=True)


# -- 4. look renders
def blur(img, r):
    c = np.cumsum(np.cumsum(np.pad(img, ((r + 1, r), (r + 1, r), (0, 0)), mode="edge"), 0), 1)
    return (c[2 * r + 1:, 2 * r + 1:] - c[:-2 * r - 1, 2 * r + 1:] - c[2 * r + 1:, :-2 * r - 1]
            + c[:-2 * r - 1, :-2 * r - 1]) / (2 * r + 1) ** 2


def look_stage(events):
    sv = Saved()
    base_render_settings(sv)
    if R.engine.startswith("BLENDER_EEVEE"):
        sv.set(sc.eevee, "taa_render_samples", SAMPLES)
    elif R.engine == "CYCLES":
        sv.set(sc.cycles, "samples", SAMPLES)
    sv.set(R.image_settings, "file_format", "PNG")
    sv.set(R.image_settings, "color_mode", "RGB")
    sv.set(R.image_settings, "color_depth", "8")
    cache = {}
    t = time.time()
    for e in events:
        o = bpy.data.objects[e["object"]]
        key = (e["measure"], e["cam"].name)
        if key not in cache:
            sc.frame_set(e["measure"])
            sc.camera = e["cam"]
            p = os.path.join(TMP, f"look_{e['measure']}_{e['cam'].name}.png")
            render(p)
            cache.clear()
            cache[key] = np.clip(load_px(p) * 255.0, 0, 255)
        with_ = cache[key]
        sc.camera = e["cam"]
        with Hidden(o):
            p = os.path.join(TMP, f"lookx_{e['measure']}_{re.sub(r'[^A-Za-z0-9_.-]', '_', o.name)}.png")
            render(p)
            without = np.clip(load_px(p) * 255.0, 0, 255)
        r = max(1, round(min(with_.shape[:2]) / 180))       # what the eye sees: dither and noise averaged out
        d = np.abs(blur(with_, r) - blur(without, r)).max(axis=2)
        ch, faint = d > LEVEL, d > FAINT
        n = int(ch.sum())
        e["look_px"], e["look_pct"] = n, round(100.0 * n / ch.size, 3)
        e["look_faint_pct"] = round(100.0 * float(faint.mean()), 3)
        e["look_max"] = round(float(d.max()), 1)
        m = ch if n else faint
        if m.any():
            ys, xs = np.nonzero(m)
            h, w = m.shape
            e["look_box"] = [round(xs.min() / w, 3), round(ys.min() / h, 3), round((xs.max() + 1) / w, 3),
                             round((ys.max() + 1) / h, 3)]
        e["_imgs"] = (without, with_, ch, faint)
    sv.undo()
    print(f"popin check: look renders done in {time.time() - t:.0f} s", flush=True)


# ------------------------------------------------------------------------------------------------ sheets
GLYPH = {"0": "01110100011001110101110011000101110", "1": "00100011000010000100001000010001110",
         "2": "01110100010000100010001000100011111", "3": "11111000100010000010000011000101110",
         "4": "00010001100101010010111110001000010", "5": "11111100001111000001000011000101110",
         "6": "00110010001000011110100011000101110", "7": "11111000010001000100010000100001000",
         "8": "01110100011000101110100011000101110", "9": "01110100011000101111000010001001100",
         "A": "01110100011000111111100011000110001", "B": "11110100011000111110100011000111110",
         "C": "01110100011000010000100001000101110", "D": "11110100011000110001100011000111110",
         "E": "11111100001000011110100001000011111", "F": "11111100001000011110100001000010000",
         "G": "01110100011000010111100011000101111", "H": "10001100011000111111100011000110001",
         "I": "01110001000010000100001000010001110", "J": "00111000100001000010000101001001100",
         "K": "10001100101010011000101001001010001", "L": "10000100001000010000100001000011111",
         "M": "10001110111010110101100011000110001", "N": "10001100011100110101100111000110001",
         "O": "01110100011000110001100011000101110", "P": "11110100011000111110100001000010000",
         "Q": "01110100011000110001101011001001101", "R": "11110100011000111110101001001010001",
         "S": "01111100001000001110000010000111110", "T": "11111001000010000100001000010000100",
         "U": "10001100011000110001100011000101110", "V": "10001100011000110001100010101000100",
         "W": "10001100011000110101101011010101010", "X": "10001100010101000100010101000110001",
         "Y": "10001100010101000100001000010000100", "Z": "11111000010001000100010001000011111",
         " ": "0" * 35, "-": "00000000000000011111000000000000000", "_": "00000000000000000000000000000011111",
         ".": "00000000000000000000000000110001100", "!": "00100001000010000100001000000000100",
         "+": "00000001000010011111001000010000000"}


def stamp(img, text, x, y, px=2, colour=(255, 220, 0)):
    text = "".join(ch if ch in GLYPH else " " for ch in str(text).upper())
    h, w = img.shape[:2]
    img[y:min(h, y + 9 * px), x:min(w, x + len(text) * 6 * px + px)] = 0
    for k, ch in enumerate(text):
        for b, bit in enumerate(GLYPH[ch]):
            if bit == "1":
                r, q = divmod(b, 5)
                yy, xx = y + px + r * px, x + px + (k * 6 + q) * px
                if yy + px <= h and xx + px <= w:
                    img[yy:yy + px, xx:xx + px] = colour


def sheet(e):
    without, with_, ch, faint = e["_imgs"]
    marked = with_.copy()
    marked[faint & ~ch] = marked[faint & ~ch] * 0.5 + np.array([255.0, 200.0, 0.0]) * 0.5
    marked[ch] = marked[ch] * 0.35 + np.array([255.0, 0.0, 0.0]) * 0.65
    h = with_.shape[0]
    sep = np.full((h, 4, 3), 255.0, np.float32)
    img = np.concatenate([without, sep, with_, sep, marked], axis=1)
    px = max(2, h // 300)
    stamp(img, "WITHOUT", 4, 4, px)
    stamp(img, f"{e['kind']} {e['shot']} {e['measure']}", with_.shape[1] + 8, 4, px)
    stamp(img, f"{e['look_pct']}% +{e['look_faint_pct']}%", 2 * with_.shape[1] + 12, 4, px)
    stamp(img, re.sub(r"[^A-Za-z0-9 ._-]", " ", e["object"])[:28], 4, h - 10 * px, px)
    os.makedirs(os.path.join(OUT, "sheets"), exist_ok=True)
    name = os.path.join(OUT, "sheets", f"{e['shot']}_f{e['measure']}_{re.sub(r'[^A-Za-z0-9_.-]', '_', e['object'])}.jpg")
    ih, iw = img.shape[:2]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{iw}x{ih}", "-i", "-",
                    "-q:v", "3", name], input=np.clip(img, 0, 255).astype(np.uint8).tobytes(), check=True)
    return name


# ------------------------------------------------------------------------------------------------ run
try:
    if EVENTS:
        id_stage(EVENTS)
        seen = [e for e in EVENTS if e.get("id_px") is None or
                (e["id_px"] >= ID_MIN_PX and e["id_pct"] >= ID_MIN_PCT)]
        if LOOK and seen:
            look_stage(seen)
    for e in EVENTS:
        if e.get("id_px") is not None and (e["id_px"] < ID_MIN_PX or e["id_pct"] < ID_MIN_PCT):
            e["flagged"], e["why"] = False, ("not in view" if not e["id_px"] else "hardly in view")
        elif LOOK:
            e["flagged"] = e.get("look_pct", 0) >= MIN_PCT
            e["faint"] = not e["flagged"] and e.get("look_faint_pct", 0) >= MIN_PCT
            e["why"] = ("clearly visible" if e["flagged"] else
                        "only a faint change (the start of a fade-in, a thin veil?): look at its sheet" if e["faint"]
                        else "changes nothing visible in the picture")
        else:
            e["flagged"] = e.get("id_pct") is not None and e["id_pct"] >= MIN_PCT
            e["why"] = "in view (no look renders)" if e["flagged"] else "small"
        if (e["flagged"] or e.get("faint")) and "_imgs" in e:
            e["sheet"] = sheet(e)
        ids = (f"{e['id_pct']:.2f} % of the frame in view" if e.get("id_px") is not None else "fog (look only)")
        look = (f", the picture changes clearly on {e['look_pct']:.2f} % (faintly on {e['look_faint_pct']:.2f} %)"
                if "look_pct" in e else "")
        where = e.get("look_box") or e.get("id_box")
        where = (f" at x {where[0]:.2f}-{where[2]:.2f}, y {where[1]:.2f}-{where[3]:.2f}"
                 if where and (e["flagged"] or e.get("faint")) else "")
        flick = f" (on for {e['on_frames']} frame{'s' if e['on_frames'] > 1 else ''}: a flicker)" if e["flicker"] else ""
        frame_word = "first visible frame" if e["kind"] == "POPIN" else "last visible frame"
        print(f"{'!!' if e['flagged'] else '? ' if e.get('faint') else 'ok'} {e['kind']:6s} {e['shot']} f{e['measure']} ({frame_word}) "
              f"{e['object']}: {ids}{look}{where}{flick}; {e['why']}" +
              (f"\n     switched by {e['switch']}" if e["flagged"] else ""), flush=True)
finally:
    if opts.get("debug"):
        print("popin check: renders kept in", TMP, flush=True)
    for f in ([] if opts.get("debug") else os.listdir(TMP)):
        try:
            os.remove(os.path.join(TMP, f))
        except OSError:
            pass
    try:
        os.rmdir(TMP)
    except OSError:
        pass

out = []
for e in EVENTS:
    d = {k: v for k, v in e.items() if not k.startswith("_") and k != "cam"}
    d["camera"] = e["cam"].name
    out.append(d)
json.dump(dict(blend=bpy.data.filepath, shots=[s["id"] for s in SHOTS], frames=len(frames), candidates=len(CANDS),
               min_pct=MIN_PCT, look=LOOK, events=out, flagged=sum(1 for e in EVENTS if e.get("flagged"))),
          open(os.path.join(OUT, "popins.json"), "w"), indent=1)
nf = sum(1 for e in EVENTS if e.get("flagged"))
print(f"popin check: {len(EVENTS)} switch(es) inside shots, {nf} flagged (!!), "
      f"{sum(1 for e in EVENTS if e.get('faint'))} faint (?), in {time.time() - T0:.0f} s; "
      f"{os.path.join(OUT, 'popins.json')}", flush=True)

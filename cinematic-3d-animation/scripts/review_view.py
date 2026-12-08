"""Opens a scene in Blender's window so the user can watch the whole animation through the shot cameras, before a
render, and say whether it is approved. The pre-render approval step uses `fast` with the film's sound.

    blender scene.blend --factory-startup --python review_view.py -- fast [sound.wav[@offset]]   # smooth, with sound
    blender scene.blend --factory-startup --python review_view.py                                 # final look, slow

Start it from a background shell (the command lasts as long as the window is open).

Safe to save from: it first saves the open scene as a review copy (<temp>/blender_review/<name>_review.blend, paths
remapped) and works on that, so nothing done or saved in this window reaches the real scene. After a rebuild, close
this window and open a new one: File > Revert would reload the old copy.

Every 3D view looks through the shot camera with no overlays, framed to fill the view; playing or scrubbing switches
cameras at each marker. An object that won't be in the render on a frame (hide_render on, invisible to the camera, or
a "vis" fade property at about 0) isn't drawn on that frame either, so the preview doesn't show a prop before it
appears. Nor is an x-ray casing faded out (its materials' keyed Principled Alpha at 0.3 or less): Solid shading
ignores the shader's alpha, so a zack-d cut-away's casing drew solid and hid everything inside it (2026-11-27).
Default: Rendered shading (EEVEE), the final look, too slow to play in real time.
fast: Solid shading in material colours, Simplify (no subdivision in the viewport), volumes (haze, dust) and
alpha-blended effect cards (spray, mist, flames, foam: Solid shading draws them as opaque grey slabs) not drawn, and
playback synced to the audio, so it runs at real speed (Blender drops frames it can't draw in time). Surfaces, light
and edges are simplified: judge the motion, the cameras and the timing here, the look on rendered frames. A sound file plays under it; @offset is
where the scene's first frame sits in that file, in seconds (for a scene that starts partway into the film).

Prints "review view: ready" with the copy's path, the frame range, the number of shots and the keys to press.
"""
import bpy, os, sys, tempfile

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FAST = "fast" in args
SOUND = next((a for a in args if a != "fast"), None)
ORIG_DIR = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else None   # before _copy() moves the file
DRAWN ={"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL", "GPENCIL"}
_watch, _display = [], {}


def _off_in_render(o):
    """True when o won't be in the render on this frame (read after the frame's keys and drivers are applied)."""
    if o.hide_render or not getattr(o, "visible_camera", True):
        return True
    v = o.get("vis")
    try:
        return v is not None and float(v) <= 0.05
    except (TypeError, ValueError):
        return False


def _volume_only(o):
    """A mesh whose materials only feed the Volume output (haze, dust): Solid shading would draw it as an opaque box
    that blocks the camera (Zama review, 2026-11-18), so the fast view leaves it out."""
    mats = [s.material for s in getattr(o, "material_slots", []) if s.material]
    if o.type != "MESH" or not mats:
        return False
    for m in mats:
        out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) \
            if m.node_tree else None
        if out is None or out.inputs["Surface"].is_linked or not out.inputs["Volume"].is_linked:
            return False
    return True


def _drawn_materials(o):
    """Every material o draws with: its slots, plus the ones its Geometry Nodes assign (Set Material, nested groups)."""
    mats = [s.material for s in getattr(o, "material_slots", []) if s.material]
    for md in getattr(o, "modifiers", []):
        if md.type != "NODES" or md.node_group is None:
            continue
        stack, seen = [md.node_group], set()
        while stack:
            ng = stack.pop()
            if ng.name in seen:
                continue
            seen.add(ng.name)
            for n in ng.nodes:
                if n.bl_idname == "GeometryNodeSetMaterial":
                    m = n.inputs["Material"].default_value
                    if m is not None:
                        mats.append(m)
                elif n.bl_idname == "GeometryNodeGroup" and n.node_tree is not None:
                    stack.append(n.node_tree)
    return mats


def _is_volume_mat(m):
    out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) \
        if m.node_tree else None
    return out is not None and not out.inputs["Surface"].is_linked and out.inputs["Volume"].is_linked


def _effect_only(o):
    """A procedural effect (Geometry Nodes) drawn only with alpha-blended or volume materials: spray, mist, flames,
    foam decals, god rays, an underwater volume. Solid shading draws each card as an opaque grey slab, so a wave crash
    or a fire turned into a wall of grey blocks (lifeboat review, 2026-11-22: the user saw "a lot of issues"); the
    fast view leaves them out, to be judged on rendered frames. Plain meshes (x-ray casings, glass) stay."""
    if o.type != "MESH" or not any(md.type == "NODES" for md in o.modifiers):
        return False
    mats = _drawn_materials(o)
    if not mats:
        return False
    return all(getattr(m, "surface_render_method", "") == "BLENDED" or _is_volume_mat(m) for m in mats)


def _srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _socket_colour(sock, depth=0, seen=None):
    """Roughly what colour a shader's Base Color input shows: its value, an image's mean, a ramp's mean, or the
    first colour found upstream. None when nothing readable feeds it."""
    if sock is None or depth > 6:
        return None
    if not sock.is_linked:
        v = getattr(sock, "default_value", None)
        try:
            return tuple(float(x) for x in v[:3])
        except TypeError:
            return None
    n = sock.links[0].from_node
    if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 0:
        im = n.image
        try:
            import numpy as np
            px = np.empty(len(im.pixels), dtype=np.float32)
            im.pixels.foreach_get(px)
            rgb = px.reshape(-1, im.channels)[::97, :3].mean(0)
            if im.colorspace_settings.name.lower().startswith("srgb") and not im.is_float:
                rgb = [_srgb_to_lin(float(c)) for c in rgb]
            return tuple(float(c) for c in rgb)
        except Exception:
            return None
    if n.type == "VALTORGB":
        els = n.color_ramp.elements
        return tuple(sum(e.color[i] for e in els) / len(els) for i in range(3))
    if n.type == "RGB":
        return tuple(n.outputs[0].default_value[:3])
    cols = []
    for inp in n.inputs:
        if inp.type == "RGBA":
            c = _socket_colour(inp, depth + 1)
            if c:
                cols.append(c)
    if cols:
        return tuple(sum(c[i] for c in cols) / len(cols) for i in range(3))
    return None


def _gn_refs(sc):
    """Objects that Geometry Nodes modifiers read (Object/Collection Info nodes or modifier inputs), recursively."""
    objs, seen_groups = set(), set()

    def take(v):
        if isinstance(v, bpy.types.Object):
            objs.add(v)
        elif isinstance(v, bpy.types.Collection):
            objs.update(v.all_objects)

    def walk(ng):
        if ng is None or ng.name in seen_groups:
            return
        seen_groups.add(ng.name)
        for n in ng.nodes:
            if n.type == "GROUP":
                walk(n.node_tree)
            for inp in n.inputs:
                if inp.type in ("OBJECT", "COLLECTION") and not inp.is_linked:
                    take(getattr(inp, "default_value", None))

    for o in sc.objects:
        for m in o.modifiers:
            if m.type != "NODES":
                continue
            props = getattr(m, "properties", None)          # Blender 5.2: inputs live on m.properties.inputs
            ins = getattr(props, "inputs", None) if props is not None else None
            if ins is not None:
                for name in dir(ins):
                    if name.startswith("Socket_"):
                        take(getattr(getattr(ins, name), "value", None))
            else:
                try:
                    for k in m.keys():
                        take(m.get(k))
                except TypeError:
                    pass
            walk(m.node_group)
    return objs


def _material_colours():
    """Solid shading draws each material's viewport colour, which built and imported materials leave at the
    default grey: the Zama review showed a grey world (2026-11-18). Give each one its shader's colour instead (the
    review copy only)."""
    done = 0
    for m in bpy.data.materials:
        if not m.node_tree or any(abs(c - 0.8) > 1e-3 for c in m.diffuse_color[:3]):
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type in ("BSDF_PRINCIPLED", "BSDF_DIFFUSE")), None)
        if bsdf is None:
            continue
        col = _socket_colour(bsdf.inputs.get("Base Color") or bsdf.inputs.get("Color"))
        if col:
            m.diffuse_color = (col[0], col[1], col[2], 1.0)
            done += 1
    return done


def _fcurves(idb):
    """The F-curves of an ID's action, in the layered (Blender 4.4+) and the old API."""
    ad = getattr(idb, "animation_data", None)
    act = getattr(ad, "action", None) if ad else None
    if act is None:
        return []
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in getattr(strip, "channelbags", []):
                out.extend(cb.fcurves)
    return out


_xray = {}     # object name -> the keyed Alpha sockets of its materials (x-ray fades)


def _find_xray(sc):
    """Objects whose materials fade by a keyed Principled BSDF Alpha (the zack-d x-ray)."""
    keyed = {}
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        paths = {fc.data_path for fc in _fcurves(m.node_tree)}
        if not paths:
            continue
        socks = []
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and "Alpha" in n.inputs:
                sock = n.inputs["Alpha"]
                if sock.path_from_id("default_value") in paths:
                    socks.append(sock)
        if socks:
            keyed[m.name] = socks
    for o in sc.objects:
        socks = [k for sl in getattr(o, "material_slots", []) if sl.material and sl.material.name in keyed
                 for k in keyed[sl.material.name]]
        if socks:
            _xray[o.name] = socks


def _faded(o):
    socks = _xray.get(o.name)
    if not socks:
        return False
    try:
        return max(float(k.default_value) for k in socks) <= 0.3
    except ReferenceError:
        return False


def _sync(*_):
    """Draws as wire (which isn't drawn at all with overlays off) whatever is out of the render on this frame. Hiding
    the object instead could stop Blender evaluating it, and then it would never come back."""
    for o in _watch:
        try:
            want = "WIRE" if (_off_in_render(o) or _faded(o)) else _display[o.name]
            if o.display_type != want:
                o.display_type = want
        except ReferenceError:
            pass


def _copy():
    src = bpy.data.filepath
    if not src:
        return "(unsaved scene: no copy)"
    d = os.path.join(tempfile.gettempdir(), "blender_review")
    os.makedirs(d, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = os.path.join(d, (stem if stem.endswith("_review") else stem + "_review") + ".blend")
    if os.path.abspath(src) != os.path.abspath(dst):
        with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
            bpy.ops.wm.save_as_mainfile(filepath=dst, relative_remap=True)
    return dst


def _sound():
    sc = bpy.context.scene
    path, _, off = SOUND.partition("@")
    if not os.path.exists(path):
        print("review view: no sound file", path, flush=True)
        return
    se = sc.sequence_editor_create()
    strips = se.strips if hasattr(se, "strips") else se.sequences
    # A scene that already plays this file from its own strip would play it twice, 6 dB louder and clipping
    # (Boring Tunnel, 2026-12-07: final_mix.wav doubled to +3.3 dBFS). Mute the scene's copy; ours keeps the offset.
    # A "//" path in the temp copy climbs out through /var/folders (_copy() remaps it), and on macOS /var is a link to
    # /private/var: realpath follows the link before the "..", landing in /private/Users/... So collapse the ".."
    # first (normpath), and also read the path from the original file's folder, as it was before the copy
    # (Boring Tunnel, 2026-12-07: the relinked premium mix was not muted and played twice).
    def _canon(p):
        return os.path.realpath(os.path.normpath(p))
    same = _canon(bpy.path.abspath(path))

    def _where(snd):
        out = {_canon(bpy.path.abspath(snd.filepath, library=snd.library))}
        if ORIG_DIR and snd.filepath.startswith("//") and not snd.library:
            out.add(_canon(bpy.path.abspath(snd.filepath, start=ORIG_DIR)))
        return out
    for s in getattr(se, "strips_all", None) or se.sequences_all:
        snd = getattr(s, "sound", None)
        if s.type == "SOUND" and not s.mute and snd and same in _where(snd):
            s.mute = True
            print("review view: muted the scene's own strip", repr(s.name), "(same file as the review sound)", flush=True)
    fps = sc.render.fps / sc.render.fps_base
    start = sc.frame_start - int(round(float(off or 0) * fps))   # may start before the first frame
    strips.new_sound("ReviewSound", path, 1, start)
    sc.render.use_sequencer = False          # the sound is for listening; renders stay the 3D scene


def _setup():
    copy = _copy()
    sc = bpy.context.scene
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type != "VIEW_3D":
                continue
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.region_3d.view_perspective = "CAMERA"
                    sp.overlay.show_overlays = False
                    if FAST:
                        sp.shading.type = "SOLID"
                        sp.shading.color_type = "MATERIAL"
                        sp.shading.light = "STUDIO"
                        sp.shading.show_shadows = False
                        sp.shading.background_type = "VIEWPORT"     # a hazy sky, not the editor's grey
                        sp.shading.background_color = (0.55, 0.60, 0.68)
                    else:
                        sp.shading.type = "RENDERED"
            region = next((r for r in area.regions if r.type == "WINDOW"), None)
            if region is not None:
                try:
                    with bpy.context.temp_override(window=win, area=area, region=region):
                        bpy.ops.view3d.view_center_camera()          # the frame fills the view
                except Exception as e:
                    print("review view: couldn't frame the camera:", e, flush=True)
            area.tag_redraw()
    if FAST:
        print(f"review view: {_material_colours()} materials given their shader colour for Solid shading", flush=True)
        sc.render.use_simplify = True
        sc.render.simplify_subdivision = 0      # viewport only; the render value is untouched
        sc.sync_mode = "AUDIO_SYNC"
        if SOUND:
            _sound()
    # Objects disabled in viewports (hide_viewport) drop out of the viewport's scene, so a crowd that instances them
    # (Geometry Nodes Object/Collection Info) drew nothing: the Zama review showed no elephants (2026-11-18). Turn
    # them back on as WIRE, which isn't drawn with overlays off, so they feed the crowds without being seen.
    # Only what Geometry Nodes reads: turning on every disabled object also showed a coarse ground proxy as white
    # patches. They are hidden with the eye (hide_set), which still lets the crowds read them, in every shading mode.
    sources = [o for o in _gn_refs(sc) if o.hide_viewport]
    for o in sources:
        o.hide_viewport = False
        try:
            o.hide_set(True)
        except RuntimeError:
            o.display_type = "WIRE"
    if sources:
        print(f"review view: {len(sources)} viewport-disabled objects that crowds instance turned back on (hidden)",
              flush=True)
    _find_xray(sc)
    _watch[:] = [o for o in sc.objects if o.type in DRAWN and o not in sources
                 and (o.animation_data or "vis" in o or _off_in_render(o) or o.name in _xray)]
    if _xray:
        print(f"review view: {len(_xray)} x-ray casings left out of the view while faded:",
              ", ".join(sorted(_xray)[:20]), flush=True)
    _display.update({o.name: o.display_type for o in _watch})
    if FAST:
        vols = [o for o in sc.objects if _volume_only(o) or _effect_only(o)]
        for o in vols:
            o.display_type = "WIRE"            # not drawn with overlays off
            _display[o.name] = "WIRE"
        if vols:
            print(f"review view: {len(vols)} volumes and effect cards left out of the fast view (judge them on rendered "
                  f"frames):", ", ".join(o.name for o in vols[:40]), flush=True)
    bpy.app.handlers.frame_change_post.append(_sync)
    sc.frame_set(sc.frame_start)
    _sync()
    shots = sum(1 for m in sc.timeline_markers if m.camera)
    sound = SOUND if (FAST and SOUND) else "the scene's own, if any"
    print(f"review view: ready ({'fast' if FAST else 'rendered'}), frames {sc.frame_start}-{sc.frame_end}, {shots} "
          f"shots, sound {sound}; working on the copy {copy}. Space plays, Shift+Left goes back to the start.",
          flush=True)
    return None


bpy.app.timers.register(_setup, first_interval=1.5)

"""Emphasis effects, timed as measured.

    fx.highlight_pulse(obj, frame, color=None)       # flash: on in 2 frames, hold 3, off in 4 (Etch f140-148),
                                                     # the fall 0.30/0.12/0.04 of the peak so it visibly dims;
                                                     # color a palette name or hex (danger_red for pain)
    fx.xray_fade(objs, frame, frames=8, to_alpha=0)  # casing goes see-through over 8 frames, ease-in (Etch
                                                     # f32-40), then HOLDS until the next xray key on it;
                                                     # frames=0 sets it at once (skin back on a cut: to_alpha=1);
                                                     # one layer (Transparency Overlap off: no liner flash)
    fx.glow_travel(obj, f0, f1, axis="X")            # emissive band runs along a part (Etch wire, f84-117)
    fx.arrow(start, end, frame, until=None)          # cyan arrow pops in over 3 frames (Etch f166), gone from
                                                     # until+1; shaft radius 3.5 % of its length (any scale)
    fx.tint_light(light, frame, color)               # a light's colour from this frame on (danger beats)

Effects copy the object's materials before changing them, so shared materials elsewhere in
the scene are untouched. Keys are per frame: LINEAR inside a ramp, CONSTANT where a value holds, no
Blender easing. Each effect sets the interpolation of its own keys only.
"""
import bpy
from mathutils import Vector

from . import config, easing
from .look import hex_to_linear

TIMING = dict(
    pulse=dict(rise=2, hold=3, fall=4,       # Etch: coverage 0.013 -> 0.136 (2 fr) -> 0.131 -> 0.039 -> 0
               # the fall's shape, (fraction through the fall, fraction of the peak): see _fall
               fall_shape=((0.25, 0.30), (0.50, 0.12), (0.75, 0.04))),
    xray=dict(frames=8, ease="in_quad"),     # red casing coverage 0.242 -> 0.209 -> 0.141 -> 0.040 -> 0
    arrow=dict(pop=3, ease="out_back",       # cyan coverage 0 -> 3.2 % in 2 frames
               radius_frac=0.035),           # CHOICE: shaft radius / arrow length (chunky at phone size)
)


def _color(c, default):
    """A palette name (config.PALETTE key) or a hex colour."""
    c = c or default
    return config.PALETTE.get(c, c)


def _own_materials(obj):
    mats = []
    for slot in obj.material_slots:
        if slot.material and not slot.material.get("zd_copy"):
            m = slot.material.copy()
            m["zd_copy"] = True
            slot.material = m
        if slot.material:
            mats.append(slot.material)
    if not mats and obj.type == "MESH":
        m = bpy.data.materials.new(f"{obj.name}_zd")
        m.use_nodes = True
        m["zd_copy"] = True
        obj.data.materials.append(m)
        mats.append(m)
    return mats


def _surface_link(nt):
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
    link = out.inputs["Surface"].links[0] if out.inputs["Surface"].links else None
    return out, link


def _fcurves(idb, path):
    from .camera import own_fcurves
    return [fc for fc in own_fcurves(idb) if fc.data_path == path]


def _set_interp(idb, path, frames, interp="LINEAR", hold=()):
    """Interpolation of this path's keys at `frames` (other keys untouched); CONSTANT on the frames in `hold`."""
    fr, hd = {round(f) for f in frames}, {round(f) for f in hold}
    for fc in _fcurves(idb, path):
        for kp in fc.keyframe_points:
            x = round(kp.co.x)
            if x in hd:
                kp.interpolation = "CONSTANT"
            elif x in fr:
                kp.interpolation = interp


def _key_value(sock, frames_values, interp="LINEAR", hold_last=False):
    for f, v in frames_values:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)
    frames = [f for f, _ in frames_values]
    _set_interp(sock.id_data, sock.path_from_id("default_value"), frames, interp,
                hold=frames[-1:] if hold_last else ())


def _value_at(sock, frame):
    """The socket's animated value at `frame` (its current value when it has no keys)."""
    fcs = _fcurves(sock.id_data, sock.path_from_id("default_value"))
    return fcs[0].evaluate(frame) if fcs else sock.default_value


def _inject_emission(mat, color, name):
    """Mix Shader between the material's surface and an emission; returns the mix factor socket."""
    mat.use_nodes = True
    nt = mat.node_tree
    out, link = _surface_link(nt)
    em = nt.nodes.new("ShaderNodeEmission")
    em.name = f"{name}_em"
    em.inputs["Color"].default_value = hex_to_linear(color)
    em.inputs["Strength"].default_value = 4.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.name = f"{name}_mix"
    if link:
        nt.links.new(link.from_socket, mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mix.inputs["Fac"], em


def _fall(u):
    """The pulse's mix through its fall, as a fraction of the peak (u: 0 at the last held frame, 1 at the end of the
    fall): 0.30, 0.12 and 0.04 on the 4-frame fall's first three frames, then 0; other fall lengths interpolate the
    same shape. A linear fall (0.75, 0.50, 0.25) never showed: at emission strength 4 even a quarter of the peak
    reads full yellow, so a big flash stayed on to its last frame and vanished in one (a frame_check pop of 8-29 on
    the lifeboat film's F04, S04, S05, S10 and G07, 2026-11-24). This shape dims visibly every frame, as the
    reference's flash fades (coverage 0.131 -> 0.039 -> 0)."""
    pts = [(0.0, 1.0)] + [tuple(p) for p in TIMING["pulse"]["fall_shape"]] + [(1.0, 0.0)]
    u = min(1.0, max(0.0, u))
    for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
        if u <= u1:
            return v0 + (v1 - v0) * (u - u0) / (u1 - u0)
    return 0.0


def highlight_pulse(obj, frame, color=None, strength=4.0, rise=None, hold=None, fall=None, peak=0.85):
    """Flash at `frame`: emission mixed in over 2 frames, held 3, out over 4 (measured) along _fall's shape.
    color: a palette name or hex (default highlight_yellow; danger_red for pain). Pulses of one colour on one
    material share one mix."""
    t = TIMING["pulse"]
    rise, hold, fall = rise or t["rise"], hold or t["hold"], fall or t["fall"]
    color = _color(color, "highlight_yellow")
    tag = "zd_pulse_" + color.lstrip("#").lower()
    for m in _own_materials(obj):
        mix = m.node_tree.nodes.get(f"{tag}_mix") if m.use_nodes and m.node_tree else None
        if mix is None:
            fac, em = _inject_emission(m, color, tag)
            em.inputs["Strength"].default_value = strength
        else:
            fac = mix.inputs["Fac"]
        keys = [(frame - rise - 1, 0.0), (frame - rise, 0.0)]
        keys += [(frame - rise + i, peak * i / rise) for i in range(1, rise + 1)]
        keys += [(frame + i, peak) for i in range(1, hold + 1)]
        keys += [(frame + hold + i, peak * _fall(i / fall)) for i in range(1, fall + 1)]
        _key_value(fac, keys)


def xray_fade(objs, frame, frames=None, ease=None, to_alpha=0.0, from_alpha=None):
    """Fade casings see-through so the camera can push inside: alpha from its value at `frame` (1 when unkeyed)
    to `to_alpha` (0 gone, 0.1-0.3 a glassy wall) over `frames` (8, ease-in, measured), then HOLD until the next
    xray key on that object. frames=0 sets to_alpha at once: put the skin back on a cut with to_alpha=1.

    The casing is BLENDED with Transparency Overlap OFF: EEVEE then draws only each object's nearest surface (a
    depth pre-pass), one see-through layer over what is behind it. With overlap on (Blender's default), the moment
    alpha dips under 1 the mesh's faces are blended in index order with no depth between them, so a casing's own
    inner liner drew over its skin: the lifeboat film's hull flashed flat grey, then pink, for the first 3-8 fade
    frames (F03, 2026-11-23), while at exactly 1 EEVEE draws it opaque and the skin looked right."""
    t = TIMING["xray"]
    frames = t["frames"] if frames is None else int(frames)
    f = easing.ease(ease or t["ease"])
    for obj in objs:
        for m in _own_materials(obj):
            m.use_nodes = True
            if hasattr(m, "surface_render_method"):
                m.surface_render_method = "BLENDED"
            if hasattr(m, "use_transparency_overlap"):
                m.use_transparency_overlap = False
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            a = bsdf.inputs["Alpha"]
            a0 = _value_at(a, frame) if from_alpha is None else from_alpha
            if frames <= 0:
                keys = [(frame, to_alpha)]
            else:
                keys = [(frame, a0)] + [(frame + i, a0 + (to_alpha - a0) * f(i / frames)) for i in range(1, frames + 1)]
            _key_value(a, keys, hold_last=True)


def glow_travel(obj, f0, f1, axis="X", width=0.08, color=None, strength=6.0, ease="linear"):
    """An emissive band (width as a fraction of the object's length) runs along the object's
    generated texture coordinate on `axis` from 0 to 1 between frames f0 and f1."""
    color = _color(color, "pulse_yellow")
    fe = easing.ease(ease)
    for m in _own_materials(obj):
        m.use_nodes = True
        nt = m.node_tree
        out, link = _surface_link(nt)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        sub = nt.nodes.new("ShaderNodeMath"); sub.operation = "SUBTRACT"
        ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = width
        mr.inputs["From Max"].default_value = 0.0
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = hex_to_linear(color)
        em.inputs["Strength"].default_value = strength
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs[axis], sub.inputs[0])
        nt.links.new(sub.outputs[0], ab.inputs[0])
        nt.links.new(ab.outputs[0], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], mix.inputs["Fac"])
        if link:
            nt.links.new(link.from_socket, mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        n = max(1, f1 - f0)
        keys = [(f0 - 1, -1.0)] + [(f0 + i, fe(i / n) * (1 + 2 * width) - width) for i in range(0, n + 1)] + [(f1 + 1, 2.0)]
        _key_value(sub.inputs[1], keys)


def arrow(start, end, frame, color=None, radius=None, head=3.0, strength=3.0, name="ZD_Arrow", pop=None,
          until=None):
    """Emissive arrow mesh from start to end that pops in (scale 0 -> 1, out_back, 3 frames) and is gone from
    frame until+1 (None: it stays). radius: the shaft's; default 3.5 % of the arrow's length, so it reads the
    same at any scale (a 4 cm arrow on organs, a 1 m arrow on a car). It casts no shadow: a graphic, not a prop
    (the hyperloop film, 2026-11-28: arrows beside a subject threw arrow shapes onto the void floor and onto the
    parts they pointed at)."""
    color = _color(color, "arrow_cyan")
    start, end = Vector(start), Vector(end)
    L = (end - start).length
    radius = radius or max(L * TIMING["arrow"]["radius_frac"], 1e-4)
    hl = min(L * 0.35, radius * head * 3)
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=L - hl, vertices=16)
    shaft = bpy.context.active_object
    shaft.location = (0, 0, (L - hl) / 2)
    bpy.ops.mesh.primitive_cone_add(radius1=radius * head, depth=hl, vertices=24)
    tip = bpy.context.active_object
    tip.location = (0, 0, L - hl / 2)
    bpy.ops.object.select_all(action="DESELECT")
    shaft.select_set(True); tip.select_set(True)
    bpy.context.view_layer.objects.active = shaft
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    ob.location = start
    ob.rotation_euler = (end - start).normalized().to_track_quat("Z", "Y").to_euler()
    ob.visible_shadow = False
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = hex_to_linear(color)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    ob.data.materials.append(mat)
    n = pop or TIMING["arrow"]["pop"]
    f = easing.ease(TIMING["arrow"]["ease"])
    frs = [frame - 1] + list(range(frame, frame + n + 1))
    for i, fr in enumerate(frs):
        k = 0.0 if i == 0 else max(0.0, f(min(1.0, (i - 1) / n)))
        ob.scale = (k, k, k) if k > 0 else (1e-4,) * 3
        ob.keyframe_insert("scale", frame=fr)
    hold = [frs[-1]]
    if until is not None and until + 1 > frs[-1]:
        ob.scale = (1e-4,) * 3
        ob.keyframe_insert("scale", frame=until + 1)
        hold.append(until + 1)
        for fr, hide in ((frame - 1, False), (until + 1, True)):
            ob.hide_render = hide
            ob.keyframe_insert("hide_render", frame=fr)
        _set_interp(ob, "hide_render", [frame - 1, until + 1], hold=[frame - 1, until + 1])
    _set_interp(ob, "scale", frs, "LINEAR", hold=hold)
    return ob


def tint_light(light_obj, frame, color):
    """The light's colour from `frame` on (one CONSTANT key): the key light red on a danger beat, back after.
    color: a palette name, hex, or an RGB tuple (linear)."""
    ld = light_obj.data
    ld.color = hex_to_linear(_color(color, "danger_red"))[:3] if isinstance(color, str) else tuple(color)[:3]
    ld.keyframe_insert("color", frame=frame)
    _set_interp(ld, "color", [frame], hold=[frame])

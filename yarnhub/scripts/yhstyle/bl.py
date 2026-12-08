"""Small Blender helpers the kit, the effects and the build share (yarnhub skill; needs bpy)."""
import math

import bpy
from mathutils import Vector

FWD, UP = Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0))      # a subject's local forward and up


def fps():
    r = bpy.context.scene.render
    return r.fps / r.fps_base


def frame(t):
    """Scene frame of t seconds (frame 1 = 0.000 s)."""
    return bpy.context.scene.frame_start + int(round(t * fps()))


def set_time(t):
    bpy.context.scene.frame_set(frame(t))
    bpy.context.view_layer.update()


def fcurves(idblock):
    """F-curves of an ID's action, for classic and layered (Blender 4.4+) actions."""
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if getattr(act, "fcurves", None) is not None:
        try:
            return list(act.fcurves)
        except Exception:
            pass
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                out.extend(cb.fcurves)
    return out


def interp(idblock, mode, path=None):
    for fc in fcurves(idblock):
        if path is None or fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation = mode


def remove_fcurves(idblock, paths):
    """Drop the F-curves of these data paths from an ID's action (classic or layered); returns how many went."""
    ad = idblock.animation_data
    if not ad or not ad.action:
        return 0
    act, n = ad.action, 0
    bags = []
    if getattr(act, "fcurves", None) is not None:
        bags.append(act.fcurves)
    else:
        for layer in getattr(act, "layers", []):
            for strip in layer.strips:
                for cb in strip.channelbags:
                    bags.append(cb.fcurves)
    for bag in bags:
        for fc in [f for f in bag if f.data_path in paths]:
            bag.remove(fc)
            n += 1
    return n


def key(idblock, path, f, value=None, index=-1, mode=None):
    """Set (if a value is given) and key one property at frame f; mode sets that key's interpolation."""
    if value is not None:
        if index >= 0:
            getattr(idblock, path)[index] = value
        else:
            setattr(idblock, path, value)
    idblock.keyframe_insert(path, index=index, frame=f)
    if mode:
        for fc in fcurves(idblock):
            if fc.data_path == path and (index < 0 or fc.array_index == index):
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - f) < 0.5:
                        kp.interpolation = mode


def coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def link(o, collection=None):
    (collection or bpy.context.scene.collection).objects.link(o)
    return o


def empty(name, collection=None, size=0.3, kind="PLAIN_AXES"):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = size
    o.empty_display_type = kind
    return link(o, collection)


def material(name, rgb, rough=0.7, metal=0.0, emit=0.0, emit_rgb=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*(emit_rgb or rgb), 1.0)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1.0)
    return m


def subjects():
    """{name: root} for every SUBJ_<name> empty in the scene."""
    return {o.name[5:]: o for o in bpy.data.objects if o.name.startswith("SUBJ_")}


def points():
    """{"name.point": empty} for every PT_<name>.<point> empty."""
    return {o.name[3:]: o for o in bpy.data.objects if o.name.startswith("PT_")}


def size_of(root):
    """(length, width, height) in metres: the root's "size" property, else its mesh children's bounds."""
    if "size" in root.keys():
        s = root["size"]
        return float(s[0]), float(s[1]), float(s[2])
    inv = root.matrix_world.inverted()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in root.children_recursive:
        if o.type == "MESH":
            for c in o.bound_box:
                p = inv @ (o.matrix_world @ Vector(c))
                lo = Vector(map(min, lo, p))
                hi = Vector(map(max, hi, p))
    if lo.x > hi.x:
        return 4.0, 2.0, 2.0
    return hi.y - lo.y, hi.x - lo.x, hi.z


def extent(root):
    """(length, width, height) of everything under a subject as it stands now, gun included: its mesh
    descendants' bounds in the root's own axes. The "size" property is the hull; this is what a lens has to hold."""
    inv = root.matrix_world.inverted()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in root.children_recursive:
        if o.type == "MESH" and max(abs(v) for v in o.matrix_world.to_scale()) > 1e-4:
            for c in o.bound_box:
                p = inv @ (o.matrix_world @ Vector(c))
                lo = Vector(map(min, lo, p))
                hi = Vector(map(max, hi, p))
    if lo.x > hi.x:
        return size_of(root)
    return hi.y - lo.y, hi.x - lo.x, hi.z - min(lo.z, 0.0)


def state(root):
    """Where a subject is now: centre, forward, left, up (unit vectors), and its size."""
    M = root.matrix_world
    R = M.to_3x3().normalized()
    f, u = (R @ FWD).normalized(), (R @ UP).normalized()
    L, W, H = size_of(root)
    return dict(c=M.translation.copy(), f=f, u=u, l=u.cross(f), L=L, W=W, H=H)


def facing(o):
    """(position, the way it faces) of a point empty: its local -Y, as for subjects."""
    M = o.matrix_world
    return M.translation.copy(), (M.to_3x3().normalized() @ FWD).normalized()


def heading_to_rot(heading):
    """Compass heading in degrees (0 faces +Y, 90 faces +X) to a Z rotation for a subject whose forward is -Y."""
    return math.radians(180.0 - heading)

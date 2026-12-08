"""The look of a theatre, applied to a scene (yarnhub skill; runs inside Blender).

    look.apply("land_overcast", film, project)     sun, sky, aerial haze, AgX grade, EEVEE, the film's frame and rate

One hue family per film, neutral blacks, haze between the layers: each preset of config.LOOKS is a place to start
(ESTIMATE), and scripts/look_check.py measures what it gives against the reference films' brightness bands. A
scene's own sun or sky wins when it carries the custom property "keep" (an HDRI the user approved, a lit set).
The render settings are the cinematic skill's: motion blur 0.3 opening on the frame, frames never overwritten, PNG.
"""
import math
import os

import bpy
from mathutils import Vector

from . import config

SUN, WORLD, COMP = "YH_Sun", "YH_World", "YH_Haze"


def _engine(sc, name="BLENDER_EEVEE"):
    for n in (name, "BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = n
            return n
        except TypeError:
            continue
    return sc.render.engine


def _set_look(sc, want):
    """Blender's look names changed between versions ("AgX - High Contrast" / "High Contrast"): take what is there."""
    for n in (want, want.replace("AgX - ", ""), "AgX - " + want.replace("AgX - ", "")):
        try:
            sc.view_settings.look = n
            return n
        except TypeError:
            continue
    print(f"look: no colour-management look {want!r} in this Blender; left at {sc.view_settings.look!r}")
    return sc.view_settings.look


def sun_direction(el, az):
    """Unit vector toward the sun: height `el` degrees, compass bearing `az` (0 = +Y, 90 = +X)."""
    e, a = math.radians(el), math.radians(az)
    return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))


def _sun(sc, L):
    o = bpy.data.objects.get(SUN)
    if o is None:
        ld = bpy.data.lights.new(SUN, "SUN")
        o = bpy.data.objects.new(SUN, ld)
        sc.collection.objects.link(o)
    ld = o.data
    ld.energy = L["sun_w"]
    ld.color = L["sun_rgb"]
    ld.angle = math.radians(L.get("sun_angle", 4.0))
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = sun_direction(L["sun_el"], L["sun_az"]).to_track_quat("Z", "Y")
    return o


def _world(sc, L):
    """A sky that runs from the haze colour at the horizon to the sky colour overhead (and a darker ground below)."""
    if sc.world is not None and sc.world.get("keep"):
        w = sc.world
    else:
        w = bpy.data.worlds.get(WORLD) or bpy.data.worlds.new(WORLD)
        w.use_nodes = True
        nt = w.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Strength"].default_value = L["sky_w"]
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        up = nt.nodes.new("ShaderNodeMapRange")
        up.inputs["From Min"].default_value, up.inputs["From Max"].default_value = 0.0, 0.55
        nt.links.new(sep.outputs["Z"], up.inputs["Value"])
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "POWER"
        pw.inputs[1].default_value = 0.6
        nt.links.new(up.outputs[0], pw.inputs[0])
        sky = nt.nodes.new("ShaderNodeMix")
        sky.data_type = "RGBA"
        sky.inputs[6].default_value = (*L["haze_rgb"], 1.0)
        sky.inputs[7].default_value = (*L["sky_rgb"], 1.0)
        nt.links.new(pw.outputs[0], sky.inputs["Factor"])
        dn = nt.nodes.new("ShaderNodeMapRange")
        dn.inputs["From Min"].default_value, dn.inputs["From Max"].default_value = -0.25, 0.0
        nt.links.new(sep.outputs["Z"], dn.inputs["Value"])
        gr = nt.nodes.new("ShaderNodeMix")
        gr.data_type = "RGBA"
        gr.inputs[6].default_value = tuple(c * 0.45 for c in L["haze_rgb"]) + (1.0,)
        nt.links.new(dn.outputs[0], gr.inputs["Factor"])
        nt.links.new(sky.outputs[2], gr.inputs[7])
        nt.links.new(gr.outputs[2], bg.inputs["Color"])
        nt.links.new(bg.outputs[0], out.inputs["Surface"])
        sc.world = w
    w.mist_settings.start, w.mist_settings.depth = L["mist"]
    w.mist_settings.falloff = "QUADRATIC"
    return w


def _haze(sc, L):
    """Aerial perspective: the mist pass mixed toward the haze colour, then the saturation trim."""
    sc.view_layers[0].use_pass_mist = True
    ng = bpy.data.node_groups.get(COMP) or bpy.data.node_groups.new(COMP, "CompositorNodeTree")
    ng.nodes.clear()
    rl = ng.nodes.new("CompositorNodeRLayers")
    try:
        out = ng.nodes.new("NodeGroupOutput")                       # Blender 5: the tree's own output
        if not ng.interface.items_tree:
            ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    except Exception:
        out = ng.nodes.new("CompositorNodeComposite")
    amt = ng.nodes.new("ShaderNodeMath")
    amt.operation = "MULTIPLY"
    amt.inputs[1].default_value = L["haze"]
    ng.links.new(rl.outputs["Mist"], amt.inputs[0])
    try:
        mx = ng.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.inputs[7].default_value = (*L["haze_rgb"], 1.0)
        ng.links.new(amt.outputs[0], mx.inputs["Factor"])
        ng.links.new(rl.outputs["Image"], mx.inputs[6])
        img = mx.outputs[2]
    except Exception:
        mx = ng.nodes.new("CompositorNodeMixRGB")
        mx.inputs[2].default_value = (*L["haze_rgb"], 1.0)
        ng.links.new(amt.outputs[0], mx.inputs[0])
        ng.links.new(rl.outputs["Image"], mx.inputs[1])
        img = mx.outputs[0]
    sat = float(L.get("sat", 1.0))
    if abs(sat - 1.0) > 1e-3:
        hs = ng.nodes.new("CompositorNodeHueSat")
        ng.links.new(img, hs.inputs["Image"])
        try:
            hs.inputs["Saturation"].default_value = sat
        except (KeyError, TypeError):
            hs.color_saturation = sat
        img = hs.outputs[0]
    ng.links.new(img, out.inputs[0])
    if hasattr(sc, "compositing_node_group"):
        sc.compositing_node_group = ng
    else:
        sc.use_nodes = True
    sc.render.use_compositing = True


def preset(name, film=None, overrides=None):
    """The numbers of a look as this film uses it: the preset with the film's "look_overrides" laid over it."""
    if name not in config.LOOKS:
        raise SystemExit(f"look {name!r}: one of {', '.join(config.LOOKS)}")
    L = dict(config.LOOKS[name])
    L.update(overrides or (film or {}).get("look_overrides") or {})
    return L


def apply(name, film=None, project=None, preview=False, overrides=None):
    """Apply a look. `overrides` changes any of the preset's numbers ({"exposure": -0.6, "haze": 0.2}): the way to
    tune a film's look without editing the skill, kept in film.json as "look_overrides"."""
    L = preset(name, film, overrides)
    sc = bpy.context.scene
    r = sc.render
    film = film or {}
    if film.get("width"):
        r.resolution_x, r.resolution_y = int(film["width"]), int(film["height"])
    if film.get("fps"):
        r.fps, r.fps_base = int(round(float(film["fps"]))), 1.0
    if film.get("frames"):
        sc.frame_start, sc.frame_end = 1, int(film["frames"])
    r.resolution_percentage = 50 if preview else 100
    _engine(sc)
    r.filter_size = 1.5
    r.use_overwrite = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.film_transparent = False
    if project:
        r.filepath = os.path.join(os.path.abspath(project), "renders", "review" if preview else "final", "f_")
    ee = sc.eevee
    ee.taa_render_samples = 12 if preview else 48
    for attr, val in (("use_shadows", True), ("use_volumetric_shadows", False), ("use_raytracing", not preview)):
        try:
            setattr(ee, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        ee.ray_tracing_options.resolution_scale = "2"
    except Exception:
        pass
    r.use_motion_blur = not preview
    r.motion_blur_shutter = 0.3
    r.motion_blur_position = "START"
    sc.view_settings.view_transform = "AgX"
    used = _set_look(sc, L["look"])
    sc.view_settings.exposure = L["exposure"]
    sc.view_settings.gamma = 1.0
    sun = bpy.data.objects.get(SUN)
    if not (sun is not None and sun.get("keep")):
        _sun(sc, L)
    _world(sc, L)
    _haze(sc, L)
    sc["yh_look"] = name
    print(f"look: {name} ({L['family']} family): sun {L['sun_el']} deg up at bearing {L['sun_az']}, {used}, exposure "
          f"{L['exposure']:+.1f}, haze {L['haze']:.2f} over {L['mist'][0]}-{L['mist'][0] + L['mist'][1]} m, EEVEE "
          f"{ee.taa_render_samples} samples, {r.resolution_x}x{r.resolution_y} at {r.fps} fps"
          + (", preview (half size, no blur)" if preview else ""))
    return L


def luma_stats(path):
    """Brightness of a rendered frame the way the reference films were measured: Rec.709 luma of the 8-bit picture,
    as percentiles in % of white, plus its mean saturation. Needs numpy (Blender ships it)."""
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    try:
        img.colorspace_settings.name = "Non-Color"
        w, h = img.size
        a = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
    finally:
        bpy.data.images.remove(img)
    a = a.reshape(-1, 4)[:, :3]
    y = (0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]) * 100.0
    mx, mn = a.max(axis=1), a.min(axis=1)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    return dict(p05=float(np.percentile(y, 5)), p50=float(np.percentile(y, 50)), p95=float(np.percentile(y, 95)),
                sat=float(sat.mean()))

"""Render settings, the sky-blue void backdrop, studio lights and an EEVEE shadow-catching floor.

    look.render_settings(scene, preview=0.5)
    look.void_world(scene, era="2026")          # or "2024" gradient sky, or a hex colour
    look.studio_lights(scene, target=(0, 0, 1))
    look.void_floor(scene, z=0)                 # optional: shadows on an otherwise invisible floor
    look.floor_rig(scene)                       # after the lights and floors exist (templates.setup and build.py call
                                                # it): the floors' own light, so they read the void colour everywhere
    look.floor_follow_key(scene, key, frame, k_from)   # after recolouring the key (the danger grade): the floors
                                                       # read its shadows the same, not darker
"""
import math

import bpy
from mathutils import Vector

from . import config

LUMA = (0.2126, 0.7152, 0.0722)      # Rec.709 linear luminance: what the floor's RGB to BW read before 2026-11-24
FLOOR_TAG = "zd_void_floor"          # material property on every void floor (build.py finds them by it)
FLOOR_NODE = "zd_floor_weights"      # the floor's Vector Math DOT_PRODUCT: inputs[1] holds the channel weights
FLOOR_DIV = "zd_floor_div"           # the floor's Divide: inputs[1] = what the open floor reads (floor_rig measures it)
FLOOR_COLOUR = "zd_floor_colour"     # the floor's Mix (multiply): A = the void's colour, B = the light read / open read
FLOOR_SUN = "ZD_FloorSun"            # the sun that lights only the void floors (floor_rig)
FLOOR_ONLY = "ZD_FloorOnly"          # its light-linking receiver collection: the floors, INCLUDE
FLOOR_OUT = "ZD_FloorOut"            # the other lights' receiver collection: the floors, EXCLUDE
VOID_RAMP = "zd_void_ramp"           # the void world's camera-ray gradient (the floors copy it)
VOID_CAM = "zd_cam_bg"               # the void world's camera-ray Background


def hex_to_linear(h, alpha=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, alpha)


def render_settings(scene=None, preview=1.0, samples=None, motion_blur_steps=4):
    scene = scene or bpy.context.scene
    r = scene.render
    engines = {e.identifier for e in r.bl_rna.properties["engine"].enum_items}
    r.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    r.resolution_x, r.resolution_y = config.WIDTH, config.HEIGHT
    r.resolution_percentage = int(round(preview * 100))
    r.fps, r.fps_base = config.FPS, config.FPS_BASE
    r.use_motion_blur = config.RENDER["motion_blur"]
    r.motion_blur_shutter = config.RENDER["shutter"]
    if hasattr(r, "motion_blur_position"):
        r.motion_blur_position = "START"
    ee = scene.eevee
    if hasattr(ee, "motion_blur_steps"):
        ee.motion_blur_steps = motion_blur_steps
    if hasattr(ee, "taa_render_samples"):
        ee.taa_render_samples = samples or config.RENDER["samples"]
    vs = scene.view_settings
    vs.view_transform = config.RENDER["view_transform"]
    try:
        vs.look = config.RENDER["look"]
    except TypeError:
        vs.look = "None"
    vs.exposure = config.RENDER["exposure"]
    vs.gamma = config.RENDER["gamma"]
    r.film_transparent = False
    return scene


def void_world(scene=None, era="2026", light_color="#C8D4DC", light_strength=0.6):
    """Camera rays see the void; lighting sees a soft neutral environment, so the backdrop
    colour does not tint the subject. era "2024": screen-space vertical gradient (top of the
    picture saturated, bottom pale), "2026": nearly flat pale void; or a hex string for a flat
    colour."""
    scene = scene or bpy.context.scene
    w = scene.world or bpy.data.worlds.new("ZD_Void")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.name = VOID_CAM                          # floor_rig copies the void's colour (or gradient) onto the floors
    light_bg = nt.nodes.new("ShaderNodeBackground")
    light_bg.name = "zd_light_bg"                   # floor_follow_key counts its colour among the floor's lights
    light_bg.inputs["Color"].default_value = hex_to_linear(light_color)
    light_bg.inputs["Strength"].default_value = light_strength
    if era in ("2024", "2026"):
        v = config.LOOK[f"void_{era}"]
        # screen-space gradient (Window Y: 0 bottom, 1 top), as in the reference frames: the
        # void is saturated at the top of the picture and paler at the bottom whatever the
        # camera's angle (a direction-based sky only ever showed the horizon colour)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.name = VOID_RAMP
        nt.links.new(tc.outputs["Window"], sep.inputs[0])
        nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = 0.0, hex_to_linear(v["horizon"])
        e[1].position, e[1].color = 1.0, hex_to_linear(v["top"])
        nt.links.new(ramp.outputs["Color"], cam_bg.inputs["Color"])
    else:
        cam_bg.inputs["Color"].default_value = hex_to_linear(era)
    cam_bg.inputs["Strength"].default_value = 1.0
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(light_bg.outputs["Background"], mix.inputs[1])
    nt.links.new(cam_bg.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return w


def _area(name, loc, target, energy, size, color="#FFFFFF", scene=None, coll=None):
    scene = scene or bpy.context.scene
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.size = energy, size
    ld.color = hex_to_linear(color)[:3]
    ob = bpy.data.objects.new(name, ld)
    (coll or scene.collection).objects.link(ob)
    ob.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


def studio_lights(scene=None, target=(0, 0, 1), radius=4.0, key=None, tint="#FFF4EA"):
    """ESTIMATE of the soft studio rig in the void shots: big warm key 40 deg off axis and
    above, half-strength fill on the other side, rim from behind (soft, low-contrast shadows).
    key defaults to 110 W at 4 m (scaled with distance squared): with void_world's ambient this
    renders an 18 % grey card at sRGB ~118 (L* ~50), the reference's mid-key (calibrated with
    Cycles: 100 W -> 114, 200 W -> 139, 400 W -> 176; 600 W blew light surfaces to white)."""
    key = 110.0 * (radius / 4.0) ** 2 if key is None else key
    t = Vector(target)

    def at(az, el, r):
        a, e = math.radians(az), math.radians(el)
        return t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * r

    return [
        _area("ZD_Key", at(40, 35, radius), t, key, radius * 0.6, tint, scene),
        _area("ZD_Fill", at(-55, 15, radius), t, key * 0.45, radius * 0.8, "#EAF2FF", scene),
        _area("ZD_Rim", at(170, 40, radius), t, key * 0.7, radius * 0.4, "#FFFFFF", scene),
    ]


def void_floor(scene=None, z=0.0, size=60.0, backdrop="#84C0DB", lit_level=0.9, name="ZD_VoidFloor", xy=(0, 0)):
    """EEVEE stand-in for a shadow catcher: the floor shows the backdrop colour where lit and
    darkens it where shadowed (Shader to RGB of a white diffuse, read through channel weights, divided by what the
    open floor reads), centred on xy. Until floor_rig runs, that divisor is lit_level and every light reaches the floor;
    floor_rig (templates.setup and build.py call it) lights the floors with suns only, measures the open read and puts
    the void's own colour or gradient on them, so the floor is the void everywhere but in shadow. The weights are the
    luminance ones (LUMA) until a key light that reaches the floor is recoloured: floor_follow_key then keys weights
    that read the recoloured key as the old one (the danger grade).
    Cycles has no Shader to RGB, so a second output (target CYCLES) gives Cycles stills a diffuse floor in
    the backdrop colour: about right for framing checks, not for the final look (that is EEVEE)."""
    scene = scene or bpy.context.scene
    me = bpy.data.meshes.new(name)
    h = size / 2
    x0, y0 = xy
    me.from_pydata([(x0 - h, y0 - h, z), (x0 + h, y0 - h, z), (x0 + h, y0 + h, z), (x0 - h, y0 + h, z)], [], [(0, 1, 2, 3)])
    _floor_uvs(me)
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat[FLOOR_TAG] = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    bw = nt.nodes.new("ShaderNodeVectorMath")
    bw.operation = "DOT_PRODUCT"
    bw.name = FLOOR_NODE
    bw.inputs[1].default_value = LUMA
    div = nt.nodes.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.use_clamp = True
    div.name = FLOOR_DIV
    div.inputs[1].default_value = lit_level
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    mul.name = FLOOR_COLOUR
    mul.inputs["Factor"].default_value = 1.0
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(dif.outputs[0], s2r.inputs[0])
    nt.links.new(s2r.outputs["Color"], bw.inputs[0])
    nt.links.new(bw.outputs["Value"], div.inputs[0])
    # ShaderNodeMix repeats A/B/Result per data type; the colour sockets are A=6, B=7, Result=2
    mul.inputs[6].default_value = hex_to_linear(backdrop)
    nt.links.new(div.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    out.target = "EEVEE"
    out_c = nt.nodes.new("ShaderNodeOutputMaterial")
    out_c.target = "CYCLES"
    dif_c = nt.nodes.new("ShaderNodeBsdfDiffuse")
    dif_c.inputs["Color"].default_value = hex_to_linear(backdrop)
    nt.links.new(dif_c.outputs[0], out_c.inputs["Surface"])
    me.materials.append(mat)
    return ob


# ---------------------------------------------------------------- the floor under a recoloured key
def key_invariant_weights(k_from, k_to, others=None, luma=LUMA):
    """Channel weights v for the floor's read of the light it gets, so a key light recoloured from k_from to k_to (linear
    RGB, the same energy) reads as before: v . k_to = luma . k_from. The other lights (n: their colours summed, each
    unit-normalised; neutral when None) read as before too: v . n = luma . n. Of the weights that meet both, the one
    nearest luma (least squares); k_to == k_from gives luma itself. Pure math.
    Why (the wing-fuel film, 2026-11-24): the danger grade turns the key danger_red, whose luminance is a quarter of the
    white key's, so the floor read a quarter of the key's light as "lit": its far part, where the light falls off, sank
    under lit_level and drew a dark band across the void behind an eye-level subject (A04, EEVEE only)."""
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    w, kf, kt = list(luma), list(k_from)[:3], list(k_to)[:3]
    n = list(others)[:3] if others else [1.0, 1.0, 1.0]
    r1 = dot(w, kf) - dot(w, kt)                 # what the key's read must gain; the others' read keeps its value
    a11, a12, a22 = dot(kt, kt), dot(kt, n), dot(n, n)
    det = a11 * a22 - a12 * a12
    if a11 <= 0:
        return tuple(w)
    if det > 1e-9 * a11 * a22:
        l1, l2 = a22 * r1 / det, -a12 * r1 / det
    else:                                        # the new key colour is the others' colour: only the key's read
        l1, l2 = r1 / a11, 0.0
    return tuple(wi + l1 * ki + l2 * ni for wi, ki, ni in zip(w, kt, n))


def floor_weights_socket(mat):
    """The void floor's channel-weights socket. A floor made by look.void_floor before 2026-11-24 (Shader to RGB -> RGB
    to BW -> Divide) is upgraded in place: the RGB to BW becomes the weights node, at LUMA (it renders the same), and
    the material is tagged. None: not a void floor."""
    if not (mat and mat.use_nodes and mat.node_tree):
        return None
    nt = mat.node_tree
    node = nt.nodes.get(FLOOR_NODE)
    if node is not None:
        return node.inputs[1]
    for bw in [n for n in nt.nodes if n.type == "RGBTOBW"]:
        src = bw.inputs[0].links[0].from_node if bw.inputs[0].links else None
        to = [lk.to_node for lk in bw.outputs[0].links]
        if src is None or src.type != "SHADERTORGB" or not any(t.type == "MATH" and t.operation == "DIVIDE" for t in to):
            continue
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.name = FLOOR_NODE
        dot.inputs[1].default_value = LUMA
        dot.location = bw.location
        nt.links.new(bw.inputs[0].links[0].from_socket, dot.inputs[0])
        for lk in list(bw.outputs[0].links):
            nt.links.new(dot.outputs["Value"], lk.to_socket)
        nt.nodes.remove(bw)
        mat[FLOOR_TAG] = True
        return dot.inputs[1]
    return None


def floor_materials(scene=None):
    """Every void floor material on the scene's objects (old ones upgraded, see floor_weights_socket)."""
    scene = scene or bpy.context.scene
    found = {}
    for ob in scene.objects:
        if ob.type != "MESH":
            continue
        for slot in ob.material_slots:
            m = slot.material
            if m is not None and m.name not in found and floor_weights_socket(m) is not None:
                found[m.name] = m
    return list(found.values())


# ---------------------------------------------------------------- the floors' own light (2026-11-25)
# Why: the floor shows the void where its light read reaches the divisor. With the studio rig's area lights on it, that
# read falls off away from them: on an eye-level shot the floor under the horizon drew a band about 37 % darker than
# the void (25 Nov, floor_grade_render_test), and nowhere did the open floor reach the void colour (EEVEE's brightest
# read 0.86 against lit_level 0.9). EEVEE also draws big area lights on a floor up to 20 % darker than Cycles does, so
# no bake made outside EEVEE could stand in for them. Suns and the world it renders exactly as Cycles does (0.05 %):
# so the floors take light from suns and the world only (light linking, which EEVEE 5.2 follows), their open read is one
# number a Cycles CPU bake measures, and it divides the read: the floor is the void everywhere, but in shadow.
def floor_objects(scene=None):
    """Every mesh object on the scene that wears a void floor material (old floors upgraded, see floor_materials)."""
    scene = scene or bpy.context.scene
    names = {m.name for m in floor_materials(scene)}
    return [ob for ob in scene.objects if ob.type == "MESH"
            and any(s.material is not None and s.material.name in names for s in ob.material_slots)]


def _link_states(coll):
    """{object name: INCLUDE/EXCLUDE} of a light-linking collection (collection_objects runs in objects' order)."""
    return {o.name: it.light_linking.link_state for o, it in zip(coll.objects, coll.collection_objects)}


def _set_link_state(coll, ob, state):
    if ob.name not in coll.objects:
        coll.objects.link(ob)
    coll.collection_objects[list(coll.objects).index(ob)].light_linking.link_state = state


def reaches(light_ob, ob):
    """Does the light's light linking let it light `ob`? Blender's rule for receiver collections, which EEVEE follows
    too: no collection, every object; an object in it, by its own state; an object not in it, only when the collection
    has no INCLUDE entry. (Child collections in a receiver collection are not read: such an object counts as lit.)"""
    rc = light_ob.light_linking.receiver_collection
    if rc is None:
        return True
    st = _link_states(rc)
    if ob.name in st:
        return st[ob.name] == "INCLUDE"
    return "INCLUDE" not in st.values() or ob.name in rc.all_objects


def _floor_uvs(me):
    """A UV map spanning the mesh's XY extent (the floor bake needs one)."""
    if me.uv_layers:
        return
    uv = me.uv_layers.new(name="UVMap")
    xs = [v.co.x for v in me.vertices] or [0.0]
    ys = [v.co.y for v in me.vertices] or [0.0]
    x0, y0 = min(xs), min(ys)
    w, h = max(max(xs) - x0, 1e-6), max(max(ys) - y0, 1e-6)
    for li, lp in enumerate(me.loops):
        co = me.vertices[lp.vertex_index].co
        uv.data[li].uv = ((co.x - x0) / w, (co.y - y0) / h)


def _floor_parts(mat):
    """(diffuse, weights node, divide node, colour mix node, Cycles output) of a void floor material; a part it lacks is
    None (an old floor may have no colour mix)."""
    if floor_weights_socket(mat) is None:
        return None
    nt = mat.node_tree
    wn = nt.nodes.get(FLOOR_NODE)
    s2r = wn.inputs[0].links[0].from_node if wn.inputs[0].links else None
    dif = s2r.inputs[0].links[0].from_node if s2r is not None and s2r.inputs[0].links else None
    div = nt.nodes.get(FLOOR_DIV) or next((lk.to_node for lk in wn.outputs["Value"].links
                                           if lk.to_node.type == "MATH" and lk.to_node.operation == "DIVIDE"), None)
    mix = nt.nodes.get(FLOOR_COLOUR) or (next((lk.to_node for lk in div.outputs[0].links
                                               if lk.to_node.type in ("MIX", "MIX_RGB")), None) if div else None)
    out_c = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.target == "CYCLES"), None)
    return dif, wn, div, mix, out_c


def _mix_a(mix):
    """The colour socket the floor's multiply takes the void's colour on (ShaderNodeMix RGBA: A = 6; old MixRGB)."""
    return mix.inputs[6] if mix.type == "MIX" else mix.inputs["Color1"]


def _void_colour(scene):
    """The void world's camera-ray colour: ('ramp', ramp node) for a screen-space gradient, ('flat', rgba), or None
    when the world is not a void (the floors keep their own colour)."""
    w = scene.world
    if not (w and w.use_nodes and w.node_tree):
        return None
    nt = w.node_tree
    ramp = nt.nodes.get(VOID_RAMP)
    if ramp is None:                         # a void world made before the nodes had names: find the Window-Y ramp
        for n in nt.nodes:
            if n.type == "VALTORGB" and n.inputs["Fac"].links:
                src = n.inputs["Fac"].links[0].from_node
                if src.type == "SEPXYZ" and src.inputs[0].links and \
                        src.inputs[0].links[0].from_socket.name == "Window":
                    ramp = n
                    break
    if ramp is not None:
        return "ramp", ramp
    cam = nt.nodes.get(VOID_CAM)
    if cam is not None and not cam.inputs["Color"].links:
        return "flat", tuple(cam.inputs["Color"].default_value)
    return None


def _sync_floor_colour(scene, mat):
    """The floor wears the void's own colour: the same screen-space gradient as the void world, or its flat colour, so
    the floor's far edge and the horizon behind it don't show."""
    parts = _floor_parts(mat)
    vc = _void_colour(scene)
    if parts is None or parts[3] is None or vc is None:
        return False
    nt = mat.node_tree
    a = _mix_a(parts[3])
    for n in [n for n in nt.nodes if n.name.startswith("zd_floor_void_")]:
        nt.nodes.remove(n)
    if vc[0] == "flat":
        a.default_value = vc[1]
        return True
    src = vc[1]
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.name = "zd_floor_void_coord"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.name = "zd_floor_void_y"
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.name = "zd_floor_void_ramp"
    cr, sr = ramp.color_ramp, src.color_ramp
    cr.interpolation, cr.color_mode = sr.interpolation, sr.color_mode
    while len(cr.elements) < len(sr.elements):
        cr.elements.new(0.5)
    while len(cr.elements) > len(sr.elements):
        cr.elements.remove(cr.elements[-1])
    for e, s in zip(cr.elements, sr.elements):
        e.position, e.color = s.position, tuple(s.color)
    nt.links.new(tc.outputs["Window"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], a)
    return True


def _cycles_floor(mat, med, alb):
    """Cycles has no Shader to RGB. Its stills get a diffuse floor in the void's colour (the EEVEE floor's, gradient
    included), lit by the floor's own light like the EEVEE floor, plus the rest as emission: the open floor lands on
    the void and shadows still show, fainter (med / alb as deep). Fine for framing. `med`: the open read; `alb`: the
    albedo the read is for (the EEVEE floor's white diffuse)."""
    parts = _floor_parts(mat)
    if parts is None or parts[3] is None or parts[4] is None or med <= 1e-6:
        return False
    nt, out_c = mat.node_tree, parts[4]
    a = _mix_a(parts[3])
    src = a.links[0].from_socket if a.is_linked else None
    flat = tuple(a.default_value)
    kd, ke = min(1.0, alb / med), max(0.0, 1.0 - med / alb)
    for n in [n for n in nt.nodes if n.name.startswith("zd_floor_cyc_")]:
        nt.nodes.remove(n)
    dif = nt.nodes.new("ShaderNodeBsdfDiffuse"); dif.name = "zd_floor_cyc_dif"
    em = nt.nodes.new("ShaderNodeEmission"); em.name = "zd_floor_cyc_em"
    add = nt.nodes.new("ShaderNodeAddShader"); add.name = "zd_floor_cyc_add"
    for node, k, tag in ((dif, kd, "dif"), (em, ke, "em")):
        if src is not None:
            m = nt.nodes.new("ShaderNodeMix"); m.name = f"zd_floor_cyc_k_{tag}"
            m.data_type, m.blend_type = "RGBA", "MULTIPLY"
            m.inputs["Factor"].default_value = 1.0
            nt.links.new(src, m.inputs[6])
            m.inputs[7].default_value = (k, k, k, 1.0)
            nt.links.new(m.outputs[2], node.inputs["Color"])
        else:
            node.inputs["Color"].default_value = tuple(c * k for c in flat[:3]) + (1.0,)
    nt.links.new(dif.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out_c.inputs["Surface"])
    return True


def _bake_reads(scene, floors, lights, world=True, frame=None, res=16, samples=32):
    """Each floor's open light read, luma of the Shader-to-RGB value EEVEE gives the floor's white diffuse, measured
    by a Cycles CPU bake in a scene of their own: the floors, `lights`, and the void world (or none). No other object is
    there, so nothing shadows them. CPU only: builds run while films render, and the GPU is theirs.
    Returns {floor name: res x res array}; a floor that fails to bake is left out (it keeps its divisor)."""
    import numpy as np
    tmp = bpy.data.scenes.new("zd_floor_bake")
    black = None
    got = {}
    try:
        tmp.render.engine = "CYCLES"
        tmp.cycles.device = "CPU"
        tmp.cycles.samples = samples
        if hasattr(tmp.cycles, "use_denoising"):
            tmp.cycles.use_denoising = False
        tmp.render.bake.margin = 0
        if world:
            tmp.world = scene.world
        else:
            black = bpy.data.worlds.new("zd_floor_bake_black")
            black.use_nodes = True
            bg = next(n for n in black.node_tree.nodes if n.type == "BACKGROUND")
            bg.inputs["Color"].default_value = (0, 0, 0, 1)
            bg.inputs["Strength"].default_value = 0.0
            tmp.world = black
        for o in lights:
            if o.name not in tmp.collection.objects:
                tmp.collection.objects.link(o)
        tmp.frame_set(scene.frame_current if frame is None else frame)
        vl = tmp.view_layers[0]
        for f in floors:
            # one floor at a time: another floor in the same plane (a scene's own floor under the plan's) would stop
            # every ray leaving it, and the floor would bake black
            for o in [o for o in tmp.collection.objects if o.type != "LIGHT"]:
                tmp.collection.objects.unlink(o)
            tmp.collection.objects.link(f)
            mat = next((s.material for s in f.material_slots if s.material is not None and s.material.get(FLOOR_TAG)),
                       None)
            parts = _floor_parts(mat) if mat is not None else None
            if parts is None or parts[0] is None:
                continue
            dif, out_c, nt = parts[0], parts[4], mat.node_tree
            _floor_uvs(f.data)
            # an old floor has one output for every engine: Cycles would bake it black (no Shader to RGB there), so a
            # Cycles output of the bake's own stands in for the bake, and the shared output waits on EEVEE
            made = out_c is None
            shared = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.target == "ALL"] if made else []
            if made:
                out_c = nt.nodes.new("ShaderNodeOutputMaterial")
                out_c.target = "CYCLES"
                out_c.is_active_output = True
                for n in shared:
                    n.target = "EEVEE"
            keep = out_c.inputs["Surface"].links[0].from_socket if out_c.inputs["Surface"].links else None
            img = bpy.data.images.new("zd_floor_bake", res, res, float_buffer=True, alpha=False)
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            active = nt.nodes.active
            nt.nodes.active = tex
            nt.links.new(dif.outputs[0], out_c.inputs["Surface"])
            try:
                for o in tmp.objects:
                    o.select_set(False, view_layer=vl)
                f.select_set(True, view_layer=vl)
                vl.objects.active = f
                with bpy.context.temp_override(scene=tmp, view_layer=vl, active_object=f, object=f,
                                               selected_objects=[f], selected_editable_objects=[f]):
                    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT", "COLOR"}, margin=0,
                                        use_clear=True)
                px = np.array(img.pixels[:], dtype=np.float64).reshape(res, res, 4)[:, :, :3]
                got[f.name] = px @ np.array(LUMA)
            except RuntimeError as e:
                print(f"FLOOR bake of {f.name} failed ({e}): it keeps its divisor", flush=True)
            finally:
                if made:
                    nt.nodes.remove(out_c)
                    for n in shared:
                        n.target = "ALL"
                        n.is_active_output = True
                elif keep is not None:
                    nt.links.new(keep, out_c.inputs["Surface"])
                else:
                    for lk in list(out_c.inputs["Surface"].links):
                        nt.links.remove(lk)
                nt.nodes.remove(tex)
                nt.nodes.active = active
                bpy.data.images.remove(img)
    finally:
        bpy.data.scenes.remove(tmp)
        if black is not None:
            bpy.data.worlds.remove(black)
    return got


def _key_light(scene):
    k = scene.objects.get("ZD_Key")
    if k is not None and k.type == "LIGHT":
        return k
    cands = [o for o in scene.objects if o.type == "LIGHT" and o.name != FLOOR_SUN]
    return max(cands, key=lambda o: o.data.energy, default=None)


def _place_floor_sun(sun, key, floors):
    """The floor sun shines the way the key does (an area or spot key's -Z; a point key, toward the floors), at least
    10 degrees above the horizon, as soft as the key looks from where its beam meets the floor."""
    if key is not None and key.data.type != "POINT":
        d = (key.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    elif key is not None:
        c = sum((f.matrix_world.translation for f in floors), Vector()) / len(floors)
        d = (c - key.matrix_world.translation).normalized()
    else:                                    # the studio key's own place: 40 deg round, 35 deg up
        a, e = math.radians(40), math.radians(35)
        d = -Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    if d.z > -math.sin(math.radians(10)):
        flat = Vector((d.x, d.y, 0.0)).normalized() if d.xy.length > 1e-6 else Vector((0.0, 1.0, 0.0))
        d = (flat * math.cos(math.radians(10)) + Vector((0.0, 0.0, -math.sin(math.radians(10))))).normalized()
    sun.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    ang = math.radians(25.0)
    if key is not None and key.data.type in ("AREA", "SPOT", "POINT"):
        fz = sum(f.matrix_world.translation.z for f in floors) / len(floors)
        reach = max((key.matrix_world.translation.z - fz) / max(-d.z, 0.17), 0.1)
        half = (max(key.data.size, getattr(key.data, "size_y", 0.0) if key.data.shape in ("RECTANGLE", "ELLIPSE")
                    else 0.0) / 2 if key.data.type == "AREA" else key.data.shadow_soft_size)
        ang = 2 * math.atan(half / reach)
    sun.data.angle = min(max(ang, math.radians(3.0)), math.radians(45.0))


def floor_rig(scene=None, shadow=None, frame=None, verbose=True):
    """Light the void floors so they show the void everywhere but in shadow. Call it once the lights and floors are in
    the scene (templates.setup does when it makes a floor; build.py after setup, before the danger grade):
    1. every light that is not a sun stops lighting the floors (light linking: its receiver collection, ZD_FloorOut
       when it had none, gets the floors as EXCLUDE). The subjects keep all their light.
    2. the suns that still reach the floors give them their key shadow; with none, ZD_FloorSun does: it lights only the
       floors, shines the way the key does, as soft as the key looks, and is as strong as `shadow` asks: where it is
       blocked the floor keeps 1 - shadow of its light (config.LOOK["floor_shadow"], the studio key's share at the
       subject's feet, so shadows read as before).
    3. a Cycles CPU bake measures each floor's open read; it divides the read (x 0.985 for the bake's noise), so the
       open floor clamps to exactly the void and only shadows and contact darken it.
    4. the floors wear the void's own colour, its screen-space gradient included: no edge where the floor ends.
    Returns {floor name: open read}, or None with no floor. Running it again re-measures (the same result)."""
    import numpy as np
    scene = scene or bpy.context.scene
    floors = floor_objects(scene)
    if not floors:
        return None
    for vl in scene.view_layers:
        vl.update()                  # lights made a moment ago still have an identity matrix_world (the key's aim)
    shadow = config.LOOK["floor_shadow"] if shadow is None else shadow
    out = bpy.data.collections.get(FLOOR_OUT) or bpy.data.collections.new(FLOOR_OUT)
    for f in floors:
        _set_link_state(out, f, "EXCLUDE")
    for L in [o for o in scene.objects if o.type == "LIGHT" and o.data.type != "SUN"]:
        rc = L.light_linking.receiver_collection
        if rc is None:
            L.light_linking.receiver_collection = out
        elif rc != out:
            for f in floors:
                if f.name not in rc.objects:        # an include list leaves them out already; an exclude list gets them
                    _set_link_state(rc, f, "EXCLUDE")
    sun = scene.objects.get(FLOOR_SUN)
    own = [L for L in scene.objects if L.type == "LIGHT" and L.data.type == "SUN" and L != sun and not L.hide_render
           and L.data.energy > 0 and any(reaches(L, f) for f in floors)]
    if own:
        if sun is not None:                          # a sun of the scene's own gives the shadow: no second one
            bpy.data.objects.remove(sun, do_unlink=True)
        reads = _bake_reads(scene, floors, own, world=True, frame=frame)
        how = "the scene's own sun" + ("s " if len(own) > 1 else " ") + ", ".join(L.name for L in own)
    else:
        if sun is None:
            sun = bpy.data.objects.new(FLOOR_SUN, bpy.data.lights.new(FLOOR_SUN, "SUN"))
            scene.collection.objects.link(sun)
        sun.data.color = (1.0, 1.0, 1.0)
        if hasattr(sun.data, "use_shadow_jitter"):
            sun.data.use_shadow_jitter = True        # jagged shadows without it (EEVEE)
        only = bpy.data.collections.get(FLOOR_ONLY) or bpy.data.collections.new(FLOOR_ONLY)
        for f in floors:
            _set_link_state(only, f, "INCLUDE")
        sun.light_linking.receiver_collection = only
        _place_floor_sun(sun, _key_light(scene), floors)
        sun.data.energy = 1.0
        world_r = _bake_reads(scene, floors, [], world=True, frame=frame)
        unit_r = _bake_reads(scene, floors, [sun], world=False, frame=frame)
        w_med = float(np.median([np.median(v) for v in world_r.values()])) if world_r else 0.0
        u_med = float(np.median([np.median(v) for v in unit_r.values()])) if unit_r else 0.0
        if u_med <= 1e-6:
            print("FLOOR the floor sun does not reach the floors: they keep their divisor", flush=True)
            return None
        if w_med <= 1e-6:                            # no world light: the sun alone, and a full shadow is black
            sun.data.energy = 3.0
        else:
            sun.data.energy = shadow / max(1.0 - shadow, 1e-3) * w_med / u_med
        reads = {n: world_r[n] + sun.data.energy * unit_r[n] for n in world_r if n in unit_r}
        how = f"{FLOOR_SUN} ({sun.data.energy:.3f}, {math.degrees(sun.data.angle):.0f} deg soft, shadow {shadow:.2f})"
    result = {}
    for f in floors:
        if f.name not in reads:
            continue
        r = reads[f.name]
        med = float(np.median(r))
        mat = next(s.material for s in f.material_slots if s.material is not None and s.material.get(FLOOR_TAG))
        parts = _floor_parts(mat)
        if parts[2] is None or med <= 1e-6:
            print(f"FLOOR WARNING {f.name}: {'no Divide node' if parts[2] is None else 'its bake read black'}; it "
                  f"keeps its divisor", flush=True)
            continue
        parts[2].inputs[1].default_value = 0.985 * med
        mat["zd_floor_open_read"] = med
        spread = (float(np.percentile(r, 5)) / med, float(np.percentile(r, 95)) / med)
        mat["zd_floor_open_spread"] = spread
        _sync_floor_colour(scene, mat)
        if parts[0] is not None:
            _cycles_floor(mat, med, float(parts[0].inputs["Color"].default_value[1]))
        result[f.name] = med
        if spread[0] < 0.95 or spread[1] > 1.05:
            print(f"FLOOR WARNING {f.name}'s open light is uneven ({spread[0]:.2f}-{spread[1]:.2f} of its median): "
                  f"a non-sun light or an uneven world still reaches it; the floor may show a gradient", flush=True)
    if verbose:
        print(f"FLOOR {len(result)} void floor(s) lit by {how} and the world; open read "
              + ", ".join(f"{n} {v:.3f}" for n, v in result.items()), flush=True)
    return result


def floor_follow_key(scene, key, frame, k_from):
    """After the key light `key` was recoloured on `frame` (fx.tint_light), key the channel weights of every void
    floor it lights there (CONSTANT) so those floors read its new colour as k_from: shadows and lit floor stay as they
    were instead of sinking toward black. Call it on every recolouring, the first one included (build.py does it for
    the danger grade: on the first shot with the normal colour, which keys LUMA). The other lights that reach those
    floors (and the void world's lighting) set the second condition (key_invariant_weights). After floor_rig only suns
    reach the floors, so the studio key (an area light) recolours nothing there: returns None then, and when the scene
    has no floor; else the weights."""
    from .camera import own_fcurves
    floors = [f for f in floor_objects(scene) if reaches(key, f)]
    mats = {s.material.name: s.material for f in floors for s in f.material_slots
            if s.material is not None and floor_weights_socket(s.material) is not None}
    socks = [floor_weights_socket(m) for m in mats.values()]
    if not socks:
        return None
    others = [tuple(ob.data.color) for ob in scene.objects
              if ob.type == "LIGHT" and ob != key and getattr(ob.data, "energy", 1.0) > 0 and not ob.hide_render
              and any(reaches(ob, f) for f in floors)]
    w = scene.world
    bg = w.node_tree.nodes.get("zd_light_bg") if w and w.use_nodes and w.node_tree else None
    if bg is not None:
        others.append(tuple(bg.inputs["Color"].default_value)[:3])
    n = [0.0, 0.0, 0.0]
    for c in others:
        m = math.sqrt(sum(x * x for x in c)) or 1.0
        n = [a + x / m for a, x in zip(n, c)]
    v = key_invariant_weights(k_from, tuple(key.data.color), n if others else None)
    for s in socks:
        s.default_value = v
        s.keyframe_insert("default_value", frame=frame)
        path = s.path_from_id("default_value")
        for fc in own_fcurves(s.id_data):
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    if round(kp.co.x) == round(frame):
                        kp.interpolation = "CONSTANT"
    return v

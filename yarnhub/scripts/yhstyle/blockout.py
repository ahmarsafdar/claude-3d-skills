"""Stand-ins: simple shapes with the same names and points the real models will carry (yarnhub skill; needs bpy).

The cut, the cameras, the cards and the sound are planned and approved on these, the way a studio blocks a scene
before it animates it. Then each stand-in's meshes are swapped for the real model under the same empties, and
nothing else has to change (references/blender-route.md, "Subjects and points").

    reset(film)                         an empty scene at the film's size, frame rate and length
    ground(size, rgb)                   a ground plane
    tank(name, at, heading, ...)        hull, tracks, turret, gun, a commander in the hatch, and its points
    vehicle(name, at, heading, size)    a plain hull for a ship, a truck, a gun pit (draught=, crew=True for a figure
                                        on the bridge, upper= for where the raised block stands)
    part(subject, name, kind, dims, at) one more shape on a subject: a funnel, a mast, a barbette, half a hull
    person(name, at, heading)           a standing figure with head and eye points
    interior(name, at, heading)         a fighting compartment as a film set, for the shots inside ("<vehicle>_in")
    block(name, at, size, rgb)          a building or wall
    landmark(name, at, size)            a block that shots can name (a cathedral, a bridge)
    point(subject, pname, local, on)    one more named point on a subject
    aircraft(name, at, heading, ...)    fuselage, wing, tail, and a pilot behind a windscreen, at a height
    gun(subject, at, length, name)      a gun on any subject: a ship's turret (barrels=2 for a twin), an aircraft's
                                        cannon, a field gun
    aim(name, t, target)                turn that gun onto a target at time t (and key it)
    sea(size)                           a sea surface in place of the ground
    drive(name, keys)                   [(t, x, y, heading)]: the subject's path. A tank starts and stops with its
                                        weight; a ship (anything with a draught) is already under way and stays so
                                        (rolling=). "cut" between two keys is a jump in time on a cut of the film
    fly(name, keys)                     [(t, x, y, z, heading, bank)]: a path through the air at speed from its first
                                        key to its last, pitched along its climb
    traverse(name, keys)                [(t, degrees)]: the turret against the hull (0 = straight ahead, + to its left)
    elevate(name, keys)                 [(t, degrees)]: the gun up (+) or down

tank() and vehicle() take mass= in tonnes: with it, the kick of a gun fired or a round taken follows the weight
(a battleship does not rock when it fires; a tank does).

Every subject is an empty SUBJ_<name> on the ground under its centre, facing along its local -Y, with "size"
(length, width, height). Its parts: <name>_body (rocks on the suspension), <name>_turret (turns), <name>_gun
(elevates), <name>_barrel (recoils). Points are empties PT_<name>.<point>, facing along their local -Y.
A heading is a compass bearing: 0 faces +Y, 90 faces +X.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import bl

OLIVE, DARK_YELLOW, STEEL, SKIN, CLOTH = (0.20, 0.23, 0.13), (0.42, 0.36, 0.22), (0.16, 0.17, 0.18), (0.55, 0.40, 0.32), (0.14, 0.15, 0.13)


def reset(film, clear=True):
    sc = bpy.context.scene
    if clear:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    r = sc.render
    r.resolution_x, r.resolution_y = int(film.get("width", 1920)), int(film.get("height", 1080))
    r.resolution_percentage = 100
    r.fps, r.fps_base = int(film.get("fps", 25)), 1.0
    sc.frame_start = 1
    sc.frame_end = max(2, int(film.get("frames") or 250))
    return sc


def _mesh(name, kind, dims, rgb, parent, loc=(0, 0, 0), rot=(0, 0, 0), collection=None, rough=0.75):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    if kind == "box":
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector(dims), verts=bm.verts)
        # eased edges: a round profile (the operator's own default, 0, cuts a square notch) and never more than 4 cm
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(min(dims) * 0.06, 0.04), segments=2, profile=0.5,
                        affect="EDGES")
    elif kind == "cyl":                              # dims: (radius, length), along local Y
        bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=dims[0], radius2=dims[0], depth=dims[1])
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "X"), verts=bm.verts)
    elif kind == "disc":                             # dims: (radius, height), along local Z
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=dims[0], radius2=dims[0] * 0.92, depth=dims[1])
    elif kind == "ball":
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=dims[0])
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = kind == "box" or len(p.vertices) <= 4
    if kind == "box":                                # the eased edges shade round, the faces stay flat
        try:
            me.set_sharp_from_angle(angle=math.radians(35.0))
        except AttributeError:                       # before Blender 4.1
            me.use_auto_smooth, me.auto_smooth_angle = True, math.radians(35.0)
    o = bpy.data.objects.new(name, me)
    bl.link(o, collection)
    o.parent = parent
    o.location, o.rotation_euler = loc, rot
    me.materials.append(bl.material("YH_" + "_".join(f"{int(c * 255):02x}" for c in rgb), rgb, rough))
    return o


def _root(name, at, heading, size, collection, mass=None):
    root = bl.empty("SUBJ_" + name, collection, size=1.0, kind="ARROWS")
    root.location = (at[0], at[1], at[2] if len(at) > 2 else 0.0)
    root.rotation_euler = (0.0, 0.0, bl.heading_to_rot(heading))
    root["size"] = [float(s) for s in size]
    if mass:
        root["mass"] = float(mass)                       # tonnes: what a shot fired or a round taken has to move
    return root


def point(subject, pname, local, on=None, yaw=0.0):
    """A named point PT_<subject>.<pname> at `local` (x to the subject's left, y back, z up) on a part of the
    subject (default its root); yaw turns the way it faces (0 = the way the part faces)."""
    parent = bpy.data.objects[on] if on else bpy.data.objects["SUBJ_" + subject]
    p = bl.empty(f"PT_{subject}.{pname}", parent.users_collection[0] if parent.users_collection else None, size=0.15,
                 kind="SPHERE")
    p.parent = parent
    p.location = local
    p.rotation_euler = (0.0, 0.0, math.radians(yaw))
    return p


def tank(name, at, heading, length=6.9, width=3.3, height=2.9, gun=4.6, rgb=OLIVE, crew=True, mass=None):
    """A stand-in tank: `length` is the hull's, `gun` how far the barrel reaches past the turret front. Points:
    muzzle (on the barrel: it recoils), bore (the muzzle at rest, on the cradle), commander (his head, in the
    hatch), sight (where the gunsight looks out), front, side_l, side_r and rear (where a round can strike).
    The crew inside are filmed on a set: interior("<name>_in", ...)."""
    c = bl.coll("Subjects")
    L, W, H = length, width, height
    root = _root(name, at, heading, (L, W, H), c, mass)
    body = bl.empty(name + "_body", c, 0.4)
    body.parent = root
    hull_h, track_h = H * 0.36, H * 0.34
    for sx, tag in ((1, "L"), (-1, "R")):
        _mesh(f"{name}_track_{tag}", "box", (W * 0.17, L * 0.98, track_h), STEEL, root, (sx * W * 0.415, 0, track_h / 2), collection=c)
    _mesh(name + "_hull", "box", (W * 0.66, L, hull_h), rgb, body, (0, 0, track_h * 0.55 + hull_h / 2), collection=c)
    deck = track_h * 0.55 + hull_h
    turret = bl.empty(name + "_turret", c, 0.4)
    turret.parent = body
    turret.location = (0, -L * 0.04, deck)
    tr = W * 0.36
    th = H - deck - 0.12
    _mesh(name + "_turret_mesh", "disc", (tr, th), rgb, turret, (0, 0, th / 2), collection=c)
    gunp = bl.empty(name + "_gun", c, 0.3)
    gunp.parent = turret
    gunp.location = (0, -tr * 0.9, th * 0.5)
    # Stand-in parts touch: the cinematic skill's glitch hunt measures gaps from the vertices, so two boxes that
    # merely pass through each other read as floating. The gun runs back to the mantlet's rear face, and the
    # mantlet reaches the roof line (2 mm under it). Where the mantlet passes through the turret's wall the depth
    # probe can name one sample on the line where they cross as a RISK from a long lens: it leaves with the stand-in.
    mb = 0.225
    barrel = _mesh(name + "_barrel", "cyl", (0.085 * W / 3.3 + 0.03, gun + mb), STEEL, gunp, (0, (mb - gun) / 2, 0),
                   collection=c)
    _mesh(name + "_mantlet", "box", (tr * 0.9, 0.35, th * 0.88 - 0.002), rgb, gunp, (0, 0.05, th * 0.06 - 0.001),
          collection=c)
    point(name, "muzzle", (0, -(gun + mb) / 2, 0), on=barrel.name)
    point(name, "bore", (0, -gun, 0), on=gunp.name)          # the muzzle at rest: what a locked camera aims at
    # where the gunner's sight looks out: on the roof's front edge, so a long lens there clears the barrel
    point(name, "sight", (-0.45, -tr * 0.80, th + 0.12), on=turret.name)
    point(name, "front", (0, -L / 2, track_h * 0.55 + hull_h * 0.55))
    point(name, "rear", (0, L / 2, track_h * 0.55 + hull_h * 0.55), yaw=180)
    point(name, "side_l", (W * 0.5, 0, track_h * 0.55 + hull_h * 0.5), yaw=90)
    point(name, "side_r", (-W * 0.5, 0, track_h * 0.55 + hull_h * 0.5), yaw=-90)
    if crew:
        hx, hy = 0.42, tr * 0.25
        tz = th - 0.002 + 0.275                              # head and shoulders out of the hatch, resting on the roof
        hz = tz + 0.275 + 0.115 - 0.002
        _mesh(name + "_cmdr_torso", "box", (0.50, 0.30, 0.55), CLOTH, turret, (hx, hy, tz), collection=c)
        _mesh(name + "_cmdr_head", "ball", (0.115,), SKIN, turret, (hx, hy, hz), collection=c, rough=0.5)
        point(name, "commander", (hx, hy, hz), on=turret.name)
    else:
        point(name, "commander", (0.42, tr * 0.25, th + 0.3), on=turret.name)
    return root


def vehicle(name, at, heading, size=(10.0, 3.0, 3.0), rgb=STEEL, top=0.45, mass=None, crew=False, draught=0.0,
            upper=(0.30, 0.08)):
    """A plain hull with a raised block: a ship, a truck, a gun pit. size is (length, width, height); `at` may
    carry a height, (x, y, z). The height is the raised block's roof above the ground or the waterline: on a ship
    that is the bridge, where the person in command stands, and masts and funnels above it are part()s. `top` is
    the share of that height the block takes (the rest is hull: the deck is at height x (1 - top)). `upper` is
    the block's (length as a share of the hull's, how far forward of the middle its centre sits, the same way):
    move it where the real superstructure stands so the turrets fit. draught is how many metres of hull lie under
    the line: a ship's real draught (about 10 m for a battleship), so the sea cuts her side cleanly; a subject
    with a draught is afloat, and drive() keeps her under way from the first key to the last. Points: front,
    rear, side_l, side_r, top, and bridge (a head's height above the roof, half a metre behind its front edge:
    crew=True stands a figure there). commander is that same place and sight is just ahead of the edge, so hatch,
    ots and pov shots work on it and look out over the bow. Give it its guns with gun()."""
    c = bl.coll("Subjects")
    L, W, H = size
    root = _root(name, at, heading, size, c, mass)
    if draught > 0:
        root["afloat"] = True
    body = bl.empty(name + "_body", c, 0.4)
    body.parent = root
    # the hull runs a little under the ground (or its draught under the sea) and the block a little into the hull:
    # no face lies in the plane of another, which flickers in a render
    low, hh, sink = max(float(draught), 0.06), H * (1 - top), max(0.05, 0.02 * H)
    _mesh(name + "_hull", "box", (W, L, hh + low), rgb, body, (0, 0, (hh - low) / 2), collection=c)
    ul, uf = float(upper[0]) * L, float(upper[1]) * L
    _mesh(name + "_upper", "box", (W * 0.5, ul, H * top + sink), rgb, body, (0, -uf, H - (H * top + sink) / 2),
          collection=c)
    zs = min(H * 0.4, hh * 0.75)                              # on the hull's own faces, however low its deck is
    point(name, "front", (0, -L / 2, zs))
    point(name, "rear", (0, L / 2, zs), yaw=180)
    point(name, "side_l", (W / 2, 0, zs), yaw=90)
    point(name, "side_r", (-W / 2, 0, zs), yaw=-90)
    point(name, "top", (0, 0, H))
    by = -uf - ul / 2 + min(0.5, 0.03 * L)                    # on the raised block's roof, just behind its front edge
    if crew:
        _mesh(name + "_cmdr_torso", "box", (0.50, 0.30, 1.45), CLOTH, body, (0, by, H + 0.725 - 0.002), collection=c)
        _mesh(name + "_cmdr_head", "ball", (0.115,), SKIN, body, (0, by, H + 1.45 + 0.115 - 0.004), collection=c,
              rough=0.5)
    # bridge, and under the names the shot templates ask for: a hatch or ots shot finds the person in command
    # there, a pov looks out from just ahead of him
    for pn in ("bridge", "commander"):
        point(name, pn, (0, by, H + 1.56))
    point(name, "sight", (0, by - 0.7, H + 1.56))
    return root


def aircraft(name, at, heading, length=11.4, span=11.3, height=4.5, rgb=STEEL, mass=None):
    """A stand-in aircraft: fuselage, wing, tailplane, fin, and a pilot's head and shoulders behind a windscreen,
    so a bank and a climb read on screen and a shot from his seat sees out. `at` is (x, y, z). Points: front (the
    nose), rear, side_l and side_r (the fuselage sides), wing_l, wing_r, top, pilot (his head), commander (the
    same place: what hatch and ots shots look for) and sight (just ahead of his face: where a pov looks out from).
    Give it its guns with gun(), and its path with fly()."""
    c = bl.coll("Subjects")
    L, S, H = length, span, height
    root = _root(name, at, heading, (L, S, H), c, mass)
    root["air"] = True                                        # it banks and pitches: cameras on it go with the airframe
    body = bl.empty(name + "_body", c, 0.4)
    body.parent = root
    fw, fh = S * 0.115, H * 0.36                              # the fuselage's width and depth
    zc = H * 0.42                                             # its centre line above the subject's origin
    _mesh(name + "_fuselage", "box", (fw, L, fh), rgb, body, (0, 0, zc), collection=c)
    _mesh(name + "_wing", "box", (S, L * 0.20, fh * 0.16), rgb, body, (0, L * 0.02, zc - fh * 0.2), collection=c)
    _mesh(name + "_tailplane", "box", (S * 0.36, L * 0.10, fh * 0.12), rgb, body, (0, L * 0.43, zc + fh * 0.25), collection=c)
    _mesh(name + "_fin", "box", (fw * 0.14, L * 0.16, H - zc - fh / 2 + 0.01), rgb, body,
          (0, L * 0.41, (H + zc + fh / 2 - 0.01) / 2), collection=c)
    # The cockpit is open in the stand-in: a windscreen, the pilot's head and shoulders, a low spine behind him. A
    # solid canopy would wall in every shot taken from his seat; the real model's is glass.
    top, py = zc + fh / 2, -L * 0.17
    _mesh(name + "_windscreen", "box", (fw * 0.55, 0.45, 0.36), (0.10, 0.13, 0.15), body, (0, py - 0.75, top + 0.18 - 0.002),
          collection=c, rough=0.2)
    _mesh(name + "_spine", "box", (fw * 0.5, L * 0.12, 0.26), rgb, body, (0, py + 0.55 + L * 0.06, top + 0.13 - 0.002),
          collection=c)
    _mesh(name + "_pilot_torso", "box", (0.46, 0.28, 0.50), CLOTH, body, (0, py, top + 0.25 - 0.02), collection=c)
    _mesh(name + "_pilot_head", "ball", (0.115,), SKIN, body, (0, py, top + 0.585), collection=c, rough=0.5)
    eye = (0, py, top + 0.585)
    point(name, "front", (0, -L / 2, zc))
    point(name, "rear", (0, L / 2, zc), yaw=180)
    point(name, "side_l", (fw / 2, 0, zc), yaw=90)
    point(name, "side_r", (-fw / 2, 0, zc), yaw=-90)
    point(name, "wing_l", (S / 2, L * 0.02, zc - fh * 0.2), yaw=90)
    point(name, "wing_r", (-S / 2, L * 0.02, zc - fh * 0.2), yaw=-90)
    point(name, "top", (0, 0, H))
    for pn in ("pilot", "commander"):
        point(name, pn, eye)
    point(name, "sight", (0, py - 0.42, top + 0.585))         # his gunsight: ahead of his face, over the windscreen
    return root


def gun(subject, at, length, name="", yaw=0.0, thick=None, house=None, rgb=STEEL, barrels=1, gap=None):
    """A gun on any subject: a ship's turret, an aircraft's cannon, a field gun's barrel. `at` is where it pivots,
    in the subject's own frame (x to its left, y back, z up); `length` is the barrel's; `yaw` the way it points at
    rest (0 = the way the subject faces, + toward its left); `house` (width, length, height) a turret house round
    the pivot; `barrels` how many lie side by side (a twin or a triple turret: they recoil as one, and the
    muzzle point is the middle of the row), `gap` metres between them (default five barrel thicknesses).
    The first gun (name "") gives exactly what a gun beat looks for: <subject>_turret (turns), _gun
    (elevates), _barrel (recoils), PT_<subject>.muzzle and .bore. Further guns take a name: gun("hood", ...,
    name="2") gives hood_turret2 ... PT_hood.muzzle2, and their events say "muzzle": "hood.muzzle2", "barrel":
    "hood_barrel2". traverse() and elevate() turn them."""
    c = bl.coll("Subjects")
    parent = bpy.data.objects.get(subject + "_body") or bpy.data.objects["SUBJ_" + subject]
    thick = thick or max(0.04, length * 0.022)
    tu = bl.empty(f"{subject}_turret{name}", c, 0.4)
    tu.parent = parent
    tu.location = at
    tu.rotation_euler = (0.0, 0.0, math.radians(yaw))
    g = bl.empty(f"{subject}_gun{name}", c, 0.3)
    g.parent = tu
    if house:
        hw, hl, hh = house
        _mesh(f"{subject}_house{name}", "box", (hw, hl, hh), rgb, tu, (0, 0, 0), collection=c)
        g.location = (0, -hl * 0.45, 0)
    back = thick * 2.0                                       # the barrel starts inside the house or the hull
    n = max(1, int(barrels))
    gap = float(gap) if gap is not None else thick * 5.0
    x0 = -(n - 1) * gap / 2
    barrel = _mesh(f"{subject}_barrel{name}", "cyl", (thick, length + back), rgb, g, (x0, (back - length) / 2, 0),
                   collection=c)
    for i in range(1, n):                                    # the others ride on the first, so they recoil with it
        _mesh(f"{subject}_barrel{name}_{i + 1}", "cyl", (thick, length + back), rgb, barrel, (i * gap, 0, 0),
              collection=c)
    point(subject, "muzzle" + name, (-x0, -(length + back) / 2, 0), on=barrel.name)
    point(subject, "bore" + name, (0, -length, 0), on=g.name)
    return tu


def part(subject, name, kind, dims, at, rgb=None, on=None, rot=(0.0, 0.0, 0.0)):
    """One more shape on a subject: a funnel, a mast, a barbette, a boat deck, the after half of a hull that will
    break away. kind is "box" (dims: width, length, height), "disc" (radius, height: an upright drum, a funnel, a
    mast), "cyl" (radius, length: lying along the subject's length; rot=(90, 0, 0) stands it up) or "ball"
    (radius,). `at` is its centre in the subject's own frame (x to its left, y back, z up). `on` names the part
    it rides on: default <subject>_body, so it rocks with the hull; "hood_turret2" turns with that turret. rot is
    degrees about x, y and z. The object is <subject>_<name>: key it like any other (a hull half that sinks).
    Let it stand a little into what it stands on: two faces in one plane flicker in a render."""
    c = bl.coll("Subjects")
    parent = bpy.data.objects.get(on) if on else (bpy.data.objects.get(subject + "_body")
                                                  or bpy.data.objects["SUBJ_" + subject])
    if parent is None:
        raise ValueError(f"part {subject}_{name}: no object {on!r} to put it on")
    if kind not in ("box", "disc", "cyl", "ball"):
        raise ValueError(f"part {subject}_{name}: kind {kind!r} is not box, disc, cyl or ball")
    if rgb is None:                                          # the subject's own paint
        rgb = STEEL
        for tag in ("_hull", "_fuselage", "_mass"):
            o = bpy.data.objects.get(subject + tag)
            if o is not None and o.data.materials:
                rgb = tuple(o.data.materials[0].diffuse_color[:3])
                break
    return _mesh(f"{subject}_{name}", kind, tuple(dims), tuple(rgb), parent, tuple(at),
                 tuple(math.radians(a) for a in rot), collection=c)


def person(name, at, heading, height=1.76, rgb=CLOTH):
    """A standing stand-in. Points: head, eyes, hands."""
    c = bl.coll("Subjects")
    root = _root(name, at, heading, (0.35, 0.55, height), c)
    body = bl.empty(name + "_body", c, 0.2)
    body.parent = root
    lh, r = height * 0.48, 0.11
    tt = height - lh - 2 * r + 0.004                         # the torso runs from the legs to just under the head
    _mesh(name + "_legs", "box", (0.34, 0.24, lh), rgb, body, (0, 0, lh / 2), collection=c)
    _mesh(name + "_torso", "box", (0.46, 0.26, tt), rgb, body, (0, 0, lh - 0.002 + tt / 2), collection=c)
    _mesh(name + "_head", "ball", (r,), SKIN, body, (0, 0, height - r), collection=c, rough=0.5)
    point(name, "head", (0, 0, height - r))
    point(name, "eyes", (0, -0.10, height - r + 0.02))
    point(name, "hands", (0, -0.28, height * 0.62))
    return root


def interior(name, at, heading=180.0, gunner_side=1, rgb=(0.50, 0.52, 0.47)):
    """A stand-in fighting compartment, built the way a film set is: floor, rear and side walls and roof, the front
    wall left out and a black hood in its place, so a lens in front of the crew sees them against their own dark
    turret and no daylight gets in. Name it "<vehicle>_in": the shakes of that vehicle's shots and hits then reach
    the shots filmed here. Put it well away from the battlefield. gunner_side: +1 the set's left, -1 its right.
    Points: gunner (his eyes), commander, loader, lever (the firing control), breech.
    It carries its own two lights (a warm lamp, a cool slit across the gunner's eyes): ESTIMATES to tune by eye."""
    c = bl.coll("Subjects")
    W, D, H = 2.0, 2.2, 1.7
    root = _root(name, at, heading, (D, W, H), c)
    body = bl.empty(name + "_body", c, 0.3)
    body.parent = root
    dark = (0.015, 0.015, 0.015)
    _mesh(name + "_floor", "box", (W, D, 0.06), STEEL, body, (0, 0, -0.03), collection=c)
    _mesh(name + "_rear", "box", (W, 0.06, H), rgb, body, (0, D / 2, H / 2), collection=c)
    _mesh(name + "_roof", "box", (W, D, 0.06), rgb, body, (0, 0, H + 0.03), collection=c)
    for sx, tag in ((1, "L"), (-1, "R")):
        _mesh(f"{name}_wall_{tag}", "box", (0.06, D, H), rgb, body, (sx * W / 2, 0, H / 2), collection=c)
    hood = 3.4                                                 # room for the lens in front of the crew
    HW = W + 2.6                                               # the hood is wider than the set: lenses sit off-axis
    for nm, dims, loc in (("hood_floor", (HW, hood, 0.05), (0, -D / 2 - hood / 2, -0.03)),
                          ("hood_roof", (HW, hood, 0.05), (0, -D / 2 - hood / 2, H + 0.03)),
                          ("hood_L", (0.05, hood, H + 0.1), (HW / 2, -D / 2 - hood / 2, H / 2)),
                          ("hood_R", (0.05, hood, H + 0.1), (-HW / 2, -D / 2 - hood / 2, H / 2)),
                          ("hood_wing_L", ((HW - W) / 2, 0.05, H + 0.1), (W / 2 + (HW - W) / 4, -D / 2, H / 2)),
                          ("hood_wing_R", ((HW - W) / 2, 0.05, H + 0.1), (-W / 2 - (HW - W) / 4, -D / 2, H / 2)),
                          ("hood_end", (HW, 0.05, H + 0.1), (0, -D / 2 - hood, H / 2))):
        _mesh(f"{name}_{nm}", "box", dims, dark, body, loc, collection=c, rough=1.0)
    _mesh(name + "_breech", "box", (0.34, 1.0, 0.34), STEEL, body, (0, -0.35, 1.0), collection=c, rough=0.45)
    g = gunner_side
    seats = dict(gunner=(g * 0.56, -0.45, 1.14), commander=(g * 0.50, 0.42, 1.42), loader=(-g * 0.60, 0.05, 1.28))
    for who, (x, y, z) in seats.items():
        _mesh(f"{name}_{who}_torso", "box", (0.48, 0.28, 0.56), CLOTH, body, (x, y + 0.02, z - 0.388), collection=c)
        _mesh(f"{name}_{who}_head", "ball", (0.11,), SKIN, body, (x, y, z), collection=c, rough=0.5)
        _mesh(f"{name}_{who}_helmet", "ball", (0.125,), (0.10, 0.11, 0.09), body, (x, y + 0.03, z + 0.035), collection=c)
        point(name, who, (x, y - 0.10, z + 0.01), on=body.name)
    hx, hy, hz = g * 0.56, -0.86, 0.84
    lever = _mesh(name + "_lever", "cyl", (0.022, 0.24), STEEL, body, (hx, hy, hz), rot=(math.radians(60), 0, 0),
                  collection=c, rough=0.4)
    # a fist closed over the lever's end (the parts touch)
    _mesh(name + "_hand", "box", (0.09, 0.08, 0.11), SKIN, lever, (0, 0.158, 0), collection=c, rough=0.5)
    point(name, "lever", (hx, hy + 0.07, hz + 0.12), on=body.name)
    point(name, "breech", (0, -0.35, 1.0), on=body.name)
    for nm, kind, w, col, loc, size in (("lamp", "POINT", 1.2, (1.0, 0.78, 0.52), (-g * 0.3, 0.55, H - 0.2), 0.08),
                                        ("slit", "AREA", 2.2, (0.86, 0.93, 1.0), (g * 0.56, -1.05, 1.32), 0.30)):
        ld = bpy.data.lights.new(f"{name}_{nm}", kind)
        ld.energy, ld.color = w, col
        if kind == "AREA":
            ld.shape, ld.size, ld.size_y = "RECTANGLE", size, 0.03
        else:
            ld.shadow_soft_size = size
        lo = bpy.data.objects.new(f"{name}_{nm}", ld)
        bl.link(lo, c)
        lo.parent = body
        lo.location = loc
        if kind == "AREA":                                     # aimed at the gunner's eyes
            aim = Vector(seats["gunner"]) - Vector(loc)
            lo.rotation_mode = "QUATERNION"
            lo.rotation_quaternion = aim.to_track_quat("-Z", "Y")
    return root


def block(name, at, size, rgb=(0.36, 0.34, 0.31), heading=0.0):
    """A building, wall or rubble pile: size (x, y, z) in metres, standing on the ground at `at`."""
    c = bl.coll("Set")
    o = _mesh(name, "box", size, rgb, None, (at[0], at[1], (at[2] if len(at) > 2 else 0.0) + size[2] / 2), collection=c, rough=0.9)
    o.rotation_euler = (0.0, 0.0, math.radians(-heading))
    return o


def landmark(name, at, size, rgb=(0.36, 0.34, 0.31), heading=0.0):
    """A block that is also a subject (a cathedral, a bridge, a hill): something a wide shot or a connect can
    name. size (x, y, z). Points: top."""
    c = bl.coll("Subjects")
    root = _root(name, at, heading, (size[1], size[0], size[2]), c)
    _mesh(name + "_mass", "box", size, rgb, root, (0, 0, size[2] / 2), collection=c, rough=0.9)
    point(name, "top", (0, 0, size[2]))
    return root


def ground(size=800.0, rgb=(0.20, 0.19, 0.16), z=0.0, rough=0.95, name="Ground"):
    c = bl.coll("Set")
    me = bpy.data.meshes.new(name)
    s = size / 2
    me.from_pydata([(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me)
    bl.link(o, c)
    me.materials.append(bl.material("YH_" + name.lower(), rgb, rough))
    return o


def sea(size=60000.0, rgb=(0.035, 0.065, 0.085)):
    """A flat sea in place of the ground: a stand-in for the water the finished film gets. Ships sit on it at z 0,
    each with its draught under it (vehicle(..., draught=10))."""
    return ground(size, rgb, rough=0.22, name="Sea")


def _key(o, path, t, value, index=-1):
    cur = getattr(o, path)
    if index >= 0:
        cur[index] = value
    else:
        setattr(o, path, value)
    o.keyframe_insert(path, index=index, frame=bl.frame(t))


def _stretches(keys, what):
    """A key list split at its "cut" marks: one list of keys for each unbroken stretch of time."""
    out = [[]]
    for k in keys:
        if isinstance(k, str):
            if k != "cut":
                raise ValueError(f"{what}: {k!r} between keys; the only mark is \"cut\"")
            out.append([])
        else:
            out[-1].append(tuple(k))
    out = [st for st in out if st]
    if not out:
        raise ValueError(f"{what}: no keys")
    return out


def _path(root, rows, paths, rolling):
    """Key a subject's path. rows: one list for each stretch of [(frame, {(path, index): value})]. Bezier between
    the keys of a stretch. With `rolling` the first and last key of each stretch carry the speed of the leg next
    to them, where Blender's own handles would start and stop the subject there. The last key before a cut is
    held (CONSTANT) until the first key after it: the jump falls between two frames, on the cut."""
    first, last, held, mine = set(), set(), set(), set()
    for si, st in enumerate(rows):
        for ki, (f, vals) in enumerate(st):
            for (path, index), v in vals.items():
                cur = getattr(root, path)
                cur[index] = v
                root.keyframe_insert(path, index=index, frame=f)
            mine.add(f)
        first.add(st[0][0])
        last.add(st[-1][0])
        if si + 1 < len(rows):
            held.add(st[-1][0])
    for fc in bl.fcurves(root):
        if fc.data_path not in paths:
            continue
        for kp in fc.keyframe_points:
            f = int(round(kp.co.x))
            if f not in mine:
                continue
            kp.interpolation = "CONSTANT" if f in held else "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
            if rolling and f in first:
                kp.handle_right_type = "VECTOR"
            if rolling and f in last:
                kp.handle_left_type = "VECTOR"
        fc.update()


def _frames(stretches):
    """The frame of every key: its own time's, except that the last key before a cut sits on the frame before
    the cut (it says where the subject has got to when the film cuts away)."""
    out = []
    for si, st in enumerate(stretches):
        fs = [bl.frame(k[0]) for k in st]
        if si + 1 < len(stretches):
            fs[-1] = min(fs[-1], bl.frame(stretches[si + 1][0][0]) - 1)
        if any(b <= a for a, b in zip(fs, fs[1:])):
            raise ValueError("two keys of one path fall on the same frame (or run backwards): " + str([k[0] for k in st]))
        out.append(fs)
    return out


def _say_legs(what, legs, unit="km/h"):
    """One line a leg for a short path; for a long one, the slowest and the fastest leg."""
    if len(legs) <= 6:
        for line in legs:
            print(f"{what}: {line[0]}")
    elif legs:
        v = [l[1] for l in legs]
        print(f"{what}: {len(legs)} legs, {min(v):.0f}-{max(v):.0f} {unit} (each leg's average)")


def drive(name, keys, rolling=None):
    """The subject's path: [(t, x, y, heading)]. Bezier keys. By default a subject starts from rest at its first
    key and stops at its last, with its weight (a 40-tonne tank does 10-40 km/h and takes a second or two to
    stop); where it should stand still in between, give two keys with the same place. rolling=True carries each
    end leg's speed through the first and the last key: the subject is already under way when the film starts and
    still going when it ends. That is the default for anything afloat (vehicle(..., draught=)): a ship does not
    start or stop inside a film. Prints the speed of each leg.
    A jump in time: the string "cut" between two keys. The key before it says where the subject has got to when
    the film cuts away (give it the cut's own time), the key after it where it is when the film comes back
    ("three minutes later"), at that same time: [(0, ...), (47.72, x1, y1, h1), "cut", (47.72, x2, y2, h2), ...].
    The jump then falls between two frames, on the cut, and no shot sees it."""
    root = bpy.data.objects["SUBJ_" + name]
    if rolling is None:
        rolling = bool(root.get("afloat"))
    z = root.location.z
    sts = _stretches(keys, f"drive {name}")
    rows, legs = [], []
    for st, fs in zip(sts, _frames(sts)):
        prev, row = None, []
        for (t, x, y, hd), f in zip(st, fs):
            rz = bl.heading_to_rot(hd)
            if prev is not None:                   # turn the short way
                while rz - prev[3] > math.pi:
                    rz -= 2 * math.pi
                while rz - prev[3] < -math.pi:
                    rz += 2 * math.pi
                d = math.hypot(x - prev[1], y - prev[2])
                if t > prev[0]:
                    v = d / (t - prev[0]) * 3.6
                    legs.append((f"{prev[0]:.1f}-{t:.1f} s, {d:.1f} m, {v:.0f} km/h average", v))
            row.append((f, {("location", 0): x, ("location", 1): y, ("location", 2): z, ("rotation_euler", 2): rz}))
            prev = (t, x, y, rz)
        rows.append(row)
    _path(root, rows, ("location", "rotation_euler"), rolling)
    _say_legs(f"drive {name}" + (" (under way throughout)" if rolling else ""), legs)
    return root


def fly(name, keys, rolling=True):
    """A path through the air: [(t, x, y, z, heading)] or [(t, x, y, z, heading, bank)], bank in degrees, + rolling
    toward the subject's right (a right turn). The nose pitches along the climb or the dive of each leg. Prints
    each leg's speed and climb: a 1950s jet fighter does 800-1,000 km/h, a 1940s fighter 400-600, a bomber 300-450.
    The path is a smooth curve through the keys, so a turn is rounded and the speed eases between unequal legs:
    key a turn every second or two, and where two aircraft must meet (a firing pass), check their distance at
    that moment in the built scene instead of trusting the arithmetic of the legs. An aircraft is at speed on its
    first key and on its last (rolling=False only for something that can hover). "cut" between two keys is a
    jump in time on a cut of the film, as in drive()."""
    root = bpy.data.objects["SUBJ_" + name]
    root["air"] = True
    root.rotation_mode = "YXZ"                               # bank about its own length, then pitch, then heading
    sts = _stretches(keys, f"fly {name}")
    rows, legs = [], []
    for st, fs in zip(sts, _frames(sts)):
        st = [k + (0.0,) * (6 - len(k)) for k in st]
        prev, row = None, []
        for i, ((t, x, y, z, hd, bank), f) in enumerate(zip(st, fs)):
            a, b = st[max(i - 1, 0)], st[min(i + 1, len(st) - 1)]
            run = math.hypot(b[1] - a[1], b[2] - a[2])
            pitch = math.atan2(b[3] - a[3], run) if run > 1e-6 else 0.0
            rz = bl.heading_to_rot(hd)
            if prev is not None:
                while rz - prev[4] > math.pi:
                    rz -= 2 * math.pi
                while rz - prev[4] < -math.pi:
                    rz += 2 * math.pi
                d = math.dist((x, y, z), prev[1:4])
                if t > prev[0]:
                    v = d / (t - prev[0]) * 3.6
                    legs.append((f"{prev[0]:.1f}-{t:.1f} s, {d:.0f} m, {v:.0f} km/h, "
                                 f"{(z - prev[3]) / (t - prev[0]):+.0f} m/s climb", v))
            # the subject faces its local -Y: nose up is a turn about -X (as elevate() lifts a gun), right wing
            # down a turn about -Y
            row.append((f, {("location", 0): x, ("location", 1): y, ("location", 2): z,
                            ("rotation_euler", 0): -pitch, ("rotation_euler", 1): -math.radians(bank),
                            ("rotation_euler", 2): rz}))
            prev = (t, x, y, z, rz)
        rows.append(row)
    _path(root, rows, ("location", "rotation_euler"), rolling)
    _say_legs(f"fly {name}", legs)
    return root


def aim(name, t, target, part="turret"):
    """Point <name>'s gun at a subject (or a world point (x, y)) as things stand at time t, and key it there.
    Returns the traverse() angle, so a ship's broadside need not be worked out by hand. Call it after drive()
    or fly(), once for each moment the gun should be on its target."""
    bl.set_time(t)
    tu = bpy.data.objects[name + "_" + part]
    par = tu.parent
    to = bpy.data.objects["SUBJ_" + target].matrix_world.translation if isinstance(target, str) else \
        Vector((target[0], target[1], 0.0))
    d = par.matrix_world.to_3x3().inverted() @ (to - par.matrix_world @ Vector(tu.location))
    deg = math.degrees(math.atan2(d.x, -d.y))                # at 0 the gun lies along -Y; + turns it toward +X
    _key(tu, "rotation_euler", t, math.radians(deg), index=2)
    bl.interp(tu, "BEZIER")
    return deg


def traverse(name, keys, part="turret"):
    """The turret against the hull: [(t, degrees)], 0 straight ahead, + toward the subject's left. A Tiger's
    turret took about 60 s for a full turn under power, a Sherman's 15 s, a battleship's main turret about 90 s:
    keep the rate real (prints it). part="turret2" turns a further gun()."""
    tu = bpy.data.objects[name + "_" + part]
    prev = None
    for t, deg in keys:
        _key(tu, "rotation_euler", t, math.radians(deg), index=2)
        if prev and t > prev[0] and abs(deg - prev[1]) > 0.5:
            print(f"traverse {name}: {abs(deg - prev[1]) / (t - prev[0]):.0f} degrees a second, {prev[0]:.1f}-{t:.1f} s")
        prev = (t, deg)
    bl.interp(tu, "BEZIER")
    return tu


def elevate(name, keys, part="gun"):
    g = bpy.data.objects[name + "_" + part]
    for t, deg in keys:
        _key(g, "rotation_euler", t, math.radians(-deg), index=0)
    bl.interp(g, "BEZIER")
    return g

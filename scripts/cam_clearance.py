"""Is a camera ever inside something, or touching it? Run on the built film before the review and the render.

    blender -b scenes/film.blend --factory-startup -P $ZD/scripts/cam_clearance.py -- \\
        [--every 4] [--shots B01,L03] [--first N --last M] [--json checks/clearance.json]

For every camera bound to a timeline marker, on every frame of its whips (the first 11 frames of a camera with whip_in,
the last 11 of one with whip_out: the fastest moves, which the review stills rarely land on) and every 4th frame
between, nine rays go out through the picture (a 3 x 3 grid at 15 / 50 / 85 % of its width and height) and meet
what the render shows on that frame (render-hidden objects and see-through casings, alpha under 0.5, are out of the
way; zdstyle/clearance.py RenderView). The shot's last frame is looked at once more, where its shutter closes
(f + 0.5 with the engine's START shutter; printed f612+0.5, "sub" 0.5 in the json): the cut frame's motion blur
carries the camera on past its last key at its last step's speed (LINEAR keys and extrapolation, as finish() leaves
them), about 0.35 m for a default push whip-out from 10 m, so a whip-out whose last frame is clear can still blur
into what it was heading for, and no whole frame shows that (2026-11-29, after the hyperloop film's S07). Every
camera's last frame, so hand-made cameras and ones without whip_out are covered. A frame is flagged
  INSIDE   when 5 of the 9 rays first meet a back face, whichever objects they are: the camera sits inside a closed
           mesh (or the mesh's normals face inward: look at it). The wing-fuel film's B01 whip-out ended inside the
           777's nose; the check it had then counted back faces per object, and the nose is two meshes (FuselageL/R),
           so neither reached 5 (2026-11-24).
  TOUCH    when 3 or more rays meet a surface nearer than twice the camera's clip start: it cuts the picture.
Expected flags: a camera meant to be inside a see-through-ish casing above alpha 0.5, a studio dome or backdrop the
camera sits in on purpose. Prints one line per flagged frame and a summary per shot; --json writes them all.
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zdstyle.clearance import RenderView, blur_frames  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
EVERY = int(opt.get("every", 4))
ONLY = set(opt["shots"].split(",")) if "shots" in opt else None
LO, HI = int(opt.get("first", -10 ** 9)), int(opt.get("last", 10 ** 9))
WHIP = 11

sc = bpy.context.scene
BLUR = blur_frames(sc)          # how far a frame's shutter runs on past it, in frames (0 with motion blur off)
marks = sorted(((m.frame, m.camera) for m in sc.timeline_markers if m.camera is not None), key=lambda t: t[0])
grid = [(u, v) for v in (0.15, 0.5, 0.85) for u in (0.15, 0.5, 0.85)]
flags, per_shot = [], {}
with RenderView(sc) as rv:
    for i, (f0, cam) in enumerate(marks):
        name = cam.name[3:] if cam.name.startswith("ZD_") else cam.name
        if ONLY and name not in ONLY and cam.name not in ONLY:
            continue
        f1 = marks[i + 1][0] - 1 if i + 1 < len(marks) else sc.frame_end
        fs = set(range(f0, f1 + 1, EVERY)) | {f1}
        if cam.get("whip_in"):
            fs |= set(range(f0, min(f0 + WHIP, f1 + 1)))
        if cam.get("whip_out"):
            fs |= set(range(max(f1 - WHIP + 1, f0), f1 + 1))
        todo = [(f, 0.0) for f in sorted(x for x in fs if LO <= x <= HI)]
        if BLUR > 0 and LO <= f1 <= HI:
            todo.append((f1, BLUR))         # the cut frame where its shutter closes
        near_lim = 2 * cam.data.clip_start
        for f, sub in todo:
            dg = rv.at(f + sub)
            mw = cam.matrix_world
            o = mw.translation.copy()
            tr, br, bl, tl = cam.data.view_frame(scene=sc)
            back, touch, names = 0, 0, {}
            for u, v in grid:
                p = mw @ tl.lerp(tr, u).lerp(bl.lerp(br, u), v)
                d = (p - o).normalized()
                hit, loc, nor, _i, ob, _m = sc.ray_cast(dg, o, d, distance=1.0e5)
                if not hit:
                    continue
                who = ob.original.name if ob is not None else "?"
                if nor.dot(d) > 0:
                    back += 1
                    names[who] = names.get(who, 0) + 1
                elif (loc - o).length < near_lim:
                    touch += 1
                    names[who] = names.get(who, 0) + 1
            kind = "INSIDE" if back >= 5 else "TOUCH" if touch >= 3 else None
            if kind:
                top = sorted(names.items(), key=lambda kv: -kv[1])[:3]
                flags.append(dict(shot=name, frame=f, sub=sub, kind=kind, back=back, touch=touch, objects=top))
                per_shot.setdefault(name, []).append(f + sub if sub else f)
                print(f"CLEAR {kind} {name} f{f}" + (f"+{sub:g} (the cut frame's blur, past its last key)" if sub else "")
                      + f": back faces {back}/9, touching {touch}/9, {', '.join(f'{n} {c}' for n, c in top)}", flush=True)
for name, fr in per_shot.items():
    print(f"CLEAR SHOT {name}: {len(fr)} frames ({fr[0]}-{fr[-1]})")
print(f"CLEAR DONE {len(marks)} shots, {len(flags)} flagged frames", flush=True)
if "json" in opt:
    json.dump(dict(flags=flags, shots=per_shot), open(opt["json"], "w"), indent=1)

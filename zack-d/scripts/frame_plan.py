"""The built film's cuts for frame_check, from its timeline markers: camrig's camera_plan form, t0 / t1 in frames / 30
from the film's first frame, whip_in / whip_out from the cameras. build.py writes it (plan/frame_plan.json) since
2026-11-24; this makes it for a film built before, or after hand changes to the markers.

    blender -b scenes/film.blend --factory-startup -P $ZD/scripts/frame_plan.py -- plan/frame_plan.json
    python3 $CINE/scripts/frame_check.py renders/frames --plan plan/frame_plan.json --fps 30 --out checks/frame_check.json \\
        --sheet checks/frame_sheet.jpg --flags checks/frame_flags.jpg

Without a plan (or --cuts) frame_check makes no pop checks at all: no first_pop, last_pop, pop or fast (the wing-fuel
film's first finish ran it that way).
"""
import json
import sys

import bpy

out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "frame_plan.json"
sc = bpy.context.scene
marks = sorted(((m.frame, m.camera) for m in sc.timeline_markers if m.camera is not None), key=lambda t: t[0])
start = sc.frame_start
plan = []
for i, (f0, cam) in enumerate(marks):
    f1 = marks[i + 1][0] - 1 if i + 1 < len(marks) else sc.frame_end
    name = cam.name[3:] if cam.name.startswith("ZD_") else cam.name
    plan.append(dict(name=name, t0=(f0 - start) / 30.0, t1=(f1 - start + 1) / 30.0, f0=f0, f1=f1,
                     whip_in=bool(cam.get("whip_in")), whip_out=bool(cam.get("whip_out"))))
json.dump(plan, open(out, "w"), indent=1)
print(f"frame plan: {len(plan)} shots, frames {start}-{sc.frame_end} -> {out}")

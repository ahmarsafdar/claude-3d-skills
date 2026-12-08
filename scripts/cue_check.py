"""Check a built film's cues again (after hand changes, patches or a staging pass): does each arrow, pulse and glow of
the plan reach the picture, or is it outside the frame or hidden? The same check build.py runs (zdstyle/cues.py).

    /Applications/Blender.app/Contents/MacOS/Blender -b PROJECT/scenes/film.blend --factory-startup \
        -P $ZD/scripts/cue_check.py -- PROJECT/plan/plan.json [--json PROJECT/checks/cues.json] [--shots S06,G03]

Shots are found by their cameras (ZD_<name>) and timeline markers; a shot's frames run from its marker for the plan's
"frames". Arrows are the objects build.py tagged ["zd_shot"] / ["zd_cue"]; in a film built before those tags
(2026-11-24) the ZD_Arrow objects are taken in name order, which is the order the plan made them. It prints one
"CUE ..." line per cue under half seen, and exits 0 either way (warnings, not a verdict: look at those frames).
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zdstyle import config, cues, fx  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
plan = json.load(open(argv[0]))
opt = {argv[i][2:]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith("--")}
only = set(opt["shots"].split(",")) if "shots" in opt else None
scene = bpy.context.scene

marks = {}
for m in scene.timeline_markers:
    if m.camera is not None:
        marks.setdefault(m.camera.name, []).append(m.frame)
tagged = {}
for ob in bpy.data.objects:
    if "zd_shot" in ob and "zd_cue" in ob:
        tagged[(ob["zd_shot"], int(ob["zd_cue"]))] = ob
untagged = sorted((ob for ob in bpy.data.objects if ob.name.startswith("ZD_Arrow") and "zd_shot" not in ob
                   and ob.type == "MESH"), key=lambda o: o.name)

cue_list, missing, f = [], [], plan.get("start", 1)
rin, rout = config.PACING["whip_ramp_in"]["median"], config.PACING["whip_ramp_out"]["median"]
for k, sh in enumerate(plan["shots"]):
    cam = bpy.data.objects.get(f"ZD_{sh['name']}")
    start = (marks.get(cam.name) or [f])[0] if cam else f
    last = start + sh["frames"] - 1
    f += sh["frames"]
    span = sh["frames"] - 1                    # the whips as build.py keys them; check frames stay outside them
    nxt = plan["shots"][k + 1] if k + 1 < len(plan["shots"]) else {}
    lo, hi = cues.steady(start, last, min(rout, span // 2) if sh.get("transition_in") == "whip" else 0,
                         min(rin, span // 2) if nxt.get("transition_in") == "whip" else 0)
    n_arrow = 0
    for e in sh.get("fx", []):
        kind, args = e[0], list(e[1:])
        opts = args.pop() if args and isinstance(args[-1], dict) else {}
        if kind == "arrow":
            n_arrow += 1
            ob = tagged.get((sh["name"], n_arrow)) or (untagged.pop(0) if untagged else None)
        elif kind in ("pulse", "glow"):
            ob = bpy.data.objects.get(args[0])
        else:
            continue
        if only and sh["name"] not in only:
            continue
        if cam is None or ob is None:
            missing.append(f"{sh['name']} {kind} {args[0] if kind != 'arrow' else n_arrow}: "
                           f"{'no camera ZD_' + sh['name'] if cam is None else 'no object'}")
            continue
        if kind == "pulse":
            pf = start + args[1]
            frames = cues.check_frames(pf, pf + (opts.get("hold") or fx.TIMING["pulse"]["hold"]), lo, hi)
            label = f"pulse {ob.name}"
        elif kind == "glow":
            frames = cues.check_frames(start + args[1], start + args[2], lo, hi)
            label = f"glow {ob.name}"
        else:
            full = start + args[2] + (opts.get("pop") or fx.TIMING["arrow"]["pop"])
            frames = cues.check_frames(full, hi, lo, hi)
            label = f"arrow {n_arrow} ({ob.name})"
        cue_list.append(cues.cue(sh["name"], kind, label, ob, cam, frames))

for m in missing:
    print("CUE not found:", m)
warnings = cues.check(scene, cue_list)
if "json" in opt:
    json.dump(dict(cues=len(cue_list), missing=missing, warnings=warnings), open(opt["json"], "w"), indent=1)
    print("wrote", opt["json"])

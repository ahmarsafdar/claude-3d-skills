"""Does a whip swing past a set's edge into the empty world? Run on the built film before the review and the render,
next to cam_clearance.py.

    blender -b PROJECT/scenes/film.blend --factory-startup -P $ZD/scripts/whip_void_scan.py -- \\
        [--plan PROJECT/plan/plan.json] [--json PROJECT/checks/whip_void.json] [--shots S01,S02] [--over 0.10]

For every whip of the film (a camera with whip_in: its first 11 frames; with whip_out: its last 11), on every frame and
where its shutter closes (f + 0.5), 144 rays (9 x 16) go out through the picture; a ray pointing below the horizon that
meets nothing the render shows is the empty world (zdstyle/voids.py). The share of the picture that is empty world is
set against the shot's own steady frames (five between its whips): a whip showing more than 10 % of the picture over
that has swung past a set's edge (under a cross-section slab, beside a map tile, off a terrain patch). The Europe-Africa
tunnel film (2026-12-08) showed it for 1-7 frames in 12 of 110 whips; whip_room and cam_clearance.py test only the
camera against geometry, so neither saw it, and 308 frames were re-rendered.

Shots are the cameras bound to timeline markers, in every scene that holds them, so a single-scene film.blend built by
build.py and a multi-scene file (a master edit of scene strips, each shot scene with its own markers) both work; each
shot's rays meet its own scene (the window's scene is switched per scene: otherwise they meet the master's). Frames
are each scene's own; `master` gives them in the edit when scene strips show that scene. The plan (--plan, or the one
scene["zd_built"] names) only names the whips ("tilt down 1.2"); cameras without whip_in / whip_out take theirs from it.

A shot whose steady frames already show 15 % or more of the picture as void (BACKDROP) may be a model on the void by
design, a lab on a dark void or a set floating in the sky: its whips show void too; judge those by eye in the review.

Prints a VOID line per flagged whip, a DONE line, and the whip_void_fix.py command for the flagged cuts. A cut is named
by the shot it whips INTO (its plan entry holds the whip). --json writes every whip measured.
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zdstyle import voids  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
OVER = float(opt.get("over", voids.OVER))
ONLY = set(opt["shots"].split(",")) if "shots" in opt else None


def load_plan():
    """--plan, else the plan scene["zd_built"] names, else PROJECT/plan/plan.json beside PROJECT/scenes/film.blend."""
    if opt.get("plan"):
        return json.load(open(opt["plan"])), os.path.abspath(opt["plan"])
    tries = [sc["zd_built"].rsplit(" at ", 1)[0] for sc in bpy.data.scenes if " at " in str(sc.get("zd_built", ""))]
    if bpy.data.filepath:
        tries.append(os.path.join(os.path.dirname(os.path.dirname(bpy.data.filepath)), "plan", "plan.json"))
    for p in tries:
        if os.path.isfile(p):
            return json.load(open(p)), os.path.abspath(p)
    return None, None


def frames_text(fs):
    if not fs:
        return "-"
    runs, a = [], fs[0]
    for x, y in zip(fs, fs[1:] + [None]):
        if y != x + 1:
            runs.append(f"{a}" if a == x else f"{a}-{x}")
            a = y
    return ", ".join(runs)


def main():
    plan, plan_path = load_plan()
    pshots = {s["name"]: s for s in plan["shots"]} if plan else {}
    shots = voids.find_shots(plan)
    if not shots:
        raise SystemExit("whip_void_scan: no cameras bound to timeline markers in any scene of this file")
    todo = [s for s in shots if (s["win"] or s["wout"]) and (ONLY is None or s["name"] in ONLY)]
    res = voids.measure(todo)
    rows, flagged = [], []
    order = [s["name"] for s in shots]
    for sh in todo:
        r = res[sh["name"]]
        i = order.index(sh["name"])
        for side in ("in", "out"):
            vals = r[side]
            if not vals:
                continue
            cut = sh["name"] if side == "in" else (order[i + 1] if i + 1 < len(order) else None)
            f, s, worst = max(vals, key=lambda t: t[2])
            over = sorted({ff for ff, ss, vv in vals if vv - r["steady"] > OVER})
            m = None
            if sh["m0"]:
                base = sh["m0"][1] - sh["f0"]
                m = dict(scene=sh["m0"][0], frames=[g + base for g in over], at=f + s + base)
            row = dict(shot=sh["name"], scene=sh["scene"].name, side=side, cut=cut,
                       whip=voids.whip_text(pshots[cut]) if cut in pshots else None,
                       steady=round(r["steady"], 3), steady_at=r["steady_at"], worst=round(worst, 3), at=f + s,
                       frames=over, master=m, flagged=worst - r["steady"] > OVER,
                       backdrop=r["steady"] >= voids.BACKDROP)
            rows.append(row)
            if not row["flagged"]:
                continue
            if cut and cut not in flagged:
                flagged.append(cut)
            where = (f"f{f}" + (f"+{s:g}" if s else ""))
            msg = (f"VOID {sh['name']} {side}{' into ' + cut if side == 'out' and cut else ''}"
                   + (f" ({row['whip']})" if row["whip"] else "")
                   + f": up to {worst:.0%} of the picture is empty world at {where} (steady {r['steady']:.0%}); "
                   f"frames {frames_text(over)}" + (f" [{sh['scene'].name}]" if len(bpy.data.scenes) > 1 else ""))
            if m:
                msg += f"; {m['scene']} {frames_text(m['frames'])}"
            if row["backdrop"]:
                msg += (f" -- BACKDROP? its steady frames already show {r['steady']:.0%} void: if the void is this "
                        "shot's designed backdrop, judge it by eye")
            print(msg, flush=True)
    n_flag = sum(r["flagged"] for r in rows)
    print(f"VOID DONE {len(rows)} whips in {len(todo)} shots, {n_flag} show the empty world past a set's edge"
          + (f": cuts into {', '.join(c for c in flagged if c)}" if flagged else ""), flush=True)
    if flagged:
        fix = os.path.abspath(os.path.join(os.path.dirname(__file__), "whip_void_fix.py"))
        src = os.path.join(os.path.dirname(bpy.data.filepath), "scene.blend") if bpy.data.filepath else ""
        tail = " -- " + (plan_path or "PLAN.json") + " --cuts " + ",".join(c for c in flagged if c)
        one_scene = len({id(s["scene"]) for s in shots}) == 1
        if one_scene and any(sc.get("zd_built") for sc in bpy.data.scenes) and os.path.isfile(src):
            print(f"VOID fix: blender -b {src} --factory-startup -P {fix}{tail} --write PLAN_OUT.json   (or a hard cut, "
                  "a new framing: judge it)", flush=True)
        else:                                   # cameras a project script built (a camera pass, a multi-scene film)
            print(f"VOID fix: blender -b {bpy.data.filepath or 'FILM.blend'} --factory-startup -P {fix}{tail} --builder "
                  "YOUR_CAMERA_BUILDER.py [--builder-args ...]   (this film wasn't built by build.py from a scene.blend "
                  "beside it: the fix rebuilds its cameras each round with that script)", flush=True)
    if "json" in opt:
        json.dump(dict(file=bpy.data.filepath, plan=plan_path, over=OVER, cuts=[c for c in flagged if c],
                       whips=rows), open(opt["json"], "w"), indent=1)
    return rows


if __name__ in ("__main__", "whip_void_scan"):
    main()

"""Whips that swing past a set's edge into the empty world (the Europe-Africa tunnel film, 2026-12-08): does
whip_void_scan.py flag them, on a film built by build.py and on a multi-scene file, and does whip_void_fix.py find a
smaller whip that passes? No render; about 7 small Blender runs, one at a time (~30 s in all).

    python3 $ZD/scripts/tests/whip_void_test.py [OUT_DIR]

The set: a soil cross-section slab standing in the empty world (30 m wide, its face on y = 0, from z = +2 down to
z = -8), no floor. Three shots look level at its lower half from 5 m with a 35 mm lens (their bottom rays meet the slab
2.6 m under their targets: no void in any steady frame):
  S01 -> S02: a tilt-down whip of 1.2 frame widths: S01's whip-out turns the view 40 deg down, past the slab's bottom
              edge, about a third of the picture empty world: it must be flagged (cut S02, side out).
  S02 -> S03: the same whip at 0.5 (17 deg): the view stays on the slab: it must pass.
1. In Blender (this file runs itself there): scene.blend (the slab), plan.json, and multi.blend: a MASTER scene (the
   window's scene, an edit of two scene strips) holding only a 2 km catch plane under everything, SetA (the slab, S01
   and S02 built there by build.build) and SetB (a second slab 200 m away, S03 built there with a tilt-UP whip-in of
   1.2: it arrives from 40 deg down, under its slab). Rays cast into the master meet the catch plane and never find
   void, rays for S03 cast into SetA meet no slab at all: either mistake loses a flag.
2. build.py: scene.blend -> film.blend, the normal way.
3. whip_void_scan.py on film.blend: cut S02 flagged (S01 out, over 10 % more void than steady, steady 0), S02's own
   whip-in and the S03 cut not flagged.
4. whip_void_scan.py on multi.blend: S01 out (cut S02) and S03 in (cut S03) flagged, nothing else, and the flagged
   frames given in the master edit's frames (strip B starts on master frame 121).
5. whip_void_fix.py on scene.blend with the scan's json: its proposal for S02 is the same whip smaller (tilt down, under
   1.2), and with every choice together it passes; it writes plan_fixed.json.
6. build.py from plan_fixed.json and whip_void_scan.py again: no whip flagged.
Also the candidate order (zdstyle/voids.candidates): the same whip smaller, then other directions, then a push.
"""
import json
import os
import subprocess
import sys
import tempfile

BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
TARGET_Z, DIST, LENS = -2.0, 5.0, 35
SLAB_BOTTOM = -7.5          # 5.5 m under the targets: 47.7 deg down from the cameras, 5 m out


def shot(name, x, tr=None, kind=None, d=None, amount=None, frames=60):
    s = dict(name=name, frames=frames, target=[x, 0.0, TARGET_Z], dist=DIST, az=0, el=0, lens=LENS,
             transition_in=tr or "start", move="pan", direction="right")
    if tr == "whip":
        s.update(whip_kind=kind, whip_dir=d, whip_amount=amount)
    return s


def plan_of(shots):
    return dict(start=1, look=dict(era="2026", lights_target=[0, 0, TARGET_Z]), shots=shots)


PLAN = plan_of([shot("S01", -6), shot("S02", 0, "whip", "tilt", "down", 1.2), shot("S03", 6, "whip", "tilt", "down", 0.4)])
PLAN_A = plan_of([shot("S01", -6), shot("S02", 0, "whip", "tilt", "down", 1.2)])
PLAN_B = plan_of([shot("S03", 206, "whip", "tilt", "up", 1.2)])


# ----------------------------------------------------------------------------------------------- in Blender: the sets
def blender_part(out):
    import bpy
    sys.path.insert(0, SCRIPTS)
    import build
    from zdstyle import voids

    def slab(name, x, coll):
        me = bpy.data.meshes.new(name)
        x0, x1, y0, y1, z0, z1 = x - 15, x + 15, 0.0, 1.0, SLAB_BOTTOM, 2.0
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob

    scene = bpy.context.scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    slab("Slab", 0.0, scene.collection)
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "scene.blend"))
    json.dump(PLAN, open(os.path.join(out, "plan.json"), "w"), indent=1)

    # the multi-scene file: MASTER (the window's scene) is an edit of SetA and SetB and holds only a catch plane
    master = scene
    master.name = "MASTER"
    bpy.data.objects.remove(bpy.data.objects["Slab"], do_unlink=True)
    me = bpy.data.meshes.new("Catch")
    me.from_pydata([(-1000, -1000, -30), (1000, -1000, -30), (1000, 1000, -30), (-1000, 1000, -30)], [], [(0, 1, 2, 3)])
    master.collection.objects.link(bpy.data.objects.new("Catch", me))
    win = bpy.context.window
    sets = []
    for nm, x, p in (("SetA", 0.0, PLAN_A), ("SetB", 200.0, PLAN_B)):
        sc = bpy.data.scenes.new(nm)
        sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
        slab("Slab" + nm[-1], x, sc.collection)
        win.scene = sc                          # the engine keys cameras into the context's scene
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
            build.build(json.loads(json.dumps(p)), sc)
        sets.append(sc)
    win.scene = master
    sed = master.sequence_editor_create()
    strips = sed.strips if hasattr(sed, "strips") else sed.sequences
    g = 1
    for sc in sets:
        s = strips.new_scene(sc.name, sc, 1, g)
        g += sc.frame_end - sc.frame_start + 1
    master.frame_start, master.frame_end = 1, g - 1
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "multi.blend"))
    cands = voids.candidates("tilt", "down", 1.2)
    json.dump(dict(cands=cands, master_b=sed.strips_all["SetB"].frame_start if hasattr(sed, "strips_all") else None),
              open(os.path.join(out, "made.json"), "w"))


# -------------------------------------------------------------------------------------------- outside: run and judge
def run(args, log):
    cmd = ["nice", "-n", "19", BLENDER, "-b"] + args
    p = subprocess.run(cmd, capture_output=True, text=True)
    open(log, "w").write(p.stdout + p.stderr)
    if p.returncode != 0:
        raise SystemExit(f"FAIL: {' '.join(cmd[3:])} exited {p.returncode}; see {log}")
    return p.stdout


def main(out):
    os.makedirs(out, exist_ok=True)
    J = lambda n: os.path.join(out, n)  # noqa: E731
    results = []

    def check(name, ok, detail):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name:<16} {detail}", flush=True)

    run(["--factory-startup", "--python-exit-code", "1", "-P", os.path.abspath(__file__), "--", "make", out], J("make.log"))
    made = json.load(open(J("made.json")))
    cands = [tuple(c) for c in made["cands"]]
    ok = (all(c[:2] == ("tilt", "down") and c[2] < 1.2 for c in cands[:3])
          and [c[2] for c in cands[:3]] == sorted([c[2] for c in cands[:3]], reverse=True)
          and cands[3][:2] == ("tilt", "up") and all(c[0] in ("pan", "tilt") for c in cands[3:-2])
          and all(c[0] == "push" for c in cands[-2:]))
    check("candidates", ok, f"{[' '.join(str(x) for x in c if x is not None) for c in cands]}")

    build_py = os.path.join(SCRIPTS, "build.py")
    scan_py = os.path.join(SCRIPTS, "whip_void_scan.py")
    fix_py = os.path.join(SCRIPTS, "whip_void_fix.py")
    run([J("scene.blend"), "--factory-startup", "--python-exit-code", "1", "-P", build_py, "--", J("plan.json"),
         "--save", J("film.blend")], J("build.log"))

    def scan(blend, js, log):
        run([blend, "--factory-startup", "--python-exit-code", "1", "-P", scan_py, "--", "--json", js], log)
        return json.load(open(js))

    def rows_of(rep):
        return {(r["shot"], r["side"]): r for r in rep["whips"]}

    rep = scan(J("film.blend"), J("scan.json"), J("scan.log"))
    rows = rows_of(rep)
    r = rows.get(("S01", "out"))
    # the worst is the cut frame where its shutter closes (60 + 0.5): the whip runs on past its last key into the blur
    ok = (rep["cuts"] == ["S02"] and r is not None and r["flagged"] and r["cut"] == "S02" and r["steady"] == 0
          and r["worst"] > 0.2 and r["at"] == 60.5 and r["whip"] == "tilt down 1.2"
          and set(rows) == {("S01", "out"), ("S02", "in"), ("S02", "out"), ("S03", "in")}
          and not any(rows[k]["flagged"] for k in rows if k != ("S01", "out")))
    check("scan film", ok, "flagged cuts " + str(rep["cuts"]) + "; " + ", ".join(
        f"{s} {side} {v['worst']:.0%} (steady {v['steady']:.0%})" for (s, side), v in sorted(rows.items())))

    rep = scan(J("multi.blend"), J("scan_multi.json"), J("scan_multi.log"))
    rows = rows_of(rep)
    a, b = rows.get(("S01", "out")), rows.get(("S03", "in"))
    mb = made["master_b"]
    ok = (rep["cuts"] == ["S02", "S03"] and a is not None and b is not None and a["flagged"] and b["flagged"]
          and a["scene"] == "SetA" and b["scene"] == "SetB" and a["steady"] == 0 and b["steady"] == 0
          and not any(rows[k]["flagged"] for k in rows if k not in (("S01", "out"), ("S03", "in")))
          and a["master"]["frames"] == a["frames"] and mb is not None
          and b["master"]["frames"] == [f + mb - 1 for f in b["frames"]] and b["master"]["scene"] == "MASTER")
    check("scan multi", ok, "flagged cuts " + str(rep["cuts"]) + "; " + ", ".join(
        f"{s} {side} [{v['scene']}] {v['worst']:.0%} (steady {v['steady']:.0%}) master {v['master'] and v['master']['frames'][:3]}"
        for (s, side), v in sorted(rows.items())))

    run([J("scene.blend"), "--factory-startup", "--python-exit-code", "1", "-P", fix_py, "--", J("plan.json"),
         "--scan", J("scan.json"), "--out", J("fix.json"), "--write", J("plan_fixed.json")], J("fix.log"))
    fx = json.load(open(J("fix.json")))["cuts"]
    c = fx.get("S02", {})
    ch = c.get("choice")
    # 0.96 and 0.72 still swing under the slab (their bottom rays 60 and 51 deg down, the edge at 48), 0.54 doesn't (45)
    ok = (set(fx) == {"S02"} and ch == ["tilt", "down", 0.54] and c["final"]["ok"]
          and [t["text"] for t in c["tried"]] == ["tilt down 0.96", "tilt down 0.72", "tilt down 0.54"]
          and not any(t["ok"] for t in c["tried"][:-1]) and c["tried"][-1]["ok"]
          and os.path.isfile(J("plan_fixed.json")))
    check("fix", ok, f"S02: {c.get('was_text')} -> {c.get('choice_text')}, tried "
          + "; ".join(f"{t['text']} +{t['departure']:.0%}/+{t['arrival']:.0%}" for t in c.get("tried", [])))

    run([J("scene.blend"), "--factory-startup", "--python-exit-code", "1", "-P", build_py, "--", J("plan_fixed.json"),
         "--save", J("film_fixed.blend")], J("build_fixed.log"))
    rep = scan(J("film_fixed.blend"), J("scan_fixed.json"), J("scan_fixed.log"))
    ok = rep["cuts"] == [] and len(rep["whips"]) == 4
    check("fixed film", ok, f"flagged cuts {rep['cuts']}; " + ", ".join(
        f"{v['shot']} {v['side']} {v['worst']:.0%}" for v in rep["whips"]))
    allok = all(results)
    print("ALL PASS" if allok else "SOME FAILED", flush=True)
    return allok


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        IN_BLENDER = True
    except ImportError:
        IN_BLENDER = False
    if IN_BLENDER:
        a = sys.argv[sys.argv.index("--") + 1:]
        blender_part(os.path.abspath(a[1]))
    else:
        out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="whip_void_test_")
        sys.exit(0 if main(out) else 1)

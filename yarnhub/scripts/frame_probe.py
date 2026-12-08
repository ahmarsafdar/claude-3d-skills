"""What each built camera holds in its frame, in numbers, with nothing rendered (yarnhub skill; runs inside Blender).

    nice -n 19 $BLENDER -b scenes/film.blend --factory-startup --python-exit-code 1 -P $YH/scripts/frame_probe.py -- PROJECT
            [--shots A03,A07] [--out out/checks/framing.json]

run_checks.py runs it as its "framing" check. It is for the hours when no still can be made (a film is rendering on
this Mac) and for the first look at a build before any still is: on the first, middle and last frame of every shot
it casts a grid of 48 x 27 rays through the lens and counts what each one meets first (each subject, the ground or
the sea, the set, smoke, the sky), and it carries every subject's own shape into the frame: where it sits, how much
of the width it spans, whether the frame's edge cuts it. This is arithmetic on the geometry, on the CPU. It says
where things are, never how they look, and it replaces no look at a rendered frame.

What it flags is a question for the director's eye, not a fault by itself:
  CUT    the shot's subject runs out of the frame, on a shot that is there to hold the whole machine (hero, track,
         wide, top, aftermath, pass; not asked when the shot has its own "look": the director is framing a part)
  GONE   the shot's subject is nowhere in the frame (not asked of pov, ots, shell and connect, whose subject is
         where the camera sits or starts)
  LOST   the "to" of the shot (what it looks at: the ship in the binoculars, the fighter ahead) is outside the frame
  SPECK  the subject, or the "to" of the shot, spans under 3 % of the frame's width and no label card names it
         during the shot
         (not asked of a pov: its optic magnifies; asked of a shell ride on its last frame only: the target of a
         round sixteen kilometres out is a speck until it arrives)
  WALL   one object fills nine tenths of the frame or more: the lens is against it or inside it (not asked of the
         close-ups: impact, insert, eyes, crew, hatch, muzzle; nor of a shell ride, which ends on the plate)
  VEIL   stand-in smoke lies over nine tenths of the frame or more. A stand-in puff is no wall: it is half opaque
         when new and thins to nothing as it swells, so a ray that meets one is counted and carries on to what
         stands behind. But the finished smoke goes where the stand-in is: a ride that bursts out of its own gun's
         smoke on its first frame is the shot, a gunsight still veiled on its last frame hides the hit.
         run_checks.py counts these apart, as it does every flag on an effect.
It reads the file and saves nothing in it. Exit status 0 whatever it finds.
"""
import json
import os
import sys

import bpy
import numpy as np

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
GX, GY = 48, 27
HOLD = ("hero", "track", "wide", "top", "aftermath", "pass")     # shots that are there to hold the whole machine
MOUNTED = ("pov", "ots", "shell", "connect")                      # the subject is where the camera sits or starts
CLOSE = ("impact", "insert", "eyes", "crew", "hatch", "muzzle")


def opt(name, default=None):
    return ARGV[ARGV.index(name) + 1] if name in ARGV else default


def owner(ob):
    """What a ray has met, in the plan's words: a subject's name, smoke, effects, or the object's own name."""
    if ob.name.startswith("FXS_"):
        return "smoke"
    if ob.name.startswith("FX"):
        return "effects"
    o = ob
    while o is not None:
        if o.name.startswith("SUBJ_"):
            return o.name[5:]
        o = o.parent
    return ob.name.lower()


class Shapes:
    """Every subject's mesh points, read once, carried into the frame of any camera on any frame."""

    def __init__(self, sc):
        self.sc = sc
        self.subj = {}
        for root in [o for o in bpy.data.objects if o.name.startswith("SUBJ_")]:
            parts = []
            for ob in root.children_recursive:
                if ob.type != "MESH" or len(ob.data.vertices) == 0:
                    continue
                co = np.empty(len(ob.data.vertices) * 3, np.float64)
                ob.data.vertices.foreach_get("co", co)
                parts.append((ob, np.c_[co.reshape(-1, 3), np.ones(len(co) // 3)]))
            self.subj[root.name[5:]] = parts

    def box(self, name, cam):
        """(x0, x1, y0, y1, the share of its points behind the lens) from the top left, or None when all of it is
        behind the lens or it has no shape on this frame."""
        fr = cam.data.view_frame(scene=self.sc)
        zf = -fr[0].z
        xs, ys = [v.x for v in fr], [v.y for v in fr]
        inv = np.array(cam.matrix_world.inverted())
        X, Y, total, behind = [], [], 0, 0
        for ob, co in self.subj.get(name, ()):
            M = np.array(ob.matrix_world)
            if max(abs(M[0, 0]), abs(M[1, 1]), abs(M[2, 2]), abs(M[0, 1]), abs(M[1, 0]), abs(M[2, 1])) < 1e-4:
                continue                                           # an effect or a part waiting at zero size
            pc = co @ (inv @ M).T
            z = -pc[:, 2]
            ok = z > 1e-3
            total += len(z)
            behind += int((~ok).sum())
            if ok.any():
                X.append((pc[ok, 0] * zf / z[ok] - min(xs)) / (max(xs) - min(xs)))
                Y.append(1.0 - (pc[ok, 1] * zf / z[ok] - min(ys)) / (max(ys) - min(ys)))
        if not X:
            return None
        X, Y = np.concatenate(X), np.concatenate(Y)
        return float(X.min()), float(X.max()), float(Y.min()), float(Y.max()), behind / max(total, 1)


def fill(cam, sc):
    """({what: share of the frame}, {object name: share}, the share stand-in smoke lies over) from a grid of rays
    through the lens. A ray that meets stand-in smoke (FXS_...) is counted as veiled and carries on to the first
    thing behind it that is not smoke."""
    dg = bpy.context.evaluated_depsgraph_get()
    M = cam.matrix_world.copy()
    tr, br, bl_, tl = [M @ v for v in cam.data.view_frame(scene=sc)]
    o = M.translation
    by_owner, by_object, veiled = {}, {}, 0
    for i in range(GX):
        for j in range(GY):
            u, v = (i + 0.5) / GX, (j + 0.5) / GY
            d = (tl + (tr - tl) * u + (bl_ - tl) * v - o).normalized()
            start, k, name, veil = o + d * max(cam.data.clip_start, 0.01), "sky", None, False
            for _ in range(16):
                hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, start, d)
                if not hit or ob is None:
                    break
                if ob.name.startswith("FXS_"):
                    veil = True
                    start = loc + d * 0.02
                    continue
                k, name = owner(ob), ob.name
                break
            veiled += veil
            by_owner[k] = by_owner.get(k, 0) + 1
            if name:
                by_object[name] = by_object.get(name, 0) + 1
    n = float(GX * GY)
    return {k: c / n for k, c in by_owner.items()}, {k: c / n for k, c in by_object.items()}, veiled / n


def flat(name):
    """A ground or a sea: an object many times wider than it is high. It fills a map view by nature."""
    ob = bpy.data.objects.get(name)
    return ob is not None and ob.dimensions.z < 0.01 * max(ob.dimensions.x, ob.dimensions.y, 1e-6)


def main():
    if not ARGV or ARGV[0].startswith("--"):
        raise SystemExit("frame_probe.py: give the project folder after --")
    root = os.path.abspath(os.path.expanduser(ARGV[0]))
    only = set(x.strip() for x in opt("--shots", "").split(",") if x.strip())
    out_path = opt("--out", os.path.join(root, "out", "checks", "framing.json"))
    out_path = out_path if os.path.isabs(out_path) else os.path.join(root, out_path)
    try:
        shots = json.load(open(os.path.join(root, "plan", "shots.json")))
    except (OSError, ValueError):
        raise SystemExit("frame_probe.py: no plan/shots.json here: plan and build the film first")
    try:
        cards = json.load(open(os.path.join(root, "plan", "cards.json")))
    except (OSError, ValueError):
        cards = []
    labels = [(str(c.get("at", "")).partition(".")[0], c.get("t0", 0.0), c.get("t1", 0.0))
              for c in cards if c.get("kind") == "label" and isinstance(c.get("at"), str)]
    sc = bpy.context.scene
    shapes = Shapes(sc)
    rows, flagged, veils = [], 0, 0
    print(f"framing: what each camera holds on its first, middle and last frame ({GX} x {GY} rays; nothing rendered)")
    for sh in shots:
        if only and sh["name"] not in only:
            continue
        cam = bpy.data.objects.get("Cam" + sh["name"])
        if cam is None:
            print(f"{sh['name']}: no camera Cam{sh['name']} in the file (build it first)")
            continue
        typ, subj = sh.get("type", ""), sh["subject"]
        to = str(sh.get("to") or sh.get("look") or "").partition(".")[0]
        watch = [subj] + ([to] if to in shapes.subj and to != subj else [])
        row = dict(shot=sh["name"], type=typ, move=sh.get("move"), subject=subj, lens=round(cam.data.lens, 1),
                   frames=[], flags=[])
        print(f"{sh['name']} {typ}/{sh.get('move')} on {subj}, {cam.data.lens:.0f} mm")
        f0, f1 = sh["f0"], max(sh["f0"], sh["f1"])
        for label, f in (("first", f0), ("middle", (f0 + f1) // 2), ("last", f1)):
            sc.frame_set(f)
            bpy.context.view_layer.update()
            by_owner, by_object, veil = fill(cam, sc)
            boxes = {}
            for name in shapes.subj:
                b = shapes.box(name, cam)
                if b is None or b[1] < 0.0 or b[0] > 1.0 or b[3] < 0.0 or b[2] > 1.0:
                    continue
                boxes[name] = b
            seen = ", ".join(f"{k} {v * 100:.0f} %" for k, v in sorted(by_owner.items(), key=lambda kv: -kv[1]) if v >= 0.005)
            print(f"  {label:6s} f{f:<5d} lens {cam.matrix_world.translation.z:.1f} m up; the frame: {seen}"
                  + (f"; stand-in smoke over {veil * 100:.0f} % of it" if veil >= 0.005 else ""))
            for name, (x0, x1, y0, y1, behind) in sorted(boxes.items(), key=lambda kv: kv[0] != subj):
                if name not in watch and (x1 - x0) < 0.01:
                    continue
                print(f"         {name}: {(x1 - x0) * 100:.1f} % of the width (x {x0:.2f}-{x1:.2f}, y {y0:.2f}-{y1:.2f})"
                      + (f", {behind * 100:.0f} % of it behind the lens" if behind > 0.02 else ""))
            row["frames"].append(dict(at=label, f=f, veil=round(veil, 3),
                                      fill={k: round(v, 3) for k, v in by_owner.items()},
                                      subjects={n: dict(x0=round(b[0], 3), x1=round(b[1], 3), y0=round(b[2], 3),
                                                        y1=round(b[3], 3), behind=round(b[4], 3))
                                                for n, b in boxes.items()}))
            flags = []
            mine = boxes.get(subj)
            if typ not in MOUNTED and not subj.endswith("_in"):
                if mine is None:
                    flags.append(("GONE", f"{subj} is nowhere in the frame"))
                elif typ in HOLD and not sh.get("look"):
                    x0, x1, y0, y1, behind = mine
                    edges = [e for e, bad in (("left", x0 < -0.03), ("right", x1 > 1.03), ("top", y0 < -0.03),
                                              ("bottom", y1 > 1.03)) if bad]
                    if behind > 0.25:
                        flags.append(("CUT", f"{behind * 100:.0f} % of {subj} is behind the lens"))
                    elif edges:
                        flags.append(("CUT", f"{subj} runs out of the frame at the {' and the '.join(edges)} "
                                             f"(x {x0:.2f}-{x1:.2f}, y {y0:.2f}-{y1:.2f})"))
            if to in shapes.subj and to != subj and to not in boxes:
                flags.append(("LOST", f"{to}, which the shot looks at, is outside the frame"))
            if typ != "pov" and (typ != "shell" or label == "last"):
                for name in watch:
                    b = boxes.get(name)
                    if name == subj and typ in MOUNTED:
                        continue
                    if b is not None and b[4] < 0.25 and (b[1] - b[0]) < 0.03 and not any(
                            n == name and t0 < sh["t1"] and t1 > sh["t0"] for n, t0, t1 in labels):
                        flags.append(("SPECK", f"{name} spans {(b[1] - b[0]) * 100:.1f} % of the frame's width, "
                                               "with no label on it"))
            if typ not in CLOSE and typ != "shell" and not subj.endswith("_in"):
                big = max(by_object.items(), key=lambda kv: kv[1], default=(None, 0.0))
                if big[1] >= 0.9 and not flat(big[0]):
                    flags.append(("WALL", f"{big[0]} fills {big[1] * 100:.0f} % of the frame"))
            if veil >= 0.9:
                flags.append(("VEIL", f"stand-in smoke lies over {veil * 100:.0f} % of the frame"))
            for kind, text in flags:
                print(f"         !! {kind} on the {label} frame: {text}")
                row["flags"].append(dict(kind=kind, at=label, f=f, text=text))
        flagged += any(fl["kind"] != "VEIL" for fl in row["flags"])
        veils += any(fl["kind"] == "VEIL" for fl in row["flags"])
        rows.append(row)
    sc.frame_set(1)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    json.dump(rows, open(out_path, "w"), indent=1)
    print(f"framing: {len(rows)} shot(s) read, {flagged} with a flag, {veils} more under stand-in smoke; "
          f"wrote {os.path.relpath(out_path, root)}")


main()

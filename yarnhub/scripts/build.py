"""Build the film from its plan: effects, a camera for every shot, the look (yarnhub skill; runs inside Blender).

    nice -n 19 $BLENDER -b scenes/scene.blend --factory-startup --python-exit-code 1 -P $YH/scripts/build.py -- PROJECT
            [--save scenes/film.blend] [--only A03,A07] [--no-fx] [--no-look] [--preview] [--cams scripts/x_cams.py]

scenes/scene.blend is the animated world with no film cameras: subjects as SUBJ_<name> empties with their points
(references/blender-route.md). The build reads film.json and plan/shots.json, events.json and cards.json, then:
  1. keys the gun beats of plan/events.json (yhstyle/fx.py)
  2. builds one camera a shot from its type and move (yhstyle/shots.py) with the cinematic skill's camrig, one
     timeline marker a shot, sets each camera's near clip from how close anything comes to it (a shot's own
     "clip_start" in the plan wins), and writes renders/camera_plan.json for that skill's checks and report
  3. measures how fast each camera's picture drifts against the reference (1.1-2.3 % of the frame width a second
     for a slow move): against the world held still, or against its subject for a camera that rides it
  4. applies the film's look (yhstyle/look.py)
  5. writes plan/tracks.json: where each caption's speaker and each label's point sit on screen, frame by frame
  6. saves scenes/film.blend. It never saves over scene.blend.
--only rebuilds the named shots in an already built film.blend. A shot no template can say is written by hand in
scripts/<name>_cams.py (or --cams):   def cams(ctx, T): return [S("A07", *T["A07"], 35, look="panther.mid", ...)]
It refuses a plan with TODO left in it. No render happens here.
"""
import contextlib
import importlib.util
import io
import json
import math
import os
import sys
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yhstyle import bl, config, fx, look, shots as shotlib  # noqa: E402

camrig = shotlib.camrig


def jload(p, default=None):
    return json.load(open(p)) if os.path.exists(p) else default


def has_todo(x):
    if isinstance(x, dict):
        return any(has_todo(v) for v in x.values())
    if isinstance(x, (list, tuple)):
        return any(has_todo(v) for v in x)
    return isinstance(x, str) and "TODO" in x


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = dict(project=None, save=None, only=None, fx=True, look=True, preview=False, cams=None)
    it = iter(argv)
    for x in it:
        if x == "--save":
            a["save"] = next(it)
        elif x == "--only":
            a["only"] = [s.strip() for s in next(it).split(",") if s.strip()]
        elif x == "--cams":
            a["cams"] = next(it)
        elif x == "--no-fx":
            a["fx"] = False
        elif x == "--no-look":
            a["look"] = False
        elif x == "--preview":
            a["preview"] = True
        elif x.startswith("--"):
            raise SystemExit(f"build.py: unknown option {x}")
        elif a["project"] is None:
            a["project"] = x
    if not a["project"]:
        raise SystemExit("build.py: give the project folder after --")
    return a


def hand_cams(root, film, a, ctx, plan):
    """Hand-written shots from scripts/<name>_cams.py: {name: S(...)} with the plan's own times."""
    p = a["cams"] or os.path.join("scripts", f"{film.get('name', 'film')}_cams.py")
    p = p if os.path.isabs(p) else os.path.join(root, p)
    if not os.path.exists(p):
        if a["cams"]:
            raise SystemExit(f"build.py: no {p}")
        return {}
    spec = importlib.util.spec_from_file_location("yh_hand_cams", p)
    mod = importlib.util.module_from_spec(spec)
    for k in ("S", "orb", "wld", "rel", "path", "pt", "obj", "bone"):
        setattr(mod, k, getattr(camrig, k))
    spec.loader.exec_module(mod)
    if not hasattr(mod, "cams"):
        raise SystemExit(f"{p}: define cams(ctx, T) returning a list of S(...) (T[name] = (t0, t1))")
    T = {s["name"]: (s["t0"], s["t1"]) for s in plan}
    out = {}
    for s in mod.cams(ctx, T):
        if s["name"] not in T:
            raise SystemExit(f"{p}: shot {s['name']!r} is not in the plan")
        s["t0"], s["t1"] = T[s["name"]]
        out[s["name"]] = s
    print(f"hand-written cameras from {os.path.relpath(p, root)}: {', '.join(out)}")
    return out


def stale(names):
    """Drop cameras and markers of shots that are no longer in the plan."""
    sc = bpy.context.scene
    gone = [o.name[3:] for o in bpy.data.objects
            if o.type == "CAMERA" and o.get("camrig") and o.name.startswith("Cam") and o.name[3:] not in names]
    for n in gone:
        camrig._cleanup(n)
        for m in [m for m in sc.timeline_markers if m.name == n]:
            sc.timeline_markers.remove(m)
    if gone:
        print("removed cameras of shots no longer in the plan: " + ", ".join(gone))


def tracks(plan, cards, ctx):
    """Screen positions (0-1 from the top-left) of each caption's speaker and each label's point, frame by frame."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    cams = [(s["f0"], s["f1"], bpy.data.objects.get("Cam" + s["name"]), s["name"]) for s in plan]
    out = {}
    for i, c in enumerate(cards):
        key = c.get("speaker") if c.get("kind") == "say" else c.get("at") if c.get("kind") == "label" else None
        if not key or isinstance(key, (list, tuple)):
            continue
        try:
            ctx.where(key if "." in key or key not in ctx.subj else key + ".mid", c["t0"])
        except KeyError as e:
            print(f"tracks: card {i} ({c['kind']} at {c['t0']:.2f} s): {e.args[0]}")
            continue
        rows = []
        for f in range(c["f0"], c["f1"] + 1):
            cam = next((o for f0, f1, o, _ in cams if f0 <= f <= f1), None)
            if cam is None:
                continue
            sc.frame_set(f)
            bpy.context.view_layer.update()
            v = world_to_camera_view(sc, cam, ctx._now(key if "." in key or key not in ctx.subj else key + ".mid"))
            rows.append([f, round(v.x, 4), round(1.0 - v.y, 4), 1 if v.z > 0 else 0])
        out[str(i)] = dict(kind=c["kind"], key=key, t0=c["t0"], frames=rows)
    return out


def main():
    a = args()
    root = os.path.abspath(os.path.expanduser(a["project"]))
    film = jload(os.path.join(root, "film.json"))
    plan = jload(os.path.join(root, "plan", "shots.json"))
    if not film or not plan:
        raise SystemExit("build.py: no film.json or plan/shots.json here: run new_project.py, then plan_shots.py")
    if has_todo(plan):
        left = [s["name"] for s in plan if has_todo(s)]
        raise SystemExit(f"build.py: the plan still has TODO in {len(left)} shot(s) ({', '.join(left[:8])}"
                         f"{' ...' if len(left) > 8 else ''}): finish the director's pass, then run plan_shots.py")
    events = jload(os.path.join(root, "plan", "events.json"), [])
    cards = jload(os.path.join(root, "plan", "cards.json"), [])
    src = bpy.data.filepath
    save = a["save"] or film.get("blend", "scenes/film.blend")
    save = save if os.path.isabs(save) else os.path.join(root, save)
    if src and os.path.abspath(save) == os.path.abspath(src) and os.path.basename(src) != os.path.basename(
            film.get("blend", "scenes/film.blend")):
        raise SystemExit(f"build.py: --save {save} is the file that was opened. The world file stays as it is; "
                         "save the built film beside it (scenes/film.blend).")
    sc = bpy.context.scene
    r = sc.render
    r.resolution_x, r.resolution_y = int(film["width"]), int(film["height"])
    r.resolution_percentage = 100
    r.fps, r.fps_base = int(round(float(film["fps"]))), 1.0
    sc.frame_start, sc.frame_end = 1, int(film["frames"])
    if abs(float(film["fps"]) - float(config.FPS)) > 1e-6 and film.get("route") != "ai":
        print(f"note: this film runs at {film['fps']} fps; the reference films are {config.FPS} fps")

    names = [s["name"] for s in plan]
    only = a["only"]
    if only:
        missing = [n for n in only if n not in names]
        if missing:
            raise SystemExit(f"build.py: --only {', '.join(missing)}: not in the plan")
    ctx = shotlib.Ctx(events)
    if not ctx.subj:
        raise SystemExit("build.py: no SUBJ_<name> empties in this scene. Each thing a camera frames needs one, with "
                         "its points (references/blender-route.md; yhstyle/blockout.py builds stand-ins).")
    need = sorted({s["subject"] for s in plan} - set(ctx.subj))
    if need:
        raise SystemExit(f"build.py: the plan names subject(s) the scene does not have: {', '.join(need)}. The "
                         f"scene has: {', '.join(sorted(ctx.subj))}")

    # ---- 1. the gun beats
    if a["fx"] and not only:
        all_events, _ = fx.build(events, plan, ctx)
        json.dump([{k: v for k, v in e.items()} for e in all_events],
                  open(os.path.join(root, "plan", "events_built.json"), "w"), indent=1)
    elif a["fx"] and only:
        # the effects stay as built; the cameras still need to find the rounds they follow
        for e in jload(os.path.join(root, "plan", "events_built.json"), events):
            if e.get("shell") and bpy.data.objects.get("FX_shell_" + str(e.get("id"))):
                ctx.extra["fx.shell." + e["shell"]] = bpy.data.objects["FX_shell_" + e["id"]]
        ctx.events = jload(os.path.join(root, "plan", "events_built.json"), events)
    else:
        fx.clear()
        print("fx: skipped (--no-fx)")

    # ---- 2. the cameras
    if not only:
        stale(set(names))
    hand = hand_cams(root, film, a, ctx, plan)
    built, summaries, warned, fitted, blocked = [], {}, False, [], []
    for k, sh in enumerate(plan):
        if only and sh["name"] not in only:
            continue
        # Build it, then see whether the set is in its way (a wall behind the lens, a corner across the view). Where
        # the distance follows the lens, come closer on a wider lens until it is clear: the subject stays the size
        # it was. What that cannot settle is left as built and named below.
        shot, lens0, blk = sh, None, None
        fixed = sh["name"] in hand or "pos" in sh or sh.get("through") or sh["type"] not in shotlib.LENS_FIT
        for attempt in range(5):
            spec = hand.get(sh["name"]) or shotlib.spec(shot, ctx)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):           # camrig warns about 1920x1080 on every call: once is enough
                s = camrig.build([spec], ctx.at(sh["subject"]), order=names, seed0=k * 3 + 1)
            for line in buf.getvalue().splitlines():
                if "the frame is 1920x1080" in line:
                    warned = True
                elif line.strip() and attempt == 0:
                    print(line)
            lens0 = s[0]["lens"] if lens0 is None else lens0
            blk = None if sh.get("through") else shotlib.blocked_by(sh, ctx)
            want = s[0]["lens"] * max(blk[0], 0.3) * 0.97 if blk else None
            if blk is None or fixed or attempt == 4 or want < shotlib.MIN_LENS:
                break
            shot = dict(shot, lens=round(want, 1))
        summaries[sh["name"]] = dict(s[0], type=sh["type"], subject=sh["subject"], move_name=sh["move"],
                                     hand=sh["name"] in hand)
        if abs(s[0]["lens"] - lens0) > 0.05:
            fitted.append(f"  {sh['name']}: {lens0:.0f} -> {s[0]['lens']:.0f} mm and that much closer, to stay "
                          f"clear of the set")
            summaries[sh["name"]]["lens_fitted_from"] = lens0
        if blk:
            blocked.append((sh["name"], blk))
            summaries[sh["name"]]["blocked"] = dict(by=blk[1], frame=blk[2], keeps=round(blk[0], 2))
        built.append(sh)
    if warned:
        print("(camrig's 1920x1080 warning does not apply: that is this film's frame, set before the cameras were built)")
    if fitted:
        print("lenses widened so the camera clears the set (give the shot its own \"lens\", \"az\", \"side\" or "
              "\"dist\" to choose differently):\n" + "\n".join(fitted))
    for n, (keep, by, f) in blocked:
        print(f"!! {n}: {by} is in the camera's way on frame {f} (it would have to come in to {keep * 100:.0f} % of "
              "its distance). Move the camera in the plan (\"side\", \"az\", \"el\", \"dist\", \"lens\"), or "
              "give the shot \"through\": true if that foreground is wanted.")
    sc.camera = bpy.data.objects.get("Cam" + names[0]) or sc.camera
    plan_path = os.path.join(root, "renders", "camera_plan.json")
    old = {s["name"]: s for s in (jload(plan_path, []) or [])}
    old.update(summaries)
    os.makedirs(os.path.dirname(plan_path), exist_ok=True)
    json.dump([old[n] for n in names if n in old], open(plan_path, "w"), indent=1)

    # ---- the near clip that suits each camera's distance (the plan's own "clip_start" wins)
    for sh in built:
        cam = bpy.data.objects.get("Cam" + sh["name"])
        if cam is None:
            continue
        near = shotlib.nearest_of(sh, ctx)
        cam.data.clip_start = float(sh["clip_start"]) if sh.get("clip_start") else shotlib.clip_for(near)
        summaries[sh["name"]]["clip_start"] = round(cam.data.clip_start, 3)
        summaries[sh["name"]]["nearest"] = None if near is None else round(near, 2)

    # ---- 3. how fast each picture drifts
    lo, hi = config.DRIFT["lo"], config.DRIFT["hi"]
    print(f"\ncamera drift, % of the frame width a second (slow moves in the reference: {lo}-{config.FIXED['camera']['drift_pct_width_per_s'][1]} "
          f"typical, up to {hi})")
    out_n = 0
    for sh in built:
        # A camera that travels with its subject (on the ship, beside the tank, in the cockpit) has the sea, the
        # street or the ground streaming past it by nature: its slow move is judged on the subject's own surface.
        # Over 60 m/s the subject is an aircraft, and nothing stands still beside it.
        moved = ctx.moved(sh["subject"], sh)
        ride = ctx.rides.get(sh["name"]) or ("smooth" if moved / max(sh["dur"], 1e-3) > 60.0 else False)
        riding = bool(ride)
        d = shotlib.drift_of(sh, ctx, riding=ride)
        mv = sh["move"]
        cls = config.MOVES.get(mv, ("?",))[0]
        rides = sh["type"] in ("pov", "shell") or moved > 0.3
        if d is None:
            st, ref = "--", "mostly sky: nothing to measure on"
        elif mv in ("lock", "float") and rides:
            st, ref = "--", "holds on a subject that is moving"
        elif mv in ("lock", "float"):
            st, ref = ("IN" if d <= 0.6 else "OUT"), "holds still"
        elif mv in ("creep", "drift", "arc", "rise") and riding:
            # a camera that travels with its machine never stands still: the sea or the street streams past it,
            # so only the top of the band is asked of the move it makes itself
            st, ref = ("IN" if d <= hi else "OUT"), f"up to {hi:.1f}, with {sh['subject']} (it rides)"
        elif mv in ("creep", "drift", "arc", "rise"):
            st, ref = ("IN" if lo * 0.6 <= d <= hi else "OUT"), f"{lo * 0.6:.1f}-{hi:.1f}"
        else:
            st, ref = "--", "follows its subject" if mv in ("pan", "ride", "track", "follow") else "a big move"
        out_n += st == "OUT"
        cam = summaries[sh["name"]]
        print(f"  {st:3s} {sh['name']:5s} {sh['type']:9s} {mv:6s} {cls:5s} {cam['lens']:5.0f} mm  {sh['dur']:5.2f} s  "
              f"{'' if d is None else f'{d:5.2f}'}  {ref}")
        cam["drift"] = None if d is None else round(d, 2)
        cam["drift_on"] = "carried" if riding else "world"
    if out_n:
        print(f"{out_n} shot(s) OUT: a slow move that races or stands still. Change its \"speed\" or its move in "
              "plan/shot_list.json. (A camera that rides its subject is measured against a world carried along "
              "with it, so the sea streaming past a ship is not counted; any other against the world held still, "
              "so what a subject does by itself in a held frame is not counted either.)")
    json.dump([old[n] for n in names if n in old], open(plan_path, "w"), indent=1)

    # ---- 4. the look
    look_name = film.get("look") or config.THEATRE_LOOK.get(film.get("theatre", "land"), "land_overcast")
    if a["look"]:
        look.apply(look_name, film, root, preview=a["preview"])
    # what its haze does at this film's distances, and what is a speck in its frame
    L = look.preset(look_name, film)
    start, depth = L["mist"]
    lost, specks, far = [], [], 0.0
    labelled = [(str(c.get("at", "")).partition(".")[0], c.get("t0", 0.0), c.get("t1", 0.0)) for c in cards
                if c.get("kind") == "label" and isinstance(c.get("at"), str)]
    for sh in built:
        for n, d, m, share in shotlib.haze_of(sh, ctx, L["mist"]):
            summaries[sh["name"]].setdefault("haze", {})[n] = dict(km=round(d / 1000, 2), mist=round(m, 2),
                                                                   share=round(share, 3))
            if sh["type"] == "shell":                     # that shot's subject is the round, mid-flight
                continue
            if m >= 0.8:
                lost.append(f"  {sh['name']} {sh['type']}: {n} is {d / 1000:.1f} km from the lens")
                far = max(far, d)
            named = any(who == n and t0 < sh["t1"] and t1 > sh["t0"] for who, t0, t1 in labelled)
            # an optic's own magnification holds its target; a label says which speck is which
            if share < 0.03 and sh["type"] != "pov" and not named:
                specks.append(f"  {sh['name']} {sh['type']}: {n} spans {share * 100:.1f} % of the frame's width")
    if lost:
        reach = int(math.ceil(far * 1.2 / 1000.0)) * 1000
        print(f"the look's haze is whole by {(start + depth) / 1000:.1f} km ({look_name}: {start:g} m + {depth:g} m), "
              "and these subjects stand past most of it, so each reads as a flat shape in the haze colour:\n"
              + "\n".join(lost) + f"\nIf they should read as machines, lengthen the haze for this film (film.json: "
              f"\"look_overrides\": {{\"mist\": [{start:g}, {reach}]}}, then build again) or bring those cameras in "
              "(\"dist\", \"lens\"). Left as it is, a far ship stays a grey shape on the horizon, which is what the eye "
              "sees at that range.")
    if specks:
        print("these subjects are under 3 % of the frame's width and carry no label, too small to read as what "
              "they are:\n" + "\n".join(specks) + "\nA longer \"lens\" or a smaller \"dist\" holds them; where the "
              "shot is there for the distance itself, give each a label card (\"kind\": \"label\", \"at\": the "
              "subject, \"shot\": this shot) so the viewer knows which is which.")
    json.dump([old[n] for n in names if n in old], open(plan_path, "w"), indent=1)

    # ---- 5. where the captions' speakers and the labels' points are on screen
    tr = tracks(plan, cards, ctx)
    json.dump(tr, open(os.path.join(root, "plan", "tracks.json"), "w"))

    # ---- 6. check the cut and save
    marks = {m.name: m for m in sc.timeline_markers}
    bad = [s["name"] for s in plan if s["name"] not in marks or marks[s["name"]].camera is None
           or marks[s["name"]].frame != s["f0"]]
    if bad and not only:
        raise SystemExit(f"build.py: no camera marker on the first frame of {', '.join(bad)}")
    sc.frame_set(1)
    os.makedirs(os.path.dirname(save), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=save)
    print(f"\nbuilt {len(built)} of {len(plan)} shots, frames 1-{sc.frame_end} at {r.fps} fps, {r.resolution_x}x"
          f"{r.resolution_y}; {len(tr)} tracked card(s); saved {os.path.relpath(save, root)}")
    print("next: run_checks.py PROJECT (the cinematic skill's checks, with this film's subjects filled in), "
          "look_check.py for the exposure, then the whole film shown in Blender for the user's OK. Nothing has been "
          "rendered.")
    if blocked:
        print(f"BUILD NOT CLEAN: {len(blocked)} camera(s) behind or inside the set ({', '.join(n for n, _ in blocked)}): "
              "saved as built, fix the plan and build again.")
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:                                   # a clear last line, and a failing exit code
        traceback.print_exc()
        print(f"BUILD FAILED: {e}")
        sys.exit(1)

"""Build a Short's cameras, look and effects from a JSON shot plan, inside your own .blend.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup PROJECT/scenes/scene.blend \
        -P $ZD/scripts/build.py -- PROJECT/plan/plan.json --save PROJECT/scenes/film.blend [--preview 0.5]

scene.blend holds your characters, props and sets and never gets a build: every build reads it and writes
film.blend, so a re-run after a plan change starts clean (the engine makes new cameras, lights, markers,
arrows and effect nodes each time; building over a built file would double them, so build.py refuses a
file that already holds a build and refuses to save over the file it opened). The plan says, shot by
shot, where the camera looks and how it moves; the engine keys it on the measured curves, binds the
cameras to timeline markers, applies the render settings and the void/lights, and adds the effects.
Example: $ZD/assets/example_plan.json; plan_shots.py drafts one from the narration. Plan schema:

{
  "look": {"era": "2026", "lights_target": [0, 0, 1.6], "floor_z": 0.0, "floor_xy": [0, 0],    # optional
           "floor_shadow": 0.37},          # optional: how dark the key's shadow is on the void floor (0..1)
  "start": 1,
  "shots": [
    {"name": "S01", "frames": 60, "target": [0, 0, 1.6] | "ObjectName", "target_frame": 1 (optional),
     "dist": 2.0, "az": 20, "el": 5, "lens": 24, "fstop": 2.8,
     "transition_in": "start|whip|cut|dissolve|jumpcut",
     "continue": false,               # true: start from the previous camera's last framing (jump-cut montage)
     "move": "crash_in|push|pull|pan|tilt|orbit" (used when "beats" is empty), "direction": "left|right|up|down",
     "whip_kind": "push|pull|pan|tilt|orbit",  # on a shot with transition_in "whip": the whip into it
     "whip_dir": "left|right|up|down", "whip_amount": 1.2,   # optional: pan/tilt frame widths, orbit degrees
     "grade": "neutral|danger",       # danger: the key light turns danger_red for the shot
     "beats": [["crash_in"], ["drift", 30], ["push", 1.4, 40, "out_quad"], ["orbit", 15, 30],
               ["pan", 0.3, 30], ["tilt", -0.2, 20, "settle"], ["hold", 6]],
     "fx": [["pulse", "ObjectName", 25], ["pulse", "Wall", 25, "danger_red"],
            ["xray", ["Casing"], 10], ["xray", ["Skin"], 0, 0.2, 8], ["xray", ["Skin"], 0, 1.0, 0],
            ["glow", "Wire", 5, 35, "X"], ["glow", "Vessel", 5, 35, "Z", 0.15, "danger_red"],
            ["arrow", [x, y, z], [x, y, z], 12], ["arrow", [x, y, z], [x, y, z], 12, {"radius": 0.002, "keep": true}]]}
  ]
}
fx frames are relative to the shot start. xray: [objects, frame, to_alpha=0, frames=8]; the value holds until
the next xray on that object, so a casing faded in one shot stays see-through through the next shots until an
xray with to_alpha 1 (frames 0 = at once, on a cut) puts it back. An arrow is gone after its shot unless
"keep"; its shaft radius defaults to 3.5 % of its length. Colours: a config.PALETTE name or hex.
A target given by name is read where the object is at the shot's first frame (or "target_frame").
If "beats" is omitted, the shot gets the measured median move for "move" (+ "direction").
A shot whose next shot has transition_in "whip" ends with whip_depart; a shot with transition_in
"whip" starts with whip_arrive (landing on its framing), in the same direction ("whip_dir"; + pans right /
tilts up). "dissolve" shots overlap the previous shot by PACING dissolve_frames in the edit (finish step),
the cameras are cut here. Cameras with a whip carry whip_in / whip_out properties (check_cameras.py skips
the first 7 / last 5 frames of those; the rest of an 11-frame whip may still be flagged as fast).
A shot of N frames is keyed on start .. start+N-1: its beats get N - 1 frames, less the whip frames in and out
(11 each, at most half the shot), and any rest becomes the slow filler drift (CameraRig.filler: 0.03 ln/s the way the
shot's last move went, eased in from its speed; before 2026-11-29 always forward, so a pull-out that eased to rest
turned round and crept back in until the cut, the Mumbai film's S21). build.py refuses beats that need more (the
shot would run long and every later cut land late; a shot without beats counts its default move), and after the
build it checks that every camera's marker sits on its plan start ("start" + the frames of the shots before it).
The count is zdstyle.timing.beat_overruns, which plan_shots.py drafts by, so its drafts fit.
Last, the cue check (zdstyle/cues.py) projects every arrow, pulse and glow through its shot's camera on its frames
and ray-casts for what hides it; a cue under half seen is printed as "CUE ..." and kept in scene["zd_cue_warnings"]
(warnings, not a refusal; "cue_check": false in the plan skips it). Arrows carry ["zd_shot"] and ["zd_cue"] so
cue_check.py can check a built film again after hand changes.
Found on the wing-fuel film (2026-11-24), guarded since:
- Whip room (zdstyle/clearance.py): a push, pull or orbit whip whose path would run into something the render shows
  (B01's default x3.63 push flew the camera into the 777's nose) is shortened to stop 15 % short of it, and printed as
  "WHIP ..."; "whip_room": false in the plan skips it. The x-rays are keyed before any camera, so a push through an
  x-rayed casing still goes through. Since the hyperloop film (2026-11-28) the path is tested on past the whip's far
  end by its end margin (the cut frame's blur, 2 x the clip start, max(0.1 m, 5 % of the way)): S07's push whip-out
  ended millimetres short of Pod_LA's skin and the clip start cut into the pod. Such a whip is shortened the same way,
  and every shortened whip stops at least its end margin short.
- A pulse is kept inside its shot: with the START shutter its rise shows from frame - 2, so a pulse on a shot's first
  frames lit the previous shot's last one (L03's last frame flashed L04's rib); it moves to the shot's frame 2 (and
  earlier when its fall would run past the cut), printed as "PULSE ...".
- The danger grade keys every void floor's channel weights with the key's colour (look.floor_follow_key): the red
  key no longer reads as "less light" on the floor, whose far part drew a dark band behind an eye-level subject.
- (25 Nov) The void floors get light of their own (look.floor_rig): the area lights stop lighting them, a sun does
  (ZD_FloorSun, shining the way the key does; or the scene's own sun), and the open floor's read, measured by a Cycles
  CPU bake, is what the floor divides by. With the area lights on it the floor sank under the horizon of every
  eye-level shot (a band 37 % darker than the void) and never quite reached the void anywhere. Printed as "FLOOR ...".
- The camera plan for frame_check: plan/frame_plan.json beside the plan (camrig's form, t0/t1 in frames / 30):
  python3 $CINE/scripts/frame_check.py renders/frames --plan plan/frame_plan.json --fps 30 ... (without it
  frame_check makes no pop checks at all).
These notes go to scene["zd_build_notes"].
"""
import json
import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zdstyle import clearance, config, cues, fx, look, templates  # noqa: E402
from zdstyle.camera import CameraRig  # noqa: E402
# the frame count shared with plan_shots.py (pure Python, in timing.py so the drafter counts the same way)
from zdstyle.timing import beat_overruns, default_beats  # noqa: E402

WHIP_SIGN = {"left": -1, "down": -1, "right": 1, "up": 1, None: 1}


def target_of(t, scene, frame):
    """A target: [x, y, z], or an object's position at `frame` (moving subjects are read where they are)."""
    if isinstance(t, str):
        keep = scene.frame_current
        scene.frame_set(int(frame))
        p = tuple(bpy.data.objects[t].matrix_world.translation)
        scene.frame_set(keep)
        return p
    return tuple(t)


def whip_amount(sh, kind):
    """Signed whip amount for the whip INTO shot `sh` (None: the engine's default)."""
    if kind in ("push", "pull"):
        return sh.get("whip_amount")
    base = sh.get("whip_amount") or {"pan": 1.2, "tilt": 1.2, "orbit": 70}[kind]
    return WHIP_SIGN.get(sh.get("whip_dir"), 1) * abs(base)


def resolved_amount(kind, amount, depart):
    """The whip amount CameraRig.whip_depart / whip_arrive use for `amount` (None: their defaults)."""
    if amount:
        return amount
    if kind == "push":
        return config.PRESETS["whip_depart"]["scale"] if depart else 2.0
    if kind == "pull":
        return 1 / config.PRESETS["whip_depart"]["scale"] if depart else 0.5
    return {"pan": 1.2, "tilt": 1.2, "orbit": 70}[kind]


def room_for(scene, r, sh_name, kind, amount, depart, frames, notes):
    """The whip amount that keeps the camera out of what it would fly into (clearance.whip_room), with a note."""
    room = clearance.whip_room(scene, r, kind, amount, depart, frames)
    if room["hit"] is None:
        return amount
    unit = "deg" if kind == "orbit" else "m"
    meets = (f"it would reach {room['hit']}" if room["gap"] < 0 else
             f"its far end would be {room['gap'] * 100:.1f} cm short of {room['hit']}, inside the "
             f"{room['end_margin']:.2f} m end margin")
    notes.append(f"WHIP {sh_name} {'out' if depart else 'in'}: {kind} {amount:.3g} -> {room['amount']:.3g}, {meets} "
                 f"({room['allowed']:.2f} of its {room['travel']:.2f} {unit} clear, stopping {room['stop']:.2f} m "
                 f"short of it)" + (": little room left, a pan whip may read better" if
                              (kind == "orbit" and abs(room["amount"]) < 10) or
                              (kind != "orbit" and abs(room["amount"] - 1) < 0.15) else ""))
    return room["amount"]


def pulse_in_shot(pf, first, last, opts):
    """The frame for a pulse wanted on `pf` that keeps its light inside its shot (first .. last). With the START shutter
    frame f shows f .. f + 0.5, so the rise is seen from pf - rise and the fall until pf + hold + fall - 1: the rise
    always stays in the shot, the fall too when the shot has room for the whole pulse."""
    t = fx.TIMING["pulse"]
    rise, hold, fall = opts.get("rise") or t["rise"], opts.get("hold") or t["hold"], opts.get("fall") or t["fall"]
    lo, hi = first + rise, last - hold - fall + 1
    return lo if hi < lo else max(lo, min(pf, hi))


def frame_plan(rigs, start):
    """The built cuts in camrig's camera_plan form, for $CINE's frame_check.py --plan PATH --fps 30: t0 and t1 are
    frames / 30 from the film's first frame (exact at --fps 30), with whip_in so it lets whip frames move."""
    return [dict(name=r.name, t0=(r.start - start) / 30.0, t1=(r.end - start + 1) / 30.0, f0=r.start, f1=r.end,
                 whip_in=bool(r.cam.get("whip_in")), whip_out=bool(r.cam.get("whip_out"))) for r in rigs]


def check_markers(plan, rigs, scene):
    """After the build: every camera's timeline marker must sit on its shot's start in the plan (plan start + the
    frames of the shots before it), or the cuts no longer land on the voice and the captions. Each camera must also
    key exactly its shot's frames, which is what catches a last shot that runs long (no marker after it moves)."""
    marks = {}
    for m in scene.timeline_markers:
        if m.camera is not None:
            marks.setdefault(m.camera.name, []).append(m.frame)
    f, off, long_ = plan.get("start", 1), [], []
    for sh, r in zip(plan["shots"], rigs):
        got = marks.get(r.cam.name, [])
        if got != [f]:
            off.append(f"{sh['name']} marker on {', '.join(map(str, got)) or 'no frame'}, plan start {f}")
        if r.end - r.start + 1 != sh["frames"]:
            long_.append(f"{sh['name']} keyed {r.end - r.start + 1} frames for its {sh['frames']}")
        f += sh["frames"]
    if off or long_:
        raise SystemExit("build off the plan: " + "; ".join(
            long_[:6] + off[:6] + ([f"{len(off)} markers off in all"] if len(off) > 6 else [])) +
            ". The cuts from there no longer land on the voice and captions: fix the plan and build again from "
            "scenes/scene.blend")


def build(plan, scene=None):
    scene = scene or bpy.context.scene
    if scene.get("zd_built"):
        raise SystemExit(f"this file already holds a build ({scene['zd_built']}): build from the scene file "
                         "without one (scenes/scene.blend -> --save scenes/film.blend); building again here "
                         "would double the cameras, lights, markers and arrows")
    lk = plan.get("look", {})
    shots = plan["shots"]
    todo = [sh["name"] for sh in shots if any(sh.get(k) == "TODO" for k in ("target", "dist", "lens"))]
    if todo:
        raise SystemExit("plan not ready: fill target / dist / lens for " + ", ".join(todo) +
                         " (plan_shots.py leaves them as TODO for the director pass)")
    over = beat_overruns(plan)
    if over:
        raise SystemExit("plan overruns its shots: " + "; ".join(
            f"{name}'s {what} need{'' if what == 'beats' else 's'} {need} frame{'s' * (need != 1)}, it has {has} "
            f"({how})" for name, need, has, what, how in over) +
            ". A shot of N frames is keyed on start .. start+N-1 and the next starts on the frame after its last key, "
            "so beats that need more would run the shot long and land every later cut late against the voice and "
            "captions: trim them to what the shot has (or give a shot without beats ones that fit), or lengthen the "
            "shot or drop a whip")
    templates.setup(scene, preview=plan.get("preview", 1.0), era=lk.get("era", "2026"),
                    target=tuple(lk.get("lights_target", (0, 0, 1.6))), lights=lk.get("lights", True),
                    floor=lk.get("floor_z"), floor_xy=tuple(lk.get("floor_xy", (0, 0))), rig_floor=False)
    rin = config.PACING["whip_ramp_in"]["median"]
    rout = config.PACING["whip_ramp_out"]["median"]
    notes = []
    # every void floor (the plan's and the scene's own) gets light of its own: suns and the world only, its open read
    # measured, the void's colour on it. Before the danger grade, which must find which floors the key still reaches.
    open_reads = look.floor_rig(scene, shadow=lk.get("floor_shadow"), frame=plan.get("start", 1))
    if open_reads:
        notes.append(f"FLOOR {len(open_reads)} void floor(s) lit by suns and the world only (look.floor_rig), open read "
                     + ", ".join(f"{n} {v:.3f}" for n, v in open_reads.items())
                     + ": the floor is the void everywhere but in shadow")
    starts, f = [], plan.get("start", 1)
    for sh in shots:                            # the overrun guard above makes these the cameras' starts
        starts.append(f)
        f += sh["frames"]
    # x-rays first, every shot: a whip's room is then measured with the casings it flies through already see-through
    for sh, s0 in zip(shots, starts):
        for e in sh.get("fx", []):
            if e[0] != "xray":
                continue
            args = list(e[1:])
            opts = args.pop() if args and isinstance(args[-1], dict) else {}
            to_a = args[2] if len(args) > 2 else 0.0
            n_fr = args[3] if len(args) > 3 else None
            fx.xray_fade([bpy.data.objects[n] for n in args[0]], s0 + args[1], frames=n_fr, to_alpha=to_a, **opts)
    room_check = plan.get("whip_room", True)
    f = plan.get("start", 1)
    rigs = []
    cue_list = []
    for k, sh in enumerate(shots):
        nxt = shots[k + 1] if k + 1 < len(shots) else None
        prev = rigs[-1] if rigs else None
        if sh.get("continue") and prev:
            ps = prev.s
            r = CameraRig(sh["name"], target=tuple(ps["target"]), dist=ps["dist"], az=ps["az"], el=ps["el"],
                          lens=ps["lens"], start=f, fstop=sh.get("fstop", prev.cam.data.dof.aperture_fstop
                                                               if prev.cam.data.dof.use_dof else None))
            r.s["yaw"], r.s["pitch"] = ps["yaw"], ps["pitch"]
            r.log.pop()
            r._key(r.frame)
            r._lead, r._step_in = prev._lead, prev._last_step()     # one move across the jump cut: its filler too
        else:
            r = CameraRig(sh["name"], target=target_of(sh["target"], scene, sh.get("target_frame", f)),
                          dist=sh.get("dist", 3.0), az=sh.get("az", 0), el=sh.get("el", 0), lens=sh.get("lens", 24),
                          start=f, fstop=sh.get("fstop"))
        kind = sh.get("whip_kind", "push")
        span = sh["frames"] - 1                 # a shot of N frames is keyed on start .. start+N-1
        used = 0
        win = 0
        if sh.get("transition_in") == "whip":
            n = win = min(rout, span // 2)
            amt = resolved_amount(kind, whip_amount(sh, kind), False)
            if room_check:
                amt = room_for(scene, r, sh["name"], kind, amt, False, (r.start, r.start + n), notes)
            r.whip_arrive(kind, amount=amt, frames=n)
            r.cam["whip_in"] = True
            used += n
        depart = nxt is not None and nxt.get("transition_in") == "whip"
        dep_n = min(rin, span // 2) if depart else 0
        for b in sh.get("beats") or default_beats(sh.get("move", "push"), span - used - dep_n, sh.get("direction")):
            name, args = b[0], b[1:]
            before = r.frame
            if name == "crash_in":
                r.crash_in(*args)
            elif name == "drift":
                r.drift(*args)
            elif name == "filler":
                r.filler(*args)
            elif name in ("push", "pull", "orbit", "crane", "pan", "tilt", "truck", "zoom_lens"):
                getattr(r, name)(*args)
            elif name == "hold":
                r.hold(*args)
            else:
                raise ValueError(f"unknown beat {name}")
            used += r.frame - before
        left = span - used - dep_n
        if left > 0:                            # never static: fill with a slow drift, the way the last move went
            r.filler(left)
        if depart:
            nk = nxt.get("whip_kind", kind)
            amt = resolved_amount(nk, whip_amount(nxt, nk), True)
            if room_check:
                amt = room_for(scene, r, sh["name"], nk, amt, True, (r.frame, r.frame + dep_n), notes)
            r.whip_depart(nk, amount=amt, frames=dep_n)
            r.cam["whip_out"] = True
        r.finish()
        last = r.start + span
        lo, hi = cues.steady(r.start, last, win, dep_n)     # cue check frames: outside the whips
        n_arrow = 0
        for e in sh.get("fx", []):
            kind_fx, args = e[0], list(e[1:])
            opts = args.pop() if args and isinstance(args[-1], dict) else {}
            if kind_fx == "pulse":
                ob = bpy.data.objects[args[0]]
                want = r.start + args[1]
                pf = pulse_in_shot(want, r.start, last, opts)
                if pf != want:
                    notes.append(f"PULSE {sh['name']} {ob.name}: frame {args[1]} -> {pf - r.start} of the shot, so its "
                                 f"{'rise' if pf > want else 'fall'} stays in the shot (the START shutter shows a pulse "
                                 f"from 2 frames before its frame to 6 after)")
                fx.highlight_pulse(ob, pf, *(args[2:3]), **opts)
                hold = opts.get("hold") or fx.TIMING["pulse"]["hold"]
                cue_list.append(cues.cue(sh["name"], "pulse", f"pulse {ob.name}", ob, r.cam,
                                         cues.check_frames(pf, pf + hold, lo, hi)))
            elif kind_fx == "xray":
                continue                        # keyed before the cameras (above)
            elif kind_fx == "glow":
                ob = bpy.data.objects[args[0]]
                fx.glow_travel(ob, r.start + args[1], r.start + args[2], *(args[3:] or ["X"]), **opts)
                cue_list.append(cues.cue(sh["name"], "glow", f"glow {ob.name}", ob, r.cam,
                                         cues.check_frames(r.start + args[1], r.start + args[2], lo, hi)))
            elif kind_fx == "arrow":
                keep = opts.pop("keep", False)
                af = r.start + args[2]
                ob = fx.arrow(args[0], args[1], af, until=None if keep else last, **opts)
                n_arrow += 1
                ob["zd_shot"], ob["zd_cue"] = sh["name"], n_arrow       # cue_check.py finds it by these
                full = af + (opts.get("pop") or fx.TIMING["arrow"]["pop"])
                cue_list.append(cues.cue(sh["name"], "arrow", f"arrow {n_arrow}", ob, r.cam,
                                         cues.check_frames(full, hi if keep else last, lo, hi)))
            else:
                raise ValueError(f"unknown fx {kind_fx}")
        rigs.append(r)
        f = r.end + 1
    key = bpy.data.objects.get("ZD_Key")
    if key is not None and any(sh.get("grade") == "danger" for sh in shots):
        normal, state = tuple(key.data.color), None
        for sh, r in zip(shots, rigs):
            want = sh.get("grade") == "danger"
            if want != state:
                fx.tint_light(key, r.start, "danger_red" if want else normal)
                # the void floors read the key's light through channel weights that follow its colour, or the red
                # key reads as less light and the far floor sinks into a dark band (the wing-fuel film's A04)
                look.floor_follow_key(scene, key, r.start, normal)
                state = want
    templates.bind_markers(rigs, scene)
    scene["zd_built"] = f"{plan.get('_path', 'plan')} at {time.strftime('%Y-%m-%d %H:%M')}"
    check_markers(plan, rigs, scene)        # after the flag: a failed check still leaves a built scene
    fp = frame_plan(rigs, plan.get("start", 1))
    scene["zd_frame_plan"] = json.dumps(fp)
    fp_path = plan.get("_frame_plan") or (os.path.join(os.path.dirname(os.path.abspath(plan["_path"])), "frame_plan.json")
                                          if plan.get("_path") else None)
    if fp_path:
        json.dump(fp, open(fp_path, "w"), indent=1)
        notes.append(f"FRAMES the cuts for frame_check: {fp_path} (frame_check.py FRAMES --plan {fp_path} --fps 30)")
    scene["zd_build_notes"] = json.dumps(notes)
    for line in notes:
        print(line)
    if plan.get("cue_check", True) and cue_list:
        # warnings, not a refusal: an arrow may slide in on a whip, a part may flash half out of frame on purpose
        scene["zd_cue_warnings"] = json.dumps([w["message"] for w in cues.check(scene, cue_list)])
    return rigs


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    plan = json.load(open(argv[0]))
    plan["_path"] = argv[0]
    save = os.path.abspath(argv[argv.index("--save") + 1]) if "--save" in argv else None
    if save and bpy.data.filepath and os.path.abspath(bpy.data.filepath) == save:
        raise SystemExit("save the build to a new file (scenes/film.blend), not over the scene it read: the scene "
                         "file must stay free of builds so the next build starts clean")
    if "--preview" in argv:
        plan["preview"] = float(argv[argv.index("--preview") + 1])
    if "--frame-plan" in argv:
        plan["_frame_plan"] = os.path.abspath(argv[argv.index("--frame-plan") + 1])
    rigs = build(plan)
    print("built", [(r.name, r.start, r.end) for r in rigs])
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=save)

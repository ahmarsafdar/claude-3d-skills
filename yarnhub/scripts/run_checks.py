#!/usr/bin/env python3
"""Run the cinematic skill's checks on the built film, with this film's names filled in (yarnhub skill).

    $PY $YH/scripts/run_checks.py PROJECT [--blend scenes/film.blend] [--shots A03,A07]
                                          [--only keys,cameras,motion,zfight,guard,framing,glitch,popin] [--no-renders]

Each check is one of the cinematic-3d-animation skill's own scripts (and one of this skill's: framing), run headless
on scenes/film.blend one after another (they read the file and save nothing). What each one printed is kept in
logs/check_<name>.log, its numbers in out/checks/, and the summary below is printed and written to
out/checks/summary.json:

  keys      key_check.py       keys that ramp or fade through a cut
  cameras   check_cameras.py   each camera frame by frame: jolts, bumps, rolls, the subject out of frame, the view
                               blocked. Run once for each group of shots that share a subject, so a tank's own hull
                               is never counted as blocking the view of it, and neither is smoke (--hero)
  motion    motion_check.py    everything that moves, followed on screen: pops, stutters, shaking
  zfight    zfight_probe.py    surfaces too close together for the depth buffer at the camera's distance (each shot's
                               frames are taken from the file's own cut markers)
  guard     render_guard.py    the render settings (--check: nothing renders)
  framing   frame_probe.py     (this skill's) what each camera holds on its first, middle and last frame, from rays
                               and the subjects' own shapes: the subject cut by the frame, gone from it, a speck
                               with no label, one object filling the frame. Nothing renders
  glitch    glitch_hunt.py     bodies inside things, gaps, voids, plain or missing materials, and a sheet per shot
                               to look at (small Workbench renders)
  popin     popin_check.py     objects that switch on or off in the middle of a shot (it renders when it finds one)

--no-renders  for when a film is rendering on this machine: glitch_hunt runs its geometry checks only and popin_check
              waits. Run the two again without the option when the render queue is free, before the user's review.
--only        some of the checks. When the user has said no glitch hunt of any kind for now, that is
              --only keys,cameras,motion,zfight,guard,framing

Flags on what the effects engine builds (FX_ and FXS_ objects) are counted apart from the rest. A round at its real
speed is FAST, a puff or a flash that appears on its event is a POP, a two-frame flash can read as a SMEAR: those are
the event, not a fault, and the report names them once as deliberate. A flag on anything else gets looked at in
Blender and fixed in the scene script or the shot plan, then this runs again. Exit status 1 when a check could not
run; flags never change it (some stay on purpose, each named in the report).
"""
import json
import os
import shutil
import subprocess
import sys
import time

CINE = os.environ.get("CINE") or os.path.expanduser("~/.claude/skills/cinematic-3d-animation")
BLENDER = (os.environ.get("BLENDER") or shutil.which("blender")
           or "/Applications/Blender.app/Contents/MacOS/Blender")
ORDER = ("keys", "cameras", "motion", "zfight", "guard", "framing", "glitch", "popin")
HERE = os.path.dirname(os.path.abspath(__file__))
NOISE = ("Blender ", "Blender quit", "Read blend", "Color management", "wrote ", "Saved", "Fra:")
FX = ("FX_", "FXS_", "FXM_")


def jload(p, default=None):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


def args():
    a = dict(project=None, blend=None, shots=None, only=None, renders=True)
    it = iter(sys.argv[1:])
    for x in it:
        if x == "--blend":
            a["blend"] = next(it)
        elif x == "--shots":
            a["shots"] = [s.strip() for s in next(it).split(",") if s.strip()]
        elif x == "--only":
            a["only"] = [s.strip() for s in next(it).split(",") if s.strip()]
        elif x == "--no-renders":
            a["renders"] = False
        elif x in ("-h", "--help"):
            print(__doc__)
            sys.exit(0)
        elif x.startswith("--"):
            sys.exit(f"run_checks.py: unknown option {x}")
        elif a["project"] is None:
            a["project"] = x
    if not a["project"]:
        sys.exit("run_checks.py: give the project folder")
    bad = [c for c in (a["only"] or []) if c not in ORDER]
    if bad:
        sys.exit(f"run_checks.py: --only {', '.join(bad)}: the checks are {', '.join(ORDER)}")
    return a


def blender(root, blend, script, rest, log, mode="w", own=False):
    """One headless run of a cinematic-skill script (own: one of this skill's); returns (exit status, seconds,
    what it printed)."""
    cmd = ["nice", "-n", "19", BLENDER, "-b", blend, "--factory-startup", "-P",
           os.path.join(HERE, script) if own else os.path.join(CINE, "scripts", script), "--", *rest]
    t0 = time.time()
    with open(log, mode) as fh:
        fh.write("$ " + " ".join(cmd) + "\n")
        fh.flush()
        rc = subprocess.run(cmd, cwd=root, stdout=fh, stderr=subprocess.STDOUT).returncode
    text = open(log, errors="replace").read()
    return rc, time.time() - t0, text


def said(text, n=3):
    """The last lines a check printed, without Blender's own."""
    lines = [l.rstrip() for l in text.splitlines()
             if l.strip() and not l.startswith("$ ") and not l.strip().startswith(NOISE)]
    return lines[-n:]


def heroes(sh):
    """The things a shot is about: its subject and whoever it looks from, to or at. Their own parts are not 'in
    the way': a lens aimed at the middle of another ship looks at a point inside her hull."""
    out = [sh["subject"]]
    for k in ("from", "to", "look"):
        v = sh.get(k)
        if isinstance(v, str) and v.partition(".")[0] not in out:
            out.append(v.partition(".")[0])
    return tuple(out)


def event_windows(root, fps):
    """{subject: [(first frame, last frame)]}: when a subject's own parts move because it fires or is struck (the
    recoil, the hull's rock, the jolt), from the events the build keyed."""
    out = {}
    for e in jload(os.path.join(root, "plan", "events_built.json"), []) or []:
        kind = e.get("kind")
        key = e.get("gun") if kind in ("fire", "burst") else e.get("target") if kind == "hit" else None
        if isinstance(key, str):
            f = 1 + int(round(float(e.get("t", 0.0)) * fps))
            out.setdefault(key.partition(".")[0], []).append((f - 1, f + int((2.8 if kind == "hit" else 1.7) * fps)))
    return out


def is_event(flag, windows):
    """A motion flag that is the event itself: every point it lists is an effect object, or a part of a subject
    on the frames it fires or is struck."""
    pts = [w.get("point", "") for w in flag.get("worst", [])]
    a = int(flag.get("frame", 0))
    b = a + int(flag.get("frames", 1)) - 1
    for p in pts:
        if p.startswith(FX):
            continue
        if not any(p.startswith(name + "_") and any(f0 <= b and a <= f1 for f0, f1 in spans)
                   for name, spans in windows.items()):
            return False
    return bool(pts)


def main():
    a = args()
    root = os.path.abspath(os.path.expanduser(a["project"]))
    film = jload(os.path.join(root, "film.json"), {})
    plan = jload(os.path.join(root, "plan", "shots.json"))
    if not plan:
        sys.exit("run_checks.py: no plan/shots.json here: plan and build the film first")
    blend = a["blend"] or film.get("blend", "scenes/film.blend")
    blend = blend if os.path.isabs(blend) else os.path.join(root, blend)
    if not os.path.exists(blend):
        sys.exit(f"run_checks.py: no {blend}: run build.py first")
    if not os.path.isdir(os.path.join(CINE, "scripts")):
        sys.exit(f"run_checks.py: the cinematic-3d-animation skill is not at {CINE} (set CINE to its folder)")
    names = [s["name"] for s in plan]
    shots = a["shots"]
    if shots:
        missing = [n for n in shots if n not in names]
        if missing:
            sys.exit(f"run_checks.py: --shots {', '.join(missing)}: not in the plan")
    todo = [c for c in ORDER if not a["only"] or c in a["only"]]
    out = os.path.join(root, "out", "checks")
    logs = os.path.join(root, "logs")
    os.makedirs(out, exist_ok=True)
    os.makedirs(logs, exist_ok=True)
    res, failed = {}, []
    print(f"checks on {os.path.relpath(blend, root)}" + (f", shots {', '.join(shots)}" if shots else "")
          + ("" if a["renders"] else " (no renders: a film is rendering)"))

    def done(name, rc, secs, text, line, **more):
        crashed = "Traceback (most recent call last)" in text
        res[name] = dict(ran=True, seconds=round(secs, 1), exit=rc, crashed=crashed,
                         log=os.path.relpath(os.path.join(logs, f"check_{name}.log"), root), **more)
        if crashed:
            failed.append(name)
        print(f"\n{name:8s} {'COULD NOT RUN (see the log)' if crashed else line}   [{secs:.0f} s]")
        for l in said(text):
            print("           " + l[:230])

    if "keys" in todo:
        p = os.path.join(out, "keys.json")
        rc, secs, text = blender(root, blend, "key_check.py",
                                 ["--plan", os.path.join(root, "renders", "camera_plan.json"), "--out", p],
                                 os.path.join(logs, "check_keys.log"))
        found = jload(p, [])
        marked = [r for r in found if r.get("flag")]
        fx_n = sum(1 for r in marked if str(r.get("owner", "")).startswith(FX))
        done("keys", rc, secs, text, f"{len(marked)} marked !! ({fx_n} on effect objects), {len(found)} listed",
             flags=len(marked), flags_on_effects=fx_n)

    if "cameras" in todo:
        groups = {}
        for s in plan:
            if not shots or s["name"] in shots:
                groups.setdefault(heroes(s), []).append(s["name"])
        log = os.path.join(logs, "check_cameras.log")
        open(log, "w").close()
        merged, rc_all, secs_all, text_all = {}, 0, 0.0, ""
        for i, (hs, ns) in enumerate(groups.items()):
            part = os.path.join(out, f"qc_part{i}.json")
            rc, secs, text = blender(root, blend, "check_cameras.py",
                                     [part, "--hero", ",".join(hs + ("FX",)), *ns], log, "a")
            rc_all, secs_all, text_all = max(rc_all, rc), secs_all + secs, text
            for row in jload(part, []) or []:
                merged[row["name"]] = dict(row, hero=list(hs))
            if os.path.exists(part):
                os.remove(part)
        rows = [merged[n] for n in names if n in merged]
        json.dump(rows, open(os.path.join(out, "qc.json"), "w"), indent=1)
        flagged = [(r["name"], r["flags"]) for r in rows if r.get("flags")]
        lost = [n for ns in groups.values() for n in ns if n not in merged]
        done("cameras", rc_all, secs_all, text_all if lost else "",
             f"{len(flagged)} of {len(rows)} shot(s) flagged" + (f"; NOT CHECKED: {', '.join(lost)}" if lost else ""),
             flags=len(flagged), shots=len(rows), not_checked=lost)
        for n, fl in flagged:
            print(f"           !! {n}: {'; '.join(fl)}"[:230])
        if lost:
            failed.append("cameras")

    if "motion" in todo:
        p = os.path.join(out, "motion.json")
        rc, secs, text = blender(root, blend, "motion_check.py", [p, *(shots or [])],
                                 os.path.join(logs, "check_motion.log"))
        rows = jload(p, []) or []
        windows = event_windows(root, float(film.get("fps", 25)))
        fx_f, other = [], []
        for r in rows:
            for f in r.get("flags", []):
                (fx_f if is_event(f, windows) else other).append((r["name"], f))
        done("motion", rc, secs, text if not rows else "",
             f"{len(other)} flag(s) to look at, {len(fx_f)} that are an event itself (a round, a flash, smoke "
             "appearing, a gun's recoil: deliberate)", flags=len(other), flags_on_effects=len(fx_f))
        for n, f in other[:16]:
            w = (f.get("worst") or [{}])[0]
            print(f"           !! {n} {f.get('kind')} f{f.get('frame')} x{f.get('frames', 1)}: "
                  f"{w.get('point', '?')} {w.get('px', '?')} px ({f.get('points', '?')} point(s))"[:230])
        if len(other) > 16:
            print(f"           ... and {len(other) - 16} more in out/checks/motion.json")
        kinds = {}
        for _, f in fx_f:
            kinds[f.get("kind")] = kinds.get(f.get("kind"), 0) + 1
        if kinds:
            print("           on effects: " + ", ".join(f"{v} {k}" for k, v in sorted(kinds.items())))

    if "zfight" in todo:
        p = os.path.join(out, "zfight.json")
        # Each shot's last frame from the file's own cut markers (one on every cut here), right at any frame rate: a
        # plan file that is not there sends the probe to them. Copies of the probe from before 2026-12-06 (the
        # cinematic skill packed elsewhere) read plan/shots.json at 30 frames a second, wrong on a 25 fps film.
        rest = ([",".join(shots)] if shots else []) + ["--out", p, "--plan", os.path.join(out, "(the cut markers)")]
        rc, secs, text = blender(root, blend, "zfight_probe.py", rest, os.path.join(logs, "check_zfight.log"))
        rows = jload(p, []) or []
        look, smoke = [], 0
        for r in rows:
            for k in r.get("risks", []):
                if str(k.get("front", "")).startswith(FX) or str(k.get("behind", "")).startswith(FX):
                    smoke += 1                         # a puff, a flash or a spark where it meets a hull or another
                                                       # puff: they cross, they are not two layers of one surface
                else:
                    look.append((r.get("shot"), k))
        likely = sum(1 for _, k in look if k.get("likely"))
        done("zfight", rc, secs, text if not rows else "",
             f"{len(look)} place(s) to look at in {len({n for n, _ in look})} shot(s) ({likely} LIKELY to z-fight); "
             f"{smoke} more where an effect or its stand-in smoke crosses something (deliberate)", likely=likely,
             risk=len(look) - likely, on_effects=smoke)
        for n, k in look[:12]:
            print(f"           !! {n} f{k.get('frame')} {'LIKELY' if k.get('likely') else 'RISK'}: {k.get('front')} over "
                  f"{k.get('behind')}, {k.get('dist')} m away, gap {k.get('gap_cm')} cm against a depth step of "
                  f"{k.get('step_cm')} cm"[:230])

    if "guard" in todo:
        rc, secs, text = blender(root, blend, "render_guard.py", ["--check"], os.path.join(logs, "check_guard.log"))
        done("guard", rc, secs, text, "render settings: " + ("STOP: fix what it names" if rc else "nothing it stops on"),
             stops=bool(rc))

    if "framing" in todo:
        p = os.path.join(out, "framing.json")
        rest = [root] + (["--shots", ",".join(shots)] if shots else []) + ["--out", p]
        rc, secs, text = blender(root, blend, "frame_probe.py", rest, os.path.join(logs, "check_framing.log"), own=True)
        rows = jload(p, []) or []
        fl = [(r["shot"], f) for r in rows for f in r.get("flags", []) if f["kind"] != "VEIL"]
        veils = [(r["shot"], f) for r in rows for f in r.get("flags", []) if f["kind"] == "VEIL"]
        kinds = {}
        for _, f in fl:
            kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
        done("framing", rc, secs, text if not rows else "",
             f"{len({n for n, _ in fl})} of {len(rows)} shot(s) with a question"
             + (" (" + ", ".join(f"{v} {k}" for k, v in sorted(kinds.items())) + ")" if kinds else "")
             + (f"; {len({n for n, _ in veils})} more where stand-in smoke lies over the frame (the gun's own "
                "smoke: right as a ride leaves it, a question where it hides what the shot is for)" if veils else "")
             + "; the whole table is in logs/check_framing.log", flags=len({n for n, _ in fl}),
             flags_on_effects=len({n for n, _ in veils}), shots=len(rows))
        shown = set()
        for n, f in fl + veils:
            if (n, f["kind"]) in shown:                # once a shot and kind: the log has every frame
                continue
            shown.add((n, f["kind"]))
            where = ", ".join(dict.fromkeys(g["at"] for m, g in fl + veils if m == n and g["kind"] == f["kind"]))
            mark = "  " if f["kind"] == "VEIL" else "!!"
            print(f"           {mark} {n} {f['kind']} ({where} frame): {f['text']}"[:230])

    if "glitch" in todo:
        d = os.path.join(out, "glitch")
        rest = [d] + (["--shots", ",".join(shots)] if shots else []) + ([] if a["renders"] else ["--no-renders"])
        rc, secs, text = blender(root, blend, "glitch_hunt.py", rest, os.path.join(logs, "check_glitch.log"))
        rep = jload(os.path.join(d, "glitches.json"), {}) or {}
        faults = [(s["id"], r) for s in rep.get("shots", []) for r in s.get("flags", []) if r.get("faults")]
        fx_n = sum(1 for _, r in faults if str(r.get("what", "")).startswith(FX) or str(r.get("other", "")).startswith(FX))
        done("glitch", rc, secs, text if not rep else "",
             f"{len(faults)} fault(s) in view ({fx_n} on effect objects)"
             + ("" if a["renders"] else "; geometry only: INSIDE, VOID, PLAIN, NOMAT and the sheets wait for a free "
                                        "render queue"),
             flags=len(faults), flags_on_effects=fx_n, geometry_only=not a["renders"])
        shown = [l for l in text.splitlines() if l.startswith("!! ") and ": FX" not in l and " from FX" not in l]
        for l in shown[:16]:
            print("           " + l[:230])
        if len(shown) > 16:
            print(f"           ... and {len(shown) - 16} more in logs/check_glitch.log")
        if a["renders"] and os.path.isdir(os.path.join(d, "sheets")):
            print(f"           look at every sheet in {os.path.relpath(os.path.join(d, 'sheets'), root)}")

    if "popin" in todo:
        if not a["renders"]:
            res["popin"] = dict(ran=False, why="renders: waits for a free render queue")
            print("\npopin    not run (it renders): run it without --no-renders when the render queue is free")
        else:
            d = os.path.join(out, "popin")
            rest = [d] + (["--shots", ",".join(shots)] if shots else [])
            rc, secs, text = blender(root, blend, "popin_check.py", rest, os.path.join(logs, "check_popin.log"))
            rep = jload(os.path.join(d, "popins.json"), {}) or {}
            done("popin", rc, secs, text if not rep else "",
                 f"{rep.get('flagged', '?')} flagged of {len(rep.get('events', []))} switch(es) inside shots",
                 flags=rep.get("flagged"))
            for l in [l for l in text.splitlines() if l.startswith("!! ")][:12]:
                print("           " + l[:230])

    json.dump(dict(blend=os.path.relpath(blend, root), shots=shots, renders=a["renders"], checks=res),
              open(os.path.join(out, "summary.json"), "w"), indent=1)
    open_flags = sum(int(v.get("flags") or 0) - int(v.get("flags_on_effects") or 0) for k, v in res.items()
                     if k in ("keys", "glitch")) + sum(int(res.get(k, {}).get("flags") or 0)
                                                     for k in ("cameras", "motion", "framing", "popin"))
    open_flags += res.get("zfight", {}).get("likely", 0) + res.get("zfight", {}).get("risk", 0)
    waits = [k for k in ORDER if k in todo and not res.get(k, {}).get("ran", False)]
    if not a["renders"] and "glitch" in res:
        waits.append("glitch (sheets and render checks)")
    print(f"\n{len([v for v in res.values() if v.get('ran')])} check(s) ran; {open_flags} flag(s) to look at outside "
          f"the effects" + ("; render settings STOP" if res.get("guard", {}).get("stops") else "")
          + (f"; still to run: {', '.join(waits)}" if waits else "")
          + f". Logs in logs/check_*.log, numbers in out/checks/.")
    if failed:
        print("COULD NOT RUN: " + ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()

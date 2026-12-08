"""For each cut whose whip shows the empty world past a set's edge (whip_void_scan.py's flags), find a whip that
doesn't: the same whip smaller, then the other directions, then a push. Proposes whip_kind / whip_dir / whip_amount per
cut; nothing is saved but the proposal (and, with --write, a plan with it applied).

    blender -b PROJECT/scenes/scene.blend --factory-startup -P $ZD/scripts/whip_void_fix.py -- PROJECT/plan/plan.json \\
        (--scan PROJECT/checks/whip_void.json | --cuts S02,S07) [--out PROJECT/checks/whip_void_fix.json] \\
        [--write PROJECT/plan/plan_voidfix.json] [--cands '{"S07": [["pan", "left", 0.8], ["cut"]]}']
    # a film whose cameras a project script builds in place (a multi-scene camera pass): open the built film and
    blender -b FILM.blend --factory-startup -P $ZD/scripts/whip_void_fix.py -- PLAN.json --cuts B01,C03 \\
        --builder tools/build_cameras.py [--builder-args "--scenes 03,04"]

A cut is named by the shot it whips INTO: its plan entry holds the whip (whip_kind, whip_dir, whip_amount), keyed as the
previous shot's whip-out and its own whip-in. Each round builds the film in memory with every pending cut on its next
candidate (build.py's build() from the scene file, reopened each round, cue check off and the floors' light bake
skipped: neither moves a camera; or --builder, run with -- ROUND_PLAN [builder args] on the open file, replacing its
cameras), then measures the whip-out and the whip-in of each cut against each shot's steady frames (zdstyle/voids.py).
A candidate passes when both show at most 3 % of the picture more empty world than their shots' steady frames; a cut
keeps its first passing candidate. Candidates, in order (voids.candidates):
  pan / tilt: the same at 0.8, 0.6, 0.45 of its amount; the opposite direction, then the other axis, at its amount,
              then at 0.6 of it; then a push (default, then x1.6);
  orbit:      the same at 0.7, 0.5, 0.3; the other way at its amount and half; pans and tilts at 1.2 and 0.72; a push;
  push/pull:  the same nearer x1 (in log space; a default push first at x2, a smaller departure than the default
              x3.63); pans and tilts at 1.2 and 0.72 (a pull then ends on a push).
--cands replaces a cut's list (["cut"] is a hard cut). A last round builds every choice together and measures each
fixed cut again. Whips built by build.py still pass whip_room, so a push may come out shortened: read its WHIP line.
Then rebuild the film from the written plan and run whip_void_scan.py and cam_clearance.py again; look at the new whips
in the review (a smaller whip is a smaller whip: if one reads too tame, a hard cut or a new framing may serve better).
"""
import copy
import json
import os
import runpy
import shlex
import shutil
import sys
import tempfile
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as zb  # noqa: E402
from zdstyle import look, voids  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
PLAN_PATH = os.path.abspath(argv[0])
opt = {argv[i][2:]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith("--")}
TOL = float(opt.get("tol", voids.TOL))
BUILDER = os.path.abspath(opt["builder"]) if "builder" in opt else None
BUILDER_ARGS = shlex.split(opt.get("builder-args", ""))
SRC = bpy.data.filepath
plan = json.load(open(PLAN_PATH))
names = [s["name"] for s in plan["shots"]]

if not BUILDER and any(sc.get("zd_built") for sc in bpy.data.scenes):
    raise SystemExit("whip_void_fix: this file already holds a build; open the scene file build.py reads "
                     "(scenes/scene.blend): each round builds the film from it in memory. (A film whose cameras a "
                     "project script builds in place: open the film and pass --builder SCRIPT.)")
if "cuts" in opt:
    CUTS = [c for c in opt["cuts"].split(",") if c]
elif "scan" in opt:
    CUTS = json.load(open(opt["scan"]))["cuts"]
else:
    raise SystemExit("whip_void_fix: name the cuts (--cuts S02,S07) or give whip_void_scan.py's --json (--scan X)")
for c in CUTS:
    if c not in names or names.index(c) == 0:
        raise SystemExit(f"whip_void_fix: {c} is not a shot after the first in {PLAN_PATH}")
EXTRA = json.loads(opt["cands"]) if "cands" in opt else {}


def pad(c):
    c = list(c) + [None] * (3 - len(c))
    return tuple(c[:3])


def current(sh):
    return (sh.get("whip_kind", "push"), sh.get("whip_dir"), sh.get("whip_amount"))


def text(c):
    if c is None:
        return "nothing found"
    if c[0] == "cut":
        return "a hard cut"
    k, d, a = c
    if k in ("push", "pull"):
        return f"{k} " + (f"x{a:g}" if a else "(default)")
    return " ".join(x for x in (k, d, f"{abs(a):g}" if a else "(default)") if x)


def apply(q, name, c):
    s = q["shots"][names.index(name)]
    for k in ("whip_kind", "whip_dir", "whip_amount"):
        s.pop(k, None)
    if c[0] == "cut":
        s["transition_in"] = "cut"
        return
    s["transition_in"] = "whip"
    s["whip_kind"] = c[0]
    if c[1] and c[0] in ("pan", "tilt", "orbit"):
        s["whip_dir"] = c[1]
    if c[2] is not None:
        s["whip_amount"] = c[2]


TMP = tempfile.mkdtemp(prefix="whip_void_fix_")
_floor_rig = look.floor_rig


def build_round(q):
    """The film built from plan q, in memory; its shots (voids.find_shots)."""
    if BUILDER:
        path = os.path.join(TMP, "plan_round.json")
        json.dump(q, open(path, "w"), indent=1)
        keep = sys.argv
        sys.argv = [keep[0], "--", path] + BUILDER_ARGS
        try:
            runpy.run_path(BUILDER, run_name="__main__")
        finally:
            sys.argv = keep
    else:
        bpy.ops.wm.open_mainfile(filepath=SRC)
        q = dict(q, cue_check=False)
        q.pop("_path", None)                    # no frame_plan.json written
        look.floor_rig = lambda *a, **k: {}     # light only: no camera moves with it, and the bake is slow
        try:
            zb.build(q)
        finally:
            look.floor_rig = _floor_rig
    return {s["name"]: s for s in voids.find_shots(q)}


def judge(found, cuts):
    """{cut: (departure, arrival)}: how much more of the picture the previous shot's whip-out and the cut's whip-in
    show as empty world than their shots' steady frames (0 where there is no whip)."""
    want = {}
    for c in cuts:
        prev = names[names.index(c) - 1]
        for n, side in ((prev, "out"), (c, "in")):
            if n not in found:
                raise SystemExit(f"whip_void_fix: no camera for {n} in the built film")
            want.setdefault(n, set()).add(side)
    res = voids.measure([found[n] for n in want], {n: tuple(s) for n, s in want.items()})
    out = {}
    for c in cuts:
        prev = names[names.index(c) - 1]
        d = max((v for _f, _s, v in res[prev]["out"]), default=res[prev]["steady"]) - res[prev]["steady"]
        a = max((v for _f, _s, v in res[c]["in"]), default=res[c]["steady"]) - res[c]["steady"]
        out[c] = (d, a)
    return out


t0 = time.time()
state = {}
for c in CUTS:
    sh = plan["shots"][names.index(c)]
    cands = [pad(x) for x in EXTRA[c]] if c in EXTRA else voids.candidates(*current(sh))
    state[c] = dict(i=0, cands=cands, done=None, tried=[], was=current(sh) if sh.get("transition_in") == "whip"
                    else (sh.get("transition_in", "cut"), None, None))
rnd = 0
while True:
    pending = [c for c, v in state.items() if v["done"] is None and v["i"] < len(v["cands"])]
    if not pending:
        break
    q = copy.deepcopy(plan)
    for c, v in state.items():
        if v["done"] is not None:
            apply(q, c, v["done"])
        elif c in pending:
            apply(q, c, v["cands"][v["i"]])
    got = judge(build_round(q), pending)
    for c in pending:
        v = state[c]
        cand = v["cands"][v["i"]]
        dep, arr = got[c]
        ok = dep <= TOL and arr <= TOL
        v["tried"].append(dict(cand=list(cand), text=text(cand), departure=round(dep, 3), arrival=round(arr, 3), ok=ok))
        print(f"VOIDFIX round {rnd} {names[names.index(c) - 1]} -> {c} {text(cand)}: departure +{dep:.0%}, "
              f"arrival +{arr:.0%} {'OK' if ok else 'no'}", flush=True)
        if ok:
            v["done"] = cand
        else:
            v["i"] += 1
    rnd += 1

# every choice together, measured again (neighbouring cuts share a shot)
chosen = [c for c, v in state.items() if v["done"] is not None]
final = {}
if chosen:
    q = copy.deepcopy(plan)
    for c in chosen:
        apply(q, c, state[c]["done"])
    final = judge(build_round(q), chosen)
result = {}
for c, v in state.items():
    f = final.get(c)
    result[c] = dict(was=list(v["was"]), was_text=text(v["was"]) if v["was"][0] != "cut" else "a hard cut",
                     choice=list(v["done"]) if v["done"] else None, choice_text=text(v["done"]),
                     final=dict(departure=round(f[0], 3), arrival=round(f[1], 3), ok=f[0] <= TOL and f[1] <= TOL)
                     if f else None, tried=v["tried"])
    tail = (f" (together: departure +{f[0]:.0%}, arrival +{f[1]:.0%}{'' if f[0] <= TOL and f[1] <= TOL else ', NOT OK'})"
            if f else f": none of {len(v['cands'])} candidates keeps the set in the picture; try --cands (a hard cut "
                      f"[\"cut\"], another whip) or reframe the shots")
    print(f"VOIDFIX RESULT {c}: {result[c]['was_text']} -> {text(v['done'])}{tail}", flush=True)
print(f"VOIDFIX DONE {len(chosen)} of {len(state)} cuts fixed in {rnd + bool(chosen)} builds, {time.time() - t0:.0f} s",
      flush=True)
if "out" in opt:
    json.dump(dict(plan=PLAN_PATH, tol=TOL, cuts=result), open(opt["out"], "w"), indent=1)
if "write" in opt and chosen:
    dest = os.path.abspath(opt["write"])
    if dest == PLAN_PATH:
        base = os.path.join(os.path.dirname(PLAN_PATH), "plan_before_whip_void_fix")
        bak, n = base + ".json", 1
        while os.path.exists(bak):
            bak, n = f"{base}_{n}.json", n + 1
        shutil.copy2(PLAN_PATH, bak)
        print(f"VOIDFIX plan kept as {bak}", flush=True)
    q = copy.deepcopy(plan)
    stamp = time.strftime("%Y-%m-%d %H:%M")
    for c in chosen:
        apply(q, c, state[c]["done"])
        q["shots"][names.index(c)]["whip_void_fix"] = (f"{result[c]['was_text']} -> {text(state[c]['done'])} "
                                                       f"(whip_void_fix.py, {stamp})")
    json.dump(q, open(dest, "w"), indent=1)
    print(f"VOIDFIX wrote {dest}: rebuild from it, then whip_void_scan.py and cam_clearance.py again", flush=True)
shutil.rmtree(TMP, ignore_errors=True)

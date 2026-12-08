#!/usr/bin/env python3
"""Does plan_shots.py draft only shots build.py accepts?

    python3 $ZD/scripts/tests/test_plan_shots.py          (pure Python, no packages needed)

build.py refuses a shot whose beats (or, without beats, its default move) need more frames than the shot has
between its whips: zdstyle.timing.beat_overruns, the count build.py itself runs. On synthetic narrations
(~173 wpm, pauses after sentences and commas), both families, several seeds:
1. drafts fit: every draft passes beat_overruns; the hook is a crash-in of at least 30 frames; every cut sits on its
   phrase start's frame or one frame earlier, and the frames are exactly what the rule gives when re-applied here
   from the cut times (left to right, a shot whipped in and out with an odd length of 23 frames or fewer ends a
   frame earlier); some cuts did move, so the rule was exercised
2. the count still flags both overruns at their edges (a 21-frame shot whipped in and out, a 29-frame crash-in
   hook with a whip out) and passes a frame later (22, 30), so check 1 can't pass on a count that finds nothing
3. plan_shots.py writes that same plan (plan.json, captions.json, SHOTS.md in a temporary project)
4. build.py imports the count from zdstyle.timing and keeps no copy of its own
5. a narration shorter than the crash-in drafts a push hook instead
"""
import ast
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)                         # scripts/ holds zdstyle and plan_shots.py
from zdstyle import config, timing  # noqa: E402
import plan_shots  # noqa: E402

FPS = config.FPS_REAL
VOCAB = ["the", "of", "a", "to", "and", "in", "your", "blood", "magnet", "metal", "pulls", "heart", "pressure",
         "water", "turns", "cells", "fire", "inside", "every", "second", "body", "rope", "boat", "sinks", "air"]


def narration(i):
    """A synthetic narration: [(onset_s, word)], 25-50 s, sentences of 4-16 words, ~173 words a minute."""
    rnd = random.Random(1000 + i)
    words, t, length = [], rnd.uniform(0.0, 0.3), rnd.uniform(25, 50)
    while t < length:
        n = rnd.randint(4, 16)
        for j in range(n):
            w = rnd.choice(VOCAB)
            w = w.capitalize() if j == 0 else w
            if j == n - 1:
                w += rnd.choice(".!?.")
            elif rnd.random() < 0.08:
                w += ","
            words.append((round(t, 3), w))
            t += rnd.uniform(0.18, 0.48) + (rnd.uniform(0.05, 0.25) if w.endswith(",") else 0)
        t += rnd.uniform(0.1, 0.6)
    return words


def rule_frames(plan):
    """The frames the rule gives, from the cut times alone: each shot from its t0's frame to the next one's, then
    left to right a shot whipped in and out with an odd length of 23 frames or fewer gives its last frame to the
    next shot."""
    sh = plan["shots"]
    starts = [int(round(s["t0"] * FPS)) for s in sh] + [sum(s["frames"] for s in sh)]
    fr = [b - a for a, b in zip(starts, starts[1:])]
    tr = [s["transition_in"] for s in sh]
    for k in range(1, len(fr) - 1):
        if tr[k] == "whip" and tr[k + 1] == "whip" and fr[k] % 2 == 1 and fr[k] <= 23:
            fr[k] -= 1
            fr[k + 1] += 1
    return fr


def check_drafts():
    drafts = shots = moved = whips = 0
    bad = []
    for i in range(40):
        words = narration(i)
        for family in ("explainer", "story"):
            for seed in range(1, 6):
                try:
                    plan = plan_shots.draft(words, family, seed=seed)[0]
                except RuntimeError as e:          # shot_plan's own last check: it won't write a refused draft
                    drafts += 1
                    bad.append(f"narration {i} {family} seed {seed}: {e}")
                    continue
                sh = plan["shots"]
                drafts += 1
                shots += len(sh)
                whips += sum(s["transition_in"] == "whip" for s in sh)
                over = timing.beat_overruns(plan)
                f, offs = 0, []
                for s in sh:
                    offs.append(f - int(round(s["t0"] * FPS)))
                    f += s["frames"]
                moved += sum(o == -1 for o in offs)
                why = []
                if over:
                    why.append(f"refused {over[:2]}")
                if len(sh) > 1 and (sh[0]["move"] != "crash_in" or sh[0]["frames"] < 30):
                    why.append(f"hook: {sh[0]['move']} over {sh[0]['frames']} frames")
                if any(o not in (0, -1) for o in offs):
                    why.append(f"cuts off their phrase starts by {sorted(set(offs))}")
                if rule_frames(plan) != [s["frames"] for s in sh]:
                    why.append("frames differ from the rule")
                if why:
                    bad.append(f"narration {i} {family} seed {seed}: " + "; ".join(why))
    ok = not bad and moved > 0
    print(f"{'PASS' if ok else 'FAIL'} drafts fit       {drafts} drafts, {shots} shots ({whips / shots:.0%} whipped "
          f"into): {len(bad)} wrong, {moved} cuts a frame earlier by the rule" + (f"; first: {bad[0]}" if bad else ""))
    return ok, dict(drafts=drafts, shots=shots, wrong=len(bad), moved_cuts=moved, first_wrong=bad[:3])


def check_count_edges():
    def plan(*shots):
        return dict(shots=[dict(name=n, frames=f, transition_in=t, move=m) for n, f, t, m in shots])
    got = {
        "21 whipped": timing.beat_overruns(plan(("A", 40, "start", "push"), ("B", 21, "whip", "push"),
                                                ("C", 40, "whip", "pull"))),
        "22 whipped": timing.beat_overruns(plan(("A", 40, "start", "push"), ("B", 22, "whip", "push"),
                                                ("C", 40, "whip", "pull"))),
        "hook 29": timing.beat_overruns(plan(("H", 29, "start", "crash_in"), ("N", 40, "whip", "push"))),
        "hook 30": timing.beat_overruns(plan(("H", 30, "start", "crash_in"), ("N", 40, "whip", "push"))),
    }
    ok = ([o[:3] for o in got["21 whipped"]] == [("B", 1, 0)] and got["22 whipped"] == []
          and [o[:3] for o in got["hook 29"]] == [("H", 18, 17)] and got["hook 30"] == [])
    print(f"{'PASS' if ok else 'FAIL'} count edges      " +
          "; ".join(f"{k}: {[o[:3] for o in v] or 'fits'}" for k, v in got.items()))
    return ok, {k: [list(o) for o in v] for k, v in got.items()}


def check_cli():
    tmp = tempfile.mkdtemp(prefix="zd_plantest_")
    words = narration(7)
    wpath = os.path.join(tmp, "words.json")
    json.dump([[t, w] for t, w in words], open(wpath, "w"))
    proj = os.path.join(tmp, "proj")
    r = subprocess.run([sys.executable, "-I", os.path.join(SCRIPTS, "plan_shots.py"), wpath, proj,
                        "--family", "story", "--seed", "3"], capture_output=True, text=True)
    pdir = os.path.join(proj, "plan")
    written = json.load(open(os.path.join(pdir, "plan.json"))) if r.returncode == 0 else None
    want = json.loads(json.dumps(plan_shots.draft(words, "story", seed=3)[0]))
    caps = json.load(open(os.path.join(pdir, "captions.json"))) if r.returncode == 0 else []
    ok = (r.returncode == 0 and written == want and timing.beat_overruns(written) == [] and len(caps) > 0
          and os.path.getsize(os.path.join(pdir, "SHOTS.md")) > 0)
    print(f"{'PASS' if ok else 'FAIL'} plan_shots.py    exit {r.returncode}, plan.json "
          f"{'is the draft' if written == want else 'differs from the draft'}, "
          f"{len(written['shots']) if written else 0} shots, {len(caps)} captions" +
          ("" if r.returncode == 0 else f": {r.stderr.strip()[-300:]}"))
    return ok, dict(exit=r.returncode, same=written == want, captions=len(caps))


def check_build_imports():
    tree = ast.parse(open(os.path.join(SCRIPTS, "build.py")).read())
    own = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)} & {"beat_overruns", "default_beats",
                                                                          "beat_frames"}
    imported = {a.name for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "zdstyle.timing"
                for a in n.names}
    ok = not own and {"beat_overruns", "default_beats"} <= imported
    print(f"{'PASS' if ok else 'FAIL'} one count        build.py imports {sorted(imported) or 'nothing'} from "
          f"zdstyle.timing, defines {sorted(own) or 'no copy'}")
    return ok, dict(imported=sorted(imported), own=sorted(own))


def check_tiny_narration():
    plan = plan_shots.draft([(0.0, "Look.")], "explainer")[0]
    sh = plan["shots"]
    ok = len(sh) == 1 and sh[0]["move"] == "push" and timing.beat_overruns(plan) == []
    print(f"{'PASS' if ok else 'FAIL'} tiny narration   {len(sh)} shot of {sh[0]['frames']} frames, hook move "
          f"{sh[0]['move']}, refused: {timing.beat_overruns(plan) or 'no'}")
    return ok, dict(frames=sh[0]["frames"], move=sh[0]["move"])


def main():
    ok_all, rows = True, {}
    for name, fn in [("drafts", check_drafts), ("count_edges", check_count_edges), ("cli", check_cli),
                     ("one_count", check_build_imports), ("tiny", check_tiny_narration)]:
        ok, row = fn()
        ok_all &= ok
        rows[name] = dict(row, ok=ok)
    if "--json" in sys.argv:
        json.dump(rows, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    print("ALL PASS" if ok_all else "SOME FAILED")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())

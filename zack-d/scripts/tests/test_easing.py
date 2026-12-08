#!/usr/bin/env python3
"""Do the engine's named easings reproduce the measured camera moves?

    python3 $ZD/scripts/tests/test_easing.py          (pure Python, no packages needed)

For each measured move (tests/data/curves/*.json, measured on the reference Shorts) the engine preset's per-frame increments are
compared with the measured per-frame increments of the same component:
  progress RMSE   normalised cumulative curve, engine vs measured (pass < 0.03)
  total error     engine total vs measured total (pass within 5 %)

Then the crash-in's landing (the Padma film, 2026-11-27: every crash-in stood still a frame, then its settle drift
snapped back). Per-frame steps in ln magnification, the crash-in preset then the move after it; the speed jump at the
hand-over must be no bigger than the biggest change between steps inside either move (its second half / the next move's
first steps). The settle drift and a pull whip get the curve as measured, which lands moving back (and the old at-rest
landing into the drift must fail, 1.8x); a hold, the 0.03 ln/s filler drift, a push whip and an orbit get the at-rest
landing, which never steps back.

Then the filler drift (the Mumbai film, 2026-11-29: a pull-out that eased to rest turned round and crept back in until
the cut, because the leftover frames always drifted forward). After each move, the filler must go the way that move
went (easing.lead_after, then easing.filler_steps from the move's last step): no step against it, ending at the filler's
own rate, and the same hand-over rule as the crash-in. The old filler (+0.03 ln/s at once) after the Mumbai film's S21
pull must fail both (a forward step, 2.7x).
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))            # scripts/ holds zdstyle
from zdstyle import config, easing  # noqa: E402

CASES = [
    ("crash_in", "A_crashzoom_9vh_2_24.json", "crash_in", math.log(config.PRESETS["crash_in"]["scale"])),
    ("glide_push", "E_stitches_b1.json", "glide", math.log(config.PRESETS["glide_push"]["scale"])),
    ("macro_push", "E_stitches_b3.json", "macro", math.log(config.PRESETS["macro_push"]["scale"])),
    ("reveal_pull", "E_stitches_b5.json", "reveal", math.log(config.PRESETS["reveal_pull"]["scale"])),
    ("whip_depart", "B_whip_depart_push.json", "whip_depart", math.log(config.PRESETS["whip_depart"]["scale"])),
    ("tilt_settle", "B_tilt_arrive.json", "settle", None),
]


def cum(v):
    out, s = [0.0], 0.0
    for x in v:
        s += x
        out.append(s)
    return out


def handover(crash, nxt):
    """Speed jump where `nxt` takes over from `crash` (lists of per-frame steps), over the biggest change between
    steps inside either: the crash-in's second half, the next move's first 4 steps. Over 1: the motion snaps."""
    seq = crash + nxt
    k = len(crash)
    d2 = [seq[i + 1] - seq[i] for i in range(len(seq) - 1)]
    own = max(abs(x) for x in d2[k // 2:k - 1] + d2[k:k + 3])
    return abs(d2[k - 1]) / own


def landing():
    """The crash-in hands over to the move after it without a stall or a snap (rows, all ok)."""
    P = config.PRESETS
    total, n = math.log(P["crash_in"]["scale"]), P["crash_in"]["frames"]
    measured, rest = P["crash_in"]["ease"], P["crash_in"]["ease_rest"]
    fps = config.FPS_REAL
    drift = [P["settle_drift"]["rate_ln_s"] / fps] * 6
    wd = math.log(P["whip_depart"]["scale"])
    fd = P["filler_drift"]                          # the filler eases in from the at-rest landing's last step
    filler_in = easing.filler_steps(total * easing.velocity(rest, n)[-1], fd["rate_ln_s"] / fps, 6, fd["ramp_frames"])
    nexts = {                                       # the move after the crash-in: its per-frame steps
        "settle drift": (drift, measured),
        "pull whip": ([-wd * v for v in easing.velocity("whip_depart", 11)], measured),
        "hold": ([0.0] * 6, rest),
        "filler drift": (filler_in, rest),
        "push whip": ([wd * v for v in easing.velocity("whip_depart", 11)], rest),
        "orbit": ([0.0] * 6, rest),                 # an orbit, pan or tilt keeps the magnification
    }
    rows, ok_all = [], True
    curve = {e: [total * v for v in easing.velocity(e, n)] for e in (measured, rest)}
    for name, (nxt, want) in nexts.items():
        got = easing.crash_landing(nxt[0], total, n, measured, rest)
        h = handover(curve[got], nxt)
        back = min(curve[got])
        ok = got == want and h <= 1.0 and (back < 0 if want == measured else back >= 0)
        ok_all &= ok
        rows.append(dict(case=f"crash_in then {name}", landing=got, handover=round(h, 2), ok=ok))
        print(f"{'PASS' if ok else 'FAIL'} crash_in then {name:12s} lands {'moving back' if got == measured else 'at rest'}"
              f" (want {'moving back' if want == measured else 'at rest'}): last steps "
              + " ".join(f"{x:+.4f}" for x in curve[got][-2:]) + f" | {nxt[0]:+.4f}, hand-over jump {h:.2f}x the "
              f"moves' own (pass <= 1)")
    old = handover(curve[rest], drift)               # the engine before 2026-11-27
    ok = old > 1.5
    ok_all &= ok
    rows.append(dict(case="old landing into the drift fails", handover=round(old, 2), ok=ok))
    print(f"{'PASS' if ok else 'FAIL'} the old at-rest landing into the settle drift jumps {old:.2f}x (want > 1.5: the "
          f"stall this guards, so the check can fail)")
    return rows, ok_all


def zoom_steps(l0, l1, n, ease_name):
    """Per-frame ln magnification of a zoom_lens move (the lens goes linearly in progress, as CameraRig keys it)."""
    p = easing.sample(ease_name, n)
    lens = [l0 + (l1 - l0) * x for x in p]
    return [math.log(lens[i + 1] / lens[i]) for i in range(n)]


def filler():
    """After each move, the filler drift goes the way it went and eases in from its last step (rows, all ok).
    Each case: the shot's moves before the filler as (per-frame ln magnification steps, moved?), the way the filler must
    go, and its frames. lead_after runs over the moves as CameraRig.run does; the hand-over is judged by handover()
    against the last move's second half and the filler's first steps; every filler step must go its way (or be still)
    and a filler of 8 frames or more must end at its own rate."""
    P = config.PRESETS
    fps = config.FPS_REAL
    rate, ramp = P["filler_drift"]["rate_ln_s"] / fps, P["filler_drift"]["ramp_frames"]
    total, n_cr = math.log(P["crash_in"]["scale"]), P["crash_in"]["frames"]

    def move(scale, n, e):
        return [math.log(scale) * v for v in easing.velocity(e, n)], True

    still = lambda n: ([0.0] * n, False)                                             # noqa: E731  a hold
    turn = lambda n: ([0.0] * n, True)                                               # noqa: E731  pan, tilt, orbit
    cases = {
        "pull (Mumbai S21)": ([move(0.5, 11, "whip_arrive"), move(0.8, 50, "inout_sine")], -1, 16),
        "pull out_quad": ([move(0.7, 30, "out_quad")], -1, 12),
        "reveal pull": ([move(0.4, 40, "reveal")], -1, 12),
        "settle drift": ([move(math.exp(P["settle_drift"]["rate_ln_s"] * 20 / fps), 20, "linear")], -1, 12),
        "zoom out": ([(zoom_steps(35, 26, 20, "out_quad"), True)], -1, 12),
        "pull whip-in": ([move(0.5, 11, "whip_arrive")], -1, 18),
        "pull, then hold": ([move(0.8, 20, "inout_sine"), still(4)], -1, 15),
        "pull, last shot (S44)": ([move(0.85, 50, "inout_sine")], -1, 5),
        "push": ([move(1.3, 24, "inout_sine")], 1, 15),
        "crash-in": ([([total * v for v in easing.velocity(P["crash_in"]["ease_rest"], n_cr)], True)], 1, 21),
        "out_back push": ([move(1.3, 20, "out_back")], -1, 12),     # it ends settling back: on back, no second turn
        "pan": ([move(0.5, 11, "whip_arrive"), turn(20)], 1, 19),   # a pan after a pull: forward, as before
        "nothing before it": ([], 1, 12),
    }
    rows, ok_all = [], True
    for name, (moves, want, n) in cases.items():
        lead, prev = 1, [0.0]
        for steps, moved in moves:
            lead = easing.lead_after(lead, steps[-1], sum(steps), moved)
            prev = steps
        fill = easing.filler_steps(prev[-1], rate * lead, n, ramp)
        if name == "crash-in":                      # CameraRig.filler lands it by its own step: at rest
            ok_land = easing.crash_landing(rate * lead, total, n_cr) == P["crash_in"]["ease_rest"]
        else:
            ok_land = True
        h = handover(prev if len(prev) > 1 else [0.0, 0.0], fill)
        against = min(x * want for x in fill)
        end_ok = n < ramp or abs(fill[-1] - rate * want) < 1e-12
        ok = lead == want and against >= 0 and h <= 1.0 and end_ok and ok_land
        ok_all &= ok
        rows.append(dict(case=f"filler after {name}", lead=lead, handover=round(h, 3), ok=ok))
        print(f"{'PASS' if ok else 'FAIL'} filler after {name:22s} goes {'in ' if lead > 0 else 'out'} (want "
              f"{'in ' if want > 0 else 'out'}): last step {prev[-1]:+.5f} | filler {fill[0]:+.5f} .. {fill[-1]:+.5f}, "
              f"hand-over jump {h:.2f}x (<= 1), never against it: {against >= 0}"
              + (f", the crash-in lands {'at rest' if ok_land else 'MOVING BACK'}" if name == "crash-in" else ""))
    # the old filler: +0.03 ln/s from its first frame, whatever came before (build.py before 2026-11-29)
    pull = move(0.8, 50, "inout_sine")[0]
    old = [rate] * 16
    h_old = handover(pull, old)
    ok = min(x * -1 for x in old) < 0 and h_old > 1.5
    ok_all &= ok
    rows.append(dict(case="old filler after the S21 pull fails", handover=round(h_old, 2), ok=ok))
    print(f"{'PASS' if ok else 'FAIL'} the old filler after the S21 pull steps forward ({old[0]:+.5f} after "
          f"{pull[-1]:+.5f}) and jumps {h_old:.2f}x (want both: the turn-round this guards, so the check can fail)")
    return rows, ok_all


def main():
    ok_all = True
    rows = []
    for name, f, ease_name, total in CASES:
        m = json.load(open(os.path.join(HERE, "data", "curves", f)))
        meas = m["per_frame"]
        n = len(meas)
        tot_m = sum(meas)
        tot_e = total if total is not None else tot_m
        eng = [tot_e * v for v in easing.velocity(ease_name, n)]
        cm, ce = cum(meas), cum(eng)
        pm = [x / tot_m for x in cm]
        pe = [x / tot_e for x in ce]
        rmse = math.sqrt(sum((a - b) ** 2 for a, b in zip(pm, pe)) / len(pm))
        terr = abs(tot_e - tot_m) / abs(tot_m)
        ok = rmse < 0.03 and terr < 0.05
        ok_all &= ok
        rows.append(dict(case=name, frames=n, ease=ease_name, progress_rmse=round(rmse, 4),
                         total_measured=round(tot_m, 4), total_engine=round(tot_e, 4),
                         total_err=round(terr, 4), ok=ok))
        print(f"{'PASS' if ok else 'FAIL'} {name:12s} {n:4d} frames  ease={ease_name:11s} progress RMSE {rmse:.4f}  "
              f"total {tot_e:+.3f} vs measured {tot_m:+.3f} ({terr:.1%})")
    land_rows, land_ok = landing()
    rows += land_rows
    ok_all &= land_ok
    fill_rows, fill_ok = filler()
    rows += fill_rows
    ok_all &= fill_ok
    if "--json" in sys.argv:
        json.dump(rows, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    print("ALL PASS" if ok_all else "SOME FAILED")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())

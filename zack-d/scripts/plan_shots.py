#!/usr/bin/env python3
"""Narration word timings -> a first shot plan and the caption phrases (zack-d skill). Pure Python.

    python3 plan_shots.py PROJECT/plan/words.json PROJECT --family explainer|story [--seed 7] [--era 2026]

words.json: transcribe.py's [{w, t0, t1}] or a plain [[onset_seconds, "word"], ...].
Writes, in PROJECT/plan/:
  captions.json  [[t0, t1, "phrase"], ...]  1-4 words (aims at 3 / 0.8 s), sentence case, no punctuation,
                 ~2 frames ahead of the word, never across a sentence end, never wider than 820 px (a phrase
                 with long words is split, timing.fit_width) (finish.py burns these in)
  plan.json      build.py's schema: look + one shot per cut, cut on sentence/clause starts aiming at the
                 2026 median of 2.0 s, transitions drawn from the family's measured mix, a measured move per
                 shot, the hook shot a crash-in. Every shot still needs the director pass: "target" (an
                 object name or [x, y, z]), dist/az/el/lens and any beats/fx. Those fields are left as
                 "TODO" and build.py refuses the plan until they are filled. Every drafted move fits its
                 shot as build.py counts frames (zdstyle.timing.beat_overruns): the hook runs at least 30
                 frames (its crash-in, then a whip out), and an odd shot of 23 frames or fewer, whipped in
                 and out, ends a frame earlier so a frame is left between its whips.
  SHOTS.md       the same as a table with the narration under each shot, for reading and editing
It prints the pacing against the measured style. Re-run with another --seed for a different draw.
"""
import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zdstyle import config, timing  # noqa: E402

FPS = config.FPS_REAL


def load_words(path):
    d = json.load(open(path))
    out = []
    for x in d:
        if isinstance(x, dict):
            out.append((float(x["t0"]), x["w"]))
        else:
            out.append((float(x[0]), str(x[1])))
    return out


def draft(words, family, seed=7, era="2026"):
    """What plan_shots writes, without the files: (plan, caption phrases, timing.shot_plan's shots)."""
    caps = timing.caption_phrases(words)
    shots = timing.shot_plan(words, seed=seed, family=family)
    plan = dict(look=dict(era=era, lights_target=[0, 0, 1.6], floor_z=None), start=1, family=family, shots=[])
    for sh in shots:
        mv, direction = timing.PLAN_MOVE.get(sh["move"], (sh["move"], None))
        entry = dict(name=sh["shot"], frames=sh["frames"], t0=sh["t0"], narration=sh["narration"],
                     transition_in=sh["transition_in"], move=mv,
                     target="TODO", dist="TODO", az=0, el=0, lens="TODO", fstop=None,
                     whip_kind="push" if mv in ("push", "pull", "crash_in") else ("orbit" if mv == "orbit" else mv),
                     beats=None, fx=[])
        if direction:
            entry["direction"] = direction
        plan["shots"].append(entry)
    return plan, caps, shots


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words")
    ap.add_argument("project")
    ap.add_argument("--family", choices=["explainer", "story"], required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--era", default="2026", help="void look: 2026 (flat pale) or 2024 (gradient sky)")
    a = ap.parse_args()
    words = load_words(os.path.expanduser(a.words))
    plan_dir = os.path.join(os.path.expanduser(a.project), "plan")
    os.makedirs(plan_dir, exist_ok=True)

    plan, caps, shots = draft(words, a.family, seed=a.seed, era=a.era)
    json.dump([[round(t0, 3), round(t1, 3), txt] for t0, t1, txt in caps], open(os.path.join(plan_dir, "captions.json"), "w"), indent=1)
    json.dump(plan, open(os.path.join(plan_dir, "plan.json"), "w"), indent=1)

    lines = ["# Shot plan (draft)", "",
             f"Family: {a.family}. Fill target / dist / lens (and beats, fx) for every shot, then run build.py.", "",
             "| Shot | Starts | Length | Frames | In | Move | Narration |", "|---|---|---|---|---|---|---|"]
    for sh in plan["shots"]:
        lines.append(f"| {sh['name']} | {sh['t0']:.2f} s | {sh['frames'] / FPS:.2f} s | {sh['frames']} | "
                     f"{sh['transition_in']} | {sh['move']} | {sh['narration']} |")
    lines += ["", f"Captions: {len(caps)} phrases in captions.json."]
    open(os.path.join(plan_dir, "SHOTS.md"), "w").write("\n".join(lines) + "\n")

    durs = [sh["frames"] / FPS for sh in shots]
    mix = {}
    for sh in shots[1:]:
        mix[sh["transition_in"]] = mix.get(sh["transition_in"], 0) + 1
    n = max(1, len(shots) - 1)
    P = config.PACING
    ref_mix = P["family_mix_2026"][a.family]
    print(f"{len(shots)} shots over {durs and sum(durs):.1f} s; median {statistics.median(durs):.2f} s "
          f"(style 2026: median {P['shot_s']['median']} s, p25 {P['shot_s']['p25']}, p75 {P['shot_s']['p75']})")
    print("transitions: " + ", ".join(f"{k} {v / n:.0%} (style {ref_mix.get(k, 0):.0%})" for k, v in sorted(mix.items())))
    wc = [len(t.split()) for _, _, t in caps]
    cd = [t1 - t0 for t0, t1, _ in caps]
    widest = max((t for _, _, t in caps), key=timing.caption_width_px)
    print(f"captions: {len(caps)} phrases, median {statistics.median(wc)} words / {statistics.median(cd):.2f} s "
          f"(style: 3 words / {config.CAPTIONS['dur_s']['median']} s), widest {timing.caption_width_px(widest)} px "
          f"{widest!r} (at most {config.CAPTIONS['max_width_px']})")
    print(f"wrote {plan_dir}/plan.json, captions.json, SHOTS.md")


if __name__ == "__main__":
    main()

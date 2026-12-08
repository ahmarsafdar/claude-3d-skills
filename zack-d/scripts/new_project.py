#!/usr/bin/env python3
"""Start a zack-d project folder (pure Python).

    python3 $ZD/scripts/new_project.py "Magnet Swallow" --family explainer [--root ~]
        -> ~/MagnetSwallowShort/{plan,scenes,renders,audio,out,checks}, film.json, plan/example_plan.json, STEPS.md

STEPS.md lists this project's commands in order (transcribe, plan, build, check, render, finish, style check).
An existing folder is left as it is, apart from files that are missing.
"""
import argparse
import datetime
import json
import os
import re
import shutil

ZD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STEPS = """# {name}: steps

Family: {family}. Skill folder: {zd}. ZPY=$(bash {zd}/scripts/setup_env.sh)
B=/Applications/Blender.app/Contents/MacOS/Blender

1. Voice-over -> words (whisper.cpp, offline; add --cpu while a film renders; --script-wins for a TTS voice
   made from the script):
   $ZPY -I {zd}/scripts/transcribe.py VO_FILE {p}/plan/words.json --script {p}/script.txt
2. Draft shot plan + caption phrases (then the director pass: fill target / dist / lens, beats, fx):
   python3 {zd}/scripts/plan_shots.py {p}/plan/words.json {p} --family {family}
   After the director pass, the shot list for the BGM prompt (the cinematic skill's bgm_beats.py):
   python3 {zd}/scripts/bgm_shots.py {p}
3. Model in scenes/scene.blend (never built over); every build reads it and writes scenes/film.blend (no render):
   nice -n 19 $B -b --factory-startup {p}/scenes/scene.blend -P {zd}/scripts/build.py -- {p}/plan/plan.json --save {p}/scenes/film.blend
4. Checks and the user's OK in Blender: the cinematic-3d-animation skill's steps 5-6 (glitch hunt, cameras, keys, motion, physics),
   and on the built film the camera clearance and whip void checks (a VOID line: whip_void_fix.py, the command it prints):
   nice -n 19 $B -b {p}/scenes/film.blend --factory-startup -P {zd}/scripts/cam_clearance.py -- --json {p}/checks/clearance.json
   nice -n 19 $B -b {p}/scenes/film.blend --factory-startup -P {zd}/scripts/whip_void_scan.py -- --json {p}/checks/whip_void.json
5. Render through the render queue (one video render at a time; a launchd job if it may wait).
6. Finish: captions + voice + music + loudness + encode:
   $ZPY -I {zd}/scripts/finish.py --video {p}/renders/film.mp4 --captions {p}/plan/captions.json --vo {p}/audio/voice.wav --music {p}/audio/bgm.wav --out {p}/out/{slug}.mp4
7. Style check against the reference Shorts:
   $ZPY -I {zd}/scripts/style_check.py {p}/out/{slug}.mp4 --captions {p}/plan/captions.json --words {p}/plan/words.json --keep {p}/checks/style
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--family", choices=["explainer", "story"], required=True)
    ap.add_argument("--root", default="~")
    a = ap.parse_args()
    camel = "".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", a.name))
    p = os.path.join(os.path.expanduser(a.root), camel + "Short")
    for sub in ("plan", "scenes", "renders", "audio", "out", "checks"):
        os.makedirs(os.path.join(p, sub), exist_ok=True)
    fj = os.path.join(p, "film.json")
    if not os.path.exists(fj):
        json.dump(dict(name=a.name, family=a.family, style="zack-d", fps="30000/1001", size=[1080, 1920],
                       created=datetime.date.today().isoformat()), open(fj, "w"), indent=1)
    ex = os.path.join(p, "plan", "example_plan.json")
    if not os.path.exists(ex):
        shutil.copy(os.path.join(ZD, "assets", "example_plan.json"), ex)
    st = os.path.join(p, "STEPS.md")
    if not os.path.exists(st):
        open(st, "w").write(STEPS.format(name=a.name, family=a.family, zd=ZD, p=p, slug=camel))
    print(p)


if __name__ == "__main__":
    main()

"""The plan's shots in the shot-list form the cinematic skill's bgm_beats.py reads (camrig's camera_plan.json).

    python3 bgm_shots.py PROJECT            # -> PROJECT/plan/bgm_shots.json, then prints the bgm_beats command

Each shot: name, t0, t1 (narration seconds), note {move, feel} (from the shot's "note", else its move and line)
and whip_in. Run it after the director pass, when the cut times are final.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zdstyle import config  # noqa: E402

proj = os.path.abspath(os.path.expanduser(sys.argv[1]))
plan = json.load(open(os.path.join(proj, "plan", "plan.json")))
fps = config.FPS_REAL
out, t = [], 0.0
for sh in plan["shots"]:
    t0 = sh.get("t0", t)
    t1 = t0 + sh["frames"] / fps
    note = sh.get("note") if isinstance(sh.get("note"), dict) else {}
    move = note.get("move") or " ".join(str(b[0]) for b in (sh.get("beats") or [[sh.get("move", "")]]))
    out.append(dict(name=sh["name"], t0=round(t0, 3), t1=round(t1, 3),
                    note=dict(move=move, feel=note.get("feel") or sh.get("narration", "")),
                    whip_in=sh.get("transition_in") == "whip"))
    t = t1
path = os.path.join(proj, "plan", "bgm_shots.json")
json.dump(out, open(path, "w"), indent=1)
print(f"wrote {path} ({len(out)} shots, {t:.1f} s)")
print("next: python3 ~/.claude/skills/cinematic-3d-animation/scripts/bgm_beats.py --plan "
      f"{path} --voice {proj}/audio/voice.wav --md {proj}/audio/bgm_beats.md")
print("(the BGM template says -14 LUFS: that is the cinematic films; zack-d masters the film to -12 LUFS)")

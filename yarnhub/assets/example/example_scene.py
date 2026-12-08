"""The world of the example sequence (a Pershing meets a Panther, Cologne, 6 March 1945), in stand-ins.

Copy this to scripts/<name>_scene.py and make it your film's world. It runs inside Blender and writes
scenes/scene.blend: the ground, the set, every subject the shot plan names, and their animation. No cameras, no
effects, no look: build.py adds those.

    nice -n 19 $BLENDER -b --factory-startup --python-exit-code 1 -P scripts/<name>_scene.py -- .

Stand-ins first. The cut, the cameras, the cards and the sound are planned and approved on these boxes, then each
box's meshes are swapped for the real model under the same SUBJ_ empty and the same points, and nothing else
changes (references/blender-route.md). The street plan below is a sketch for the example, not a survey: the real
positions, distances, building heights and markings come from the sources during the asset step.

Units are metres, times are seconds of the narration (plan/words.json). A heading is a compass bearing:
0 faces +Y, 90 faces +X.
"""
import json
import os
import sys

import bpy

YH = os.environ.get("YH") or os.path.expanduser("~/.claude/skills/yarnhub")
sys.path.insert(0, os.path.join(YH, "scripts"))
from yhstyle import blockout as B  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["."]
ROOT = os.path.abspath(os.path.expanduser(argv[0]))
film = json.load(open(os.path.join(ROOT, "film.json")))
END = float(film.get("length") or 70.0)

B.reset(film)
B.ground(700.0, rgb=(0.17, 0.16, 0.15))

# ---- the set: a street running north-south into a square, as plain blocks
STONE, BRICK, DARK = (0.34, 0.32, 0.29), (0.30, 0.24, 0.20), (0.22, 0.21, 0.20)
for name, at, size, rgb in (
        ("west_row", (-17, 62), (18, 96, 16), STONE),          # the street's west wall
        ("east_row", (17, 32), (18, 36, 16), BRICK),           # its east wall, ending at the corner
        ("east_row_2", (17, 82), (18, 56, 19), STONE),
        ("north_square", (62, 30), (70, 26, 18), STONE),       # the square's north side
        ("south_west", (-31, -36), (22, 46, 14), BRICK),
        ("camera_house", (20, -34), (16, 14, 5.2), STONE),     # the cameraman's vantage
        ("camera_house_back", (20, -48), (22, 12, 15), DARK),
        ("east_square", (112, -4), (26, 60, 17), BRICK),
        ("rubble_a", (48, 6), (7, 4, 1.1), DARK),
        ("rubble_b", (70, -18), (5, 6, 0.8), DARK)):
    B.block(name, at, size, rgb)
B.landmark("cathedral", (10, -150), (40, 80, 46), rgb=(0.24, 0.23, 0.22))
for k, x in enumerate((-4, 24)):
    B.block(f"cathedral_tower_{k}", (x, -192), (15, 15, 150), (0.22, 0.21, 0.20))

# ---- the subjects: every thing a shot is about, by the name the shot plan uses
B.tank("pershing", (0, 66), 180, length=6.33, width=3.51, height=2.78, gun=4.1)
B.tank("panther", (62, -6), 200, length=6.87, width=3.27, height=2.99, gun=3.9, rgb=B.DARK_YELLOW)
B.tank("sherman", (31, -90), 20, length=5.84, width=2.62, height=2.74, gun=2.3)
B.person("earley", (5.5, 13.0), 110)                           # on foot at the corner, looking at the Panther
B.person("bates", (22, -29.5, 5.2), 62)                        # the cameraman, at an upper window
B.interior("pershing_in", (300, 300), 180, gunner_side=-1)     # the turret set, far from the battlefield

# ---- what they do
# the gunner's account: the first round fired while still rolling, then the tank halted and fired two more
B.drive("pershing", [(0.0, 0, 66, 180), (18.0, 0, 40, 180), (33.6, 0, 40, 180), (40.0, 0, 10, 180),
                     (45.2, 0, 2.6, 180), (47.9, 0, 0, 180), (END, 0, 0, 180)])
B.traverse("pershing", [(36.0, 0), (43.5, 79), (45.4, 81.4), (48.1, 83.1), (49.2, 83.7), (END, 83.7)])
B.traverse("panther", [(40.0, 0), (47.2, -46), (END, -46)])    # its gun turning to meet them

os.makedirs(os.path.join(ROOT, "scenes"), exist_ok=True)
out = os.path.join(ROOT, "scenes", "scene.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
print(f"scene: {len([o for o in bpy.data.objects if o.name.startswith('SUBJ_')])} subjects, "
      f"{len([o for o in bpy.data.objects if o.name.startswith('PT_')])} points, saved {out}")

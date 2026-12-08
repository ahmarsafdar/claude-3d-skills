"""xray_mix.py's mix, without Blender: synthetic before/after frames and weights -> the mixed frames are
w * before + (1 - w) * after in linear light (to 1 level in 255), placed in --dest with the frames that were there
moved to --keep, and a frame not rendered yet placed too. Also the fade-list parsing.

    $ZPY -I $ZD/scripts/tests/test_xray_mix.py          (numpy, Pillow)
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("xray_mix", os.path.join(os.path.dirname(HERE), "xray_mix.py"))
xm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(xm)

F0, F1 = 40, 44
W = {40: 0.97, 41: 0.8, 42: 0.4, 43: 0.06}
tmp = tempfile.mkdtemp(prefix="zd_xmix_")
out, dest, keep = os.path.join(tmp, "xray"), os.path.join(tmp, "frames"), os.path.join(tmp, "replaced")
rng = np.random.default_rng(7)
os.makedirs(os.path.join(out, str(F0), "before"))
os.makedirs(os.path.join(out, str(F0), "after"))
os.makedirs(dest)
A, B = {}, {}
for f in range(F0, F1):
    A[f] = rng.integers(0, 256, (6, 5, 3), dtype=np.uint8)
    B[f] = rng.integers(0, 256, (6, 5, 3), dtype=np.uint8)
    Image.fromarray(A[f]).save(os.path.join(out, str(F0), "before", f"f_{f:04d}.png"))
    Image.fromarray(B[f]).save(os.path.join(out, str(F0), "after", f"f_{f:04d}.png"))
json.dump({"w": {str(k): v for k, v in W.items()}}, open(os.path.join(out, str(F0), "weights.json"), "w"))
flashed = {}
for f in (39, 40, 41, 42, 44):              # 43 not rendered yet: it is placed; 39 and 44 are outside the fade: left
    flashed[f] = np.full((6, 5, 3), f, dtype=np.uint8)
    Image.fromarray(flashed[f]).save(os.path.join(dest, f"f_{f:04d}.png"))

xm.blend(out, [(F0, F1)], dest, keep)


def lin(u):
    c = u / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.round(255 * np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055))


checks = []
err = max(float(np.abs(np.asarray(Image.open(os.path.join(dest, f"f_{f:04d}.png"))).astype(float) -
                       srgb(W[f] * lin(A[f].astype(float)) + (1 - W[f]) * lin(B[f].astype(float)))).max())
          for f in range(F0, F1))
checks.append(("mix in linear light, placed", err <= 1.0, f"largest difference {err:.0f} level(s) of 255"))
kept = sorted(os.listdir(keep))
moved_ok = kept == [f"f_{f:04d}.png" for f in (40, 41, 42)] and all(
    np.array_equal(np.asarray(Image.open(os.path.join(keep, f"f_{f:04d}.png"))), flashed[f]) for f in (40, 41, 42))
checks.append(("flashed frames kept", moved_ok, f"kept {kept}"))
untouched = all(np.array_equal(np.asarray(Image.open(os.path.join(dest, f"f_{f:04d}.png"))), flashed[f]) for f in (39, 44))
checks.append(("frames outside the fade left", untouched, "39 and 44"))
placed = os.path.exists(os.path.join(dest, "f_0043.png")) and not os.path.exists(os.path.join(keep, "f_0043.png"))
checks.append(("a frame not rendered yet placed", placed, "43"))
parsed = xm._fades(["557:565,1840:1848", "--dest", "renders/frames", "60:68"])
checks.append(("fade list parsing", parsed == [(557, 565), (1840, 1848), (60, 68)], str(parsed)))
whole = xm._whole(os.path.join(dest, "f_0040.png"))
with open(os.path.join(tmp, "cut.png"), "wb") as fh:
    fh.write(open(os.path.join(dest, "f_0040.png"), "rb").read()[:-20])
checks.append(("whole-PNG test", whole and not xm._whole(os.path.join(tmp, "cut.png")), "IEND"))

for name, ok, info in checks:
    print(f"{'PASS' if ok else 'FAIL'} {name:34s} {info}")
shutil.rmtree(tmp, ignore_errors=True)
allok = all(ok for _, ok, _ in checks)
print("ALL PASS" if allok else "SOME FAILED")
sys.exit(0 if allok else 1)

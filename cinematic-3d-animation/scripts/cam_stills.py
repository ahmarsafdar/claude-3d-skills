"""Quick stills of every shot (near the start, the middle and near the end) to look at the camera work, and at
continuity: props attached, nothing floating or clipping, arms not hiding faces, the right thing in focus.

    blender -b scene.blend --factory-startup -P cam_stills.py -- <out_dir> [--width 432] [--samples 12] [SHOT ...]

Files are numbered in shot order (000.jpg, 001.jpg, ...), three per shot; index.txt says which is which.
Tile them into one sheet:
    ffmpeg -i <out_dir>/%03d.jpg -vf "scale=288:-2,tile=9x4:padding=4:color=0x202020" sheet.jpg
"""
import bpy, sys, os

argv = sys.argv[sys.argv.index("--") + 1:]
out = os.path.abspath(argv[0])
opts, only = {}, []
i = 1
while i < len(argv):
    if argv[i].startswith("--"):
        opts[argv[i][2:]] = argv[i + 1]; i += 2
    else:
        only.append(argv[i]); i += 1
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
W = int(opts.get("width", 432))
aspect = (sc.render.resolution_x * sc.render.pixel_aspect_x) / (sc.render.resolution_y * sc.render.pixel_aspect_y)
sc.render.resolution_x, sc.render.resolution_y = W, int(round(W / aspect / 2)) * 2
sc.render.resolution_percentage = 100
samples = int(opts.get("samples", 12))
eng = sc.render.engine
if eng.startswith("BLENDER_EEVEE"):
    sc.eevee.taa_render_samples = samples
elif eng == "CYCLES":
    sc.cycles.samples = samples
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 88

ms = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
shots = [(m.name, m.camera, m.frame, (ms[k + 1].frame - 1) if k + 1 < len(ms) else sc.frame_end) for k, m in enumerate(ms)]
if not shots:
    shots = [("SHOT", sc.camera, sc.frame_start, sc.frame_end)]
n = 0
index = []
for name, cam, f0, f1 in shots:
    if only and name not in only:
        continue
    for q in (0.08, 0.5, 0.92):
        f = round(f0 + (f1 - f0) * q)
        sc.frame_set(f)
        sc.camera = cam
        sc.render.filepath = os.path.join(out, f"{n:03d}.jpg")
        bpy.ops.render.render(write_still=True)
        index.append(f"{n:03d}.jpg  {name}  frame {f}  ({q:.2f} through the shot)")
        n += 1
open(os.path.join(out, "index.txt"), "w").write("\n".join(index) + "\n")
print("wrote", n, "stills to", out)

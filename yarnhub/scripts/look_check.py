"""Small stills of the built film, measured against the reference films' brightness (yarnhub skill; inside Blender).

    nice -n 19 $BLENDER -b scenes/film.blend --factory-startup --python-exit-code 1 -P $YH/scripts/look_check.py -- PROJECT
            [--shots A01,A07] [--every 2] [--at mid|start|end|0.3] [--frames 120,455] [--cpu] [--size 480]
            [--samples 16] [--name look]

One still a shot (its middle frame, or --at as a share of the shot: 0.3), written to renders/stills/<name>_<shot>.png
with renders/stills/<name>.json, then a table: each still's darkest 5 %, median and brightest 5 % in % of white, and
the same over all the stills together, IN or OUT against the films (median 17-35 %, darkest 5 % under 7 %, brightest
5 % at 48-80 %) and against this look's own target. Then make the sheet to look at:
    $PY -I $YH/scripts/sheet.py renders/stills --match "look_*.png" --out out/look_sheet.jpg

--cpu renders with Cycles on the CPU at a few samples, for when the GPU is busy with a film in the render queue
(the picture is a little brighter and softer than EEVEE's: good for framing and for a first read of exposure, and
the final check is on the real frames). Stills only: this is not a video render and is not sent to the queue.
"""
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yhstyle import config, look  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = dict(project=None, shots=None, every=1, at="mid", frames=None, cpu=False, size=480, samples=16, name="look")
    it = iter(argv)
    for x in it:
        if x == "--cpu":
            a["cpu"] = True
        elif x in ("--shots", "--frames"):
            a[x[2:]] = [s.strip() for s in next(it).split(",") if s.strip()]
        elif x in ("--every", "--size", "--samples"):
            a[x[2:]] = int(next(it))
        elif x in ("--at", "--name"):
            a[x[2:]] = next(it)
        elif x.startswith("--"):
            raise SystemExit(f"look_check.py: unknown option {x}")
        else:
            a["project"] = x
    if not a["project"]:
        raise SystemExit("look_check.py: give the project folder after --")
    root = os.path.abspath(os.path.expanduser(a["project"]))
    film = json.load(open(os.path.join(root, "film.json")))
    plan = json.load(open(os.path.join(root, "plan", "shots.json")))
    sc = bpy.context.scene
    r = sc.render
    todo = []                                              # (label, frame, shot)
    if a["frames"]:
        for f in a["frames"]:
            f = int(f)
            sh = next((s for s in plan if s["f0"] <= f <= s["f1"]), plan[-1])
            todo.append((f"{sh['name']}_f{f:04d}", f, sh))
    else:
        pick = [s for s in plan if not a["shots"] or s["name"] in a["shots"]]
        if not a["shots"]:
            pick = pick[::max(1, a["every"])]
        k = {"start": 0.0, "mid": 0.5, "end": 1.0}.get(a["at"])
        k = float(a["at"]) if k is None else k
        for sh in pick:
            f = int(round(sh["f0"] + k * (sh["f1"] - sh["f0"])))
            todo.append((sh["name"], f, sh))
    if not todo:
        raise SystemExit("look_check.py: no shots chosen")
    r.resolution_percentage = max(5, min(100, round(100.0 * a["size"] / r.resolution_x)))
    r.use_motion_blur = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.use_overwrite = True
    if a["cpu"]:
        r.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = a["samples"]
        sc.cycles.use_denoising = False
        sc.cycles.use_adaptive_sampling = False
        sc.cycles.max_bounces = 4
        r.threads_mode = "FIXED"
        r.threads = max(2, (os.cpu_count() or 4) // 2)
    else:
        sc.eevee.taa_render_samples = max(8, a["samples"])
    out_dir = os.path.join(root, "renders", "stills")
    os.makedirs(out_dir, exist_ok=True)
    import numpy as np
    rows, pool = [], []
    for label, f, sh in todo:
        sc.frame_set(f)
        cam = bpy.data.objects.get("Cam" + sh["name"])
        if cam is not None:
            sc.camera = cam
        path = os.path.join(out_dir, f"{a['name']}_{label}.png")
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        st = look.luma_stats(path)
        rows.append(dict(label=label, shot=sh["name"], frame=f, type=sh.get("type"), move=sh.get("move"),
                         file=os.path.basename(path), **{k: round(v, 1 if k != "sat" else 3) for k, v in st.items()}))
        img = bpy.data.images.load(path, check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        px = px.reshape(-1, 4)[::7, :3]
        pool.append((0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]) * 100.0)
    y = np.concatenate(pool)
    all_ = dict(p05=float(np.percentile(y, 5)), p50=float(np.percentile(y, 50)), p95=float(np.percentile(y, 95)))
    B = config.BANDS
    L = config.LOOKS.get(film.get("look", ""), {})
    tgt = L.get("target_p50")
    engine = "Cycles on the CPU" if a["cpu"] else "EEVEE"
    print(f"\nlook check: {len(rows)} stills, {r.resolution_x * r.resolution_percentage // 100} px wide, {engine}, "
          f"look {film.get('look')}")
    print("   still        type      darkest 5 %   median   brightest 5 %   saturation")
    for x in rows:
        flag = "  too dark to read" if x["p95"] < 22 else "  washed out" if x["p50"] > 62 else ""
        print(f"   {x['label']:12s} {str(x['type']):9s} {x['p05']:9.1f} {x['p50']:10.1f} {x['p95']:13.1f} {x['sat']:12.2f}{flag}")

    def io(v, lo, hi):
        return "IN " if lo <= v <= hi else "OUT"
    print("over all the stills together:")
    print(f"  {io(all_['p05'], 0, B['luma_p05'][1])}  darkest 5 %     {all_['p05']:5.1f} %   reference up to {B['luma_p05'][1]} %")
    print(f"  {io(all_['p50'], *B['luma_p50'])}  median          {all_['p50']:5.1f} %   reference {B['luma_p50'][0]}-{B['luma_p50'][1]} %"
          + (f"; this look aims for {tgt[0]}-{tgt[1]} %" if tgt else ""))
    print(f"  {io(all_['p95'], *B['luma_p95'])}  brightest 5 %   {all_['p95']:5.1f} %   reference {B['luma_p95'][0]}-{B['luma_p95'][1]} %")
    if tgt and not tgt[0] <= all_["p50"] <= tgt[1]:
        d = "brighter" if all_["p50"] < tgt[0] else "darker"
        print(f"  the median is outside this look's own target: make it {d} with film.json's "
              "\"look_overrides\": {\"exposure\": ...} (0.3 is a clear step), then build again")
    if all_["p05"] > B["luma_p05"][1]:
        print("  nothing in these stills is black: on stand-ins that is the flat grey boxes (judge this row again with "
              "the real models, their shadows and dark paint). If it stays, lower the sky's fill light or the haze: "
              "\"look_overrides\": {\"sky_w\": ...} or {\"haze\": ...}.")
    if all_["p95"] < B["luma_p95"][0]:
        print("  nothing in these stills is bright: the reference's brightest 5 % is its skies, flashes, fires and "
              "wakes. With a sky in frame, raise the exposure a step; with none, judge this row on the finished shots.")
    json.dump(dict(engine=engine, look=film.get("look"), stills=rows, all=all_),
              open(os.path.join(out_dir, a["name"] + ".json"), "w"), indent=1)
    print(f"stills in renders/stills/{a['name']}_*.png; the sheet: $PY -I $YH/scripts/sheet.py renders/stills "
          f"--match \"{a['name']}_*.png\" --out out/{a['name']}_sheet.jpg")


if __name__ == "__main__":
    main()

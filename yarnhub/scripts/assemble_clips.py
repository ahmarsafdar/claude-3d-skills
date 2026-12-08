#!/usr/bin/env python3
"""AI-video route: turn the clips the user generated into the film's frames, cut to the voice-over (yarnhub skill;
plain python3 and ffmpeg).

    python3 -I $YH/scripts/assemble_clips.py PROJECT [--plan ai/clip_plan.json] [--clips ai/clips] [--draft-plan]
                                                 [--only A03,A07] [--force]
        -> PROJECT/renders/final/f_####.png: the frames folder the Blender route renders into, so everything after
           it is shared (finish.py check, overlay.py, mix.py, finish.py encode, style_check.py)

--draft-plan   writes ai/clip_plan.json from plan/shots.json: one clip a shot, named after it (A01.mp4 ...)
ai/clip_plan.json   one entry a clip, in film order, covering the film with no gaps:
    [{"id": "A01", "t0": 0.0, "t1": 4.2, "in": 0.0}, {"id": "A02", "t0": 4.2, "t1": 7.52, "in": 0.4}, ...]
  t0, t1   the clip's span on the voice-over's clock (the plan's cut times)
  in       where in the clip that span starts, seconds (default 0); the spare is trimmed from the end
  file     optional; default ai/clips/<id>.mp4 (or .mov, .webm)

Each clip is scaled to cover the frame and centre-cropped (lanczos), at the film's own rate. The AI route's film runs
at the clips' 24 frames a second (new_project.py --route ai sets it; plan_shots.py, overlay.py and the mix follow
film.json), so no frame is repeated or blended. A clip at another rate is conformed by repeating or dropping frames,
and says so: on a slow drift that judder shows. A clip too short for its span holds its last frame, and says so:
generate it again or move the cut. One clip, one shot: a cut inside a clip is a cut the plan does not know about.
Frames already on disk are kept (the Blender route never overwrites a frame either): --force, or move them aside,
to lay a new take of a clip.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

EXTS = (".mp4", ".mov", ".webm", ".mkv")


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate:format=duration", "-of", "json", path],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"cannot read {path}: {r.stderr.strip()[:200]}")
    d = json.loads(r.stdout)
    s = d["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return int(s["width"]), int(s["height"]), float(num) / float(den), float(d["format"]["duration"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--plan", default="ai/clip_plan.json")
    ap.add_argument("--clips", default="ai/clips")
    ap.add_argument("--out", default="renders/final")
    ap.add_argument("--draft-plan", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.project))
    film = json.load(open(os.path.join(root, "film.json")))
    FPS, W, H = float(film["fps"]), int(film["width"]), int(film["height"])
    ppath = os.path.join(root, a.plan)
    if a.draft_plan:
        if os.path.exists(ppath):
            sys.exit(f"{a.plan} is already there: edit it, or move it away to draft again")
        shots = json.load(open(os.path.join(root, "plan", "shots.json")))
        os.makedirs(os.path.dirname(ppath), exist_ok=True)
        json.dump([dict(id=s["name"], t0=s["t0"], t1=s["t1"], **{"in": 0.0}) for s in shots], open(ppath, "w"), indent=1)
        print(f"wrote {a.plan}: {len(shots)} clip(s), one a shot. Each clip goes in {a.clips}/ under its shot's name; "
              "set \"in\" where a clip's good part starts.")
        return
    if not os.path.exists(ppath):
        sys.exit(f"no {a.plan}: --draft-plan writes it from plan/shots.json")
    plan = json.load(open(ppath))
    only = set(a.only.split(",")) if a.only else None
    out = os.path.join(root, a.out)
    os.makedirs(out, exist_ok=True)
    total, problems = 0, []
    for k, c in enumerate(plan):
        if k and abs(c["t0"] - plan[k - 1]["t1"]) > 1e-6:
            problems.append(f"{c['id']} starts at {c['t0']} s but {plan[k - 1]['id']} ends at {plan[k - 1]['t1']} s: "
                            "a gap or an overlap in the plan")
        f0, f1 = int(round(c["t0"] * FPS)) + 1, int(round(c["t1"] * FPS))
        n = f1 - f0 + 1
        if only and c["id"] not in only:
            total += sum(1 for f in range(f0, f1 + 1) if os.path.exists(os.path.join(out, f"f_{f:04d}.png")))
            continue
        src = c.get("file")
        if src:
            src = src if os.path.isabs(src) else os.path.join(root, src)
        else:
            src = next((os.path.join(root, a.clips, c["id"] + e) for e in EXTS
                        if os.path.exists(os.path.join(root, a.clips, c["id"] + e))), None)
        if not src or not os.path.exists(src):
            problems.append(f"{c['id']}: no clip in {a.clips}/ (expected {c['id']}.mp4): frames {f0}-{f1} not laid")
            continue
        have = [f for f in range(f0, f1 + 1) if os.path.exists(os.path.join(out, f"f_{f:04d}.png"))]
        if have and not a.force:
            total += len(have)
            if len(have) < n:
                problems.append(f"{c['id']}: {len(have)} of its {n} frames are on disk already and were kept; "
                                "--force lays the clip again")
            else:
                print(f"{c['id']}: frames {f0}-{f1} already on disk, kept (--force lays the clip again)")
            continue
        w, h, fps, dur = probe(src)
        cin = float(c.get("in", 0.0))
        note = ""
        vf = [f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={W}:{H}"]
        if abs(fps - FPS) > 0.01:
            vf.append(f"fps={FPS:g}")
            note += f"  !! a {fps:g} fps clip in a {FPS:g} fps film: frames repeat or drop (set the film to {fps:g})"
        if abs(w / h - W / H) > 0.02:
            note += f"  (cropped from {w}x{h} to {W}:{H})"
        if w < W * 0.66:
            note += f"  !! {w}x{h} is small for a {W}x{H} film: it will look soft (generate at a higher size, or upscale)"
        if dur + 1e-3 < cin + n / FPS:
            note += f"  !! SHORT by {cin + n / FPS - dur:.2f} s: its last frame is held"
        vf.append("tpad=stop_mode=clone:stop_duration=30")
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{cin:.4f}", "-i", src, "-vf", ",".join(vf),
                                "-frames:v", str(n), "-start_number", str(f0), os.path.join(tmp, "f_%04d.png")],
                               capture_output=True, text=True)
            if r.returncode != 0:
                problems.append(f"{c['id']}: ffmpeg failed: {r.stderr.strip()[-200:]}")
                continue
            got = sorted(g for g in os.listdir(tmp) if g.startswith("f_"))
            for g in got:
                shutil.move(os.path.join(tmp, g), os.path.join(out, g))
        total += len(got)
        if "!!" in note:
            problems.append(f"{c['id']}:{note.replace('  !! ', ' ').rstrip()}")
        print(f"{c['id']}: {w}x{h} {fps:g} fps {dur:.2f} s, from {cin:.2f} s -> frames {f0}-{f1} ({len(got)}/{n}){note}")
    last = int(film.get("frames") or 0)
    print(f"{total} frame(s) in {a.out}" + (f" of the film's {last}" if last else ""))
    end = int(round(plan[-1]["t1"] * FPS)) if plan else 0
    if last and end != last:
        problems.append(f"the plan ends on frame {end} and the film has {last}: the clips do not cover it exactly")
    for p in problems:
        print("FIX: " + p)
    if problems or (last and total != last and not only):
        sys.exit(2)
    print("next: finish.py PROJECT check (the same frame and edge checks as a render), then the overlay and the encode.")


if __name__ == "__main__":
    main()

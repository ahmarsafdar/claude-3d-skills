#!/usr/bin/env python3
"""The finish (yarnhub skill; run with $PY -I): check the rendered frames, lay the graphics and the mix on them,
encode, and verify the file that goes to the user.

    $PY -I $YH/scripts/finish.py PROJECT check  [--frames renders/final]
    $PY -I $YH/scripts/finish.py PROJECT encode [--frames renders/final] [--overlay renders/overlay] [--audio audio/mix.wav]
                                                [--out out/<name>.mp4] [--crf 14] [--no-overlay] [--draft] [--range A-B]
    $PY -I $YH/scripts/finish.py PROJECT verify [FILE]

check    every frame on disk and whole, then the cinematic skill's frame_check.py (black runs, one-frame flashes,
         pops on a cut, freezes, flicker) and edge_check.py (jagged edges) with this film's cut list, the sheets in
         out/checks/. Flags that fall on a shot fired or a hit (a muzzle flash IS a two-frame flash) are counted
         apart as "the event itself"; the rest are to look at, fix in the scene, and re-render (move the bad frames
         aside first: the render never overwrites a frame). Also overlay.py --check.
encode   frames + overlay + mix -> H.264 (CRF 14, slow, yuv420p, BT.709 tagged), AAC 320 kbit/s, faststart, at the
         film's own rate and size. Shots of type "impact" (or with "grade": "armour") get the warm single-colour
         armour-camera grade here, under the graphics ("grade": "none" keeps one plain); ESTIMATE, from frames.
         It refuses to encode with frames missing, with cards planned and no overlay written, or with a mix that is
         not the film's length. --draft is a fast look for your own checks (out/<name>_draft.mp4), never the delivery;
         --range A-B encodes only those frames (picture only).
verify   the delivered file against film.json: size, rate, frame count, length, loudness and true peak against the
         film's target, silences. encode runs it at the end.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yhstyle import config  # noqa: E402
from measure import video_stats  # noqa: E402

CINE = os.environ.get("CINE") or os.path.expanduser("~/.claude/skills/cinematic-3d-animation")
WR, WG, WB = 0.2126, 0.7152, 0.0722


def jload(p, default=None):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


def frame_path(d, f):
    return os.path.join(d, f"f_{f:04d}.png")


def missing_frames(d, first, last):
    return [f for f in range(first, last + 1) if not os.path.exists(frame_path(d, f))]


def event_frames(root, fps):
    """[(first, last, what)]: the frames on which a gun fires or a round strikes, where a flash or a pop is the
    event and not a fault."""
    out = []
    # the build's list (it adds each round's own strike); on the AI route, with no build, the plan's
    for e in (jload(os.path.join(root, "plan", "events_built.json")) or jload(os.path.join(root, "plan", "events.json"), [])
              or []):
        f = e.get("f")
        if f is None:
            continue
        span = {"fire": 0.6, "hit": 0.9, "blast": 1.2, "splash": 0.6,
                "burst": float(e.get("dur", 1.0)) + 0.4}.get(e.get("kind"))
        if span:
            out.append((int(f) - 1, int(f) + int(round(span * fps)), f"{e.get('kind')} {e.get('id', '')}".strip()))
    return out


def flag_frames(row):
    if "frames" in row and isinstance(row["frames"], list):
        return int(row["frames"][0]), int(row["frames"][-1])
    if "first" in row and "last" in row:
        return int(row["first"]), int(row["last"])
    f = int(row.get("frame", -1))
    return f, f


def run(cmd, cwd, log):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    with open(log, "w") as fh:
        fh.write(" ".join(cmd) + "\n" + r.stdout + r.stderr)
    return r


def check(root, film, a):
    fps, last = int(round(float(film["fps"]))), int(film["frames"])
    fdir = os.path.join(root, a.frames)
    os.makedirs(os.path.join(root, "out", "checks"), exist_ok=True)
    os.makedirs(os.path.join(root, "logs"), exist_ok=True)
    gone = missing_frames(fdir, 1, last)
    if gone:
        runs, start = [], gone[0]
        for x, y in zip(gone, gone[1:] + [None]):
            if y != x + 1:
                runs.append(f"{start}-{x}" if x > start else str(start))
                start = y
        sys.exit(f"finish.py check: {len(gone)} of {last} frame(s) not in {a.frames}: {', '.join(runs[:12])}"
                 + (" ..." if len(runs) > 12 else "") + ". Render them (the same command renders only what is missing).")
    plan = next((p for p in ("renders/camera_plan.json", "plan/shots.json") if os.path.exists(os.path.join(root, p))), None)
    if plan is None:
        sys.exit("finish.py check: no renders/camera_plan.json or plan/shots.json: the checks need the cut list")
    stopped = []
    # ---- frame check
    fc = os.path.join(CINE, "scripts", "frame_check.py")
    r = run(["python3", fc, a.frames, "--plan", plan, "--fps", str(fps), "--first", "1", "--last", str(last),
             "--out", "out/checks/frame_check.json", "--sheet", "out/checks/frame_sheet.jpg",
             "--flags", "out/checks/frame_flags.jpg"], root, os.path.join(root, "logs", "frame_check.log"))
    rep = jload(os.path.join(root, "out", "checks", "frame_check.json"))
    if rep is None or "Traceback" in r.stderr:
        stopped.append("frame_check.py did not finish: logs/frame_check.log")
        rep = {}
    bad = (rep.get("frames") or {})
    if bad.get("missing") or bad.get("truncated"):
        sys.exit(f"finish.py check: {len(bad.get('missing', []))} missing and {len(bad.get('truncated', []))} "
                 f"truncated frame(s) (a render cut short): {(bad.get('missing', []) + bad.get('truncated', []))[:12]}. "
                 "Move the truncated ones aside and render again.")
    ev = event_frames(root, fps)
    look, event = [], []
    for kind in ("black", "flash", "first_pop", "last_pop", "pop", "fast", "freeze", "flicker"):
        for row in rep.get(kind, []) or []:
            f0, f1 = flag_frames(row)
            hit = next((w for a0, a1, w in ev if f0 <= a1 and f1 >= a0), None)
            # a freeze or a black run is never "the event"; a flash, a pop or a burst of fast change on one is
            (event if hit and kind in ("flash", "pop", "fast", "flicker", "first_pop") else look).append(
                dict(kind=kind, frames=[f0, f1], shot=row.get("shot"), event=hit))
    print(f"frames: {last} on disk, {len(rep.get('cuts', []))} shots")
    print(f"frame check: {len(look)} flag(s) to look at, {len(event)} on a shot fired or a hit (the event itself)")
    for x in look[:40]:
        fr = f"{x['frames'][0]}" if x["frames"][0] == x["frames"][1] else f"{x['frames'][0]}-{x['frames'][1]}"
        print(f"   {x['kind']:9s} frame {fr:11s} {x['shot'] or ''}")
    if len(look) > 40:
        print(f"   ... and {len(look) - 40} more in out/checks/frame_check.json")
    # ---- edge check
    ec = os.path.join(CINE, "scripts", "edge_check.py")
    r = run(["python3", ec, a.frames, "--plan", plan, "--fps", str(fps), "--first", "1",
             "--out", "out/checks/edge_check.json", "--sheet", "out/checks/edge_sheet.jpg"], root,
            os.path.join(root, "logs", "edge_check.log"))
    er = jload(os.path.join(root, "out", "checks", "edge_check.json"))
    if er is None:
        stopped.append("edge_check.py did not finish: logs/edge_check.log")
        jag = []
    else:
        jag = [x for x in er["frames"] if x["verdict"] == "JAGGED"]
        worst = max((x["share"] for x in er["frames"]), default=0.0)
        print(f"edge check: {len(er['frames'])} frame(s), {len(jag)} JAGGED, worst hard-edge share {100 * worst:.1f} % "
              "(over 12 % is jagged; look at its patch on the sheet before acting: straight edges on the pixel grid "
              "read hard in any render)")
        for x in jag:
            print(f"   JAGGED frame {x['frame']} {x.get('shot') or ''}: {100 * x['share']:.0f} % hard edges")
    # ---- the graphics
    cards = jload(os.path.join(root, "plan", "cards.json"), []) or []
    ov_note = None
    if cards:
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "overlay.py"), root, "--check"],
                           capture_output=True, text=True)
        tail = (r.stdout + r.stderr).strip().splitlines()
        print(tail[-1] if tail else "overlay check: no output")
        if r.returncode != 0:
            ov_note = "overlay.py --check found problems"
            for line in tail[:-1][-12:]:
                print("   " + line)
    json.dump(dict(look=look, event=event, jagged=jag, stopped=stopped, overlay=ov_note),
              open(os.path.join(root, "out", "checks", "finish_check.json"), "w"), indent=1)
    print("sheets: out/checks/frame_sheet.jpg (every shot's middle frame), frame_flags.jpg (each flag before, at, "
          "after), edge_sheet.jpg. Look at all three: a fault a number misses shows there.")
    if stopped:
        for s in stopped:
            print("!! " + s)
        sys.exit(1)
    if look or jag or ov_note:
        if film.get("route") == "ai":
            print("NOT CLEAN YET: look at each flag on the sheets. A cut, a morph or a flicker inside a clip means a new "
                  "take of that clip (the user starts every generation) or a cut moved in the plan; then lay it with "
                  "assemble_clips.py --only <shot> --force and run this check again. A flag kept after a look is named "
                  "in the report.")
        else:
            print("NOT CLEAN YET: for each flag find the cause in the scene, fix it, move the touched frames aside, "
                  "render them again and run this check again. A flag kept after a look is named in the report.")
        sys.exit(2)
    print("frames clean: next, overlay.py PROJECT (every frame) and finish.py PROJECT encode.")


def armour_filter(root, fps, first):
    """The armour-camera grade as ffmpeg filters, switched on over the frames of the shots that carry it."""
    spans = []
    for s in jload(os.path.join(root, "plan", "shots.json"), []) or []:
        g = s.get("grade")
        if g == "armour" or (s.get("type") == "impact" and g != "none"):
            spans.append((int(s["f0"]) - first, int(s["f1"]) - first, s["name"]))
    if not spans:
        return "", []
    G = config.ARMOUR_GRADE
    sat, (tr, tg, tb) = G["saturation"], G["tint"]
    k = (WR * tr + WG * tg + WB * tb) ** -0.5            # hold most of the brightness the tint takes away
    rows = []
    for i, t in enumerate((tr, tg, tb)):
        w = [(1 - sat) * WR, (1 - sat) * WG, (1 - sat) * WB]
        w[i] += sat
        rows.append([round(x * t * k, 4) for x in w])
    en = "+".join(f"between(n,{a},{b})" for a, b, _ in spans)
    c = G["contrast"]
    lut = f"clip((val-128)*{c}+128,0,255)"
    return (f"colorchannelmixer=rr={rows[0][0]}:rg={rows[0][1]}:rb={rows[0][2]}:gr={rows[1][0]}:gg={rows[1][1]}:"
            f"gb={rows[1][2]}:br={rows[2][0]}:bg={rows[2][1]}:bb={rows[2][2]}:enable='{en}',"
            f"lutrgb=r='{lut}':g='{lut}':b='{lut}':enable='{en}',"), [n for _, _, n in spans]


def media_seconds(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def encode(root, film, a):
    fps, last = int(round(float(film["fps"]))), int(film["frames"])
    first = 1
    if a.range:
        first, last = (int(x) for x in a.range.split("-"))
    fdir = os.path.join(root, a.frames)
    gone = missing_frames(fdir, first, last)
    if gone:
        sys.exit(f"finish.py encode: {len(gone)} frame(s) missing in {a.frames} (first: {gone[:8]}). "
                 "finish.py PROJECT check lists them; a film with a missing frame is not encoded.")
    name = film.get("name", "film")
    out = os.path.join(root, a.out or (f"out/{name}_draft.mp4" if (a.draft or a.range) else film.get("out", f"out/{name}.mp4")))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-stats", "-framerate", str(fps), "-start_number", str(first),
           "-i", os.path.join(fdir, "f_%04d.png")]
    cards = jload(os.path.join(root, "plan", "cards.json"), []) or []
    odir = os.path.join(root, a.overlay)
    use_ov = not a.no_overlay and os.path.exists(os.path.join(odir, f"ov_{first:04d}.png"))
    if cards and not use_ov and not a.no_overlay:
        sys.exit(f"finish.py encode: the film has {len(cards)} card(s) and no overlay frames in {a.overlay}: "
                 "overlay.py PROJECT writes them (--no-overlay encodes the bare picture, for a look only)")
    if use_ov:
        og = [f for f in range(first, last + 1) if not os.path.exists(os.path.join(odir, f"ov_{f:04d}.png"))]
        if og:
            sys.exit(f"finish.py encode: {len(og)} overlay frame(s) missing in {a.overlay} (first: {og[:8]}): "
                     "run overlay.py PROJECT again")
        cmd += ["-framerate", str(fps), "-start_number", str(first), "-i", os.path.join(odir, "ov_%04d.png")]
    audio = None if a.range else os.path.join(root, a.audio)
    if audio:
        if not os.path.exists(audio):
            sys.exit(f"finish.py encode: no mix at {a.audio}: mix.py PROJECT makes it")
        sec = media_seconds(audio)
        if sec is None or abs(sec - float(film["length"])) > 1.0 / fps:
            sys.exit(f"finish.py encode: {a.audio} runs {sec} s and the film {film['length']} s: mix.py writes a "
                     "mix of exactly the film's length")
        cmd += ["-i", audio]
    grade, graded = armour_filter(root, fps, first)
    tail = ("scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,"
            "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv")
    if use_ov:
        fc = f"[0:v]format=gbrp,{grade}format=gbrp[b];[b][1:v]overlay=0:0:format=gbrp:alpha=straight,{tail}[v]"
    else:
        fc = f"[0:v]format=gbrp,{grade}{tail}[v]"
    cmd += ["-filter_complex", fc, "-map", "[v]"]
    if audio:
        cmd += ["-map", f"{2 if use_ov else 1}:a", "-c:a", "aac", "-b:a", "320k", "-ar", "48000"]
    cmd += ["-frames:v", str(last - first + 1), "-r", str(fps), "-c:v", "libx264",
            "-preset", "veryfast" if a.draft else "slow", "-crf", str(23 if a.draft else a.crf),
            "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-color_range", "tv", "-movflags", "+faststart", out]
    print(f"encoding frames {first}-{last} at {fps} fps"
          + (", graphics laid on" if use_ov else ", NO graphics")
          + (f", armour grade on {', '.join(graded)}" if graded else "")
          + (", draft settings (a look for your own checks, not the delivery)" if a.draft else f", CRF {a.crf}"))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit("finish.py encode: ffmpeg failed")
    print("wrote " + out)
    if a.range:
        print("a range is picture only, for a look: the delivery is the whole film.")
        return
    verify(root, film, out, draft=a.draft)


def verify(root, film, path, draft=False):
    if not os.path.exists(path):
        sys.exit(f"finish.py verify: no file {path}")
    AU = config.AUDIO
    fps, frames, length = float(film["fps"]), int(film["frames"]), float(film["length"])
    lufs = float(film.get("lufs", AU["target_lufs"]))
    tp = float(film.get("true_peak", AU["target_true_peak"]))
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate,nb_read_packets,pix_fmt,sample_rate,"
                        "channels,color_space:format=duration,size", "-of", "json", path], capture_output=True, text=True)
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    au = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    num, den = v["r_frame_rate"].split("/")
    rate = float(num) / float(den)
    rows, bad = [], 0

    def row(ok, what, got, want):
        nonlocal bad
        bad += 0 if ok else 1
        rows.append(f"  {'ok ' if ok else '!! '} {what}: {got}" + ("" if ok else f"  (wanted {want})"))
    row(int(v["width"]) == int(film["width"]) and int(v["height"]) == int(film["height"]), "size",
        f"{v['width']}x{v['height']}", f"{film['width']}x{film['height']}")
    row(abs(rate - fps) < 0.01, "rate", f"{rate:g} fps", f"{fps:g}")
    row(int(v["nb_read_packets"]) == frames, "frames", v["nb_read_packets"], frames)
    dur = float(d["format"]["duration"])
    row(abs(dur - length) <= 1.5 / fps, "length", f"{dur:.2f} s", f"{length:.2f} s")
    row(v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p", "picture", f"{v['codec_name']} {v['pix_fmt']} "
        f"{v.get('color_space', 'untagged')}", "h264 yuv420p")
    if au is None:
        row(False, "sound", "none", "the mix")
    else:
        s = video_stats.loudness(path)
        row(abs(s["lufs"] - lufs) <= 0.6, "loudness", f"{s['lufs']:.1f} LUFS", f"{lufs:g}")
        row(s["true_peak"] <= tp + 0.2, "true peak", f"{s['true_peak']:.1f} dBTP", f"{tp:g} or under")
        row(not s["silences"], "silences of 0.5 s under -40 dB", len(s["silences"]), "none")
        rows.append(f"       sound: {au['codec_name']} {au['sample_rate']} Hz {au['channels']} ch, loudness range "
                    f"{s['lra']:.1f} LU")
    print(f"{os.path.relpath(path, root)}: {int(d['format']['size']) / 1048576:.1f} MiB")
    print("\n".join(rows))
    if draft:
        print("a draft: for your own checks only. The delivery is the full-quality encode.")
    elif bad:
        print(f"NOT THE DELIVERY YET: {bad} thing(s) off.")
        sys.exit(2)
    else:
        print("the file matches the film: next, style_check.py on it, then the report and the delivery.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("what", choices=("check", "encode", "verify"))
    ap.add_argument("file", nargs="?")
    ap.add_argument("--frames", default="renders/final")
    ap.add_argument("--overlay", default="renders/overlay")
    ap.add_argument("--audio", default="audio/mix.wav")
    ap.add_argument("--out")
    ap.add_argument("--crf", type=int, default=14)
    ap.add_argument("--no-overlay", action="store_true")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--range")
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.project))
    film = jload(os.path.join(root, "film.json")) or sys.exit("finish.py: no film.json in " + root)
    if a.what == "check":
        check(root, film, a)
    elif a.what == "encode":
        encode(root, film, a)
    else:
        p = a.file or film.get("out", f"out/{film.get('name', 'film')}.mp4")
        verify(root, film, p if os.path.isabs(p) else os.path.join(root, p))


if __name__ == "__main__":
    main()

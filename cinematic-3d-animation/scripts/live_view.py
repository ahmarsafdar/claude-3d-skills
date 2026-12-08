"""Live view of a headless render in a Blender window: the newest finished frame, full screen, refreshed every
few seconds, with the frame, frames done and the time left in the header. It only reads the frames, so it doesn't
slow the render.

    open -na /Applications/Blender.app --stdout "$PWD/live.log" --args --factory-startup --python live_view.py -- \\
        "$PWD/renders/partA=1226" "$PWD/renders/partB=3925" [--since 08:35]

Give ABSOLUTE folders: Blender started by `open` does not run in your shell's folder, so a relative path points
nowhere and the window stays empty (it now prints "live view: no folder ..." when that happens).

Each argument is a folder of frames, with =TOTAL frames expected there. --since (HH:MM today, an ISO date-time or
unix seconds) counts only frames written since the run began; without it every frame in the folders counts.
The time left comes from the median gap between the frames written in the last 10 minutes, so a pause (the
computer asleep, another job), a stray file copied in, or a render that began a minute ago doesn't skew it.
On its first frame it prints "live view: showing ..." to stdout, so a launcher can confirm it is live.
"""
import bpy, os, sys, time, datetime

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PARTS, SINCE = [], 0.0
i = 0
while i < len(args):
    if args[i] == "--since":
        v = args[i + 1]
        i += 2
        try:
            SINCE = float(v)
        except ValueError:
            if len(v) <= 5 and ":" in v:
                h, m = v.split(":")
                SINCE = datetime.datetime.now().replace(hour=int(h), minute=int(m), second=0, microsecond=0).timestamp()
            else:
                SINCE = datetime.datetime.fromisoformat(v).timestamp()
        continue
    d, _, tot = args[i].partition("=")
    PARTS.append((os.path.basename(os.path.normpath(d)), os.path.abspath(d), int(tot) if tot else 0))
    i += 1
RECENT = 600.0
STATE = {"img": None, "area": None}
EXT = (".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff")


def _newest():
    best, done_all, stamps = None, 0, []
    now = time.time()
    for part, d, total in PARTS:
        if not os.path.isdir(d):
            continue
        # skip empty files: a render with placeholders on writes an empty file for the frame in progress, and showing
        # that newest file gave a blank (checkerboard) view
        fresh = [(e, e.stat().st_mtime) for e in os.scandir(d) if e.name.lower().endswith(EXT) and e.stat().st_size > 0]
        fresh = [(e, m) for e, m in fresh if SINCE <= m <= now - 1.0]
        done_all += len(fresh)
        stamps += [m for _, m in fresh if m >= now - RECENT]
        if fresh:
            e, m = max(fresh, key=lambda x: x[1])
            if best is None or m > best[4]:
                best = (part, e, len(fresh), total, m)
    # the pace: the median gap between the newest frames written in the last 10 minutes. Frames over a time window
    # read far too slow when the window began before the render ("20 h left" for 2 h a minute in) or when stray
    # files sat in it (two fixed frames copied in 9 minutes before a re-render: "10 h 37 min" for 40 min).
    stamps.sort()
    gaps = [b - a for a, b in zip(stamps, stamps[1:]) if b - a > 0.05][-30:]
    rate = 1.0 / sorted(gaps)[len(gaps) // 2] if len(gaps) >= 4 else 0.0
    return best, done_all, rate


def _tick():
    try:
        info, done_all, rate = _newest()
        area = STATE["area"]
        if info and area:
            part, entry, done, total, _ = info
            old = STATE["img"]
            img = bpy.data.images.load(entry.path, check_existing=False)
            digits = "".join(ch for ch in os.path.splitext(entry.name)[0] if ch.isdigit()).lstrip("0") or "0"
            all_total = sum(t for _, _, t in PARTS)
            label = f"LIVE  {part}: frame {digits}  ({done}/{total or '?'})"
            if all_total:
                left = (all_total - done_all) / rate if rate > 0 else 0.0
                label += f"   all {done_all}/{all_total}"
                if rate > 0:
                    label += f"   about {int(left // 3600)} h {int(left % 3600 // 60)} min left"
            img.name = label
            for sp in area.spaces:
                if sp.type == "IMAGE_EDITOR":
                    sp.image = img
            if old is not None and old.users == 0:
                bpy.data.images.remove(old)
            STATE["img"] = img
            if not STATE.get("shown"):
                print("live view: showing", label, flush=True)
                STATE["shown"] = True
            region = next((r for r in area.regions if r.type == "WINDOW"), None)
            win = bpy.context.window_manager.windows[0]
            if region is not None:
                with bpy.context.temp_override(window=win, area=area, region=region):
                    bpy.ops.image.view_all(fit_view=True)
            area.tag_redraw()
    except Exception as e:                     # a frame still being written: try again next tick
        print("live view:", e)
    return 4.0


def _setup():
    win = bpy.context.window_manager.windows[0]
    area = max(win.screen.areas, key=lambda a: a.width * a.height)
    area.type = "IMAGE_EDITOR"
    STATE["area"] = area
    region = next((r for r in area.regions if r.type == "WINDOW"), None)
    try:
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.screen.screen_full_area()
        STATE["area"] = max(bpy.context.window_manager.windows[0].screen.areas, key=lambda a: a.width * a.height)
    except Exception as e:
        print("live view: full screen skipped:", e)
    bpy.app.timers.register(_tick, first_interval=0.3)
    return None


for _, _d, _ in PARTS:
    if not os.path.isabs(_d) or not os.path.isdir(_d):
        print("live view: no folder", _d, "(give absolute paths; it is created later if a render makes it)", flush=True)
if not PARTS:
    print("live view: give at least one frames folder, e.g. -- /abs/path/renders/shots=1200")
else:
    bpy.app.timers.register(_setup, first_interval=1.0)

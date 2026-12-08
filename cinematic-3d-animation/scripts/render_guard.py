"""Guards a long headless render on this MacBook: refuses to start with render settings that make jagged edges,
stutter or smeared frames, waits out power trouble before every frame, and prints a progress line after every frame.
Load it last, after the project's render setup, so it reads the settings the frames will really get:

    caffeinate -is blender -b scene.blend --factory-startup [-P project_render_setup.py] -P render_guard.py \\
        -s 1 -e 4182 -a                                    (or -f N for one frame; --low 12 after "--" sets the floor)
    blender -b scene.blend --factory-startup [-P project_render_setup.py] -P render_guard.py -- --check
                                                           (the settings check alone, no render: run it before
                                                            showing the animation to the user)
    ... -P render_guard.py -s 1 -e 300 -a -- --draft       (a deliberate test or preview render: stops become warnings;
                                                            Blender reads nothing after "--", so its own -s -e -a go
                                                            before it)

Settings it stops on (the render doesn't start; exit status 1), unless --draft:
- resolution under 100 %: the frames get scaled up later, soft and jagged;
- a render region (border) on: only part of each frame renders;
- frame step over 1: frames are skipped and the motion stutters;
- an anti-aliasing filter under 1 px (render.filter_size; Cycles filter_width): jagged edges. The default is 1.5;
- EEVEE under 16 samples, Cycles under 16, Workbench anti-aliasing off: jagged edges and noise. The user's films
  render EEVEE at 32 samples, which edge_check.py measured clean (0-4.7 % hard edges);
- frames saved as JPEG: blocky compression around every edge;
- motion blur with the shutter not opening on the frame (motion_blur_position other than START): shots' first
  frames smear whatever jumps into place on the cut (9 of 67 first frames on the deep-sea film);
- Simplify capping subdivision under what the visible objects ask for: curved surfaces render faceted.
Warnings (it renders anyway): EEVEE under 32 samples, Cycles under 64 or without denoising under 512, a box pixel
filter, motion blur off (fast moves strobe) or a shutter outside 0.15-0.5 (the user's rule is about 0.3), Simplify
thinning particles or hair, a Subdivision modifier rendering fewer levels than the viewport shows, rendering straight
to a video (no frames to check or re-render), and curved surfaces shaded flat: meshes whose gently angled edges
(3-30 degrees) are mostly shaded hard, so facets show along their outlines and highlights (Shade Smooth or Smooth by
Angle 30 degrees fixes them; a low-poly look on purpose stays, named in the report).

Power: before each frame it waits while the Mac is on battery, or while the charge is under the floor (12 %) and the
battery is draining on a charger that can't keep up.
Battery mode (the user, 2026-11-15: "do it without charger"): `-- --battery [FLOOR]` on one render, or a file
~/.render_on_battery holding a floor (read before every frame, so it reaches every render running this code; delete
the file to switch it off). On battery the render goes on while the charge is at or over the floor (20 % by default),
then waits for the charger as before. The floor keeps the Mac from going to sleep at 1 % in the middle of a render. Draining is read from the battery's signed current (ioreg
AppleSmartBattery "Amperage", printed as an unsigned 64-bit number), because pmset kept saying "charging" while the
battery drained: several renders at once outran the 60 W charger on 2026-11-13, 20 % down to 8 % while plugged in.
After such a pause it charges 3 % (up to the floor) before rendering again, so it doesn't stop and start on every frame.
It prints a line when it pauses (then every 5 min) and when it resumes. A Mac without a battery never waits.

Progress: "RENDER: frame N done, k this run, s/frame, about h left" (frames already on disk are skipped by a render
with overwrite off, and count as done). live_view.py shows the frames themselves.

One render at a time (the user's rule, 2026-11-14): before its first frame, a video render (-a) waits while any video
render that started before it still runs, whoever started that one, and starts when it ends. Only older renders
count, so two renders never wait for each other. Launch long renders through render_queue.py, which waits before
Blender even loads the scene; this wait is the backstop for a render started some other way, and it holds the loaded
scene in memory while it waits. `-- --no-wait` skips it, only when the user asks for two renders at once.

Also at the start (it changes no settings): running on battery now, or draining while plugged in; other background
Blender jobs already running (two at once each take about twice as long).
"""
import bpy, os, re, subprocess, sys, time

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
LOW = float(argv[argv.index("--low") + 1]) if "--low" in argv else 12.0
CHECK, DRAFT = "--check" in argv, "--draft" in argv


def keyed(o, path):
    """o's data path is keyed or driven (Blender 5 slotted actions included)."""
    ad = o.animation_data
    if not ad:
        return False
    if any(d.data_path == path for d in ad.drivers):
        return True
    if not ad.action:
        return False
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        fcs = cb.fcurves if cb else []
    except Exception:
        fcs = getattr(ad.action, "fcurves", [])
    return any(fc.data_path == path for fc in fcs)


def may_render(o):
    """o renders on some frame: on now, or its render visibility is keyed (a prop that appears later)."""
    return ((not o.hide_render or keyed(o, "hide_render")) and
            (getattr(o, "visible_camera", True) or keyed(o, "visible_camera")))


def faceted(sc, limit=300000):
    """[(object, soft edges shaded hard, soft edges)] for meshes that render whose gently angled edges (3-30 degrees
    between faces: a curve built from flat faces) are mostly shaded hard, so facets show. Meshes with custom
    normals (most imported models) are left out: their shading is authored."""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in sc.objects:
        if o.type != "MESH" or not may_render(o):
            continue
        oe = o.evaluated_get(dg)
        try:
            me = oe.to_mesh()
        except RuntimeError:
            continue
        try:
            npoly = len(me.polygons)
            if npoly < 8 or npoly > limit or me.has_custom_normals:
                continue
            smooth = np.zeros(npoly, bool)
            me.polygons.foreach_get("use_smooth", smooth)
            sharp = me.attributes.get("sharp_edge")
            if smooth.all() and sharp is None:
                continue                                    # all smooth: nothing to find
            ne, nl = len(me.edges), len(me.loops)
            ledge = np.zeros(nl, np.int32)
            me.loops.foreach_get("edge_index", ledge)
            ltot = np.zeros(npoly, np.int32)
            me.polygons.foreach_get("loop_total", ltot)
            lpoly = np.repeat(np.arange(npoly, dtype=np.int32), ltot)
            cnt = np.bincount(ledge, minlength=ne)
            order = np.argsort(ledge, kind="stable")
            starts = np.concatenate(([0], np.cumsum(cnt)[:-1]))
            man = np.nonzero(cnt == 2)[0]                   # edges between exactly two faces
            p1, p2 = lpoly[order[starts[man]]], lpoly[order[starts[man] + 1]]
            pn = np.zeros(npoly * 3, np.float32)
            me.polygons.foreach_get("normal", pn)
            pn = pn.reshape(-1, 3)
            ang = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", pn[p1], pn[p2]), -1, 1)))
            soft = (ang > 3) & (ang < 30)
            hard = ~smooth[p1] | ~smooth[p2]
            if sharp is not None and sharp.domain == "EDGE":
                sh = np.zeros(ne, bool)
                sharp.data.foreach_get("value", sh)
                hard |= sh[man]
            ns, nh = int(soft.sum()), int((soft & hard).sum())
            if ns >= 24 and nh >= 0.5 * ns:
                out.append((o.name, nh, ns))
        finally:
            oe.to_mesh_clear()
    return sorted(out, key=lambda t: -t[1])


def audit(sc):
    """(stops, warnings) about the render settings: what makes jagged edges, stutter or smeared frames."""
    r, stop, warn = sc.render, [], []
    eng = r.engine
    if r.resolution_percentage != 100:
        stop.append(f"resolution {r.resolution_percentage} %: the frames get scaled up later, soft and jagged. Set 100.")
    if r.use_border:
        stop.append("a render region (border) is on: only part of each frame renders.")
    if sc.frame_step != 1:
        stop.append(f"frame step {sc.frame_step}: frames are skipped and the motion stutters. Set 1.")
    fmt = r.image_settings.file_format
    if fmt in ("JPEG", "JPEG2000"):
        stop.append(f"frames saved as {fmt}: blocky compression around every edge. Save PNG.")
    elif fmt == "FFMPEG":
        warn.append("rendering straight to a video: no frames to check with frame_check.py or to re-render one by "
                    "one. Render PNG frames.")
    if eng == "CYCLES":
        cy = sc.cycles
        if cy.filter_width < 1.0:
            stop.append(f"pixel filter {cy.filter_width:.2f} px: jagged edges. Use 1.5.")
        if cy.pixel_filter_type == "BOX":
            warn.append("box pixel filter: harsher edges than Blackman-Harris.")
        if cy.samples < 16:
            stop.append(f"{cy.samples} samples: jagged, noisy edges.")
        elif cy.samples < 64:
            warn.append(f"{cy.samples} samples: noisy; check edges and shadows with edge_check.py.")
        if not cy.use_denoising and cy.samples < 512:
            warn.append(f"denoising off at {cy.samples} samples: grain that crawls from frame to frame.")
    elif eng == "BLENDER_WORKBENCH":
        if sc.display.render_aa == "OFF":
            stop.append("Workbench anti-aliasing off: jagged edges.")
    else:
        if r.filter_size < 1.0:
            stop.append(f"filter size {r.filter_size:.2f} px: jagged edges. Use 1.5.")
        s = sc.eevee.taa_render_samples
        if s < 16:
            stop.append(f"EEVEE at {s} samples: jagged edges (a 1-sample test frame scored 41-71 % hard edges).")
        elif s < 32:
            warn.append(f"EEVEE at {s} samples: the user's films render at 32; check edges with edge_check.py.")
    if r.use_motion_blur:
        if getattr(r, "motion_blur_position", "START") != "START":
            stop.append(f"motion blur shutter position {r.motion_blur_position}: shots' first frames will smear "
                        f"whatever jumps into place on the cut. Set scene.render.motion_blur_position = 'START'.")
        if not 0.15 <= r.motion_blur_shutter <= 0.5:
            warn.append(f"motion blur shutter {r.motion_blur_shutter:g}: the user's rule is about 0.3 (more smears "
                        f"the acting, less strobes).")
    else:
        warn.append("motion blur off: fast moves strobe. The user's rule is a shutter about 0.3 opening on the frame.")
    levels = [m.render_levels for o in sc.objects if o.type == "MESH" and may_render(o)
              for m in o.modifiers if m.type == "SUBSURF" and m.show_render]
    if r.use_simplify:
        if levels and r.simplify_subdivision_render < max(levels):
            stop.append(f"Simplify caps render subdivision at {r.simplify_subdivision_render} (objects ask for up to "
                        f"{max(levels)}): curved surfaces render faceted.")
        if r.simplify_child_particles_render < 1.0:
            warn.append(f"Simplify renders {r.simplify_child_particles_render:.0%} of child particles: thin hair.")
    coarse = sorted({o.name for o in sc.objects if o.type == "MESH" and may_render(o) for m in o.modifiers
                     if m.type == "SUBSURF" and m.show_render and m.render_levels < m.levels})
    if coarse:
        warn.append(f"{len(coarse)} object(s) render fewer subdivision levels than the viewport shows: "
                    f"{', '.join(coarse[:8])}" + (" ..." if len(coarse) > 8 else ""))
    try:
        flat = faceted(sc)
    except Exception as e:                                  # the check must never stop a render on its own error
        flat = []
        warn.append(f"couldn't check meshes for flat shading ({e})")
    if flat:
        show = flat if CHECK else flat[:8]
        warn.append(f"{len(flat)} curved surface(s) shaded flat, facets show: " + ", ".join(
            f"{n} ({h} of {s} soft edges hard)" for n, h, s in show) + (" ..." if len(flat) > len(show) else "") +
            ". Shade Smooth or Smooth by Angle 30, or name a low-poly look on purpose in the report.")
    return stop, warn


def power():
    """(on AC, charge %, pmset's state word); (True, 100, 'unknown') when pmset can't be read."""
    try:
        out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return True, 100, "unknown"
    m = re.search(r"(\d+)%;\s*([a-zA-Z ]+);", out)
    return "AC Power" in out, (int(m.group(1)) if m else 100), (m.group(2).strip() if m else "")


def amperage():
    """The battery's average current in mA, signed (negative = draining); 0 if unreadable or no battery. ioreg prints
    it as an unsigned 64-bit number, so a huge value is a negative one. pmset can say "charging" while the battery
    drains under render load, so this is the real test."""
    try:
        out = subprocess.run(["ioreg", "-rn", "AppleSmartBattery"], capture_output=True, text=True, timeout=10).stdout
        v = int(re.search(r'"Amperage" = (\d+)', out).group(1))
        return v - 2 ** 64 if v >= 2 ** 63 else v
    except Exception:
        return 0


BATTERY_FLAG = os.path.expanduser("~/.render_on_battery")


def battery_floor():
    """Battery mode: the user can let renders run without the charger. `-- --battery [FLOOR]` on one render, or the
    file ~/.render_on_battery holding a floor (it is read before every frame, so it also reaches renders already
    running this code). On battery the render goes on while the charge is at or over the floor (default 20 %), then
    pauses until the charger is back. None when battery mode is off."""
    if "--battery" in argv:
        i = argv.index("--battery")
        try:
            return float(argv[i + 1])
        except (IndexError, ValueError):
            return 20.0
    try:
        with open(BATTERY_FLAG) as fh:
            return float((fh.read().strip() or "20"))
    except (OSError, ValueError):
        return None


def wait_for_power(*_):
    t_wait, floor = 0, None
    while True:
        ac, pct, state = power()
        amp = amperage()
        bfloor = battery_floor()
        if not ac and bfloor is not None and pct >= bfloor:
            if t_wait:
                print(f"RENDER: battery mode ({pct}%, renders down to {bfloor:g}%), resuming after {t_wait // 60} min", flush=True)
            return
        low = pct < LOW and (state == "discharging" or amp < -100)
        if ac and not low and (floor is None or pct >= floor):
            if t_wait:
                print(f"RENDER: power back ({pct}%, {state}, {amp} mA) after {t_wait // 60} min, resuming", flush=True)
            return
        if ac and low and floor is None:
            floor = min(pct + 3, LOW)          # charge a little first, so it doesn't stop and start on every frame
        if t_wait % 300 == 0:
            why = (("on battery" if bfloor is None else f"on battery under the battery-mode floor ({bfloor:g}%)") if not ac
                   else f"charger not keeping up at {pct}%, waiting for {floor:g}%")
            print(f"RENDER: paused, {why} ({pct}%, {state}, {amp} mA) {time.strftime('%H:%M:%S')}", flush=True)
        time.sleep(15)
        t_wait += 15


state = {"t0": None, "n": 0, "turn": False}
NOWAIT = "--no-wait" in argv


def video_renders():
    """[(pid, start time, command)] of background Blender processes rendering with -a (Blender's own arguments,
    before any "--"), whoever started them."""
    out = subprocess.run(["ps", "-axww", "-o", "pid=,lstart=,command="], capture_output=True, text=True,
                         timeout=10).stdout
    rows = []
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)\s+(\w{3} \w{3}\s+\d+ [\d:]{8} \d{4})\s+(.*)", line)
        if not m:
            continue
        tok = m.group(3).split()
        if not tok or os.path.basename(tok[0]).lower() != "blender":
            continue
        own = tok[:tok.index("--")] if "--" in tok else tok
        only = os.environ.get("RENDER_QUEUE_ONLY")           # tests: count only renders matching this
        if ("-b" in own or "--background" in own) and ("-a" in own or "--render-anim" in own) and \
                (not only or re.search(only, m.group(3))):
            try:
                start = time.mktime(time.strptime(re.sub(r"\s+", " ", m.group(2)), "%a %b %d %H:%M:%S %Y"))
            except ValueError:
                continue
            rows.append((int(m.group(1)), start, m.group(3)))
    return rows


def wait_turn(*_):
    """Before the first frame: wait while a video render that started earlier still runs (one render at a time).
    Only older renders count, so two renders never wait for each other."""
    if state["turn"] or NOWAIT:
        return
    state["turn"] = True
    me, t_wait = os.getpid(), 0
    while True:
        try:
            rows = video_renders()
        except Exception:
            return
        mine = next((s for p, s, c in rows if p == me), None)
        if mine is None:                                    # not an -a render (a single frame): no queue
            return
        ahead = [p for p, s, c in rows if p != me and (s, p) < (mine, me)]
        if not ahead:
            if t_wait:
                print(f"RENDER: the render ahead finished after {t_wait} s; starting" if t_wait < 120 else
                      f"RENDER: the render ahead finished after {t_wait // 60} min; starting", flush=True)
            return
        if t_wait % 600 == 0:
            print(f"RENDER: waiting: {len(ahead)} video render(s) started before this one still running (pid "
                  f"{', '.join(map(str, ahead))}). One render at a time: this one starts when they finish.", flush=True)
        time.sleep(30)
        t_wait += 30


def started(scene, *_):
    if state["t0"] is None:
        state["t0"] = time.time()


def after_frame(scene, *_):
    state["n"] += 1
    rate = (time.time() - state["t0"]) / state["n"]
    r = scene.render
    todo = sum(1 for f in range(scene.frame_current + 1, scene.frame_end + 1)
               if not os.path.exists(r.frame_path(frame=f)))
    print(f"RENDER: frame {scene.frame_current} done, {state['n']} this run, {rate:.1f} s/frame, "
          f"about {todo * rate / 3600:.1f} h left", flush=True)


sc = bpy.context.scene
r = sc.render
stops, warns = audit(sc)
for w in warns:
    print(f"RENDER: WARNING {w}", flush=True)
for s in stops:
    print(f"RENDER: {'WARNING (draft)' if DRAFT else 'STOP'} {s}", flush=True)
if CHECK:
    print(f"RENDER: settings check: {len(stops)} stop(s), {len(warns)} warning(s); {sc.render.engine}, "
          f"{r.resolution_x}x{r.resolution_y} at {r.resolution_percentage} %, motion blur {r.use_motion_blur} "
          f"(shutter {r.motion_blur_shutter:g} {getattr(r, 'motion_blur_position', '')})", flush=True)
    sys.exit(1 if stops and not DRAFT else 0)
if stops and not DRAFT:
    print("RENDER: not starting: fix the settings above in the render setup, or pass -- --draft for a deliberate "
          "test render.", flush=True)
    sys.exit(1)
ac, pct, st = power()
amp = amperage()
if not ac and battery_floor() is not None:
    print(f"RENDER: battery mode: on battery ({pct}%), rendering until the charge falls under {battery_floor():g}%, "
          f"then waiting for the charger", flush=True)
elif not ac:
    print(f"RENDER: WARNING on battery ({pct}%): plug in; it will wait before every frame until then.", flush=True)
elif amp < -100:
    print(f"RENDER: WARNING the battery is draining while plugged in ({pct}%, {st}, {amp} mA): the charger can't "
          f"keep up with everything running. It will pause under {LOW:g}%.", flush=True)
try:
    others = subprocess.run(["pgrep", "-f", "^[^ ]*Blender (.* )?(-b|--background)( |$)"], capture_output=True,
                            text=True, timeout=10).stdout.split()
    others = [p for p in others if int(p) != os.getpid()]
    if others:
        print(f"RENDER: WARNING {len(others)} other background Blender job(s) running (pids {', '.join(others)}): "
              f"two at once each take about twice as long.", flush=True)
except Exception:
    pass
bpy.app.handlers.render_pre.append(wait_turn)
bpy.app.handlers.render_pre.append(wait_for_power)
bpy.app.handlers.render_pre.append(started)
bpy.app.handlers.render_post.append(after_frame)
print(f"RENDER: guard on ({pct}%, {st}, {amp} mA; pauses on battery or under {LOW:g}% while draining); motion blur "
      f"{r.use_motion_blur}, shutter {r.motion_blur_shutter} {getattr(r, 'motion_blur_position', '')}", flush=True)

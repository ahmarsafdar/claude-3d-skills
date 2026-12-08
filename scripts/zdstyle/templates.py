"""Scene templates for the recurring shot types. Each returns the CameraRig(s) it built.

    setup(preview=0.5, era="2026")                       # render settings + void + studio lights
    hook_crash_in("S01", target, dist=2.0, lens=24)      # opener: crash-in then settle drift
    macro_one_take("M01", target, dist=0.9)              # Stitches-style 31 s continuous take
    whip_chain([shot, shot, ...])                        # shots joined by whips/cuts/dissolves
    bind_markers(rigs)                                   # camera switching by timeline markers
"""
import math

import bpy

from . import config, look
from .camera import CameraRig


def setup(scene=None, preview=1.0, era="2026", target=(0, 0, 1), lights=True, floor=None, floor_xy=(0, 0),
          rig_floor=True):
    """Render settings, the void, the studio lights and (floor = its height) a void floor. With a floor, look.floor_rig
    then gives the floors their own light (rig_floor=False: the caller runs it later, as build.py does once the scene's
    own lights are in too)."""
    scene = scene or bpy.context.scene
    look.render_settings(scene, preview=preview)
    look.void_world(scene, era=era)
    if lights:
        look.studio_lights(scene, target=target)
    if floor is not None:
        look.void_floor(scene, z=floor, xy=floor_xy,
                        backdrop=config.LOOK[f"void_{era}"]["horizon"] if era in ("2024", "2026") else era)
        if rig_floor:
            look.floor_rig(scene)
    return scene


def hook_crash_in(name, target, dist=2.0, az=0.0, el=5.0, lens=24.0, start=1, drift_frames=40, fstop=2.8):
    """Opening beat (9/11 Short f2-24 + f497-511): x2.73 in 18 frames on the measured curve,
    then a slow settle-back drift so the camera never stops."""
    p = config.PRESETS["crash_in"]
    rig = CameraRig(name, target=target, dist=dist * p["scale"], az=az, el=el, lens=lens, start=start, fstop=fstop)
    rig.crash_in()
    if drift_frames:
        rig.drift(drift_frames)
    return rig.finish()


def macro_one_take(name, target, dist=0.9, az=0.0, el=10.0, lens=50.0, start=1, fstop=2.0, beats=None):
    """The 2024 body-explainer take (How Stitches Work, one 31 s shot), beat by beat:
    glide push x2.17 (125 f) -> hold 90 f -> macro push x4.21 (445 f, ease-in-out cubic)
    -> hold 52 f -> reveal pull x0.063 (217 f, strong ease-out, still moving at the end).
    `dist` is the camera distance at the START of the take."""
    P = config.PRESETS
    beats = beats or [
        ("push", P["glide_push"]["scale"], P["glide_push"]["frames"], "glide"),
        ("hold", None, 90, None),
        ("push", P["macro_push"]["scale"], P["macro_push"]["frames"], "macro"),
        ("hold", None, 52, None),
        ("push", P["reveal_pull"]["scale"], P["reveal_pull"]["frames"], "reveal"),
    ]
    rig = CameraRig(name, target=target, dist=dist, az=az, el=el, lens=lens, start=start, fstop=fstop)
    for kind, amount, frames, ease in beats:
        if kind == "hold":
            rig.hold(frames)
        else:
            rig.push(amount, frames, ease)
    return rig.finish()


def whip_chain(shots, start=1):
    """shots: list of dicts with name, target, dist, az, el, lens, frames, and optional
    move ("push"/"pull"/"orbit"/"pan"/"tilt"), move_amount, transition_in ("whip"/"cut"/
    "dissolve"/"jumpcut"), whip_kind. Each shot: [arrive ramp if whipped in] -> body move
    -> [depart ramp if the next shot whips in]. Returns the rigs; bind with bind_markers()."""
    rigs, f = [], start
    rin = config.PACING["whip_ramp_in"]["median"]
    rout = config.PACING["whip_ramp_out"]["median"]
    for k, sh in enumerate(shots):
        nxt = shots[k + 1] if k + 1 < len(shots) else None
        rig = CameraRig(sh["name"], target=sh["target"], dist=sh.get("dist", 3.0), az=sh.get("az", 0),
                        el=sh.get("el", 0), lens=sh.get("lens", 24), start=f, fstop=sh.get("fstop"))
        body = sh["frames"] - 1                 # a shot of N frames is keyed on start .. start+N-1
        kind = sh.get("whip_kind", "push")
        if sh.get("transition_in") == "whip":
            rig.whip_arrive(kind, frames=min(rout, body // 2))
            body -= min(rout, body // 2)
        depart = nxt is not None and nxt.get("transition_in") == "whip"
        if depart:
            body -= min(rin, sh["frames"] // 2)
        mv, amt = sh.get("move", "push"), sh.get("move_amount")
        if body > 0:
            if mv in ("push", "pull"):
                rate = config.CAMERA["push_in" if mv == "push" else "pull_out"]["rate_ln_s"]["median"]
                amt = amt or math.exp((1 if mv == "push" else -1) * rate * body / config.FPS_REAL)
                rig.push(amt, body, sh.get("ease", "out_quad"))
            elif mv in ("pan", "tilt"):
                rate = config.CAMERA[mv]["rate_fw_s"]["median"]
                getattr(rig, mv)(amt or rate * body / config.FPS_REAL, body, sh.get("ease", "inout_sine"))
            elif mv == "orbit":
                rig.orbit(amt or 12.0, body, sh.get("ease", "inout_sine"))
            elif mv == "crash_in":
                rig.crash_in()
                rest = body - config.PRESETS["crash_in"]["frames"]
                if rest > 0:
                    rig.drift(rest)
            else:
                rig.hold(body)
        if depart:
            rig.whip_depart(nxt.get("whip_kind", kind), frames=min(rin, sh["frames"] // 2))
        rigs.append(rig.finish())
        f = rig.end + 1
    return rigs


def bind_markers(rigs, scene=None):
    scene = scene or bpy.context.scene
    for r in rigs:
        m = scene.timeline_markers.new(r.name, frame=r.start)
        m.camera = r.cam
    scene.camera = rigs[0].cam
    scene.frame_start = rigs[0].start
    scene.frame_end = rigs[-1].end
    return scene

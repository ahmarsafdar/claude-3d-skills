"""Camera rig whose moves are specified the way they were measured: in image space.

    rig = CameraRig("S01", target=(0, 0, 1.6), dist=2.0, az=20, el=8, lens=24, start=1)
    rig.crash_in()                        # x2.73 magnification in 18 frames, measured curve
    rig.drift(frames=40)                  # never static: slow settle-back
    rig.whip_depart("push", frames=11)    # accelerate into the blur peak; next shot starts there

The state is (target, dist, az, el, yaw, pitch, lens). The camera sits at az/el around the
target at distance dist and looks at it; yaw/pitch turn the view without moving the camera
(pan/tilt). push/pull interpolate dist in log space, so magnification of the target plane
follows the easing curve exactly (a linear dolly would accelerate the zoom as it closes in).
Every frame is keyed and the keys are LINEAR, so Blender adds no easing of its own. finish()
also sets LINEAR extrapolation, so the camera keeps its last velocity past its last key: the
last frame of a whip-out still blurs (START shutter samples f..f+0.5).

A crash-in lands the way the move after it starts (since 2026-11-27): crash_in() keys the
measured curve's at-rest landing, and when the very next move drifts back (the settle drift, a
pull whip), that move first re-keys the crash-in's inner frames on the curve as measured, which
overshoots 0.5 % and is already moving back when the drift takes over. Landing at rest into the
drift stood still for a frame, then snapped back (frame_check's "freeze").

The filler drift (filler(), since 2026-11-29: build.py fills a shot's leftover frames with it) goes
the way the shot's last move went (easing.lead_after) and eases into its 0.03 ln/s from that move's
last step (easing.filler_steps). It used to go forward at once whatever came before, so a pull-out
that eased to rest turned round and crept back in until the cut (the Mumbai film's S21 and S44).

Conventions: 1 Blender unit = 1 m. Vertical 1080x1920 frame with sensor_fit AUTO, so the
36 mm sensor spans the long (vertical) side; the horizontal span is 20.25 mm.
"""
import math

import bpy
from mathutils import Euler, Vector

from . import config, easing

SENSOR = config.CAMERA["sensor_mm"]
SENSOR_W = SENSOR * config.WIDTH / config.HEIGHT          # 20.25 mm across the frame width


def own_fcurves(idblock):
    """F-curves in this ID's own action slot (Blender 5 layered actions)."""
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    slot = getattr(ad, "action_slot", None)
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            cb = strip.channelbag(slot) if slot is not None else None
            if cb:
                out.extend(cb.fcurves)
    if not out and hasattr(act, "fcurves"):
        try:
            out = list(act.fcurves)
        except Exception:
            pass
    return out


class CameraRig:
    def __init__(self, name, target=(0, 0, 0), dist=3.0, az=0.0, el=0.0, lens=24.0, start=1,
                 fstop=None, scene=None, collection=None):
        self.scene = scene or bpy.context.scene
        coll = collection or self.scene.collection
        cd = bpy.data.cameras.new(f"ZD_{name}")
        cd.sensor_fit = "AUTO"
        cd.sensor_width = SENSOR
        cd.clip_start = 0.01
        cd.clip_end = 2000
        self.cam = bpy.data.objects.new(f"ZD_{name}", cd)
        coll.objects.link(self.cam)
        self.aim = bpy.data.objects.new(f"ZD_{name}_aim", None)
        self.aim.empty_display_size = 0.05
        coll.objects.link(self.aim)
        cd.dof.use_dof = fstop is not None
        if fstop is not None:
            cd.dof.focus_object = self.aim
            cd.dof.aperture_fstop = fstop
        self.name = name
        self.s = dict(target=Vector(target), dist=float(dist), az=float(az), el=float(el),
                      yaw=0.0, pitch=0.0, lens=float(lens))
        self.start = int(start)
        self.frame = int(start)
        self.log = []                 # (frame, state copy) for tests and reports
        self._crash = None            # the crash-in keyed last, until the next move says how it lands
        self._lead = 1                # which way the filler drifts (+1 in, -1 out): the way the last move went
        self._step_in = 0.0           # the speed it arrives with (ln a frame): a `continue` shot carries the last one's
        self._key(self.frame)

    # ---------------------------------------------------------------- pose and keys
    @staticmethod
    def pose(s):
        az, el = math.radians(s["az"]), math.radians(s["el"])
        v = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), -math.sin(el)))
        pos = s["target"] - s["dist"] * v
        rot = Euler((math.pi / 2 - el + math.radians(s["pitch"]), 0.0, -az + math.radians(s["yaw"])), "XYZ")
        return pos, rot

    def _apply(self, s):
        pos, rot = self.pose(s)
        self.cam.location = pos
        self.cam.rotation_euler = rot
        self.cam.data.lens = s["lens"]
        self.aim.location = s["target"]

    def _key(self, f, s=None):
        s = s or self.s
        self._apply(s)
        self.cam.keyframe_insert("location", frame=f)
        self.cam.keyframe_insert("rotation_euler", frame=f)
        self.cam.data.keyframe_insert("lens", frame=f)
        self.aim.keyframe_insert("location", frame=f)
        self.log.append((f, self._copy(s)))

    @staticmethod
    def _copy(s):
        return {k: (Vector(v) if isinstance(v, Vector) else v) for k, v in s.items()}

    @staticmethod
    def _between(s0, s1, p):
        """The state at progress p from s0 to s1: dist in log space, target as a vector, angles/lens linearly."""
        s = {}
        for k in s0:
            if k == "dist":
                s[k] = s0[k] * (s1[k] / s0[k]) ** p
            elif k == "target":
                s[k] = s0[k].lerp(s1[k], p)
            else:
                s[k] = s0[k] + (s1[k] - s0[k]) * p
        return s

    # ---------------------------------------------------------------- generic move
    def run(self, frames, ease="linear", **to):
        """Animate state keys to new values over `frames` frames with one easing curve.
        dist is interpolated in log space; target as a vector; angles/lens linearly."""
        frames = max(1, int(round(frames)))
        f = easing.ease(ease)
        s0 = self._copy(self.s)
        s1 = dict(s0)
        for k, v in to.items():
            s1[k] = Vector(v) if k == "target" else float(v)
        if self._crash is not None:             # the move right after a crash-in: land it the way this one starts
            # first step in ln magnification (lens / dist)
            self._land_crash(f(1 / frames) * math.log(s1["lens"] / s0["lens"] * s0["dist"] / s1["dist"]))
        for i in range(1, frames + 1):
            self.s = self._between(s0, s1, f(i / frames))
            self._key(self.frame + i)
        self.frame += frames
        moved = any((s1[k] - s0[k]).length > 1e-12 if k == "target" else abs(s1[k] - s0[k]) > 1e-12 for k in s0)
        self._lead = easing.lead_after(self._lead, self._last_step(), self._zoom(s0, s1), moved)
        return self

    @staticmethod
    def _zoom(a, b):
        """ln magnification of the target plane (lens / dist) from state a to state b."""
        return math.log(b["lens"] / a["lens"] * a["dist"] / b["dist"])

    def _last_step(self):
        """The last keyed frame's step in ln magnification; at the shot's first key, the speed it arrived with."""
        return self._zoom(self.log[-2][1], self.log[-1][1]) if len(self.log) > 1 else self._step_in

    def _land_crash(self, next_step):
        """Re-key the crash-in just keyed on the curve as measured when the move after it starts moving back
        (easing.crash_landing); otherwise it keeps its at-rest landing. Both curves end on the same state, so only
        its inner frames change, in the keys and in the log."""
        c, self._crash = self._crash, None
        if c["end"] != self.frame:
            return
        p = config.PRESETS["crash_in"]
        ease = easing.crash_landing(next_step, c["total"], c["frames"], p["ease"], p["ease_rest"])
        if ease == p["ease_rest"]:
            return
        f, n, s1 = easing.ease(ease), c["frames"], self._copy(self.s)
        at = {fr: k for k, (fr, _) in enumerate(self.log)}
        for i in range(1, n):
            s = self._between(c["s0"], s1, f(i / n))
            self._key(c["f0"] + i, s)
            self.log.pop()
            self.log[at[c["f0"] + i]] = (c["f0"] + i, self._copy(s))
        self._apply(s1)

    # ---------------------------------------------------------------- named moves
    def push(self, scale, frames, ease="out_quad"):
        """Magnify the target plane by `scale` (>1 in, <1 out)."""
        return self.run(frames, ease, dist=self.s["dist"] / scale)

    pull = push

    def orbit(self, deg, frames, ease="inout_sine"):
        return self.run(frames, ease, az=self.s["az"] + deg)

    def crane(self, deg, frames, ease="inout_sine"):
        return self.run(frames, ease, el=self.s["el"] + deg)

    # Image shift of a turning camera builds up frame by frame: each step moves the picture
    # centre by lens * tan(d_angle) ~ lens * d_angle, so the summed shift is lens * angle (radians),
    # not lens * tan(angle). (A single atan() came out 7 % short on the measured tilt.)
    def pan(self, fw, frames, ease="inout_sine"):
        """Turn the view so the picture shifts by `fw` frame-widths in total: + = the camera pans right
        (content moves left, the measured "pan_right"), - = pans left. (+yaw turns the view left, so the
        yaw goes down; before 2026-11-22 this sign was inverted.)"""
        deg = math.degrees(fw * SENSOR_W / self.s["lens"])
        return self.run(frames, ease, yaw=self.s["yaw"] - deg)

    def tilt(self, fw, frames, ease="inout_sine"):
        """Vertical picture shift of `fw` frame-WIDTHS in total (+ = view tilts up)."""
        deg = math.degrees(fw * SENSOR_W / self.s["lens"])
        return self.run(frames, ease, pitch=self.s["pitch"] + deg)

    def truck(self, offset, frames, ease="inout_sine"):
        return self.run(frames, ease, target=self.s["target"] + Vector(offset))

    def zoom_lens(self, lens, frames, ease="out_quad"):
        return self.run(frames, ease, lens=lens)

    def hold(self, frames):
        return self.run(frames, "linear")

    # ---------------------------------------------------------------- measured presets
    def crash_in(self, scale=None, frames=None):
        """x2.73 in 18 frames on the measured curve. It lands at rest unless the very next move starts moving back (the
        settle drift, a pull whip): that move re-keys it on the curve as measured first, which overshoots 0.5 % and
        flows into it (see _land_crash)."""
        p = config.PRESETS["crash_in"]
        scale, frames = scale or p["scale"], max(1, int(round(frames or p["frames"])))
        f0, s0 = self.frame, self._copy(self.s)
        self.push(scale, frames, p["ease_rest"])
        self._crash = dict(f0=f0, s0=s0, frames=frames, total=math.log(scale), end=self.frame)
        return self

    def drift(self, frames, rate_ln_s=None):
        """Slow constant magnification drift (default: the settle-back after a crash-in)."""
        r = config.PRESETS["settle_drift"]["rate_ln_s"] if rate_ln_s is None else rate_ln_s
        return self.push(math.exp(r * frames / config.FPS_REAL), frames, "linear")

    def filler(self, frames, rate_ln_s=None, ramp=None):
        """The slow drift that fills a shot's leftover frames (build.py; default_beats for a shot with no move of its
        own), never a static hold. It goes the way the shot's last move went (easing.lead_after): back after a pull, a
        backward push or zoom, the settle drift or a pull whip-in; in after a push, a crash-in or a push whip-in; in
        after a pan, tilt, orbit, crane or truck, or with no move before it, as before; a hold passes on the move
        before it. It starts from that move's last step in ln magnification and eases into its own rate
        (config.PRESETS["filler_drift"]: 0.03 ln/s over 8 frames, easing.filler_steps), so the speed never steps and
        it never turns round. It moves the distance only (after a zoom_lens it carries the zoom's speed on as a dolly).
        Before 2026-11-29 build.py keyed drift(left, 0.03) here: forward at once, so a pull-out that eased to rest
        turned round and crept back in until the cut (the Mumbai film's S21: ~2.5 % after a 20 % pull)."""
        P = config.PRESETS["filler_drift"]
        frames = max(1, int(round(frames)))
        step = abs(P["rate_ln_s"] if rate_ln_s is None else rate_ln_s) / config.FPS_REAL * self._lead
        if self._crash is not None:             # right after a crash-in (which went in): it lands at rest
            self._land_crash(step)
        s0 = self._copy(self.s)
        z = 0.0
        for i, st in enumerate(easing.filler_steps(self._last_step(), step, frames, ramp or P["ramp_frames"],
                                                   P["ease"]), 1):
            z += st
            self.s = dict(s0, dist=s0["dist"] * math.exp(-z))
            self._key(self.frame + i)
        self.frame += frames
        self._lead = easing.lead_after(self._lead, self._last_step(), z, True)
        return self

    def whip_depart(self, kind="push", amount=None, frames=None):
        """Accelerate (ease-in quad) so the shot ends at peak speed: the cut goes on the next
        frame, inside the motion blur. kind: push (scale), pan/tilt (signed frame widths: + pans right /
        tilts up), orbit (signed degrees). whip_arrive with the same signed amount continues the motion."""
        frames = frames or config.PACING["whip_ramp_in"]["median"]
        if kind == "push":
            return self.push(amount or config.PRESETS["whip_depart"]["scale"], frames, "whip_depart")
        if kind == "pull":
            return self.push(amount or 1 / config.PRESETS["whip_depart"]["scale"], frames, "whip_depart")
        if kind in ("pan", "tilt"):
            return getattr(self, kind)(amount or 1.2, frames, "whip_depart")
        if kind == "orbit":
            return self.orbit(amount or 70, frames, "whip_depart")
        raise ValueError(kind)

    def whip_arrive(self, kind="push", amount=None, frames=None):
        """Start at peak speed and settle (ease-out quad) ON the current framing: the rig is
        first moved back by `amount` (re-keying its first frame), then flies in to where it
        was, so the shot lands on its subject. Use it as a shot's first move."""
        frames = frames or config.PACING["whip_ramp_out"]["median"]
        amount = amount or {"push": 2.0, "pull": 0.5, "pan": 1.2, "tilt": 1.2, "orbit": 70}[kind]
        self._crash = None                      # it jumps the rig back first: a crash-in before it keeps its landing
        goal = {k: (Vector(v) if isinstance(v, Vector) else v) for k, v in self.s.items()}
        start = dict(goal)
        if kind in ("push", "pull"):
            start["dist"] = goal["dist"] * amount
        elif kind == "pan":                     # + amount: the camera arrives panning right, as pan(+)
            start["yaw"] = goal["yaw"] + math.degrees(amount * SENSOR_W / goal["lens"])
        elif kind == "tilt":
            start["pitch"] = goal["pitch"] - math.degrees(amount * SENSOR_W / goal["lens"])
        elif kind == "orbit":
            start["az"] = goal["az"] - amount
        else:
            raise ValueError(kind)
        if self.log and self.log[-1][0] == self.frame:
            self.log.pop()
        self.s = start
        self._key(self.frame)
        to = {k: v for k, v in goal.items() if k in ("dist", "yaw", "pitch", "az")}
        return self.run(frames, "whip_arrive", **to)

    # ---------------------------------------------------------------- finish
    def finish(self):
        """LINEAR keys + one extrapolated key before the first and after the last frame."""
        self._crash = None                      # a crash-in that ends the camera lands at rest
        for idb in (self.cam, self.cam.data, self.aim):
            for fc in own_fcurves(idb):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.extrapolation = "LINEAR"
        return self

    @property
    def end(self):
        return self.frame

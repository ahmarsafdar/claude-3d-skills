"""Easing curves, including the ones fitted to measured shots. Pure Python (no numpy).

ease(name)(u) maps normalised time u in [0, 1] to progress in [0, 1]. Named fits are CSS-style
cubic Beziers (x1, y1, x2, y2) fitted by least squares to the measured progress of one camera
move (ref/curves/*.json), so they reproduce that move's timing exactly.
"""
import math


def _bezier(x1, y1, x2, y2):
    def bx(s):
        return 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s ** 2 * x2 + s ** 3

    def by(s):
        return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s ** 2 * y2 + s ** 3

    def dbx(s):
        return 3 * (1 - s) ** 2 * x1 + 6 * (1 - s) * s * (x2 - x1) + 3 * s ** 2 * (1 - x2)

    def f(u):
        if u <= 0:
            return 0.0
        if u >= 1:
            return 1.0
        s = u
        for _ in range(12):                       # Newton
            d = dbx(s)
            if abs(d) < 1e-7:
                break
            s2 = s - (bx(s) - u) / d
            if not 0 <= s2 <= 1:
                break
            s = s2
        lo, hi = 0.0, 1.0                          # bisection polish (x(s) is monotonic for x1,x2 in [0,1])
        for _ in range(40):
            if abs(bx(s) - u) < 1e-9:
                break
            if bx(s) < u:
                lo = s
            else:
                hi = s
            s = (lo + hi) / 2
        return by(s)
    f.bezier = (x1, y1, x2, y2)
    return f


CURVES = {
    "linear": lambda u: u,
    "in_quad": lambda u: u * u,
    "in_cubic": lambda u: u ** 3,
    "out_quad": lambda u: 1 - (1 - u) ** 2,
    "out_cubic": lambda u: 1 - (1 - u) ** 3,
    "out_quart": lambda u: 1 - (1 - u) ** 4,
    "out_expo": lambda u: 1.0 if u >= 1 else (1 - 2 ** (-10 * u)) / (1 - 2 ** -10),
    "inout_sine": lambda u: (1 - math.cos(math.pi * u)) / 2,
    "inout_cubic": lambda u: 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2,
    "out_back": lambda u: 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2,
    # measured fits (see config.PRESETS for the shots they come from)
    # 9/11 f2-24 as fitted (RMSE 0.0023): it overshoots 0.5 % and lands moving back, -0.0085 ln a frame at the preset,
    # into the settle drift's -0.0100. crash_in_rest is the same fit with y2 clamped to 1: it lands at rest, for a
    # crash-in that nothing drifts back from. CameraRig.crash_in picks one by the move that follows (crash_landing).
    # Before 2026-11-27 the engine had only the clamped one, so every crash-in stood still a frame before its drift
    # snapped back (steps +0.0082, +0.0027, then -0.0100: frame_check's "freeze", Padma S01 f19).
    "crash_in": _bezier(0.186, 0.353, 0.501, 1.076),
    "crash_in_rest": _bezier(0.186, 0.353, 0.501, 1.0),
    "glide": _bezier(0.503, 0.513, 0.766, 1.0),         # Stitches f0-125
    "macro": _bezier(0.653, 0.029, 0.317, 0.868),       # Stitches f215-660 (inout_cubic within 0.022)
    "reveal": _bezier(0.175, 0.0, 0.139, 0.952),        # Stitches f712-929, ends still moving
    "settle": _bezier(0.685, 0.371, 0.637, 1.0),        # 9/11 f454-474 tilt arrival (fit y2 1.027 clamped)
    "whip_depart": lambda u: u * u,                     # 9/11 f476-487, RMSE 0.021
    "whip_arrive": lambda u: 1 - (1 - u) ** 2,
}


def ease(name):
    if callable(name):
        return name
    if isinstance(name, (tuple, list)) and len(name) == 4:
        return _bezier(*name)
    return CURVES[name]


def end_slope(name):
    """Speed at u = 1, in progress per unit u (0: lands at rest; negative: lands moving back, past its overshoot)."""
    f = ease(name)
    b = getattr(f, "bezier", None)
    if b and b[2] < 1:
        return (1 - b[3]) / (1 - b[2])
    h = 1e-4
    return (f(1.0) - f(1.0 - h)) / h


def crash_landing(next_step, total, frames, moving="crash_in", rest="crash_in_rest"):
    """The crash-in curve that hands over best to the move after it. next_step is that move's first step and total the
    crash-in's own, both in ln magnification (a frame / in all). `moving` lands at end_slope x total / frames a frame
    (-0.0085 for the 18-frame x2.73 preset); it is chosen when that is nearer next_step than rest (0) is: the settle
    drift (-0.0100), a pull whip, a backward push or zoom. Anything that starts still, forward or barely moving (a hold,
    orbit, pan, tilt, the 0.03 ln/s filler drift, which follows a crash-in forward, a push whip) gets `rest`, which lands
    at rest: the overshoot's slow backward motion would otherwise stop dead or turn round again."""
    v = end_slope(moving) * total / frames
    return moving if abs(next_step - v) < abs(next_step) else rest


def lead_after(lead, last_dz, net_dz, moved, eps=1e-12):
    """Which way the filler drift goes (+1 in, -1 out) after one more move of the shot, from `lead`, the way before it.
    A move that changed the magnification gives the way it was going on its last frame (last_dz, its last step in ln
    magnification; net_dz, its whole change, when that step is 0): -1 after a pull, a backward push or zoom, the settle
    drift or an overshoot settling back, +1 after a push or a crash-in. A move that turned or slid the camera without
    changing the magnification (pan, tilt, orbit, crane, truck) gives +1, forward as before 2026-11-29 (the zoom during
    the channel's pans and tilts goes either way). A hold (nothing moved) passes on `lead`: a 2-6 frame pause between
    moves, and the channel's pull-outs keep drifting back."""
    for dz in (last_dz, net_dz):
        if abs(dz) > eps:
            return 1 if dz > 0 else -1
    return 1 if moved else lead


def filler_steps(v0, step, frames, ramp, name="inout_sine"):
    """Per-frame steps (ln magnification) of the filler drift: from v0, the last step of the move before it, into
    `step`, the drift's own (signed), eased by `name` over `ramp` frames, then steady. Frame i (1-based) steps
    v0 + (step - v0) x ease(min(i, ramp) / ramp): with inout_sine and ramp 8 the first change is 3.8 % of the way and
    the biggest 19 %, so the speed never steps; a filler shorter than the ramp stops part of the way (a cut or a whip
    follows). v0 and step have the same sign, or v0 is 0 (CameraRig.filler goes the way the last move went), so it
    never turns round."""
    f = ease(name)
    ramp = max(1, int(ramp))
    return [v0 + (step - v0) * f(min(i, ramp) / ramp) for i in range(1, int(frames) + 1)]


def sample(name, n):
    """Progress at n+1 evenly spaced points u = 0, 1/n, ..., 1."""
    f = ease(name)
    return [f(i / n) for i in range(n + 1)]


def velocity(name, n):
    """Per-step increments of the progress curve (sums to f(1) - f(0))."""
    p = sample(name, n)
    return [p[i + 1] - p[i] for i in range(n)]


def chain(*segments):
    """Join (frames, total, ease) segments into one per-frame increment list.
    total is in the segment's own units (e.g. ln magnification)."""
    out = []
    for frames, total, name in segments:
        out += [total * v for v in velocity(name, frames)]
    return out

# camrig reference

`scripts/camrig.py` turns one `S(...)` line per shot into a keyed Blender camera. It is run from a build script
inside Blender, so a pass can be rebuilt in a minute after any change.

## Contents
1. The build script
2. at(t): what the shots can look at
3. S() options
4. build() options
5. Examples from the spacesuit film
6. Workflow tips

## 1. The build script

```python
# build_cams.py — run: blender -b original.blend --factory-startup --python-exit-code 1 -P build_cams.py
import os, sys, bpy
sys.path.insert(0, os.path.expanduser("~/.claude/skills/cinematic-3d-animation/scripts"))   # this skill's scripts folder
import camrig
from camrig import S, orb, wld, rel, path, obj, bone

at = camrig.subject(root="HeroRoot", forward="-Y", head=obj("Eye.L", "Eye.R"),
                    points={"chest": bone("HeroRig", "spine03"), "hand": bone("HeroRig", "hand.L"),
                            "prop": obj("Canister")})
cuts = camrig.shots_from_markers()          # [(name, t0, t1, old camera)]: keep the original cut times
C = {name: t0 for name, t0, t1, cam in cuts}
END = cuts[-1][2]

SHOTS = [
    S("S01", C["S01"], C["S02"], 24, look="c", pos=orb(150, 6, 7.0), pos2=orb(130, 4, 5.0), ease="out",
      note=dict(move="Wide 24 mm creep in from behind", feel="Isolation before the trouble")),
    # ... one line per shot, every one with a note
]
camrig.build(SHOTS, at, whips={"S05"}, report="//renders/camera_plan.json")
bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath("//scene_cinematic.blend"))   # never over the original
```

If the project builds its scene from scripts (as the spacesuit film did), put the SHOTS list in the project's own
build script instead, where the original camera block was, and keep a copy of the old script (`build.v1.py`).

## 2. at(t)

`camrig.subject(root, forward="-Y", up="Z", head=None, points=None, centre=None)` returns an `at(t)` that sets the
scene to time t and returns:
- `"c"`: the centre (the root's origin, or `centre`);
- `"f"`, `"u"`, `"l"`: which way the subject faces, its up, and its left;
- `"head"`: the face;
- every name in `points`.

**Point specs:**
- `obj("A", "B")`: the average of objects' positions;
- `bone("Rig", "spine03", tail=False)`;
- or a callable returning a Vector.

**Root:** an object name, or `bone("Rig", "root")` when the character turns through a root bone rather than the
object. `forward` is the root's local axis that points the way the subject faces ("-Y" for most rigs).

You can write your own `at(t)` instead. It must call `scene.frame_set(frame(t))` and return the same keys
(`camrig.frame(t)` converts seconds to frames).

## 3. S(name, t0, t1, lens, **move)

Times are seconds from the scene's first frame. `lens` is in mm, in full-frame terms by default (36 mm long side).

**What to frame**
- `look`: a key of at(t) (`"head"`, `"c"`, `"chest"`, ...), an `obj()`/`bone()` spec, a world Vector, or
  `callable(s) -> Vector`. Default `"head"`.
- `look2`, `lwin=(a, b)`, `lease`: a second subject. The framing travels from look to look2 during that part of the
  shot (a tilt, a pan or a reveal).
- `follow_aim=True`: the camera travels with the moving aim (a crane or slide along the body: knee to hand).
- `center`: what `orb()`/`rel()` positions are measured from, when that isn't the framed subject. Example: an
  over-the-shoulder shot orbits his head while it frames what he looks at.
- `scr=(x, y)`, `scr2`: where the subject sits on screen (x from the left, y from the top) at the start and the end.
  Default (0.5, 0.38).

**Where the camera is**
- `pos`, `pos2`: the start and end positions. Without `pos2` the camera is locked off (it keeps its place relative to
  the subject). Position specs:
  - `orb(az, el, d)`: around the shot's LOOK point (`look`, default the head), not the subject's centre `"c"`, unless
    `center` names another point. az 0 is in front, +90 at its left, 180 behind; el is degrees up (+) or down (-)
    from the look point; d is metres from it. Orb-to-orb moves interpolate the angles, so they arc. Check the lens
    height against what the shot must show: Soyuz E06 (look="base", `orb(-35, 12, 2.9)`) was meant to sit low under
    the capsule's base, but el 12 put it 0.6 m above the base, and it saw hull instead of the nozzles.
  - `wld(x, y, z)`: a fixed world point.
  - `rel(x, y, z)`: a world-axis offset from the subject. It follows the subject without turning with it, which
    makes it the tracking shot.
  - `path([(k, spec), ...])`: a smooth spline through several positions, at rest at both ends.
  - `callable(s, k) -> Vector`: s is at(t)'s dict for that frame and k is 0..1 through the move. Use only s; the
    scene is at another frame by then.
- `basis`: what orb angles are measured in.
  - `"lock"` (default): his facing at mid-shot, levelled. Use `"lock0"`/`"lock1"` for the start or end.
  - `"smooth"` with `bsmooth=0.6` (seconds): facing smoothed, for tumbling subjects.
  - `"body"`: glued to the body; rarely right, because the world spins.
  - `"world"`: forward -Y, left +X.

**Looking straight down or up**
- `up`: the picture's up. `"auto"` (default) keeps world Z up (a level horizon). A shot that comes within 10 degrees
  of straight down or up, where a level up would spin the picture (over 6 degrees a frame) or jump the view (over
  0.9 degrees a frame of change), holds one up direction instead, if that removes it. camrig prints a line for each
  shot it holds.
  - Why: with world Z up the picture follows the view's heading near vertical. Soyuz R07, a fixed lens over the
    falling capsule, spun 180 degrees in 3 frames as the capsule passed under it. A crane from overhead started on
    the wrong side of vertical and jumped 5.4 degrees in one frame (the camrig_up_test scene).
  - The held direction is the opening picture's up laid flat, raised toward Z only as far as needed to stay 20
    degrees off every view. So a crane from overhead to the horizon still ends level, and a top-down shot keeps its
    opening turn. It is TRACK_TO's Target Z: the `.target` empty's Z axis, set on its rotation, with `up_held` on
    the camera.
  - `"level"` keeps world Z (the camera before 2026-11-20). `"hold"` always holds. `up=(x, y, z)` puts the
    picture's top toward that direction, for example `(0, 1, 0)` for a map with north at the top.
  - A held up rolls the horizon on frames that pan far from the opening heading. camrig warns when a frame more
    than 30 degrees off vertical rolls more than 3 degrees.
  - A slow orbit near vertical (the picture turning smoothly with it) is left level.
  - `check_cameras.py` flags ROLL on any shot whose picture still spins.

**Timing**
- `ease`: `"inout"` (default), `"soft"` (enters and leaves moving), `"in"` (gathers speed), `"out"` (arrives and
  settles), `"linear"`, or `(v0, v1)` start and end speeds (`(1.2, 0)` is a snap that settles).
- `win=(a, b)`: run the move only in that part of the shot (0..1).

**Operator feel**
- `smooth`: Gaussian smoothing of the subject path in seconds (default 0.25; 0.05 for a crisp reaction).
- `lag`: pan lag in seconds (0.08–0.15 for action).
- `roll=(deg0, deg1)`: dutch angle.
- `shake=(degrees, period_frames)`: handheld; only for chaos.
- `impacts=[(t, degrees, frames)]`: a jolt at t seconds (a landing, a bonk).

**Lens**
- `lens2`, `zwin`, `zease`: a zoom over the shot.
- `dz=True`: a dolly zoom. The distance follows the lens, so the subject keeps its size while the background
  stretches.

**Focus**
- `fstop`: None for deep focus; a number turns depth of field on, with focus on the subject (f/8 keeps a whole face
  sharp).
- `focus`: focus on something else (a spec).
- `rack=(k0, k1, from, to)`: pull focus between two specs during k0..k1. Use `"subj"` for the framed subject.

**Lights (opt-in)**

The brief says to preserve the scene's lighting, so use these only if the original had per-shot lights.
- `fill=watts`: a soft face fill 1 m in front of the face, invisible in glass and mirrors.
- `rim=watts`: a cool disk rim light behind the subject, relative to the camera. `rim_on="look"` keeps the rim and
  the `.subj` empty on the first subject.

**Bookkeeping**
- `insert=True`: the face is meant to be out of frame (a prop close-up). The check won't flag it.
- `note=dict(move="...", feel="...")`: feeds the shot report and the comparison video's labels. Write it for every
  shot.
- `clip_start`, `clip_end`: camera clipping (defaults 0.02 m and 250 km). A far camera needs a larger
  `clip_start`: the depth step at distance d is about d² / (clip_start × 2²⁴), so the default resolves only metres
  from 1 km away. The electric airliner's map shots (cameras 220-1,450 m up) z-fought until given
  `clip_start=50.0, clip_end=20000.0`. `zfight_probe.py` finds the shots that need it.

## 4. build(SHOTS, at, whips=(), seed0=0, report=None, sensor_mm=36.0, replace_markers=True, order=None)

- `whips`: names of shots entered with a whip pan. The shot before swings out over its last 3 frames; this one
  swings in over 4, with a roll kick.
- `order`: the whole film's shot names in order, when SHOTS is one scene file's shots or one shot being rebuilt. A
  shot whips out when the film's next shot whips in, and only the film's last shot keeps its end frame.
- `report`: a path for the per-shot summary JSON. `shot_report.py`, `compare_sheet.py` and
  `compare_side_by_side.py` read it.
- `sensor_mm`: the frame's long side. 36 gives full-frame lens numbers; 24 matches scenes framed the old spacesuit
  way.
- `replace_markers`: removes the original camera markers inside the span the shots cover. The original cameras stay
  in the file, unbound.
- Running build again in the same file replaces the cameras it made before (Cam<name>, its empties, Fill/Rim).

## 5. Examples from the spacesuit film

These were built with `sensor_mm=24` (multiply the lens by 1.5 for the default 36). `C[...]` holds the cut times.

```python
# opening: wide on the hull, a creeping path to the hatch, operator lag, a jolt when the blast hits the lens
S("S01", 0.0, C["S02"], 24, look=HATCH, look2="c", lwin=(0.3, 0.58), lag=0.08, smooth=0.05,
  pos=path([(0.0, wld(6.9, 1.7, 1.05)), (0.33, wld(6.55, 1.55, 0.98)), (0.6, wld(7.25, 2.0, 1.2)), (1.0, wld(7.4, 2.1, 1.25))]),
  scr=(0.42, 0.42), scr2=(0.5, 0.42), impacts=[(tOut + 0.03, 0.9, 10)], note=dict(move=..., feel=...))

# panic close-up: accelerating push, growing dutch, tumbling subject smoothed, face sharp at f/8
S("S03", C["S03"], C["S04"], 65, look="head", basis="smooth", bsmooth=0.6, pos=orb(0, 8, 1.75), pos2=orb(0, 6, 1.32),
  ease="in", roll=(4, 7), fstop=8, fill=4.0, smooth=0.2, scr=(0.5, 0.36))

# comic snap pull-back timed to the bag puffing up (move only in the first 42 % of the shot)
S("S07", C["S07"], C["S08"], 24, look="c", pos=orb(-15, 30, 3.0), pos2=orb(-20, 38, 6.4), win=(0.0, 0.42), ease=(1.2, 0.0))

# deadpan locked-off symmetrical wide
S("S08", C["S08"], C["S09"], 30, look="c", pos=orb(0, 1, 5.0), ease="linear", smooth=0.5, scr=(0.5, 0.5))

# whip into a 110-degree low reveal orbit of a new invention
S("S09", C["S09"], C["S10"], 28, look="c", pos=orb(-55, -8, 3.4), pos2=orb(55, -4, 3.1), scr=(0.5, 0.48))

# crane up the body, knee to glove, the camera travelling with the aim
S("S10b", C["S10b"], C["S11"], 60, look="knee", look2="hand", lwin=(0.35, 0.85), follow_aim=True,
  pos=orb(55, 4, 1.3), pos2=orb(70, 10, 1.25), fstop=8, insert=True, scr=(0.5, 0.48))

# gasping: tighter cut-in, breathing handheld, slight dutch
S("S12b", C["S12b"], C["S13"], 75, look="head", pos=orb(-14, 11, 1.25), pos2=orb(-12, 11, 1.12), fstop=8,
  shake=(0.22, 7), roll=(0, -3), scr=(0.47, 0.37))

# from the sun's side as he turns into the light (world basis: the camera doesn't turn with him)
S("R23", C["R23"], C["R24"], 35, look="head", basis="world", smooth=0.3, pos=orb(62, 10, 2.8), pos2=orb(58, 8, 2.4))

# dolly zoom on "you're drifting away": camera about 7 degrees off the station-to-hero line
S("R28", C["R28"], C["R29"], 60, look=lambda s: s["chest"].lerp(s["head"], 0.3), basis="world", pos=orb(72, 4, 4.2),
  lens2=24, dz=True, smooth=0.15, scr=(0.62, 0.5))

# POV from the hatch: the crewmate's glove reaches toward him; focus pulls from the glove to him
S("R33", C["R33"], C["R34"], 20, look="c", pos=wld(0.78, 0.08, 0.7), pos2=wld(0.86, 0.06, 0.68), fstop=2.0,
  rack=(0.4, 0.66, CREW_TIP, "subj"), insert=True, smooth=0.4, scr=(0.55, 0.14))

# over his shoulder toward the station as the cable shoots out, then in to the clip
S("R34", C["R34"], C["R35"], 28, look=lambda s: CLIP(s).lerp(ANCHOR, 0.45), look2=CLIP, lwin=(0.45, 1.0), center=CLIP,
  pos=rel(2.2, -1.6, 0.9), pos2=rel(1.1, -0.9, 0.35), scr=(0.5, 0.45), scr2=(0.5, 0.48))

# tracking alongside in flight, lead room ahead
S("R38", C["R38"], C["R39"], 28, look="c", pos=rel(0.3, -3.3, 0.25), pos2=rel(0.0, -3.0, 0.2), ease="linear", lag=0.12,
  smooth=0.2, scr=(0.6, 0.47))

# ending: the big crane-out until the whole station hangs over the Earth
S("R48", C["R48"], END, 22, look="c", look2=Vector((-8.0, 0, 0)), rim_on="look", pos=wld(3.45, 1.2, -0.35),
  pos2=wld(13.0, 10.0, 6.0), scr=(0.5, 0.48), scr2=(0.5, 0.5))
```

**Lens pulses** (the throbbing headache in R02, a locked-off close-up): after build, key the camera's lens up 11 %
and back on each beat.

```python
cd = bpy.data.objects["CamR02"].data
for beat in beats:
    for dt, mul in ((0, 1.0), (0.08, 1.11), (0.3, 1.0)):
        cd.lens = 60 * mul
        cd.keyframe_insert("lens", frame=camrig.frame(beat + dt))
```

## 6. Workflow tips

- **Iterate on the plan, not on keys.** Change an S() line, rebuild (about a minute), run check_cameras.py on just
  that shot (`-- out.json S07`), and look at its stills.
- **A shot's subject smoothing stops before its last frame.** frame(t1) belongs to the next shot, which often
  follows a jump of the subject.
  - Only a shot that ends the film (the last of SHOTS, at or past the scene's last frame, and the last of `order`)
    keeps it.
  - Before 2026-11-20 the last shot of every build kept it. Rebuilding one shot alone (`camrig.build([E06], at)`)
    then let the next shot's first frame into its smoothing, and Soyuz E06's orbit rose 11 m at its end. The test
    scene's 11 m jump moved its camera 9.8 m.
  - The last shot of each scene file in a split film had the same leak. Films built before then keep it until
    rebuilt.
- **Rebuild one shot** by passing just that shot (and `order=` the film's shot names, for its whip-out). It comes out
  the same as in a full build: the camrig_up_test `jump` scene measured 0.0 m between the two.
- **`look2` with a near-zero `lwin`** jumps 65 degrees on frame 0. For an over-the-shoulder shot use `center`
  instead.
- **Long scenes take time:** at(t) visits every frame, so a long or heavy scene takes a minute or two to sample.
  That's normal.

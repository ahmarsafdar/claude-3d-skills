# The engine (zack-d reference)

`$ZD/scripts/zdstyle` is a Python package. `config`, `easing` and `timing` are pure Python; `camera`, `look`,
`fx`, `cues`, `clearance`, `voids` and `templates` run inside Blender 5.x (`import bpy`). `build.py` drives them from a JSON plan;
`finish.py` does captions, audio and the encode outside Blender.

Contents: 1 conventions · 2 camera · 3 look · 4 effects · 5 templates · 6 plan schema · 7 finish ·
8 tests · 9 traps · 10 whips past a set's edge

## 1. Conventions

- 1 Blender unit = 1 m. Vertical 1080×1920 at 30/1.001 fps; keys every frame.
- Camera sensor: 36 mm across the long (vertical) side with sensor_fit AUTO, so the frame is 20.25 mm wide.
  Lens numbers are full-frame equivalents: 24 mm here frames like a 24 mm on a 35 mm camera turned upright.
- Moves are in picture terms: **scale** is magnification of the subject plane (2.0 = it doubles),
  **fw** is frame-widths of picture slide, angles in degrees.
- Every camera key is LINEAR and per frame; `finish()` also sets LINEAR extrapolation so a whip's last frame
  keeps its blur. Shutter 0.5 opening on the frame (START).
- A shot of N frames is keyed on start .. start+N-1; the next shot starts on the following frame.
- Camera angles: the camera sits at target − dist · (sin az · cos el, cos az · cos el, −sin el) and looks at the
  target. az 0 puts it on the target's −Y side looking toward +Y; **az +90 puts it on −X** looking toward +X (not +X:
  the wing-fuel film's plan read it the other way and three cameras sat inside the plane); `orbit(+deg)` moves it
  clockwise seen from above; el + looks down from above.

## 2. CameraRig (camera.py)

```python
from zdstyle.camera import CameraRig
rig = CameraRig("S03", target=(0, 0, 1.6), dist=2.0, az=20, el=8, lens=24, start=121, fstop=2.8)
rig.crash_in()                    # x2.73 in 18 frames on the measured curve (lands as the next move starts, below)
rig.drift(30)                     # -0.30 ln/s settle-back (or drift(n, rate_ln_s))
rig.push(1.6, 40, "out_quad")     # any easing name, a Bezier tuple, or a function
rig.orbit(15, 30); rig.crane(10, 20)
rig.pan(0.3, 30); rig.tilt(-0.2, 20, "settle")   # frame-widths; + pans right / tilts up
rig.truck((0.5, 0, 0), 24); rig.zoom_lens(35, 20); rig.hold(4)
rig.filler(16)                    # leftover frames: 0.03 ln/s the way the last move went, eased in (below)
rig.whip_depart("push"|"pull"|"pan"|"tilt"|"orbit", amount=None, frames=11)   # ends at peak speed
rig.finish()
# first move of a shot that is whipped into:
rig2.whip_arrive("pan", amount=1.2, frames=11)   # starts offset by amount, lands on the framing
```
State: target, dist, az, el (camera orbits the target), yaw, pitch (pan/tilt turn the view in place), lens.
`rig.log` holds every keyed state (frame, state) for checks.

A crash-in lands the way the move after it starts (since 2026-11-27). `crash_in()` keys the at-rest landing
(`crash_in_rest`). If the very next move starts moving back, that move first re-keys the crash-in's inner frames on
the curve as measured (`crash_in`, y2 1.076); "moving back" means the settle drift, a pull whip, or a backward push
or zoom (`easing.crash_landing`). The measured curve overshoots 0.5 % and is already moving back at -0.0085 ln a
frame when the drift's -0.0100 takes over: steps +0.0080, +0.0013, -0.0053, then -0.0100. Before anything else (a
hold, orbit, pan, tilt, the 0.03 ln/s filler drift, which goes in after a crash-in, a push whip, the end of the
camera) it stays at rest. The rig
does this on its own, so plans, `default_beats`, `hook_crash_in`, `whip_chain` and direct calls all get it. A smooth
reversal still has one nearly still frame at its turning point (the +0.0013 step): frame_check may flag it as a
freeze (Padma S01 f18, S23 f1247). That flag is deliberate: look at it in the frames and list it.

The filler drift goes the way the shot's last move went (since 2026-11-29). `rig.filler(n)` is what build.py keys on a
shot's leftover frames, and what `default_beats` gives a shot whose `move` it doesn't know: 0.03 ln/s
(`config.PRESETS["filler_drift"]`, a CHOICE), never a static hold. Its direction (`easing.lead_after`, kept by every
move in `rig._lead`):
- back after a pull, a backward push or zoom, the settle drift, a pull whip-in, or an overshoot settling back (an
  `out_back` push): the way the magnification was going on the move's last frame decides;
- in after a push, a crash-in or a push whip-in;
- in, as before, after a pan, tilt, orbit, crane or truck, or with no move before it (the zoom during the channel's pans
  and tilts goes either way: 44 % in, 43 % out of 208);
- a hold passes on the move before it: a 2-6 frame pause, and the channel's pull-outs keep drifting back (style.md §5).
It starts from that move's last step in ln magnification and eases into its rate over 8 frames (half a cosine,
`easing.filler_steps`): the first change is 3.8 % of the way, the biggest 19 %, so the speed never steps and the camera
never turns round. A filler under 8 frames stops part of the way, before its cut or whip. It moves the distance only
(after a `zoom_lens` it carries the zoom's speed on as a dolly). A `continue` shot carries the last shot's direction and
speed on (`_lead`, `_step_in`), so a jump-cut montage drifts on as one move. Before, build.py keyed `drift(left, 0.03)`:
forward from its first frame whatever came before, so a pull-out that eased to rest turned round and crept back in
until the cut (§9, the Mumbai film). Plans need no change; films already built keep their cameras until rebuilt.

Presets (config.PRESETS, measured): crash_in, settle_drift, glide_push, macro_push, reveal_pull, whip_depart,
whip_arrive, tilt_settle. Easing names (easing.CURVES): linear, in_quad, in_cubic, out_quad, out_cubic,
out_quart, out_expo, inout_sine, inout_cubic, out_back, and the fitted crash_in (and crash_in_rest, the same
fit landing at rest), glide, macro, reveal, settle, whip_depart, whip_arrive.

## 3. Look (look.py)

```python
look.render_settings(scene, preview=1.0)            # EEVEE, 1080x1920, 29.97, Standard view, blur 0.5 START
look.void_world(scene, era="2026")                  # "2024" gradient sky, "2026" flat pale, or a hex
look.studio_lights(scene, target=(0, 0, 1.6))       # key 110 W at 4 m (calibrated: 18 % grey -> L* ~50)
look.void_floor(scene, z=0.0, xy=(0, 0))            # shadows on an otherwise invisible floor (EEVEE)
look.floor_rig(scene)                               # the floors' own light (templates.setup and build.py call it)
```
The floor needs EEVEE (Shader to RGB); a second material output gives Cycles stills a plain diffuse floor in the
backdrop colour, right for framing checks only. Put it under the hook's subject with `look.floor_z` / `floor_xy`.

**The floors' own light (2026-11-25).** The floor divides the light it reads by what the open floor reads, and shows
the void where that reaches 1. With the studio rig's area lights on it the open read fell off away from them: an
eye-level shot drew a band under the horizon about 37 % darker than the void, and no part of the floor quite reached
the void colour. `look.floor_rig(scene, shadow=None, frame=None)` fixes that once the lights and floors exist:
- every light but the suns stops lighting the floors (light linking, which EEVEE 5.2 follows: its receiver collection,
  `ZD_FloorOut` when it had none, holds the floors as EXCLUDE). Subjects keep all their light;
- the suns that still reach the floors throw their shadow; with none, `ZD_FloorSun` does. It lights only the floors
  (`ZD_FloorOnly`, INCLUDE), shines the way the key does, is as soft as the key looks from where its beam meets the
  floor, and is as strong as `shadow` asks (`config.LOOK["floor_shadow"]` 0.15: the figure's shadow as deep against its
  floor as under the area lights; `look.floor_shadow` in the plan overrides it);
- a Cycles CPU bake (a scene of its own: each floor alone, the suns, the world; a few tenths of a second, no GPU)
  measures each floor's open read, which becomes its divisor (× 0.985 for the bake's noise). EEVEE renders suns and
  the world as Cycles does (0.05 %), but big area lights on a floor up to 20 % darker, which is why they are off it;
- the floors wear the void's own colour, its screen-space gradient included, so the floor's far edge doesn't show.
It prints `FLOOR …` (build.py adds it to its notes), and `FLOOR WARNING` for an uneven open light or a floor it
couldn't bake (that one keeps its divisor). Re-running it re-measures. `look.reaches(light, ob)` reads the linking.
The void is seen by camera rays only (Light Path → Is Camera Ray); lighting sees a neutral grey
environment, so the blue never tints the subject. The gradient is in picture space (Window Y).
For story sets, keep `render_settings` and use your own world/sun. Danger beats: `"grade": "danger"` on a shot
turns the key light `danger_red` (#E15351) for that shot and back after it (CONSTANT keys on ZD_Key); darken the
world by hand if the beat needs more.

The floor reads its light through channel weights (a Vector Math DOT_PRODUCT named `zd_floor_weights`, the
luminance weights `look.LUMA` by default; the material carries `["zd_void_floor"]`). A recoloured key changes what it
reads: danger_red has a quarter of the white key's luminance, so before 2026-11-24 the red key read as a quarter of
the light, and the far floor, where the light falls off, sank under `lit_level` into a dark band across the void
behind an eye-level subject (the wing-fuel film's A04; EEVEE only, Cycles review stills can't show it). Now build.py
calls `look.floor_follow_key(scene, key, frame, normal_colour)` with every recolouring: it keys (CONSTANT) weights
on the floors the key reaches that read the red key exactly as the white one and the other lights within about 10 %
(`key_invariant_weights`: the nearest weights to LUMA meeting both). After floor_rig the studio key (an area light)
reaches no floor, so its red leaves them alone and floor_follow_key returns None; a sun of the scene's own as the key
(the wing-fuel film's way) still reaches them and is followed. If you recolour ZD_Key yourself, call it too.
`look.floor_materials(scene)` finds every void floor and upgrades one made before 2026-11-24 (Shader to RGB → RGB to
BW) in place; `look.floor_objects(scene)` gives their objects.

## 4. Effects (fx.py)

| Call | Does | Timing |
|---|---|---|
| `fx.highlight_pulse(obj, frame, color=None, strength=4)` | mixes an emission into every material of obj; color a palette name or hex (`danger_red` for pain); one mix node per colour; build.py keeps it inside its shot (§6) | 2 frames up, 3 held, 4 down at 0.30 / 0.12 / 0.04 of the peak, then 0 |
| `fx.xray_fade(objs, frame, frames=8, to_alpha=0)` | alpha from its value at `frame` to `to_alpha`, BLENDED with Transparency Overlap off (one layer: the casing's nearest surface), then **held** until the next xray on the object; `frames=0` sets it at once. A casing of several objects still flashes on the fade's first frames: `scripts/xray_mix.py` (§9) | 8 frames, in-quad |
| `fx.glow_travel(obj, f0, f1, axis="X", width=0.08, color=None)` | an emissive band runs along obj's generated coords | f0 → f1 |
| `fx.arrow(start, end, frame, until=None, radius=None)` | emissive cyan arrow pops in, gone from `until`+1; shaft radius 3.5 % of its length by default; casts no shadow (a graphic, not a prop) | 3 frames, out-back |
| `fx.tint_light(light, frame, color)` | the light's colour from `frame` on (one CONSTANT key) | at once |

Effects copy an object's materials first (tagged `zd_copy`), so shared materials elsewhere are untouched.
Each effect sets the interpolation of its own keys only: LINEAR inside a ramp, CONSTANT where a value holds.

`cues.check(scene, cues)` (cues.py) projects each cue (`cues.cue(shot, kind, label, obj, cam, frames)`) through
its camera on its frames and ray-casts from the camera: an arrow's axis (11 points), any other object's vertices
(up to 160). Objects the render hides on that frame and see-through casings (alpha under 0.5) are out of the
rays' way. It returns a warning for an arrow under 75 % seen or a part under 25 % seen, with the occluder's name
and the picture's width at the cue's depth (for sizing an arrow). build.py runs it; §6.

`clearance.whip_room(scene, rig, kind, amount, depart, frames)` (clearance.py) walks a whip's path from the shot's
framing to its far end, and on past it by the end margin: a push or pull along the camera's line to the target (a
straight segment, whatever the easing), an orbit round the target (24 chords, then on along its last keyed step);
pan and tilt turn in place. The end margin (`clearance.end_margin`, since 2026-11-28) is how far a whip-out's cut
frame blurs on past its last key (finish() keeps the last step's speed and the START shutter shows f .. f + 0.5:
about 0.35 m for the default push from 10 m), plus 2 x the clip start (cam_clearance's TOUCH), plus the larger of
0.1 m and 5 % of the way. It ray-casts what the render shows on the whip's first and last frames
(`clearance.RenderView`: render-hidden objects and see-through casings, alpha under 0.5, out of the way) and returns
the amount that stops 15 % of the way short of the first surface, and at least the end margin short of it, with its
name (`gap` < 0: the path reached it; otherwise how far short of it the far end was; `stop`: how far short of it
the shortened whip ends). The clip start is read when the whip is checked (the engine's 1 cm): a film that raises
it after the build is covered up to 5 cm. `RenderView` also serves `scripts/cam_clearance.py`; `rv.at(frame)` takes
a time between frames too (612.5), which cam_clearance.py uses since 2026-11-29 to look at each shot's cut frame
where its shutter closes, past the camera's last key.

## 5. Templates (templates.py)

`setup(scene, preview, era, target, lights, floor)`, `hook_crash_in(name, target, dist, ...)`,
`macro_one_take(name, target, dist, ..., beats=None)`, `whip_chain([shot dicts], start)`,
`bind_markers(rigs, scene)` (timeline markers switch cameras; sets frame range).

## 6. Plan schema (build.py)

```json
{
  "look": {"era": "2026", "lights_target": [0, 0, 1.6], "floor_z": 0.0},   // optional "floor_shadow": 0.15 (§3)
  "start": 1,
  "shots": [
    {"name": "S01", "frames": 60, "target": "Hero" , "dist": 1.2, "az": 0, "el": 4, "lens": 24, "fstop": 2.8,
     "transition_in": "start", "beats": [["crash_in"], ["drift", 20]]},
    {"name": "S02", "frames": 66, "target": [6, 0, 1.2], "dist": 1.6, "az": 25, "el": 10, "lens": 28,
     "transition_in": "whip", "whip_kind": "push", "move": "pull",
     "fx": [["arrow", [5.8, -0.2, 1.0], [6.2, -0.2, 1.0], 24]]},
    {"name": "S03", "frames": 75, "target": "Gear", "dist": 0.5, "lens": 50, "fstop": 2.0,
     "transition_in": "whip", "whip_kind": "pan", "beats": [["push", 1.6, 30, "inout_cubic"], ["hold", 4]],
     "fx": [["pulse", "Gear", 20], ["xray", ["Casing"], 5], ["glow", "Wire", 30, 60, "Z"]]}
  ]
}
```
- `target`: an object name (read where it is at the shot's first frame, or at `target_frame`) or [x, y, z].
  `frames`: the shot's length. `dist` from the framing: `dist = W × lens / 20.25` for a picture W metres wide
  at the target (style.md §4), and `fstop` scaled to the subject the same way.
- `continue: true` starts the camera from the previous shot's last framing (target, distance, angles, lens,
  f-stop): a jump-cut montage keeps one continuous move while the content jumps.
- `whip_dir` (left/right/up/down; orbit: left/right) and `whip_amount` (pan/tilt frame widths, orbit degrees,
  push/pull scale) on a whipped-into shot set that whip's direction and size for both its halves.
- `grade: "danger"` turns the key light red for the shot (see §3).
- `transition_in`: start | whip | cut | dissolve | jumpcut. A shot followed by a whip ends with
  `whip_depart`; a whipped-into shot starts with `whip_arrive`, both 11 frames (or half the shot if shorter).
- `beats` (optional): [name, args...] with name in crash_in, drift, push, pull, orbit, crane, pan, tilt,
  truck, zoom_lens, hold, filler. Without beats, `move` (+ `direction` for pan/tilt) gets the measured median rate,
  and a `move` it doesn't know the filler drift. Frames left over become the filler drift too: 0.03 ln/s the way the
  shot's last move went, eased in from its speed (§2; never a static hold, and since 2026-11-29 never a turn-round
  after a pull). Beats get the shot's `frames` − 1, less the whip frames in and out (above), and can't take more.
- `fx` frames are relative to the shot's first frame. Forms: `["pulse", obj, f, color?]`,
  `["xray", [objs], f, to_alpha=0, frames=8]` (it holds: put the skin back on a cut with
  `["xray", ["Skin"], 0, 1.0, 0]` in the shot where it returns), `["glow", obj, f0, f1, axis, width, color]`,
  `["arrow", start, end, f, {"radius": r, "color": c, "keep": true}]` (the options dict is optional; an arrow
  is gone after its shot unless `keep`).
- Dissolves and jump cuts are edit decisions: build makes hard camera cuts; overlap the clips in the edit
  for a dissolve (6 frames), and change props between jump-cut shots.
- **Whip room** (since 2026-11-24): every push, pull and orbit whip, in and out, is checked with
  `clearance.whip_room` before it is keyed and shortened when its path would run into something the render shows,
  stopping 15 % of the way short of it: a `WHIP <shot> in|out: push 3.63 -> 1.6, it would reach <object> (... clear,
  stopping 0.60 m short of it)` line, with "a pan whip may read better" when little room is left. Since 2026-11-28
  the path goes on past the whip's far end by its end margin (§4), so a whip that would end just short of a surface
  is shortened the same way (`... its far end would be 1.5 cm short of <object>, inside the 0.73 m end margin ...`),
  and no shortened whip stops nearer than its end margin. The x-rays of every shot are keyed before any camera, so a
  push through an x-rayed casing (alpha under 0.5 on those frames) goes through. `"whip_room": false` in the plan
  skips it.
- **Pulses stay in their shot**: with the START shutter a frame shows f .. f + 0.5, so a pulse on frame F is seen from
  F − 2 (its rise) to F + 6 (its fall). A pulse on a shot's first frames lit the previous shot's last frame; one
  near its end flashes into the next. build.py moves it to the shot's frame 2 at the earliest, and earlier when its
  fall would pass the cut (a shot shorter than 9 frames keeps the rise in and lets the fall run on), each move
  printed as `PULSE <shot> <object>: frame A -> B`.
- **The cut list for frame_check**: after the build, `plan/frame_plan.json` beside the plan (or `--frame-plan PATH`),
  camrig's camera_plan form with t0/t1 = frames / 30 from the film's first frame, f0/f1 and whip_in/whip_out, and
  the same in `scene["zd_frame_plan"]`. Use it with `--fps 30`. `scripts/frame_plan.py` writes it from a built
  film's markers. These notes (WHIP, PULSE, FRAMES) are kept in `scene["zd_build_notes"]`.
- build.py refuses a plan whose target/dist/lens still read "TODO" (plan_shots.py leaves them for you), a file
  that already holds a build (`scene["zd_built"]`), and `--save` over the file it opened: model in
  `scenes/scene.blend`, build into `scenes/film.blend`, and rebuild from scene.blend after any plan change.
- It also refuses, before keying anything, a shot whose beats need more frames than the shot has for them; the
  message names each such shot, the frames its beats need and the frames it has. A shot without beats counts
  its default move, which takes at least 1 frame (crash_in 18), so an odd-length shot of 23 frames or fewer,
  whipped in and out, has 0 frames for it: lengthen it by a frame or drop a whip. After the build it checks
  that every camera's timeline marker sits on its plan start (`start` + the running total of `frames`) and that
  every camera keyed exactly its shot's frames, and stops if one doesn't.
- The count is `zdstyle.timing.beat_overruns` (pure Python, with `default_beats`), and plan_shots.py drafts by
  it, so a fresh draft always fits: its crash-in hook runs at least 30 frames (the crash-in, then a whip out),
  and an odd shot of 23 frames or fewer, whipped in and out, ends a frame earlier (its cut at most ~1.5 frames
  ahead of the word), which leaves a frame between its whips. Beats you add in the director pass are yours to
  fit; build.py checks them.
- Last, the **cue check**: every arrow, pulse and glow is projected through its shot's camera on up to three of
  its frames (a pulse's held peak, an arrow from full size to the shot's end, a glow's run; never inside the
  shot's whips) and ray-cast for what hides it. Each one under the line (§4) prints as `CUE <shot> <cue> never
  shows | leaves the picture | is hidden: ...` and is kept in `scene["zd_cue_warnings"]`. These are warnings, not
  a refusal (an arrow may slide in on a whip, a part may flash half out of frame on purpose): look at those frames
  before the review. Typical fixes: shorten an arrow or move it nearer the subject (the message gives the
  picture's width at its depth), raise it clear of water, x-ray what hides a part, or move the camera.
  `"cue_check": false` in the plan skips it. Arrows carry `["zd_shot"]` and `["zd_cue"]` (their number in the
  shot), and `scripts/cue_check.py` runs the same check on a built film again after hand changes:
  `blender -b scenes/film.blend --factory-startup -P $ZD/scripts/cue_check.py -- plan/plan.json
  [--json checks/cues.json] [--shots S06,G03]`.

## 7. finish.py

`--video` (the render) + `--captions plan/captions.json` (or `--words` to make them) + `--vo` + optional
`--music` (with `--music-db`, default −16) and `--sfx` ([[time, file, gain_db], ...]) → x264 slow CRF 17,
AAC 320k, every frame of the picture. `--caption-png TEXT OUT.png` renders one caption.

The audio (since 2026-11-24, after the lifeboat film):
- Every input is made stereo before the mix (a mono voice sits in the middle at −3 dB a side, the same loudness; a
  stereo effects stem keeps its width), and the mix is padded with silence or trimmed to exactly the picture's
  length: the picture is never cut to the voice. A voice that runs past the picture's end is cut, with a warning.
- Mastering to `--lufs` (−12) with the true peak at most `--tp` (−2 dBTP) in the DELIVERED file; the WAV is held
  0.8 dB lower for AAC's overshoot. A mix whose peak-to-loudness is 9 dB or less gets one linear gain. A peaky one
  (a raw voice is often 15-21 dB) gets a two-pass dynamic loudnorm, then a gain into a limiter run at 4× the
  sample rate (true peaks), the gain tuned until it reads the target.
- The finished file is measured and printed (`finish: ... frames, channels, LUFS, true peak`). If frames were
  lost, the audio isn't stereo, the loudness is more than 0.5 LU off or the true peak is over the limit, it prints
  `finish: OFF TARGET: ...` and exits 2.
- Before the fix, on the lifeboat film: `amix duration=first` + `-shortest` cut the 166.40 s picture to the
  166.15 s voice (8 frames short), the mono voice made the whole mix mono, and one linear gain under the peak
  limit stopped at −15.5 LUFS, all without a word.

Each caption is `[t0, t1, "text"]`. An optional 4th value moves that caption alone: its baseline as a
fraction of the frame height from the top (default 1527/1920 = 0.795). Use it where the standard line would
sit on a face or on text in the picture, for example 0.26 above a face that fills the lower half. Then check
the moved caption over its real frames.

Caption width (since 2026-11-27): no caption is wider than `config.CAPTIONS["max_width_px"]`, 820 px of ink. The
reference's widest caption is 813 px ("so they couldn't grow"), and the Shorts like/comment column starts near
x 960 (840 px for a centred caption). Before, phrases were grouped by time alone: long words made 9 of 119 Sahara
phrases 856-1,062 px and 13 of 169 Padma phrases 824-1,093 px, one wider than the frame.
- `timing.caption_width_px(text)` is the ink width finish.py draws, in pure Python (plain python3 and Blender run
  it): the font's metrics are tabled in `zdstyle/capfont.py`, made by `measure/caption_font_table.py` (re-run it if
  the caption font or size changes; test_captions checks the table against Pillow and the drawn PNGs).
- `caption_phrases` splits a wider phrase with `timing.fit_width`, where the parts come out most even. It avoids a
  part under 0.15 s, a break after a STOP word while another split exists, a number split from its next word, a name
  split, and prefers a comma or a function word as the break ("behind | your heat shield"). A part still too wide is
  split again. On 62 narrations (20 films, 42 reference Shorts) it split all 122 wide phrases to fit; in 28 of the 39
  reference cases it broke where the channel's own captions do.
- A director pass that groups captions itself ends with `groups = timing.fit_widths(groups, words)` (word-index
  groups over the narration's `(onset, word)` list; `shown=` when its captions change a word's case), after any
  tidy-up that joins words.
- finish.py stops before encoding on a wider caption (exit 2, each one listed). `--wide-captions-ok` is for a single
  word too wide to split or a deliberate choice, named in the report. style_check reports the widest as
  `caption_w_max` (IN at 820 or less).

## 8. Tests (all from the skill folder)

```
python3 $ZD/scripts/tests/test_easing.py                                   # 6 presets vs measured moves, crash-in landings, filler drift
python3 $ZD/scripts/tests/test_plan_shots.py                               # 5 checks: drafts build.py accepts
python3 $ZD/scripts/tests/test_caption_width.py                            # 21 checks: widths, splits, finish.py's stop
blender -b --factory-startup --python-exit-code 1 -P $ZD/scripts/tests/blender_motion_test.py   # 27 checks, no render
$ZPY -I $ZD/scripts/tests/test_captions.py                                 # caption box, glyphs, shadow, width table
python3 $ZD/scripts/tests/test_finish.py                                   # finish.py: frames, stereo, -12 LUFS
$ZPY -I $ZD/scripts/tests/test_xray_mix.py                                 # xray_mix.py's mix and placing, no Blender
python3 $ZD/scripts/tests/whip_void_test.py [OUT_DIR]                      # 5 checks: whip_void_scan/fix, 7 small Blender runs
# these render (small EEVEE frames): through the render queue when a film may be rendering
blender -b --factory-startup --python-exit-code 1 -P $ZD/scripts/tests/xray_render_test.py -- OUT_DIR
blender -b --factory-startup --python-exit-code 1 -P $ZD/scripts/tests/floor_grade_render_test.py -- OUT_DIR
$ZPY -I $ZD/scripts/tests/xray_mix_render_test.py OUT_DIR                 # runs Blender itself, then xray_mix run
```
Expected: ALL PASS on each. Run them after changing anything in zdstyle (and test_finish after changing
finish.py: on a peaky and a tame synthetic voice shorter than a 180-frame picture, it wants all the frames, stereo
that is still stereo, −12 LUFS ±0.3 and a true peak of −2 dBTP or less after AAC; the old finish.py fails every one).
test_caption_width (since 2026-11-27) wants Pillow's ink widths to the pixel, each split rule's own result (11
mutants, one per rule or step, each fail it), every phrase of 40 long-worded narrations within 820 px with its
words, starts and timing kept, and finish.py stopping on a wide caption before it encodes.
blender_motion_test since 2026-11-24 also builds four whips into a box, a wall and a pillar (each shortened, the
camera's path out of them, the whips with room untouched), checks the frame plan against the markers, a pulse on a
shot's frame 0 and one on its last frames (moved in, the previous shot's last frame dark), xray_mix.py's fade list,
and since 2026-11-25 the floors' own light (`floor rig`: every area light off the floors and on everything else, the
floor sun on the floors only, each floor's open read as its divisor, the void's gradient on them, an old RGB to BW
floor upgraded and baked though it lies in the plan floor's plane) and the danger grade on it (`danger floor`: the
studio key's red leaves the weights at LUMA; a scene's own sun key replaces the floor sun and its red is followed).
Since 2026-11-27 it reads the crash-in's landing back from keyed cameras (`crash landing`). Into the settle drift, a
pull whip and `hook_crash_in`, the frames must follow the measured curve; into a hold, the filler drift and a push
whip, the at-rest one, each within 2e-4 ln. The speed jump at the hand-over must be at most the moves' own changes
between frames, the log must match the keys and the end framing must be unchanged. T1 is now the crash-in with its
drift after it, as plans build it. Since 2026-11-28 (`whip end margin`): EM1's default push and EM4's orbit whip-outs
end 1.5 cm short of a wall / post, which the old check (the path up to the far end) missed; both must come back
shortened, with every keyed frame and the cut frame's blur (the camera at the last frame + the shutter) at least
2 x the clip start + 0.1 m outside the surface. EM2's wall, 1 m past its push's end, leaves the push untouched.
EM3's steep push (x2 in 4 frames) ends 0.5 m short of a wall: outside 2 x the clip + 5 % of its way, but its cut
frame's blur alone carries the camera there (its unshortened twin blurs 0.39 m into the wall). A build prints EB1's
`WHIP` note in the end-margin wording. The arrow case wants `visible_shadow` off. Four mutants (no end margin, no
blur term, the 15 % rule alone, the arrow's shadow back on) each fail it. Since 2026-11-29 (`clearance blur`) it runs
cam_clearance.py on four shots: CC1, an engine push whip-out (whip_out set) whose last frame is 0.5 m clear of a wall
but whose cut frame's blur ends 0.39 m inside it; CC2, the same whip shortened by whip_room; CC3, a hand-made camera
(two LINEAR keys, LINEAR extrapolation, no whip_out, Blender's own 0.1 m clip) blurring 0.35 m into a wall; CC4,
its CONSTANT-extrapolation twin, which stops at its last key. Only CC1 and CC3 are flagged, each once, INSIDE at
f + 0.5; two mutants (no shutter-end look, RenderView dropping the subframe) each fail it. test_easing checks the same landings in pure Python and that the old at-rest
landing into the drift fails (a 1.9x jump).
Since 2026-11-29 (`filler drift`) it builds 11 shots with build.py and reads each one's leftover frames back from the
keyed cameras: FD1 the Mumbai film's S21 (a pull whip-in, pull x0.8 in 50 frames inout_sine, 16 left before a cut),
FD2 a push, FD3 a pull then a hold, FD4 a pan, FD5 a zoom out, FD6 the settle drift, FD7 a crash-in (still on its
at-rest curve within 2e-4), FD8 a pull and FD9 a jump cut continuing it with no beats (default_beats' filler, before a
pull whip-out), FD10 a pull whip-in with no beats, FD11 S44 (the last shot, 5 left). Every filler step must go the way
the last move went (out for all but FD2, FD4, FD7), the hand-over must be no bigger than the moves' own changes between
frames (the crash landing rule; S21 comes out at 0.07x, the old filler's 2.78x), a filler of 8 frames or more must end
at 0.03 ln/s, and FD9 must start at FD8's last speed. Five mutants each fail it and nothing else: the old build.py
(`drift(left, 0.03)`), a filler always going in, no ease, a hold resetting to in, no carry across the jump cut.
test_easing does the same in pure Python on 13 cases (it adds an `out_back` push, which ends settling back, and a pan
after a pull, which goes in), and the old filler after the S21 pull must fail it; the no-ease, hold-resets and
net-direction mutants each fail it. Keys of every other move are unchanged (old and new engine compared on 12 rigs,
the render tests' `hold()` cameras among them, to 1e-9).
whip_void_test (since 2026-12-08; python3 running 7 small Blender jobs one after another, about 6 s, no render) stands
a soil cross-section slab in the empty world, three shots looking level at its lower half from 5 m (35 mm, a slow pan
each, the slab's bottom edge 48 deg down from them). S01 -> S02 is a tilt-down whip of 1.2 frame widths, past that edge:
whip_void_scan.py must flag the cut on the film build.py makes (S01's whip-out, about 43 % empty world at its worst,
which must be the cut frame where its shutter closes, f60+0.5; steady 0), and S02 -> S03, the same whip at 0.4, must
pass. On a multi-scene file (a MASTER of two scene strips holding only a 2 km catch plane, SetA and SetB each built by
build.build, SetB's S03 arriving on a tilt-up whip from under its slab) both whips must be flagged in their own scenes,
nothing else, with the master edit's frames. whip_void_fix.py must try tilt down 0.96 and 0.72 (still under the slab)
and propose 0.54; a rebuild from the plan it writes must scan clean. Four mutants of voids.py each fail it: no scene
switch (the rays meet the master's catch plane: no flags), every shot measured in the first shot's scene, no horizon
filter (the sky above the slab counts), no shutter-close sample. Either the window's scene or the context override
alone passes it; voids.in_scene sets both.
The render tests: `xray_render_test` (~30 frames at a quarter size, under a minute) is an x-ray fade on a casing
with an inner liner, Transparency Overlap off (the engine) and on (Blender's default), each frame against the
one-layer mix of its two held states (`xray_sheet.png`: overlap on, the engine, the mix); run it after changing the
x-ray or the render settings. `floor_grade_render_test` (since 2026-11-25) looks at a figure on the void floor from
eye level, the floor running to its far edge behind it. Row A, the engine's rig: the void alone, the old floor
without the figure (the band, 68 levels off at its worst row), the engine's floor without it (wants the void within
1.5 levels on every row: it is 0.00), the figure on both floors (its shadow wants 0.7-1.4x the old floor's depth),
and the studio key red (the floor wants no change). Row B, a sun of the scene's own as the key: white, red read as
luminance, red followed (wants the last within 0.01 of the first, the middle 3x further). `floor_sheet.png` shows both
rows. `xray_mix_render_test` builds a casing of two objects, renders
its fade as the engine does, runs `xray_mix.py run` on it and checks the frames it placed (it also prints how far
the plain fade was from the mix).

## 9. Traps (found while building the engine)

- `--factory-startup` keeps Cube/Camera/Light in the child "Collection": clear `scene.objects`, not
  `scene.collection.objects`, or a camera can end up inside the default cube.
- One scene per .blend for renders and stills; a second scene's stills came out with the wrong camera.
- World "Generated" coordinates are the view direction; picture-space gradients need "Window".
- Pan/tilt by picture distance: angle (radians) = fw × 20.25 / lens; a single atan() came out 7 % short.
- Studio light energy: calibrate on an 18 % grey card (small Cycles CPU stills) before trusting the look;
  600 W blew light surfaces to white.
- `ShaderNodeMix` colour sockets are inputs[6], inputs[7], outputs[2]; `inputs["A"]` is the float one.

Found by the first test run (the magnets explainer, 2026-11-22), all fixed in the engine:
- **Pan sign**: +yaw turns the view LEFT. `pan(+fw)` used to add yaw, so "pan right" panned left; it now
  subtracts (+ pans right, content moves left, as measured), and `whip_arrive("pan")` matches `whip_depart`.
- **Re-running build.py on its own output doubled** cameras, lights, markers, floor and arrows (CameraRig and
  the effects always make new objects): hence the scene.blend → film.blend rule and the guard.
- **Two x-rays on one object** left a LINEAR 1 → 0 → 1 ramp between them, so the skin crept back over seconds;
  fades now hold (CONSTANT) until the next xray key.
- **Arrows** were 1.2 cm thick at every scale, never went away and had BEZIER keys; now sized by length, gone
  after their shot, LINEAR/CONSTANT.
- **Targets by name** were read at the saved file's frame, not the shot's: a moving subject was framed where it
  was at frame 1. Now read at the shot's first frame (`target_frame` for another).
- **Frame rate**: narration seconds were turned into frames at 30 while the film plays at 30000/1001 (a frame
  late per ~33 s); time conversions now use `config.FPS_REAL`.
- **Depth of field at small scale**: f/2.8 on 1-3 cm organs leaves a sub-millimetre sharp slice. Scale the
  f-number with the subject (style.md §4).
- **Word onsets** (transcribe.py): whisper's token times sat 0.2-0.58 s early after pauses; onsets now come from
  DTW word ends and the audio's pauses.

Found on the first full film (the lifeboat Short, 2026-11-22):
- **Beats longer than their shot** (guarded since 2026-11-23). build.py starts each shot on the frame after the
  previous camera's last key. A shot's beats get its frames − 1, minus the whip frames in and out (up to 11
  each, at most half the shot). Beats that asked for more made the shot run long, with no warning. Every later
  cut then landed late against the voice and the captions, and anything staged on the plan's frames jumped a
  frame before each cut. (On the lifeboat film, one montage shot ran 4 frames long, so every cut after it was
  5 frames late.) build.py now refuses such a plan before keying anything, and after the build checks that
  every camera's marker sits on its plan start (§6). plan_shots.py drafted such shots too (38 % of drafts on
  the 42 reference narrations: short odd shots whipped in and out, and crash-in hooks under 30 frames); since
  2026-11-24 it counts frames with build.py's function and drafts none.

Found in the lifeboat film's final render (2026-11-23/24), all fixed in the engine since 2026-11-24:
- **Flashes snapped off.** `highlight_pulse` fell linearly (0.637, 0.425, 0.213, 0 of the mix), but at emission
  strength 4 even a quarter of the peak reads full yellow: a flash on a big area (tanks a third of the frame, ten
  seats, a strap across a face) stayed full-on to its last fall frame and vanished in one, a frame_check pop of
  8-29. The fall is now 0.30 / 0.12 / 0.04 of the peak, then 0, and dims visibly every frame (`fx._fall`).
- **The x-ray fade flashed the casing's liner.** A BLENDED material with Transparency Overlap on (Blender's
  default) is drawn opaque while its alpha is exactly 1; the moment alpha dips under 1 (0.997 inside the first
  fade frame's shutter) EEVEE blends the mesh's faces in index order with no depth between them, and the casing's
  own inner liner drew over its skin: the hull went flat grey, then pink, for the fade's first 3-8 frames, before
  the x-ray look. `xray_fade` now turns overlap off (one layer, the nearest surface). xray_render_test.py renders
  both: overlap on is off the one-layer mix by up to 0.23 (linear RMS); the engine's stays within 0.013. With
  overlap off a glassy casing (alpha 0.1-0.3) shows one layer, not its far wall through its near one.
- **Planned cues never reached the picture.** L06's arrows stood wholly above a 50 mm close-up; S06's 0.65 m arrows
  began beside an 18 mm camera, so only their tips touched the left edge; G03's arrow sat 1.2 m above a sea whose
  waves hid it; F04's flashing tanks were behind a seat column; G07 flashed the tanks and seats inside a closed
  hull. frame_check passes all of these (nothing in the frames is broken, the cue is just not there). build.py now
  runs the cue check (§6); on that film's scene it flags every one of them, and none of the fixed ones.

Found in the wing-fuel film's render (2026-11-24), the first four guarded in the engine since:
- **A push whip flew into the subject.** B01 framed the 777 head-on from 87 m; its default x3.63 whip-out ended
  24 m from the plane's centre, inside the nose (30 m out): two flat grey frames, blurred, which no review still
  landed on. build.py now shortens every push, pull and orbit whip that would run into something (§6, `WHIP`).
- **A pulse lit the previous shot.** L04's first rib pulse rose a frame before L04's cut, and the START shutter put
  its first lime glow on L03's last frame. Pulses now stay in their shot (§6, `PULSE`).
- **The danger grade drew a dark band** across the void behind the pilot (A04): the floor read the red key's
  luminance. The floor now follows the key (§3).
- **frame_check made no pop checks**: without `--plan` or `--cuts` it skips first_pop, last_pop, pop and fast, and
  zack-d made no camera plan. build.py writes `plan/frame_plan.json` (§6); use `--plan plan/frame_plan.json --fps 30`.
- **The x-ray fade still flashed when the casing is several objects.** Transparency Overlap off sorts each object's
  own faces; separate blended objects are drawn in object order, so the wing's grey trim panels drew over its white
  skin for the fade's first frames (S03 557). `scripts/xray_mix.py` renders each fade's two held states and mixes
  them by the fade's curve, which is what a one-layer fade looks like; run it on every film with x-rays (SKILL.md
  step 7). One fade and one pass per Blender process: holding several fades in one process left a stale alpha
  (C01's wings came out opaque).
- **A clearance check counting back faces per object missed a split shell** (the nose is FuselageL + FuselageR, the
  rays split between them): `scripts/cam_clearance.py` counts them over all objects.
- **People staged with a project's people library** (the lifeboat and wing-fuel films' people.py) are loaded with
  their viewport modifiers off for speed (`Actor.fast()`); a build that saves without `people.restore_all()` leaves
  every check that runs in the viewport (glitch hunt, clip, motion, cue and clearance checks) looking at rest-pose
  bodies while the render poses them. Restore before saving.
- **Scale and offset matrices in the wrong order**: `Matrix.Translation(v) @ Matrix.Diagonal(s)` moves by v
  unscaled, `Matrix.Diagonal(s) @ Matrix.Translation(v)` moves by v scaled; the wing-fuel tanks' fuel cutters were
  built the first way and sat 2.5-5.5 m above their fuel, so every level key left the tanks full and no review saw
  it (a full tank looks plausible). Check a generated helper's bounds against what it should cut.

Found in the zack-d render tests (2026-11-25), guarded since (§3, the floors' own light):
- **The default floor sank under the horizon.** The studio rig is three area lights 4 m from the subject; on the
  floor their light falls off, and the floor divided it by a fixed lit_level 0.9. From eye level the far floor read
  (80, 118, 135) against the void's (126, 188, 218), a band about an eighth of the frame tall, and even at the
  subject's feet EEVEE read 0.86 at most, so the floor was nowhere quite the void. No delivered film showed it: the
  wing-fuel film lit its floors with its own sun, and the lifeboat and train films' void shots never had the floor
  in view. Only the floor test's still did: the old test compared the danger floor with the normal one, which had the
  band too.
- **EEVEE draws big area lights darker than Cycles does**: on the studio floor up to 20 % darker under the low fill,
  about 10 % near the subject, and not by one factor (its LTC approximation). A Cycles bake can't stand in for EEVEE's
  area light. Suns and the world it renders as Cycles does (0.05 %).
- **A light-linking collection's `collection_objects` take no names** (`TypeError: does not support string lookups`)
  and its items have no `.object`: they run in `coll.objects`' order, so index by that.
- **A light made a moment ago has an identity `matrix_world`** until the view layer updates: a sun aimed along it
  pointed straight down. `floor_rig` updates the view layers first.
- **Two floors in one plane bake black**: each stops every ray leaving the other. `floor_rig` bakes each alone.

Found on the Sahara and Padma films (2026-11-27), guarded since (§7, caption width):
- **Nothing capped a caption's width.** caption_phrases grouped 1-4 words by time alone and finish.py drew whatever
  it got, so long words ("maintenance bases", "once-in-a-century") made captions 824-1,093 px wide, under the Shorts
  like/comment column and once past both edges of the frame. No check looked at width (the style check's caption
  metrics were position, words and seconds). A director pass that groups captions itself (word-index breaks) ends
  with `timing.fit_widths`, and finish.py now stops on anything wider than 820 px.

Found in the Padma film's final frame check (2026-11-27), fixed in the engine since (§2):
- **Every crash-in stood still for a frame, then snapped back.** `easing.CURVES["crash_in"]` was the 9/11 fit with
  its end control point clamped from y 1.076 to 1, so the push landed at zero speed. The settle drift after it starts
  at full speed backwards from its first frame. The steps were +0.0082, +0.0027, then -0.0100 ln a frame: a speed
  jump 1.9x anything inside the push, and frame_check flagged it as a freeze (S01 f19). The film was patched per shot
  (its tools/fix_crash_in.py). The engine now keys the fit as measured when the next move drifts back. Unclamped
  everywhere would have been wrong: before a hold, an orbit or the forward filler drift, the overshoot's slow
  backward motion would stop dead or turn round again, so those keep the at-rest landing.

Found on the hyperloop film (2026-11-28), guarded in the engine since:
- **A push whip-out ended millimetres short of the pod.** S07's default x3.63 stopped just before Pod_LA's skin. Whip
  room tested the path only up to the camera's last key, so it passed; the film's 5.8 cm clip start cut into the
  skin and the cut frame rendered black (cam_clearance.py's TOUCH caught it). The cut frame's blur also carries the
  camera on past its last key (finish()'s LINEAR extrapolation, the START shutter): from 1.5 cm short of a wall, the
  default push's blur ends 0.33 m inside it. Whip room now tests the end margin past the far end (§4, §6), and
  since 2026-11-29 cam_clearance.py also looks at each shot's cut frame where its shutter closes (`f612+0.5`), so a
  hand-made camera blurring into something past its last key is flagged too: no whole frame shows that.
- **Arrows cast shadows.** Emissive arrows beside a subject threw arrow shapes onto the void floor and onto the parts
  they pointed at (the film switched them off in its own post-build). `fx.arrow` sets `visible_shadow` off.

Found on the Mumbai buried-TBM film (2026-11-29), fixed in the engine since (§2, the filler drift):
- **The filler drift always went forward.** build.py filled a shot's leftover frames with `drift(left, 0.03)`: +0.03
  ln/s from its first frame, whatever came before. A pull-out that eased to rest (inout_sine) stopped and then crept
  back in until the cut: S21 (a pull whip-in, pull x0.8 in 50 frames, 16 frames left before a cut) about 2.5 % back in
  over 17 frames, S44 0.4 % over its last 5 (a scale fit between rendered frames). frame_check doesn't flag it (the
  speed is low, and its step at the turn is under its jump line). In the 12 plans then on this Mac, 56 shots had filler
  after a pull and 14 after a settle drift, which turned from -0.0100 to +0.0010 ln a frame in one frame. The channel
  never does this: after a pull-out slows, 23 of 35 keep drifting back (style.md §5). The filler now goes the way the
  last move went and eases in from its last step. The delivered film keeps its approved cameras.

Found on the Europe–Africa tunnel film (2026-12-08), a check since (§10):
- **Whips past a set's edge.** 12 of 110 whips swung past a diorama set's edge (under the soil cross-section slab,
  beside the map tile) and showed the empty world for 1–7 frames; whip_room and cam_clearance.py test only the camera
  against geometry, so only the frame review after the render saw it. With a 13th cut (G05: an orbit whip-out passing
  1.7 m over a lorry without touching it) 308 frames were re-rendered.
- **Ray casts in a multi-scene file meet the window's scene.** A whip-room check run there cast into the MASTER (no
  geometry) and never shortened a whip; a void scan would see void everywhere or nowhere. Switch the window's scene and
  override the context's scene and view layer per shot scene (`voids.in_scene`).

The engine doesn't guard against this one yet:
- **x-ray restores on the shot's last frame.** A restore key (`["xray", [obj], F, 1.0, 0]`) at
  F = `frames` − 1 puts the casing back one frame before the cut, so it pops for one frame. Put the restore
  on the cut instead, at F = the shot's `frames` (the next shot's first frame).

## 10. Whips past a set's edge (whip_void_scan.py, whip_void_fix.py, voids.py)

A set that isn't a closed world (a soil cross-section slab, a satellite map tile, a terrain patch, a roofless room) has
nothing past its edges but the world background. A whip that swings past an edge shows it for a few frames: a flat
navy or grey gradient with the set's straight edge across it, which reads as a glitch. whip_room and cam_clearance.py
test the camera against geometry, not what the picture shows, so neither sees it.

```
blender -b PROJECT/scenes/film.blend --factory-startup -P $ZD/scripts/whip_void_scan.py -- \
    --json PROJECT/checks/whip_void.json [--plan PROJECT/plan/plan.json] [--shots S01,S02] [--over 0.10]
blender -b PROJECT/scenes/scene.blend --factory-startup -P $ZD/scripts/whip_void_fix.py -- PROJECT/plan/plan.json \
    --scan PROJECT/checks/whip_void.json --out PROJECT/checks/whip_void_fix.json --write PROJECT/plan/plan_voidfix.json
```

- **The measure** (`voids.void_share`): 144 rays (9 × 16) through the picture. A ray pointing below the horizon (its
  direction's z under −0.02) that meets nothing the render shows is empty world (`clearance.RenderView`: render-hidden
  objects and x-rayed casings out of the way). Above the horizon, nothing is the sky the set was made to have.
- **The scan**: every whip frame (11 in, 11 out, or half a short shot) at f and at f + 0.5, where the START shutter
  closes (a whip-out's cut frame blurs on past its last key), against the most void of five steady frames between the
  shot's whips. A whip showing more than 10 % of the picture over that prints a `VOID` line and goes in `cuts`; a cut
  is named by the shot it whips into (its plan entry holds the whip). Shots are the cameras bound to markers in every
  scene (in a scene without markers, scene strips that pick a camera), so a single-scene film.blend and a multi-scene
  file both work; frames are each scene's own, and the master edit's where scene strips show that scene.
- **Designed backdrops**: a model on the void, a lab on a dark void, a set floating in the sky show void in steady
  frames too. Measuring against those frames keeps most of their whips quiet; where the steady frames are 15 % void or
  more the line ends `BACKDROP?`. Judge those by eye in the review. A zack-d void explainer with no floor is that case.
- **The fix** (`whip_void_fix.py`) tries, per flagged cut (`voids.candidates`): pan / tilt at 0.8, 0.6, 0.45 of its
  amount, the opposite direction and then the other axis at its amount and at 0.6 of it, then a push (default, x1.6);
  orbit at 0.7, 0.5, 0.3, the other way, pans and tilts at 1.2 and 0.72, a push; push / pull nearer x1, then pans and
  tilts. Each round builds the film in memory (scene.blend reopened, build.build, the cue check off and the floors'
  light bake skipped: neither moves a camera; whip_room still shortens what it would), all pending cuts at once. A
  candidate passes at 3 % or less over steady on both sides of the cut; a last round measures every choice together.
  `--cands '{"S07": [["pan", "left", 0.8], ["cut"]]}'` sets a cut's list (["cut"] is a hard cut). `--write` writes a
  plan with the choices and a `whip_void_fix` note per changed shot (a backup first when it is the plan itself).
  A camera pass whose cameras a project script builds in place (a multi-scene film): open the built film and pass
  `--builder tools/build_cameras.py [--builder-args "..."]`; it runs with `-- ROUND_PLAN [args]` each round.
- Then rebuild from the written plan, run whip_void_scan.py and cam_clearance.py again, and look at the changed whips
  in the review: a smaller whip may read too tame, where a hard cut or a new framing serves better.
- Found on the Europe–Africa tunnel film (2026-12-08, §9). A whip out of a wide shot of a slab (58 m out) showed void
  in every pan and tilt direction; only a push stayed on the set. The test is `tests/whip_void_test.py` (§8).
- Checked on that film's own files (16 shot scenes under a master edit, 64 shots, 110 whips, 18 s): on the approved
  file before its fix the scan flags exactly the 12 cuts fixed by hand there, plus 4 on designed backdrops (a tunnel
  tube and a lab on dark voids; 2 of them with steady frames under 15 % void, so no `BACKDROP?`); on the delivered file
  only those 4. With the project's build_cameras.py as `--builder`, the fix proposes pan 0.72 for C04 and K01 (fixed by
  hand at 0.8 there), in 3 builds.

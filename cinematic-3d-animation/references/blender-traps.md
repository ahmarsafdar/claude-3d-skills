# Blender traps that cost real time on this user's films

Each trap comes with how it showed up and the fix. Most were hit on Blender 5.2 with EEVEE, headless.

## Transforms and parenting

- **`matrix_world` is stale until `bpy.context.view_layer.update()`.**
  - Re-parenting a child "keeping its world matrix" right after creating or moving the parent applies the parent's
    transform twice, or loses it.
  - This is how the backpack floated 1 m above the hero's head.
  - Always update between setting a parent and reading or setting `matrix_world`.
- **Parenting to a bone:** rotation (0, 0, 0) means the bone's tilted frame. Put a world-aligned mount empty on the
  bone and parent under that.
- **Curve hooks add the empty's world position** to the point, so start hooked points at (0, 0, 0).

## Keys and visibility

- **Keys a fraction of a second apart round onto one frame.** "Off at t−0.01, on at t" lands both on one frame, and
  the later key wins. Lights, props and rim lights then burn from frame 1. Key on whole frames: f0−1 off, f0 on.
  - Soyuz (2026-11-20): `key_burn` keyed the 6000 W rocket light off at t − 0.3 s and on at t − 0.27 s. 0.03 s is
    0.9 of a frame, and both rounded to frame 3981 (3979.5 and 3980.4 round to 3980, +1). With the off-key gone the
    light slid from 0 (f3162) to 4800 W (f3981) through G04-G08: 158-1950 W under the capsule, a warm patch on the
    grass.
  - The same light's G03 burn faded over the 8 frames after the cut, so G04 opened blown out and snapped dark at
    f3162.
  - Neither is a pop, so nothing saw them before the final frames.
  - `scripts/key_check.py` finds both on the scene file (RAMP, SPILL), and `key_check.watch()` in the build prints
    CLASH when a key replaces another. A lost key leaves no trace in the saved file.
- **LINEAR keys are no switch.** Two keys meant as "on" then "off" with LINEAR (or BEZIER) between them fade across
  everything in between: the Soyuz cabin sun faded 4 → 0 over A03-A05 that way. Hold values with CONSTANT keys.
- **Custom fade properties** (a `vis` property driving materials) default to 0 or are missing, so an object can be
  built, animated and never rendered. Set the property, and check that the object appears in a still.
- **Objects faded to 0 still cost render time.** Key `hide_render` wherever the fade is about 0.
- **A part hidden until a threshold pops in with the shape it has at that moment.** A `hide_render` driven by a value
  ("drift >= 0.3", "reveal > 0.001") or keyed off mid-shot shows the whole part on the frame the value crosses, at
  whatever place and height it waits, and the camera sees it appear wherever nothing covers it.
  - The Haramain tunnel Short (2026-11-26): the sand inside the box tunnel's mouth (TU_BoxCreep) was hidden until
    drift 0.3, U06's frame 3801. Its side rows waited 3 cm under the walkway tops, but the walkways start 10.5 m
    inside, so in the mouth a flat shelf with a 1.13 m step face popped in along both sides and floated there.
    glitch_hunt (every 8th frame) and the stills missed it; frame_check found it on the rendered frames.
  - The fix lowered only the rows in the mouth. The step face between the floor rows and the side rows still stood
    in view further in (y 2.8 m, x 13-40 m), and it popped in as a pale slab in the delivered film. `popin_check.py`
    found it afterwards.
  - Check what hides the part on that frame along its whole length, not only where it was meant to wait. Start it
    where nothing can show it (under the floor, at zero size, fully transparent), or switch it on at a cut.
  - `scripts/popin_check.py` finds every render-visibility switch inside a shot (drivers, keys, NLA) and measures
    how much of the part the shot camera sees on its first visible frame: object IDs with and without it, then the
    film's look. The tunnel film's 4,757 frames step in 2.5 min.
- **Timeline markers bound to cameras override `scene.camera`.** Clear the markers for an overview render from
  another camera.
- **Solid view ignores fades done in materials.** A prop faded in by a `vis` property shows in Solid shading before
  it appears in the render.
  - `review_view.py` draws anything that won't render on a frame as wire, which isn't drawn at all with overlays
    off.
  - Hiding it instead (the eye) could stop Blender evaluating it, and then it would never come back.

## Shading

- **Primitives and bmesh-built meshes come out flat-shaded.** `primitive_uv_sphere_add`, `primitive_cylinder_add`
  and bmesh meshes have every face flat, so a close-up shows facets along the outline and in the highlights.
  - Shade Smooth, or add Smooth by Angle at about 30 degrees, when building them.
  - `render_guard.py --check` lists curved surfaces still shaded flat. On the deep-sea film it found 24: springs,
    panel lamps, silt puffs, the cabin panel, the match flame.
  - Imported models usually carry custom normals, and the check leaves them alone.
- **Smooth shading doesn't round an outline.** A cylinder seen big in a close-up still shows corners along its
  silhouette. Add segments, or a Subdivision Surface whose render levels are at least the viewport's.

## Command line

- **Blender reads nothing after `--`.** Its own `-s`, `-e`, `-a`, `-f` and `-o` go before it, and a script's options
  after it: `-P render_guard.py -s 1 -e 300 -a -- --draft`. The other way round, the render never starts.
- **A `-P` script sees the whole command line,** including what follows `--`, even though it runs before `-a`.
- **A .blend copied into another folder loses its textures.** Its relative paths (`//../assets/...`) were written for
  the folder it was saved in, so a copy in `scenes/backups/` finds none of its images and EEVEE draws them pink
  (the tunnel Short's backup: 320 of 322 images missing). Make a backup with Blender's own save
  (`bpy.ops.wm.save_as_mainfile(filepath=..., copy=True)` remaps relative paths), not `cp`, or test the copy with its
  paths re-based. `popin_check.py` warns when images are missing.

## Render speed

- **Never run two Blender jobs at once:** each takes about twice as long.
  - On 2026-11-13, three film renders ran at full speed beside one test job. With three test-still jobs added,
    they slowed 3-20x (Earthquake fell from about 350 frames per 20 min to 17).
  - Send video renders through `scripts/render_queue.py`. It starts one only when no Blender `-a` render runs, and
    the guard waits for an older render as a backstop.
- **A laptop on battery:**
  - throttles as the charge falls, then sleeps at 1 %, even under `caffeinate` (`-s` only holds on AC);
  - check `pmset -g batt` before a multi-hour render;
  - `pmset -g log | grep -E 'Sleep|Wake'` finds a stall.
- **"Charging" can still mean draining.**
  - With several renders running, the 60 W charger lost: the battery fell from 20 % to 8 % while `pmset -g batt`
    said "AC Power … charging".
  - The real sign is the battery's current: `ioreg -rn AppleSmartBattery | grep '"Amperage"'`. It prints as an
    unsigned 64-bit number, so a huge value is negative: subtract 2^64 (−1,500 mA means draining).
  - Load `scripts/render_guard.py` before every long render. It pauses on battery, or under 12 % while draining,
    charges 3 % before resuming, and prints progress.
- **`-f a,b,c` renders add about 4 s of scene sync per frame.** Time with a real `-s N -e M -a` range.
- **EEVEE "Shadow buffer full":**
  - turn off `visible_shadow` on far objects;
  - strand hair casting shadows cost about 8 s a frame (use a sparse shadow-only proxy);
  - point lights with cube shadows overflow it.
- **Re-render only what changed:** `-s first -e last -a` over the affected frames, then re-run the finish step.

## Render hangs

- **Headless EEVEE can freeze for good on a GPU readback.**
  - The fire film's render stopped on frame 2297, 4.5 h in (2026-11-15, on AC power).
  - There was no new frame for 9 minutes and no error. The log ended at "Rendering 1 / 32 samples".
  - Blender sat in state S with its CPU time not moving. The GPU was only 19 % busy.
- **Suspect the shared GPU, not the frame:**
  - another session's Blender stills job froze in the same minute;
  - the five frames before took 100–130 s each instead of 5 s;
  - the same frame rendered in 20 s after a restart.
  - Many Blender jobs and an Arnold render were sharing the Mac.
- **Tell a hang from a slow frame by CPU time:** `ps -o stat=,time= -p PID` twice, a minute apart. A slow frame keeps
  using CPU; a hung one doesn't.
- **Confirm it with the stack:** `sample PID 2 -file stack.txt`.
  - The hang shows the main thread in `eevee::ShadowModule::shadow_update_finished` → `gpu::MTLStorageBuf::read` →
    `usleep`. That is a readback whose GPU fence never signals, and it doesn't recover by itself.
  - A main thread inside Python (`_PyEval_EvalFrameDefault`, `time_sleep`) is a script waiting on purpose, such as
    render_guard pausing for power or a project's render setup pausing on battery. Leave that alone: it looks just
    like a hang (no new frame, no CPU).
- **Resume by PID, never by name:**
  - kill that exact Blender PID (other sessions' Blender jobs share the Mac), and check `ps`;
  - run the same command again;
  - with `use_overwrite = False` it picks up at the first missing frame. Delete a half-written frame first (an empty
    file, or a PNG that doesn't end in IEND), or Blender skips it as done.
  - The first frame after the fire film's restart matched its neighbours: no visible jump.
- **Let `scripts/render_watchdog.py` do it.** It wraps the render_queue.py command, does all of the above by itself,
  and saves each stall's stack (SKILL.md step 7).
- **Stopping a render's task or its queue kills the render.**
  - Stopping the Claude Code background task that ran render_queue.py killed its Blender and caffeinate too
    (2026-11-15).
  - Even a plain `kill` (SIGTERM) of the queue kills its render. The queue exits through Python's `subprocess.call`,
    which SIGKILLs its child, and that child is Blender: caffeinate hands its own process to Blender (ps shows
    render_queue → Blender → caffeinate).
  - Only SIGKILL to the queue alone leaves the render running.
  - Check `ps` after any stop.

## Motion blur and cuts

- **A centred shutter smears anything that jumps into place on a cut.**
  - With `motion_blur_position = "CENTER"` (shutter 0.3), a shot's first frame also samples 0.15 frame before the
    cut, where the sub or the hero still sat in the previous shot's place. The jump shows as a streak.
  - 9 of the deep-sea film's 67 first frames came out like that.
  - Stills, `check_cameras.py` and pop renders run without motion blur, so nothing before the full render shows it.
- **Render with `scene.render.motion_blur_position = "START"`:** the shutter opens on the frame.
  `render_guard.py` warns when it isn't.
- **Then check the real frames** with `frame_check.py`. A smeared first frame shows as a first-frame pop: its first
  step is much bigger than the second.
- **Fix one by re-rendering that frame alone:** `fix_frames.py -- renders/fix start:F`, then swap it in and keep the
  original.
  - A `center:` re-render of an untouched deep-sea frame matched the full render: mean difference 0.00 of 255, with
    0.01 % of values one level off (GPU rounding; two re-renders differ that much too). A swapped frame leaves no
    seam.
- **START moves the risk to a shot's last frame.** That frame's shutter now runs 0.3 frame past it, toward the cut.
  - Anything keyed to move between the last frame and the cut, rather than step on the cut, smears there.
  - The deep-sea W01's last frame (2298) shows it. The hero's spine pose was keyed BEZIER from 2298 into W02's pose
    at 2299, so it was already blurred under CENTER: a step of 1.98 out of the sharp frame before.
  - Re-rendered with START it smeared nearly twice as much: a step of 3.7, eyes doubled.
  - frame_qc's mean-only pop rule missed it. `frame_check.py` finds it with the 98th-percentile change.
- **Key cut jumps CONSTANT,** so a pose or position changes exactly on the cut frame. `fix_frames.py diag:` labels each
  change "steps at F" or "slides F-G". A slide out of a shot's last frame is the one to fix.
- **Fix a smeared last frame with `end:`** (the shutter closes on the frame): W01's step fell to 0.02.
- **camrig keys one frame past each shot's last** (aim, target, roll, lens and focus, extrapolated), so under START
  the last frame's shutter sees the camera keep moving.
  - Before that key (added 2026-11-13) the camera held still after its last key: on the lightning rod film the last
    frame of every whip-out rendered sharp after its blurred ones (frames 314 and 585), one crisp frame of the wrong
    thing before the cut.
  - A film built before then keeps those frames until it is rebuilt and they are rendered again. `frame_check.py`
    does not flag them (a sharp frame after a blur is not a pop): look at the last two frames before each whip.
- **One motion-blur step can change a glow's brightness.** With EEVEE's default `motion_blur_steps = 1`, Soyuz D02's
  x-ray shell (emission + transparent) shaded 133 → 111 of 255 from f613 to f614 while nothing moved but the camera.
  - The frame check saw it as a pop.
  - `scene.eevee.motion_blur_steps = 4` held it at 123, its value with blur off.
  - Steps multiply the render time, so give them only to such shots (the Soyuz render setup read `SY_MB_STEPS`).
  - Test a frame with blur off and on when a shot has a see-through glowing shell.
- **The shutter can hide a move.** Soyuz L04's wind-up swung his glove through a 65 mm close-up for one frame (f4206).
  - The START shutter (0.3) sees only f to f + 0.3. So key the arm's pose of f4205 again at 4206.3, and its f4207
    pose at f4207 (`final_fixes.arm_clear_of_lens`).
  - The glove now travels while the shutter is closed: f4206 still shows the old pose, f4207 the new one.
  - Any fast limb or prop crossing a close-up between two frames can be hidden this way, without changing the
    action.

## Cameras looking straight down

- **TRACK_TO with world Z up flips the picture near vertical.** Looking straight down, "up" follows the view's
  heading. When the subject passes under the lens the heading turns 180 degrees in a few frames, and so does the
  picture.
  - Soyuz R07, a fixed camera over the falling capsule, spun 180 degrees over f1444-1448: a motion-blurred swirl,
    and a 3-degree aim jump.
  - camrig's target solve has the same blind spot. On a crane from overhead it can sit a few degrees on the wrong
    side of vertical, then jump across: 5.4 degrees in one frame in the test scene.
- **The fix is a held up.** Give the shot one up direction for the whole shot: TRACK_TO's Target Z, or bake the aim
  per frame with that up, as `final_fixes.steady_roll` did on Soyuz.
  - camrig does this by itself within 10 degrees of vertical (`S(up=...)`).
  - `check_cameras.py` flags ROLL (the picture turning over 6 degrees in a frame) on anything left: the old R07
    gives ROLL 113.
- **Panning through the vertical twists the picture.** Soyuz P01's pan from the porthole down onto his face passed
  16 degrees off vertical, and the picture turned about 120 degrees in 10 frames (28 in one).
  - A pan near vertical rolls the picture by about the pan's turn times the sine of the tilt.
  - Pan around the vertical instead of through it, or hold the up.

## Overlaps and smears

- **Bones can't show a prop through a palm.** `interaction_check.py contact` measures the bones, which run inside
  the fingers: on the fire film it read the 2 cm drill spindle through his palms as touching. Test the skin with
  `interaction_check.py clip`.
- **Noise on a spine adds up at the head.** NOISE modifiers on each spine bone (a shiver) move the head by all of
  them together. In the fire film's close-up his eyes and lips streaked 15-16 px a frame under the 0.3 shutter. In
  close-ups keep the noise below the neck, or hold the head against it.
- **A shake faster than about 4 frames a cycle can't read at 24 fps.** The fire film's jaw chatter (3.2 degrees,
  0.11 s a cycle: 2.6 frames) landed on near-random positions and streaked 13 px; at 2 degrees and 0.2 s a cycle it
  was clean. `motion_check.py` flags it as SMEAR.

## Weight and physics

- **A pose set by the hips' height floats.** The fire film's kneels and sits were keyed by the root's height alone.
  - His knee joints sat 19-24 cm above the floor in kneels (A03, B05), and his seat 11 cm up in the cold hook.
    Under his centre of mass his body was 8-20 cm above the floor in 44 of 67 shots.
  - Nothing showed it: fur hems and the shot framing hid the gap in the stills and the shot cameras. `clip` tests
    him against himself and his props, `contact` and `feet` test hands and feet, never what he kneels or sits on.
  - Pose from the support up (the knee or the seat on its surface, then the hips), and look from the side at floor
    height. `physics_check.py` finds it as TIPPING "sitting or kneeling on nothing".
- **Timeline markers bound to cameras take over `scene.camera` on every frame change.** A script that renders from
  its own camera gets the shot camera instead. Unbind them first (`m.camera = None`), in a script that never saves.
- **Geometry Nodes bursts look like fixed scenery to a script.** The fire film's sparks, embers, dust and breath
  puffs come from Geometry Nodes reading the scene time: no keys, no constraints, yet they change every frame. Breath
  puffs read as something his head rested on. Look for Scene Time or a simulation zone in the node tree
  (`physics_check.py` does) before treating an object as scenery.
- **Visibility keys don't move anything.** A set piece keyed only to show and hide between shots has an action. The
  fur bed was thrown out as "moving" until "moves" was judged by its matrix across the shot, and A01's knees on the
  rug read as hovering.

## Grass fields and per-shot keys (Zama, 2026-11-18)

- **Per-shot visibility keys touch only `hide_render`.** A build that keyed each object's visibility, then set every
  curve of that object to CONSTANT, turned the heroes' breath keys into pops every 10 frames (motion_check: hands
  and a held branch jumping 30-50 px), and stopped keyed dust boxes from drifting.
- **Dense grass goes black in EEVEE when side-lit.** Thin vertical blades catch about 15 % of a side sun, and a field
  of them reads near-black even though shadows, ray tracing and the shadow pool are all fine. Bend the blade normals
  up (custom split normals ~ normalize(n * 0.35 + Z)), switch off the grass's own shadows, and keep the roots
  bright; measure the frame's ground luminance against the reference rather than trusting a thumbnail sheet.
- **One grass object per shot**, keyed visible only in its shot, placed only where that camera looks (dense near the
  lens, fading to nothing by ~160 m). A low shot's dense grass otherwise shows as dark blotches in an aerial, and
  only the current shot's grass is evaluated per frame.
- **Trample only under troops that stand still.** Static grass can't spring back, so trampling a charge's whole
  path mows it before the animals arrive.
- **glitch_hunt INSIDE on foliage** is the back of double-sided blades, not a hole; the hunt skips "grass" names and
  materials.

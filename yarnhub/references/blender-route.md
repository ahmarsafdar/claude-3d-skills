# The Blender route

How a plan becomes a rendered film in Blender. Read it before writing the scene script and again before the
checks. The cinematic-3d-animation skill (`$CINE`) owns the rules for assets, physics, the glitch hunt, the review
and the render; this file says how they are met for this style and where this skill's tools come in.
`$YH`, `$CINE`, `$PY` and `$BLENDER` are the names `SKILL.md` gives.

Contents: 1 the two files · 2 subjects and points · 3 stand-ins first · 4 real models · 5 people ·
6 effects · 7 the look · 8 weight · 9 the build · 10 the checks · 11 the review · 12 the render ·
13 changing a shot

## 1. The two files

| File | Holds | Made by |
|---|---|---|
| `scenes/scene.blend` | the animated world: ground, set, every subject and what it does. No film cameras, no effects, no look | `scripts/<name>_scene.py`, which you write |
| `scenes/film.blend` | the same world plus the gun beats, one camera a shot, the look and the render settings | `build.py`, from the plan |

`build.py` never saves over `scene.blend`, so the build can be run again whenever the plan or the scene changes.

## 2. Subjects and points

The plan names things; the scene must carry them under those names. That contract is what lets a plan written
in words become cameras without anyone typing coordinates.

- A **subject** is an empty `SUBJ_<name>` on the ground under the thing's centre, facing along its local -Y, with
  a custom property `size` = [length, width, height] in metres.
- Its **parts**, where it has them: `<name>_body` (rocks on the suspension), `<name>_turret` (turns),
  `<name>_gun` (elevates), `<name>_barrel` (recoils). The effects key these by name.
- A **point** is an empty `PT_<name>.<point>` on one of its parts, facing along its local -Y.
- A plan can also say `"<name>"` (the ground under it), `"<name>.mid"` and `"<name>.top"`: those come from `size`.
- A heading is a compass bearing: 0 faces +Y, 90 faces +X. Units are metres; times are seconds of the narration.

| Stand-in | Points it carries |
|---|---|
| `tank` | muzzle (on the barrel, it recoils), bore (the muzzle at rest), commander (his head in the hatch), sight, front, rear, side_l, side_r |
| `vehicle` (ship, truck, gun pit) | front, rear, side_l, side_r (on the hull's faces), top, bridge (on the raised block's roof, just behind its front edge), commander (the same place), sight (just ahead of that edge) |
| `aircraft` | front (the nose), rear, side_l, side_r, wing_l, wing_r, top, pilot (his head), commander (the same place), sight (just ahead of his face) |
| `gun` (added to any subject) | muzzle, bore (the middle of the row when `barrels=2` or more); a second gun named `"2"` gives muzzle2, bore2 |
| `person` | head, eyes, hands |
| `interior` (the set `<vehicle>_in`) | gunner (his eyes), commander, loader, lever (the firing control), breech |
| `landmark` | top |

`point(subject, name, local, on=part)` adds one more point: a periscope, a radio. `part(subject, name, kind, dims,
at)` adds one more shape to a subject: a funnel, a mast, a barbette, the after half of a hull that will break
away. It rides on `<name>_body` unless `on=` names another part, and it is an object like any other: key it.

## 3. Stand-ins first

The cut, the cameras, the cards and the sound are planned and approved on simple shapes, the way a studio blocks
a scene before it animates it. Copy `assets/example/example_scene.py` to `scripts/<name>_scene.py` and make it the
film's world with `yhstyle/blockout.py`:

```python
B.reset(film); B.ground(700.0)
B.block("east_row", (17, 32), (18, 36, 16), BRICK)             # the set
B.tank("pershing", (0, 66), 180, length=6.33, width=3.51, height=2.78, gun=4.1)
B.person("earley", (5.5, 13.0), 110)
B.interior("pershing_in", (300, 300), 180, gunner_side=-1)     # the turret, as a film set, far from the battle
B.drive("pershing", [(0.0, 0, 66, 180), (18.0, 0, 40, 180), ...])   # (t, x, y, heading)
B.traverse("panther", [(40.0, 0), (47.2, -46)])                # (t, degrees against the hull)
```
```bash
nice -n 19 $BLENDER -b --factory-startup --python-exit-code 1 -P scripts/<name>_scene.py -- .
```

- Give stand-ins the real machine's length, width, height and gun length, and real speeds and turret rates
  (`drive` and `traverse` print them). A plan approved on wrong sizes does not survive the real model.
- **Ships** sit on `B.sea()` in place of the ground, each a `vehicle` with its real draught and mass, its guns
  added with `gun` and laid on the target with `aim`:
  ```python
  B.sea(60000.0)
  B.vehicle("hood", (0, 0, 0), 55, size=(262.3, 31.8, 26.0), top=0.65, mass=46680, draught=9.8, crew=True)
  B.gun("hood", (0, -78, 10.8), 16.0, house=(10.5, 13.0, 3.6), barrels=2)   # its pivot (x left, y back, z up), barrel length
  B.part("hood", "funnel", "disc", (4.5, 12.0), (0, 8, 31.5))     # radius and height, then its centre
  B.drive("hood", [(0.0, 0, 0, 55), (34.0, 401, 281, 55)])        # 28 knots is 14.4 m/s
  B.aim("hood", 15.0, "bismarck")                                 # keys the turret onto her at 15 s, returns the angle
  ```
  - The height in `size` is the **bridge roof** above the waterline, where the person in command stands
    (`crew=True` puts a figure there, so `hatch`, `ots` and `pov` shots have someone to find, looking out over
    the bow). `top` is the share of that height the superstructure takes: the deck is at height x (1 - top),
    9.1 m here. `upper=(0.30, 0.08)` is the superstructure's length as a share of the hull's and how far forward
    of the middle it stands: move it so the real turrets fit. Masts and funnels above the bridge are `part`s.
  - A gun's pivot stands **on the deck**: the deck's height plus half the turret house's, less a few centimetres
    so the house stands into the deck (9.1 + 1.8 - 0.1). Lower than that and the gun is inside the hull, where
    no check will find it: a camera on the gun's own ship is never called blocked by her.
  - A second turret is `B.gun("hood", (0, 80, 10.8), 16.0, name="2", yaw=180, house=(10.5, 13.0, 3.6), barrels=2)`;
    its event then names `"muzzle": "hood.muzzle2"` and `"barrel": "hood_barrel2"`. A salvo is one `fire` event a
    turret, a few frames apart.
  - Anything with a `draught` is afloat: `drive` keeps it under way from its first key to its last, where a tank
    starts from rest and stops with its weight.
- **Aircraft** are `aircraft` stand-ins on a `fly` path, over a `ground` far below:
  ```python
  B.ground(80000.0)
  B.aircraft("sabre", (0, 0, 9000), 10, length=11.4, span=11.3, height=4.5, mass=6.9)
  B.gun("sabre", (0, -4.6, 0.25), 1.0, thick=0.05)                # the nose guns: a `burst` event fires them
  B.fly("sabre", [(0.0, 0, 0, 9000, 10), (12.4, 1260, 2830, 8570, 24, 0), (14.8, 1500, 3380, 8480, 20, 35)])
  ```
  `fly` keys are (t, x, y, z, heading[, bank]); the nose follows the climb or the dive, and it prints each leg's
  speed (a 1950s jet does 800-1,000 km/h, a 1940s fighter 400-600). An aircraft is at speed on its first key and
  on its last. The stand-in's cockpit is open, a head and shoulders behind a windscreen, so shots from the
  pilot's seat see out.
- **When the narration jumps in time** ("three minutes later"), the scene jumps with it, on a cut. Put the
  string `"cut"` between two keys of a `drive` or `fly` path: the key before it says where the subject has got to
  when the film cuts away, the key after it where it is when the film comes back, both at the cut's own time:
  `B.drive("hood", [(0.0, ...), (47.72, x1, y1, h1), "cut", (47.72, x2, y2, h2), ...])`. No shot sees the jump.
  Without it a scene in real time is one continuous minute whatever the narrator says, and most naval actions
  need it: fire opened at 23 km and the deciding hit at 16 km are eight minutes apart.
- **Real ranges are for wides and optics.** Ships fought at 10-25 km and jets at hundreds of metres: at those
  distances the other side is a speck, as it was. Tell the fight in shots that stay with one machine (`hero`,
  `hatch`, `muzzle`, `pov` through an optic, the `shell` ride), and state the geography in a `top` or `wide`
  with a label on each force. The build names every subject under 3 % of the frame's width.
- **Interiors are sets.** The crew are filmed in `<vehicle>_in`: floor, rear and side walls and roof, the front
  wall left out with a black hood in its place, so a lens in front of the crew sees them against their own dark
  turret. Name it after its vehicle and the shakes of that vehicle's shots and hits reach it. It carries a warm
  lamp and a cool slit across the gunner's eyes (ESTIMATES to tune by eye).
- A street plan drawn from memory is a sketch. Real positions, distances and building heights come from the
  sources during the asset step, and the scene script is where they are recorded.

## 4. Real models

When the user has approved the blocking, each stand-in's meshes are replaced by the real model under the same
empties, and nothing else changes: the plan, the cameras, the effects and the cards keep working.

1. List every asset the plan needs and follow `$CINE` step 3b: search the free libraries
   (`$CINE/scripts/asset_search.py`), look before shortlisting, **get the user's OK before any download**, score
   each with `$CINE/scripts/asset_check.py` (80 or more for anything seen close), keep `assets/CREDITS.md`.
2. In the scene script, load the model, scale it to real metres, turn it to face -Y, and parent its meshes under
   the subject's parts: the hull under `<name>_body`, the turret under `<name>_turret`, the gun cradle under
   `<name>_gun`, the barrel under `<name>_barrel`. Delete the stand-in meshes.
3. Move each `PT_` point onto the real geometry: the muzzle on the muzzle, the commander on his head, the sight
   on the sight's aperture.
4. Set `size` to the real model's. Build again and run the checks again: a real hull is not a box, and cameras
   that cleared the box can clip a fender.

What this style asks of a model: museum accuracy for the type and the date, heavy weathering (chipped paint,
rust streaks, dust, tactical numbers, stowage), tracks and suspension that work, a gun that recoils, and an
interior if the film goes inside. A model that is right at 30 m can be wrong in a `hero` shot at track height:
score it at the distance of its closest shot.

## 5. People

- Faces are matched to the real person from archive photographs, and the photograph goes on the name card beside
  the face: the comparison is invited. If the likeness will not hold, keep the shot wider or the head turned.
- Nearly everyone wears headgear. Uniform, insignia and kit must be right for the unit and the date.
- Acting is restrained: eyes at optics, short orders, hands on controls. Lock hands to cranks, levers and
  triggers (a Child Of constraint or an IK target), because hands on controls are the most common close-up.
- Every close-up has an eye light, even inside a dark turret.
- The main character is asked every time, with a still of the previous one (`$CINE` step 0).

## 6. Effects

`build.py` keys the gun beats of `plan/events.json` (`references/shots.md`, section 6). What it makes:

| Collection | What | Then |
|---|---|---|
| `FX` | flash, lights, the round, sparks | stays: timing-true and judged in the viewport (sizes and strengths are ESTIMATES) |
| `FX_standin` | grey smoke puffs, so the blocking reads | **replace** with real smoke before the final render |
| `FX_markers` | empties where the finished film's smoke, dust and fire attach | parent the real effect to these |

- Real smoke, dust and fire: a baked simulation or an OpenVDB sequence loaded as a Volume and parented to the
  marker. Black columns that climb for the rest of the film are landmarks: start them on the event and never
  remove them.
- Nothing switches visibility in the middle of a shot. Parts wait at zero size and appear with a CONSTANT key,
  so the pop-in and key checks stay clean. Keep to that when adding effects.
- Recoil and rock are keyed on delta transforms, so they add to whatever animation the model already has.
- Secondary motion the reference films always have: mud and dust from tracks, spent cases, debris, spray.

## 7. The look

`build.py` applies the film's look (`film.json` `"look"`, a preset of `yhstyle/config.py` `LOOKS`): the sun, the
sky, the aerial haze, the AgX look, the exposure, EEVEE at 48 samples with motion blur.

- The presets: `land_overcast`, `land_golden`, `sea_day`, `sea_dawn`, `sea_overcast`, `air_day`, `arctic_night`,
  `night`, `dusk_fires` (`references/style.md`, section 4). `new_project.py` picks one from the theatre;
  `"look"` in `film.json` names another.
- `"look_overrides"` in `film.json` changes any preset value for this film. The sun's bearing (`sun_az`) and
  height (`sun_el`) nearly always need it: they depend on which way the set faces. Then `exposure`.
- A world or a sun that carries the custom property `keep` is left alone: an HDRI the user approved, a lit set.
- Measure, then look:
  ```bash
  nice -n 19 $BLENDER -b scenes/film.blend --factory-startup --python-exit-code 1 -P $YH/scripts/look_check.py -- . [--cpu]
  $PY -I $YH/scripts/sheet.py renders/stills --match "look_*.png" --labels renders/stills/look.json --out out/look_sheet.jpg
  ```
  One small still a shot, and a table against the bands: median brightness 16.7-35.1 % (night 12-17 %), the
  darkest 5 % under 6.5 %, the brightest 5 % starting at 48.3-79.8 %. `--cpu` renders the stills with Cycles on
  the CPU for when the GPU is busy with a film in the queue: a little brighter and softer than EEVEE, good for
  framing and a first read of exposure. Stills are not a video render and do not go through the queue.
- Stand-in materials read grey: saturation and the hue family are judged once the real models and the set are in.
  The sea and air presets were set on grey stand-ins with small CPU stills, to a median of 26-34 %. Two grey
  boxes on a flat sea under an empty sky have few blacks and no highlights: the darkest-5 % row sits a little
  over its band and the brightest-5 % row under it until the real hulls, their shadows, the wakes and the cloud
  are there. Set the exposure again then.
- **The haze has a reach** (`mist`: where it starts and how deep it is, in metres). The presets are set for
  machines hundreds of metres apart; a ship 14 km off stands past all of it and reads as a flat shape in the haze
  colour. The build says so and gives the line to paste: `"look_overrides": {"mist": [200, 30000]}`.
- Then compare the sheet with `references/style.md`, sections 3 to 5: haze between the layers, real blacks,
  highlights held back, one hue family, a slit of light across the eyes inside.

## 8. Weight

The machines are heavy and the camera is too.

- A 40-tonne tank does 10-40 km/h and takes a second or two to stop. `drive` uses eased keys and prints each
  leg's speed.
- A turret under power takes about 15 s for a full turn on a Sherman and about 60 s on a Tiger. `traverse` prints
  the rate.
- A round travels at its real speed (850 m/s unless the event gives `v`), so at 100 m it arrives in three frames.
  The `shell` shot slows time so it can be followed; the `impact` shot slows it 8 times (ESTIMATE).
- The hull kicks about a degree when its own gun fires and less when it is struck (ESTIMATES): enough to see,
  never a cartoon bounce. Give a stand-in its `mass` in tonnes and the kick scales with it: a 46,000-tonne
  battleship barely moves under her own broadside.
- A gun leads its target: the round goes to where the point will be when it arrives. A ship at 28 knots is ninety
  metres on after six seconds.
- A flight of twenty seconds is cut, not shown: the `shell` shot's length is the flight the film shows, and the
  round is flown faster to fit it (`"last": 1.5` on the shot joins it for the last second and a half instead).
  Say in the narration how long the real flight was. Rounds nobody rides still fly their real twenty seconds:
  `"round": false` on the event fires the gun without drawing them.
- A camera within a machine's own length rides with it. On a tank or a ship it stays level and follows the
  heading, so the hull's rock shows; on an aircraft it is bolted to the airframe and climbs and banks with it.
  From a cockpit the aim of an `ots` is bolted too, so a `creep` there is as slow as anywhere and the other
  aircraft slides across the windscreen (`references/shots.md`, section 5).
- `$CINE/scripts/physics_check.py` and `motion_check.py` are the judges.

## 9. The build

```bash
nice -n 19 $BLENDER -b scenes/scene.blend --factory-startup --python-exit-code 1 -P $YH/scripts/build.py -- . --save scenes/film.blend
```
It keys the events, builds one camera a shot with the cinematic skill's camrig, puts a timeline marker on every
cut, sets each camera's near clip (from how close anything comes to the lens; past 40 m, a twentieth of the
nearest thing, so a ship 14 km off keeps its depth), measures how fast each picture drifts, applies the look, and
writes `plan/tracks.json` and `renders/camera_plan.json`. Nothing renders.

- `lenses widened so the camera clears the set`: where a wall was behind or across a lens, it came closer on a
  wider lens. Give the shot its own `lens`, `az`, `side` or `dist` to choose differently.
- `BUILD NOT CLEAN` and exit 2: a camera is behind or inside the set and widening could not settle it. Move it in
  the plan, or give the shot `"through": true` if that foreground is wanted. Then build again.
- **The drift table:** one row a shot, how fast the picture drifts in % of the frame's width a second. Slow
  moves (`creep`, `drift`, `arc`, `rise`) belong at 1.1-2.3 and read IN from 0.7 to 3.5. A `--` row is a camera
  that follows or holds on a moving subject: its number is the subject's motion, for information.
- A camera that rides its subject (`with hood (it rides)` in the row) is measured against a world carried along
  with that subject, so the sea streaming under a ship at 28 knots is not counted as the camera's drift; a shot of
  two forces rides their midpoint. A riding slow move is asked only the top of the band: a creep on a bridge can
  be nearly still and right. `mostly sky: nothing to measure on` is a frame with too little in it to measure.
- An OUT row is a question: change the shot's `"speed"`, or look at it. A subject that itself moves through a
  held frame reads fast while the camera is slow.
- **`fx:` notes** name what the plan should settle: a `shell` ride whose round lands after the shot has ended or
  before it (key the hit inside the first second of the next shot), rounds in the air across several shots
  (`"round": false`), a strike kept out of another strike's slow-motion close-up.
- `the look's haze is whole by ...`: subjects past the haze's reach, with the `look_overrides` line that
  lengthens it. `these subjects are under 3 % of the frame's width`: bring the camera in, or label them.
- camrig's warning about 1920x1080 does not apply: that is this film's frame.
- `--only A03,A07` rebuilds those shots in an already built `film.blend`. It refuses a plan with a `TODO`.

## 10. The checks

```bash
$PY -I $YH/scripts/run_checks.py . [--no-renders] [--shots A03,A07] [--only cameras,motion]
```
The cinematic skill's own checks, run headless on `film.blend` with this film's subjects filled in:

| Check | Finds |
|---|---|
| keys | keys that ramp or fade through a cut |
| cameras | jolts, bumps, rolls, the subject out of frame, the view blocked |
| motion | everything that moves, followed on screen: pops, stutters, shaking |
| zfight | surfaces too close for the depth buffer at the camera's distance (each shot's frames come from the file's own cut markers) |
| guard | the render settings |
| framing | this skill's own: what each camera holds on its first, middle and last frame. Nothing renders |
| glitch | bodies inside things, gaps, voids, plain or missing materials, and a sheet a shot to look at |
| popin | objects that switch on or off in the middle of a shot |

- **Flags on effect objects are counted apart.** A round at its real speed is FAST, a flash that appears on its
  event is a POP, a two-frame flash can read as a SMEAR. Those are the event. Name them once in the report as
  deliberate.
- **Every other flag is looked at in Blender and fixed** in the scene script or the plan, then the checks run
  again. Some stay on purpose; each is named in the report with the reason.
- **`framing` asks, it does not judge.** It casts a 48 x 27 grid of rays through each lens and carries every
  subject's shape into the frame; `logs/check_framing.log` has the table for every shot (what fills the frame,
  each subject's box in it, how much of it lies behind the lens). Its flags:

  | Flag | Means |
  |---|---|
  | CUT | the subject runs out of the frame in a shot that is there to hold all of it (`hero`, `track`, `wide`, `top`, `aftermath`, `pass`); not asked when the shot has its own `look` |
  | GONE | the subject is nowhere in the frame |
  | LOST | the shot's `to` is outside the frame |
  | SPECK | the subject or the `to` spans under 3 % of the width and no label card names it during the shot |
  | WALL | one object fills nine tenths of the frame: the lens is against it or inside it (not asked of the close-ups) |
  | VEIL | stand-in smoke lies over nine tenths of the frame; counted apart, like every flag on an effect |

  A ride that bursts out of its own gun's smoke on its first frame is the shot. A gunsight still veiled when its
  round lands hides the hit: give that `fire` event `"smoke": 0.4`. This check is arithmetic on the geometry: it
  says where things are, never how they look, and it replaces no look at a rendered frame.
- A zfight RISK on a stand-in, on the line where two boxes pass through each other, leaves with the stand-in.
- A zfight flag kilometres away in a shot with a near foreground (an `ots` from a bridge at a ship 14 km off) is
  one depth buffer asked to hold a shoulder at two metres and a turret at fourteen thousand. Shoot the far ship
  through an optic (`pov`: no foreground, and the lens starts far out), or give the shot a larger `clip_start`
  if the foreground can spare it. Where nothing is near the lens the build has already lifted the near clip.
- `--no-renders` while a film is rendering on this Mac: the glitch hunt runs its geometry checks only and the
  pop-in check waits. Run both again without it when the queue is free, **before** the user's review.
- `--only` runs some of the checks. When the user has said no glitch hunt of any kind for now:
  `--only keys,cameras,motion,zfight,guard,framing`.
- Look at every glitch sheet yourself. The checks find what can be measured; the sheets show the rest.

## 11. The review

When the checks are clean, the mix exists (`references/sound.md`) and the look sheet has been judged, show the
whole film in Blender (`$CINE` step 6):

```bash
$BLENDER scenes/film.blend --factory-startup -P $CINE/scripts/review_view.py -- fast audio/mix.wav
```
Start it from a background shell and wait for its `review view: ready` line. Tell the user which window it is and
the keys, what the fast view leaves out (light, haze, materials: send the look sheet and the overlay sheet with
it), the flags kept as deliberate, and the sound's sources. Then ask whether it is approved for the final render,
and wait. No full render before a clear yes. An approval covers what they saw.

## 12. The render

One video render at a time on this Mac, through the queue, detached, with the guard (`$CINE` step 7):

```bash
pmset -g batt          # on mains before a long render
nohup python3 $CINE/scripts/render_queue.py --name <film> -- caffeinate -is $BLENDER -b scenes/film.blend --factory-startup -P $CINE/scripts/render_guard.py -s 1 -e <frames> -a > logs/render.log 2>&1 < /dev/null & disown
```
- Frames go to `renders/final/f_####.png` and are never overwritten: to render a frame again, move it out first.
- When the queue hands back: `$PY -I $YH/scripts/finish.py . check`. It lists missing frames, runs the frame and
  edge checks with the film's cuts, and sorts each flag into "the event itself" (a flash on a shot fired) and
  "to look at". Look at `out/checks/frame_flags.jpg` and `edge_sheet.jpg`.
- Fix the cause, move those frames out, render again through the queue, check again. Not one glitchy frame is
  delivered.
- Then the graphics and the encode: `references/graphics.md`, section 7, and `SKILL.md`, step 12.

## 13. Changing a shot

- **The camera:** edit the shot in `plan/shot_list.json`, `plan_shots.py .`, `build.py ... --only A07`, the checks
  with `--shots A07`, move A07's frames out of `renders/final/`, render again, `finish.py . check`.
- **A card or a caption:** edit the plan, `plan_shots.py .`, `overlay.py .`, `finish.py . encode`. No re-render.
- **The sound:** `sfx_stem.py .`, `mix.py .`, `finish.py . encode`. No re-render.
- **The voice-over re-timed:** `transcribe.py`, `plan_shots.py .`, and everything keyed to words follows; shots
  whose length changed are built and rendered again.

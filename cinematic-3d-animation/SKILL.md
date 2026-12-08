---
name: cinematic-3d-animation
description: Rebuild the camera work of a 3D animation (Blender) the way a senior Hollywood cinematographer would, to this user's quality bar. Analyse every shot, plan a story-motivated move for each (dolly, tracking, crane, orbit, reveal, push/pull, lenses, focus pulls), build the cameras with the bundled rig, check every shot for clipping, gaps and holes, every frame for jerks and bad framing, get the user's OK in Blender, then render, re-rendering until no frame is glitchy or jagged, and deliver the final film at full quality with editable project files, a shot-by-shot report and an original-vs-new comparison. Also carries the user's rules for 3D films (expressive sharp faces, real weight and physics, premium props, whips only into key beats, premium SFX, a BGM prompt). Use it whenever the user wants a 3D or Blender animation improved, made more cinematic, realistic, premium or "Hollywood", asks about its camera moves, shots, angles or framing, or pastes a cinematographer-style brief, even if they never say "camera".
---

# Cinematic 3D animation

This skill turns a 3D animation with basic camera work into a film that feels professionally shot, and delivers
the actual improved video, not a plan. It packages:
- the user's own brief (`references/brief.md`, verbatim: it is the spec);
- the quality rules learned from their feedback;
- tools proven on a 66-shot, 2:51 Blender film.

In this file, `$SKILL` means this skill's folder (shown when the skill loads). `blender` means the Blender binary;
on this Mac that is `/Applications/Blender.app/Contents/MacOS/Blender`.

## The bar

What the user expects, and why:
- **The actual improved video and editable project files.** They said: "I want the actual improved video, not just
  recommendations or a written camera plan."
- **Every move has a story reason, and no move is applied to every shot.** Random zooms, pans and shakes are what
  made the original feel cheap.
- **Everything except the camera is preserved:** characters, proportions, environment, lighting, textures,
  animation, story, cut times and duration. If something else must change (a bug in a prop, a leaking light), fix
  it and say so in the report.
- **Expensive-feeling motion:**
  - eased starts and stops;
  - no jerks, jumps or unmotivated zooms;
  - the subject never lost by accident;
  - handheld energy only where the story is chaotic.
- **Faces that read and stay sharp.** They called an earlier cut "expressionless" and "blurry".
- **The audio settled first.** If the film comes without its audio, ask about it before anything else. If it comes
  with it, use it.
- **Their yes in Blender before the render.** They said: "before start render show me the complete animation in 3d
  blender. if the user approve then start render".
- **Not one glitchy frame.** No render that is glitchy or has issues: re-render again and again until it is the best
  it can be, with "smooth motion", and "the edges should be smooth as well".
- **One render at a time.** They said: "if there is already render ongoing", the video "should not be sent to the
  render"; once that render is finished, the next one is sent. Every video render goes through `render_queue.py`.
- **Premium sound effects only.** They said the SFX "should be more polished": nothing added just to have it, "only
  premium sound effect". No code-synthesised blips or boings; real, licensed, layered sounds, mixed under the voice.
- **The BGM prompt, every time.** They said: "always give me the prompt to make the bgm".
- **The main character, asked every time.** Every time they give a script or a voiceover, ask: make a new main
  character, or use the previous one? "always ask."
- **The best free 3D asset first; build only what isn't out there.** When a project starts, search the free models
  across the internet (Sketchfab, CGTrader, TurboSquid, BlenderKit, Poly Haven and the other free libraries), use
  the best one, and build a model only when the needed one isn't there or isn't good enough. "Best" is judged by
  their guide and 100-point score (`references/asset-quality.md`).
- **Interactions polished from every side.** Whatever the characters touch, hold, push or react to must look right
  from every side, with "a great context according to the video": the action is what the line at that moment is
  about.
- **Nothing passes through anything.** They said: "avoid these kind of mistake or overlapping of 3d object". A hand
  never goes through what it holds or through the other hand, crossed arms layer and never merge, clothes never sink
  into the body, and nothing on a face shakes so fast that it smears. Their four screenshots of the fire film: a
  drill spindle through his palms, forearms through each other and the fur, hands sunk into each other, a smeared
  purple mouth.
- **Real movement and real physics.** They said: "the movement of the character should look real", and "the
  physics of the character also should look real".
  - His weight rests on what holds it (feet, a knee, a seat), and he stays balanced over it.
  - A jump or a fall takes gravity's time, and starts, stops and turns stay within the ground's grip.
  - Joints bend only the ways a body bends.
  - A hold still breathes, and loose clothes and hair swing and settle.
- **Only the final version.** They said: "there is no need of phone copies only give me final version". The film
  comes as one file, whole, at full quality: no phone copies, no parts, no second cut.
- **Every glitch found before anything renders.** They said: "find this type of glitch before the render before
  anything start", with 12 screenshots of the delivered cave film: arms inside the side tanks, boys through each
  other and through the ledge, a boy left under the slope while his stretcher rode up empty, a rope's turns that
  didn't meet, a hole in a neck, doubled shadows, blank placeholder houses, the same frozen open mouth on every boy.
  `glitch_hunt.py` runs on every shot before they see the animation and again right before the render, and its
  sheets are looked at shot by shot against the glitch checklist. `key_check.py` runs on every scene file at the same
  two points, for lights and values creeping across shots, and `popin_check.py`, for parts switching on mid-shot.
- **Proof:**
  - the motion, clipping, physics, frame-by-frame, interaction, edge and sound checks' numbers;
  - stills;
  - a before/after video and sheet;
  - a shot-by-shot report that names the faults found in the original.
- **Process:** "Analyze first. Plan second. Execute third. Review everything before delivery." Audio comes before the
  analysis, their approval in Blender before the render, and clean checks before the delivery.

Read `references/quality-rules.md` for the full rules (acting, movement and physics, clarity, premium look, props,
edit, sound, delivery) when the pass touches more than the camera, or before delivery.

## Workflow

### 0. The main character and the audio first, then inspect the pipeline

- **Ask about the main character every time a script or a voiceover arrives.** Ask even when the answer looks
  obvious, and before anything is built.
  - First find the previous main character: the hero of the user's latest film, its character file and a still of
    the face. On this Mac the series hero is `~/SpacesuitInvention3D/assets/character.blend`. Each film has its own
    copy or outfit (`assets/character*.blend` in the latest project), and lineup stills such as
    `renders/lineup/face_Hero.png`.
  - Show the still with the question. Ask it together with the audio question, in one go.
  - The choices:
    - the previous main character as he is;
    - the previous one in a new outfit or look for this story (as with the swim, caveman and beach versions);
    - a new main character (then ask what they should look like, or propose a look and get a yes);
    - no main character (a documentary film, like the Haramain one).
  - Then use exactly what they chose. A new character is built to the same standard: expressive face, premium
    detail, finished from every side.
- **Ask about the audio before anything else, unless it came with the film.** The cut times, the length and the
  whips follow the voice, so nothing can be planned without it. Look for it first:
  - an audio file the user gave or named;
  - an audio track in the original video:
    `ffprobe -v error -select_streams a -show_entries stream=codec_name,duration -of csv=p=0 original.mp4` prints a
    line if there is one;
  - sound strips in the .blend's sequencer (`scene.sequence_editor.strips_all`, type `SOUND`), or speaker objects;
  - the film's voice-over or mix in the project folder.

  If there is audio, use it and don't ask. If there is none, ask and wait for the answer:
  - a voice-over: will they send one, or is there none?
  - music: a track of theirs, or none? The BGM prompt comes either way (step 4b).
  - sound effects: premium only. From their own library (where is it?), licensed downloads they OK, or an AI
    generator they OK? Or none?
  - or a silent film?

  If several files could be the film's audio, ask which one. Never make up a voice or pick music unasked.
- **Find the editable source.** Look for:
  - .blend files;
  - any scripts that build them (if the scene is generated, the camera code lives in the build script: edit it
    there);
  - how cut times are defined: timeline markers, narration cues, an edit;
  - frame rate, resolution and aspect;
  - the render engine and time per frame (render a short real range to time it).
- **Back up before changing anything:** copy the .blend and the build scripts with a version suffix, and keep the
  original video. The comparison needs them, and the user may want to go back.
- **Before any multi-hour render on a laptop,** run `pmset -g batt`. If it's on battery, ask the user to plug in.
  On battery the Mac throttles, then sleeps at 1 % even under `caffeinate`. Under heavy load a plugged-in battery can
  still drain while pmset says "charging", so the render itself runs under `render_guard.py` (step 7).
  If they say to render without the charger, switch on battery mode: `echo 20 > ~/.render_on_battery` (every
  guarded render then goes on down to 20 % charge and waits for the charger below that; delete the file to switch it
  off). It reaches renders already running, but not one stuck in an older copy of the guard: restart that one.
- **Only a rendered video and no 3D scene?** See "Video only" below. Be honest about the limits.

### 1. Analyse the original

- **Watch the whole video:** frames at every cut and at the key moments. Map the shots with
  `camrig.shots_from_markers()` or from the build script's cut list.
- **Measure the original cameras:**
  `blender -b original.blend --factory-startup -P $SKILL/scripts/check_cameras.py -- qc_old.json --head Eye.L,Eye.R`.
  - Use the scene's own face objects or a head bone (`--head-bone Rig:head`).
  - It reports, per shot: lens, distance, shot size, where the face sits, how far the camera travels and turns, and
    faults (face out of frame, jolting pans, jerks, bumps, blocked views).
- **Render its stills:** `-P $SKILL/scripts/cam_stills.py -- stills_old`, then tile the stills into a sheet to look
  at.
- **Find what already passes through what,** when it has characters: `interaction_check.py clip` over its action
  shots at `--step 4`, and `motion_check.py` for SMEAR on faces. Name what you find in the report's faults, and fix
  it in the pass ("Everything except the camera is preserved", except bugs like these).
- **Find what already breaks physics,** when it has characters: `physics_check.py` over the whole film, in the
  background. Its faults go in the report too. On the fire film it found him kneeling and sitting on nothing in most
  shots, which every other check had missed.
- **Write the shot-by-shot analysis.** For each shot:
  - what happens (the line, the action);
  - its emotional intensity;
  - the current camera (angle, distance, lens, move);
  - what's wrong: static, robotic, awkward, badly framed, or a measured fault.
- **Name the 4–6 most powerful moments.**

### 2–3. Plan, story first

- **For every shot, answer the brief's six questions:**
  1. What happens?
  2. What should the audience feel?
  3. Where should the camera be?
  4. Which move communicates that?
  5. Which lens and framing?
  6. When does the move start and stop?
- **Choose moves from `references/camera-language.md`,** which gives each move's story job and its camrig recipe.
- **Shape the film:**
  - the key moments get the special moves (dolly zoom, reveal orbit, crane, POV with a focus pull);
  - the rest stay simpler so those land;
  - neighbouring shots differ in at least two of move, angle, size and side;
  - comedy gets stillness, panic gets handheld, wonder gets slow wides.
- **Keep the original cut times** (they're timed to the voice). Keep whips only on the cuts that already carried
  whooshes or key beats.
- **Write each shot as an `S(...)` line with `note=dict(move=..., feel=...)`.** The notes become the report and the
  comparison labels.
- **Plan every interaction from the line it lands on.** When the characters touch, hold, push, use or react to
  something, write down for each one:
  - the words it illustrates, and the frame the key word lands on;
  - what he does, with what, and how hard (weight, effort, the grip);
  - what he feels, and where his eyes go (at the thing, at the other person, at the camera for a gag);
  - the contact frames: when the hand lands, holds and lets go; when the feet plant;
  - its weight: what holds him (the feet, a knee, the seat), how his weight shifts before he moves, and how long
    anything in the air takes from its height (t = sqrt(2h/g): 0.45 s for a 1 m drop, 0.5 s in the air for a 30 cm
    hop).

  The action must make sense for the story, the place and the era: the right prop, used the right way, at the
  moment the narration names it. Rules: `references/quality-rules.md`, "Interactions".
- **Don't stop to approve the plan** unless it changes the story, the duration or the look. The approval the user
  wants is on the animation itself, in Blender, before the render (step 6). Include the plan table in the report.

### 3b. Assets: the best free model, or build it

- **As soon as the script and the plan say what's needed, before anything is built,** list every asset:
  - props, vehicles, machines, buildings, animals and environments, and the main character if the user chose a new
    one;
  - for each: what it must look like (era, place, style), its real size, its biggest moment on screen (a close-up
    or the background), and whether it must move or deform;
  - what the guide's table says matters most for its type: anatomy for characters, mechanical accuracy for
    machinery.
- **Search the free libraries:**
  `python3 $SKILL/scripts/asset_search.py "<asset>" "<asset>" ... --md assets/shortlist.md --sheet assets/candidates.jpg`.
  - Sketchfab, BlenderKit and Poly Haven are searched directly, ranked by relevance, licence and listing points.
  - CGTrader, TurboSquid, Free3D, Smithsonian 3D, CadNav and Pikbest block scripts. Search them in the browser with
    the links it prints, and use the guide's search terms ("photorealistic", "PBR textured", "fully rigged").
- **Look before shortlisting.**
  - Check every thumbnail on the sheet: keyword hits lie (a "switch knife" search found a pocket knife).
  - Then open the 3D viewer: rotate it 360 degrees, zoom in, look at the wireframe, and check the textures and
    materials are included.
  - Only licences that allow a monetised YouTube film: CC0, CC BY with a credit, royalty-free, Sketchfab Standard.
    Never NonCommercial, NoDerivatives, ShareAlike, editorial or personal-use.
- **Get the user's OK before downloading anything.**
  - Show each asset's best one to three: name, site, licence, size, and why.
  - Downloads that need an account (Sketchfab, BlenderKit, CGTrader, TurboSquid) use the user's own login. They
    sign in; never sign in for them, and never read their tokens.
  - For many Sketchfab models, the Sketchfab add-on can batch-import them once they've logged in.
- **Inspect and score every download before it goes in:**
  `blender -b --factory-startup -P $SKILL/scripts/asset_check.py -- model.glb --size <metres> [--rig] --sheet check.jpg --out check.json`.
  - It measures 62.5 of the 100 points: topology, textures, PBR maps, UVs, polygons, rig and weights, naming,
    real scale.
  - Its sheet shows the model from six sides, in wireframe and under a cold low light. Judge proportions, details,
    material realism and lighting on it, then run it again with `--visual` for the total.
- **Use what scores enough:**
  - 80 or more for anything seen in close-up;
  - 65 or more for background or brief assets, once the check's faults are fixed (rescale, rename, a missing map);
  - under that, take the next candidate.
- **Build it here when nothing passes,** nothing exists, or no licence fits. A built model meets the same ten
  attributes, and `asset_check.py` must score it 80 or more too.
- **Keep `assets/CREDITS.md`:** title, author, site, licence and link for every downloaded model. CC BY needs its
  credit in the YouTube description.
  - The list is of downloads, not of what's in the film: models get replaced by built ones as the film is made.
    Before writing the YouTube credits, run
    `blender -b --factory-startup -P $SKILL/scripts/credits_check.py -- assets/sketchfab/props scenes/<each scene>.blend`
    over the scene files the film rendered from. Credit the IN FILM models and leave out the NOT IN ones. A CHECK
    that matches no textures and no names, and only a few of the model's meshes, is a generic built shape; check its
    frames to be sure.
  - On the airliner film, 6 of the 14 listed models turned out not to be in a single frame.
  - Then check each credited model's title, author and licence against `https://api.sketchfab.com/v3/models/<uid>`
    (keyless). Authors rename their accounts: give the display name, with the username when it differs.

### 4. Execute in Blender

- **Build the cameras with `$SKILL/scripts/camrig.py`** (every option, plus real examples: `references/camrig.md`).
  - Load the original .blend (or run the project's build script), add the cameras, and save to a new file. Never
    overwrite the original.
  - camrig makes one camera per shot, keyed every frame and bound to a timeline marker, and writes a camera plan
    JSON.
  - `orb()` orbits the shot's LOOK point, not the subject's centre: `el` is measured from what the shot looks at.
    The Soyuz E06 orbit (look="base", el 12) was planned "low under the base" and sat 0.6 m above it, showing hull,
    not the nozzles. Check the lens height against what the shot must show.
  - A shot looking within 10 degrees of straight down or up holds its picture's up (TRACK_TO's Target Z) when a
    level up would spin or jump there; camrig prints a line when it does. World Z up flips the picture 180 degrees
    as a subject passes under the lens (Soyuz R07 spun in 3 frames). `S(up="level")` keeps world Z,
    `up="hold"` or `up=(x, y, z)` forces a direction (`references/camrig.md`).
  - Rebuilding one shot (`camrig.build([that shot], ...)`) is safe: a shot keeps to its own frames unless it ends the
    film. Before 2026-11-20 the last shot of a build also sampled the next shot's first frame, and the Soyuz E06
    rebuild's orbit rose 11 m at its end. Pass `order=` so it still whips out when the next shot whips in.
- **Don't touch lights, materials or animation.** camrig's per-shot `fill`/`rim` lights are opt-in: use them only
  where the original lit shots that way.
  - The exception is a glitch the checks find: a key a frame off, a prop snapping, a flat-shaded curve. Fix it, and
    say so in the report.
- **Key events on whole frames, and watch the build for lost keys.** Two keys of one property that round onto the
  same frame keep only the second. On the Soyuz film a rocket light's off-key (t − 0.3 s) and on-key (t − 0.27 s) both
  landed on frame 3981, the off-key was lost, and the 6000 W light crept up through five shots.
  - Key an event as f − 1 off, f on, with CONSTANT keys between events, and key an event's light off on the cut
    that ends it.
  - Put `import key_check; key_check.watch()` (from `$SKILL/scripts`) at the top of a build script that keys events,
    or run it unedited as `KEY_CHECK_WATCH=1 blender -b base.blend --factory-startup -P $SKILL/scripts/key_check.py -P build.py`.
    A key put where the run already keyed another value prints CLASH with both code lines. The saved file keeps
    no trace of a lost key, so step 5's scan only sees the creep it causes.
- **Build interactions with real contact,** when the pass makes or changes the animation:
  - each hand goes on an IK target at the grip point, one IK constraint per bone;
  - a prop in hand is parented or constrained to the hand at the grip, switched on the frame of contact;
  - feet are planted on the floor, and stay put while they carry weight;
  - an anticipation before the effort, and a follow-through after it;
  - nothing passes through anything: grip targets on the prop's surface, never its centre line; two hands that
    meet stay a palm's thickness apart; crossed arms rest one on the other; clothes sit off the skin
    (`references/quality-rules.md`, "No overlapping 3D objects"). `interaction_check.py clip` proves it in step 5.
- **Give every movement real weight,** when the pass makes or changes the animation. The rules and the numbers are
  in `references/quality-rules.md`, "Real movement and real physics".
  - **Real motion first:** for a walk, a run, a jump, a fall, sitting down, getting up, a lift or a throw, look for a
    motion-capture clip before keying by hand. Mixamo (royalty-free, the user signs in) and CMU's own site
    (commercial use allowed) are the sources. Download only after the user's OK, retarget it onto the rig, then plant
    its contacts. This is not yet tried on the MPFB hero, so test one clip first.
  - **Pose from the support up:** the kneeling knee, the seat or the planted foot touches its surface first, then
    the hips go over it. Never set a kneel or a sit by the hips' height alone: on the fire film that left him 8-20 cm
    above the floor.
  - **Gravity's timing** for anything in the air.
  - **Eased starts and stops** over 6-10 frames, an anticipation before, and a follow-through after.
  - **Joints in a body's range.**
  - **Breath in every hold.**
  - **Loose hair and clothes that swing:** cloth simulation with the body as a collider, then `clip`.
  - `physics_check.py` proves it in step 5.
- **Lens numbers are full-frame** (36 mm long side) by default. Pass `sensor_mm=24` to match a scene framed the old
  spacesuit way.

### 4b. Sound: the BGM prompt, and premium effects

- **Give the BGM prompt as soon as the cut times are known.** This happens on every film, even one that came with a
  track.
  - Run `python3 $SKILL/scripts/bgm_beats.py --plan camera_plan.json --voice voice.wav --md beats.md`. It gives the
    length, sections of 8–30 s, the narration's pauses and the hits.
  - Write `BGM_PROMPT.md` in the project's audio folder from `assets/bgm_prompt_template.md`.
  - Paste its Suno boxes into the message as code blocks, so they can be copied on a phone.
  - When the track arrives, fit it by whole bars and duck it under the voice (`references/quality-rules.md`,
    "Background music").
- **Premium effects only.** Rules and sources: `references/quality-rules.md`, "Sound effects: premium only". Never
  synthesise effects in code for the film.
  1. **The cue sheet.** List an effect only where a story beat or something on screen earns it, plus one ambience
     bed per place. Give each its time, shot, file, source and licence. Whooshes go only on the whip cuts, from the
     same list the cameras whip on.
  2. **The sounds.** Take them from the user's library. Otherwise propose licensed downloads (each file's name,
     source and size) or AI generation, and get their OK first.
  3. **Check the files:** `python3 $SKILL/scripts/sfx_check.py files audio/sfx --out sfx_files.json`. Replace or
     repair every flag: trim lead silence, fade tails, remove DC, and replace files that are clipped, cut off or
     low-rate.
  4. **Build the effects stem.** Layer each effect, vary repeats, place it on the frame of contact, pan it, set its
     distance and room, fade every edge, and high-pass at 30 Hz.
  5. **Check the mix against the voice:**
     `python3 $SKILL/scripts/sfx_check.py mix --voice voice.wav --stem sfx=sfx_stem.wav --stem music=music.wav --mix mix.wav --plan camera_plan.json --spectrogram mix_spec.png`.
     - Fix every MASK (an effect or the music covering words) and every DEAD-AIR.
     - Look at the spectrogram for clicks (thin vertical lines), hum (flat horizontal lines) and cut-off tops.

### 5. Check everything before the render

- **Hunt the glitches on every shot first:**
  `blender -b scene.blend --factory-startup -P $SKILL/scripts/glitch_hunt.py -- glitches [--plan shots.json]`.
  - Every shot from the markers, every character the shot camera sees, every 8th frame plus each shot's first,
    middle and last. Never a hand-picked list: the cave film's overlap check ran on 18 chosen interaction shots and
    missed the hero's arms 9-10 cm inside his tanks in C03 and C53.
  - It flags GEAR (gear through its wearer), PEOPLE (one character through another), PROP, SET (a body inside the
    set), BURIED (a character in frame who is mostly inside the set, like the boy under the slope), GAP (pieces that
    should meet but don't: rope turns, straps, a part of one mesh), INSIDE (the camera sees into something: a hole,
    an open collar, the lens cutting a body), VOID (the empty world below the horizon), NEARCLIP, SHADOW (two suns:
    doubled shadows), PLAIN (a box or a plane standing in for a model) and NOMAT. "!!" is what the shot camera sees:
    fix every one, or name it in the report as deliberate.
  - Then look at every sheet in `glitches/sheets/`: each shot's first, middle and last frame, its biggest
    characters' heads, and a close crop of each "!!", all through the shot camera. Go through the checklist in
    `references/quality-rules.md`, "Glitches to catch before the render": faces that fit the line, stray hair, every
    carrier holding the person it should, crude placeholder props, clones, hard set edges.
  - `--plan` gives each shot its own span when the film is split over scene files; without it a scene's last shot
    runs on to the scene's end.
- **Hunt z-fighting in every scene file:**
  `blender -b scene.blend --factory-startup -P $SKILL/scripts/zfight_probe.py -- [--plan shots.json]`.
  - Rays through each shot's lens find two surfaces one behind the other closer than the depth buffer resolves at
    that distance (about d² / (clip_start × 2²⁴)). LIKELY means fix it: raise the shot's `clip_start` in `S(...)`
    or move the layers apart. Then look at the worst points over consecutive frames.
  - Far cameras need it most: maps, aerials, wide skies. camrig's default clip (0.02 m to 250 km) resolves only
    metres from 1 km away. On the electric airliner's map a sea 0.2 m under the land flooded over it in
    straight-edged slabs, found only in the final frames (`references/quality-rules.md`, glitch 13).
- **Check the keyed values in every scene file:**
  `blender -b scene.blend --factory-startup -P $SKILL/scripts/key_check.py -- [--plan camera_plan.json] [--out keys.json]`.
  - It reads every light, emission, material, world, node-group and custom-property curve, and every object value
    that isn't a transform, a bone or visibility. It lists:
    - RAMP: two neighbouring keys more than 45 frames apart, with different values and not CONSTANT. The value
      creeps through every frame between them, and each shot in between is named with its values.
    - SPILL: a short slide under way at a cut, still changing in the next shot.
    - EXTRAP: a LINEAR extrapolation still changing past its keys.
    - DUP: two keys on one frame.
  - "!!" means fix it, or name it in the report as deliberate (a slow sunrise, a re-entry glow building over shots).
    A slow creep is no pop: in the rendered frames `frame_check.py` can't see it, only an eye can.
  - The Soyuz film's lost off-key let a 6000 W rocket light creep 0 → 4800 W through G04-G08, lighting the grass
    under the capsule. Its G03 burn also faded on into G04's first 7 frames (SPILL). Both were found only in the final
    frames of an 8.5 h render. key_check finds both in 1.4 s on the file as rendered.
  - A split film's scene file needs `--plan`, so each shot has its own span. Lost keys themselves (CLASH) show only
    while the build runs: watch it (step 4).
- **Hunt the pop-ins in every scene file:**
  `blender -b scene.blend --factory-startup -P $SKILL/scripts/popin_check.py -- popins [--plan shots.json]`.
  - It finds every object whose render visibility switches inside a shot: `hide_render` or `visible_camera` driven
    by a threshold ("drift >= 0.3"), keyed, or on an NLA strip. On its first visible frame (its last, for one
    switching off) it renders object IDs through the shot camera with and without it, which is how much of it the
    camera sees, then the film's own look at low resolution: how much of the picture changes.
  - "!!" is a part that appears or vanishes in plain view mid-shot. Start it where it can't show (under the floor, at
    zero size, transparent, behind what covers it), or switch it on at a cut. "?" is a faint change, such as a
    fade-in's first frame: look at its sheet in `popins/sheets/`.
  - The tunnel Short's sand was hidden until drift 0.3 and popped in on U06's frame 3801 as a floating shelf, because
    the walkways meant to hide it started 10.5 m further in. glitch_hunt and the stills don't judge a switch, so only
    frame_check on the rendered frames found it, and the first fix still left a slab popping in further along.
    popin_check flags both: 0.58 % and 0.09 % of the frame change clearly.
- **Run the camera check on the new scene:** `check_cameras.py -- qc_new.json --head ...`.
  - Keep the caption band on (the default for portrait frames) whenever captions might be burned in, even if they
    will be made last. Use `--caption none` only for a film that will never carry captions. The deep-sea film's
    check ran with `none`, and a tilt carried the hero's eyes into the caption line.
  - ROLL is the picture turning about its own centre faster than 6 degrees in a frame. It is how a camera looking
    straight down or up flips: Soyuz R07, 113 degrees in one frame. camrig holds the up of shots within 10 degrees
    of vertical, and ROLL catches the rest. Soyuz P01's pan from the porthole onto his face passed 16 degrees off
    vertical and turned the picture about 120 degrees in 10 frames (28 in one). Look at such frames, and keep the
    twist only if it reads as part of the move. Otherwise use `S(up=...)`, or pan around the vertical instead of
    through it.
  - Every flag must be either fixed or deliberate. Deliberate ones: an insert, a reveal where the face enters
    during the move, a dive out of frame. Explain those in the report.
- **Run the motion check:** `blender -b scene.blend --factory-startup -P $SKILL/scripts/motion_check.py -- motion.json`.
  - It follows every deforming bone and every animated object through the shot cameras, frame by frame, measured
    in the world and against what each hangs from.
  - It flags POP (a jump), TWIST (a bone rolling), ALL (everything jumping at once), FAST (a burst worth a look),
    HOLD (a stutter), JITTER (shaking) and SMEAR (shaking so fast that motion blur draws a streak, split into ON THE
    FACE and the body).
  - Look at each flag in Blender or a still, and find its key with `fix_frames.py diag:F-1,F,F+1`.
  - Fix it in the scene or the build script, then run the check again.
  - Deliberate flags go in the report: fast action, a shiver, a swap on purpose.
  - A SMEAR on the face is never deliberate. On the fire film a shiver shook his head and a chattering jaw shook his
    lips, and the user saw a smeared purple mouth. In close-ups keep a shiver below the neck, and make chatter
    slower and smaller, or move it to a wider shot, or let the sound carry it (`references/quality-rules.md`, "No
    overlapping 3D objects").
- **Check every interaction from every side:** `$SKILL/scripts/interaction_check.py`.
  - `contact --pair HeroRig:wrist.L=Lever --frames F1-F2`, for each hand and what it holds, over its shot. It flags
    FLOAT (a hand a steady 1–8 cm off what it should grip) and CLIP (fingers inside it), and prints when each touch
    starts and ends: those frames must match the plan.
  - `feet --rig HeroRig --floor Floor`, over the shots where he stands or walks. It flags FLOAT, SINK and SKATE
    against each foot's own planted height.
  - `clip --rig HeroRig [--with Spindle,Fireboard] --frames F1-F2 --step 2 --out clip.json --sheet clip.jpg`, over
    every shot where he moves. It tests the real skin, clothes and props surface against surface, and finds:
    - SELF: a hand through the other hand, crossed forearms merging, a hand sunk into a shin;
    - GARMENT: an arm through the tunic, a knee through a hem;
    - PROP: a spindle through the palms, a stick through a sleeve.

    Lines marked "!!" are in view of the shot camera: fix every one. The sheet shows the worst moments from six
    sides. It takes about 4 s a checked frame, so run a whole film at `--step 4` in the background, then `--step 1`
    over each spell it flags. Run it for every character over every shot he is in, not only the interaction shots. `contact` follows the bones, which sit inside the fingers, so it called the fire
    film's spindle through his palms "touching"; `clip` caught it.
  - `sheet interactions.jpg --at HeroRig:wrist.L@F ...`, at each interaction's key frame. It renders six sides from
    inside the room, cutting walls away. Look at every row for the grip, gaps, clipping, an unfinished back,
    floating parts, and the eyes on the right thing.
  - Fix the target, the key or the model, then check again. Look at the context too: does each action show what its
    line says, when it says it?
- **Check the weight and the physics:**
  `blender -b scene.blend --factory-startup -P $SKILL/scripts/physics_check.py -- physics.json [--free W01,W02]`.
  - From the skeleton it works out each character's centre of mass, with a real body's mass split. On every frame it
    finds what holds him up: skin, clothes or shoes within 2.5 cm of a floor, a seat, a step or a rock top. Then it
    tests the motion against a real body's physics:
    - TIPPING: his weight outside what holds him up, so he would fall;
    - SKID: a start, a stop or a turn harder than the ground's grip allows;
    - FLOATY, STEERS and DROPS: in the air slower or faster than gravity, or changing course;
    - SKATE: a part that rests on something sliding along it;
    - JOINT: a knee backward or pointing away from its foot, a wrist, an ankle, the neck or the spine past its range,
      an elbow folded past 155 degrees;
    - STATUE: 1 s with no bone moving 1.5 mm.
  - "!!" marks what the shot camera sees: fix every one, or name it in the report.
  - TIPPING with "sitting or kneeling on nothing" means his body is above the floor under his weight. Lower him onto
    it, or put what he sits on under him.
  - Look at each flag in Blender or on the sheet whose command it prints. A floating knee or seat shows best from the
    side at floor height: on the fire film the stills and the shot cameras hid every one under fur hems and framing.
  - `--free` names shots where ground physics doesn't apply (underwater, space, a ride, a body carried). Only JOINT
    and STATUE run there.
  - It works whatever the rig: it finds the joints by name (MPFB, Rigify, Mixamo), and the supports are objects that
    keep their place and shape through the shot. A prop he holds, a spark burst or breath puffs are never supports.
  - The fire film's 4,368 frames took 2 minutes, or 3.5 on a busy machine.
- **Look at the stills** (start, middle and end of every shot), for framing and for continuity:
  - props attached;
  - nothing floating, clipping or appearing early;
  - arms not hiding faces;
  - the right thing in focus.
  A backpack once floated a metre above the hero's head in two delivered versions, because stills were judged
  only for framing.
- **Keep the overlay graphics off the picture's own labels,** once each card's place and frames are known (stat
  cards, counters, titles laid over the frames), before the gfx and film renders:
  `blender -b scene.blend --factory-startup -P $SKILL/scripts/gfx_band_check.py -- checks/gfxband --render-stills checks/gfxband/stills --boxes gfx_boxes.json --scan`.
  - `gfx_boxes.json` lists each card's name, first and last frame, and its box (or one test PNG of it). The script
    renders stills of every 4th frame of each card through its shot camera, and flags WHITE (label text, city dots,
    pins and white lines standing out under the card) and PRINT (dark print on a light surface) on every one.
    `--scan` lists the offsets clear on all of them.
  - The tunnel Short's W05 "20-25 km" card sat on the map's MECCA pin and label for the whole shot. Its box flags on
    all 17 stills, and the moved card's box on none.
- **Check the render settings:**
  `blender -b scene.blend --factory-startup [-P project_render_setup.py] -P $SKILL/scripts/render_guard.py -- --check`.
  - It stops on settings that make jagged edges, stutter or smears: resolution under 100 %, a filter under 1 px,
    too few samples, JPEG frames, a skipped frame step, a shutter not opening on the frame, Simplify capping
    subdivision.
  - It warns about curved surfaces shaded flat, whose facets show. Shade them smooth, or name a low-poly look on
    purpose in the report.
- **Test the edges on real frames.**
  - Render the middle frames of the 3–5 shots with the finest high-contrast edges (close-ups, thin props,
    silhouettes against the sky), with the final settings:
    `blender -b scene.blend --factory-startup [-P project_render_setup.py] -P $SKILL/scripts/fix_frames.py -- renders/edge_test center:F1,F2,F3`.
  - Then `python3 $SKILL/scripts/edge_check.py 'renders/edge_test/f_####_center.png' --frames F1,F2,F3 --sheet edge_test.jpg`.
  - Every frame must come out "ok". Look at the sheet's enlarged patches for stair steps.
- **Fix, rebuild, check again** until all of these are clean, or every flag left is deliberate.

### 6. Show the whole animation in Blender, and render only on the user's yes

- **Open the scene for them when step 5 is clean,** `glitch_hunt.py` included: no "!!" left, and every sheet looked
  at. Start it from a background shell (the command lasts as long as the window is open):
  `blender scene.blend --factory-startup -P $SKILL/scripts/review_view.py -- fast mix.wav[@offset]`.
  - It plays the whole film through the shot cameras with the sound, at real speed. Give it the current mix: the
    voice, the effects, and the music (or the voice and effects until the track arrives). They approve the sound
    too.
  - It hides whatever won't be in the render on that frame.
  - It works on a copy in the temp folder, so nothing done or saved in the window reaches the scene.
  - Wait for its "review view: ready" line.
- **Tell them, in a few lines:**
  - which window it is, and the keys: Space plays, Shift+Left goes back to the start;
  - what changed since they last saw it;
  - the flags kept as deliberate;
  - the effects used and their sources, and whether the music is theirs or a stand-in;
  - what the fast view leaves out: light, fog, materials and smooth surfaces. Send the edge-test frames with it,
    so they see the final look too;
  - the interaction sheet, so they see each interaction from every side.
- **Ask whether it's approved for the final render, and wait.**
  - No full render, and no render of a long part, before a clear yes.
  - Stills, timing tests, edge tests and single-frame fixes don't need one.
- **When they ask for changes:**
  1. Make them.
  2. Run step 5's checks on what changed.
  3. Close the old window, and open a new one.
  4. Ask again.
- **An approval covers what they saw.**
  - A later change they would see needs another look: a move, a pose, timing, framing.
  - Re-rendering frames to remove a glitch doesn't.
- **If they aren't at the Mac,** they can't see the window. Say so and wait. Don't offer a copy for their phone:
  they said "there is no need of phone copies". Only if they ask for a preview to watch away from the Mac:
  - half size and 8 samples, for example
    `--python-expr "import bpy; s = bpy.context.scene; s.render.resolution_percentage = 50; s.eevee.taa_render_samples = 8"`
    before `-P render_guard.py -o //preview/p_#### -s 1 -e N -a -- --draft` (Blender reads nothing after `--`),
    sent through `render_queue.py` like any video render;
  - encoded with the sound at 30 MiB or less, the limit for reaching their phone (two-pass x264 at the bitrate
    that fits).
  The yes still comes from them.

### 7. Render, then check every frame and re-render until nothing is glitchy

- **Hunt the glitches once more, right before the render,** on the exact file that will render, after the last
  change: `glitch_hunt.py`, `key_check.py` and `popin_check.py` again (late fixes add keys and move parts). The
  render starts only when none of them has a "!!" left, or each one left is named in the report. Run `popin_check.py`
  again on the fixed file after every pop-in fix, before re-rendering: the tunnel Short's first fix left part of the
  sand popping in.
- **Render discipline:**
  - motion blur shutter about 0.3, opening on the frame: `scene.render.motion_blur_position = "START"` in the render
    setup. A centred shutter also samples a moment before each cut, and smeared 9 of the deep-sea film's 67 first
    frames. The checks above run without motion blur and can't see it. START moves the risk to last frames, so key
    jumps at cuts CONSTANT (`references/blender-traps.md`, "Motion blur and cuts");
  - **4 motion-blur steps for an emission + transparent shell.** EEVEE's default `motion_blur_steps = 1` can jump such
    a shell's brightness (an x-ray view, a glow, a hologram) from one frame to the next while only the camera moves.
    Soyuz D02's x-ray shell went 133 → 111 of 255 over f613-614. With `scene.eevee.motion_blur_steps = 4` it held
    at 123, its value with no blur. Render a test frame of such a shot with blur off and on before the render, and
    give 4 steps only to the shots that need it: each step adds render time;
  - **hide a limb's wind-up from a close insert with the shutter.** A swing that crosses a close-up's lens between two
    keys shows on the frame whose shutter it falls in: Soyuz L04's glove crossed the 65 mm close-up on f4206. With
    the shutter opening on the frame (START, 0.3), hold the pose of frame f until f + 0.3 and pin frame f + 1's pose.
    The limb then travels while the shutter is closed (`references/blender-traps.md`, "Motion blur and cuts");
  - **one video render at a time, queued.** Never start a render while another video render is running, whoever
    started it (another session, another film). Send every video render through the queue, from a background shell:
    `python3 $SKILL/scripts/render_queue.py --name <film> -- caffeinate -is blender -b scene.blend --factory-startup [-P project_render_setup.py] -P $SKILL/scripts/render_guard.py -s 1 -e N -a`.
    - It waits while any Blender renders with `-a`, and starts by itself when that render finishes, in the order
      renders were queued. `render_queue.py --status` shows what is rendering and what is waiting.
    - Tell the user when a render is queued behind another, and which one it waits for.
    - This covers full renders, re-rendered ranges and preview renders. Single-frame fixes and stills are short and
      don't queue, but keep even those off the machine during a film render when you can (extra jobs beside film
      renders cut their speed 3-20x on this Mac);
  - load the guard last, after the project's render setup, before every long render (as in the command above).
    - It refuses to start with the settings step 5's `--check` stops on.
    - It waits before its first frame while an older video render still runs, if one was started without the
      queue.
    - It pauses on battery, or when the charger can't keep up: it reads the battery's signed current, because
      pmset says "charging" while the battery drains.
    - It prints progress;
  - **run a long render under the watchdog,** which restarts it after a GPU hang. Put the whole queue command after
    its `--`:
    `python3 $SKILL/scripts/render_watchdog.py --frames renders/frames -- python3 $SKILL/scripts/render_queue.py --name <film> -- caffeinate -is blender -b scene.blend ... -s 1 -e N -a`.
    - Headless EEVEE can freeze for good on a GPU readback: no new frame, no CPU use, no error
      (`references/blender-traps.md`, "Render hangs"). The fire film's render sat on one frame like that, 4.5 h in.
    - With no new frame for 5 min and no CPU use for 2 min, the watchdog samples Blender's stack. If the main thread
      isn't in a script's own wait (render_guard pausing for power), it stops that Blender, found only among its own
      child processes, and runs the command again through the queue.
    - The rerun resumes at the first missing frame. The watchdog deletes a half-written frame first, but the render
      setup must set `scene.render.use_overwrite = False`, or every restart renders from frame 1 again.
    - It gives up on a frame that stalls 3 times, and it saves each stall's stack next to the frames folder.
    - A restart queues again behind any render queued in the meantime. Say so if that happens.
    - To stop or restart a render, stop its Blender by PID, never by name, and check `ps`. Stopping the background
      task that ran the queue killed its render too, and a plain `kill` of the queue does the same. Expect it from
      the watchdog's task as well;
  - after a fix, re-render only the affected frame range (`-s first -e last -a`), then re-run the finish step;
  - `live_view.py` lets the user watch the render.
- **Check the real frames before the finish:**
  `python3 $SKILL/scripts/frame_check.py renders/frames --plan camera_plan.json --out frame_check.json --sheet frame_sheet.jpg --flags flags.jpg`.
  - It finds missing or truncated frames, black runs and one-frame flashes.
  - It finds pops on shots' first and last frames: motion-blur smears at cuts, keys a frame off.
  - It checks the motion inside every shot:
    - pop: a jump between calm frames, frame-wide or in one part of the frame;
    - fast: a burst worth a look;
    - freeze: a duplicated or held frame mid-move;
    - flicker: brightness see-sawing.
  - `flags.jpg` shows every flag as the frames before, at and after it. Look at each one.
- **Check the edges on the real frames:**
  `python3 $SKILL/scripts/edge_check.py renders/frames --plan camera_plan.json --out edge_check.json --sheet edge_sheet.jpg`.
  - Every shot's middle frame must be "ok", not JAGGED. Look at the sheet's patches.
- **Fix and re-render until it's clean.** Not one glitchy frame goes out. For each real fault:
  1. Find the cause: the keys (`fix_frames.py diag:`), the frames themselves, the settings.
  2. Fix the cause in the scene or the render setup.
  3. Re-render only the frames it touched, into a folder of their own: with `fix_frames.py` for single frames
     (`start:` for a smeared first frame, `end:` for a smeared last frame), or `-s first -e last -a` for a range.
  4. Keep the originals, swap the fixes in.
  5. Run both checks again on the whole film.

  Repeat until both checks are clean, or every flag left is deliberate and named in the report (a blackout, lights
  striking, fast action, a whip).
  - Never stop after a fix without checking again.
  - If a fault survives two fixes, stop re-rendering blindly. Look at its keys and frames, and change the approach:
    CONSTANT keys on the cut, more samples, a different shutter.
  - A fix that changes what the user approved (a move, a pose, timing) goes back to step 6 first.
- **Check the captions against the face** whenever captions are made or changed:
  `blender -b scene.blend --factory-startup -P $SKILL/scripts/caption_face_check.py -- captions.json 'captions/cap_####.png' caption_faces.json --eyes Eye.L,Eye.R --brows Brow.L,Brow.R --chin HeroRig:jaw --hero Hero`.
  - It tests each caption's real box against the projected face, scored EYES, MOUTH or EDGE.
  - Look at every flagged caption in the frames, and move any that covers the eyes or mouth, that caption alone,
    rather than re-rendering frames. MOUTH is an approximate zone, and a chin touch on a full-frame close-up can stay.
  - Caption timing and the other caption rules are in `references/quality-rules.md`.
- **Check the captions against on-screen text** on the real frames, before the finish (the airliner film's finish
  went out with dates on a calendar's printed year and captions on map labels; no other check sees text behind text):
  `python3.13 $SKILL/scripts/caption_band_check.py 'renders/frames/f_%04d.png' captions.json 'captions/cap_%04d.png' out/checks/capband`
  (Blender's python, for numpy).
  - Look at every row of its sheets; `--scan N,M` every caption over a moving shot with labels or print.
  - Move a colliding caption, that caption alone, to a height the scan finds clear on all its frames, and look at it
    again over its frames before the finish.
- **Check the overlay graphics against on-screen text** on the real frames, before the finish. The gfx sheets show
  a few frames of each card, and no caption check looks under a card:
  `python3.13 $SKILL/scripts/gfx_band_check.py out/checks/gfxband --frames 'renders/frames/f_%04d.png' --gfx 'renders/gfx/g_%04d.png' --scan`.
  - Every card on every frame it is on: "!!" when a label, a pin, a white line or print sits under it or right beside
    it. Look at every row of its sheets.
  - Move a flagged card, that card alone, to an offset the scan finds clear on all its frames, inside the safe area
    and off the shot's subject, then re-render its frames and check again. On the tunnel Short it flags the old W05
    card on 54 of 63 frames and the moved one on none.
- **Verify the finished file:**
  - duration and frame count match the original;
  - loudness is −14 LUFS (or the film is silent, as the user chose), and the true peak is −2 dBTP or lower before
    the AAC encode: `sfx_check.py mix ... --mix final_mix.wav`, with no MASK or DEAD-AIR left unexplained;
  - spot frames at the key shots look right;
  - `frame_check.py` on the finished video finds nothing new beyond the caption changes (they show as pops in the
    caption band). An encode can drop or double frames: they show as freezes and fast steps.

### 8. Deliver

Deliver only when every check is clean on the final version, or each flag left is deliberate and named in the
report:
- `glitch_hunt.py`, with no "!!" left and every sheet looked at;
- `key_check.py` on every scene file, with no "!!" left (RAMP, SPILL, EXTRAP, DUP), and CLASH-free builds where
  they were watched;
- `popin_check.py` on every scene file, with no "!!" left and every "?" sheet looked at;
- `check_cameras.py`, ROLL included;
- `motion_check.py`;
- `interaction_check.py` (contact, feet, clip and the sheet), with no "!!" clip line left;
- `physics_check.py`, with no "!!" flag left;
- `frame_check.py`, on the frames, and on the finished video for anything the encode added;
- `edge_check.py`;
- `gfx_band_check.py` on the final frames, for a film with overlay graphics, with no "!!" left;
- `sfx_check.py`, on the effect files and on the final mix.

For a captioned cut, every `caption_face_check.py` flag must be looked at in the frames: none left across the eyes,
and any kept one (a chin on a full-frame close-up) named in the report. Put the checks' numbers in the report's
proof, with the date the user approved the animation and how many re-render rounds it took.

1. **The final version, and only it.** They said: "there is no need of phone copies only give me final version".
   - One file: the whole film at full quality (the render's resolution and frame rate, not cut down to fit a
     size), with the captions if it has them.
   - No phone copies, no parts, no smaller copy and no clean second cut, unless they ask.
   - Send it with SendUserFile and also give its full path. Over 30 MiB it shows only in the desktop app on the
     Mac, not on their phone (the send may report the 30 MiB limit). That's expected: don't make a smaller copy.
2. **Editable project files:** the new .blend with `Cam<shot>` cameras bound to markers, the build script with the
   `SHOTS` list, and the backups of the originals.
3. **The sound:**
   - the BGM prompt again: `BGM_PROMPT.md`, with its Suno boxes pasted into the message;
   - the effects cue sheet (time, shot, file, source, licence);
   - the stems (voice, effects, music) next to the mix.
4. **The shot-by-shot report:**
   - `python3 $SKILL/scripts/shot_report.py --plan camera_plan.json --new qc_new.json --old qc_old.json [--captions caps.json]`
     builds the faults list and the shot table;
   - fill the rest from `assets/shot_report_template.md` (summary, moves table, before/after, files, how to change a
     shot);
   - publish it as a doc when a docs connector is available.
5. **The comparison,** made and kept in the film's folder:
   - `blender -b --factory-startup -P $SKILL/scripts/compare_side_by_side.py -- old.mp4 new.mp4 compare.mp4 --plan camera_plan.json`;
   - the sheet: `python3 $SKILL/scripts/compare_sheet.py old.mp4 new.mp4 sheet.jpg --plan camera_plan.json`;
   - name both, with their paths, in the report and the message, but send them only if they ask: the final
     version is the one file they get.
6. **Tell the user** about anything that changed beyond the camera, and about choices they may want reversed.

## Tools

All in `$SKILL/scripts/`. Blender scripts run as `blender -b <scene> --factory-startup -P <script> -- <args>`. Each
file's docstring has the full usage.

| Script | What it does |
|---|---|
| `camrig.py` | One story-driven camera per shot from `S(...)` specs: orbits (round the look point), paths, tracking, cranes, reveals, dolly zooms, focus racks, handheld, whips; keyed every frame and bound to markers; holds the picture's up on shots looking straight down or up (no 180-degree flip); a one-shot rebuild keeps to that shot's frames |
| `check_cameras.py` | Frame-by-frame camera check: framing, headroom, caption band, pans, jerks, bumps, ROLL (the picture spinning: a straight-down camera's flip), blocked views, a camera inside an object; JSON for the report |
| `key_check.py` | Keyed values before the render: RAMP (neighbouring keys of a light, emission, material, world or custom property over 45 frames apart, so the value creeps across shots, each named), SPILL (a slide running on through a cut), EXTRAP, DUP; `watch()` in a build script prints CLASH when a key lands on a frame already keyed with another value (the first is lost) |
| `motion_check.py` | Frame-by-frame check of everything else that moves (deforming bones, animated objects), on screen through the shot cameras, in the world and against its parent: POP, TWIST, ALL, FAST, HOLD (stutter), JITTER, SMEAR (a shake that motion blur streaks, on the face or the body) |
| `asset_search.py` | Free 3D models for each asset: Sketchfab, BlenderKit and Poly Haven searched (relevance, licence, polygons, textures, PBR, rig, real size, ratings), browser links for CGTrader, TurboSquid and the rest, and a thumbnail sheet. Plain `python3` |
| `credits_check.py` | Which downloaded models are really in the film: each one's mesh counts, mesh names and packed textures looked for in the rendered scene files, counted only on objects that render on some frame (keyed visibility read per frame); IN FILM, CHECK or NOT IN, with the frames to look at, so the YouTube credits name exactly those |
| `asset_check.py` | A downloaded or built model scored on the user's 100-point scale: topology, textures, PBR maps, UVs, polygons, rig, naming and scale measured; a six-side, wireframe and cold-light sheet for the points judged by eye |
| `interaction_check.py` | Interactions from every side: `sheet` (each moment from six sides, from inside the room), `contact` (a hand and its fingers against what they hold: FLOAT, CLIP, the touch frames), `feet` (planted feet against the floor: FLOAT, SINK, SKATE), `clip` (skin, clothes and props passing through each other: SELF, GARMENT, PROP, in view or hidden, with a six-side sheet of the worst) |
| `glitch_hunt.py` | Every shot before the review and the render: gear, people, props and the set through bodies (GEAR, PEOPLE, PROP, SET), BURIED characters, GAP (pieces that should meet), INSIDE (holes, open collars, the lens in a body), VOID, NEARCLIP, SHADOW (two suns), PLAIN, NOMAT; "!!" when the shot camera sees it; a sheet per shot of its frames, its characters' heads and every flag |
| `popin_check.py` | Pop-ins before the render: every object whose render visibility switches inside a shot (driven, keyed or NLA), measured on its first visible frame (its last, switching off) with object-ID renders through the shot camera and low-resolution renders of the film's look, with and without it; "!!" when the picture clearly changes, "?" when it changes faintly (a fade-in's first frame); a sheet for each |
| `zfight_probe.py` | Z-fighting before the render: rays through each shot's lens find two surfaces one behind the other closer than the depth buffer resolves there (from the camera's clip_start); LIKELY / RISK per shot, with the frame, the screen point and the two objects |
| `physics_check.py` | Real weight and physics for every character, from the centre of mass (the skeleton with a real body's mass split) and what holds him up on each frame: TIPPING (he would fall), SKID (beyond the ground's grip), FLOATY, STEERS, DROPS (against gravity in the air), SKATE (a resting part sliding), JOINT (past a body's range), STATUE (no breath); "!!" when the shot camera sees it |
| `render_queue.py` | One video render at a time: holds a render until no other Blender `-a` render runs (anyone's), then starts it, in queue order; `--status` lists what renders and what waits. Plain `python3` |
| `render_guard.py` | `-- --check` before showing the animation; loaded last before every long render. Stops on settings that make jagged edges, stutter or smears; warns about flat-shaded curved surfaces; waits for an older render still running; pauses on battery or when the charger can't keep up; prints progress |
| `render_watchdog.py` | Restarts a long render after a GPU hang. It wraps the `render_queue.py` command. With no new frame for 5 min and no CPU use for 2 min, and Blender's main thread not in a script's own wait (its stack sampled), it stops that Blender (only its own child), deletes the half-written frame and runs the command again, resuming at the first missing frame. Gives up after 3 stalls on one frame; saves each stall's stack. Plain `python3` |
| `frame_check.py` | The real rendered frames (or a finished video): missing or truncated frames, black runs, one-frame flashes, pops at cuts (motion-blur smears), and smooth motion inside shots (pop, fast, freeze, flicker), with a sheet of every shot's middle frame and one of every flag. Plain `python3` |
| `edge_check.py` | Smooth edges on real frames: the share of each frame's strong edges that are jagged (no anti-aliasing), and a sheet of the worst patches enlarged 4×. Plain `python3` |
| `fix_frames.py` | Re-renders single frames with the final settings into a folder of their own (`start:` fixes a smeared first frame, `end:` a smeared last frame, `center:` reproduces a frame), and traces a smear or flicker to its key (`diag:`) |
| `caption_face_check.py` | Each burned-in caption's real box (its PNG's alpha) against the projected face on every frame it shows, scored EYES, MOUTH or EDGE |
| `caption_band_check.py` | Text behind text: sheets of every caption's band over its first, middle and last frames (or `--n`, `--stack`), and `--scan`, which moves a caption through the heights and counts near-white label pixels and printed detail under its letters on every frame it is on, to find a clear height. Blender's `python3.13` (numpy) |
| `gfx_band_check.py` | Overlay graphics (stat cards, counters, titles) against the picture's own labels: under each card on every frame it is on, WHITE (label text, dots, pins, white lines standing out) and PRINT (dark print on a light surface); on the final frames with the gfx PNGs, or before the renders from each card's box over review stills it renders itself; `--scan` finds clear offsets; a sheet row per card. Blender's `python3.13` (numpy), or inside Blender for `--render-stills` |
| `sfx_check.py` | Sound without ears. `files`: each effect's sample rate, bit depth, lossy bitrate, cut-off top end, clipping, DC offset, cut-off tail, lead silence. `mix`: the voice against each stem while he talks (MASK), dead air, loudness, true peak, a spectrogram. Plain `python3` |
| `bgm_beats.py` | The beat map for the BGM prompt: length, sections of 8–30 s split at whip-ins and the narration's pauses, the hits, every shot's move and feeling. Plain `python3` |
| `cam_stills.py` | Three stills per shot (start, middle, end) at low resolution, with an index |
| `review_view.py` | Opens the whole animation in Blender for the user's approval, through the shot cameras (`-- fast [mix.wav@offset]` for smooth playback with the sound), on a copy so nothing reaches the scene; hides what won't render on each frame |
| `live_view.py` | A Blender window showing the newest finished frame of a headless render, with progress and time left |
| `compare_side_by_side.py` | Original and new camera work playing together, labelled per shot, with sound |
| `compare_sheet.py` | Before/after contact sheet: every shot's middle frame, original next to new |
| `shot_report.py` | The report's faults list and shot table, from the camera plans and both checks |

## Video only (no 3D scene)

Without the 3D scene a camera can't really move through the world. Say so plainly, then offer what honestly
works:
- reframing within the frame: slow push-ins and pans by cropping, which needs headroom in the resolution;
- stabilising or adding motivated shake;
- a mild 2.5D parallax from a depth estimate, on shots without fine edges (hair, smoke);
- re-timing with frame interpolation.

Find the cuts with ffmpeg scene detection. Don't promise orbits or dolly moves around the subject. Preserve
duration, and avoid warping artefacts.

## References

- `references/brief.md`: the user's brief, verbatim. Read it before planning a new pass.
- `references/camera-language.md`: moves, angles, composition (including 9:16), lenses and shot sizes, focus,
  motion quality, the film's shape, and the spacesuit film's moves as an example.
- `references/camrig.md`: every camrig option and real shot specs.
- `references/quality-rules.md`: the user's rules for the main character, faces, clarity, the premium look, props,
  interactions, real movement and physics, smooth motion and edges, edit and sound, premium sound effects, the BGM
  prompt, review and delivery.
- `references/asset-quality.md`: the user's guide to 3D asset quality: the ten attributes, where to search, how to
  judge a model before downloading, the 100-point score, and the checklist.
- `assets/bgm_prompt_template.md`: the BGM prompt's layout (Suno custom mode, a timed version, a short version), the
  one the user made "The Great Discovery" from.
- `references/blender-traps.md`: the Blender problems that cost hours, with fixes. Skim it before the first render.
- `assets/shot_report_template.md`: the report's layout.

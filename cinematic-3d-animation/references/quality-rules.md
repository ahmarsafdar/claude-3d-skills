# This user's quality rules for 3D animation

Each rule comes from feedback the user gave on their films, with the reason behind it. These apply to any pass on
their animations, not only the camera work. Thirteen of them come before everything else:
- ask which main character to use, every time a script or a voiceover arrives;
- search the free 3D libraries for every asset first, and build only what isn't there or isn't good enough;
- ask about the audio first when it's missing;
- polish every interaction from every side, in the context of its line;
- let nothing pass through anything: no hand through a prop or the other hand, no arm through an arm or the
  clothes, no face shaking into a smear;
- make the movement and its physics real: weight resting on what holds it, balance, gravity's timing, the ground's
  grip, joints in range, breath in every hold, loose parts that swing;
- show the whole animation in Blender, and render only on their yes;
- deliver not one glitchy frame;
- find every glitch before anything renders: hunt every shot (`glitch_hunt.py`) and look at every sheet, before
  the review and again before the render;
- give them only the final version of the film: one file at full quality, no phone copies;
- render one video at a time: a render waits in the queue while another is running;
- use premium sound effects only;
- always give them the prompt to make the background music.

## Faces and acting

**Their words:** "the main character is expressionless, no sign of pain on his face".

- **Every emotional beat needs a face that reads at phone size:** brows, eyes and mouth working together.
- **If the rig's brows barely move,** build separate brow meshes on the head bone with their own shape keys (knit,
  worry, raise, lower). Painted brows under a fringe vanish.
- **Push brows and eyes harder than feels natural:** about 1.7× gain. Keep mouth shapes at 1.0×, because past that
  the mouth interior pokes through the cheeks. Open the mouth wider with the jaw bone instead.
- **Tint the skin for state:** flush red for strain or heat; a cold blue nose and cheeks with purple lips.
- **Give the body layers:**
  - writhe (pain);
  - shiver (cold);
  - pant (breathlessness);
  - chatter (teeth).

  In a close-up, keep a shiver below the neck and make chatter slow and small, or the face smears ("No overlapping
  3D objects" below).
- **Let limbs and the head trail the body** slightly, so motion reads as weight.
- **Test faces before a full render:** a one-frame-per-expression sheet takes seconds. The old "strain" face read as
  a smile.

## Clarity and sharpness

**Their words:** "the animation in between is very bad and blurry".

- **No depth of field on faces:** close-ups at f/8 or with DOF off. Shallow focus goes only on props, racks and POVs.
- **Frame close-ups with headroom,** eyes to chin at least, not eyes-to-nose.
- **No fog, haze or volumetrics across a face.** They milk out the darks; the irises go grey.
- **Glass in front of a face** (a helmet, a visor) should reflect nothing at its centre. Check the shot from the
  close-up angle, because it can mirror a sunlit planet behind the camera.
- **Motion blur:** shutter about 0.3, opening on the frame (`scene.render.motion_blur_position = "START"`).
  - More than 0.3 smears the acting.
  - A centred shutter smeared 9 of the deep-sea film's 67 first frames: it sampled the sub or the hero jumping into
    place on the cut. `references/blender-traps.md` explains it, and `frame_check.py` finds it in the real frames.
- **Cuts:** hard cuts, with whips only into key beats. A whip on every cut means 8 smeared frames each time.
- **The final file is encoded for quality, not to fit a size:** the render's resolution and frame rate, x264 slow
  at CRF 17 or lower, as the tsunami film's finish was. An early phone copy at 0.8 Mbps turned the grain to mush.

## Helmets, glass and lights in reflections

- **Helmet close-ups go slightly above eye level.** From below, the neck ring covers the mouth.
- **A face-fill light near the camera shows up mirrored in glass** as a white streak (a "split face"). Give fills
  specular 0 and make them invisible to glossy rays. camrig's `fill` already does this.
- **Rim lights reflect as round disks** (shape DISK); a square softbox reflection looks like a bug.
- **On see-through objects:**
  - fades should use BLENDED, not DITHERED (dithered is grainy on glass);
  - skip inverted-hull outlines (they show through the glass as a coloured film).

## The premium look

**Their words:** "make it premium". The cheap look was art direction, not the render engine. Cycles ran 10–50× slower
and looked nearly the same.

- **Real reference textures where the audience knows the real thing.** In the spacesuit film that meant NASA's Blue
  Marble Earth with night lights, and a Milky Way background.
- **Per-shot rim lights** behind the subject, so they separate from dark backgrounds.
- **Volumetric haze, greebles on hard surfaces, and micro detail:**
  - skin pores;
  - cloth weave and wrinkles;
  - roughness variation.
- **A grade on the frames before captions:**
  - gentle bloom;
  - cool shadows, warm highlights;
  - vignette;
  - a 1 px fringe;
  - light grain.
- **Traps from the first premium pass:**
  - rim lights too strong blew faces to white;
  - Earth haze made the whole planet pale;
  - dense stars streaked into rain under motion blur.

## Props and costumes

**Their words:** the props are "very average".

- **Props must read as manufactured objects,** not primitives. Give them:
  - bevels, seams and panels;
  - labels, vents, hoses, buckles, status lights;
  - materials with variation and wear.
- **An "invention" highlight** should be a tint, a silhouette rim and an outline. Never paint the whole surface flat
  (that reads as clay).
- **Costume details that sell the idea:**
  - folds baked in;
  - real connectors and hoses;
  - shoes with real soles and toe boxes (flat boards read as cardboard).
- **No real logos, flags or real people's likenesses** unless the user asks. They ruled out the NASA logo, the US
  flag and a real astronaut's face.

## Continuity

- **Props stay attached through every shot.** A backpack floated a metre above the hero's head for 8 seconds, in two
  delivered versions, because the stills were judged only for framing.
- **Check on every review:** attachments, clipping, things appearing early, an arm hiding the face.
- **Sanity-check a prop's position against the bone it rides on,** in a frame where it is known to be right.

## The main character: ask every time

**Their words (2026-11-14):** "every time when I give you the script or the voiceover", ask "to make main character
new or use the previous one, always ask".

- **Ask on every new script or voiceover,** even when the answer looks obvious, before anything is built. Show a
  still of the previous main character with the question.
- **The previous one** is the series hero: an MPFB man with ash-grey curls,
  `~/SpacesuitInvention3D/assets/character.blend`.
  - Each film keeps a copy or an outfit of him in its own `assets/`: `character_swim`, `character_caveman`,
    `character_beach`.
  - Each film also has a supporting cast built to match him (`build_cast.py`).
- **The choices:**
  - him as he is;
  - him in a new outfit for this story;
  - a new main character: ask what they should look like, or propose a look and get a yes;
  - no main character.
- **A new main character meets the same bar:** an expressive face (the acting rules above), premium detail, clothes
  and shoes fitted to the real body, finished from every side.

## 3D assets: the best free model first

**Their words (2026-11-15):** when a project starts, "search the free asset from across the internet", and "if the
require model is not present than make it by yourslef otherwise its use the best 3d asset from the internet". Their
guide, with its 100-point score: `references/asset-quality.md`.

- **Search before building:** every prop, vehicle, building, animal, environment and new character, on
  Sketchfab, BlenderKit, Poly Haven, CGTrader, TurboSquid and the other free libraries (`asset_search.py`).
- **Judge the model, not the thumbnail:**
  - every side in the 3D viewer, the wireframe, real texture maps;
  - then `asset_check.py` after the download.
  - 80+ for close-ups, 65+ for the background once its faults are fixed.
- **Licences for a monetised channel only:** CC0, CC BY (credited), royalty-free, Sketchfab Standard. Credits go in
  `assets/CREDITS.md` and the YouTube description.
- **Downloads only after the user's OK,** with their own logins.
- **Measured on the capsule kit's Sketchfab downloads (2026-11-15):**
  - the fire extinguisher was a clean closed mesh with 2K PBR maps, but modelled 2 m tall where a real one is
    0.6 m: rescale on import;
  - the rigged kid had a sound rig (401 bones, every vertex weighted), but old Lambert materials with few PBR
    maps, 1,264 faces with no UV area, and stray geometry far from the body.
- **Build only when nothing passes;** a built model meets the same ten attributes.

## Interactions: polished from every side, in context

**Their words (2026-11-14):** when the characters interact, "it should be polished from every side, and it has a
great context according to the video".

- **Context first.** Every interaction shows what its line says, when it says it:
  - the right prop for the story, the place and the era, used the right way;
  - landing on the key word;
  - a grip, a push, a stumble or a reaction has its reason in the narration. Nothing happens just to fill the shot.
- **Contact that holds up from every side:**
  - hands grip: fingers round the handle, no gap, nothing through it (`interaction_check.py contact`: no FLOAT, no
    CLIP);
  - feet carry weight: planted while they bear it, no floating, sinking or sliding (`feet`: no FLOAT, SINK, SKATE);
  - sitting, leaning and lying touch what they rest on;
  - a prop in hand moves with the hand from the frame of contact; a hand-off switches on the one frame where hand and
    prop meet;
  - no body, clothing or prop passes through another (`clip`: no "!!" line; "No overlapping 3D objects" below).
- **Acting in the interaction:**
  - eyes on the thing or on the other person (a look to the camera only for a gag);
  - effort shown in the face and the body: a strain, a lean, the weight shifting;
  - an anticipation before, a follow-through after;
  - the other hand and the feet doing something sensible, not frozen.
- **Finished from every side.** The backs of characters, props and sets are modelled and textured, not open or
  blank, because a camera move or the next shot can see them. The interaction sheet shows each moment from six
  sides; look at every one.
- **Traps from the user's films:**
  - MPFB copies keep the MASK modifiers that cut the body away under the clothes. Switch them off on copies, or the
    hands float with no arms.
  - Several IK constraints on one bone don't solve together. Use one per hand, and hop the target.
  - Cast shoes fitted to the hero's basis vertices sat at his feet, not theirs (the cast is shape keys on his
    basis). Fit shoes to an evaluated copy.

## No overlapping 3D objects

**Their words (2026-11-15):** "avoid these kind of mistake or overlapping of 3d object", with four screenshots
of the fire film's review copy:
- the hand-drill spindle running through his palms instead of between them (A03-A07);
- his hands sunk into each other (A03);
- his crossed forearms passing through each other and into the fur tunic as he hugs his knees (H06);
- a smeared purple mouth in a close-up of the cold hook.

None of these was caught by the stills or by the film's own pose and blur checks. `motion_check.py` would only have
listed the shaking as 86 JITTER flags, which its notes called deliberate in a shiver. `interaction_check.py contact`
called the spindle through his palms "touching", because it follows the bones and they sit inside the fingers.
`clip` and SMEAR were added for this.

- **Nothing passes through anything, from any side the camera sees:** skin through skin, skin through clothes,
  props through hands or clothes.
- **Build it right:**
  - **A prop between two hands** (a drill spindle rolled between the palms, a rope, a stick): each palm on the
    prop's surface, on its own side. Grip targets sit on the surface facing each palm, never on the centre line;
    fingers curl round it. Rubbing moves the hands along the surface in opposite directions, and the prop turns with
    them.
  - **Hands that meet** (clapping, clasping, rubbing, praying): palm skin meets palm skin and stops there. Keep the
    palm bones a palm's thickness apart (measure the rig: about 3 cm on an adult).
  - **Crossed arms, a self-hug, arms round the knees:** decide which forearm lies on top and keep it there for the
    shot; it rests on the other arm (or the knees), raised by that arm's thickness. Elbows out, so the forearms meet
    only where one lies on the other.
  - **Clothes over a pose:** a pose that folds the body (knees hugged, arms crossed over the chest, a deep crouch)
    pushes the body through loose clothes. Choose one:
    - pose the limbs outside the garment;
    - add a pose-driven corrective shape key to the garment;
    - simulate it as cloth with the body as a collider;
    - offset it from the skin (Shrinkwrap with an offset, Solidify outward).

    On a hero whose clothes stay on, the MASK modifiers that cut the body away under the clothes stop skin
    poking through. They are kept on, unlike on copies whose clothes change ("Interactions" traps above).
  - **A face in a close-up never shakes into a smear.** A shake faster than about 4 frames a cycle (6 a second at
    24 fps) can't read as motion: each frame lands on a random position, and the shutter draws the rest as a
    streak. In close-ups, keep a shiver below the neck, or hold the head steady against it. Make chatter smaller
    and slower (2 degrees of jaw or less, 0.2 s a cycle or slower: 5 frames at 24 fps), or show it in a wider
    shot, or let the sound carry it.
- **The checks that prove it, before the user sees it:**
  - `interaction_check.py clip` over every shot where a character moves: fix every "!!" line (in view of the shot
    camera). Crossings hidden from the camera (under the outer clothes, behind him) are listed without "!!": they
    can stay unless another shot sees that side. Look at its six-side sheet.
  - `motion_check.py`: no SMEAR ON THE FACE. A SMEAR on the body is a fault unless it is fast action, named in the
    report.
  - Every close-up's key frames at 100 %, when the edge test renders them: lips, teeth, eyes and fingers sharp.
- **Measured on the fire film's review copy (2026-11-15):**
  - A03, the hand drill (frames 486-565, every 4th): the spindle through his fingers, up to 899 crossing
    triangles, in view on 19 of 20 checked frames; the left hand through the right, 338; the fur pelt through his
    arms, 617; the kilt hem through his thighs.
  - H06, the knee hug (285-347): the left forearm through the right, 344, in view on 15 of 16; his hands into his
    shins; the pelt through his thigh, 841.
  - H04, the cold hook's close-up: two causes, each enough on its own. The whole-body shiver shook his head, so
    his eyes, lips and jaw streaked 15-16 px a frame. The jaw chattering 3.2 degrees every 0.11 s (2.6 frames a
    cycle) streaked his lips, jaw and tongue 13 px with the shiver muted. At 2 degrees every 0.2 s or every 0.25 s
    the chatter was clean.
  - Every fault in the four screenshots was found. The clip sheets showed each from six sides.

## Real movement and real physics

**Their words (2026-11-15):** "the movement of the character should look real", and "the physics of the character
also should look real".

- **Weight rests on what holds it.** Every pose has a support he visibly rests on: planted feet, a kneeling knee, a
  seat, hands on the ground. His skin, clothes or shoes touch it (within 1-2 cm), and his centre of mass stays over
  it. Pose from the support up: plant the knee or the seat first, then put the hips over it. Never set a kneel or a
  sit by the hips' height alone: on the fire film that left him kneeling and sitting 8-20 cm above the floor in
  most shots.
- **Balance while moving:** the hips travel over the standing foot before the other one lifts; a push leans into
  it, a pull leans back from it, a load carried on one side tips the body the other way; a reach far forward
  steps, or puts a hand down.
- **Gravity sets the timing.** Whatever is in the air comes down at 9.8 m/s2:
  - a 1 m drop takes 0.45 s (14 frames at 30 fps, 11 at 24), a 2 m drop 0.64 s;
  - a 30 cm hop is 0.5 s in the air, half of it rising;
  - no hanging at the top, no drifting down, no steering in the air;
  - a landing bends the knees and hips over 4-8 frames, and the arms keep going a moment longer.
- **Momentum and grip.** Nothing starts or stops dead:
  - ease every move in and out over 6-10 frames (0.2-0.33 s);
  - a walk takes a step or two to reach speed: walking 1.2-1.5 m/s at about 2 steps a second, jogging 2.5-3.5,
    running 4-6;
  - the feet can only push as hard as their grip allows (about 0.8 g), so a sharp start, stop or turn needs a lean
    and a few steps;
  - heavy things move slower, and the body braces before it lifts or catches them.
- **The order of a move:** an anticipation first (a dip before a jump, a wind-up before a throw, a breath before a
  shout), the action led by the hips, then the follow-through: the arms, the head and loose parts arrive 2-4 frames
  later and settle.
- **Joints bend only the ways a body bends:**
  - knees and elbows never backward;
  - a bent knee points where its foot points, give or take 30 degrees;
  - the head turns about 80 degrees from the chest and tips about 60; the spine twists about 45;
  - the wrist bends about 80 degrees either way, the ankle 20 up and 50 down.

  Past those are IK flips, wrong pole targets and keys pushed too far.
- **A living body is never still.** Every hold keeps breathing (12-20 breaths a minute, deeper and faster after
  effort, seen in the chest and the shoulders), with a small weight shift every few seconds and a blink every 2-6 s.
  A body frozen for a second reads as a mannequin.
- **Loose parts obey physics too.** Long hair, a pelt, a kilt, a cape, straps, a pouch or a rope swing after the
  body moves, then settle. Give them a cloth simulation with the body as a collider, spring bones, or overlap keyed
  2-4 frames behind. Then run `interaction_check.py clip` on them: a simulated cloth can still pass through a limb.
- **Real motion first.** For walks, runs, jumps, falls, sitting down and getting up, lifts and throws, look for a
  motion-capture clip before keying by hand:
  - Mixamo's animations are royalty-free in commercial projects, with no credit needed. They need an Adobe sign-in,
    which the user does themselves;
  - the CMU motion-capture library allows use in commercial work, but not reselling the data. Take it from CMU's own
    site, because some converted copies (the 4TU FBX set) are NonCommercial;
  - downloads only after the user's OK, as with every asset;
  - retarget onto the rig, then plant its contacts and check it like keyed animation.

  Not yet tried on the MPFB hero: retarget one clip first and look at it before planning a film on it.
- **The check that proves it:** `physics_check.py`, before the user sees the animation and before every long render.
  It flags TIPPING, SKID, FLOATY, STEERS, DROPS, SKATE, JOINT and STATUE. Fix every flag marked "!!", or name it in
  the report as deliberate. Look at each one, from the side at floor height for a floating knee or seat: the stills
  and the shot cameras hid every one on the fire film, under fur hems and framing.
- **Measured on the fire film's review copy (2026-11-15):**
  - In 44 of its 67 shots (34 in view) he kneels or sits on nothing. Under his centre of mass his body is 8-20 cm
    above the floor, and only his feet and shins touch it. In A03 his knee joints sit 19 cm up and his kneecaps
    hover; in B05 the kneeling knee's joint is 24 cm up and the front foot 10 cm; in the cold hook (H01-H06) his seat floats
    11 cm. Nothing had caught it: not the stills, the shot cameras, `clip`, `contact` or `feet`.
  - In the cold hook his feet also skate 1.3-2.3 cm a frame as he rocks.
  - 9 holds are frozen for 1.1-3.7 s.
  - In 5 shots his wrists bend 91-124 degrees past rest, with his hands flat on the ground under a leaning body.
  - Hops land at 1.6 g and 3 g, and two jumps float at 0.7 g.
- **On the lightning rod film:** the 0.77 s triumph jump came out clean. A climb, a car ride and a sofa read as
  braced, where balance isn't judged. It found his feet skating in a walk and a dance, and a static shock blowing
  him 4 m backward on gliding feet (R05).

## Glitches to catch before the render

**Their words (2026-11-17):** "find this type of glitch before the render before anything start", with 12
screenshots of the delivered Thai cave film. Every one had passed the stills, `check_cameras.py`,
`physics_check.py`, `motion_check.py` and 18 hand-picked `interaction_check.py clip` jobs:

1. **Worn gear through the body:** the hero's arms 9-10 cm inside his side-mount tanks, his sleeve cuffs showing on
   the tanks (C03, C53). The clip jobs never covered those shots, and `clip` tests gear against the skin, not
   against the clothes: here the wetsuit was what crossed the tanks.
2. **People through people:** boys' arms through their neighbours' shoulders as they hug (C28); rescuers' arms
   tangled through each other round the stretcher (C69).
3. **Bodies inside the set:** the sitting boys' feet and hips 10-47 cm inside the ledge (C25-C28). Their seat was
   set by the root's height, not from the ledge up.
4. **A carried person gone from his carrier:** the boy keyed on smooth curves against a stretcher keyed on straight
   ones slid off it; in C71 he rode 65 cm below it, inside the slope, while the stretcher went up empty (C70-C73).
5. **Gear off the body it is strapped to:** the strap handle stood 10 cm off the boy's back, so the hero's hand held
   it in the air (C60-C65), with his fingers through it at the grip (C60).
6. **Pieces that don't meet:** the rope tie-off wrapped a circle beside the rock knob instead of the rock, its pieces
   ending 3-4 cm short of each other (C15, C21); black rods floating off the stretcher (C71); the memorial's diver
   silhouette a blocky pictogram in parts (C81).
7. **An effect that misses parts:** the mint highlight turned the sleeping boy pale but left his shirt's hem tubes
   red, so his neck looked cut open (C57).
8. **Seeing inside:** an open collar with nothing in it, the camera looking into the shirt (C61).
9. **Placeholders:** a flat white card standing in for the daylight at the cave mouth (C03); blank box houses and
   single-plane rice fields (C06).
10. **Doubled shadows:** two shadows for every rider at sunset (C84). The world was set to cast its own HDRI sun
    shadow (EEVEE's `use_sun_shadow`) next to the sun lamp's.
11. **Faces and hair:** every boy with the same face and the same frozen open mouth, riding home as at the first
    scare (C06, C84); a boy's hair a smudge with stray strands on his neck (C60).
12. **Set edges:** a raised slab with a hard edge in a field, and the road ending in a hard edge (C84).
13. **Z-fighting (found later, 2026-11-19, on the electric airliner's final frames):** the 400 km map (E55, E56) had
    a sea box 0.2 m under a flat land polygon. Its cameras kept camrig's default clip, 0.02 m to 250 km, and craned
    up to 1,450 m, where the depth buffer resolves only metres. So whole land triangles lost to the sea in
    straight-edged slabs for about 20 frames (two all sea), and wedges cut into the land in the next shot. As the
    crane went higher, the land polygon's edge also came into view as a straight band. Fixed by a clip of 50 m to
    20 km, the sea 2 m under, and the land reaching past the frame; 124 frames re-rendered.
    - Give every far camera (maps, aerials, skies, long lenses across a runway) a `clip_start` as large as its
      nearest subject allows: the depth step at distance d is about d² / (clip_start × 2²⁴).
    - Keep stacked layers (decals, labels, water under land, paint on tarmac) apart by more than that step.
    - Make every set piece reach past the frame at the widest moment of each move, not just at its middle.
14. **A light creeping across shots (found later, 2026-11-20, on the Soyuz landing film's final frames):** the rocket
    light's off-key before the landing burst was lost: two keys 0.03 s apart rounded onto one frame. The 6000 W light
    then slid from 0 to 4800 W through G04-G08, a warm patch on the grass under the capsule. The same light's G03
    burn faded on into G04's first 7 frames, which opened blown out. A slow creep is no pop, so only the eye on the
    final frames caught it.
    - Key events f − 1 off, f on, and hold between them with CONSTANT keys.
    - LINEAR keys are no switch: the Soyuz cabin sun faded 4 → 0 over three shots that way.
15. **A picture spinning on a camera that looks straight down:** R07, a fixed lens over the falling capsule, spun 180
    degrees in 3 frames as the capsule passed under it. TRACK_TO's world-Z up follows the view's heading there.
16. **A rebuilt shot drifting:** E06 rebuilt on its own sampled the next shot's first frame, and its orbit rose 11 m.
    camrig now keeps a shot to its own frames.
17. **Render-time faults the checks above can't see:** an x-ray shell's brightness jumping 22 levels in one frame
    under EEVEE's 1-step motion blur (D02), and a glove's wind-up crossing a 65 mm close-up for one frame (L04).
    SKILL.md step 7 has both fixes: 4 blur steps for such shots, and a pose held until f + shutter.
18. **A part popping in mid-shot (found later, 2026-11-26, on the Haramain tunnel Short's final frames):** the sand
    inside the box tunnel's mouth was hidden until a value passed 0.3, and on that frame (U06, 3801) it appeared as a
    floating shelf with a 1.13 m face: the walkways meant to hide its side rows start 10.5 m further in. The fix
    lowered the rows in the mouth only, and a slab of the same sand still popped in further along in the delivered
    film.
19. **A card on the picture's own labels (the same film):** W05's "20-25 km" stat card sat on the 3D map's MECCA pin
    and label for the whole shot, and its label line ran into MECCA at the end. The gfx sheets showed only its entry,
    landed and exit frames, and the caption checks don't look under overlay graphics. Moved 631 px up.

- **Catch them with `glitch_hunt.py`** on every shot, never a hand-picked list, before the review in Blender and
  again right before the render. It measures 1-6, 8, 9 and 10: GEAR, PEOPLE, PROP, SET, BURIED, GAP (gear must touch
  whoever wears it; rope ends must meet the next piece), INSIDE, VOID, NEARCLIP, SHADOW, PLAIN and NOMAT. "!!" marks
  what the shot camera sees. `zfight_probe.py` measures 13, on every scene file at the same two points: it flags the
  old map at 2,603 likely samples in E55 and 497 in E56, and the fixed one at 0.
- **The Soyuz faults are measured too:**
  - `key_check.py` measures 14 on every scene file (RAMP, SPILL; `watch()` in the build for CLASH). It flags the
    rendered steppe file's rocket light and flames, and the fixed file at 0.
  - `check_cameras.py` measures 15 as ROLL: 113 degrees in one frame on the rendered R07, 0 on the fixed one.
  - camrig prevents 15 and 16 when it builds.
- **The tunnel faults are measured too:**
  - `popin_check.py` measures 18 on every scene file, at the same two points as glitch_hunt: every object whose render
    visibility switches inside a shot, and how much of the picture changes on its first visible frame. It flags the
    rendered U06 shelf (0.58 % of the frame changes clearly) and the fixed file's slab (0.09 %).
  - `gfx_band_check.py` measures 19: before the gfx and film renders from each card's box over review stills, and on
    the final frames before the finish. It flags the old W05 card on 54 of its 63 frames and the moved one on none.
- **Then look at its sheets, one per shot,** for what only eyes catch:
  - every face fits its line: fear, relief, joy, effort, sleep. Not one frozen expression on everyone, and not one
    face cloned across a crowd;
  - hair sits on the head: no smudges, no stray strands;
  - every carrier holds the person it should (a stretcher, a raft, a bike, a seat, arms), and every held thing sits
    in the hand;
  - an effect on a character (a glow, a highlight, a colour change) covers every part of him: hems, collars, cuffs,
    straps;
  - props look like what the plan names: no box, plane, card or pictogram standing in for a real thing;
  - the set has no hard edges, slabs or seams in view.
- **Measured on the delivered cave film (2026-11-17):** C03: the tanks 9.9 and 9.0 cm into the hero, a fault on all
  14 checked frames; the chin strap 4.2 cm into his jaw; the hanging regulator 3.8 cm into his head; the daylight
  card, 1 face over 11 % of the frame. C15: the rope pieces' ends 2.7-3.7 cm apart, 40-120 px on screen.

## Smooth motion and clean edges

**Their words (2026-11-13):** there should not be a single render that is glitchy or has issues; re-render "again
and again" until it is the best animation possible, with "smooth motion", and "the edges should be smooth as well".

- **Not one glitchy frame in a delivered film.** Check, find the cause, fix it, re-render the frames it touched, and
  check the whole film again, as many rounds as it takes. A flag stays only when it is deliberate, and the report
  names it.
- **Smooth motion:**
  - starts and stops eased (Bezier keys);
  - no jump inside a shot;
  - a pose or position may jump only exactly on a cut frame, keyed CONSTANT;
  - no duplicated or held frames mid-move;
  - no IK flips, twisting forearms or props snapping to a new parent;
  - shutter about 0.3, opening on the frame;
  - no skipped frames;
  - the film's own frame rate from render to encode.
- **Smooth edges:**
  - render at 100 % with the default 1.5 px filter and EEVEE at 32 samples or more (Cycles 64 or more, denoised),
    saved as PNG;
  - curved surfaces shaded smooth (Smooth by Angle about 30 degrees), with enough segments or a Subdivision
    Surface that a close-up's outline shows no corners;
  - hard edges bevelled a little, so they catch the light (the premium look);
  - thin bright lines (wires, stars, strands of hair) shimmer: thicken them slightly or add samples.
- **The checks that prove it:**
  - before the user sees it: `motion_check.py` on the animation (no SMEAR on a face), `interaction_check.py clip`
    on every shot with movement, `physics_check.py` on every character (no "!!" flag), `render_guard.py --check` on
    the settings, and `edge_check.py` on test frames of the key shots;
  - after the render: `frame_check.py --flags` and `edge_check.py` on the real frames.
  - Every flag is looked at in the frames, never waved through on its numbers.

## Edit and sound

- **Ask about the audio first,** when the film comes without it.
  - Check before asking: an audio file the user named, an audio track in the original video, sound strips in the
    .blend, a mix in the project folder.
  - Then ask:
    - a voice-over: will they send one?
    - music: a track of theirs, or none? The BGM prompt comes either way (below).
    - sound effects: premium ones from where (below), or none?
    - or a silent film?
  - Never make up a voice or pick music unasked. When the audio is there, just use it.
- **Keep the cut times;** they are timed to the narration.
- **Whooshes only on the whip cuts,** and drive the edit's sound from the same list the cameras whip on.
- **Final loudness −14 LUFS,** two-pass loudnorm.
  - True peak −2 dBTP or lower in the WAV before an AAC encode, because AAC adds about 0.7 dB. The capsule film's
    mix measured −1.4.

## Sound effects: premium only

**Their words (2026-11-13):** the SFX "should be more polished"; no SFX added just to have them, "only premium sound
effect".

- **No synthesised effects in a delivered film.** Until then the invention films' effects were built in code from
  filtered noise and sine tones (`*_sound.py`, `capsule_gens.py`, `make_sfx.sh`), down to an `antenna_boing`. That
  is the cheap sound. Code may make a guide track for timing; it never ships.
- **Sources, in this order:**
  1. The user's own library. Ask where it is, once.
  2. Libraries that allow commercial use: Mixkit, Pixabay, the Sonniss GDC
     bundles, Freesound CC0 (CC BY needs a credit).
     - Never BBC Sound Effects (its licence is non-commercial), and nothing ripped.
     - Download only after the user's OK, naming each file, its source and its size.
  3. An AI generator (ElevenLabs Sound Effects; Higgsfield's Mirelo SFX), only with their OK, since it costs
     credits.

  Every effect goes on the cue sheet: time, shot, file, source, licence.
- **The technical bar,** measured by `sfx_check.py files`:
  - WAV at 44.1 or 48 kHz, 16 or 24 bit, full band (no CUTOFF);
  - MP3 only at 256 kbps or more;
  - no clipping, no DC offset;
  - the tail faded;
  - the lead silence trimmed. Most Mixkit files start 70-250 ms late: 2-8 frames out of sync if placed as they are.
- **Fewer and better:**
  - an effect only where something on screen or a story beat earns it;
  - whooshes only on whip cuts;
  - one continuous ambience bed per place, so there is never dead air.
- **Polish:**
  - Layer it: a sharp attack, a body and a tail, with a sub layer under big impacts.
  - Never the same file twice in a row: another take, ±1-2 semitones, a different layer.
  - Place it on the frame of contact.
  - Pan it with its place on screen. Show distance by level, high cut and reverb.
  - Match the room: muffled and low-passed underwater, a long tail in a hall, dry outdoors.
  - Fade every edge, and high-pass at about 30 Hz.
- **The voice stays on top,** measured by `sfx_check.py mix`:
  - while he talks, effects stay at least 4 dB under the voice, beds and music at least 8;
  - the big hits go in the pauses.
- **Ears decide.** Claude can't listen, so the user hears the effects in the Blender preview before the render
  (`review_view.py` with the mix). The numbers only catch what's wrong; they don't prove a sound is good.

## Background music: always a prompt

**Their words (2026-11-13):** "always give me the prompt to make the bgm".

- **On every film,** even when they sent a track (it's theirs to use or not):
  - give it in the message, with the Suno boxes as code blocks, so it's easy to copy on a phone;
  - save it as `BGM_PROMPT.md` in the project's audio folder.
- **As soon as the cut times are known** (after the plan), so the track gets made while the scene is built and
  rendered. Give it again with the delivery.
- **Build it from `bgm_beats.py`:** the length, sections of 8-30 s, the narration's pauses, the hits. Use the format
  of `assets/bgm_prompt_template.md`, the one the user made "The Great Discovery" from:
  - Suno custom mode: style, exclusions, section tags;
  - a timed version;
  - a short version.
- **Musically:**
  - keep the series sound;
  - instrumental, an underscore that leaves room for the voice;
  - a few seconds longer than the film;
  - one clean final hit on the last shot, not a fade.
- **Fitting their track:**
  - by whole bars, joined on downbeats with ~30 ms equal-power crossfades, never time-stretched;
  - the groove enters on a key cut, and the last hit lands on the last shot;
  - ducked about 14 dB under the voice while he talks, swelling in the pauses.
- **Captions** are short chunks of 2–4 words in a bold font.
- **Captions stay off faces:**
  - run `check_cameras.py` with the caption band on whenever captions might be burned in, even if they come later;
  - once the caption PNGs exist, run `caption_face_check.py`: each caption's real box against the face on every frame
    it shows, scored EYES, MOUTH or EDGE;
  - look at every flagged caption in the frames. Move one across the eyes, that caption alone, instead of
    re-rendering frames (the deep-sea `PLACE`), with a heavier outline where its new spot is bright;
  - the MOUTH zone is approximate. On the deep-sea H03 full-frame close-up there was no face-free spot, and three
    MOUTH-scored captions sat on the chin under the snorkel with the mouth clear, so they stayed. A chin or forehead
    touch (EDGE) can stay the same way.
- **Captions stay off on-screen text.** A caption over a calendar's printed year, a display, a map's city labels or a
  title card turns both into a jumble, and neither the brightness check nor the face check sees it. The airliner film
  went out of its finish with four (2026-11-19): both dates on the calendar's "2026", "for about 400 kilometers" on
  the Xuzhou label, "between nearby cities" on Qingdao where the hops meet. So:
  - once the caption PNGs and the frames exist, make `caption_band_check.py`'s sheets and look at every caption's
    row; scan (`--scan`) every caption over a moving shot with labels or print, because a label can pass through
    between the sheet's frames;
  - move a colliding caption, that caption alone, to a height the scan finds clear on every frame it is on (no
    near-white label pixels under its letters, under 2 % detail), then look at it over its frames: a clear band can
    still cover what the shot is about (the hop routes); keep one height through a shot;
  - the airliner's moves: the two dates to 6.8 % from the top, on the wall above the calendar's binding; the three map
    captions to 41.5 %, the one height where no label passes behind them.
- **Captions change on the cut.**
  - The edit cuts a few frames before each new line, so a caption timed to its first word changes 3–4 frames after
    the picture does.
  - When the next caption starts up to 6 frames after a cut, and the old caption's words are done by the cut, start
    it on the cut instead (`SNAP = 6` in `~/DeepSeaSubInvention3D/scripts/dss_captions.py`).
  - On the deep-sea film, 64 caption changes moved onto cuts this way.
  - Lay them over the film as one image per frame: a link to the caption PNG on screen then (or a blank), read as a
    30 fps sequence (`caption_track` in `~/ElectricAirlinerInvention3D/scripts/airliner_finish.py`). The finishes
    up to the cave film used an ffconcat list of the PNGs with durations; ffmpeg reads each still at its default
    25 fps, so start times round to 1/25 s and caption changes land a frame early or late, off the cut they were
    snapped to (measured on the airliner film, 2026-11-19). Prove it on black frames with `--nograde`: the caption
    band changes on exactly the captions' first frames.
- **Captions on white.** A film full of white sets (the airliner's hangar floor, cabin and ticket hall) gets the
  heavier outline and shadow on every caption, not just a moved one: on dark frames it looks the same as the light
  outline, and on white the light one reads only through its shadow. `caption_contrast.py` in the airliner project
  measures the share of each caption's letters on bright pixels over the real frames.

## Review habits

- **No render before the user approves the whole animation in Blender.** Their words: "before start render show me
  the complete animation in 3d blender. if the user approve then start render".
  - Open it with `review_view.py -- fast sound.wav`: the shot cameras, the sound, real speed.
  - Ask, and wait for a clear yes. A later change they would see (a move, a pose, timing) needs another look.
  - Stills, timing tests, edge tests and single-frame fixes don't need it.
- **One render at a time.** Their words (2026-11-14): "if there is already render ongoing", the video "should not
  be sent to the render. Once the one render is finished, then the render should be again sent".
  - Every video render goes through `render_queue.py`. It waits for any running Blender render, anyone's, and starts
    by itself when that one ends.
  - Say when a render is waiting, and for which one.
  - Never stop someone else's render to make room without their OK.
- **They like to watch long renders live.** Use `live_view.py`.
- **The review window works on a copy** in the temp folder, so a save there can't overwrite the scene. After a
  rebuild, close it and open a new one: File → Revert would reload the old copy.

## Delivery

- **Only the final version.** Their words (2026-11-17): "there is no need of phone copies only give me final
  version". The day before, after a film came as four files (clean and captioned, two phone parts each), they said
  "give me single one version".
  - One file: the whole film at full quality, with the captions if it has them.
  - No phone copies, no parts, no smaller copy and no clean second cut, unless they ask.
  - Send it with SendUserFile and give its path. Over 30 MiB it reaches only the desktop app on the Mac, not their
    phone. That's expected: don't make a smaller copy for the phone.
- **The before/after is made but not sent:** the side-by-side video and the sheet stay in the film's folder, named
  with their paths in the report and the message. Send them only if they ask.

## Honesty

- **Verify on real renders,** with stills and the finished file, not dry runs.
- **Report faults found in the original,** and anything changed beyond the camera (a bug fix, a light removed).
- **Say what wasn't verified,** including what the checks can't see:
  - `frame_check.py` works on 96 px thumbnails, so it misses jumps smaller than about 8 px of the whole frame.
    `motion_check.py` finds those in the animation before the render.
  - `edge_check.py` scores only the frames it is given.

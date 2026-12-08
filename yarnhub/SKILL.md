---
name: yarnhub
description: Make an original war-history film in the Yarnhub animation style - one real engagement as a 16:9 3D documentary thriller with named people on both sides, weathered machines, gunsight and shell-ride views, a slow heavy camera, hard cuts at the weapon's pace, name cards, floating captions and a fast narrator. Writes the sourced script, plans every shot from the voice-over, builds cameras, gun beats and look in Blender (or writes AI-video prompts and assembles the user's clips), adds graphics and licensed sound, runs every check, gets the user's OK, renders, and measures the film against the reference. Use whenever the user mentions Yarnhub or that style, wants a tank, naval, air or infantry battle animation, a WW2 or military-history documentary film, sequence, trailer or Short in 3D, names an engagement, a tank ace, a ship or a pilot to film, or hands over a war-history script or voice-over, even if they never say Blender. A one-minute vertical battle Short with a game HUD is the history skill.
---

# Yarnhub: war films in the 3D documentary style

This skill makes original films in the style of the Yarnhub channel: one real engagement, told as a documentary
thriller in realistic 3D. The style was measured, not guessed: ten of the channel's films, five trailers and three
Shorts, 2,185 shots, frame by frame (`references/style.md`). Every tool reads its targets from that measurement
(`scripts/yhstyle/reference.json`), and the finished film is measured the same way. It delivers the finished
film, not a plan.

What it builds:
- **A sequence** (25-150 s): one engagement, or one chapter. This is the unit: complete on its own, and what a
  film is made of.
- **A film** (11-20 minutes): seven to eleven chapters, each built and approved as a sequence in its own project,
  then joined with `scripts/join_chapters.py`.
- **A trailer** (39-55 s) and **a Short** (47-59 s, 9:16), cut from a film's own shots.

Two routes, and the user picks one each time:
- **Blender:** real 3D. Stand-ins first, so the cut is approved cheaply, then real models under the same names.
- **AI video:** one prompt a shot, which the user runs; their clips are assembled here with the same graphics,
  sound and checks.

Names used below:
- `$YH` is this skill's folder (shown when it loads).
- `$CINE` is `~/.claude/skills/cinematic-3d-animation`: its scripts do the cameras, the checks, the review and
  the render. **On the Blender route, load that skill too** (Skill tool): its rules (audio first, the main
  character asked every time, the best free asset first, real weight and physics, the glitch hunt, approval in
  Blender, one render at a time, no glitchy frame, premium sound, the BGM prompt, only the final version) apply
  to every Blender film. This skill adds the style on top and names the steps where those rules come in.
- `$PY` is what `bash $YH/scripts/pyenv.sh` prints: a Python with numpy and Pillow (the system python3 has
  neither). Here it is the skill's own `~/.venvs/yarnhub` (numpy, Pillow and scipy, made with the user's OK on
  7 December 2026). It only looks; it never installs. Run the tools with `-I`, as written below.
- `$BLENDER` is Blender's own binary, `/Applications/Blender.app/Contents/MacOS/Blender` (5.2 here). It is not on
  the PATH: `blender` alone finds nothing.
- `PROJECT` is the film's folder: `~/<Name>Film`, unless the user names another place. From step 1 on, commands
  run inside it.
- A shell here keeps no variables from one command to the next. Begin each command with the names it uses:
  `YH=~/.claude/skills/yarnhub; CINE=~/.claude/skills/cinematic-3d-animation; PY=$(bash $YH/scripts/pyenv.sh); BLENDER=/Applications/Blender.app/Contents/MacOS/Blender`

## The bar

What the user expects, and why:
- **Asked first, all at once:** the story, the kind, the route, the main character (with a still of the previous
  one: "always ask"), and the audio. Nothing is planned before the voice is settled: the cuts follow it.
- **The reference's look, held to numbers.** The films are darker than they feel, with real blacks and one hue
  family. `look_check.py` and `style_check.py` hold a film to the measured bands; then judge it by eye against
  `references/style.md`. A film inside every band can still be dull.
- **History they can defend.** These films are watched by people who know the subject: one wrong road wheel,
  date or unit number is what they will write about. Every claim has a source in `plan/sources.md`; where
  sources differ, the script holds either way; what is dramatised is said to be.
- **Real weight.** Forty tonnes at 10-40 km/h, a turret that takes its real time to turn, a round at its real
  speed, a camera as heavy as the machine. No whip pans, crash zooms or spins: they are not in this style.
- **Non-graphic:** burning machines and crews bailing out, never wounds.
- **Sound:** their voice-over; the BGM prompt every time ("always give me the prompt to make the bgm"); only
  premium, licensed effects, each on the cue sheet with its source and licence; nothing synthesised in code.
- **Downloads only on their OK:** models, sounds, fonts, Python packages. Propose each with its source, size and
  licence, and wait.
- **Blender route:** the whole animation approved in Blender before any long render; one video render at a time,
  through the queue; not one glitchy frame delivered (check, fix, render again, check again).
- **AI route:** they start every generation. Write the prompts; assemble what they bring.
- **Their brand, never the channel's.** The style is a way of telling and filming. Nothing of the channel's goes
  into a film: no characters, footage, thumbnails, logo, end screen or name, in the picture, the title or the
  description.
- **Honest numbers.** Whatever is not measured is marked ESTIMATE in the references and is a place to start. Say
  in the report what was not checked.
- **Only the final version:** one full-quality file, with the report, the BGM prompt, the cue sheet, the credits
  and the YouTube text.

## Workflow

`new_project.py` writes `STEPS.md` into the project with these same step numbers and the project's own commands:
tick them off there.

### 0. Ask first, in one message

Look at what came with the request (an engagement, a script, a voice-over, music, a reference), then ask
everything still open together, with AskUserQuestion where it fits:
- **The story,** if none was named. Offer three or four engagements that fit the format: two named adversaries,
  a place that can be built, a deciding moment that lasts seconds, and sources good enough to defend every
  sentence (`references/story.md`, section 1).
- **The kind:** a sequence, a full film, a trailer or a Short. A full film is weeks of work and many hours of
  rendering: say so, and offer its opening sequence first.
- **The route:** Blender (real 3D: days of building for a minute of film, exact and repeatable) or AI video
  (prompts they run: faster, weaker on period accuracy and on the gun beat; `references/ai-route.md`, section 1).
- **The main character.** Show a still of the previous one first, as `$CINE` step 0 says (SendUserFile). The
  choices: the story's real protagonist, his face matched to archive photographs, with his opponent given the
  same care (the style's own way); no close faces, the machines are the subject and the crews are seen in
  headgear, from behind and through optics; or their previous main character cast in the story.
- **The audio:** the voice-over (now, later, or the script first?); the crews' spoken lines (recorded by them, in
  the characters' own languages, or none); their music or only the BGM prompt; the effects (their licensed
  library, downloads they OK, or none yet).
- **The size:** 1920x1080 by default; `--uhd` is what the channel publishes and takes four times the render.

Then see what the Mac is doing: `python3 $CINE/scripts/render_queue.py --status` (it only reads: what renders,
what waits) and `pmset -g batt`. While a film renders, everything here still works, but heavy steps take their
quiet form (`--cpu`, `--no-renders`, `nice`).

**When nobody can be asked** (a run with no user present, or a brief that says not to ask): take what the brief
says, and for the rest the style's own choice: a sequence, the Blender route, the story's real protagonist,
stand-ins, nothing downloaded. Write each choice at the top of the report. Stop before whatever needs their yes
(a download, the final render) and say what is waiting.

### 1. The project, the script, the sources

```bash
python3 $YH/scripts/new_project.py ~/<Name>Film --name <slug> --title "When ..." [--kind sequence|film|trailer|short] \
    [--theatre land|island|carrier|sea|sea-night|air|air-night|night] [--route ai] [--uhd]
cd ~/<Name>Film
```
The theatre picks the pace (tanks, jets or ships) and the look preset. Then, when there is no voice-over yet:
- **The script** in `plan/script.txt`: `references/story.md`. Cold open inside the first second, both sides named,
  present tense, every sentence something the camera can show, 150-170 words a minute of film, room left for
  spoken lines and for action on sound alone.
- **The sources** in `plan/sources.md`: every claim as the script says it, its source, a confidence; two
  independent sources for anything the film hangs on; what is dramatised, listed.
  `assets/example/sources.md` is a filled one.
- **Five titles:** "When [force] [strong verb] [force]", about six words.
- Show the script with its sources and the disputed points, and wait for their OK. They record the voice-over.

When the voice-over came with the request, check its facts the same way and tell them what you found. Do not
quietly correct a recording.

### 2. The voice-over

```bash
$PY -I $YH/scripts/transcribe.py <their voice file> plan/words.json --script plan/script.txt [--cpu]
```
Word times, and `audio/voice.wav`. Always pass the script: speech recognition mishears names, ranks and places,
and the plan's keys would not find them. Read the printed list and tell them every KEPT and EXTRA (they may be
slips to record again; a number heard as "6" where the script says "six" is the same word and is not listed).
`--cpu` while a film renders. The first word belongs inside the first second: trim the
head if not.

### 3. The plan, and the BGM prompt

```bash
python3 -I $YH/scripts/plan_shots.py . --draft        # plan/shot_list.json: cut points in the pace's mix, the rest TODO
python3 -I $YH/scripts/plan_shots.py .                # until it prints no FIX and no TODO
```
Between the two comes the director's pass: read `references/shots.md`, then fill every shot's type, move,
subject, `what` and `feel`, the gun beats (`events`), the spoken lines and the cards. In short: open on the
action; both sides get a face and a name card; state the geography once from above, then stay low; the gun beat
runs in order (hand on the control, muzzle, round in flight, strike, the wide that shows the result); a long take
every 46 s or so for the geography; every shot shows what the line names when it is named.
`assets/example/shot_list.json` is a finished plan.

The run prints the rhythm table against the film's pace: IN, OUT, or `--` for information. OUT is a question,
not an order; say in the report why one stands. A `ROOM` line names a spoken line that sits over the narrator,
with the pause it needs and the word it would follow: move the line, or tell the user which pauses to leave in
the recording (a test reading rarely has them).

**The BGM prompt now,** while the cut times are fresh:
```bash
python3 $CINE/scripts/bgm_beats.py --plan plan/beat_plan.json --voice audio/voice.wav --md audio/beats.md
```
then `audio/BGM_PROMPT.md` from `$YH/assets/bgm_prompt_war.md`, its three Suno boxes pasted in the message
(`references/sound.md`, section 5).

Don't stop for approval of the plan unless it changes the story, the length or the look. The approval they want
is on the film.

### 4-6. Blender route: assets, the scene, the build

Read `references/blender-route.md` first.
- **4. Assets.** List what the plan needs and follow `$CINE` step 3b: search the free libraries, look before
  shortlisting, their OK before any download, each scored, `assets/CREDITS.md` kept. The style asks for museum
  accuracy for the type and the date, heavy weathering, working tracks and recoil, and an interior where the film
  goes inside.
- **5. The scene,** `scripts/<name>_scene.py` from `$YH/assets/example/example_scene.py`: the animated world with
  no cameras. **Stand-ins first,** with the real machines' sizes, speeds and turret rates, so the cut, the
  cameras, the cards and the sound are settled on boxes; then each stand-in's meshes are replaced by the real
  model under the same `SUBJ_` and `PT_` names, and nothing else changes. Crews are filmed on interior sets
  named `<vehicle>_in`. Ships are `vehicle` stand-ins on `B.sea()` with their draught, mass and guns; aircraft
  are `aircraft` stand-ins on a `fly` path (`references/blender-route.md`, section 3).
  ```bash
  nice -n 19 $BLENDER -b --factory-startup --python-exit-code 1 -P scripts/<name>_scene.py -- .
  ```
- **6. The build:** the gun beats keyed, one camera a shot, a marker on every cut, the look, the tracks for the
  graphics. Nothing renders.
  ```bash
  nice -n 19 $BLENDER -b scenes/scene.blend --factory-startup --python-exit-code 1 -P $YH/scripts/build.py -- . --save scenes/film.blend
  ```
  `BUILD NOT CLEAN` and exit 2 means a camera sits behind or inside the set: move it in the plan (or
  `"through": true` where that foreground is wanted) and build again. "Lenses widened" is the build clearing a
  wall by itself; give the shot its own `lens`, `az`, `side` or `dist` to choose differently. camrig's warning
  about 1920x1080 does not apply. A film whose set faces another way needs `"look_overrides"` in `film.json`
  (the sun's bearing and height, then the exposure). The build ends with a table of how fast each picture
  drifts and with notes on rounds still in the air across several shots: an OUT row or a note is a question to
  settle in the plan (`references/blender-route.md`, section 9).

Show the blocking in Blender once it builds clean (step 10's command): it is the cheapest moment to change the
cut. That look is not the approval for the render.

### 4-6. AI route: look frames, prompts, clips

Read `references/ai-route.md` first.
- **4. Look frames:** one reference still a vehicle, a named person, a place and an interior, their prompts
  written here, generated and picked by the user, saved in `ai/refs/`.
- **5. `ai/PROMPTS.md`:** one prompt a shot from `plan/shots.json` (the move, the subject as in its reference
  frame, what happens and when, the place, the style line), then
  `python3 -I $YH/scripts/assemble_clips.py . --draft-plan`.
- **6. The clips,** generated by the user into `ai/clips/<shot>.mp4`. Look at every clip before it is used: one
  clip is one shot, and a cut, a morph or melting text inside it means a new take.

The film runs at the clips' 24 frames a second. Labels and captions are placed by hand (`"x"`, `"y"`), and the
mask of a view through a sight is laid by the overlay, never generated.

### 7. Graphics

```bash
$PY -I $YH/scripts/overlay.py . --check
$PY -I $YH/scripts/overlay.py . --preview         # out/overlay_sheet.jpg: look at it, then send it
```
`references/graphics.md`: the date slug, name cards, spec cards, floating captions, labels, optics, photo cards.
A photograph needs its credit and the user's clearance. Every weight of the typeface the kit uses is installed
here (Montserrat Light since 7 December 2026); on a Mac without one, the tool names it and the nearest weight
stands in: ask before downloading it.

### 8. Sound

`references/sound.md`. In short:
```bash
$PY -I $YH/scripts/sfx_stem.py . --draft                          # audio/sfx_cues.json, every file still TODO
python3 $CINE/scripts/sfx_check.py files audio/sfx_licensed
$PY -I $YH/scripts/sfx_stem.py .                                  # the stem, and out/sound_cues.md
$PY -I $YH/scripts/mix.py . --music audio/<bed>.wav[@start]        # until it prints no FIX
```
- Recorded spoken lines go in `audio/lines/<id>.wav`. Lines are dramatisation: orders, range calls, warnings,
  never a quotation nobody recorded.
- Each cue gets a licensed recording, its source and its licence; an effect earns its place with something on
  screen. Something always sounds: one bed for the air of the place runs under everything.
- The mix holds the music about 14 dB under the narrator while he speaks and lets it swell in his pauses, and
  masters to -12 LUFS at -2 dBTP. The channel masters hotter than YouTube plays; `--lufs -14` is the gentler
  master. The cinematic skill's check prints its own "-14" note: this film's target is in `film.json`.

### 9. Checks and the look

Blender route:
```bash
$PY -I $YH/scripts/run_checks.py . [--no-renders] [--shots A03,A07] [--only cameras,framing]
nice -n 19 $BLENDER -b scenes/film.blend --factory-startup --python-exit-code 1 -P $YH/scripts/look_check.py -- . [--cpu]
$PY -I $YH/scripts/sheet.py renders/stills --match "look_*.png" --labels renders/stills/look.json --out out/look_sheet.jpg
```
- The cinematic skill's checks on the exact file: keys, cameras, motion, depth, render settings, the glitch hunt,
  pop-in. Flags on effect objects are counted apart (a round at its real speed reads FAST, a flash reads POP):
  name them once as deliberate. Every other flag is looked at in Blender and fixed, or named with its reason.
- This skill's own `framing` check runs with them and renders nothing: on the first, middle and last frame of
  every shot it says what the camera holds, and asks about a subject cut by the frame's edge (CUT), gone from it
  (GONE), a target outside it (LOST), a speck with no label (SPECK), one object against the lens (WALL), and
  stand-in smoke over the view (VEIL, counted apart). It is the first look at a build, and the only one while
  no still can be made. Read `logs/check_framing.log` before sending anyone a blocking.
- `--no-renders` while a film is rendering; run the rest when the queue is free, **before** the review. `--only`
  runs some of the checks: when the user has said no glitch hunt for now, that is
  `--only keys,cameras,motion,zfight,guard,framing`.
- Look at every glitch sheet and at the look sheet yourself, against `references/style.md`, sections 3 to 5.
  Stand-ins read grey: colour is judged once the real models are in.

AI route: `python3 -I $YH/scripts/assemble_clips.py .` until it prints no FIX, then
`$PY -I $YH/scripts/finish.py . check`: a cut, a morph or a flicker inside a clip means a new take.

### 10. The review, and their yes

Blender route, from a background shell (wait for its `review view: ready` line):
```bash
$BLENDER scenes/film.blend --factory-startup -P $CINE/scripts/review_view.py -- fast audio/mix.wav
```
Tell them which window it is and the keys, what the fast view leaves out (send the look sheet and the overlay
sheet with it), the flags kept on purpose, and where the music and effects come from. Ask whether it is approved
for the final render, and wait. No full render before a clear yes; an approval covers what they saw.

AI route: the approval is on a draft with the graphics and the mix:
`$PY -I $YH/scripts/overlay.py .` then `$PY -I $YH/scripts/finish.py . encode --draft`.

### 11. The render (Blender route)

One video render at a time, through the queue, detached, on mains power:
```bash
nohup python3 $CINE/scripts/render_queue.py --name <slug> -- caffeinate -is $BLENDER -b scenes/film.blend --factory-startup -P $CINE/scripts/render_guard.py -s 1 -e <frames> -a > logs/render.log 2>&1 < /dev/null & disown
$PY -I $YH/scripts/finish.py . check
```
Tell them if it waits behind another film. Frames are never overwritten: for each real fault find the cause, fix
it in the scene, move the touched frames aside, render them again, check again. Flags that fall on a shot fired
or a hit are the event itself and are counted apart.

### 12. Finish

```bash
$PY -I $YH/scripts/overlay.py .                                   # the graphics, every frame
$PY -I $YH/scripts/finish.py . encode                             # H.264 CRF 14, AAC 320 kbit/s; then it verifies the file
python3 -I $YH/scripts/style_check.py out/<name>.mp4 --project . --json out/checks/style.json
```
The style check measures the finished film the way the reference films were measured. Each OUT is a question:
fix it, or say in the report why it stands. A film from chapters:
`python3 -I $YH/scripts/join_chapters.py out/<film>.mp4 <chapter project> <chapter project> ...`, then the style
check on it with `--kind film`.

### 13. Deliver

- **The film:** one full-quality file, sent with SendUserFile and its full path. Never a smaller copy.
- **The report** `out/SHOT_REPORT.md` from `$YH/assets/report_template.md`: what changed in each round, the cut
  against the reference, the checks' numbers before and after the render, the flags kept and why, the sound, the
  facts and what is dramatised, what is still an estimate, how to change a shot, the shot-by-shot table.
- **The BGM prompt** again (Suno boxes in the message), the cue sheet `out/sound_cues.md`, `assets/CREDITS.md`,
  and `out/YOUTUBE.md` from `$YH/assets/youtube_template.md`: their own links, the sources, the note on what is
  dramatised, the credits the licences require.

## Tools

| Tool | What it does |
|---|---|
| `scripts/new_project.py` | the film's folder, `film.json` (what every tool reads) and `STEPS.md` |
| `scripts/transcribe.py` | the voice-over's word times, aligned to the script (misheard names fixed, real differences kept), `audio/voice.wav` |
| `scripts/plan_shots.py` | `--draft` lays the cut points; then the plan becomes shots, events, lines, cards and the beat plan, checked against the pace's rhythm |
| `scripts/yhstyle/blockout.py` | stand-ins for the scene script: `ground`, `sea`, blocks, `tank`, `vehicle` (ships, trucks), `aircraft`, `gun` (on any of them, twin or triple), `part` (a funnel, a mast), people, interior sets; `drive`, `fly`, `traverse`, `elevate`, `aim` |
| `scripts/build.py` | in Blender: the gun beats, one camera a shot, cut markers, the look, the graphics' tracks; `--only A03,A07` |
| `scripts/look_check.py`, `sheet.py` | one still a shot against the brightness bands; a labelled contact sheet |
| `scripts/run_checks.py` | the cinematic skill's checks, headless, with this film's subjects, effects counted apart; `--only`, `--shots` |
| `scripts/frame_probe.py` | the `framing` check: what each camera holds in its frame, from rays and the subjects' shapes, nothing rendered |
| `scripts/overlay.py` | the card kit as transparent frames; `--check`, `--preview` |
| `scripts/sfx_stem.py` | the cue list drafted from the plan; the effects stem and the cue sheet from licensed recordings |
| `scripts/mix.py` | voice, beds, effects and lines to the master; refuses silence, masking and a line over the narrator |
| `scripts/assemble_clips.py` | AI route: the user's clips cut to the plan, as the film's frames |
| `scripts/finish.py` | `check` the frames, `encode` with graphics and mix (the warm grade on `impact` shots), `verify` the file |
| `scripts/style_check.py` | any video measured against the reference: frame, cut, picture, camera, sound |
| `scripts/join_chapters.py` | delivered chapters into one film: picture copied, sound joined sample for sample, the chapter list printed |
| `scripts/measure/` | `video_stats.py` and `build_reference.py`: measure another film and rebuild the reference |
| `$CINE/scripts/` | camrig, the checks, `review_view`, `render_queue`, `render_guard`, `frame_check`, `edge_check`, `sfx_check`, `bgm_beats`, `asset_search`, `asset_check` |

## What has been tested, and what has not

Tested on this Mac, 5 to 7 December 2026, while other films were rendering (so nothing here used the GPU and no
video was rendered):
- **The worked example** (`assets/example/`, a 70 s tank duel: 21 shots, 7 gun beats, 3 lines, 12 cards) from a
  fresh project with its README's commands: the plan IN on every rhythm row; the scene; the build with every slow
  move inside the drift band; the checks that need no render, with no camera, depth or framing flag outside the
  effects; the graphics; and look stills inside the three brightness bands.
- **The style check against the reference itself:** the five films read IN on every judged row, and a trailer on
  every row judged for a trailer.
- **A sea scene** (two battleships 14 km apart at 28 knots, twin turrets, a salvo, a shell ride, a hit: 9 shots)
  and **an air scene** (two jets at 800-900 km/h on flight paths, a gun burst, cockpit shots: 9 shots), each
  planned, built and checked without renders: every camera clean, no depth flag, no slow move out of the drift
  band, no motion flag outside the effects. The framing check left one question in each, both true: a ship 14 km
  off is a speck over a shoulder, and one aircraft is cut by 3 % at the bottom of a last frame.
- **One run by an agent that had only this skill and a brief** (a 55 s action of four ships: 15 shots, 19 events,
  planned and built without renders). Every tool ended at exit 0, and it reported 39 faults and gaps, most of
  them at ship scale. What it found is why the ship recipes, the framing check, the carried drift measure, the
  `ROOM` notes, `"round": false`, `splash`, `part` and the `"cut"` in a path exist. Its project now builds on
  this engine with no flag outside the effects.
- **The sound tools, the finish, the encode and its verification, the AI route from a fresh project, and the
  chapter join,** on fixtures: a synthetic test voice, sounds and clips drawn in code. Fixtures are never a
  film's material.
- **The downloads, 7 December 2026:** Montserrat Light and the skill's own Python. `overlay.py` found every
  weight with no stand-in, and `transcribe.py --cpu` re-timed the 53 s test voice in `evals/` on the new Python
  (4.6 minutes on the CPU; without `--cpu` it is much faster, when nothing renders).

Known gaps:
- Wakes and bow waves are not made, and a ship stand-in is two boxes: the sea films need the real water and the
  real hulls before they can be judged as pictures.
- The sea and air looks were set on grey stand-ins with small CPU stills: the median is in its band, the darkest
  5 % sits a little over its band and the highlights are low. Set the exposure again on real models.
- `overlay.py --check` tests cards against each other and the safe area, not against the picture under them.
- A draft from `plan_shots.py --draft` can itself sit OUT on one length bucket: the director's pass settles it.
- `sea_dawn` and `sea_overcast` have no measured film behind them.

Not yet run, so treat the first real film as their test:
- a video render through the queue and the frame check on real rendered frames;
- the glitch hunt's render checks and the pop-in check (`run_checks.py` without `--no-renders`);
- look stills in EEVEE (the test stills were Cycles on the CPU, a little brighter and softer);
- real models in place of stand-ins, real smoke and fire in place of the grey puffs;
- any prompt of the AI route in a generator;
- a film planned as one project with `--kind film`. Build a film as chapters.

Looks, lens choices, effect sizes, card timings and the neutral gunsight reticle are ESTIMATES composed to the
reference frames: places to start, tuned by eye with the user.

## References

- `references/style.md`: the style as measured: format, picture bands, colour by theatre, what is on screen,
  camera, the cut by pace, effects, sound, what breaks the style, what the numbers cannot see. Read before the
  first plan and before judging a look sheet or a draft.
- `references/story.md`: what a film is, the script's shape and numbers, how the sentences are written, sources,
  titles, packaging, the user's brand. Read before writing or judging a script, and for the YouTube text.
- `references/shots.md`: the plan file, keys, the 16 shot types, the 12 moves, a shot's options, ships and
  aircraft, the gun beat and its events, spoken lines, the director's pass, reading the rhythm table,
  hand-written shots, trailers and Shorts. Read before the director's pass.
- `references/graphics.md`: the card kit: fields, sizes, timing, ink, photographs and credits, optics.
- `references/sound.md`: the order, the rules, the narration, lines, the music prompt, effects cues, the mix and
  its messages, the reference's numbers.
- `references/blender-route.md`: the two files, subjects and points, stand-ins (tanks, ships, aircraft, a jump in
  time), real models, people, effects, the look, weight, the build's drift table and notes, the checks and the
  framing flags, the review, the render, changing a shot.
- `references/ai-route.md`: look frames, the prompt document, a clip prompt by shot type, takes, the clip plan,
  graphics and sound on clips, the draft and the approval, limits.
- `assets/example/`: a finished plan with its script, word times, scene script, sources and a README to run it.
- `assets/`: the BGM prompt, report and YouTube templates.

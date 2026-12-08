---
name: zack-d
description: Make a vertical 3D Short in the Zack D. Films style, measured from the channel's own Shorts - a 25-45 s explainer (how it works, how to, the body, what happens if) or true or fiction story, built in Blender with a camera that never stops, motion-blur whips about every 2 s, crash-ins, x-ray fly-throughs, yellow highlight flashes and cyan arrows on a sky-blue void, Tahoma Bold 2-3 word captions, 173 wpm narration and a loud mix. Writes the script and title in the channel's formula, plans the shots from the voice-over, builds cameras, look and effects with the bundled engine, runs every check, gets the user's OK in Blender, renders, finishes, and measures the film against the reference Shorts. Use whenever the user mentions Zack D, Zack D Films or zackdfilms, asks for that style or "like Zack D", wants a 3D explainer, body, survival or "what happens if" Short, or hands over a script or voice-over for one, even if they never say Blender.
---

# Zack D: 3D Shorts in the Zack D. Films style

This skill makes a finished vertical Short that looks, moves, cuts, reads and sounds like the channel's
Shorts, and proves it with measurements. The style was reverse-engineered on 2026-11-22 from 42 of the
channel's 4,214 Shorts (research project `~/ZackDFilmsStyle`, style bible
https://claude.ai/artifact/Ho5NSNdGAXrT61JJQR4Yme). It delivers the film, not a plan.

Two families share one toolkit:
- **Explainer** (how it works, how to, the body, what happens if): one camera that flies to the detail,
  pushes in, fades casings see-through, highlights the moving part, pulls back to reveal; often on the
  sky-blue void.
- **Story** (a true event, a legend, fiction): simple daylight sets and stylised-realistic characters,
  whip transitions, dissolves and jump-cut montages for time passing.

Names used below:
- `$ZD` is this skill's folder (shown when it loads).
- `$CINE` is `~/.claude/skills/cinematic-3d-animation`. **Load that skill too** (Skill tool) before any
  Blender work: its rules (audio first, the main character asked every time, free assets first with
  downloads only on the user's OK, real weight and physics, nothing passing through anything, the glitch
  hunt, the whole animation approved in Blender before any long render, one render at a time, no glitchy
  frame delivered, premium licensed sound effects, the BGM prompt, only the final version) apply to every
  film made here. This skill adds the style and names the steps where those rules come in.
- `$ZPY` is the Python with numpy, OpenCV, SciPy and Pillow: `ZPY=$(bash $ZD/scripts/setup_env.sh)`
  (it finds `~/ZackDFilmsStyle/.venv` or creates `~/.venvs/zack-d`).
- `blender` is `/Applications/Blender.app/Contents/MacOS/Blender` (5.2).
- `PROJECT` is the film's folder, `~/<Name>Short`, made by `new_project.py`.

## The bar

What the result has to be, and why:
- **The reference's numbers, not a feel.** Camera moves, whips, captions, effects and pacing come from
  measured curves (`references/style.md`); the engine reproduces them (its tests: `references/engine.md` §8).
  Every render and the final film go through `style_check.py`, which measures them with the same tools that
  measured the channel and says IN or OUT against the reference Shorts' range.
- **The camera never stops.** One static shot in 388. Holds are 2-6 frames; leftover frames become a slow
  drift. Transitions are mostly motion (71 % whips: 11 frames speeding up, the cut at the blur peak,
  11 frames settling).
- **Readable at phone size.** One idea per shot, the subject on the vertical centre line, key action above
  72 % of the height because the caption owns 76-80 %.
- **Their style, the user's brand.** The channel puts "ZACK D FILMS" and its "D" logo on shirts, signs,
  knobs and labels. Put the user's own mark in those places, never the channel's; never copy its
  characters, thumbnails or footage.
- **Facts they can defend.** Every number and claim in the script checked, with a source note per fact in
  `PROJECT/plan/sources.md`. Medical and survival advice says what the evidence says, nothing more.
- **Asked first, approved before rendering**, as in `$CINE`: nothing is planned before the audio is
  settled (the cuts follow the voice), and no long render starts without the user's yes in Blender.

## Workflow

### 0. Ask first, in one message

Read what came with the request (a topic, a script, a voice-over, music, a reference Short), then ask
everything still open together, with AskUserQuestion where it fits:
- **Topic or script.** No topic: offer three from `references/story.md` §7 (the channel's best performers:
  the body, hidden safety mechanisms, survival how-tos, "could X?" what-ifs), checked against the channel
  first (search "zack d films <topic>" as well as its Shorts tab; it has covered a great deal).
- **Family:** explainer or story (it sets the transition mix and the look: void or set).
- **The main character** ($CINE step 0: new or a previous one, with a still of the previous ones).
- **Audio:** their voice-over or a TTS voice they choose, and their music (else the BGM prompt in step 3).
- **Length** if not implied: 25-45 s; 30 s ≈ 87 words.
- **Their brand mark**: what it is, and where it goes when the film has no character or prop to wear it (a body
  explainer: the object's packaging in the hook, a person's shirt in the reveal); the channel shows its own on
  nearly every Short.

### 1. Script and title (when the user has no script)

Write it with `references/story.md`: one of the four hook shapes as the first sentence, one visible step
per sentence, 69-124 words, the payoff as the last line, no intro or call to action. Write the title in the
channel's shape (Title Case, ~7 words, one closing emoji; "(fiction)" when it is). Put `script.txt`,
`title.txt` and `plan/sources.md` in the project. Look every fact up (WebSearch or the built-in browser) and cite
what you read; never cite from memory, and if you cannot look something up, mark it unverified in sources.md and
tell the user. Show the script and title and wait for the user's OK:
they record the voice-over from it.

### 2. Project and voice-over

```
python3 $ZD/scripts/new_project.py "<Name>" --family explainer|story     # prints PROJECT; writes STEPS.md
$ZPY -I $ZD/scripts/transcribe.py VO_FILE PROJECT/plan/words.json --script PROJECT/script.txt
```
transcribe.py is offline (whisper.cpp large-v3-turbo with DTW). Each word's onset comes from the DTW word ends
and the audio's pauses (whisper's own token times ran 0.2-0.58 s early after pauses, which would put captions
and cuts ahead of the voice); it needs $ZPY. Add `--script-wins` when the voice is TTS made from that exact
script (whisper hears words a TTS never said). It prints the pace: the style runs 153-185 words a minute
(median 173). Outside that, tell the user before planning; if they asked for the plan in one go, plan from this
recording and put the pace question first in your report. Check its FIXED/KEPT/EXTRA lines
(`plan/word_fixes.json`) and tell the user about every KEPT and EXTRA: it may be a slip to re-record. If a film is rendering on this Mac (`python3 $CINE/scripts/render_queue.py
--status`), add `--cpu`: whisper then stays off the GPU the render needs (about 3.5x real time instead of
seconds).

### 3. Plan: every shot from the voice

```
python3 $ZD/scripts/plan_shots.py PROJECT/plan/words.json PROJECT --family explainer|story
```
It writes `plan/captions.json` (1-4 word phrases, sentence case, ~2 frames ahead of the voice, none wider than
820 px: a phrase with long words is split where it reads best),
`plan/plan.json` (cuts on sentence and clause starts at the 2026 median of 2.0 s, transitions from the
family's measured mix, a measured move per shot, the hook a crash-in of at least 30 frames; every move fits its
shot as build.py counts frames, so a short shot whipped in and out may be cut a frame early) and
`plan/SHOTS.md`. Then the
director pass, shot by shot, in `plan.json`:
- **target** (the object the line names; an object name, read where it is at the shot's first frame, or
  [x, y, z]), **lens / az / el** from `references/style.md` §4 (16-24 mm for characters and top-down, 35-50 mm
  for hands and macro), **dist = W × lens / 20.25** for a picture W metres wide at the target, and **fstop**
  scaled to the subject (fstop × W ≈ 1-3: f/2.8 at a 1 m frame, f/60-90 on a 3 cm magnet), both in §4;
- **beats** from what the line does (`references/story.md` §5) using the models in `references/frames.md`:
  crash-in on the hook, a push to land on each part as it is named, the x-ray push-through for insides,
  pulses and arrows for mechanisms, a pull-out for consequences and the ending, jump cuts or a dissolve for
  time passing;
- **fx** (pulse, xray, glow, arrow) on the frame the word lands. An x-ray holds until another x-ray on that
  object puts the casing back (on a cut); arrows are sized by their length and gone after their shot;
  `"grade": "danger"` turns the key light red for pain and damage beats (`references/engine.md` §6);
- whips between framings of one scene or idea (`whip_dir` / `whip_amount` set their direction and size); hard
  cuts into a crash-in; jump cuts with `"continue": true` so the move carries on while the content jumps;
  never two static framings in a row.
You may move a cut or regroup caption phrases when a split reads badly ("blood | supply"), keeping the rules:
1-4 words, never ending on a/the/of/to-type words, sentence case, no punctuation, on screen 2 frames before the
word, cuts on phrase starts, at most 820 px wide (`timing.caption_width_px`; the channel's widest is 813 and the
Shorts buttons start near x 960). A director pass that groups captions itself ends with
`groups = timing.fit_widths(groups, words)` (`references/engine.md` §7). Re-run with `--seed N` for another draw
of transitions and moves before
hand-editing. Then write the BGM
prompt now that the cut times are known: `python3 $ZD/scripts/bgm_shots.py PROJECT` turns the plan into the
shot list `$CINE`'s `bgm_beats.py` reads, then `$CINE` step 4b and its `assets/bgm_prompt_template.md` (the
channel keeps a steady bed under dense sound design; zack-d masters to −12 LUFS, not the template's −14).
Show the user the shot list before building: each shot's start, length, transition, picture and line
(`SHOTS.md` has the timing columns).

### 4. Assets and scene

Follow `$CINE` step 3b (free libraries first, scored, downloads only on the user's OK) and its character
and physics rules. Model the scene in `PROJECT/scenes/scene.blend` (builds never go into it):
- before the real assets are approved, stand-ins at real scale in metres: one object per part a line names,
  named as the plan names it, simple primitives with the right size and colour, enough body around them that
  every line has something to frame;
- explainers: the subject and its internals (the parts the x-ray reveals) on the void; split casings into
  their own objects so `xray` can fade them; give parts that pulse or glow their own materials;
- stories: a simple daylight set, few props, stylised-realistic characters with big expressions;
- the user's brand mark on a shirt, a sign or a label in most Shorts (the channel does it in nearly all).

### 5. Build cameras, look and effects

```
nice -n 19 blender -b --factory-startup PROJECT/scenes/scene.blend -P $ZD/scripts/build.py -- \
    PROJECT/plan/plan.json --save PROJECT/scenes/film.blend
```
Every build reads scene.blend and writes film.blend, so a rebuild after a plan change starts clean: the engine
makes new cameras, lights, markers and arrows each time, and build.py refuses a file that already holds a build
or a `--save` over its input. It refuses a plan with TODO left in it, and a shot whose beats need more frames
than the shot has (its frames − 1, less up to 11 per whip in and out); after the build it checks that every
camera's marker sits on its plan start. It keys every camera per frame on the measured curves, binds the
cameras to timeline markers, applies the render settings (EEVEE, Standard view, motion blur 0.5 START),
the void and calibrated studio lights, and adds the effects. It shortens any push, pull or orbit whip whose path
would run into something the render shows, or end just short of it (a `WHIP` line: the default x3.63 push once flew
the camera into a 777's nose, and once ended millimetres short of a pod, where the lens's clip start cut into it),
keeps each pulse inside its shot (a `PULSE` line when it moves one), gives every void floor light of its
own (a `FLOOR` line: only suns and the world light it, so it shows the void's colour everywhere but in shadow, with no
band under an eye-level horizon; `look.floor_shadow` sets how dark the key's shadow is), keys the floor to follow a
recoloured key that still reaches it, and writes `plan/frame_plan.json`, the cut list frame_check needs (step 7). Last it
runs the cue check: every arrow, pulse and glow projected through its shot's camera and ray-cast for what hides
it; each one that never shows, leaves the picture or is hidden prints as a `CUE` line (an arrow beside the camera,
a flash inside a closed hull, an arrow under the waves). Read the `WHIP` and `CUE` lines and fix those in the plan
or the scene before the review (a whip with little room left reads better as a pan whip), or say why one stays.
Engine API, plan schema and traps: `references/engine.md`. If you change anything in `$ZD/scripts/zdstyle`, run the tests in
`references/engine.md` §8 and keep them at ALL PASS.

### 6. Check, then show the whole animation in Blender

Run `$CINE` step 5 on the scene (glitch hunt, cameras, keys, motion, physics, contact and overlaps) and fix
what it finds. Run the camera clearance check on the built film too: a camera inside or touching something on any
whip frame, every 4th frame or where a cut frame's shutter closes (`blender -b PROJECT/scenes/film.blend --factory-startup -P $ZD/scripts/cam_clearance.py
-- --json PROJECT/checks/clearance.json`; it counts back faces over all objects, so a shell split into two meshes
still reads as inside; an `f612+0.5` line is a cut frame whose blur carries the camera on past its last key
into something). Next to it, run the whip void scan (`blender -b PROJECT/scenes/film.blend --factory-startup -P
$ZD/scripts/whip_void_scan.py -- --json PROJECT/checks/whip_void.json`): a whip that swings past a set's edge (under a
cross-section slab, beside a map tile, off a terrain patch) shows the empty world for a few frames, and neither the
whip-room check nor the clearance check sees it (the Europe–Africa tunnel film: 12 whips, 308 frames re-rendered). It
measures each whip against its own shot's steady frames and works on a multi-scene file too. Each `VOID` line names
the cut (the shot whipped into); fix them with `whip_void_fix.py` (the command the scan prints, run on
scenes/scene.blend): it tries the same whip smaller, then the other directions, then a push, and `--write` puts its
choices in a plan to rebuild from; then scan again. A designed backdrop (a model on the void, a lab on a dark void)
shows void in its steady frames too: the scan prints `BACKDROP?` there, and those flags are judged by eye in the
review (`references/engine.md` §10). After any hand change to cameras, staging or effects, run the cue check again on the built
film (`blender -b PROJECT/scenes/film.blend --factory-startup -P $ZD/scripts/cue_check.py -- PROJECT/plan/plan.json`)
and `$ZD/scripts/frame_plan.py -- PROJECT/plan/frame_plan.json` if markers moved.
Where the two skills differ, this one wins on the style: motion blur 0.5 (measured from the
channel's whip blur, not `$CINE`'s ~0.3) and 11-frame whips (check_cameras.py skips the first 7 / last 5
frames of a whip camera, so speed flags on the rest of a whip are expected). Look at framing with small Cycles CPU stills of a few frames per shot (stills are not video
renders and leave the GPU to any film rendering); in Cycles the void floor is a plain diffuse scaled to land on the
void colour (the shadow-only floor needs EEVEE), fine for framing. Then `$CINE` step 6: open the review copy in Blender for
the user and render only on their yes.

### 7. Render

`$CINE` step 7: through `render_queue.py` (one video render at a time on this Mac, whoever started the
other), as a launchd job when it may wait, with the watchdog; frame check; re-render every glitchy frame.
- **The frame check needs the cut list**, or it makes no pop checks at all:
  `python3 $CINE/scripts/frame_check.py PROJECT/renders/frames --plan PROJECT/plan/frame_plan.json --fps 30 --out
  PROJECT/checks/frame_check.json --sheet PROJECT/checks/frame_sheet.jpg --flags PROJECT/checks/frame_flags.jpg`
  (build.py writes frame_plan.json; `--fps 30` because its times are frames / 30).
- **X-ray fades**: a casing faded from alpha 1 flashes its own trim or neighbouring parts for its first frames when
  it is more than one object (EEVEE draws separate blended objects in object order). Mix every fade from its two
  held states, through the queue, after the film render (or before it, when the render skips frames on disk):
  `python3 $CINE/scripts/render_queue.py --name xray -- $ZPY -I $ZD/scripts/xray_mix.py run
  PROJECT/scenes/film.blend PROJECT/renders/xray --dest PROJECT/renders/frames [--setup <the film render's setup
  scripts>]` (one fresh Blender per fade and pass; the replaced frames go to renders/frames_replaced_xray). Then the
  frame check.

### 8. Finish, measure, deliver

```
$ZPY -I $ZD/scripts/finish.py --video PROJECT/renders/film.mp4 --captions PROJECT/plan/captions.json \
    --vo PROJECT/audio/voice.wav --music PROJECT/audio/bgm.wav --sfx PROJECT/audio/sfx.json --out PROJECT/out/<Name>.mp4
$ZPY -I $ZD/scripts/style_check.py PROJECT/out/<Name>.mp4 --captions PROJECT/plan/captions.json \
    --words PROJECT/plan/words.json --keep PROJECT/checks/style --json PROJECT/checks/style.json
```
finish.py burns in the captions (Tahoma Bold 75 px, white, 1 px outline, hard shadow 3 px down-right,
baseline y 1527), mixes in stereo to the picture's full length, masters to −12 LUFS with true peak ≤ −2 dBTP
in the delivered file (the channel ships overs; we don't; a peaky voice goes through a true-peak limiter), and
encodes x264 CRF 17. It stops before encoding on a caption wider than 820 px (each one listed, exit 2): split it
in the director pass, or pass `--wide-captions-ok` for a word too long to split or a deliberate choice and name it
in the report. It measures the file it made: on `finish: OFF TARGET` (frames lost, mono, loudness or peak
off; exit 2) fix that before delivering. style_check.py prints IN/OUT per metric (`references/measure.md` §2
says what each OUT means). Fix OUTs that cluster (pacing, look, captions, audio) and re-check. Deliver
`$CINE` step 8: the one final file, plus a short report with the style-check table, the title, a
description, the sources and the BGM prompt.

## Tools ($ZD/scripts)

| Script | Runs in | Does |
|---|---|---|
| `new_project.py NAME --family F` | python3 | project folders, film.json, STEPS.md with this project's commands |
| `transcribe.py VO OUT --script S` | $ZPY + whisper-cli | word timings (onsets from DTW + pauses), misheard words fixed from the script, pace |
| `plan_shots.py WORDS PROJECT --family F` | python3 | captions.json, plan.json (TODO for the director pass), SHOTS.md, pacing vs style |
| `bgm_shots.py PROJECT` | python3 | the plan as the shot list `$CINE`'s bgm_beats.py reads (BGM prompt timing) |
| `build.py -- plan.json --save X` | Blender | cameras, markers, look, effects from the plan; the cue check |
| `cue_check.py -- plan.json [--json X]` | Blender | the cue check again on a built film (after hand changes) |
| `cam_clearance.py -- [--json X]` | Blender | cameras inside or touching something, on whip frames, every 4th frame and where each cut frame's shutter closes |
| `whip_void_scan.py -- [--json X]` | Blender | whips that swing past a set's edge into the empty world, each against its shot's steady frames; single- or multi-scene films |
| `whip_void_fix.py -- plan.json --scan X [--write P]` | Blender | for each flagged cut, the first whip that keeps the set in the picture: the same smaller, other directions, a push |
| `frame_plan.py -- OUT.json` | Blender | the built cuts for frame_check (build.py writes plan/frame_plan.json itself) |
| `xray_mix.py list / render / blend / run` | Blender / $ZPY | x-ray fades without the first-frame flash: each fade's held states rendered and mixed |
| `finish.py` | $ZPY | captions (stops on one wider than 820 px), stereo mix to the picture's length, mastering to −12 LUFS, encode, its own measurement; `--caption-png` for one caption |
| `style_check.py VIDEO` | $ZPY | the film measured and judged against the reference Shorts |
| `measure/*.py` | $ZPY | the measuring tools (analyze_video, shots, curves, captions, audio, strip, after_move; caption_font_table writes zdstyle/capfont.py) |
| `zdstyle/` | both | config (every measured number), easing, timing (with caption widths from capfont), camera, look, fx, cues, clearance, voids, templates |
| `tests/` | see engine.md §8 | easing vs measured moves, engine cameras and effects in Blender, the cue check, whip room, x-ray and floor renders, the x-ray mix, captions vs reference, caption widths, whips past a set's edge |
| `setup_env.sh` | bash | prints $ZPY, creating the venv if needed |

## References

- `references/style.md`: the measured style: identity, principles, camera language, easing presets,
  scene construction, colour, transitions, timing, per-family mix.
- `references/story.md`: scripts, hooks, endings, the picture under each kind of line, titles, topics.
- `references/frames.md`: six reference scenes frame by frame, and how each maps to the engine.
- `references/engine.md`: the engine's API, plan schema, finish.py, tests and traps.
- `references/measure.md`: the measuring tools, reading style_check, measuring a new reference Short.

Numbers marked ESTIMATE in style.md (lenses, shutter, light rig, view transform) were judged from frames,
not measured: when the user's film reads OUT on look or blur, those are the first suspects.

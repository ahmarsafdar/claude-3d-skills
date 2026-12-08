# The AI-video route

The film's pictures come from clips the user generates (Seedance, Kling, Veo), one clip a shot, cut to the
voice-over. The script, the plan, the graphics, the sound, the finish and the style check are the same as on the
Blender route; only the pictures are made differently. Read this before writing `ai/PROMPTS.md`.

Contents: 1 what this route is · 2 the order · 3 look frames · 4 the prompt document · 5 a clip prompt ·
6 by shot type · 7 takes · 8 the clip plan and the frames · 9 graphics on clips · 10 sound on clips ·
11 checks, the draft, the approval · 12 limits

## 1. What this route is

- **The user starts every generation.** Write the prompts and the reference-frame prompts; never generate, queue
  or submit for them. They run them on Higgsfield or Flow and drop the clips in `ai/clips/`.
- It is faster than building a world in Blender and good at places, weather, smoke and crowds. It is weak at the
  things this style's audience checks: the exact variant of a vehicle, tactical numbers, the same face across
  twenty clips, hands on controls, a gun beat that lands on a frame. Say so when the user chooses the route.
- **No prompt in this file has been run through a generator.** They are composed from the style's measured and
  observed traits (`references/style.md`). Treat the first three clips as tests and tune the wording with the
  user before writing the rest.
- The film runs at the clips' 24 frames a second (`new_project.py --route ai` sets it and `plan_shots.py` keeps
  it), so no frame is repeated or blended. If the generator delivers another rate, set `film.json` `"fps"` to it
  before planning.

## 2. The order

1. Steps 0 to 3 as always: the questions, the script and its sources, the voice-over through `transcribe.py`, the
   plan through `plan_shots.py`, the BGM prompt.
2. The look frames, approved by the user (section 3).
3. `ai/PROMPTS.md` (sections 4 to 6) and `python3 -I $YH/scripts/assemble_clips.py . --draft-plan`.
4. The user generates; each clip is looked at before it is used (section 7).
5. `python3 -I $YH/scripts/assemble_clips.py .` until it prints no FIX (section 8).
6. Labels and captions placed on the clips (section 9), the sound (section 10).
7. `finish.py . check`, a draft with graphics and mix for the user's approval, then the encode and the style
   check (section 11).

## 3. Look frames

Clips drift: a tank gains a road wheel, a face changes between shots. The cure is a small set of reference
stills, made once, approved, saved in `ai/refs/`, and attached to every clip in the same order so `@Image1` ...
always means the same thing. Write their prompts first, in `ai/PROMPTS.md`; the user generates two or three
options of each and picks.

| Frame | Prompt pattern |
|---|---|
| each vehicle | `Vehicle reference sheet, three-quarter front, side and rear, plain light grey background, even studio light: [the exact type and variant, the month and year, the unit's markings in words, the weathering]. No text, no logos.` |
| each named person | `Character sheet, front and three-quarter, plain background: [age, build, the uniform and headgear of the unit and date, grime, stubble]. Realistic digital human, neutral expression. No text.` |
| each place | `Wide establishing view of [the place, the date, the season, the light of the film's theatre], haze between foreground and distance, no people in close-up. No text.` |
| each interior | `Inside the turret of [vehicle]: breech, gunsight, traverse handwheel, seats, near-black with a teal cast, one narrow slit of daylight, one small warm lamp. No text.` |

- **Spell out the period.** "A Panther Ausf. A of March 1945 in three-tone camouflage, no side skirts" beats "a
  German tank": the generator's default is a blend of every variant.
- **Faces.** Describe the person. Use a real person's photograph as a reference image only when the user has
  cleared it (`plan/sources.md`), and say that a generated likeness of a real person is a likeness, not him.
  The name card can still carry the cleared archive photograph.
- Keep the set small: every vehicle, every named person, each place, each interior. List them at the top of
  `ai/PROMPTS.md` with their numbers.

## 4. The prompt document

`ai/PROMPTS.md` is what the user works from. Its shape:

```markdown
# <Title>: clips (16:9, 24 fps)

Settings: <generator and mode>, 16:9, 1080p, audio off, reference frames attached in this order: ...
## Reference frames      R1 ... with each one's prompt
## Clips
| # | Shot | Film time | Shot length | Generate | Type / move | The line said over it |
## A01  (0.00-4.21 s, generate 6 s)   refs: @Image1, @Image4
<the prompt, in a code block>
Must be true: <what the plan needs: the gun fires 1.0 s in; the tank is still rolling at the end>
If it fails: <the simpler version>
```

- One block a shot of `plan/shots.json`, in film order, with the shot's `what` and `feel` behind the wording.
- **Generate** is whole seconds: the shot's length plus at least a second of spare, and no less than the
  generator's minimum. A 1.2 s insert is cut from a 4 s clip; the clip plan's `"in"` picks the best stretch.
- Two shots of the same set-up (the gunner's eyes, seen twice) can be cut from one clip: give both clip-plan
  entries the same `"file"` and different `"in"`.
- A shot over 8 s is one continuous clip. Keep its move simple (a slow aerial drift): long takes drift most.
- The settings on Higgsfield and Flow that the user works with are recorded in the history skill
  (`~/.claude/skills/history/references/ai-route.md`, sections 1 and 6). Generators change: confirm the mode,
  the longest take and the reference-image limit with the user before writing lengths into the table.

## 5. A clip prompt

In this order:

1. **The move and the lens, with times inside the clip.** "One continuous shot, no cuts. Locked-off camera, long
   lens." or "The camera creeps forward slowly for the whole shot." Moves in this style are slow: creep, drift,
   arc, rise, or travelling with the vehicle. Never a whip, a crash zoom or a spin.
2. **The subject, as in its reference frame,** with the period details repeated in words: `the Pershing as in
   @Image1: long 90 mm gun with a muzzle brake, olive drab, mud to the fenders`.
3. **What happens, with its time:** "At 1.0 s the gun fires: a white-orange flash for a blink, the barrel
   recoils, the hull rocks back, dust jumps from the road." The time is the event's time less the shot's start.
4. **The place and the light** of the film's theatre (`references/style.md`, section 4).
5. **The style line,** word for word, last:

```
Style: cinematic real-time 3D animation, a high-end game-engine war documentary. Historically accurate, heavily weathered vehicles, realistic digital humans with restrained acting, low-key contrasty light with real blacks, haze between foreground and distance, muted colour in [the theatre's hue family], shallow depth of field on close-ups, motion blur on moving ground, a slow heavy camera. 16:9. No text, no subtitles, no captions, no logos, no watermark, no map graphics, no crosshair, no blood.
```

| Theatre | The hue family, in words |
|---|---|
| tanks, summer | khaki, olive and warm earth |
| island | teal sea against warm sand |
| carrier, bombers | cool blue-grey sea and sky |
| jets | cool, low-saturation blue-grey |
| capital ships, arctic night | saturated cold blue moonlight, warm orange only in the gun flashes |
| night, fires at dusk | blue night with warm fire accents |

- Describe the style; never name the channel, a studio or a game in a prompt. The film is the user's own.
- Ask for no text of any kind: generated lettering melts. Dates, names, labels and captions are the overlay's.
- Non-graphic: burning machines and crews bailing out, never wounds.

## 6. By shot type

The plan's types (`references/shots.md`, section 3), as prompts. All ESTIMATE.

| Type | Ask for | Watch for |
|---|---|---|
| `hero` | low three-quarter front at track height, the camera travelling alongside at the vehicle's pace | road wheels and tracks melting; a wrong hull |
| `muzzle` | symmetrical view down the barrel, locked off; the shot fired at a stated time | the flash on the wrong frame (section 8) |
| `hatch` | medium frontal of the commander in the open hatch, long lens, soft background, a slow push | the face against its reference frame; headgear |
| `ots` | over his shoulder down the road at what he sees | the far vehicle turning into something else |
| `eyes` | extreme close-up of eyes at a rubber-cupped sight, a slit of light across them, a catchlight | eyes drifting; keep it short |
| `insert` | one hand, one control, one action, two seconds | fingers: the commonest failure. Fall back to the control alone |
| `crew` | the crew at their stations in the dark turret; a jolt at a stated time | extra crew; a turret roomier than the real one |
| `pov` | the clean long-lens view of the target with a slight hand-held float: **no vignette, no crosshair** | the mask and reticle are laid by `overlay.py` |
| `shell` | the camera flying behind a round with a glowing base, slow motion, toward the target | the hardest: if it fails, cut it and go muzzle to impact |
| `impact` | extreme close-up of armour plate, slow motion: the strike, white sparks, fragments, paint chips | ask for natural colour: `finish.py` lays the warm grade on `impact` shots |
| `top` | high oblique view of the whole fight, a slow sideways drift, **no labels, no arrows** | scale between the forces; labels come from the overlay |
| `wide` | the place and the forces in it, haze between the layers, a slow drift past foreground | a generic field in place of the specific one |
| `track`, `pass` | low alongside at the vehicle's speed; or a fixed camera it drives past | speed: a tank does 10-40 km/h |
| `connect` | one take from one adversary to the other | the riskiest move: fall back to two shots |
| `aftermath` | the smoke column, the crew bailing out, a slow rise | keep it non-graphic |

## 7. Takes

- Ask for two or three takes of each clip. Look at every clip from first frame to last before it goes in the
  plan: a second vehicle that appears, a barrel that bends, a face that morphs, text, a cut inside the clip.
- **One clip, one shot.** A cut inside a clip is a cut the plan does not know about, and the frame check will
  flag it as a pop.
- Speed is weight. A clip in which the tank surges or the turret snaps round fails this style however good it
  looks: ask for "slow, heavy, at walking pace".
- Keep the takes that were not used in `ai/clips/takes/`: a later change may want one.

## 8. The clip plan and the frames

```bash
python3 -I $YH/scripts/assemble_clips.py . --draft-plan     # ai/clip_plan.json: one clip a shot
python3 -I $YH/scripts/assemble_clips.py . [--only A07 --force]
```
```json
[{"id": "A01", "t0": 0.0, "t1": 4.21, "in": 0.0}, {"id": "A02", "t0": 4.21, "t1": 7.5, "in": 0.4, "file": "ai/clips/A02_take3.mp4"}]
```
`t0` and `t1` are the plan's cut times; `in` is where in the clip that span starts; `file` defaults to
`ai/clips/<id>.mp4`. The frames go to `renders/final/f_####.png`, where the Blender route's go, so everything
after is shared.

- **Landing a gun beat.** Find the flash in the clip (step through it) and set `in` so it falls on the event's
  frame: `in` = the flash's time in the clip, less (the event's time less the shot's `t0`). If that is negative
  the flash comes too early in the clip: ask for a later one, or move the cut.
- Frames on disk are kept. A new take of a clip is laid with `--only <shot> --force`.

| It prints | Do |
|---|---|
| `FIX: A07: no clip in ai/clips/ ...` | that clip is still to come |
| `SHORT by 0.42 s: its last frame is held` | a longer take, a smaller `in`, or an earlier cut |
| `a 30 fps clip in a 24 fps film: frames repeat or drop` | generate at the film's rate, or set `film.json` `"fps"` and plan again |
| `1280x720 is small for a 1920x1080 film` | generate at 1080p, or upscale the clip first with the user's own tool |
| `N of its M frames are on disk already and were kept` | `--force` to lay it again |
| `the plan ends on frame X and the film has Y` | the clip plan is older than the plan: draft it again or edit its times |

## 9. Graphics on clips

A Blender build knows where every point is on screen; a clip does not. So on this route a label and a caption
are placed by hand, after looking at the clip:

```json
"lines": [{"t": 33.75, "speaker": "pershing_in.commander", "native": "Driver, move out!", "en": "Driver, move out!", "x": 0.70, "y": 0.66}],
"cards": [{"kind": "label", "shot": "A09", "text": "Panther", "x": 0.61, "y": 0.72}]
```
`x` and `y` run 0-1 from the top left. For a caption they are its centre: beside the speaker, at 60-75 % of the
height. For a label they are the point it names: the leader line ends there. `overlay.py . --check` says which
cards still need them. Slugs, name cards, spec cards, photographs and optics need nothing: they do not follow
anything.

- Place them on a still of the clip, then look at `overlay.py . --preview`: a label on a point that moves across
  the shot will be left behind. Use a label where the thing holds its place (a high, slow view), or shorten the
  label with `"dur"`.
- Ink is read from the frames once they are laid, as on the Blender route.

## 10. Sound on clips

The sound is the same (`references/sound.md`): the voice, the BGM prompt, recorded lines, licensed effects, the
mix. One difference: effects are cued to what is on screen, and on this route that is only known once the clips
are laid. Draft the cues from the plan (`sfx_stem.py . --draft`), then check each against the frames: the gun's
attack on the flash's frame, the engine under the shots where the vehicle is seen moving.

Generate the clips with audio off. A clip's own generated sound is never used: effects are licensed recordings,
listed on the cue sheet.

## 11. Checks, the draft, the approval

```bash
$PY -I $YH/scripts/finish.py . check                 # every frame present; flashes, pops, freezes, flicker, jagged edges
$PY -I $YH/scripts/overlay.py .                      # the graphics, every frame
$PY -I $YH/scripts/finish.py . encode --draft        # out/<name>_draft.mp4, for the approval
```
- This is the route's glitch hunt: there is no scene for `run_checks.py` to read. Flags on a planned shot fired
  or a hit are counted apart as the event itself. Every other flag is looked at on `out/checks/frame_flags.jpg`:
  **a cut, a morph or a flicker inside a clip means a new take** (the user generates it) or a cut moved in the
  plan. Then `assemble_clips.py . --only <shot> --force` and the check again.
- **The approval.** There is no Blender review on this route: the user approves the draft, with the graphics and
  the mix on it, before the delivery encode. Send it with the overlay sheet and the list of flags kept on
  purpose, and wait for a clear yes.
- Then `finish.py . encode` and `style_check.py`, as on the Blender route. The style check reads generated
  pictures exactly as it reads rendered ones: brightness, blacks, one hue family, the cut.

## 12. Limits

- Period accuracy at close range is not reliable. For a film whose audience counts road wheels, keep close
  shots of the machines short, or make those shots in Blender.
- A gun beat is a chain of five things on exact frames; a clip gives an approximation of it. The `in` offset
  lands the flash; the rest is as generated.
- Mixing the two routes in one film has not been tried with these tools. If the user asks for it, say so and
  test one shot first: the film must run at one frame rate, and rendered and generated shots must match in
  light and colour.

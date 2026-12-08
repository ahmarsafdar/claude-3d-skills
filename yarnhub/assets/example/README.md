# Example: one engagement, planned

"When a Pershing Met a Panther at Cologne" (6 March 1945): a 70-second sequence in stand-ins, with 21 shots, 7 gun
beats, 3 spoken lines and 7 cards. It shows what a finished plan looks like and lets the tools be tried end to end
before a real film. It is a worked plan, not a film to publish as it stands. The planner adds five cards of its
own: a caption for each spoken line and the gunsight mask on the two views through a sight.

| File | What it is |
|---|---|
| `script.txt` | the narration, 182 words |
| `words.json` | when each word is said: the timing of a test reading. No recording ships with it. For a real film the narrator's recording goes through `transcribe.py`, which writes this file |
| `shot_list.json` | the director's file: shots, events, lines and cards, each keyed to a word |
| `example_scene.py` | the world in stand-ins: the street, the square, three tanks, two men, the turret set, and what they do |
| `sources.md` | every claim in the script with its source, and what is dramatised |

## Try it

No video is rendered. On this Mac the whole run takes a few minutes.

```bash
YH=~/.claude/skills/yarnhub; PY=$(bash $YH/scripts/pyenv.sh); BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
python3 $YH/scripts/new_project.py ~/CologneExample --name cologne --title "When a Pershing Met a Panther at Cologne" --kind sequence --theatre land
cp $YH/assets/example/script.txt $YH/assets/example/words.json $YH/assets/example/shot_list.json $YH/assets/example/sources.md ~/CologneExample/plan/
cp $YH/assets/example/example_scene.py ~/CologneExample/scripts/cologne_scene.py
cd ~/CologneExample
```

The street runs north to south, so the example lights it from the south. Add this to `film.json`:

```json
 "look_overrides": {"sun_az": 170, "sun_el": 40, "exposure": -1.0}
```

Then plan, build and check (a shell that forgets its variables between commands needs the first line above
again at the start of each):

```bash
python3 -I $YH/scripts/plan_shots.py .
nice -n 19 $BLENDER -b --factory-startup --python-exit-code 1 -P scripts/cologne_scene.py -- .
nice -n 19 $BLENDER -b scenes/scene.blend --factory-startup --python-exit-code 1 -P $YH/scripts/build.py -- . --save scenes/film.blend
$PY -I $YH/scripts/run_checks.py . --no-renders
$PY -I $YH/scripts/overlay.py . --check
nice -n 19 $BLENDER -b scenes/film.blend --factory-startup --python-exit-code 1 -P $YH/scripts/look_check.py -- . --cpu --every 3
$PY -I $YH/scripts/sheet.py renders/stills --match "look_*.png" --labels renders/stills/look.json --out out/look_sheet.jpg
```

What a clean run prints: the rhythm table IN on every row; `built 21 of 21 shots` with no slow move OUT in the
drift table; the checks with 0 camera flags, 0 depth flags, 0 framing questions and 0 motion flags outside the
effects (about thirty FAST, POP and SMEAR flags are the gun beats themselves, and are counted apart, as are three
glitch-hunt notes on effect objects); one VEIL on the first frame of A16, the ride bursting out of its own gun's
smoke; `overlay check: no problems`; and the look inside the three brightness bands. The build also says that
the strike at 48.2 s lands while A17 is still on its slow-motion close-up, and is kept out of the picture there.

`plan/SHOTS.md` is the plan as a table with the rhythm check under it. `out/look_sheet.jpg` is the first thing to
look at. To watch it move, open `scenes/film.blend` in Blender and play the timeline: the markers switch the camera
at every cut.

## What it teaches

- Every cut, event, line and card hangs on a word of the narration (`"key": "Smoyer@44.98"`), so the picture moves
  when the voice does. Re-time the voice and the whole plan follows.
- The gun beat is a fixed chain: the hand on the control (A14), the muzzle (A15), the round in flight (A16), the
  strike in slow motion with the warm grade (A17), the wide that shows the result (A18).
- Both sides get a face and a name card (A04 and A08), and the geography is stated once from above (A09).
- The stand-ins carry the real sizes, speeds and turret rates, so the plan that is approved on boxes still holds
  when the real models replace them under the same names.

# <Film title>: new camera work

<Date> · <the person>

<One paragraph: what was done. "All N shots have new camera work: each has its own move chosen for its line. Cut
times, story, characters, animation, lighting and sound are unchanged, and so is the length (m:ss).">

<The main character: which one the user chose (the series hero, a new outfit, a new character, none), and when.>

## What changed

<2–3 sentences on the original camera: what every shot did and why it felt basic. Then the new approach.>

- **Before:** <the shared move, the framing habit, what was glued to what>.
- **After:** <one move per shot chosen for its line; close-up lens and distance; angles that follow the story;
  faces sharp; handheld only where the story is chaotic; whips only into key beats>.

| Move | Shots | Count | Used for |
|---|---|---|---|
| Push-in | S03, S11, ... | 22 | tension and pressure, or weight on a word |
| Orbit / arc | ... | | revealing an object from more than one side |
| Crane / tilt | ... | | following something vertical, the boom-up, the pull-away |
| Slide / truck | ... | | detail and parallax |
| Tracking / follow | ... | | flight and travel |
| Locked-off | ... | | comedy, silence, a held beat |
| Pull-back | ... | | something growing or going cold |
| Dolly zoom | ... | | a realisation |
| POV / focus pull | ... | | out of reach; two things that matter |

## Problems in the original camera work, now fixed

<From shot_report.py: each fault the camera check measured in the original, and what it is now. Then any fix beyond
the cameras (a prop that floated, a light that leaked), so nothing changed silently.>

## Before and after

<The sheet image (compare_sheet.py), and what to look for in it, in 3–4 bullets. Name the comparison video.>

## Checks: smooth motion, clean frames, smooth edges

<Approved in Blender by <the person> on <date> (review_view.py, with the sound). Re-render rounds after the full
render: <n>, and what each fixed.>

| Check | Result | Left as deliberate |
|---|---|---|
| Glitch hunt (`glitch_hunt.py`), every shot: gear, people, props and the set through bodies; buried people; gaps; seeing inside; void; near clip; doubled shadows; placeholders; and the sheets looked at | <in view ("!!"): 0 / n fixed; sheets looked at: n of n> | <a placeholder card far off, kept on purpose> |
| Pop-ins (`popin_check.py`), every scene file: parts switching on or off inside a shot | <clearly visible ("!!"): 0 / n fixed; faint ("?"): n looked at> | <a pop on purpose, on the beat> |
| Motion (`motion_check.py`): pops, twists, stutters, jitter, smears | <0 flags / n fixed; SMEAR on a face: 0> | <e.g. a whip, a shiver below the neck> |
| Interactions (`interaction_check.py`): hand contact, feet, six-side sheet | <FLOAT/CLIP/SKATE: 0 / n fixed; touch frames as planned> | <a hop on purpose> |
| Overlaps (`interaction_check.py clip`): skin, clothes and props through each other | <in view ("!!"): 0 / n fixed; hidden: n> | <hidden under the outer clothes, no shot sees it> |
| Physics (`physics_check.py`): weight on what holds him, grip, gravity in the air, sliding, joint range, breath | <in view ("!!"): 0 / n fixed; braced: n s> | <underwater shots run --free> |
| Cameras (`check_cameras.py`) | <flags> | <inserts, reveals> |
| Render settings (`render_guard.py --check`) | <0 stops; samples, filter, shutter> | <a low-poly look on purpose> |
| Frames (`frame_check.py`): missing, black, flashes, pops at cuts, pops, freezes, flicker | <counts> | <a blackout, lights striking, fast action> |
| Edges (`edge_check.py`): jagged frames | <0 of N; worst share> | |
| Captions (`caption_face_check.py`) | <flags> | <a chin on a full-frame close-up> |
| Overlay graphics (`gfx_band_check.py`): labels, pins, white lines or print under a card, every frame | <"!!": 0 / n moved> | <a route line drawn to run under its title> |
| Sound (`sfx_check.py`): effect files, MASK, DEAD-AIR, loudness, true peak | <counts; −14 LUFS, −2 dBTP> | <a silence on purpose> |

## Assets

| Asset | Used | Source | Licence | Score /100 |
|---|---|---|---|---|
| <fire extinguisher> | <close-up in S04> | <Poly Haven / Sketchfab "name" by author / built here> | <CC0> | <88 (very good)> |

<What was searched and not used, and why (licence, score). What was built here because nothing passed. Credits:
`assets/CREDITS.md`.>

## Sound

<Voice: where it came from. Music: the track (its name, BPM, key), how it was fitted (bars added or cut, where the
groove enters), and its level under the voice. The BGM prompt: `audio/BGM_PROMPT.md`.>

| Effects | Count | Source | Licence |
|---|---|---|---|
| <impacts, whooshes, ambience beds, ...> | <n> | <their library / Mixkit / generated with their OK> | <licence> |

<sfx_check.py: files flagged and fixed (lead silence trimmed, tails faded...), MASK moments fixed, the final mix's
loudness and true peak. Anything left as deliberate.>

## Shot by shot

<From shot_report.py: one table, or one per scene file.>

| Shot | Time (s) | Line | Feeling | New camera | Lens | Original camera |
|---|---|---|---|---|---|---|

## Files

**Video**
- the final version: the whole film in one file at full quality (resolution, fps, length, loudness, size)
- the comparison video
- the before/after sheet
- the original version, kept

**Editable project**
- the new scene files: `Cam<shot>` cameras with `.aim`, `.target`, `.subj` and `.focus` empties, keyed every frame,
  bound to timeline markers
- the build script with the `SHOTS` list (one `S(...)` line and note per shot)
- the originals, kept

**To change a shot**
1. Edit its `S(...)` line.
2. Rebuild that scene (about a minute).
3. Run `check_cameras.py` and `motion_check.py` on that shot, and look at its stills.
4. Show it in Blender (`review_view.py`), and re-render only after a yes.
5. Re-render its frames. Run `frame_check.py` and `edge_check.py` on them (and `caption_face_check.py` if captions
   are burned in), fix and re-render until they're clean, then re-run the finish step.

A Blender window opened with `review_view.py` works on a copy, so saving there changes nothing.

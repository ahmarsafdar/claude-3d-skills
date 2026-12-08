# [Title]: shot report

<!-- Save as out/SHOT_REPORT.md. Plain words; every number from a check's own output (logs/, out/checks/); nothing
claimed that was not checked. Say what was not checked and what is still an estimate. Publish it as a doc when a
docs connector is available. -->

"[Title]", a [sequence | film | trailer | Short], [length] s, [N] shots, [frames] frames at [fps] fps,
[1920x1080]. [Built and rendered in Blender (EEVEE) | Generated as [generator] clips by you and assembled here],
[date].

[The main-character choice, in their words: e.g. "The gunner is the main character, as you chose; the opposing
commander gets the same care: a face, a name card."]

## What changed since you last saw it

[Each round of the user's feedback and what it changed, with their words quoted.]

## The cut against the reference

From `plan/SHOTS.md` and `out/checks/style.json`. Pace: [land | jets | ships | trailer | short].

| Measure | This film | Reference | |
|---|---|---|---|
| Average shot | [x] s | [4.14] s | IN |
| Median shot | | | |
| Shots under 1 s / 1-2 s / 2-4 s / 4-8 s / over 8 s | | | |
| Takes over 8 s | | one about every [46] s | |
| Cuts in each minute | | | |
| Shots with a moving camera | | about two in three | |
| Big travelling moves | | about one in ten | |

[Any row OUT, and why it stands.]

## Shots and moves

| Type | Shots | Count | Used for |
|---|---|---|---|
| hero | | | |
| hatch, eyes, insert, crew | | | the people and their hands |
| pov | | | through the machine |
| muzzle, shell, impact | | | the gun beat |
| top, wide | | | the geography |
| track, pass, connect | | | |
| aftermath | | | |

Camera: [n] locked, [n] slow moves (creep, drift, arc, rise, pan, ride), [n] big moves (track, follow, crane, fly).
No whip, crash zoom or spin. [Lenses widened by the build, or shots written by hand, and why.]

## Checks before the render

All on the exact file that rendered (`scenes/film.blend`). [On the AI route: "Checks on the clips": each clip
looked at; the takes rejected and why.]

| Check | Result | Kept on purpose |
|---|---|---|
| Keys through cuts | | |
| Cameras (jolts, rolls, subject out of frame, view blocked) | [n] of [N] shots flagged | |
| Motion (pops, stutters, shaking) | [n] to look at; [n] on effect objects | the gun beats: a round at its real speed reads FAST, a flash on its event reads POP |
| Depth (surfaces too close) | | |
| Render settings | | |
| Framing (the subject cut, gone, a speck with no label, one object against the lens) | [n] of [N] shots with a question | [n] where stand-in smoke lies over the frame: [which, and why each is the shot] |
| Camera drift (the build's table) | [n] slow moves, [n] OUT | [each OUT row, and why it stands] |
| Glitch hunt (bodies inside things, gaps, voids, materials) | | |
| Pop-in | | |
| The look | median [x] %, darkest 5 % [x] %, brightest 5 % from [x] % | |

[Each flag kept, by name, with the reason. Each fix made before the review.]

## Checks after the render

Approved for the final render on [date, time], after seeing [the whole animation in Blender | the draft].
[N] re-render rounds.

| Check | Result | Kept on purpose |
|---|---|---|
| Frames (all [N]) | missing, black, flashes, pops at cuts, freezes, flicker: [n]; on a shot fired or a hit: [n] | |
| Edges | [n] of [N] jagged; worst [x] % | |
| Graphics | [n] cards; `overlay.py --check`: [no problems] | |
| Sound | effects [x] dB and music [y] dB under the voice while he speaks; [x] LUFS, true peak [x] dBTP in the delivered file; no silence | |
| Style check | [n] IN, [n] OUT of [n] judged rows | |

[Each re-render round: what the check found, the cause, the fix, the frames rendered again, where the old ones are.]

## Sound

- **Voice:** your recording, [length] s, first word at [x] s. [Words the script and the recording differ on.]
- **Character lines:** [n] recorded lines in [languages], each captioned; dramatised, and said so in the
  description. [Lines planned and not recorded.]
- **Music:** "[track]" ([BPM] BPM, [key]); [x] dB under the voice while he speaks, [x] dB in the pauses.
- **Effects:** [n] cues from [n] licensed recordings ([sources]), nothing synthesised. Cue sheet:
  `out/sound_cues.md`.
- **Master:** [-12] LUFS, true peak [-2] dBTP.
- **Music prompt** for a new take: `audio/BGM_PROMPT.md`.

## Facts

- Sources for every claim: `plan/sources.md` ([n] claims, [n] sources). [Points where sources differ and how the
  script handles them.]
- Dramatised or sketched: [the spoken lines; anything shown that no source describes].
- Photographs: [each with its holder and licence, or "none"].

## Still an estimate

[What was tuned by eye and not measured: the look's light and exposure, effect sizes, stand-ins that remain, a
reticle drawn neutral. What was not checked, and why.]

## Files

- **The film:** `out/[file].mp4` ([length] s, [size] at [fps] fps, H.264 CRF 14, AAC 320 kbit/s, [x] MB).
- **The scene that rendered:** `scenes/film.blend` (built from `scenes/scene.blend` and `plan/shot_list.json`).
- **Frames:** `renders/final/`; the graphics `renders/overlay/`; the mix `audio/mix.wav` and its stems.
- **Checks:** `out/checks/` (summary, sheets, `style.json`), `logs/`.
- **Credits and licences:** `assets/CREDITS.md`.
- **YouTube text:** `out/YOUTUBE.md`.

## How to change a shot

- **The camera:** edit the shot in `plan/shot_list.json`, then `plan_shots.py .`, `build.py ... --only [A07]`,
  the checks with `--shots [A07]`, move that shot's frames out of `renders/final/`, render them through the
  queue, `finish.py . check`, `finish.py . encode`.
- **A card or a caption:** edit the plan, `plan_shots.py .`, `overlay.py .`, `finish.py . encode`. No re-render.
- **The sound:** `audio/sfx_cues.json` or the music, then `sfx_stem.py .`, `mix.py .`, `finish.py . encode`.
- [AI route: a new take of a clip goes in `ai/clips/`, then `assemble_clips.py . --only [A07] --force`,
  `finish.py . check`, `finish.py . encode`.]

## Shot by shot

| Shot | Time (s) | The line said | Feeling | Type / move | Lens |
|---|---|---|---|---|---|

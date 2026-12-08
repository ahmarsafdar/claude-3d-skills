#!/usr/bin/env python3
"""A new film's project folder (yarnhub skill).

    python3 new_project.py ~/<Name>Film --name <slug> --title "When ..." [--kind sequence|film|trailer|short]
                           [--theatre land|island|carrier|sea|sea-night|air|air-night|night] [--pace land|jets|ships]
                           [--look land_overcast|land_golden|sea_day|sea_dawn|sea_overcast|air_day|arctic_night|
                                   night|dusk_fires]
                           [--route blender|ai] [--uhd]

    plan/     script.txt, sources.md, words.json, shot_list.json (the director's file), shots.json, cards.json ...
    audio/    voice.wav, lines/ (recorded character lines, <id>.wav), sfx_licensed/, sfx_cues.json, BGM_PROMPT.md,
              mix.wav and the stems as mixed
    assets/   CREDITS.md, portraits/ (archive photographs, each with its credit), models/
    scenes/   scene.blend (the animated world, no cameras), film.blend (built: cameras, effects, look)
    scripts/  <name>_scene.py (builds scene.blend), <name>_cams.py (hand-written shots), <name>_sound.py
    renders/  final/ overlay/ stills/ review/      out/  the film, YOUTUBE.md, SHOT_REPORT.md, sound_cues.md
    logs/     ai/ (AI route: PROMPTS.md, refs/, clips/, clip_plan.json)
    film.json what every tool reads: name, title, kind, theatre, pace, look, route, fps, width, height, frames,
              length, blend, out
    STEPS.md  the steps with this project's own commands, to tick off

16:9 at 25 fps, 1920x1080 (--uhd: 3840x2160, what the channel renders; four times the render time). A short is
1080x1920. The AI route keeps the generator's 24 fps, so nothing is interpolated across cuts.
"""
import argparse
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from yhstyle import config  # noqa: E402

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STEPS = """# {title}: steps

Project `{root}` ({kind}, {theatre}, {route} route, {w}x{h} at {fps} fps). `$YH` is the yarnhub skill's folder,
`$CINE` the cinematic-3d-animation skill's, `$PY` what `bash $YH/scripts/pyenv.sh` prints, `$BLENDER` Blender's own
binary (`{blender}`). A shell that keeps no variables between commands needs them set at the start of each:
`YH={skill}; CINE=~/.claude/skills/cinematic-3d-animation; PY=$(bash $YH/scripts/pyenv.sh); BLENDER={blender}`.
Run every command from this folder.

- [ ] 0. Asked in one message: the story, the main character (with a still of the previous one), the voice-over,
      character lines, music, effects, route, scale. Answers noted here:
- [ ] 1. Script in `plan/script.txt`, every claim in `plan/sources.md`. Title options.
- [ ] 2. The voice-over: `$PY -I $YH/scripts/transcribe.py <the voice file> plan/words.json --script plan/script.txt`
      (`--cpu` while a film renders). It writes the word times and `audio/voice.wav`, the copy the mix uses.
- [ ] 3. `python3 -I $YH/scripts/plan_shots.py . --draft`, the director's pass on `plan/shot_list.json`, then
      `python3 -I $YH/scripts/plan_shots.py .` until it prints no FIX and no TODO. Each `ROOM` line is a spoken line
      over the narrator: move it into a pause, or note here the pauses the recording has to leave.
- [ ] 3b. The BGM prompt: `python3 $CINE/scripts/bgm_beats.py --plan plan/beat_plan.json --voice audio/voice.wav --md audio/beats.md`,
      then `audio/BGM_PROMPT.md` from `$YH/assets/bgm_prompt_war.md`, its boxes pasted in the message.
{route_steps}
- [ ] 7. Graphics: `$PY -I $YH/scripts/overlay.py . --check`, then `--preview` and a look at `out/overlay_sheet.jpg`.
- [ ] 8. Sound: recorded character lines in `audio/lines/<id>.wav`; `$PY -I $YH/scripts/sfx_stem.py . --draft`, the
      cue list filled with licensed recordings (`python3 $CINE/scripts/sfx_check.py files audio/sfx_licensed`),
      `$PY -I $YH/scripts/sfx_stem.py .`; `$PY -I $YH/scripts/mix.py . --music audio/<bed>.wav` until it prints no FIX.
{review_steps}
- [ ] 12. `$PY -I $YH/scripts/overlay.py .` (every frame), `$PY -I $YH/scripts/finish.py . encode`,
      `python3 -I $YH/scripts/style_check.py {out} --project . --json out/checks/style.json`
- [ ] 13. Delivered: the one final file, `out/SHOT_REPORT.md`, the BGM prompt again, `out/sound_cues.md`,
      `assets/CREDITS.md`, `out/YOUTUBE.md`.
"""

BLENDER_STEPS = """- [ ] 4. Assets: the list, the free-library search, the user's OK before any download, each scored. `assets/CREDITS.md`.
- [ ] 5. `scenes/scene.blend`: the animated world, no cameras, stand-ins first (`scripts/{name}_scene.py`, from
      `$YH/assets/example/example_scene.py`): `nice -n 19 $BLENDER -b --factory-startup --python-exit-code 1 -P scripts/{name}_scene.py -- .`
- [ ] 6. `nice -n 19 $BLENDER -b scenes/scene.blend --factory-startup --python-exit-code 1 -P $YH/scripts/build.py -- . --save scenes/film.blend`
      (exit 2 and "BUILD NOT CLEAN" means a camera sits behind or inside the set: fix the plan and build again; an
      OUT row in its drift table and each `fx:` note is a question to settle in the plan)"""

BLENDER_REVIEW = """- [ ] 9. Checks: `$PY -I $YH/scripts/run_checks.py .` (`--no-renders` while a film renders; the rest once it is free;
      `--only keys,cameras,motion,zfight,guard,framing` for some of them), every flag outside the effects fixed or
      named, `logs/check_framing.log` read. The look:
      `nice -n 19 $BLENDER -b scenes/film.blend --factory-startup --python-exit-code 1 -P $YH/scripts/look_check.py -- .`
      (`--cpu` while a film renders), then `$PY -I $YH/scripts/sheet.py renders/stills --match "look_*.png" --labels renders/stills/look.json --out out/look_sheet.jpg`
      and a look at it.
- [ ] 10. The whole animation shown in Blender:
      `$BLENDER scenes/film.blend --factory-startup -P $CINE/scripts/review_view.py -- fast audio/mix.wav`. Approved on:
- [ ] 11. The render, one at a time through the queue, detached:
      `nohup python3 $CINE/scripts/render_queue.py --name {name} -- caffeinate -is $BLENDER -b scenes/film.blend --factory-startup -P $CINE/scripts/render_guard.py -s 1 -e <frames> -a > logs/render.log 2>&1 < /dev/null & disown`
      then `$PY -I $YH/scripts/finish.py . check`, re-rendering until it is clean."""

AI_STEPS = """- [ ] 4. The look frames: one still a subject and a place, approved, in `ai/refs/` (the user starts every generation).
- [ ] 5. `ai/PROMPTS.md`: one prompt a shot from `plan/shots.json`, with its reference frames and length
      (`$YH/references/ai-route.md`). `python3 -I $YH/scripts/assemble_clips.py . --draft-plan`.
- [ ] 6. The clips, generated by the user, in `ai/clips/<shot>.mp4`; each one looked at before it is used."""

AI_REVIEW = """- [ ] 9. `python3 -I $YH/scripts/assemble_clips.py .` until it prints no FIX.
- [ ] 10. `$PY -I $YH/scripts/finish.py . check`: every flag looked at on the sheets; a cut, a morph or a flicker
      inside a clip means a new take.
- [ ] 11. A draft with the graphics and the mix shown to the user (`finish.py . encode --draft`). Approved on:"""

SOURCES = """# Sources

Every claim in the script, with where it comes from. A film like this is watched by people who know the subject:
one wrong road wheel, date or unit number is what they will write about.

Status: (say which) read from the sources below on <date> / written from memory, nothing checked yet. A file
written from memory is a draft: its confidence column says how sure the memory is, and nothing is published
from it until the sources have been read.

| # | Claim (as the script says it) | Source (author, work, page or link) | Confidence |
|---|---|---|---|
| 1 | | | |

## Photographs

| File | Who or what | Holder and licence | Credit line for the card |
|---|---|---|---|
"""

CREDITS = """# Credits and licences

Downloads only, each with the user's OK before it was fetched. CC BY needs its credit in the YouTube description.

## 3D models

| Model | Author | Site | Licence | Link | In the film? |
|---|---|---|---|---|---|

## Photographs (name cards, epilogue cards)

| File | Subject | Holder | Licence | Credit line |
|---|---|---|---|---|

## Sound

| File | Source | Licence |
|---|---|---|

## Fonts

Montserrat (SIL Open Font License 1.1), as installed on this Mac.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dest")
    ap.add_argument("--name", required=True, help="a short file-safe name: tigers, wake_island")
    ap.add_argument("--title", required=True)
    ap.add_argument("--kind", choices=list(config.FORMATS), default="sequence")
    ap.add_argument("--theatre", choices=list(config.THEATRE_LOOK), default="land")
    ap.add_argument("--pace", choices=[k for k in config.PACE if k not in ("trailer", "short")])
    ap.add_argument("--look", choices=list(config.LOOKS))
    ap.add_argument("--route", choices=("blender", "ai"), default="blender")
    ap.add_argument("--uhd", action="store_true")
    ap.add_argument("--out", help="the delivered file (default out/<name>.mp4)")
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.dest))
    if os.path.exists(os.path.join(root, "film.json")):
        raise SystemExit(f"{root} already holds a film.json: this would overwrite a project")
    for d in ("plan", "audio/lines", "audio/sfx_licensed", "assets/portraits", "assets/models", "scenes", "scripts",
              "renders/final", "renders/overlay", "renders/stills", "renders/review", "out", "logs", "ref"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    if a.route == "ai":
        for d in ("ai/clips", "ai/refs"):
            os.makedirs(os.path.join(root, d), exist_ok=True)
    w, h = config.FORMATS[a.kind]
    if a.uhd:
        w, h = w * 2, h * 2
    fps = 24 if a.route == "ai" else config.FPS
    pace = config.pace_for(a.kind, a.theatre, a.pace)["name"]
    film = dict(name=a.name, title=a.title, kind=a.kind, theatre=a.theatre, pace=pace,
                look=a.look or config.THEATRE_LOOK[a.theatre], route=a.route, fps=fps, width=w, height=h, frames=0,
                length=0, blend="scenes/film.blend", out=a.out or f"out/{a.name}.mp4")
    json.dump(film, open(os.path.join(root, "film.json"), "w"), indent=1)
    ai = a.route == "ai"
    blender = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
    open(os.path.join(root, "STEPS.md"), "w").write(STEPS.format(
        title=a.title, root=root, kind=a.kind, theatre=a.theatre, route=a.route, w=w, h=h, fps=fps, name=a.name,
        blender=blender, skill=SKILL,
        out=film["out"], route_steps=(AI_STEPS if ai else BLENDER_STEPS).format(name=a.name),
        review_steps=(AI_REVIEW if ai else BLENDER_REVIEW).format(name=a.name)))
    for rel, text in (("plan/sources.md", SOURCES), ("assets/CREDITS.md", CREDITS), ("plan/script.txt", "")):
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            open(p, "w").write(text)
    lo, hi = config.LENGTHS[a.kind]
    print(f"{root}: {a.kind}, {a.theatre} ({pace} pace, look {film['look']}), {a.route} route, {w}x{h} at {fps} fps")
    print(f"a {a.kind} runs {lo}-{hi} s; next: the script into plan/script.txt with its sources, then the voice-over "
          "(STEPS.md lists every step with this project's commands)")


if __name__ == "__main__":
    main()

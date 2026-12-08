# zack-d

A [Claude Code](https://claude.com/claude-code) skill that makes vertical 3D Shorts in the style of
Zack D. Films. It works in Blender and checks the finished film with measurements.

You give it a topic, a script or a voice-over. It returns a finished 25-45 second 1080×1920 film:
- a camera that never stops, with crash-ins and motion-blur whips about every 2 seconds;
- x-ray fly-throughs, yellow highlight flashes and cyan arrows on a sky-blue background;
- Tahoma Bold captions of 2-3 words, timed to the narration;
- a loud, clean mix mastered to −12 LUFS.

Every number behind the look came from measuring 42 of the channel's Shorts: shot lengths, the whip curves,
the camera easing, caption size and position, narration pace and loudness. The finished film is measured with
the same tools, and each metric reads IN or OUT against the range of those Shorts.

> Not affiliated with or endorsed by Zack D. Films. The skill copies the *style* (pacing, camera language,
> captions, look) and puts **your** brand mark where the channel puts its own. It never copies the
> channel's characters, thumbnails or footage, and none of them are in this repository.

## What it makes

| Family | What it covers | Look |
|---|---|---|
| **Explainer** | how it works, how to, the body, what happens if | One camera flies to the detail, pushes in, fades casings to see-through, highlights the moving part and pulls back to reveal it, usually on a sky-blue background |
| **Story** | a true event, a legend, fiction | Simple daylight sets and stylised characters, with whip transitions, dissolves and jump-cut montages to show time passing |

## How it works

The skill takes Claude through these steps. [`SKILL.md`](SKILL.md) has the details.

0. **Ask first:** the topic or script, the family, the main character, the audio, the length and your brand mark.
1. **Script and title** in the channel's formula: a hook first, one visible step per sentence, the payoff
   last. Every fact is sourced in `plan/sources.md`.
2. **Voice-over → word timings** with whisper.cpp, offline (`transcribe.py`).
3. **Shot plan from the voice:** cuts on phrase starts, captions, a transition mix and a camera move for each shot
   (`plan_shots.py`). A director pass then picks the target, lens and effects for each shot.
4. **Assets and scene** in Blender, at real scale.
5. **Build** cameras, lights, look and effects from the plan (`build.py`), with automatic checks: whips that
   would fly into something, effects the camera can't see, cameras inside objects, and whips that swing past
   the edge of the set.
6. **Review** the whole animation in Blender. Nothing renders until you approve it.
7. **Render** one film at a time, then check every frame.
8. **Finish and measure:** burn in the captions, mix and master, encode (`finish.py`), then score the film
   against the reference Shorts (`style_check.py`).

## Requirements

Built and tested on macOS on Apple Silicon.

- **Claude Code**
- **Blender 5.2** at `/Applications/Blender.app`
- **ffmpeg** and **ffprobe**
- **whisper.cpp** (`whisper-cli`), with the `ggml-large-v3-turbo.bin` model in `~/.cache/whisper-cpp/`
- **Python 3** with numpy, OpenCV, SciPy and Pillow. `scripts/setup_env.sh` creates this environment
  (`~/.venvs/zack-d`) the first time it runs.
- **Tahoma Bold**, which comes with macOS (`/System/Library/Fonts/Supplemental/Tahoma Bold.ttf`)
- **tesseract**: needed only by the measuring tool `scripts/measure/captions.py`
- **The companion skill [`cinematic-3d-animation`](../cinematic-3d-animation)**, which is in this repository too.
  Steps 6-8 use it for the glitch hunt, the physics and motion checks, the render queue, the frame check and the
  music prompt. Planning, building and finishing work without it.

```bash
brew install ffmpeg whisper-cpp tesseract
```

```bash
mkdir -p ~/.cache/whisper-cpp && curl -L -o ~/.cache/whisper-cpp/ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
```

## Install

Install both skills from this repository. The repository's [README](../README.md#install) has the commands.

## Use

In Claude Code, type `/zack-d`, or just ask:

- "Make a Zack D style Short about what happens if you swallow a magnet"
- "Here's my voice-over for a Zack D style explainer on how a lifeboat rights itself"

Claude asks its questions in one message, shows you the script and the shot list, and waits for your OK in
Blender before it renders anything.

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | The workflow Claude follows |
| `references/style.md` | The measured style: camera language, easing, colour, transitions, timing |
| `references/story.md` | Scripts, hooks, endings, the picture under each kind of line, titles, topics |
| `references/frames.md` | Six reference scenes, frame by frame, and how each maps to the engine |
| `references/engine.md` | The engine's API, the plan format, known traps, how to run the tests |
| `references/measure.md` | The measuring tools and how to read `style_check` |
| `scripts/zdstyle/` | The engine: config (every measured number), easing, timing, camera, look, effects, checks |
| `scripts/*.py` | Project setup, transcription, shot planning, building, checks, x-ray mixing, finishing, style check |
| `scripts/measure/` | The tools that measured the channel, for measuring a new reference Short |
| `scripts/tests/` | Unit and Blender tests, with the measured curves and style bands they check against |
| `assets/example_plan.json` | A filled-in shot plan, showing the plan format |
| `evals/` | One end-to-end test case: a magnets explainer, with its script and a synthetic voice-over |

The measured numbers are stored in `scripts/zdstyle/config.py` and `scripts/tests/data/style_bands.json`.
The reference Shorts themselves are not included.

## Tests

Run these from the skill folder (`ZPY=$(bash scripts/setup_env.sh)` sets the Python they use):

```bash
python3 scripts/tests/test_easing.py
python3 scripts/tests/test_plan_shots.py
python3 scripts/tests/test_caption_width.py
python3 scripts/tests/test_finish.py
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P scripts/tests/blender_motion_test.py
```

Each one should end with ALL PASS. The rest, including the tests that render, are listed in
[`references/engine.md`](references/engine.md) §8.

## Licence

[MIT](../LICENSE). The licence covers this skill's own code and documentation. It grants no rights to the
Zack D. Films name, characters or videos.

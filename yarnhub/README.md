# yarnhub

A [Claude Code](https://claude.com/claude-code) skill that makes original war-history films in the style of
Yarnhub: one real engagement, told as a documentary thriller in realistic 3D. It works in Blender (or assembles
AI-video clips you generate) and checks the finished film with measurements.

You give it an engagement, a script or a voice-over. It returns a finished 16:9 film:
- named people on both sides, with name cards, date slugs, spec cards and floating captions;
- weathered machines at their real sizes, speeds and turret rates;
- gun beats in order: the hand on the control, the muzzle, the round in flight, the strike, the wide that shows
  the result; gunsight views and shell rides;
- a slow, heavy camera and hard cuts at the weapon's pace; no whip pans, crash zooms or spins;
- a dark picture with real blacks and one hue family;
- your voice-over over a mix mastered to −12 LUFS.

Every number behind the look came from measuring ten of the channel's films, five trailers and three Shorts:
2,185 shots, frame by frame. Those numbers are shot lengths, the cut rhythm by pace, brightness and colour
bands, camera drift and loudness. The finished film is measured with the same tools, and each metric reads IN or
OUT against the reference.

> Not affiliated with or endorsed by Yarnhub. The skill copies the *style* (the way of telling and filming) and
> puts **your** brand where the channel puts its own. It never copies the channel's characters, footage,
> thumbnails, logo or name, and none of them are in this repository.

## What it makes

| Kind | Length | What it is |
|---|---|---|
| **Sequence** | 25-150 s | One engagement, or one chapter of a film. The unit everything is built from |
| **Film** | 11-20 min | Seven to eleven chapters, each built and approved as a sequence, then joined (`join_chapters.py`) |
| **Trailer** | 39-55 s | Cut from a film's own shots |
| **Short** | 47-59 s, 9:16 | Cut from a film's own shots |

Tanks, ships and aircraft each have their own pace and look: land, island, carrier, sea, sea at night, air,
air at night and night.

## Two routes

- **Blender:** real 3D. Stand-ins with the real machines' sizes, speeds and turret rates come first, so the cut,
  the cameras, the cards and the sound are approved cheaply. Then each stand-in is replaced by a real model under
  the same name, and nothing else changes.
- **AI video:** one prompt a shot, which you run in your own generator. The skill cuts your clips to the plan and
  adds the same graphics, sound and checks.

## How it works

The skill takes Claude through these steps. [`SKILL.md`](SKILL.md) has the details.

0. **Ask first:** the story, the kind, the route, the main character and the audio, in one message.
1. **Script, sources and titles:** a cold open in the first second, both sides named, present tense, every
   claim in `plan/sources.md` with its source, and what is dramatised listed.
2. **Voice-over → word timings** with whisper.cpp, offline, aligned to the script so misheard names and ranks
   are fixed (`transcribe.py`).
3. **Shot plan from the voice:** cut points in the pace's rhythm, then a director's pass for each shot's type,
   move, subject, gun beats, spoken lines and cards (`plan_shots.py`). The music prompt is written here.
4. **Assets** (Blender route): free libraries first, each model scored, nothing downloaded without your OK.
   AI route: look frames and one prompt a shot.
5. **Scene and build** in Blender: the gun beats keyed, one camera a shot, a marker on every cut, the look
   (`build.py`). The build refuses a camera that sits inside or behind the set.
6. **Graphics:** the card kit as transparent frames (`overlay.py`).
7. **Sound:** licensed effects only, each on a cue sheet with its source and licence (`sfx_stem.py`), then the
   mix (`mix.py`).
8. **Checks:** what each camera holds in its frame (`frame_probe.py`), the companion skill's glitch hunt and
   motion checks (`run_checks.py`), and look stills against the brightness bands (`look_check.py`).
9. **Review** the whole animation in Blender. Nothing renders until you approve it.
10. **Render** one film at a time, check every frame, then finish and measure the film against the reference
    (`finish.py`, `style_check.py`).

## Requirements

Built and tested on macOS on Apple Silicon.

- **Claude Code**
- **Blender 5.2** at `/Applications/Blender.app`
- **ffmpeg** and **ffprobe**
- **whisper.cpp** (`whisper-cli`), with the `ggml-large-v3-turbo.bin` model in `~/.cache/whisper-cpp/`
- **Python 3** with numpy, Pillow and SciPy. `scripts/pyenv.sh` finds one and never installs anything. To make
  the environment the skill was tested on:
  ```bash
  python3.12 -m venv ~/.venvs/yarnhub && ~/.venvs/yarnhub/bin/pip install numpy==2.4.6 pillow==12.3.0 scipy==1.18.0
  ```
- **Montserrat** (SIL Open Font License) in `~/Library/Fonts`: Light, Medium, SemiBold, Bold and ExtraBold. A
  missing weight is named and the nearest installed one stands in.
- **The companion skill [`cinematic-3d-animation`](../cinematic-3d-animation)**, which is in this repository
  too. The Blender route uses it for the cameras, the checks, the review, the render queue and the music prompt.

```bash
brew install ffmpeg whisper-cpp
```

```bash
mkdir -p ~/.cache/whisper-cpp && curl -L -o ~/.cache/whisper-cpp/ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
```

## Install

Install it with the other skills in this repository. The repository's [README](../README.md#install) has the
commands.

## Use

In Claude Code, type `/yarnhub`, or just ask:

- "Make a Yarnhub style sequence about the sinking of HMS Hood"
- "Here's my voice-over about the Pershing and the Panther at Cologne. Plan the shots and build it in Blender"

Claude asks its questions in one message, shows you the script with its sources, and waits for your OK in
Blender before it renders anything.

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | The workflow Claude follows |
| `references/style.md` | The style as measured: format, picture bands, colour by theatre, camera, the cut by pace, sound |
| `references/story.md` | Scripts, sources, titles and packaging |
| `references/shots.md` | The plan file: shot types, moves, gun beats, spoken lines, the director's pass |
| `references/graphics.md` | The card kit: name cards, spec cards, captions, labels, optics, photo cards |
| `references/sound.md` | Narration, lines, the music prompt, effect cues, the mix |
| `references/blender-route.md` | Stand-ins, real models, effects, the look, weight, the checks, the render |
| `references/ai-route.md` | Look frames, one prompt a shot, takes, assembly |
| `scripts/yhstyle/` | The engine: config, stand-ins (tanks, ships, aircraft, guns, people, interiors), shots, timing, look, effects, audio |
| `scripts/yhstyle/reference.json` | The measured numbers every tool reads |
| `scripts/*.py` | Project setup, transcription, planning, build, checks, graphics, sound, mix, finish, style check, chapter join |
| `scripts/measure/` | The tools that measured the channel, for measuring another film and rebuilding the reference |
| `assets/example/` | A finished plan for a 70 s tank duel (Cologne, 6 March 1945), with its scene script, sources and a README to run it |
| `assets/*.md` | The music prompt, report and YouTube templates |
| `evals/` | One end-to-end test case: the Hood and Bismarck in the Denmark Strait, with a script and a voice made with macOS speech synthesis |

The reference films themselves are not included, nor any frame from them: only the numbers measured from them.

## Try it

[`assets/example/README.md`](assets/example/README.md) runs the worked example from a fresh project: the plan,
the stand-in scene, the build and the checks that need no render. It takes a few minutes and renders no video.

## What has not been tested

The tools were tested on the worked example, a sea scene, an air scene and fixtures. A video render through the
queue, real models in place of stand-ins, look stills in EEVEE and the AI route's prompts in a generator have not
been run yet. [`SKILL.md`](SKILL.md) lists what was tested and the known gaps.

## Licence

[MIT](../LICENSE). The licence covers this skill's own code and documentation. It grants no rights to the
Yarnhub name, characters or videos.

# cinematic-3d-animation

A [Claude Code](https://claude.com/claude-code) skill that redoes the camera work of a Blender animation the
way a senior cinematographer would. It checks every shot and every frame, and delivers the finished film, not
just a plan.

It was built on a 66-shot, 2:51 Blender film and refined over many films since. It also holds the author's
standing rules for 3D films: real weight and physics, nothing passing through anything, premium sound only,
and no render before the animation is approved.

## What it does

1. **Settles the main character and the audio first.** The cut times follow the voice.
2. **Analyses the original shot by shot:** what happens, the feeling, the current camera, and the measured faults.
3. **Plans a story-driven move for each shot:** dolly, tracking, crane, orbit, reveal, push or pull, a dolly zoom,
   a focus pull or handheld. Each move has a reason, and no move is used on every shot.
4. **Builds the cameras** with `camrig.py`: one camera per shot, keyed every frame and bound to a timeline marker.
   Characters, lighting, animation and cut times are left as they are.
5. **Finds free 3D assets first** and scores them out of 100 (`asset_search.py`, `asset_check.py`). It builds a
   model only when no free one is good enough, and downloads nothing without the user's OK.
6. **Checks everything before the render** (see below), then opens the whole animation in Blender with the sound
   for the user's approval.
7. **Renders one film at a time** through a queue. A guard checks the settings and the battery, and a watchdog
   restarts the render after a GPU hang. Then it checks every rendered frame and re-renders the faulty ones until
   none are left.
8. **Delivers** one full-quality file, the editable .blend, a shot-by-shot report, a before/after comparison,
   the sound-effect cue sheet and a prompt for the background music.

## The checks

| Script | Finds |
|---|---|
| `glitch_hunt.py` | Gear, people and props passing through each other; buried characters; gaps; holes the camera sees into; empty world; doubled shadows; placeholder boxes |
| `check_cameras.py` | Framing, headroom, the caption band, jerky pans, bumps, the picture spinning, blocked views |
| `motion_check.py` | Pops, twists, stutters, shaking and smears on everything that moves |
| `interaction_check.py` | Hands floating off or sinking into what they hold, feet sliding or sinking, skin, clothes and props passing through each other |
| `physics_check.py` | A character tipping over, sliding, floating against gravity, joints past a body's range, no breath in a hold |
| `key_check.py` | Lights and values creeping across shots, slides running on through a cut, lost keys |
| `zfight_probe.py` | Surfaces too close for the depth buffer at their distance (z-fighting) |
| `render_guard.py` | Render settings that make jagged edges, stutter or smears |
| `frame_check.py` | Missing frames, black runs, flashes, pops at cuts, freezes and flicker in the rendered frames |
| `edge_check.py` | Jagged, un-anti-aliased edges in the rendered frames |
| `sfx_check.py` | Sound files that are clipped, cut off or low-rate, and effects or music covering the voice |
| `caption_face_check.py`, `caption_band_check.py` | Captions over the eyes or mouth, or over text in the picture |

Each script's docstring has its full usage. [`SKILL.md`](SKILL.md) has the order they run in.

## Requirements

Built and tested on macOS on Apple Silicon. The render guard and watchdog use macOS tools (`pmset`, `ioreg`,
`sample`, `caffeinate`).

- **Claude Code**
- **Blender 5.2** at `/Applications/Blender.app`. The Blender scripts use its bundled Python and numpy.
- **ffmpeg** and **ffprobe**
- **Python 3**. The scripts that run outside Blender use only the standard library, except
  `caption_band_check.py`, which needs numpy (Blender's `python3.13` has it).

```bash
brew install ffmpeg
```

## Use

In Claude Code, type `/cinematic-3d-animation`, or just ask:

- "Make the camera work in my Blender film cinematic"
- "This animation looks cheap. Redo the shots like a Hollywood cinematographer"

The [`zack-d`](../zack-d) skill in this repository also uses this skill for its checks, its render and its
film rules.

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | The workflow Claude follows (steps 0-8) |
| `references/brief.md` | The author's cinematographer brief, word for word: the spec for any camera pass |
| `references/quality-rules.md` | The author's rules: characters, faces, physics, props, interactions, the edit, sound, delivery |
| `references/camera-language.md` | Moves, angles, composition (9:16 included), lenses, focus, and the film's shape |
| `references/camrig.md` | Every `camrig` option, with real shot specs |
| `references/asset-quality.md` | How to judge a 3D asset, and the 100-point score |
| `references/blender-traps.md` | Blender problems that cost hours, with their fixes |
| `assets/` | Templates for the music prompt and the shot report |
| `scripts/` | The camera rig, the checks, the render queue, guard and watchdog, the review and comparison tools |

The rules and examples come from the author's own films, so some paths and project names in them are the
author's.

## Licence

[MIT](../LICENSE).

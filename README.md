# 3D film skills for Claude Code

Two [Claude Code](https://claude.com/claude-code) skills for making 3D films in Blender. They work together.

| Skill | What it does |
|---|---|
| [**zack-d**](zack-d) | Makes vertical 3D Shorts in the Zack D. Films style: a 25-45 second explainer or story with a camera that never stops, whips, x-ray fly-throughs and 2-3 word captions. The finished film is measured against 42 of the channel's Shorts. |
| [**cinematic-3d-animation**](cinematic-3d-animation) | Redoes the camera work of any Blender animation the way a senior cinematographer would, checks every shot and frame, and delivers the finished film. It also holds the checks, the render queue and the film rules that `zack-d` uses. |

## Install

Clone the repository, then link both skills into your Claude Code skills folder:

```bash
git clone https://github.com/ahmarsafdar/zack-d ~/claude-3d-skills
```

```bash
mkdir -p ~/.claude/skills && ln -s ~/claude-3d-skills/zack-d ~/claude-3d-skills/cinematic-3d-animation ~/.claude/skills/
```

With the links, a `git pull` in `~/claude-3d-skills` updates both skills. To copy them instead, use `cp -R` in
place of `ln -s`.

Each skill's README lists what it needs (Blender 5.2, ffmpeg and the rest) and how to use it.

## Licence

[MIT](LICENSE). Not affiliated with or endorsed by Zack D. Films. The licence covers these skills' own code and
documentation. It grants no rights to the Zack D. Films name, characters or videos.

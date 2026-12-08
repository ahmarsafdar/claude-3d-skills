# Camera language: what each move, angle and lens says, and how to build it

Pick a camera move because of what the moment needs to make the audience feel, never because the shot "needs some
movement". Each entry below gives the story job, then a camrig recipe (lenses in full-frame terms, 36 mm long side).

## Contents
1. Moves (story job + recipe)
2. Angles
3. Composition, including vertical 9:16
4. Lenses and shot sizes
5. Depth of field and focus pulls
6. Motion quality
7. The film's shape: variety, key beats, cutting
8. Worked example: the 66-shot spacesuit film

## 1. Moves

| Move | Story job | camrig recipe |
|---|---|---|
| **Push-in (dolly in)** | Rising tension, a realisation, weight on a word. Easing *in* (gathering speed) reads as dread; easing *out* (arriving and settling) reads as a statement. | `pos=orb(az, el, d), pos2=orb(az, el, d*0.7), ease="in"` (dread) or `"out"` (statement) |
| **Crash push** | A sudden hit: a name, an impact, a punchline. | short shot, `pos2` at about 0.6 d, `ease="in"`, `impacts=[(t_hit, 0.8, 8)]` |
| **Pull-back (dolly out)** | Isolation, scale, aftermath, things going cold or growing. A snap pull-back lands a gag. | `pos2=orb(az, el+15, d*2)`, `ease="out"`; snap: `ease=(1.2, 0)` |
| **Tracking / follow** | Travel, flight, a chase: we go with them. | `pos=rel(x, y, z)` (follows without turning with the body), `basis="world"`, `lag=0.08`–`0.15` |
| **Leading shot** | Anticipation: we see them coming, or see where they're going. | camera ahead of the motion: `rel` offset along the travel direction, looking back |
| **Side-follow / truck** | Product detail, parallax, a slow look across something. | small arc `pos=orb(a, el, d), pos2=orb(a+20, el, d)` or two `wld` points parallel to the subject |
| **Crane / jib** | Following something vertical (a leg up to a hand, air rising), the heroic boom-up, the God's-eye pull-away at the end. | `pos=orb(az, -20, d), pos2=orb(az, 25, d)`; along the body: `look="knee", look2="hand", follow_aim=True` |
| **Orbit / arc** | Revealing an object or a person from more than one side; a turning point. 60–150 degrees is plenty. | `pos=orb(a0, el, d), pos2=orb(a0+110, el, d), ease="inout"`; low `el` for heroic |
| **Reveal** | Discovery: start on negative space, a foreground or something else, then find the subject. | `look="something", look2="subject", lwin=(0.3, 0.8)`, or start behind a foreground object |
| **Handheld** | Chaos, panic, gasping, impact. Never on calm or comic shots. | `shake=(0.15–0.3, 6–9)` (degrees, period in frames), `roll=(0, -3)` |
| **Steadicam** | A smooth floating follow through space, intimate but alive. | `pos=path([...])` with a soft drift, `lag=0.1`, no shake |
| **Locked-off** | Deadpan comedy, symmetry, silence, a held beat, a throbbing headache (with lens pulses). | `pos` only (no `pos2`), no shake |
| **Dolly zoom** | Vertigo, a realisation: the world stretches away while the subject stays. | `lens=60*1.5, lens2=24*1.5, dz=True`; the camera must sit within about 7 degrees of the subject-to-background line, or the background starts outside the frame |
| **Over-the-shoulder** | Connection, longing, threat: what they see, with them in it. | `center="head"` (orbit his head), `look=` what he looks at, `rim_on="look"` |
| **POV** | Through someone's eyes; out of reach. | camera at the viewer's eye point (`wld`), `fstop=2`, `rack=(0.4, 0.66, near, "subj")` |
| **Whip pan** | Energy into a new idea. Only into key beats, and the edit puts a whoosh on that cut. | `whips={"S05", ...}` in `build()` |
| **Dutch angle** | Unease, disorientation, a world tipping. Only when it's earned. | `roll=(4, 8)` |
| **Focus pull (rack)** | Two things matter in one shot: hand the audience's eye from one to the other. | `fstop=2–2.8, rack=(k0, k1, from, to)` |

## 2. Angles

- **Low angle:** heroic, powerful, a proud new invention (camera below the chest looking up, `el` -10 to -25).
- **High angle:** helplessness, smallness, establishing geography (`el` 25 to 60, or above the scene).
- **Eye level:** emotional honesty, dialogue.
- **Three-quarter:** the default for faces (az 25 to 45); a profile (az 90) is cooler and more graphic.
- **Light side vs shadow side:** the sun side for heat and hope, the shadow side for dread and cold.
- **Helmets and visors:** put the close-up camera slightly above eye level. From below, a neck ring or collar covers
  the mouth.
- **Raised arms:** in side angles a raised arm can hide the head. Check the stills.

## 3. Composition

- **Rule of thirds:** `scr=(0.33, ...)` or `(0.67, ...)`, with lead room toward the gaze or the motion.
- **Headroom:** eyes at about 0.33–0.42 from the top. Eyes within 12 % of the top edge read as a mistake.
- **Negative space** for isolation and longing.
- **Foreground framing** for depth: put the camera behind a foreground object (a hatch, a strut, a shoulder).
- **Leading lines** (modules, rails, tethers) pointing at the subject.
- **Captions:** keep faces out of the caption band. This user's 9:16 captions sit 0.68–0.82 from the top.

**Vertical 9:16 frames:**
- A horizontal subject (a cable, two people side by side) doesn't fit. Shoot it along its depth, or over the
  shoulder.
- Stack the subject vertically, and keep faces in the upper third.
- The frame is tall: cranes and tilts read better than pans.

## 4. Lenses and shot sizes

| Lens (36 mm long side) | Use |
|---|---|
| 18–24 mm | Establishing wides, scale, dramatic close perspective in action |
| 28–35 mm | Environmental storytelling, tracking with the world around |
| 40–50 mm | Natural perspective, medium shots |
| 65–85 mm | Character shots: flatter face, background soft and large |
| 100–135 mm | Dramatic close-ups, compression, isolation |

**Shot size** is the height of the frame at the subject (a person is about 1.7 m):
- extreme close-up under 0.32 m;
- close-up 0.32–0.6 m;
- medium close-up 0.6–0.95 m;
- medium 0.95–1.6 m;
- full shot 1.6–2.6 m;
- wide 2.6–6 m.

Distance for a wanted frame height `h`:
- portrait (the 36 mm runs vertically): `d = h × lens / 36`;
- 16:9 landscape (vertical side 20.25 mm): `d = h × lens / 20.25`.

Example: a 9:16 close-up at 100 mm with h = 0.45 m sits 1.25 m away.

A **long lens from further back** gives better close-ups than a short lens up close:
- the face isn't distorted;
- the background (a station, the Earth) is large and soft behind;
- the camera has room to move.

**Unmotivated zooms** look cheap. A zoom needs a reason: a dolly zoom, or a snap-zoom gag.

## 5. Depth of field and focus pulls

- **Faces stay sharp.** The user complained about blurry faces, so:
  - shoot close-ups at f/8, or with no depth of field;
  - use shallow focus (f/1.8–2.8) only on props and inserts, in focus pulls, or for a POV.
- Focus on the eyes. Check the focus point in stills.
- A rack focus needs both subjects in the frame, and enough time: about 0.5–1 s for the pull itself.

## 6. Motion quality

- **Ease every start and stop** ("inout" by default). A linear start reads as a mistake, unless the shot enters from
  a whip.
- **"soft"** enters and leaves moving: use it between connected shots.
- **"in"** gathers speed (dread); **"out"** arrives and settles (statements).
- **Operator feel:**
  - `lag` 0.08–0.15 s on fast action, so the camera catches up like a person;
  - `smooth` 0.25 s Gaussian on the subject path (more for tumbling subjects, with `basis="smooth"`).
- **Shake** only where the story is chaotic. `impacts` gives one-off jolts (landings, bonks).
- **Limits at 30 fps** (check_cameras flags anything over them):
  - pan up to 3.5 degrees a frame;
  - pan speed changing by up to 0.9 degrees a frame in one frame;
  - camera acceleration up to 3 % of the subject distance a frame;
  - whip frames are exempt.
- **Orbit basis:** "lock" (the default) measures orbits from the subject's facing at mid-shot, so the camera doesn't
  swing round every time the body turns. Gluing the camera to the body makes the world spin.

## 7. The film's shape

- **Find the 4–6 most powerful moments** (the inventions, the realisation, the climax, the ending) and give them the
  special moves: dolly zoom, reveal orbit, crane, POV with a rack. Keep the moves around them simpler so the big
  ones land.
- **An arc:** establish → build → climax → release. The ending can pull away (crane out, God's eye).
- **Variety:** neighbouring shots should differ in at least two of these: move, angle, shot size/lens, side.
  - Repeat a move only on purpose, as a motif (every invention gets a reveal orbit, say).
  - Count the moves at the end. A pass that is mostly push-ins hasn't been designed.
- **Cutting:**
  - Keep the original cut times; they are timed to the voice.
  - Use hard cuts by default.
  - Whip pans only into key beats, each with a whoosh. A whip on every cut smears about 8 frames each time.
- **Comedy** wants stillness (locked-off, symmetrical frames). **Panic** wants handheld and tighter lenses.
  **Wonder** wants slow wides and reveals.

## 8. Worked example: the 66-shot spacesuit film

A 2:51 vertical Short: a man adrift in space invents a spacesuit one part at a time. The moves, by count:

| Move | Count | Used for |
|---|---|---|
| Push-in | 22 | Tension and pressure (easing in), or weight on a name or an impact (a crash push) |
| Orbit / arc | 12 | Revealing each invention from more than one side |
| Crane / tilt | 9 | Following the air, the visor or the leg; the heroic boom-up; the God's-eye pull-away |
| Slide / truck | 6 | Product-shot detail and parallax |
| Tracking / follow | 6 | Flight and travel: the blast, the jetpack, the trip home |
| Locked-off | 6 | Deadpan comedy, the throbbing headache, the silence, the snap |
| Pull-back | 3 | Something growing or going cold |
| Dolly zoom | 1 | The realisation that he is drifting away |
| POV with a focus pull | 1 | The crew, out of reach |

Other choices in that film:
- **Close-ups:** about 100–110 mm (full-frame terms) from 1.2–2 m, face off centre, the station and the Earth large
  and soft behind. Close-ups were at f/8.
- **Angles followed the story:**
  - low for heroic reveals;
  - high for helplessness;
  - the sun's side for heat;
  - his shadow side for dread and cold.
- **Whips:** only into each invention, 13 in the whole film.

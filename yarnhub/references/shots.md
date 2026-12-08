# Shots: the plan file, the vocabulary, the gun beat

Read this before the director's pass on `plan/shot_list.json`. A worked plan is in `assets/example/shot_list.json`.

Contents: 1 the plan file · 2 keys · 3 shot types · 4 moves · 5 a shot's options · 6 events: the gun beat ·
7 spoken lines · 8 the director's pass · 9 reading the rhythm table · 10 a shot no template can say ·
11 trailers and Shorts

## 1. The plan file

`plan/shot_list.json` is the one file the director edits. `plan_shots.py . --draft` writes it with the cut points
already laid in the pace's shot-length mix and everything else `"TODO"`. `plan_shots.py .` turns it into
`plan/shots.json`, `events.json`, `lines.json`, `cards.json`, `beat_plan.json` and the table `plan/SHOTS.md`.

```json
{"title": "When ...", "kind": "sequence", "theatre": "land", "pace": "land", "fps": 25, "lead": 0.12, "end": 69.66,
 "subjects": {"pershing": "one line on who or what this is and what it does"},
 "shots":  [{"name": "A01", "key": 0.0, "type": "hero", "move": "track", "subject": "pershing", "side": "right",
             "what": "what we see", "feel": "what it should feel like"}],
 "events": [{"kind": "fire", "key": "fires@45.44", "gun": "pershing", "target": "panther.side_r", "shell": "A16"}],
 "lines":  [{"t": 33.75, "speaker": "pershing_in.commander", "native": "Driver, move out!", "en": "Driver, move out!"}],
 "cards":  [{"kind": "slug", "key": 0.35, "lines": ["MARCH 6, 1945", "COLOGNE, GERMANY"]}]}
```

- `end` is the film's length in seconds: the voice-over's length plus any tail.
- `subjects` is a note for people; the names are what the scene script must build (`SUBJ_<name>`).
- Shots are named in order with a letter for the sequence or chapter: A01, A02 ... B01.
- `what` and `feel` go into the shot report and the music prompt, so write them for a reader.

## 2. Keys

Everything hangs on the narration, so a re-timed voice moves the whole plan.

| Key | Means |
|---|---|
| `"Tiger"` | the first time that word is said |
| `"the first round"` | a few words in a row |
| `"fires@31.2"` | that word near 31.2 s, when it is said more than once |
| `12.4` | plain seconds: a cut inside a pause, where the action plays on sound alone |

A shot keyed to a word cuts 0.12 s before it (`lead`, ESTIMATE), and the shot's own `"offset"` moves the cut from
there: `"offset": -1.0` cuts a second before the word that names what the shot shows. Events, lines and cards
land on the key itself, plus `"offset"` seconds. A card or an event can name a shot instead:
`"shot": "A04", "offset": 0.5`.

## 3. Shot types

Lenses are full-frame millimetres (ESTIMATE). The first move is the default. "Needs" are the points the subject
must carry (`references/blender-route.md`, section 2).

| Type | Lens | Moves | What it shows | Needs |
|---|---|---|---|---|
| `hero` | 28 (85 on a ship) | track, creep, arc, lock | low three-quarter front of the vehicle, lens near track or deck height | |
| `muzzle` | 65 | lock, creep | symmetrical frontal, the muzzle pointing at the lens | muzzle |
| `hatch` | 85 | creep, lock, arc | medium frontal of the commander in the hatch, background soft | commander |
| `ots` | 40 | creep, drift, lock | over the commander's shoulder, down the road at what he sees | commander |
| `eyes` | 100 | lock, creep | inside, the eyes at the sight in a slit of light | gunner |
| `insert` | 90 | lock, creep | hands on a control, a gauge, ammunition: one small thing, close | |
| `crew` | 35 | lock, creep | inside, the crew at their stations; a jolt when they are hit | commander |
| `pov` | 120 | float, lock, pan | through the machine: gunsight, vision slit, binoculars, scope | sight |
| `shell` | 24 | follow | the camera rides behind the round, time slowed | muzzle |
| `impact` | 100 | lock, creep | the hit on the armour, very close, slow motion, warm single-colour grade | |
| `top` | 35 | drift, rise, lock, crane | top-down or high oblique of the whole fight: the geography, with labels | |
| `wide` | 28 | drift, creep, rise, lock | the place and the forces in it, haze between the layers | |
| `track` | 35 | track, ride | low alongside the vehicle at its speed | |
| `pass` | 50 | lock, pan | the vehicle passes a camera that stays put | |
| `connect` | 28 | fly, crane | one take from one adversary to the other, or from outside into the cockpit | |
| `aftermath` | 28 | drift, rise, creep | what the hit left: the smoke column, the crew bailing out | |

`eyes`, `insert` and `crew` are shot on the interior set: `"subject": "<vehicle>_in"`.

**A long subject.** A battleship is eight times as long as she is high: from a tank's three-quarter front she is
a sliver across the frame. A subject at least five times as long as it is wide or high gets its `hero` from fine
on the bow (14 degrees off it) through an 85 mm lens, so the bow, the turrets and the bridge stack up behind one
another and fill the height. `"az"` and `"lens"` choose differently, as on any shot.

## 4. Moves

The rhythm check counts the class: about two shots in three move, about one in ten is big.

| Move | Class | What it is |
|---|---|---|
| `lock` | still | locked off; a short shake only on a shot fired or a hit |
| `float` | still | locked with a breath of drift: an optic held by hand |
| `creep` | slow | a slow push in toward what matters (`"out": true` pulls back) |
| `drift` | slow | a slow slide sideways past the foreground |
| `arc` | slow | a slow arc round the subject |
| `rise` | slow | a slow lift (or drop) that opens the view |
| `pan` | slow | a pan that follows the subject from a fixed spot |
| `ride` | slow | fixed to the vehicle with slight noise; the world streams past |
| `track` | big | travels with the vehicle at its speed |
| `follow` | big | rides behind a projectile |
| `crane` | big | a long rise and travel that reveals the field |
| `fly` | big | a long connecting move from one subject to another |

Slow moves run at the measured creep: the picture drifts about 1.9 % of the frame width a second. The planner
refuses whip, crash, snap-zoom, dolly-zoom, spin, wipe and glitch moves: they are not in this style.

## 5. A shot's options

Every distance, angle and speed in the templates is a place to start (ESTIMATE), and each can be set per shot.

| Option | Does |
|---|---|
| `"subject": "tiger"` | the `SUBJ_` empty the shot is about (`"tiger_in"` for its interior set) |
| `"to": "is2"` or `"is2.front"` | the second thing: what a pov or ots looks at, where a connect ends |
| `"look": "tiger.muzzle"` | aim here instead of the type's own point |
| `"from": "tiger.sight"` | the point a pov or ots sits at |
| `"side": "left"` or `"right"` | which side of the subject the camera is on (the subject's own left and right) |
| `"az": 165, "el": 9` | degrees round and above the subject, instead of the type's own |
| `"dist": 1.3` | multiply the type's distance |
| `"height": 0.6` | lens height in metres (`hero`, `track`, `wide`, `aftermath`, `pass`; on a `shell` shot, how far above the round the camera rides) |
| `"lens"`, `"fstop"` | lens in full-frame mm; aperture |
| `"scr": [0.5, 0.4]` | where the look point sits in the frame (0-1, from the top left) |
| `"speed": 0.5` | multiply the move's speed |
| `"out": true`, `"down": true` | a `creep` pulls back instead of pushing in; a `rise` comes down instead of lifting |
| `"fill": 0.3` | on a `wide` or `aftermath` of one subject, the share of the frame's width it takes (0.24 and 0.30 by default). On `hatch`, `eyes`, `crew` and `impact` the same word sets the soft light from the lens side: the eye light |
| `"last": 1.5` | on a `shell` shot: join the round for the last 1.5 s of its real flight, instead of fitting the whole flight into the shot |
| `"aim": "target"` | on an `ots` from a cockpit: the aim follows the other aircraft (by default it is bolted to the airframe) |
| `"pos": [x, y, z]`, `"pos2": [x, y, z]` | skip the template: a camera at these world points, aimed at `look` |
| `"through": true` | foreground across the view is wanted: the build does not call the shot blocked |
| `"clip_start": 0.05` | this shot's own near clip (the build sets one from how close anything comes) |
| `"optic": "slit"` | a pov's mask: `sight`, `slit`, `binoculars`, `scope`, `periscope`, or `reflector` (a fighter's gunsight: a ring and a dot of light, no mask, no magnification) |
| `"grade": "armour"` or `"none"` | the warm single-colour grade at the finish (an `impact` shot gets it unless `"none"`) |

A slow move on a subject that travels more than 1.5 m in the shot is carried along with it. `lock`, `float` and
`pan` stay put, like a tripod whose head follows, unless the camera is within the machine's own length (it is on
the machine, and goes with it) or the subject covers more than twice the camera's distance in the shot (a jet:
nothing standing still can hold it). When the set is in a camera's way the build widens the lens and comes closer
until it is clear, and says so; what that cannot settle ends the build with `BUILD NOT CLEAN` and the shots to fix.

**On a ship or an aircraft** the same types work, and the templates scale themselves to the machine:

- `hatch`, `ots` and `eyes` find the person at `<name>.commander` (a ship's bridge, a pilot's head) and `pov`
  looks out from `<name>.sight`; `"from": "hood.bridge"` or `"sabre.pilot"` says it in the plan's own words.
- An `ots` with no `to` looks down the bow, and the view travels with the ship. One at a ship 14 km off wants a
  long lens and room behind the man (`"lens": 135, "dist": 3.5`), and she is still a speck: shoot her through an
  optic (`pov`) when she has to be read. Aim at a point on her surface (`"look": "prinz_eugen.rear"`), never at
  her bare name: her middle is inside the hull, and her own turret then stands in front of it.
- From a cockpit the `ots` camera and its aim are both bolted to the airframe, so the other aircraft slides
  across the windscreen as the two manoeuvre, which is what the pilot sees. `"aim": "target"` follows him instead.
- An `impact` stands off by the calibre and by the target's length: 1.7 m from a tank's plate, about 45 m from a
  battleship struck by a 38 cm shell, where the frame holds the strike and the structure round it.
- A `top` of two forces turns the map so the line between them lies across the frame, the shot's own subject at
  the left (`"side": "right"` puts it at the right). North is up only when `"az": 0` says so.
- A `top` or `wide` of two forces kilometres apart shows two specks: label them (`references/graphics.md`), and
  tell the fight in the shots that stay with one machine.
- A slow move on a ship or an aircraft rides with it, and is paced against the sea and the sky it carries along,
  so it reads as the same slow push it is on land.

## 6. Events: the gun beat

A shot fired is the style's unit of action, and it is always the same chain: the gun recoils, the hull rocks, a
flash lights it for two frames, the round travels, the armour sparks, the target jolts. `build.py` keys that chain
on the frame the narration puts it.

| Event | Fields |
|---|---|
| `fire` | `gun` (the subject that fires), `target` (a subject, one of its points, or a world point [x, y, z]), `calibre` mm (scales flash, recoil, rock), `v` m/s (850), `shell` (the shot that rides behind the round: time slows over it), `off` [x, y, z] metres from the point so three rounds make three holes, `miss` [x, y, z] metres off the target (earth is thrown up; over a sea, a column of water), `hit: false` for no strike, `round: false` for the gun firing with no round drawn |
| | more on `fire`: `muzzle` and `barrel` for a further gun on the same subject (`"hood.muzzle2"`, `"hood_barrel2"`), `body` for what rocks; `brake` true or false, the side jets of a muzzle brake (guns under 130 mm have one unless told); `recoil` metres, `rock` (a multiple of the hull's kick), `light` watts of the flash; `smoke`, the muzzle smoke and dust against the usual amount (0.4 for a gunsight that has to see its own round land, 0 for none) |
| `hit` | `target`, `from`, `macro` (the slow-motion close-up of it), `result: "bounce"` |
| `burst` | `gun`, `target`, `dur`, `rate` a second (10): tracers |
| `blast` | `at` (a point or [x, y, z]), `size`: the fireball, metres across, there for four frames; its smoke swells to three and a half times that and is gone after `smoke` seconds (6) |
| `burn` | `at`, `dur`, `size` (each puff, metres: 2.4 is a tank, a ship's fire is 8-15): a smoke column from here on |
| `splash` | `at` (a point or [x, y, 0]), `off`, `calibre`: a shell falling in the sea, a column of water (ESTIMATE: 14 m high for an 88, 60 m for a 380) |

- A `fire` makes its own `hit` when the round arrives, unless the plan has a `hit` on that target within 6 s
  after it (or within one and a half times the real flight, for a ship's guns at 20 km): then the round is timed
  to that one.
- **The round of a `shell` shot lands in the shot after the ride,** inside its first second, never on the cut
  itself (a flash on a cut reads as a fault): key that hit with `"shot": "<the next shot>", "offset": 0.3`. The
  build says so when a ride ends with its round still in the air, or rides on after it has landed.
- The gun leads a moving target, and a `shell` shot looks down the round's own line, so the view holds steady
  however the target moves. A ship's round is the size of a man: the camera stands off by the calibre.
- **A real flight can be twenty seconds.** A round nobody rides still flies its whole real path, through every
  shot that looks that way, and arrives when it would have. The build names each gun whose rounds are in the air
  across several shots. Give those events `"round": false` (flash, recoil and smoke, no round drawn). The strike
  still lands when the round would have arrived: add `"hit": false` as well to key the fall of shot yourself,
  with `splash` or `hit`, where the film wants it.
- A sustained pillar of flame is a chain of `blast` events a few frames apart, each higher and larger. A magazine
  going up is that chain plus a `burn`.
- Guns fired or rounds landing within 0.3 s of each other shake the camera once: a salvo fired a turret at a
  time is one blow, not four added together.
- A strike that lands in real time while another strike's `macro` shot is still on the same target is kept out of
  the picture there: slowed time and real time never share a frame.
- The effects are timing-true stand-ins (flash, light, round, sparks, grey smoke puffs, columns of water) with
  markers where the finished film's smoke, dust, fire and spray attach (`references/blender-route.md`, section 6).
  Wakes and bow waves are not made: they come with the real water.

## 7. Spoken lines

```json
{"t": 42.95, "speaker": "panther.commander", "native": "Turm nach rechts!", "en": "Turret right!"}
```
- `speaker` is a point on a subject: the caption floats beside it. `native` is what is said, in the character's
  own language; `en` is the caption, one to six words.
- A line gets its `say` card by itself (`"caption": false` for none; `"side": "left"` or `"right"` to place it;
  `"x"` and `"y"`, 0-1 from the top left, fix the caption's centre by hand, as the AI route needs).
- `"file": "audio/lines/L02.wav"` when it is recorded; a file named `audio/lines/<id>.wav` is found by itself.
  `"fx": "radio"` band-passes it in the mix.
- Lines go in the narrator's pauses, and the mix refuses one that talks over him. The planner says so first: a
  `ROOM` note for each line spoken over the narration, with the pause it needs and the word it would follow
  ("needs a pause of 1.4 s after \"range\""). Move the line into a pause the reading already has (its `key`, `t`
  or `offset`), or give the user the pauses to leave in the recording. A test reading rarely has them: plan on,
  and tell the user which pauses the final recording needs.
- Lines are dramatisation: keep them to procedure (orders, range calls, a warning), never a quotation nobody
  recorded, and say so in the description.

## 8. The director's pass

Fill every `TODO`, then move cut points where the story needs it. What the reference films do:

- **Open on the action.** The first image is a vehicle, a face or a gun, with the narrator already speaking and
  the date slug typing on. Never a map or an overview first.
- **Both sides get a face and a name card,** the opponent with the same care as the protagonist.
- **State the geography once,** from above, with labels (`top`), then stay low.
- **Neighbours differ** in type, size or side. Three of one type in a row is flagged.
- **Suspense is an intercut of three things:** the muzzle, the eyes, the view through the sight.
- **The gun beat runs in order:** the hand on the control (`insert`), the muzzle (`muzzle`), the round in flight
  (`shell`), the strike (`impact`), the wide that shows the result (`wide` or `aftermath`).
- **Long takes are structural:** in a `land` film one shot over 8 s about every 46 s, on the geography or a
  connecting move. They are what lets the fast material make sense.
- **Every shot shows what the line names when it is named.**
- **Interiors are a large share** of every film: eyes, hands, the crew at their stations.

One duel beat, as a template (assembled from patterns that recur; about 28 s, the pace of the duel's peak):

| # | Shot | Type / move | Length | With it |
|---|---|---|---|---|
| 1 | Both forces in one high oblique frame | top / drift | 6-8 s | the narrator sets positions; labels |
| 2 | The vehicle, low three-quarter front | hero / track | 3 s | engine and tracks |
| 3 | The commander in the hatch | hatch / creep | 2.5 s | name card on first appearance |
| 4 | The gunner's eyes at the sight | eyes / lock | 1.5-2 s | an order in his language, floating caption |
| 5 | Through the sight, reticle on the target | pov / float | 2 s | a range call |
| 6 | The hand on the firing control | insert / lock | 1 s | |
| 7 | Down the muzzle | muzzle / lock | 1 s | the blast |
| 8 | Behind the round | shell / follow | 2-3 s | time slowed |
| 9 | The strike on the armour | impact / creep | 2 s | warm grade, slow motion |
| 10 | Inside the target: the crew's jolt | crew / lock | 2 s | a shouted line |
| 11 | The smoke column, the crew bailing out | aftermath / drift | 4-5 s | the narrator gives the consequence |

## 9. Reading the rhythm table

`plan_shots.py .` prints one row a measure: IN, OUT, or `--` for information, against the film's pace
(`references/style.md`, section 7).

- **Average or median shot OUT:** too many or too few cuts. Split a long shot on a phrase, or merge two.
- **A length bucket OUT:** the mix is off, usually too many 1-2 s shots in a row or no long take.
- **Takes over 8 s:** one is due about every 46 s (`land`) or 32 s (`ships`). Give it to the geography.
- **Moving camera, big moves:** about two in three and one in ten. Too many `lock` shots reads as a slideshow;
  too many big moves reads as a game trailer.
- **First word:** the narration starts inside the first second. Trim the voice-over's head if not.
- Problems under the table (a banned move, a shot under 0.6 s, a card with no time before the cut) are fixed
  before the build; the run ends with exit 2 while a `TODO` is left.

OUT is a question, not an order. A deliberately long take or a quiet minute can stand: say why in the report.

## 10. A shot no template can say

Write it by hand in `scripts/<name>_cams.py`; `build.py` uses it in place of the template:

```python
def cams(ctx, T):                    # ctx: the scene's subjects and points; T: each shot's (f0, f1)
    return [S("A07", *T["A07"], 35, look="panther.mid", pos=(12, -8, 1.4), pos2=(9, -6, 1.6))]
```
`S(...)` is the cinematic skill's camera line (`$CINE/scripts/camrig.py`). Its checks run on hand-written shots too.

## 11. Trailers and Shorts

- **Trailer** (39-55 s, pace `trailer`): cut two to three times faster than the film, average shot 1.3-2.3 s,
  from the film's own strongest shots, with character lines in the original language, closing on one spoken
  line. Hard cuts.
- **Short** (47-59 s, 9:16, pace `short`): the film's scenes re-framed tall. The three Shorts sampled carry no
  burned-in captions. Advice, not measured: keep the subject in the middle third, keep cards inside the safe
  area, and open on the strike or the face, not the wide.

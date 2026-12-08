# The style, measured

What a film in this style looks, moves, cuts and sounds like. Read it before the first plan, and again before
judging a look sheet or a draft.

Contents: 1 basis · 2 format · 3 picture · 4 colour by theatre · 5 what is on screen · 6 camera · 7 cut ·
8 effects · 9 sound · 10 what breaks the style · 11 what the numbers cannot see · 12 measuring a film

## 1. Basis

Ten of the channel's films (2019 to November 2026), five trailers and three Shorts were measured frame by frame:
2,185 shots. "The reference" below means the five films of December 2025 to November 2026 (1,265 shots): a tank
duel, an island defence, a carrier raid, a jet dogfight and a night battle between capital ships. Their numbers are
in `scripts/yhstyle/reference.json`, and every tool reads its targets from that file.

Each statement carries how it is known:
- **[M]** measured from the frames, the sound or the caption files
- **[O]** seen in about a thousand frames reviewed by eye
- **[S]** from the studio's own published interviews
- **ESTIMATE** a translation into Blender, composed to those frames: a place to start, to be judged by eye

The cut detector was checked by hand: 13 of 14 real cuts found, one false cut on a muzzle flash. Shot counts are
good to about 10 %.

The reference films are rendered in real time in Unreal Engine 5, with motion-captured digital humans and museum-grade
vehicle models [S]. This skill reaches for the same picture in Blender with EEVEE, or with AI video clips. The
style is used for original films under the user's own brand: nothing of the channel's (characters, footage, key
art, logo, name) goes into a film.

## 2. Format

| | Value | Basis |
|---|---|---|
| Frame | 16:9, full frame, no bars. A Short is 9:16 | [M] |
| Frame rate | 25 fps, every frame new (0.7-3.5 % repeated frames) | [M] |
| Size | the channel publishes 2160p; this skill renders 1920x1080 unless `--uhd` | [M], choice |
| Film | 11-20 minutes, 7-11 chapters of 1.5-2 minutes | [M] |
| Sequence | one engagement, 25-150 s: this skill's own unit, the size of one chapter | choice |
| Trailer | 39-55 s | [M] |
| Short | 47-59 s | [M], three Shorts from 2022-23 |
| Transitions | hard cuts. A dissolve only into an epilogue photo card | [O] |

## 3. Picture

Low-key and contrasty: the films are darker than they feel [M]. `look_check.py` and `style_check.py` hold a film
to these bands.

| Measure (share of full white) | Reference films | Night |
|---|---|---|
| Median brightness | 16.7-35.1 % | 12-17 % |
| Darkest 5 % of the picture | 1.3-6.5 %: real blacks, not lifted | the same |
| Brightest 5 % starts at | 48.3-79.8 %: highlights held back, skies rarely clip | lower |
| Saturation (mean) | 0.31-0.65 | |
| Shadow tint | near neutral: Lab a -0.4 to +2.2, b -4.3 to -0.6 | |

Rendering character [O]: soft bounced light, haze that washes out the far treeline, shallow focus on close-ups and
deep focus on wides, motion blur on tracks and fast ground, bloom on fire and muzzle flashes. No letterbox, no
visible grain, no heavy vignette.

Lighting [O]:
- Day exteriors: bright overcast or a low golden sun, haze separating foreground, middle and distance.
- Interiors: near-black with a teal cast, hard slits of light from vision blocks and hatches, one small warm lamp.
  A stripe of light across the eyes is the standard close-up, and the eyes always carry a catchlight.
- Night: blue moonlight with warm accents from flashes, fires and lamps.
- The land and island films start in daylight and end at dusk or among fires.

## 4. Colour by theatre

One hue family carries each film: 56-90 % of the coloured pixels sit in it [M]. Blacks stay neutral, the colour
lives in the mid-tones, and the complementary colour is saved for accents: fire orange in the blue films, cool sky
and steel in the warm ones.

| Theatre | Family measured | Median brightness | Look preset (ESTIMATE) |
|---|---|---|---|
| Tanks, summer | warm earth tones 90 %, read as khaki and olive | 26 % | `land_overcast`, `land_golden` |
| Island defence | warm 57 %, cool 42 %: a teal and orange split | 29 % | `sea_day` |
| Carrier and bombers | cool 75 % | 35 % | `sea_day` |
| Jets | cool 56 %, the least saturated | 22 % | `air_day` |
| Capital ships, arctic night | cool 80 %, the most saturated | 17 % | `arctic_night` |
| Ships at dawn or under cloud | not in the sample: composed on the cool family | 20-32 % (the preset's own aim) | `sea_dawn` (a sun 6 degrees up), `sea_overcast` |
| Night air, fires at dusk | (2024 night film: 12 %) | 12-17 % | `night`, `dusk_fires` |

A preset sets the sun, the sky, the haze, the exposure and the AgX look (`scripts/yhstyle/config.py`, `LOOKS`).
`film.json` `"look_overrides"` changes any of them for one film: the sun's bearing and height nearly always need
it, because they depend on which way the set faces.

## 5. What is on screen [O]

- **The machines are the stars.** Accurate, heavily weathered models: chipped paint, rust streaks, dust, tactical
  numbers, stowage. Tracks throw mud, suspension works, guns recoil. Interiors are fully built (breech, sights,
  cranks, gauges), because a large share of each film is shot inside them.
- **People.** Realistic faces matched to archive photographs, which appear on the name card beside the 3D face.
  Skin with pores, stubble and grime. Nearly everyone wears headgear. Uniform and kit do the storytelling.
- **Acting.** Restrained and professional: squinting through optics, short orders, glances, hands working
  controls. Tension sits in brows and jaw. Hands on cranks, levers and triggers are everywhere.
- **Places.** Each battle gets its own specific place, not a generic field, with dense foreground foliage or
  rubble for slow camera moves to slide past.
- **Machine points of view.** Gunsight, vision slit, binoculars, radar scope, a camera that rides the shell, and a
  slow-motion close-up of the hit on the armour with a warm single-colour grade.

## 6. Camera

Heavy and slow, like the machines.

- About two shots in three move; about one in ten is a big travelling move [M, hand check of 32 shots].
- The typical move is a creep: the picture drifts 1.1-2.3 % of the frame width a second, 4-9 % across a shot [M].
- Whole-picture motion reads 27-45 % of shots as locked and 12-26 % as fast or shaking [M]. The measure cannot see
  a push-in and reads a fast subject as a fast camera, so these two are guides.
- No whip pans, crash zooms, snap zooms or spins. Shake comes only as a short burst on a shot fired or a hit.
- Lenses (ESTIMATE from perspective and blur): wides 24-35 mm, mediums about 50 mm, close-ups 85 mm and longer.
  Hero shots of a vehicle sit at track or deck height.

The shot types, the moves and the gun beat are in `references/shots.md`.

## 7. Cut

Pace follows the weapon [M]. Every row is in `reference.json` and `plan_shots.py` checks a plan against its own.

| Pace | Average shot | Median | Under 1 s | 1-2 s | 2-4 s | 4-8 s | Over 8 s | Cuts in a minute |
|---|---|---|---|---|---|---|---|---|
| `land` (tanks, island, carrier) | 4.14 s | 3.28 s | 4 % | 16 % | 39 % | 32 % | 9 % | 9-19, peak 23, quietest 6 |
| `jets` | 2.77 s | 2.20 s | 9 % | 34 % | 38 % | 17 % | 1 % | 17-30, peak 33, quietest 13 |
| `ships` | 5.21 s | 4.02 s | 2 % | 10 % | 37 % | 34 % | 17 % | 8-15, peak 16, quietest 5 |
| `trailer` | 1.57 s | 1.28 s | 35 % | 44 % | 18 % | 2 % | 1 % | 25-46 over the trailer |
| `short` | 3.00 s | 2.00 s | 11 % | 34 % | 36 % | 11 % | 7 % | 12-26 over the Short |

- **Steady, not spiky.** In the tank film nearly every minute holds 11-18 cuts, with one spike to 23 in the duel.
- **Long takes are structural.** In `land` films a shot over 8 s arrives about every 46 s and these shots hold a
  quarter of the runtime (every 32 s and 39 % for `ships`). They are the geography shots and the connecting moves
  that let the fast material make sense. The longest run 20-25 s.
- **A sequence is not a film.** One engagement sits anywhere between a quiet minute and the duel's peak, so the
  planner holds a sequence to the spread of the films' minutes, not to their average.
- Almost no shot is under 0.6 s: it cannot be read.

## 8. Effects [O]

Physical and grounded: muzzle blast with a dust kick, tracers, a visible round with a hot trail in the shell
shots, sparks and fragments on impact, tall columns of black smoke that double as landmarks, fire with embers,
shell splashes, bow waves and spray. No stylised energy effects, speed lines or graphic overlays on the action.

## 9. Sound [M]

| Measure | Reference films | This skill |
|---|---|---|
| Loudness | -11.6 to -9.8 LUFS | -12 LUFS (`--lufs -14` for a gentler master) |
| True peak | 0.0 to +0.9 dBTP: at full scale and over | -2 dBTP |
| Loudness range | 3.4-5.5 LU | reported; a guide under three minutes |
| Silence | no 0.5 s under -40 dB in any film | the same: the mix refuses one |
| Stereo | side signal about 15 dB under the centre: nearly mono | voice centred, music and effects wide |
| Narration | 180-201 words a minute while speaking, 79-85 % of the runtime, first word inside the first second | the narrator's own pace is kept |
| Character lines | 15-32 a film, in the character's own language | recorded lines only |

The channel masters 2-4 dB hotter than the level YouTube plays at, with peaks an AAC encode clips. The films made
here sit just under that range with a real ceiling. The balance and the tools are in `references/sound.md`.

## 10. What breaks the style

- Transition effects between shots: whip pans, wipes, glitch cuts, dissolves between scenes.
- A fixed subtitle bar, word-by-word captions or animated type.
- Cartoon proportions, stepped animation, exaggerated acting.
- Letterbox bars, bright even exposure, or strong colour everywhere.
- A flat animated map as the main way to explain positions (the films use a high view of the 3D scene, labelled).
- A presenter on camera, a first-person narrator, or an intro before the story starts.
- Silence.
- Opening on a map or an overview: the first image is the action (a vehicle, a face, a gun).

## 11. What the numbers cannot see

- **Taste.** A film can sit inside every band and still be dull. Watch a draft against a reference film.
- **Camera movement.** The motion measure is a guide (section 6).
- **Music.** Only its level and spectrum were measured, not what it plays.
- **Lenses, focus and light set-ups** are read from the picture, not known.
- **The typeface** is identified by eye as Montserrat.
- Five films define the bands. A film that sits just outside one is a question, not a fault.

## 12. Measuring a film

```bash
python3 -I $YH/scripts/style_check.py out/<film>.mp4 --project . --json out/checks/style.json
```
It measures the finished film the way the reference films were measured and prints one row a measure: IN, OUT, or
`--` for information. The five reference films read IN on every judged row with the same tool. To measure another
film as a new reference: `scripts/measure/video_stats.py`, then `scripts/measure/build_reference.py`.

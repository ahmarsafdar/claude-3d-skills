# The style, measured (zack-d reference)

The machine-readable form of every number here is `$ZD/scripts/zdstyle/config.py`; the per-video ranges
that `style_check.py` judges against are in `$ZD/scripts/tests/data/style_bands.json`. Numbers are
**measured** unless marked **ESTIMATE** (judged from frames) or **CHOICE** (an engineering default).
Source: 42 of the channel's 4,214 Shorts, measured 2026-11-22 (research project `~/ZackDFilmsStyle`,
bible https://claude.ai/artifact/Ho5NSNdGAXrT61JJQR4Yme).

Contents: 0 evidence · 1 summary · 2 identity · 3 principles · 4 camera · 5 easing · 6 scene construction ·
7 colour · 8 transitions · 9 timing · 13 presets · per-family mix

## 0. Evidence base and method

| What | How |
|---|---|
| Catalog | `ref/shorts_tab.tsv`: 4,214 Shorts, median 14 M views (p10 5.7 M, p90 40 M), 82.2 B views in total. Long-form tab: 12 videos (not analysed) |
| Sample | 42 Shorts: the 15 newest (16-21 Nov 2026), 14 most viewed (2024-25), 13 spread evenly over the catalog (Jul 2023 to Sep 2026). `ref/selection.tsv` |
| Shots, camera | Per-frame Lucas-Kanade tracking + RANSAC similarity transform at 360x640, caption band masked (static text otherwise wins the vote and reads as "camera still"). `scripts/analyze_video.py`, `scripts/shots.py` |
| Easing | Normalised progress of one move fitted to linear, ease-in/out families and a free cubic Bezier. `scripts/curves.py`, `ref/curves/*.json` |
| Captions | Band 70-88 % of the height, white-with-dark-edge mask, OCR (tesseract), 1,037 phrases. `scripts/captions.py` |
| Audio | ffmpeg EBU R128, YouTube ASR word onsets, YIN pitch. `scripts/audio.py` |
| Colour | Lab statistics every 10th frame, 12-cluster k-means over all frames. `scripts/stats.py` |
| Checks | Cut detector hand-checked on the 9/11 Short at 10 fps; whips spot-checked on the Etch A Sketch Short |

Limits: the channel's tools are not public. Third-party tutorials name Blender (with Character
Creator / iClone, Mixamo, Sketchfab assets and ElevenLabs voices), but none are from the channel
itself, so no tool is claimed here. The cut detector merges a whip that hides a cut with one
continuous fast move: both count as one "whip" transition (they look the same on screen).

## 1. Channel animation style summary

Vertical 3D CG Shorts, **1080x1920 at 29.97 fps, 25-45 s (median 31.7 s)**, one idea told by a
narrator at **~173 words per minute** with burned-in captions. Two families share one toolkit:

- **Explainers** (how it works, how to, the body): one continuous camera that flies to the
  detail: pushes in, fades casings see-through, goes macro, pulls back to reveal. Often on a
  **sky-blue void**. In 2024 a whole Short could be **one 31 s take** (How Stitches Work).
- **Stories** (true events, legends, fiction): simple sets and stylised-realistic characters,
  a camera that **never stops**, and transitions made of **motion blur** about every 2 s.

Constant in both: the Tahoma Bold caption at 76.6-79.5 % of the height in 2-3 word phrases;
bright mid-key colour with saturated emissive accents; annotation graphics living in the 3D space;
the brand mark on in-world props. Shots got shorter over time: median **2.7 s (2024) → 3.0 s (2025)
→ 2.0 s (2026)**.

## 2. Visual identity breakdown

**Recurring (seen across 2024-2026):**
- Clean, noise-free CG; soft studio light; no grain, no lens dirt, no vignette (corner/centre L* 0.98).
- Strong motion blur on fast moves; streaks about half the frame-to-frame step (ESTIMATE: 180° shutter).
- Shallow depth of field on close and macro shots (ESTIMATE f/2-2.8 equivalents).
- The **void**: a seamless sky-blue backdrop, saturated at the top of the picture and paler at the
  bottom (2024 `#49B0FF` → `#A2DEFF`), flatter and paler in 2026 (`#7CBBDA` → `#84C0DB`). 14 % of
  sampled frames, much higher in explainers.
- Stylised-realistic humans: smooth skin, big readable expressions (mouth wide open, eyes wide),
  plain wardrobe with the brand on it; realistic hands in macro; furred animals.
- Graphics in the 3D space (they parallax with the camera): direction arrows (cyan `#28B0E4`),
  glow outlines (green), red X marks, red target rings, number counters ("19,687 ft"), a glowing
  path line, a travelling yellow pulse, a red pain/impact glow (`#E15351`).
- 2D post layers: captions, radial speed lines, a circular soft-edged "thought" inset, whole-frame
  tints (red smoke/danger grade, mean `#935350`; yellow flashback).
- Brand placement in nearly every Short: wordmark on shirts, jumpsuits, armour, signs, flags,
  product labels, tyre sidewalls; the "D" logo on round parts (knobs, cloaks). **Use your own mark.**

**One-off choices (not style rules):** the "DO NOT ATTEMPT" header on the saw Short; the globe
with a flag pin and red X; the green target beam in the skydive Short.

## 3. Animation principles (the rules the measurements imply)

1. **The camera never stops.** 1 static shot in 388 tracked shots. Holds are 2-6 frames, and after
   a crash-in the camera keeps drifting back (x0.99 per frame ≈ −0.30 ln/s).
2. **Moves are defined in picture space.** Magnification grows at a steady *log* rate (Stitches:
   0.20-0.23 ln/s for 3 s), so the dolly distance shrinks exponentially, not linearly.
3. **Push in to explain, pull out to reveal.** Push-ins are the most common move (26 %); pull-outs
   (19 %) carry consequences and endings (the Stitches take ends on a 16x pull-back).
4. **Transitions are motion, not edits.** 71 % of transitions are fast moves whose blur hides the
   change of shot; the content switches at the blur peak.
5. **Emphasis is light and transparency, not scale.** Highlights flash (2-frame rise, 3-frame hold,
   4-frame fall); casings fade to see-through in 8 frames; arrows pop in 2-3 frames.
6. **Everything is timed to the voice.** A caption every 0.8 s, a transition every ~2 s, clips
   retimed in the edit to land on the words.

## 4. Camera language

| Move | Share of shots | Median rate | Median shot length | Profile (most common first) | When it is used |
|---|---|---|---|---|---|
| Push in | 26 % | 0.34 ln/s (x1.40 per second), total x2.2 | 2.4 s | decelerating 36 %, accelerating 23 %, in-out 23 %, constant 18 % | introduce the subject, go inside it, land on the detail the line names; crash-in on the hook |
| Pull out | 19 % | 0.32 ln/s, total x0.40 | 2.5 s | decelerating 44 %, accelerating 29 % | reveal the consequence, the scale, the ending |
| Tilt down / up | 16.5 % / 11 % | 0.18 frame-widths/s | 2.5 s | decelerating, then accelerating | follow falls, pours, towers, bodies top to toe |
| Pan right / left | 15 % / 12 % | 0.19 frame-widths/s | 2.2 s | decelerating, then accelerating | follow lateral action, travel between parts of a mechanism, orbit a character (with parallax) |
| Static | 0.3 % | — | — | — | almost never |

Rates are picture-space: "ln/s" is natural-log magnification per second; "frame-widths/s" is how
far the picture slides. Accelerating shots are departures into a whip; decelerating shots are
arrivals from one.

Framing and lenses (ESTIMATE from perspective): 16-24 mm full-frame equivalents for top-down falls,
establishing shots and character close-ups (visible wide-angle stretch); 35-50 mm for hands and
macro; subject centred or on the vertical centre line; key action above 72 % of the height (the
caption owns 76-80 %). Extreme angles carry scale: straight down for falls, straight up for towers,
over-the-shoulder POV for pointing and doing.

**Camera distance from the framing** (exact for the engine's camera: 36 mm sensor on the long side, so the
1080-wide frame is 20.25 mm across): the picture is `W = dist × 20.25 / lens` wide at the target, so
**`dist = W × lens / 20.25`**. Choose W from what the line names, at real scale in metres: a face 0.3 m, head
and shoulders 0.5-0.6 m, a full standing body about 1.1 m wide (the frame is then 1.9 m tall), a hand 0.25 m,
a phone 0.15 m, a coin, pill or small magnet 0.03-0.06 m. A crash-in multiplies the magnification by 2.73,
so start it at 2.73 × the W it lands on.

**Depth of field scales with the subject** (CHOICE): f/2-2.8 is for human-scale framing (W 0.5-2 m). The sharp
depth as a share of the picture goes with f-number × W, whatever the lens, so keep **`fstop × W (m) ≈ 1-3`**:
f/2.8 at a 1 m frame, f/28 at 10 cm, f/60-90 at 3 cm (Blender takes any f-number); lower it for a stronger
macro blur. A whole scene scaled down by k with the f-number times k renders the same picture.

## 5. Movement and easing rules

Measured presets (each fitted to one real move; `$ZD/scripts/zdstyle/easing.py`):

| Preset | Source shot | Magnitude | Frames | Easing | Fit (progress RMSE) |
|---|---|---|---|---|---|
| `crash_in` | 9/11 Short f2-24 | x2.73 | 18 | Bezier (0.186, 0.353, 0.501, 1.076) ≈ out-quad, overshoots 0.5 % and lands moving back into the settle drift; velocity τ = 0.14 s. Before anything that doesn't drift back, the same fit with y2 1.0 (`crash_in_rest`, lands at rest; fit 0.023) | 0.002 |
| `settle_drift` | 9/11 f497-511 | −0.30 ln/s | rest of shot | linear | — |
| `glide_push` | Stitches f0-125 | x2.17 | 125 | Bezier (0.503, 0.513, 0.766, 1.0): steady, soft landing | 0.004 |
| `macro_push` | Stitches f215-660 | x4.21 | 445 | Bezier (0.653, 0.029, 0.317, 0.868) ≈ in-out cubic | 0.004 |
| `reveal_pull` | Stitches f712-929 | x0.063 (16x back) | 217 | Bezier (0.175, 0.0, 0.139, 0.952): fast start, still moving at the end | 0.005 |
| `whip_depart` | 9/11 f476-487 | x3.63 | 11 | in-quad (velocity grows linearly to the cut) | 0.021 |
| `whip_arrive` | whip analysis (234 whips) | to the framing | 11 | out-quad | — |
| `tilt_settle` | 9/11 f454-474 | 0.47 frame-widths | 20 | Bezier (0.685, 0.371, 0.637, 1.0) | 0.023 |

**After a move slows, the camera keeps going the same way** (measured 2026-11-29, `scripts/measure/after_move.py`:
the per-frame scale once a move's speed stays under a quarter of its peak, to the shot's end, 4 frames or more):
- after a pull-out: 23 of 35 keep drifting back (median 0.094 ln/s), 1 is still, 2 creep back in (the 9/11 Short's
  jump-cut montage, 5 noisy frames), and 9 turn round fast, which is a whip (8) or a cut (1) starting, not a creep;
- after a push-in: 26 of 52 keep going in (median 0.100 ln/s), 9 are still, 9 creep back, 8 turn round fast;
- during pans and tilts the zoom goes either way: 44 % in, 43 % out of 208.
The engine's filler drift follows this: the way the last move went, at 0.03 ln/s (engine.md §2).

Effect timing (Etch A Sketch Short, colour-mask coverage per frame):

| Effect | Measured | Engine |
|---|---|---|
| Highlight flash (yellow `#FCFC18`) | rise 2 frames, hold ~3, fall ~4 (f140 → f148) | `fx.highlight_pulse`: 2 / 3 / 4, the fall at 0.30 / 0.12 / 0.04 of the peak (a linear fall stays saturated) |
| Casing x-ray fade | red coverage 0.242 → 0.209 → 0.141 → 0.040 → 0 over f32-40 (accelerating) | `fx.xray_fade`: 8 frames, in-quad |
| Travelling glow along a wire | f84-117, pulse colour `#FCFC3D` | `fx.glow_travel` |
| Direction arrow pop (cyan `#28B0E4`) | 0 → 3.2 % of the frame in 2 frames | `fx.arrow`: 3 frames, out-back |

Object motion follows the same grammar: actions read in one beat (a fall, a jab, a flip) with
anticipation in the pose and a hold on the result; physics where it matters (falls, splashes,
debris), cartoon emphasis only in the face.

## 6. Scene construction methodology

**Explainer (void) scene, back to front**
1. World: the void, seen by camera rays only; lighting sees a neutral soft environment, so the
   blue never tints the subject.
2. Studio lights: big warm key ~40° off axis and above, fill at ~45 % on the other side, rim behind
   (ESTIMATE). Exposure so an 18 % grey reads L* ≈ 50 (frame mean L* median 53.6).
3. Subject: product or body part, centred, readable silhouette.
4. Hidden layer: the internals, revealed by fading the casing (x-ray) as the camera enters.
5. Annotation layer: emissive arrows, outlines, travelling pulses, in 3D space.
6. Camera rig: target-driven, keyed every frame.
7. Post: captions, retime to the voice, music and dense sound design.

**Story scene**
1. Set: a simple, readable environment (room, street, desert, pool), few props, daylight.
2. Characters: rigged, stylised-realistic, branded wardrobe; big expressions on key lines.
3. Props with the brand; FX (smoke, debris, splashes, particles).
4. Grade per beat: neutral, red danger, yellow flashback.
5. Camera: whip chains between setups; crash-ins on reveals.
6. Post as above, plus 2D speed lines and thought insets where needed.

Rendered vs composited: geometry, arrows, outlines, glows and pulses are in the render (they hold
perspective and parallax); captions, insets, speed lines and frame tints are post. Clips are
**retimed in the edit without frame blending**: exact duplicate frames appear in 24 of 42 Shorts
at regular intervals (every 5-6 frames = 83 % speed, every 20-21 = 95 %), so renders are made at
fixed animation lengths and stretched to fit the narration.

## 7. Colour and lighting rules

| Measure (frame means over 42 Shorts) | p25 | median | p75 |
|---|---|---|---|
| L* (lightness) | 45.2 | 53.6 | 61.1 |
| L* standard deviation (contrast) | 16.9 | 18.3 | 21.1 |
| Chroma C* | 16.1 | 21.3 | 25.5 |
| HSV saturation | 0.32 | 0.42 | 0.48 |

Palette (12-cluster k-means, share of all pixels): `#191617` 12.9 %, `#DAD2CC` 11.9 %,
`#BF8D6B` skin 11.4 %, `#53A6D4` sky 11.1 %, `#8D8887` 10.6 %, `#474A46` 10.5 %, `#91C6DF` pale sky
9.9 %, `#6E4232` 7.9 %, `#1F3157` 4.7 %, `#CA4E30` 3.4 %, `#3D66BC` 3.0 %, `#81AB47` 2.6 %.

Rules: mid-key and bright; neutral greys and skin carry most of the frame; one saturated accent per
beat (sky blue, red-orange, green, royal blue); emissives are pure and clipped (yellow `#FCFC18`
renders at full saturation, so the view transform is a plain sRGB "Standard", not AgX/Filmic:
ESTIMATE). Danger beats grade the whole frame red; flashbacks yellow.

## 8. Transition system

| Transition | Share | Anatomy |
|---|---|---|
| Whip / fast move | 71.4 % | sharpness falls for 11 frames (IQR 7-20), the new shot starts at the blur peak (median +0.5 frames, IQR −2 to +2.75), sharpness recovers in 11 frames (IQR 6-20); 18 frames under half sharpness. Push, pan, tilt or orbit; the incoming shot lands on its framing |
| Hard cut | 16.0 % | often straight into a crash-in |
| Jump cut | 7.8 % | time-lapse montage: the camera keeps its slow move while the content jumps every 11 frames (crowd moves, sign flips 2002 → 2003 → 2004) |
| Dissolve | 4.8 % | 3-8 frames (typically 6), between places or times |
| Push-through x-ray | (inside whips) | the camera flies at a casing that fades see-through in 8 frames and continues inside |

Transitions are **not** locked to caption changes (25.7 % fall within 0.1 s of one, against
22.9 % at random times): cuts follow the action and the sentence, not each phrase. No whoosh
is locked to whips: the sound design is dense everywhere (2-8 kHz bursts are as strong at random
times as at transitions).

## 9. Animation timing guide

| Item | Value |
|---|---|
| Frame rate | 29.97 fps (30000/1001); keys per frame |
| Short length | median 31.7 s (p10 25.2, p90 45.3), script 69-124 words (median 86.5) |
| Time between transitions (2026) | p10 0.60 s, p25 1.14 s, median 2.00 s, p75 3.36 s, p90 6.25 s |
| Same, 2024 / 2025 | median 2.67 s / 3.00 s |
| Whip | 11 frames in + 11 frames out, cut at the peak |
| Crash-in | 18 frames, then drift |
| Micro-hold | 2-6 frames |
| Highlight | 2 / 3 / 4 frames |
| X-ray fade | 8 frames |
| Dissolve | 6 frames (3-8) |
| Montage jump cut | every 11 frames |
| Caption phrase | 1-4 words (median 3), 0.8 s (p10 0.40, p90 1.27), shown ~2 frames before the word; at most 820 px wide (widest 813 px of ink, median box 461) |
| Narration | 173 wpm (p10 153, p90 185); word-onset gaps p90 0.64 s: almost no pauses |
| Loudness | measured −11.3 LUFS median (−8.3 to −13.0), LRA 2.0 LU, true peak often above 0 dBTP (overs) |

## 13. Animation preset library

See section 5 for camera presets and effect timings. Defaults when a plan gives no numbers
(`scripts/zdstyle/timing.py default_beats`, used by build.py): push x exp(0.34 x seconds), pull x exp(−0.32 x seconds),
pan/tilt 0.19 / 0.18 frame-widths per second (in-out sine), orbit 12° per shot, otherwise a slow
0.03 ln/s drift (CHOICE), which also fills a shot's leftover frames: since 2026-11-29 it goes the way the shot's last
move went and eases in from its speed (§5, after a move slows; engine.md §2). Caption phrases from `timing.caption_phrases` (3 words, 0.8 s, sentence case,
no punctuation, ~2 frames ahead of the word, a phrase wider than 820 px split by `timing.fit_width`).

## Per-family transition mix (2026 uploads)

Split by title (how / why / what ... = explainer; a person's event = story; a heuristic, 13 and 7 Shorts):

| Family | Shot median | p25-p75 | whip | cut | jump cut | dissolve |
|---|---|---|---|---|---|---|
| Explainer | 2.0 s | 1.17-3.65 s | 77 % | 19 % | 3 % | 1 % |
| Story | 2.1 s | 1.08-3.30 s | 73 % | 8 % | 9 % | 9 % |

Pacing is the same; stories use dissolves and jump cuts for time passing, explainers hard cuts between steps.

# Measuring (zack-d reference)

The tools that measured the reference Shorts, for two jobs: checking your own render or final against the
style (`style_check.py`, step 8 of the workflow), and measuring a new reference Short (a fresh upload, a
format change) to update the numbers.

Contents: 1 the tools · 2 checking your film · 3 measuring a new reference · 4 traps

## 1. The tools ($ZD/scripts/measure, run with $ZPY -I)

| Tool | Gives |
|---|---|
| `analyze_video.py VIDEO OUT.npz` | per frame at 360x640: frame difference, histogram distance, LK+RANSAC similarity (scale, rotation, centre shift, inlier share; caption band 70-88 % masked), phase correlation, sharpness and an 8x4 sharpness grid, caption-band white bbox, 36x64 thumbnails; every 10th frame Lab stats and pixel samples. ~13 s for 50 s of video |
| `shots.py NPZ --json OUT --print` | transitions (cut, jumpcut, dissolve, whip) and per-shot motion: move type, zoom/pan totals and rates, velocity thirds, blur share, duplicate frames |
| `curves.py NPZ A B --comp zoom\|x\|y` | one move's per-frame curve between frames A and B (duplicates dropped) fitted to linear, ease families and a free cubic Bezier |
| `after_move.py [REF] --json OUT` | what the camera does once a push-in or pull-out slows: keeps going, still, turns round slowly or fast, per shot, and the zoom during pans and tilts (REF holds `analysis/*.npz` and `shots/*.json`; the filler drift's direction, style.md §5) |
| `captions.py VIDEO OUT.json --crops DIR` | caption phrases: start/end, OCR text, word count, box, glyph height |
| `audio.py VIDEO CAPTIONS.json3\|- OUT.json --spec PNG` | integrated LUFS, LRA, true peak, level percentiles, YIN pitch, 2-8 kHz onsets, word timing from YouTube ASR json3 |
| `strip.py VIDEO OUT.png 10 20 30-40 --step 2 --w 120 --cols 10` | a labelled tile sheet of chosen frames, for looking |

## 2. Checking your film

```
$ZPY -I $ZD/scripts/style_check.py PROJECT/out/Film.mp4 --captions PROJECT/plan/captions.json \
    --words PROJECT/plan/words.json --keep PROJECT/checks/style [--era 2026|all] [--json OUT]
```
It prints IN/OUT per metric against the p10-p90 range of the reference Shorts (2026 by default: 20 Shorts)
and fixed specs (caption top 1470 and centre 540, widest caption ≤ 820 px, static shots ≤ 5 %, true peak
≤ −1 dBTP). About one
reference Short in five sits outside any one range, so a lone OUT is common; read OUTs that cluster:
- pacing OUT (shot median, transitions per 10 s, whip share): re-cut the plan or check that whips really
  blur (motion blur on, shutter 0.5, whip ramps not shortened);
- blur share OUT low: moves too slow or motion blur off;
- look OUT: exposure (light energy) or a grade drifting from mid-key;
- caption OUT: finish.py settings changed, or the phrases are too long (re-run plan_shots / caption_phrases);
  `caption_w_max` OUT names the widest caption: split it (`timing.fit_widths` in the director pass) and finish
  again, no re-render;
- audio OUT: loudness target or a hot master.
To look closer: `strip.py` on the frames around a flagged moment, `curves.py` on a move.

## 3. Measuring a new reference Short

```
mkdir -p REF && cd REF
yt-dlp --no-update -f "bv*[height<=1920]+ba/b" --merge-output-format mp4 -o "%(id)s.%(ext)s" \
    --write-info-json --write-auto-subs --sub-langs en-orig --sub-format json3 URL
$ZPY -I $ZD/scripts/style_check.py ID.mp4 --era 2026 --keep . --json ID_style.json
```
Downloading is for analysis only. Ask before downloading in bulk; space requests out (`--sleep-requests 1
--sleep-subtitles 3 --sleep-interval 4`): YouTube bot-checks a Mac after a few hundred watch pages. For a
whole new reference set, measure 20+ Shorts, then rebuild the bands the same way style_bands.json was made
(per-video median of each metric, p10/p50/p90 across videos).

## 4. Traps (each cost a wrong number once)

- **Burned-in captions fool optical flow**: static text corners win the RANSAC vote and read as "camera
  still", and caption changes read as cuts. analyze_video.py masks the 70-88 % band; keep it masked.
- **Retimed clips**: exact duplicate frames (clips slowed 83-95 % in the edit) read as zero motion; curves.py
  drops them and rebuilds the time axis. 24 of 42 reference Shorts had them.
- **Dissolves keep the tracker linked**; per-frame differences miss them. shots.py finds them by the
  sharpness dip between two sharp, different frames plus a blend test.
- **Whips hide cuts**: a blur run whose two ends differ counts as one "whip" transition whether or not a
  cut sits inside; on screen they are the same thing.
- **Caption detection in busy white scenes** (white wires, stitches, powder) merges scenery into the text
  mask: coverage reads low and boxes tall. Use `--captions` with your own plan; OCR text decides what counts.
- **ffmpeg 9** removed `-vsync`; use `-fps_mode passthrough`.
- **CPU load**: run measurements one at a time under `nice -n 19 taskpolicy -b` while a film renders.

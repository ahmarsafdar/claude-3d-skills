# Sound

The voice comes first and everything is timed to it. Read this before asking for the audio, before the BGM
prompt, and before the mix.

Contents: 1 the order · 2 the rules · 3 the narration · 4 character lines · 5 the music prompt ·
6 the effects · 7 the mix · 8 reading the mix report · 9 what the reference sounds like

## 1. The order

1. The voice-over, then `transcribe.py`: word times, and `audio/voice.wav`.
2. The plan (`plan_shots.py`): cuts, events, lines and cards hang on the words.
3. The BGM prompt, as soon as the cut times are known (section 5). The user makes the track.
4. The character lines the user recorded, into `audio/lines/`.
5. The effects cue sheet and stem (`sfx_stem.py`).
6. The mix (`mix.py`), which ends with the cinematic skill's own check.
7. The user hears it in the Blender review, before any render.

## 2. The rules

The user's, and they hold for every film:

- **Audio first.** Nothing is planned before the voice-over is settled: the cuts follow the voice.
- **The BGM prompt every time,** with the Suno boxes pasted in the message.
- **Premium, licensed effects only.** Nothing is synthesised in code for a delivered film: no generated tones,
  noise bursts or drawn explosions. The tools here only place recordings.
- **Every effect is on the cue sheet** with its time, shot, file, source and licence (`out/sound_cues.md`).
- **Their library first.** A new download is proposed (file, source, size, licence) and waits for their OK.
- **Music about 14 dB under the voice while he talks, swelling in the pauses.**
- The user starts every generation themselves (music, voices, AI video). Write the prompt; they run it.

## 3. The narration

- The reference narrator speaks at 180-201 words a minute while speaking and covers 79-85 % of the runtime, in
  the present tense, with the first word inside the first second [M]. The user's narrator keeps their own pace:
  the plan follows the recording, not the other way round.
- A film's script length: minutes x 150-170 words. A 70 s sequence is about 180 words.
- ```bash
  $PY -I $YH/scripts/transcribe.py <their voice file> plan/words.json --script plan/script.txt [--cpu]
  ```
  Always pass the script: speech recognition mishears names, ranks and foreign places, and the plan's keys would
  not find them. Read the printed list: FIXED (the script's spelling taken), KEPT (the recording wins), EXTRA,
  INSERTED. Tell the user about every KEPT and EXTRA: they may be slips to record again. A number heard in
  digits where the script has it in words ("6" for "six") is the same word and is not listed. `--cpu` whenever a
  film is rendering.
- The gaps it prints (pauses over 0.6 s) are where character lines and action on sound alone go. A reading with
  no such gap has no room for a line: say so before the plan, and ask for the pauses in the recording.
- If the first word lands after the first second, trim the head of the recording.
- The mix sets the voice's level and nothing else: no EQ, no compression, no gate on a voice the user approved.

## 4. Character lines

- 15-32 short lines a film in the reference, each in the character's own language (German, Russian, Japanese,
  English), with an English caption floating beside the speaker [M, O].
- Lines are dramatisation. Keep them to procedure (an order, a range call, a warning) and say in the description
  that they are dramatised. Never put invented words in a real person's mouth as if recorded.
- Only recorded lines go in the film: `"file"` on the line, or `audio/lines/<id>.wav` (L01, L02 ... as
  `plan/lines.json` names them). A line without a recording is listed by the mix and left out. Ask the user how
  they want them voiced; they record or generate them.
- A line sits in a pause of the narration. The mix refuses one that talks over him or runs past the end, and
  the planner says so long before the mix: a `ROOM` note for each such line, with the pause it needs and the
  word it would follow. Move the line, or give the user that list of pauses to leave when they record.
- `"fx": "radio"` narrows a line to an intercom's band.

## 5. The music prompt

When the plan is timed:

```bash
python3 $CINE/scripts/bgm_beats.py --plan plan/beat_plan.json --voice audio/voice.wav --md audio/beats.md
```
Then write `audio/BGM_PROMPT.md` from `assets/bgm_prompt_war.md`, filling its slots from the plan's `feel` column
and `audio/beats.md`, and paste its three Suno boxes into the message as code blocks.

- The reference films' music was measured only for level and spectrum, never for what it plays. The template's
  instrumentation (low strings, brass, percussion, a held tension that swells) is an ESTIMATE of the genre, to be
  tuned to the theatre and the period with the user.
- Ask for a take a few seconds longer than the film that ends on a clean final hit, not a fade.
- One bed for a sequence; one a chapter for a film (`--music a.wav --music b.wav@71.5`). A bed that ends before
  the film does is reported, never looped: a loop's join is heard.
- If the user sends a track of their own, it is the film's music. Measure its tempo and shape, say it fits, and
  still give the prompt for a new take.

## 6. The effects

```bash
$PY -I $YH/scripts/sfx_stem.py . --draft       # audio/sfx_cues.json: one cue a keyed event, one bed a place
python3 $CINE/scripts/sfx_check.py files audio/sfx_licensed
$PY -I $YH/scripts/sfx_stem.py .               # audio/sfx_stem.wav and out/sound_cues.md
```
The draft gives every gun beat and fire its cue and every moving vehicle an engine bed, each with `"file":
"TODO"`. An effect earns its place with a story beat or something on screen: delete the rest, add what the
pictures need (a hatch, a shell casing, a turret motor, boots on rubble), then give each cue its file, its source
and its licence. The stem is not built while one is missing.

```json
{"t": 45.44, "what": "90 mm gun fires", "shot": "A15", "file": "audio/sfx_licensed/tank_cannon_03.wav",
 "source": "Library name, id 1234", "licence": "library licence, no credit needed", "db": 0, "pan": -0.2}
```

| Field | Means |
|---|---|
| `db` | the cue's loudness against the narrator, however hot its file is: at 0 its loudest 0.4 s is as loud as he is |
| `bed`, `t1` | a looping bed from `t` to `t1` (its steady level is what `db` sets) |
| `pan` | -1 left to +1 right: where the thing is in the frame |
| `align` | `"attack"` lands the sound's attack on `t` (the default: library files carry lead silence), `"start"` its first sample |
| `from`, `to` | a stretch of the file, seconds |
| `far` | metres away: quieter, duller, and late by the speed of sound |
| `fade_in`, `fade_out` | seconds |

Places to start (ESTIMATE, dB against the narrator): a main gun in a pause 0, a strike -2, a burst -3, an engine
bed -10, fire -16, the air of the place -22.

- **Something always sounds.** The reference films have no half second under -40 dB. One bed for the air of the
  place (wind, a distant battle, the sea) runs under everything, and the mix refuses a silence.
- **Repeats differ.** Three identical cannon shots sound like one sample played three times: vary the file, the
  level and the pan. The tool warns.
- **Sync on the frame.** A gun's attack lands on its event's frame; a distant gun arrives late, on purpose.
- The reference's weight sits in 60-250 Hz (engines, guns, the low end of the score) with a restrained top end.

## 7. The mix

```bash
$PY -I $YH/scripts/mix.py . --music audio/<bed>.wav[@start] [--lufs -14]
```
Every level is set against V, the narrator's median loudness while he speaks, in the measure the cinematic
skill's `sfx_check.py` reads (EBU R128 momentary loudness), so that check passes by construction.

| Stem | Level |
|---|---|
| Bed | V-6 in his pauses; V-14 under his words; 4 dB more out of 400 Hz-4 kHz under him; never within 8 dB of his words for 0.3 s |
| Effects | a cue marked 0 dB peaks at V; under words the stem drops 6 dB; where it would still sit within 4 dB of his words for 0.3 s it is held clear |
| Lines | V-1.5; the bed and the effects duck under them as under him |
| Master | -12 LUFS, true peak -2 dBTP in the delivered AAC (the WAV is held 0.8 dB lower) |

- The reference masters at -9.8 to -11.6 LUFS with peaks at full scale and over, which YouTube turns down and an
  AAC encode clips. -12 with a real ceiling sits just under that range. `film.json` `"lufs"` and `"true_peak"`
  change one film, and `--lufs -14` is the gentler master: what YouTube plays at, with more punch left in the
  guns.
- Mastering takes the lightest path that reaches the target: one gain; gain into a limiter; and only when the
  limiter alone would cost more than 1.5 dB of loudness, a dynamic pass first (it says so, and suggests
  `--lufs -14`).
- It writes `audio/mix.wav` (exactly the film's length), the three stems as mixed, and `out/mix_report.json`.

## 8. Reading the mix report

The run ends `MIX NOT CLEAN` with exit 2 while a `FIX:` line is left (the files are written all the same).

| What it says | What to do |
|---|---|
| `FIX: no music from 61.0 to 69.7 s` | the bed ends early or starts late: a longer take, or a second `--music file@start` |
| `FIX: nothing sounds from ... (under -40 dB ...)` | a silence: the place's air bed is missing there |
| `FIX: line L02 (...) talks over the narrator's ...` | move the line into a pause, or shorten it |
| `FIX: line L03 runs to ... past the film's end` | move it earlier |
| `FIX: the narration runs ... and the film ...` | the plan's `end` is shorter than the voice-over: set it and plan again |
| `FIX: sfx comes within N dB of the voice at ...` | the cinematic skill's check (MASK): move the cue into a pause or lower its `db` |
| `FIX: digital silence at ...` | that check's DEAD-AIR: nothing at all for 0.3 s |
| a cue held N dB under his words | a note: it was pulled down to keep him clear. Move it, or keep it |
| `lines: 2 of 3 placed` | one has no recording yet |
| that check's `loudness ..., not -14` | the cinematic skill's own target; this film's is in `film.json` |
| the mix had to be squeezed about N dB | the target is hot for this material: `--lufs -14` keeps more punch |
| loudness range | judged for films of three minutes and more; a short piece reads narrower |

After the encode, `finish.py verify` holds the delivered file to the target within 0.6 LU and the true peak
within 0.2 dB, with no silence.

## 9. What the reference sounds like [M]

| | Reference films |
|---|---|
| Loudness | -9.8 to -11.6 LUFS (five trailers -10.3 to -12.5) |
| Loudness range | 3.4-5.5 LU: heavily compressed |
| True peak | 0.0 to +0.9 dBTP |
| Silence | none: no 0.5 s under -40 dB |
| Stereo | side about 15 dB under the centre |
| Balance (one tank film, mean level) | 20-60 Hz -28.7 dB, 60-250 Hz -16.3, 250 Hz-2 kHz -19.6, 2-6 kHz -28.5, 6-16 kHz -31.7 |

Read together: a dense, centre-heavy, bass-warm mix with continuous sound under a fast narrator.

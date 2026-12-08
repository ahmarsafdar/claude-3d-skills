# [Title]: background music prompt

<!-- Fill the [slots] from plan/SHOTS.md (the feel column), audio/beats.md (bgm_beats.py) and plan/events.json (the
shots fired). Save as audio/BGM_PROMPT.md and paste the three Suno boxes into the message as code blocks too.
The reference films' music was measured for level and spectrum only, never for what it plays: the instruments,
tempo and key below are an ESTIMATE of the genre, to tune with the user to the theatre and the period. -->

[If they sent a track: name it, its measured tempo, key and length, its shape (where it builds, dips, peaks), say
whether it fits, and that it is what the film uses; this prompt is for a new take of their own.]

The arc, from the plan's feelings: [the weight of the machines arriving; the opponent, waiting; the plan; the
approach, held breath; the shots; what was left; the man, years later].

Aim for about **[film length + 3 s, m:ss]** (the film is [m:ss.s]). I fit the take to the cut so its last hit lands
on the last shot, hold it about 14 dB under the narrator while he speaks and let it swell in his pauses, mix it
with the effects and bring the film to -12 LUFS.

What this music does: it is an underscore, not a tune. It holds tension under a fast narrator, leaves the middle
of the spectrum to his voice, puts its weight low (60-250 Hz, with the engines and the guns), and marks two or
three moments only: the first shot fired, the deciding strike, the end. The guns themselves are sound effects.

## Suno (Custom mode, Instrumental on)

**Style of Music**

```
Instrumental cinematic war documentary underscore, [84] BPM, [D minor], low string ostinato in cellos and basses, sustained low brass, deep orchestral bass drum and taiko, high string tension harmonics, [theatre colour: see below], sparse piano for the ending; starts with a heavy restrained pulse, tightens into held-breath suspense, one hard orchestral hit, a short driving passage, then a solemn quiet ending on one final hit; dark, grounded, serious, wide and clean mix, leaves room for narration, no melody lead, no vocals
```

| Theatre | [theatre colour] | Tempo to start from |
|---|---|---|
| tanks, land | grinding low brass swells, metallic anvil accents | 80-90 BPM |
| island, carrier | wide low brass, rolling timpani, a distant snare | 84-96 BPM |
| capital ships, night | very slow sub pulses, low brass clusters, long drones | 60-72 BPM |
| jets, air | a tight synth pulse under the strings, faster ostinato | 110-126 BPM |
| night, fires | sparse drones, bowed metal, a single low piano note | 60-76 BPM |

**Exclude styles**

```
vocals, lyrics, choir singing words, rap, EDM, dubstep, trap, electric guitar solo, synthwave, lo-fi, pop, happy, heroic fanfare, comedy, upbeat
```

**Lyrics box** (section tags only, no words)

```
[Intro: low drone, a slow heavy bass-drum pulse, cellos enter with a restrained ostinato, [the machines arriving]]
[Verse: ostinato steady, low brass swells underneath, quiet enough for narration, [the opponent, the plan]]
[Pre-Chorus: high string harmonics, the pulse tightens, everything held back, [the approach]]
[Chorus: one hard orchestral hit, driving low strings and drums for a few bars, brass stabs, [the shots]]
[Bridge: the drive falls away to a single held note and a slow drum, [what was left]]
[Outro: sparse piano over low strings, solemn, one final soft hit, clean ending, no fade]
[End]
```

## Timed version (ElevenLabs Music, or any tool that takes timestamps; length [m:ss])

```
Instrumental cinematic war documentary underscore, [BPM] BPM, [key]: low string ostinato, sustained low brass, deep bass drum and taiko, high string harmonics, sparse piano at the end. No vocals, no melody lead.
0:00-[t] Arrival: low drone and a slow heavy pulse, cellos enter, restrained, under narration.
[t]-[t] The opponent and the plan: ostinato steady, low brass swells, a small lift at [the pause at m:ss].
[t]-[t] The approach: high string harmonics, the pulse tightens, held breath, almost nothing at [the pause before the shot].
[t]-[t] The shots: one hard hit at [the first shot fired, m:ss.s], driving strings and drums, a second hit at [the deciding strike, m:ss.s].
[t]-[t] What was left: the drive falls away to one held note and a slow drum.
[t]-[end] The epilogue: sparse piano over low strings, solemn, ending on one clean final hit at [the end, m:ss.s].
```

## Short version (prompt boxes with a small limit)

```
Dark cinematic war documentary underscore, [BPM] BPM, [key], low string ostinato, low brass, deep drums; restrained tension, one hard hit, solemn piano ending, no vocals.
```

## Picking a take

- Make three or four takes and pick one that ends on a clean final hit, not a fade.
- Pick the one that stays out of the narrator's way: no lead melody in the middle of the range.
- WAV if the tool offers it; MP3 at 320 kbps is fine.
- Send me the file and I fit and mix it.

[For a film of several chapters: one take a chapter, all in the same key and with the same instruments, each
ending on a held note so the next can enter under it. List each chapter's length and arc.]

## Film beats, for reference

Length [m:ss.s] ([N] shots, hard cuts). Shots fired at [m:ss.s, m:ss.s ...]; the deciding strike at [m:ss.s].

| Section | Shots | Feel |
|---|---|---|
| [0:00.0-0:10.3] | [A01-A03] | [from the plan's feel column] |

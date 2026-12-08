# <Film>: background music prompt

<One paragraph: the series sound this keeps (the earlier episodes' tempo, key and instruments, measured from their
track), and this film's arc in a few words, section by section.>

Aim for about **<length + 3 s>** (the film is <length>). I fit the take to the cut by whole bars so its last hit
lands on the last shot, duck it about 14 dB under the voice so it swells in the pauses, mix it with the effects and
bring the film to −14 LUFS.

## Suno (Custom mode, Instrumental on)

**Style of Music**

```
Instrumental <score type> for <the film's kind and audience>, <BPM> BPM, <key>, <4-7 instruments>, <the mood arc in
a few words: starts ..., turns ..., building to ...>, clean cinematic mix, no vocals
```

**Exclude styles**

```
vocals, choir, lyrics, <genres that would fight this film: EDM, dubstep, trap, distorted guitar, lo-fi, ...>
```

**Lyrics box** (section tags only, no words)

```
[Intro: <the first section's sound: what plays, the feeling, what's held back>]
[Verse: ...]
[Pre-Chorus: ...]
[Chorus: ...]
[Bridge: ...]
[Final Chorus: ...]
[Outro: one final button hit, clean ending]
[End]
```

## Timed version (ElevenLabs Music, or any tool that takes timestamps; length <m:ss>)

```
Instrumental <score type>, <BPM> BPM, <key>: <instruments>. No vocals.
<m:ss>-<m:ss> <section name>: <what the music does>; <a hit at m:ss>.
...
<m:ss>-<m:ss> <the last section>: <...>, ending on one clean final hit.
```

## Short version (prompt boxes with a small limit)

```
<One sentence: score type, BPM, key, 3-4 instruments, the arc, no vocals.>
```

## Picking a take

- Make three or four takes, and pick one that ends on a clean final hit, not a fade.
- WAV if the tool offers it; MP3 at 320 kbps is fine.
- Send me the file and I fit, duck and mix it.

## Film beats, for reference

<From bgm_beats.py: the length, the sections, the pauses in the narration, the hits, and the film-beats table.>

---

How to fill it (delete this part from the file you give the user):
- Sections: one line per `bgm_beats.py` section, 8-30 s each. Name each by what the music does, not by the story
  ("bouncy pizzicato groove kicks in"), and put hits on the whip-ins and the key reveals.
- Series: keep the earlier episodes' tempo, key and instruments unless the user asks for a new sound. The invention
  series is about 108 BPM in D major: pizzicato strings, marimba, glockenspiel, light drums, brass swells.
- An underscore: "leaves room for narration", no busy lead melody, nothing that competes with the voice.
- Premium: name real instruments and "clean cinematic mix"; avoid "lo-fi", "8-bit" and "retro synth" unless the
  look asks for them.
- The Suno style box takes up to about 1,000 characters; keep the short version under 200.
- Higgsfield also offers Suno and ElevenLabs Music (exact duration). It costs credits: generate there only if the
  user asks.

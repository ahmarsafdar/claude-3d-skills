# Story, script and title (zack-d reference)

How the reference Shorts are written, measured on 42 transcripts and 4,214 titles. Use it to write a script
when the user has none, to check a script they give, and to plan which picture goes under which line.

Contents: 1 length and pace · 2 hooks · 3 body · 4 endings · 5 picture under the words · 6 titles ·
7 topics · 8 checklist

## 1. Length and pace

- 69-124 words (median 86.5), read at 153-185 words a minute (median 173): 24-46 s, median 31.7 s.
- Almost no pauses: the gap between word onsets is under 0.64 s 90 % of the time.
- Word budget for a target length: words ≈ seconds × 2.9 (30 s ≈ 87 words; 45 s ≈ 130).
- Sentences are short and concrete: one action or one fact each.

## 2. Hooks: the first sentence

Four shapes cover the sample. The first sentence is the most visual moment or the strongest claim; there is
no intro, no "hey guys", no title card, no channel name.

| Shape | Template (paraphrase, not a quote) | Seen in |
|---|---|---|
| Hypothetical + misconception | If you [do the thing], most people think / you might think [wrong belief], but [the twist]. | 2023-25 explainers (splinters, saws, armour, water slide, toenail island) |
| In medias res | [He/She] + a vivid past-tense action at the climax; the next sentence starts "You see," to give the backstory. | 2025-26 stories (sinkhole, skydive, skeletons, 9/11 impostor) |
| Imperative procedure | Start mid-process in the second person: "Put the [thing] in the [place], then [next step]." | 2025-26 how-tos (knife from milk, hand whistle, finger gun, chopsticks) |
| Mechanism in the present tense | "When you [act], it [moves part], which [does next thing]." | how-it-works (Etch A Sketch, bookshelf door, corked bat, toothbrush) |

## 3. Body

- One sentence per step, 1-3 shots per sentence; each sentence names one thing the viewer can see.
- Connectors that recur: "You see," (backstory), "Now," "Then," "But," "Meaning," "well,", "which".
- Numbers are concrete and spoken ("more than 20,000 feet", "in less than 5 milliseconds").
- Stories run in time order after the hook; explainers run cause → effect.

## 4. Endings

The payoff or the irony in one line, then stop. No call to action, no "subscribe", no outro. Shapes:
"…meaning [the twist in plain words]", "…giving you a [result] that actually works", a final reversal
("…his last task was to replace himself"), or the practical last step of a how-to.

## 5. The picture under the words

| Line does | Picture | Engine |
|---|---|---|
| Hook | the most dramatic frame, crash-in on the subject | `["crash_in"]` then `["drift"]` |
| Names a part or a place | the camera lands on it as it is said | whip arrival onto it; push in |
| Explains a mechanism | fly through the casing, highlight the moving part, arrow for direction | `xray_fade`, `highlight_pulse`, `arrow`, `glow_travel` |
| Danger, pain, impact | red grade, crash-in, motion blur | red key light / grade; `crash_in` |
| Time passes | jump-cut montage every 11 frames, or a 6-frame dissolve | `transition_in: "jumpcut"` / `"dissolve"` |
| Consequence, scale, ending | pull out to reveal | `["pull", 0.4, …]` or the reveal pull |
| A number | a counter or label in 3D space near the subject | text object with emission |

## 6. Titles (4,214 titles)

- Title Case, a median of 7 words (5-8), ending with ONE emoji. Closing emoji in the newest 1,500:
  😮 28 %, 🤔 23 %, 😨 12 %, 😱 6.5 %, 🤨 5.6 %, 😢 3.9 %, 🤯 3.1 %. 🤔 for how/why explainers, 😱 😨 for
  danger and stories, 😮 for surprising facts, 🤨 for doubtful claims, 😢 for sad stories.
- Shapes (median views, all / newest 1,500): "How X Works" 12 M / 8.6 M; "How To X" 13 M / 9.7 M;
  "Why X" 14 M / 10 M; "What Happens If / What Is" 15 M / 12 M; "Can/Could X?" 15 M / 9.4 M;
  "He/She [did]" 12 M / 9.8 M; "The [thing]" 14 M / 10 M. No shape is a clear winner; the topic is.
- Fiction is labelled "(fiction)" in the title.

## 7. Topics

The most viewed Shorts in the sample are the body (How Stitches Work 255 M, splinters 216 M, blood vessels
157 M, blown veins 138 M), hidden safety mechanisms (saws that stop for fingers 120 M), survival how-tos
(car trunk 105 M, water slide 110 M) and "could X?" what-ifs (ancient armour vs bullets 157 M, toenail
island 140 M). The channel has covered a great deal: before calling a topic new, search YouTube for
"zack d films <topic>" as well as reading its Shorts tab (the tab pages to about 4,200 entries and a name
search still finds Shorts it misses).

## 8. Checklist for a script

- [ ] 69-124 words; read aloud at ~173 wpm it lands at 24-46 s
- [ ] the first sentence is one of the four hook shapes and is a picture
- [ ] every sentence names something visible; no abstract filler
- [ ] facts checked (keep a source per number in the project's plan folder)
- [ ] the last line is the payoff; nothing after it
- [ ] title: Title Case, ~7 words, one closing emoji; "(fiction)" if it is

# Story: script, sources, titles, packaging

Read this before writing or judging a script, and again when writing the YouTube text.

Contents: 1 what a film is · 2 the four kinds · 3 the script's shape · 4 the narration's numbers ·
5 how the sentences are written · 6 sources · 7 titles · 8 packaging · 9 the user's brand

## 1. What a film is

One real engagement, told as a documentary thriller: named people on both sides, the machines they fought in,
what each could and could not see, and what the deciding shot did. It has been the same since the channel's first
film: one engagement a film, named individuals, a narrator, the machine's point of view. A campaign, a biography
or a "top ten" is not this format.

A good subject has: two named adversaries (or crews), a place that can be built, a deciding moment that lasts
seconds, a reason it went the way it did (a plan, a mistake, a new weapon), and sources good enough to defend
every sentence.

## 2. The four kinds

| Kind | Length | Use it for |
|---|---|---|
| `sequence` | 25-150 s | one engagement or one chapter: the unit this skill builds first, and a complete short film on its own |
| `film` | 11-20 min, 7-11 chapters | the full form: several sequences with an opening, an epilogue and an exit |
| `trailer` | 39-55 s | the film's strongest shots cut two to three times faster |
| `short` | 47-59 s, 9:16 | one beat of the film re-framed tall |

A film is built a chapter at a time: each chapter is its own project, planned, built, approved and delivered as
a sequence, and `join_chapters.py` joins the delivered chapters into the film. A full film is weeks of work and
many hours of rendering: say so when the user asks for one, and offer the opening sequence first.

## 3. The script's shape [M, O]

1. **Cold open.** The narration starts inside the first second, over the first image, with no logo and no
   introduction. The first sentences give the date, the place, the named protagonists and the stakes. The date
   slug types on at the same time.
2. **Both sides get names.** The opponent is introduced with the same care as the protagonist.
3. **Chapters** of a minute and a half to two minutes, each with a short headline: who, a strong verb, whom.
4. **Present tense** through the action.
5. **Epilogue in the past tense:** what happened to the people afterwards, over real photographs with credits.
6. **Exit:** one spoken line that points to another film.

A sequence of about 70 s, as in `assets/example/script.txt`:

| Beat | Words | What it does |
|---|---|---|
| Date, place, the forces, the threat | 25-30 | the cold open |
| The opponent, named, and what he has just done | 20-25 | he is dangerous, and a person |
| The protagonist's machine and commander, and the plan | 40-45 | the new thing, and what they intend |
| The approach: what the gunner sees | 25 | suspense: eyes, sight, muzzle |
| The shots, in short sentences | 25 | the gun beat |
| The witness or the consequence | 25 | why we know, or what it changed |
| The epilogue, past tense | 20 | the person, years later |

## 4. The narration's numbers [M]

| Measure | Reference |
|---|---|
| Pace while speaking | 180-201 words a minute |
| Pace over the runtime | 148-170 words a minute |
| Share of the runtime under narration | 79-85 % (it was about 90 % in 2021-22: the rest now goes to character lines and action on sound alone) |
| First word | 0.04-0.96 s |
| Sentence length | 13-14 words on average; one in ten over about 23 |
| Pauses of 4 s or more | none in three of four films |
| Character lines | 15-32 a film |

Script length: runtime in minutes x 150-170 words. 70 s is about 180 words; 16:40 is about 2,650.

Leave room. A script that fills every second has no place for a spoken order or for the half second of
silence-under-engine before the gun fires. Aim for narration over 80-85 % of the runtime.

## 5. How the sentences are written

- **Every sentence is something the camera can show.** "The Panther's commander has already struck" is a shot;
  "tensions were high" is not.
- **Names, ranks, designations and numbers, exactly.** "A ninety millimeter gun", "the 3rd Armored Division",
  "March 6th, 1945". Spell numbers the way the narrator will say them.
- **Short sentences at the gun beat.** "Smoyer fires on the move. The first round hits. He fires again, and
  again." Longer ones for geography and consequence.
- **Third person, present tense, no opinion.** The narrator reports; he does not say "incredibly" or "little did
  they know".
- **No question hook, no "in this video", no recap.** The story starts in the first second and ends on the
  epilogue.
- **What each side knows.** The best beats turn on what a commander can and cannot see: say it, and the camera
  has an over-the-shoulder shot.
- **Non-graphic.** The films show burning machines and crews bailing out, not wounds. This is the bar of the
  user's history films too: it keeps a film monetisable.

## 6. Sources

A film like this is watched by people who know the subject. One wrong road wheel, date or unit number is what
they will write about.

- `plan/sources.md` holds every claim in the script, as the script says it, with its source and a confidence.
  `assets/example/sources.md` is a filled one.
- Two independent sources for anything the film hangs on. Where they disagree, say what each says, and write the
  script so it holds either way (the example leaves out an age two sources give differently).
- A witness's own account is marked as that: "the gunner's account".
- **When the sources cannot be read** (no web access, nobody to ask): the file's first lines say so ("written
  from memory on <date>, nothing checked yet"), each row's source is "memory", and the confidence says how sure
  the memory is, not how good a source. That script is a draft. Checking it against real sources is the first
  thing the report asks of the user, and nothing is published before it.
- What is dramatised is listed: spoken lines, a street plan drawn as a sketch, anything shown that no source
  describes.
- Show the user the script with its sources and the disputed points, and wait for their OK before they record.
- The description carries the source list, as the reference films' descriptions do.

## 7. Titles [M]

- Median 34 characters, about six words.
- The formula: **"When [force] [strong verb] [force]"** (81 % of the channel's 2025 films, 53 % of 2026), with
  "How ..." as the alternative. The commonest verbs across the catalogue: fought, attacked, battled, hunted, sank,
  saved.
- Forces are named by their machine or their nickname, not by a unit number: "When a Pershing Met a Panther at
  Cologne".
- Give five options with the script. No emoji, no capitals for emphasis, no question.

## 8. Packaging

- **Thumbnail [O]:** rendered key art with no text: the hero vehicle in three-quarter view, the antagonist
  behind it, warm against cool. Render it from the film's own scene as a still.
- **Description:** `assets/youtube_template.md`: a present-tense synopsis naming the date, the place and the
  people; the source list; chapter timestamps for a film; the credits the licences require; the note on what is
  dramatised.
- **Chapters:** a film's chapter headlines become its YouTube chapters.
- **Trailer:** the reference publishes one four to six days before the film.

## 9. The user's brand

The style is a way of telling and filming, and it is used for original films. Never copy the channel's
characters, thumbnails, footage, logo, end screen or name into a film, a title or a description, and do not
describe a film as theirs or as made with their tools. The description template carries the user's own links
and no engine trademark notice (these films are made in Blender or with AI video).

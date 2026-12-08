# Graphics: the card kit

One consistent kit in one geometric typeface, laid over the picture as transparent frames by `overlay.py`. Read
this when writing the `cards` of `plan/shot_list.json`, and before judging `out/overlay_sheet.jpg`.

Contents: 1 the rules · 2 the cards · 3 timing · 4 typeface and ink · 5 photographs · 6 optics · 7 commands ·
8 what the kit never does

## 1. The rules [O]

- Graphics inform, they never decorate: a date, a name, a figure, a spoken line, a label on a thing.
- Capitals throughout. Heavy for names and titles, medium for speech, light for details.
- No boxes behind type (a readout label is the one exception). Off-white on a dark picture, near-black on a
  bright one.
- Cards fade on and off over the picture, or type on. Nothing bounces, slides or scales.
- A spoken line floats beside its speaker. It is not a subtitle bar.
- Every named person gets a name card on first appearance, on both sides. Every new machine gets a spec card.

## 2. The cards

Sizes are shares of the frame height, measured from 1080p frames [M] unless marked ESTIMATE.

| Kind | When | Look and placement | Fields |
|---|---|---|---|
| `slug` | the first seconds, and at jumps in time | two or three lines of bold capitals typed on letter by letter (22 letters a second, ESTIMATE); upper left, 10 % in from the edge; capital height 2.5 % | `lines`, `"at": "top"` centres it in open sky |
| `name` | a person's first appearance | name in heavy capitals (3.0 %), then rank, role, unit in light capitals (1.7 %); left third; with a `portrait`, the archive photograph in black and white beside the 3D face, 22 % of the frame width | `name`, `lines`, `portrait` + `credit`, `side`, `y` |
| `spec` | a machine's, weapon's or shell type's first appearance | a small category line, a bold title (2.4 %, ESTIMATE), a short list of figures; in clear space, right by default | `category`, `title`, `lines`, `side`, `y` |
| `say` | each spoken line | white capitals, medium weight, no box, one to six words on one or two centred lines; beside the speaker at 60-75 % of the height; capital height 2.6 % | made from the plan's `lines`; `text`, `speaker`, `side` |
| `label` | during manoeuvres | a floating label on a tracked point with a leader line (2.0 %, ESTIMATE); `"box": true` for a readout on a dark plate | `text`, `at` (a point: `"panther.top"`), `box`, `rise`, `ink`; `x`, `y` on the AI route |
| `optic` | every `pov` shot | the mask of the view through a sight, slit, binoculars, scope or periscope, with a plain reticle | made from the plan's `pov` shots; `optic`, `reticle`, `image` |
| `photo` | the epilogue; archive inserts | a real photograph, half the frame wide, off-centre, over a slow aerial, with a strip inside its lower edge naming the person and the credit; `"full": true` fills the frame with a slow push | `image`, `credit`, `caption`, `grey`, `full`, `push`, `side` |

The tactical overview is not a card: it is a `top` shot of the 3D scene with `label` cards on the units. The
films use that in place of a flat map.

A label floats `rise` above its point, as a share of the frame's height (0.07); a negative `rise` hangs it below,
which keeps the labels of two ships in company apart. `"side": "left"` or `"right"` and `"y"` (0-1 from the top)
move a name or a spec card off whatever it would cover.

## 3. Timing

A card starts on its `key` (a word, `"word@time"` or seconds) or on its `shot`, plus `offset`.

| Kind | Stays up (ESTIMATE) |
|---|---|
| `slug` | 4.6 s |
| `name` | 4.2 s |
| `spec` | 5.0 s |
| `photo` | 7.0 s |
| `label` | 3.0 s, or the whole shot when it names a `shot` |
| `say` | the line's length, at least 1.2 s |
| `optic` | the whole shot |

- `"dur": 3.5` sets it; `"to": "word"` ends it on a word.
- A card belongs to the shot it starts on and leaves at the cut. `"cross": true` lets it run across cuts (the
  slug always may).
- A name, spec or photo card with under 2 s before the cut is a problem: start it earlier or lengthen the shot.
- Cards fade in over 6 frames and out over 8 (ESTIMATE); captions cut on and off with the line.

## 4. Typeface and ink

- The typeface is visually consistent with **Montserrat** (identified by eye, not confirmed), free under the SIL
  Open Font License. `overlay.py` looks in `~/Library/Fonts`, `/Library/Fonts` and the system's supplemental
  fonts.
- On this Mac every weight the kit uses is installed. Light came on 7 December 2026, with the user's OK, from the
  designer's repository (github.com/JulietaUla/Montserrat, `fonts/ttf`): version 9.000, the same build as the
  other weights. On a Mac without a weight, the tool names it once and the next in its list stands in (Regular
  for Light); ask the user before downloading it.
- Ink is read from the picture under the card when frames exist (`--bg`, default `renders/final`, then the look
  stills): off-white (244, 242, 236) on dark, near-black (16, 16, 16) on bright. A card's own
  `"ink": "light"` or `"dark"` wins, and `--ink` forces all of them.
- Off-white type carries a soft dark halo (30 %, ESTIMATE) so it holds over a busy picture.

## 5. Photographs

A portrait on a name card or a photograph on an epilogue card is somebody's property and somebody's face.

- Use only photographs the user supplied or approved, each with its holder and licence in `plan/sources.md` and
  `assets/CREDITS.md`. Public-domain archive images (national archives, official war photographs) are the safe
  ground; a press photograph is not.
- `"credit"` is required: `overlay.py --check` stops without it, and the credit is drawn in the card's strip.
- Without a cleared photograph the name card stands on its own. That is a complete card.
- A portrait is shown in black and white (`"grey": false` keeps a photo card in colour).

## 6. Optics

A `pov` shot gets its mask by itself: `"optic": "sight"` (the default), `"slit"`, `"binoculars"`, `"scope"` or
`"periscope"`. `"reflector"` is a fighter's gunsight: no mask and no magnification, a ring and a dot of amber
light on the glass. The reticle drawn is a neutral one, an ESTIMATE that stands for "a gunsight". For a film
where the audience will know the real sight, draw the true reticle as a transparent PNG and give the card
`"image"`. `"reticle": false` leaves the mask alone.

## 7. Commands

```bash
$PY -I $YH/scripts/overlay.py . --check                 # the cards' problems, nothing written
$PY -I $YH/scripts/overlay.py . --preview               # each card on its shot: out/overlay_sheet.jpg
$PY -I $YH/scripts/overlay.py . [--frames 1-400]        # renders/overlay/ov_####.png, one a film frame
```
- Run `build.py` first: it writes `plan/tracks.json`, where each caption's speaker and each label's point sit on
  screen frame by frame. After the plan changes, build again or the labels have no track.
- On the AI route nothing is tracked: a line and a label carry `"x"` and `"y"` (0-1 from the top left), placed by
  hand on a still of the clip (`references/ai-route.md`, section 9). They work on the Blender route too, for a
  caption or a label that should stay put.
- `--check` stops (exit 2) on a placeholder left in a card, a missing photograph or credit, text outside the safe
  area, two cards on top of each other, a caption with no room, and a label whose point never shows.
- Look at the preview sheet before the user does: a card over a face, a caption on the wrong side of the
  speaker, type that is lost in the picture. `--check` tests the cards against each other and the safe area,
  not against the picture: a spec card lying on the machine it describes is found on the sheet, and moved with
  `side` or `y`.
- `finish.py encode` lays the overlay frames over the rendered frames (after the armour grade), so a change to
  the cards needs no re-render: run `overlay.py` and encode again.

## 8. What the kit never does

- A fixed subtitle bar, word-by-word captions, karaoke highlights or animated type.
- Lower-third banners with coloured bars, logos or icons.
- A flat animated map.
- More than one card of the same kind on screen, or a card over a face.
- The channel's own marks: its logo, its end screen, its game's card. A film made here carries the user's brand.

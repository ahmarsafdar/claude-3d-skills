# Frame-by-frame models (zack-d reference)

Six reference scenes taken apart frame by frame. Use them as models when a line of the script calls for
the same kind of shot: the numbers are what the engine's presets reproduce. Frames are at 29.97 fps.

**A. Crash-in opener** (She Pretended To Be A 9/11 Survivor, f0-26)

| Frames | Event | Measured |
|---|---|---|
| 0-1 | tail of an incoming zoom: aerial, radial blur | — |
| 2 | hard cut to the character, medium close-up, pointing | magnification x1.11 on the first frame |
| 2-20 | crash-in | x2.73 total; velocity decays with τ 0.14 s; first third 1.77, middle 1.02, last third 0.21 of mean speed |
| 20-24 | settle | — |
| 25-27 | whip to an over-the-shoulder view of the hand | blur run |

**B. Whip chain** (same Short, f428-519)

| Frames | Event | Measured |
|---|---|---|
| 428-440 | whip-pan off the character | up to 17 % of the frame width per frame, decelerating |
| 441-451 | push accelerates into blur | to x1.2 per frame |
| 452-453 | cut inside the blur | untrackable |
| 454-473 | tilt lands on the tower | 0.47 frame-widths in 20 frames, Bezier (0.685, 0.371, 0.637, 1.0) |
| 474-475 | 2-frame hold | — |
| 476-487 | push accelerates into the next whip | x3.63 in 11 frames, in-quad |
| 488-495 | blur peak, cut at 492 | — |
| 496-511 | crash arrival, then slow drift back | x1.33 on the first frame, then x0.99 per frame |
| 512-519 | tilt accelerates into the next whip | — |

**C. X-ray fly-through** (How An Etch A Sketch Works, f0-60): hand turns the knob (a yellow
curved arrow shows the direction) → the camera pushes at the knob → the red casing fades over
f32-40 (accelerating) → the camera continues down into the pulley and wire.

**D. Highlights** (same Short, f84-200): a yellow pulse runs along the wire (f84-117) → the
tip flashes yellow (rise f140-142, hold to f144, gone by f148) → cyan arrows pop at f166 (2 frames)
while the camera pulls back to show the slide direction.

**E. Macro one take** (How Stitches Work, all 929 frames, one shot)

| Frames | Beat | Measured |
|---|---|---|
| 0-125 | glide push | x2.17, 0.20-0.23 ln/s, soft landing |
| 125-215 | hold while the needle works | ±0.01 ln/s drift |
| 215-660 | macro push | x4.21, ease-in-out (peak 0.26 ln/s at f440); x9.0 overall |
| 660-712 | hold | — |
| 712-929 | reveal pull | x0.063: −0.88 ln/s in the first second, decaying; ends x0.56 of the opening framing |

**F. Time-jump montage** (9/11 Short, f556-624): the camera keeps a slow pan (−1.7 px per
frame at 360 wide) while jump cuts at f565, 576, 587, 598, 609 (every 11 frames) move the crowd and
flip the branded sign's year.

## How each maps to the engine

| Scene | Engine |
|---|---|
| A crash-in opener | `templates.hook_crash_in` (or a shot whose first beat is `["crash_in"]`, then `["drift", n]`) |
| B whip chain | `transition_in: "whip"` on the next shot: `whip_depart` closes this shot, `whip_arrive` opens the next |
| C x-ray fly-through | a push at the casing + `fx.xray_fade([casing], frame_when_the_camera_reaches_it)` |
| D highlights | `fx.glow_travel(wire, f0, f1)`, `fx.highlight_pulse(part, f)`, `fx.arrow(a, b, f)` |
| E macro one take | `templates.macro_one_take` (five beats; its `beats=` argument takes your own) |
| F time-jump montage | one shot with a slow move and `transition_in: "jumpcut"` shots of 11 frames each, props changed per cut |

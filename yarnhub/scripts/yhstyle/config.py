"""The numbers every tool shares (yarnhub skill). Measured values are read from reference.json (built from the films'
own frames and sound by measure/build_reference.py); anything judged by eye is marked ESTIMATE, as a place to start
rather than a fact. Pure Python, no bpy: the planner, the overlay, the mix and the Blender build all import it.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REF = json.load(open(os.path.join(HERE, "reference.json")))
PACE = REF["pace"]
BANDS = REF["bands"]
FIXED = REF["fixed"]

FPS = 25                                  # every film, trailer and Short measured (one trailer at 30)
# kind -> (width, height). The channel renders 2160p; 1080p is this skill's default because the render time is
# a quarter, and new_project.py --uhd doubles it.
FORMATS = {"sequence": (1920, 1080), "film": (1920, 1080), "trailer": (1920, 1080), "short": (1080, 1920)}
# the length each kind runs, seconds (films, trailers and Shorts measured; a sequence is this skill's own unit: one
# engagement, the size of one of the films' chapters or its 28 s duel beat)
LENGTHS = {"sequence": (25, 150), "film": (660, 1200), "trailer": (39, 56), "short": (45, 60)}
KIND_PACE = {"trailer": "trailer", "short": "short"}        # these two kinds have their own cutting targets
LEAD = 0.12                               # ESTIMATE: a cut sits this long before the first word of its phrase

# ---------------------------------------------------------------------------------------------------- shots
# The shot vocabulary (references/shots.md). lens in full-frame mm (ESTIMATE from perspective and blur: wides look
# like 24-35, mediums about 50, close-ups 85 and up). "moves" are the moves that suit the type, the first one the
# default. "needs" are the named points the subject must carry (references/blender-route.md, "Subjects and points").
SHOT_TYPES = {
    "hero":      dict(lens=28, moves=("track", "creep", "arc", "lock"), needs=(), fstop=None,
                      what="low three-quarter front of the vehicle, lens near track or deck height"),
    "muzzle":    dict(lens=65, moves=("lock", "creep"), needs=("muzzle",), fstop=None,
                      what="symmetrical frontal, the muzzle pointing at the lens"),
    "hatch":     dict(lens=85, moves=("creep", "lock", "arc"), needs=("commander",), fstop=2.8,
                      what="medium frontal of the commander in the hatch, background soft"),
    "ots":       dict(lens=40, moves=("creep", "drift", "lock"), needs=("commander",), fstop=4.0,
                      what="over the commander's shoulder, down the road at what he sees"),
    "eyes":      dict(lens=100, moves=("lock", "creep"), needs=("gunner",), fstop=2.0,
                      what="inside, the eyes at the sight in a slit of light"),
    "insert":    dict(lens=90, moves=("lock", "creep"), needs=(), fstop=2.8,
                      what="hands on a control, a gauge, ammunition: one small thing, close"),
    "crew":      dict(lens=35, moves=("lock", "creep"), needs=("commander",), fstop=2.8,
                      what="inside, the crew at their stations; a jolt when they are hit"),
    "pov":       dict(lens=120, moves=("float", "lock", "pan"), needs=("sight",), fstop=None,
                      what="through the machine: gunsight, vision slit, binoculars, scope (the overlay adds the optic)"),
    "shell":     dict(lens=24, moves=("follow",), needs=("muzzle",), fstop=None,
                      what="the camera rides behind the round, time slowed"),
    "impact":    dict(lens=100, moves=("lock", "creep"), needs=(), fstop=2.8,
                      what="the hit on the armour, very close, slow motion, warm single-colour grade"),
    "top":       dict(lens=35, moves=("drift", "rise", "lock", "crane"), needs=(), fstop=None,
                      what="top-down or high oblique of the whole fight: the geography, often with labels"),
    "wide":      dict(lens=28, moves=("drift", "creep", "rise", "lock"), needs=(), fstop=None,
                      what="the place and the forces in it, haze between the layers"),
    "track":     dict(lens=35, moves=("track", "ride"), needs=(), fstop=None,
                      what="low alongside the vehicle at its speed, tracks throwing mud"),
    "pass":      dict(lens=50, moves=("lock", "pan"), needs=(), fstop=None,
                      what="the vehicle passes a camera that stays put"),
    "connect":   dict(lens=28, moves=("fly", "crane"), needs=(), fstop=None,
                      what="one take from one adversary to the other, or from outside into the cockpit"),
    "aftermath": dict(lens=28, moves=("drift", "rise", "creep"), needs=(), fstop=None,
                      what="what the hit left: the smoke column, the crew bailing out; the epilogue's slow aerial"),
}
# move -> (class, what). The class is what the rhythm check counts: about 2 shots in 3 move, about 1 in 10 is big.
MOVES = {
    "lock":   ("still", "locked off; a short shake only on a shot fired or a hit"),
    "float":  ("still", "locked with a breath of drift: an optic held by hand"),
    "creep":  ("slow", "a slow push in (or pull back) toward what matters"),
    "drift":  ("slow", "a slow slide sideways past the foreground"),
    "arc":    ("slow", "a slow arc round the subject"),
    "rise":   ("slow", "a slow lift (or drop) that opens the view"),
    "pan":    ("slow", "a pan that follows the subject from a fixed spot"),
    "ride":   ("slow", "fixed to the vehicle with slight noise; the world streams past"),
    "track":  ("big", "travels with the vehicle at its speed"),
    "follow": ("big", "rides behind a projectile"),
    "crane":  ("big", "a long rise and travel that reveals the field"),
    "fly":    ("big", "a long connecting move from one subject to another"),
}
# What the style never does (references/style.md, "What breaks the style"): the planner refuses these moves.
BANNED_MOVES = ("whip", "crash", "crash-in", "snap-zoom", "dolly-zoom", "spin", "wipe", "glitch")
# Picture drift of a slow move, % of the frame width a second: the middle half of the slow-drift shots measured in
# the five current films (the hand check put the typical creep at 1.1-2.3).
DRIFT = dict(lo=1.1, mid=1.9, hi=BANDS["slow_drift_speed"]["p75"])
# Shake: only as a short burst on firing and impact (degrees at the subject's depth, frames it lasts). ESTIMATE.
SHAKE = dict(fire=(0.45, 10), hit=(0.9, 14), ride=(0.05, 14))

# ---------------------------------------------------------------------------------------------------- graphics
G = FIXED["graphics"]
GRAPHICS = dict(
    slug_cap=G["slug_cap_height"], name_cap=G["name_cap_height"], detail_cap=G["detail_cap_height"],
    say_cap=G["caption_cap_height"], portrait_w=G["portrait_width"], say_y=tuple(G["caption_y"]),
    photo_w=G["epilogue_photo_width"],
    slug_inset=0.10,                      # the slug's upper-left placement: about 10 % in from the edge
    type_cps=22.0,                        # ESTIMATE: letters a second the slug types on at
    fade_in=0.24, fade_out=0.32,          # ESTIMATE: cards fade (6 and 8 frames); dialogue captions cut on and off
    spec_cap=0.024, label_cap=0.020,      # ESTIMATE: sized between the name and the detail lines
    light=(244, 242, 236), dark=(16, 16, 16),
    shadow=0.30,                          # ESTIMATE: a soft dark halo under off-white type; the films use no box
)
# The typeface is visually consistent with Montserrat (identified by eye, not confirmed): heavy for names and titles,
# medium for dialogue, light for details. All are installed on this Mac (Light since 7 Dec 2026: version 9.000 from
# github.com/JulietaUla/Montserrat); where one is missing, the next file in its list stands in and the tool says so.
FONT_FILES = dict(heavy=("Montserrat-ExtraBold", "Montserrat-Black", "Montserrat-Bold"),
                  bold=("Montserrat-Bold", "Montserrat-SemiBold"),
                  medium=("Montserrat-Medium", "Montserrat-SemiBold"),
                  light=("Montserrat-Light", "Montserrat-Regular", "Montserrat-Medium"))
FONT_DIRS = ("~/Library/Fonts", "/Library/Fonts", "/System/Library/Fonts/Supplemental")

# ---------------------------------------------------------------------------------------------------- sound
# The channel masters at -9.8 to -11.6 LUFS with true peaks at or over full scale. YouTube turns anything over -14
# down and its AAC encode clips overs, so the films made with this skill sit just under the channel's range with a
# real ceiling, and get the density from the loudness range instead. film.json "lufs" / "true_peak" change one film.
# The balance is set against V, the narrator's median momentary loudness while he speaks (the measure the cinematic
# skill's sfx_check.py reads): the bed V-6 in his pauses and V-14 under his words (the user's rule: music about
# 14 dB under the voice while he talks, swelling in the pauses), a further carve_db out of 400 Hz-4 kHz under him;
# an effect marked 0 dB on the cue sheet peaks at V, the stem drops sfx_duck_db under words; lines sit at V-1.5.
# bed_limit and sfx_limit are sfx_check's MASK limits: neither may stay that close to his words for 0.3 s.
AUDIO = dict(target_lufs=-12.0, target_true_peak=-2.0, lra=tuple(BANDS["lra"]), lufs_ref=tuple(BANDS["lufs"]),
             silence_db=-40.0, silence_s=0.5,
             bed_db=-6.0, duck_db=8.0, carve_db=4.0, sfx_db=0.0, sfx_duck_db=6.0, line_db=-1.5,
             bed_limit=8.0, sfx_limit=4.0, tail_s=2.0)
SOUND_REF = FIXED["sound"]
NARRATION = FIXED["narration"]

# ---------------------------------------------------------------------------------------------------- looks
# One hue family per theatre, neutral blacks, the complementary colour kept for accents. Each look is a place to
# start in Blender (ESTIMATE), checked against the measured brightness bands by look_check.py: median brightness
# 17-35 % (night 12-17 %), the darkest 5 % under 7 %, the brightest 5 % starting at 48-80 %.
# sun_el / sun_az: the sun's height and compass bearing in degrees (0 = +Y, 90 = +X); sun_angle its softness (wide
# for overcast); sun_w and sky_w strengths; haze the share of the haze colour at the far end of the mist range
# (start, depth in metres); exposure and look are Blender's colour management (AgX).
LOOKS = {
    "land_overcast": dict(family="warm", sun_el=48, sun_az=-35, sun_angle=18, sun_w=2.4, sun_rgb=(1.0, 0.95, 0.88), sky_w=0.55,
                          sky_rgb=(0.62, 0.66, 0.72), haze_rgb=(0.66, 0.67, 0.66), haze=0.30, mist=(60, 1400),
                          exposure=-0.9, look="AgX - Medium High Contrast", target_p50=(22, 32)),
    "land_golden":   dict(family="warm", sun_el=11, sun_az=-62, sun_angle=1.5, sun_w=3.4, sun_rgb=(1.0, 0.74, 0.47), sky_w=0.35,
                          sky_rgb=(0.50, 0.58, 0.74), haze_rgb=(0.80, 0.66, 0.50), haze=0.34, mist=(50, 1200),
                          exposure=-0.9, look="AgX - Medium High Contrast", target_p50=(22, 32)),
    # The three sea looks were set on the stand-in sea test with small Cycles stills (median 26-30 % of white): a
    # sea mirrors its sky, so the sky is kept low and the haze far, or the whole frame comes out pale.
    "sea_day":       dict(family="cool", sun_el=36, sun_az=40, sun_angle=3, sun_w=2.6, sun_rgb=(1.0, 0.97, 0.93), sky_w=0.4,
                          sky_rgb=(0.50, 0.62, 0.80), haze_rgb=(0.60, 0.68, 0.76), haze=0.36, mist=(200, 30000),
                          exposure=-1.2, look="AgX - Medium High Contrast", target_p50=(22, 32)),
    # a low sun through thin cloud, warm on the ships' sides, the sea still dark: most of the famous gun actions
    # were fought at first light
    "sea_dawn":      dict(family="cool", sun_el=6, sun_az=60, sun_angle=12, sun_w=1.6, sun_rgb=(1.0, 0.80, 0.62), sky_w=0.30,
                          sky_rgb=(0.42, 0.52, 0.70), haze_rgb=(0.70, 0.68, 0.70), haze=0.42, mist=(200, 30000), sat=0.9,
                          exposure=-1.0, look="AgX - Medium High Contrast", target_p50=(20, 30)),
    # a grey northern day: no hard shadow anywhere, the horizon lost in the murk. Nothing in it is bright: the
    # flashes, the fires and the white water are its highlights
    "sea_overcast":  dict(family="cool", sun_el=30, sun_az=40, sun_angle=45, sun_w=0.5, sun_rgb=(0.95, 0.96, 1.0), sky_w=0.52,
                          sky_rgb=(0.55, 0.60, 0.68), haze_rgb=(0.52, 0.56, 0.60), haze=0.38, mist=(150, 20000), sat=0.8,
                          exposure=-1.35, look="AgX - Medium High Contrast", target_p50=(22, 32)),
    # Set on the stand-in air test the same way: a frame that is nearly all sky measures 34 % with these numbers
    # (53 % before them). The reference jets film is 22 %: its skies are overcast and its frames hold sea, cloud
    # and cockpit, so judge this one again with the real sky and models.
    "air_day":       dict(family="cool", sun_el=42, sun_az=20, sun_angle=2, sun_w=4.2, sun_rgb=(1.0, 0.97, 0.94), sky_w=0.22,
                          sky_rgb=(0.44, 0.56, 0.74), haze_rgb=(0.66, 0.74, 0.82), haze=0.30, mist=(400, 12000),
                          exposure=-1.5, look="AgX - Medium High Contrast", target_p50=(18, 30)),
    "arctic_night":  dict(family="cool", sun_el=24, sun_az=-20, sun_angle=6, sun_w=0.20, sun_rgb=(0.62, 0.78, 1.0), sky_w=0.05,
                          sky_rgb=(0.20, 0.36, 0.50), haze_rgb=(0.10, 0.20, 0.26), haze=0.42, mist=(150, 4000),
                          exposure=-0.4, look="AgX - High Contrast", target_p50=(12, 20)),
    "night":         dict(family="cool", sun_el=30, sun_az=15, sun_angle=5, sun_w=0.14, sun_rgb=(0.60, 0.72, 1.0), sky_w=0.035,
                          sky_rgb=(0.16, 0.24, 0.42), haze_rgb=(0.07, 0.11, 0.18), haze=0.36, mist=(60, 1500),
                          exposure=-0.4, look="AgX - High Contrast", target_p50=(10, 17)),
    "dusk_fires":    dict(family="warm", sun_el=3, sun_az=-80, sun_angle=3, sun_w=0.9, sun_rgb=(1.0, 0.52, 0.28), sky_w=0.14,
                          sky_rgb=(0.30, 0.34, 0.52), haze_rgb=(0.40, 0.28, 0.24), haze=0.40, mist=(40, 1000),
                          exposure=-0.5, look="AgX - High Contrast", target_p50=(14, 24)),
}
THEATRE_LOOK = {"land": "land_overcast", "island": "sea_day", "carrier": "sea_day", "sea": "sea_day",
                "sea-night": "arctic_night", "air": "air_day", "air-night": "night", "night": "night"}
THEATRE_PACE = {"land": "land", "island": "land", "carrier": "land", "sea": "ships", "sea-night": "ships",
                "air": "jets", "air-night": "jets", "night": "land"}
# The warm single-colour grade of the slow-motion impact close-up ("armour cam"), applied at the finish to every
# impact shot and to any shot with "grade": "armour". ESTIMATE from the frames reviewed.
ARMOUR_GRADE = dict(saturation=0.25, tint=(1.0, 0.62, 0.30), contrast=1.12)


def pace_for(kind, theatre=None, pace=None):
    """The cutting targets for this film: its own pace if named, else by kind (trailer, short), else by theatre."""
    name = pace or KIND_PACE.get(kind) or THEATRE_PACE.get(theatre or "", "pooled")
    if name not in PACE:
        raise SystemExit(f"pace {name!r}: one of {', '.join(PACE)}")
    return PACE[name]

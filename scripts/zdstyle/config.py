"""Measured style constants for vertical 3D explainer/story Shorts in the reverse-engineered style.

Every number here comes from ~/ZackDFilmsStyle/ref (42 reference Shorts, 2023-07 to 2026-11)
unless it is marked ESTIMATE (judged from frames, not measured) or CHOICE (an engineering
default where the reference gives no number). Pure Python: importable inside and outside
Blender.
"""

FPS = 30                      # rendered and delivered at 30000/1001 (29.97); keys are per frame
FPS_BASE = 1.001
FPS_REAL = FPS / FPS_BASE       # 29.97...: seconds <-> frames (narration time to frame numbers)
WIDTH, HEIGHT = 1080, 1920

FORMAT = dict(
    width=WIDTH, height=HEIGHT, fps=FPS, fps_base=FPS_BASE,
    duration_s=dict(median=31.7, p10=25.2, p90=45.3, min=23.3, max=61.1),
    script_words=dict(median=86.5, p10=69, p90=124),
)

# --- pacing (ref/stats.json: shots_by_year, transitions_by_year) -------------------------
PACING = dict(
    # time between visual transitions, seconds (2026 uploads; 2024: median 2.7, 2025: 3.0)
    shot_s=dict(p10=0.60, p25=1.14, median=2.00, p75=3.36, p90=6.25),
    # transition mix over 374 transitions in 42 Shorts
    transition_mix=dict(whip=0.714, cut=0.160, jumpcut=0.078, dissolve=0.048),
    # a "whip" is a fast camera move whose motion blur hides the change of shot:
    # sharpness falls for whip_ramp_in frames, the new shot starts at the blur peak,
    # and sharpness recovers over whip_ramp_out frames (234 whips measured)
    whip_ramp_in=dict(p25=7, median=11, p75=20),
    whip_ramp_out=dict(p25=6, median=11, p75=20),
    whip_blur_frames=dict(p25=11, median=18, p75=30),     # frames under 50% sharpness
    whip_cut_offset=dict(p25=-2, median=0.5, p75=2.75),   # cut frame minus blur-peak frame
    dissolve_frames=dict(typical=6, range=(3, 8)),        # e.g. towers -> crowd, 9/11 f127-133
    jumpcut_period_frames=11,                              # time-lapse montage (sign flips 2002->2004)
    # 2026 uploads split by title (how/why/what... = explainer, a person's event = story; a heuristic):
    # same pacing (median 2.0 s explainers / 2.1 s stories), different mix
    family_mix_2026=dict(
        explainer=dict(whip=0.77, cut=0.19, jumpcut=0.03, dissolve=0.01),   # 13 Shorts, 135 shots
        story=dict(whip=0.73, cut=0.08, dissolve=0.09, jumpcut=0.09),       # 7 Shorts, 103 shots
    ),
    static_shot_share=0.003,                               # 1 of 388 shots: the camera never stops
    hold_frames=dict(range=(2, 6)),                        # micro-hold between arrival and departure
)

# --- camera (ref/stats.json: camera, ref/curves/*.json) ------------------------------------
# rates are image-space: zoom in natural-log magnification per second (0.34 = x1.40/s),
# pans in frame-widths per second; shares are of 388 measured shots
CAMERA = dict(
    move_share=dict(push_in=0.26, pull_out=0.19, tilt_down=0.165, pan_right=0.15,
                    pan_left=0.12, tilt_up=0.11, static=0.003),
    push_in=dict(rate_ln_s=dict(p25=0.20, median=0.34, p75=0.58), total=dict(p25=1.55, median=2.20, p75=3.82),
                 dur_s=dict(p25=1.30, median=2.44, p75=4.57),
                 profile=dict(decelerating=0.36, accelerating=0.23, ease_in_out=0.23, constant=0.18)),
    pull_out=dict(rate_ln_s=dict(p25=0.20, median=0.32, p75=0.63), total=dict(p25=0.23, median=0.40, p75=0.62),
                  dur_s=dict(p25=1.37, median=2.54, p75=4.87),
                  profile=dict(decelerating=0.44, accelerating=0.29, constant=0.16, ease_in_out=0.11)),
    pan=dict(rate_fw_s=dict(p25=0.117, median=0.186, p75=0.345), dur_s=dict(p25=1.12, median=2.24, p75=3.95)),
    tilt=dict(rate_fw_s=dict(p25=0.086, median=0.181, p75=0.359), dur_s=dict(p25=1.34, median=2.54, p75=4.59)),
    # lenses: ESTIMATE from perspective in frames (full-frame 36 mm equivalents)
    lens_mm=dict(character_close=24, hands_macro=35, body_macro=50, wide_establishing=18, top_down=16),
    sensor_mm=36.0,
    fstop=dict(macro=2.0, close=2.8, medium=4.0, wide=8.0),   # ESTIMATE: shallow DOF on close/macro shots
    motion_blur_shutter=0.5,                                   # ESTIMATE: streaks ~ half the frame step (180 deg)
    shake=None,                                                # no deliberate handheld shake seen
)

# Named move presets fitted to measured shots (frames at 30 fps). "ease" names are in easing.py.
PRESETS = dict(
    # 9/11 Short f2-24: hook opens with x2.73 in 18 frames, velocity time-constant 0.14 s. ease is the fit as measured:
    # it overshoots 0.5 % and lands moving back into the settle drift; ease_rest is the same fit landing at rest.
    # CameraRig.crash_in keys ease_rest and re-keys it on ease when the next move drifts back (easing.crash_landing)
    crash_in=dict(scale=2.73, frames=18, ease="crash_in", ease_rest="crash_in_rest"),
    # after a crash-in the camera keeps drifting back slowly (f497-511: x0.99 per frame), from its first frame on
    settle_drift=dict(rate_ln_s=-0.30, ease="linear"),
    # the slow drift that fills a shot's leftover frames (CameraRig.filler): CHOICE 0.03 ln/s, going the way the shot's
    # last move went, eased into from that move's last step over ramp_frames (half a cosine). Measured on the 42 Shorts
    # (2026-11-29): after a pull-out slows, 23 of 35 keep drifting back (median 0.094 ln/s), 2 creep forward (the 9/11
    # jump-cut montage and 5 noisy frames), 9 turn round fast into a whip or cut; after a push-in slows, 26 of 52 keep
    # going in (median 0.100 ln/s). The zoom during pans and tilts goes either way (44 % in, 43 % out of 208)
    filler_drift=dict(rate_ln_s=0.03, ramp_frames=8, ease="inout_sine"),
    # Stitches beat 1, f0-125: x2.17 over 125 frames, near-linear with a soft landing
    glide_push=dict(scale=2.17, frames=125, ease="glide"),
    # Stitches beat 3, f215-660: x4.21 over 445 frames, ease-in-out cubic (RMSE 0.022)
    macro_push=dict(scale=4.21, frames=445, ease="inout_cubic"),
    # Stitches beat 5, f712-929: x0.063 (16x pull back) over 217 frames, strong ease-out,
    # still moving at the end (last third 0.24 of mean speed)
    reveal_pull=dict(scale=0.063, frames=217, ease="reveal"),
    # 9/11 f476-487: push accelerates x3.63 in 11 frames into the blur peak (in_quad, RMSE 0.021)
    whip_depart=dict(scale=3.63, frames=11, ease="in_quad"),
    whip_arrive=dict(frames=11, ease="out_quad"),
    # 9/11 f454-474: tilt settles over 20 frames, 0.47 frame-widths (fitted Bezier; a plain
    # inout_sine missed by RMSE 0.035)
    tilt_settle=dict(fw=0.47, frames=20, ease="settle"),
)

# --- colour and light (ref/stats.json: colour, palette; sampled frames) ----------------------
PALETTE = dict(
    # 12-cluster k-means over 42 Shorts (weights): the look is mid-key, saturated, clean
    dark="#191617", warm_light="#DAD2CC", skin="#BF8D6B", sky="#53A6D4", grey="#8D8887",
    dark_olive="#474A46", pale_sky="#91C6DF", brown="#6E4232", navy="#1F3157",
    red_orange="#CA4E30", royal_blue="#3D66BC", green="#81AB47",
    # emissive accents sampled from frames
    highlight_yellow="#FCFC18",   # Etch f142 tip flash (clipped: Standard view, not AgX)
    pulse_yellow="#FCFC3D",       # travelling glow along the wire
    arrow_cyan="#28B0E4",         # direction arrows
    danger_red="#E15351",         # impact / pain glow on armour and skin
    danger_grade="#935350",       # whole-frame red grade of smoke/fire scenes (mean)
)
LOOK = dict(
    L_mean=dict(p25=45.2, median=53.6, p75=61.1),     # CIE L* frame mean
    L_std=dict(median=18.3),                          # contrast
    chroma=dict(median=21.3, p90=31.6),
    saturation=dict(median=0.42),
    vignette_ratio=dict(median=0.98),                 # corners/centre L*: no vignette as a rule
    # the backdrop: sky-blue void (2024 gradient, 2026 flatter and paler)
    void_2024=dict(top="#49B0FF", horizon="#A2DEFF"),
    void_2026=dict(top="#7CBBDA", horizon="#84C0DB"),
    void_share=0.14,                                  # sampled frames whose top fifth is the void
    # how much of its light the void floor loses in the key's full shadow (look.floor_rig sets the floor sun's
    # strength from it). 0.15: the figure's shadow is as deep against its own floor as it was when the studio's area
    # lights lit the floor (darkest 1 %: 0.12 of the floor's light, about 10 sRGB levels; floor_grade_render_test prints
    # both). The look's call, not a measurement of the channel: raise it for a heavier shadow
    floor_shadow=0.15,
    view_transform="Standard",                        # ESTIMATE: clipped saturated emissives
)

# --- captions (ref/captions: 1,037 segments, 27 Shorts) ------------------------------------
CAPTIONS = dict(
    font="Tahoma Bold", font_file="/System/Library/Fonts/Supplemental/Tahoma Bold.ttf",
    size_px=75,                     # glyph-mask IoU 0.89-0.90 vs Verdana 0.81-0.86, Montserrat 0.73
    color="#FFFFFF",
    # fitted to the median ring profile of 24 captions on varied backgrounds
    # (ref/caption_shadow_profile.json, ref/caption_shadow_fit.json): a thin black outline plus
    # a hard black drop shadow 3 px down-right; a soft 62 % shadow fitted twice as badly
    outline=dict(px=1, blur=1.0, opacity=1.0, color="#000000"),
    shadow=dict(dx=3, dy=3, blur=1.5, opacity=1.0, color="#000000"),
    center_x=540, cap_top_y=1470, baseline_y=1527,  # 76.6% / 79.5% of the height
    lines=1, case="sentence",       # capital only on a sentence's first word (21% of captions)
    punctuation=False,              # 2.3% end with punctuation
    words=dict(p10=1, p25=2, median=3, p75=3, p90=4), dur_s=dict(p10=0.40, median=0.80, p90=1.27),
    # widest caption, in px of ink (timing.caption_width_px): the reference's widest clean phrase is 813 ("so they
    # couldn't grow", x 135-945 as burned in; boxes in ref/captions: median 461, p99 766, of 1,267), and the Shorts
    # like/comment column starts near x 960 (840 px centred). caption_phrases / fit_width split anything wider and
    # finish.py stops on it: nothing capped it before 2026-11-27, and 9 Sahara and 13 Padma phrases ran 824-1,093.
    max_width_px=820,
    lead_s=0.058,                   # caption appears ~2 frames before the word onset
    coverage=0.99,                  # on screen for 98-100% of the runtime
    safe_bottom_y=0.72,             # keep key action above 72% of the height
)

# --- audio (ref/audio) ------------------------------------------------------------------
AUDIO = dict(
    wpm=dict(p10=153, median=173, p90=185), word_gap_p90_s=0.64,
    measured_lufs=dict(p10=-13.0, median=-11.3, p90=-8.3), measured_true_peak=dict(median=0.8),
    lra=dict(median=2.0),
    target_lufs=-12.0, target_true_peak=-2.0,   # CHOICE: their style is loud; no overs (AAC adds ~0.7 dB)
)

RENDER = dict(
    engine="BLENDER_EEVEE",   # CHOICE: clean noise-free CG; Cycles works too
    view_transform=LOOK["view_transform"], look="None", exposure=0.0, gamma=1.0,
    motion_blur=True, shutter=CAMERA["motion_blur_shutter"], samples=64,
)

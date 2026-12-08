"""Before/after comparison video: the original camera work and the new one playing together, with the sound.

    blender -b --factory-startup -P compare_side_by_side.py -- <before.mp4> <after.mp4> <out.mp4>
        [--plan camera_plan.json[@offset] ...] [--titles "ORIGINAL CAMERA|NEW CAMERA"] [--size 960]
        [--sound after|before|none]

Portrait videos sit side by side, each --size pixels tall (960 makes a 1080x960 canvas for 9:16); landscape videos
stack, the original on top, each --size pixels wide. Over the new half, each shot's name and new move (from the
camera plan JSONs that camrig.build writes; @offset = where that scene starts in the film, in seconds) change with
every cut. The sound comes from the new video by default.
"""
import bpy, sys, os, json

argv = sys.argv[sys.argv.index("--") + 1:]
before, after, out = (os.path.abspath(p) for p in argv[:3])      # Blender can't write to a bare file name
opts, plans = {}, []
i = 3
while i < len(argv):
    k, v = argv[i][2:], argv[i + 1]
    i += 2
    if k == "plan":
        p, _, off = v.partition("@")
        plans.append((p, float(off or 0)))
    else:
        opts[k] = v
titles = opts.get("titles", "ORIGINAL CAMERA|NEW CAMERA").split("|")
size = int(opts.get("size", 960))

clip = bpy.data.movieclips.load(after)
fps, (vw, vh) = clip.fps, clip.size
bpy.data.movieclips.remove(clip)
aspect = vw / vh
portrait = aspect < 1.0
sc = bpy.context.scene
if portrait:
    hh = size; hw = int(round(size * aspect / 2)) * 2
    cw, ch = hw * 2, hh
else:
    hw = size; hh = int(round(size / aspect / 2)) * 2
    cw, ch = hw, hh * 2
sc.render.resolution_x, sc.render.resolution_y = cw, ch
sc.render.resolution_percentage = 100
sc.render.fps = int(round(fps)); sc.render.fps_base = sc.render.fps / fps
se = sc.sequence_editor_create()
strips = se.strips if hasattr(se, "strips") else se.sequences


def movie(name, path, chan, dx, dy):
    try:
        m = strips.new_movie(name, path, chan, 1, fit_method="FIT")
    except TypeError:
        m = strips.new_movie(name, path, chan, 1)
    m.transform.offset_x = dx
    m.transform.offset_y = dy
    return m


if portrait:
    a = movie("Before", before, 1, -hw / 2, 0)
    b = movie("After", after, 2, hw / 2, 0)
else:
    a = movie("Before", before, 1, 0, hh / 2)
    b = movie("After", after, 2, 0, -hh / 2)
snd = opts.get("sound", "after")
if snd != "none":
    strips.new_sound("Sound", after if snd == "after" else before, 3, 1)


def strip_end(s):
    for k in ("right_handle", "frame_final_end"):           # frame_final_end goes away in Blender 6
        if hasattr(s, k):
            return getattr(s, k)
    return s.frame_start + s.frame_final_duration


end = min(strip_end(a), strip_end(b))
sc.frame_start, sc.frame_end = 1, end - 1

font_path = os.path.expanduser("~/Library/Fonts/Montserrat-ExtraBold.ttf")
font = bpy.data.fonts.load(font_path) if os.path.exists(font_path) else None
k = ch / 960.0 if portrait else ch / 1440.0


def text(name, s, chan, f0, f1, x, y, px, color=(1, 1, 1, 1), wrap=0.48):
    t = strips.new_effect(name, "TEXT", chan, frame_start=f0, length=max(1, f1 - f0))
    t.text = s; t.font_size = px * k * (1.0 if portrait else 1.3); t.color = color
    if font:
        t.font = font
    t.use_shadow = True; t.shadow_color = (0, 0, 0, 0.85)
    for kk, v in (("use_box", True), ("box_color", (0, 0, 0, 0.55)), ("box_margin", 0.012),
                  ("anchor_x", "CENTER"), ("anchor_y", "CENTER"), ("alignment_x", "CENTER")):
        if hasattr(t, kk):
            setattr(t, kk, v)
    t.location = (x, y)
    t.wrap_width = wrap
    return t


if portrait:
    text("TitleBefore", titles[0], 5, 1, end, 0.25, 0.955, 30, (0.85, 0.85, 0.85, 1))
    text("TitleAfter", titles[1], 6, 1, end, 0.75, 0.955, 30, (1.0, 0.86, 0.35, 1))
    lab_x, lab_y, wrap = 0.75, 0.895, 0.48
else:
    text("TitleBefore", titles[0], 5, 1, end, 0.5, 0.965, 30, (0.85, 0.85, 0.85, 1), 0.9)
    text("TitleAfter", titles[1], 6, 1, end, 0.5, 0.465, 30, (1.0, 0.86, 0.35, 1), 0.9)
    lab_x, lab_y, wrap = 0.5, 0.425, 0.9

frame = lambda t: 1 + int(round(t * fps))
rows = []
for p, off in plans:
    for sh in json.load(open(p)):
        rows.append((sh["t0"] + off, sh["t1"] + off, sh["name"], sh.get("note", {}).get("move", "")))
for n, (t0, t1, name, move) in enumerate(sorted(rows)):
    f0, f1 = frame(t0), min(frame(t1), end)
    if f0 >= end:
        break
    parts = [x.strip() for x in move.split(";")]
    short = parts[0].split(":")[0]
    if short.lower() == "whip in" and len(parts) > 1:      # say what the shot does, not only how it starts
        short = "Whip in, " + parts[1].split(":")[0]
    if len(short) > 58:
        short = short[:56].rsplit(" ", 1)[0] + "..."
    text(f"Shot{n:03d}", f"{name}  {short}" if short else name, 7 + (n % 2), f0, f1, lab_x, lab_y, 19, wrap=wrap)

if hasattr(sc.render.image_settings, "media_type"):
    sc.render.image_settings.media_type = "VIDEO"          # Blender 5.x needs this before FFMPEG
sc.render.image_settings.file_format = "FFMPEG"
ff = sc.render.ffmpeg
ff.format = "MPEG4"; ff.codec = "H264"; ff.constant_rate_factor = "MEDIUM"; ff.ffmpeg_preset = "GOOD"
ff.gopsize = int(round(fps))
ff.audio_codec = "AAC" if snd != "none" else "NONE"
ff.audio_bitrate = 160; ff.audio_mixrate = 44100; ff.audio_channels = "STEREO"
sc.view_settings.view_transform = "Standard"             # pass the videos' colours through untouched
sc.render.use_sequencer = True
sc.render.filepath = out
bpy.ops.render.render(animation=True)
print("wrote", out)

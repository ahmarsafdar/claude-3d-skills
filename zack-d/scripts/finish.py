#!/usr/bin/env python3
"""Finishing: burn in the captions, mix the audio, master the loudness, encode the Short.

    $ZPY -I $ZD/scripts/finish.py --video render.mp4 --words PROJECT/plan/words.json --vo vo.wav \
        [--captions PROJECT/plan/captions.json] [--music bed.wav --music-db -16] [--sfx sfx.json] --out final.mp4

  --words   transcribe.py's [{w, t0, t1}] or a list of [onset_seconds, "word"]
  --captions JSON list of [t0, t1, "text"] instead of --words (already grouped); an optional 4th value
            moves that caption alone: its baseline as a fraction of the frame height from the top (e.g. 0.26
            above a face that fills the lower half; the default is config's baseline, 1527/1920 = 0.795)
  --sfx     JSON list of [time_seconds, "file.wav", gain_db]
Captions follow config.CAPTIONS (Tahoma Bold 75 px, white, soft shadow +3/+3, centred, baseline
y=1527 on 1080x1920, 1-4 words in sentence case, ~2 frames ahead of the voice). No caption may be wider than
config.CAPTIONS["max_width_px"] (820 px of ink, timing.caption_width_px): the reference's widest is 813 and the
Shorts like/comment column starts near x 960. A wider one stops the finish before it encodes (exit 2, each one
listed) unless --wide-captions-ok; --words captions come out of caption_phrases already split.
Video: x264 slow CRF 17, yuv420p, 30000/1001, every frame of the input.

Audio (master_audio): every input made stereo (a mono voice sits in the middle; a stereo effects stem keeps its
width), mixed, then padded with silence or trimmed to exactly the picture's length (the picture is never cut to
the voice). Then mastered to config.AUDIO's target, -12 LUFS integrated with the true peak at most -2 dBTP in the
DELIVERED file: the WAV is held 0.8 dB under that for AAC's overshoot. A mix whose peak-to-loudness allows it gets
one linear gain (the measured difference, as a volume). A peaky one (a raw voice: -21 LUFS with peaks at -0.3 dBFS, 20.7 dB
apart) can't reach -12 that way (it stopped at -15.5 LUFS on the lifeboat film, 2026-11-24), so it gets a two-pass
dynamic loudnorm, then a gain into a limiter run at 4x the sample rate (so it sees the true peaks), the gain tuned
until it reads the target. The finished file is measured (frames, channels, loudness, true peak) and printed;
if it misses (frames lost, loudness off by more than 0.5 LU, true peak over the limit) it says so and exits 2.

    $ZPY -I $ZD/scripts/finish.py --caption-png "She told the crowd" OUT.png
renders one caption as a full-frame transparent PNG (for checks).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zdstyle import config, timing  # noqa: E402

C = config.CAPTIONS


def caption_png(text, path, scale=1.0, baseline=None):
    """One caption as a full-frame RGBA PNG; baseline (a fraction of the height from the top) moves it off the
    standard line (a caption that would cover a face or on-screen text)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    W, H = int(config.WIDTH * scale), int(config.HEIGHT * scale)
    font = ImageFont.truetype(C["font_file"], int(round(C["size_px"] * scale)))
    base_y = C["baseline_y"] if baseline is None else float(baseline) * config.HEIGHT
    x, y = C["center_x"] * scale, base_y * scale
    sh, ol = C["shadow"], C["outline"]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((x, y), text, font=font, fill=255, anchor="ms")
    k = 2 * max(1, int(round(ol["px"] * scale))) + 1
    outline = mask.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(ol["blur"] * scale))
    fat = mask.filter(ImageFilter.MaxFilter(3))
    shadow = Image.new("L", (W, H), 0)
    shadow.paste(fat, (int(round(sh["dx"] * scale)), int(round(sh["dy"] * scale))))
    shadow = shadow.filter(ImageFilter.GaussianBlur(sh["blur"] * scale))
    import numpy as np
    a_o = np.asarray(outline, np.float32) / 255 * ol["opacity"]
    a_s = np.asarray(shadow, np.float32) / 255 * sh["opacity"]
    dark = 1 - (1 - a_o) * (1 - a_s)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.putalpha(Image.fromarray(np.clip(dark * 255, 0, 255).astype(np.uint8)))
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(txt).text((x, y), text, font=font, fill=(255, 255, 255, 255), anchor="ms")
    out = Image.alpha_composite(out, txt)
    out.save(path)
    return path


AAC_MARGIN = 0.8          # dB the WAV's true peak stays under the delivered limit (AAC overshoots ~0.7 dB)
LIMIT_OVERSAMPLE = 192000


def loudnorm_measure(path, lufs, tp):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", f"loudnorm=I={lufs}:TP={tp}:LRA=7:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    return json.loads(r[r.rfind("{"):r.rfind("}") + 1])


def ebur128(path):
    """(integrated loudness LUFS, true peak dBTP) of a file's audio."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null",
                        "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", s)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", s)
    return (float(i.group(1)) if i else float("-inf")), (float(p.group(1)) if p else float("-inf"))


def probe(path, stream="v:0", entries="nb_frames,channels,duration"):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", f"stream={entries}",
                        "-of", "json", path], capture_output=True, text=True).stdout
    s = (json.loads(r or "{}").get("streams") or [{}])[0]
    return {k: s.get(k) for k in entries.split(",")}


def media_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True).stdout.strip()
    return float(r)


def _limit(src, dst, gain_db, ceiling_db):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af",
                    f"volume={gain_db:.2f}dB,aresample={LIMIT_OVERSAMPLE},"
                    f"alimiter=limit={10 ** (ceiling_db / 20):.4f}:attack=1:release=60:level=disabled,aresample=48000",
                    "-ar", "48000", "-c:a", "pcm_s24le", dst], check=True)


def master_audio(inputs, dur, td, lufs, tp, voice=None, log=print):
    """Mix `inputs` ([(file, start_s, gain_db)]) to stereo, exactly `dur` seconds long (padded or trimmed: the
    picture's length), then master it to `lufs` with the true peak `AAC_MARGIN` under `tp`. Returns the WAV's path.
    See the module docstring for the two paths (linear gain, or dynamic + oversampled limiter)."""
    mix = os.path.join(td, "mix.wav")
    mc = ["ffmpeg", "-y", "-v", "error"]
    for f, _, _ in inputs:
        mc += ["-i", f]
    parts = [f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={int(round(t * 1000))}:all=1,"
             f"volume={g}dB[a{i}]" for i, (f, t, g) in enumerate(inputs)]
    parts.append("".join(f"[a{i}]" for i in range(len(inputs))) +
                 f"amix=inputs={len(inputs)}:normalize=0:duration=longest,apad=whole_dur={dur:.4f},"
                 f"atrim=0:{dur:.4f}[m]")
    mc += ["-filter_complex", ";".join(parts), "-map", "[m]", "-c:a", "pcm_s24le", mix]
    subprocess.run(mc, check=True)
    voice_len = media_duration(voice) if voice else 0.0
    if voice_len > dur + 0.02:
        log(f"finish: WARNING the voice runs {voice_len - dur:.2f} s past the picture's end ({voice_len:.2f} s vs "
            f"{dur:.2f} s): its last {voice_len - dur:.2f} s are cut. Render to the voice's length.")
    ceil = tp - AAC_MARGIN
    i0, p0 = ebur128(mix)
    log(f"finish: mix {dur:.2f} s stereo, {i0:.1f} LUFS, true peak {p0:.1f} dBTP (peak-to-loudness {p0 - i0:.1f} dB; "
        f"{lufs:.0f} LUFS with the peak at {ceil:.1f} needs {ceil - lufs:.1f} or less)")
    out = os.path.join(td, "master.wav")
    if i0 == float("-inf"):
        return mix
    if p0 + (lufs - i0) <= ceil - 0.2:                   # one linear gain gets there
        # the gain itself, measured: loudness scales exactly with it (loudnorm's linear mode read 0.3 LU off on short
        # files)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mix, "-af", f"volume={lufs - i0:.2f}dB",
                        "-c:a", "pcm_s24le", out], check=True)
        how = f"one linear gain, {lufs - i0:+.1f} dB"
    else:                                                 # dynamic pass, then gain into a true-peak limiter
        dyn = os.path.join(td, "dyn.wav")
        m = loudnorm_measure(mix, lufs, ceil + 0.3)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mix, "-af",
                        f"loudnorm=I={lufs}:TP={ceil + 0.3}:LRA=7:measured_I={m['input_i']}:"
                        f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
                        f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=false,"
                        "aresample=48000", "-ar", "48000", "-c:a", "pcm_s24le", dyn], check=True)
        i1, _ = ebur128(dyn)
        g = lufs - i1
        for _ in range(6):
            _limit(dyn, out, g, ceil)
            i2, _ = ebur128(out)
            if abs(i2 - lufs) <= 0.1:
                break
            g += lufs - i2
        how = f"dynamic loudnorm, then +{g:.1f} dB into a true-peak limiter at {ceil:.1f}"
    i3, p3 = ebur128(out)
    log(f"finish: master {i3:.1f} LUFS, true peak {p3:.1f} dBTP ({how})")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video"); ap.add_argument("--words"); ap.add_argument("--captions")
    ap.add_argument("--vo"); ap.add_argument("--music"); ap.add_argument("--music-db", type=float, default=-16.0)
    ap.add_argument("--sfx"); ap.add_argument("--out")
    ap.add_argument("--lufs", type=float, default=config.AUDIO["target_lufs"])
    ap.add_argument("--tp", type=float, default=config.AUDIO["target_true_peak"])
    ap.add_argument("--caption-png", nargs=2, metavar=("TEXT", "OUT"))
    ap.add_argument("--wide-captions-ok", action="store_true",
                    help=f"burn in captions wider than {C['max_width_px']} px anyway (named in the report)")
    a = ap.parse_args()
    if a.caption_png:
        print(caption_png(*a.caption_png))
        return
    if a.captions:
        caps = [tuple(c) for c in json.load(open(a.captions))]
    elif a.words:
        ws = json.load(open(a.words))
        ws = [(float(w["t0"]), w["w"]) if isinstance(w, dict) else (float(w[0]), str(w[1])) for w in ws]
        caps = timing.caption_phrases(ws)
    else:
        caps = []
    wide = [(k + 1, c[2], timing.caption_width_px(c[2])) for k, c in enumerate(caps)]
    wide = [x for x in wide if x[2] > C["max_width_px"]]
    for n, text, w in wide:
        print(f"finish: caption {n} {text!r} is {w:.0f} px wide (at most {C['max_width_px']})")
    if wide and not a.wide_captions_ok:
        print(f"finish: STOPPED before encoding: {len(wide)} caption(s) wider than {C['max_width_px']} px would run "
              "under the Shorts like/comment column (x >= ~960). Split them: timing.fit_widths as the director "
              "pass's last step, or plan_shots / caption_phrases, which split by width. A single word too wide to "
              "split, or a deliberate choice: --wide-captions-ok, and name it in the report.")
        sys.exit(2)
    td = tempfile.mkdtemp(prefix="zd_finish_")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", a.video]
    for k, c in enumerate(caps):
        cmd += ["-i", caption_png(c[2], os.path.join(td, f"cap{k:03d}.png"), baseline=c[3] if len(c) > 3 else None)]
    fc, last = [], "0:v"
    for k, (t0, t1, text) in enumerate(c[:3] for c in caps):
        fc.append(f"[{last}][{k + 1}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1 - 0.001:.3f})'[v{k}]")
        last = f"v{k}"
    audio_inputs = []
    if a.vo:
        audio_inputs.append((a.vo, 0.0, 0.0))
    if a.music:
        audio_inputs.append((a.music, 0.0, a.music_db))
    if a.sfx:
        for t, f, g in json.load(open(a.sfx)):
            audio_inputs.append((f, float(t), float(g)))
    dur = media_duration(a.video)
    vin = probe(a.video, entries="nb_frames,r_frame_rate")
    # the frames the encode must keep: the input's own count at 29.97, else what its length gives at 29.97
    frames_in = int(vin["nb_frames"]) if vin.get("nb_frames") and vin.get("r_frame_rate") == "30000/1001" \
        else round(dur * 30000 / 1001)
    mix_path = master_audio(audio_inputs, dur, td, a.lufs, a.tp, voice=a.vo) if audio_inputs else None
    if mix_path:
        cmd += ["-i", mix_path]
    if fc:
        cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]"]
    else:
        cmd += ["-map", "0:v"]
    if mix_path:                        # exactly the picture's length already: no -shortest, no frame lost
        cmd += ["-map", f"{len(caps) + 1}:a", "-c:a", "aac", "-b:a", "320k"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "30000/1001",
            "-movflags", "+faststart", a.out]
    subprocess.run(cmd, check=True)
    # the delivered file, measured: every frame, stereo, on the loudness target, under the true-peak limit
    v = probe(a.out)
    problems = []
    if frames_in and v.get("nb_frames") and int(v["nb_frames"]) != int(frames_in):
        problems.append(f"{v['nb_frames']} frames of the picture's {frames_in}")
    if mix_path:
        au = probe(a.out, "a:0")
        i, p = ebur128(a.out)
        print(f"finish: {a.out}: {v.get('nb_frames')} frames, {au.get('channels')} channels, {i:.1f} LUFS, true peak "
              f"{p:.1f} dBTP (target {a.lufs:.0f} LUFS, peak at most {a.tp:.1f})")
        if au.get("channels") != 2:
            problems.append(f"{au.get('channels')} audio channel(s), not stereo")
        if abs(i - a.lufs) > 0.5:
            problems.append(f"{i:.1f} LUFS, {abs(i - a.lufs):.1f} LU off the {a.lufs:.0f} target")
        if p > a.tp + 0.05:
            problems.append(f"true peak {p:.1f} dBTP over the {a.tp:.1f} limit")
    json.dump([list(c) for c in caps], open(re.sub(r"\.\w+$", "", a.out) + "_captions.json", "w"), indent=1)
    print(a.out, len(caps), "captions")
    if problems:
        print("finish: OFF TARGET: " + "; ".join(problems))
        sys.exit(2)


if __name__ == "__main__":
    main()

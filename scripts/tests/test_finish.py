"""finish.py's audio and length, on synthetic media (pure Python + ffmpeg; no captions, so no Pillow needed):

    python3 $ZD/scripts/tests/test_finish.py [--keep DIR]

A 180-frame 29.97 fps test picture (6.006 s), a stereo effects stem longer than it (7 s, different tones left and
right), and a mono "voice" shorter than it (4.5 s), in two kinds:
  peaky  a quiet voice with a few sharp peaks near full scale (~25 dB peak-to-loudness, like a raw recording: the
         lifeboat film's voice was -21 LUFS with peaks at -0.3 dBFS): finish.py must take its limiter path
  tame   a steady voice (~5 dB): finish.py must take its one-linear-gain path
Each delivered file must have all 180 frames, stereo audio that is still stereo (left and right differ), audio as
long as the picture, -12 LUFS +-0.3 and a true peak at most -2 dBTP after AAC, and finish.py must exit 0.
These are the three faults the lifeboat film hit (2026-11-24): the picture cut to the voice (8 frames short), a
mono mix from a mono voice, and -15.5 LUFS against -12 with no word about it.
"""
import array
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
FINISH = os.path.join(os.path.dirname(HERE), "finish.py")
SR = 48000
FRAMES = 180
argv = sys.argv[1:]
KEEP = argv[argv.index("--keep") + 1] if "--keep" in argv else None


def write_wav(path, chans, seconds, fn):
    """fn(t) -> one sample per channel (floats -1..1); 16-bit PCM."""
    n = int(SR * seconds)
    data = array.array("h")
    for k in range(n):
        for v in fn(k / SR):
            data.append(int(max(-1.0, min(1.0, v)) * 32767))
    with wave.open(path, "wb") as w:
        w.setnchannels(chans)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def voice_peaky(t):
    syl = max(0.0, math.sin(2 * math.pi * 3.0 * t)) ** 2
    v = 0.2 * syl * (0.5 * math.sin(2 * math.pi * 180 * t) + 0.3 * math.sin(2 * math.pi * 360 * t)
                     + 0.2 * math.sin(2 * math.pi * 540 * t))
    ph = (t - 0.35) % 0.8                                # a 3 ms burst near full scale every 0.8 s
    if ph < 0.003:
        v += 0.95 * math.sin(math.pi * ph / 0.003) * math.sin(2 * math.pi * 2000 * t)
    return (v,)


def voice_tame(t):
    return (0.3 * (0.75 + 0.25 * math.sin(2 * math.pi * 3.0 * t)) * math.sin(2 * math.pi * 200 * t),)


def stem(t):
    return (0.05 * math.sin(2 * math.pi * 300 * t) * (0.6 + 0.4 * math.sin(2 * math.pi * 0.7 * t)),
            0.05 * math.sin(2 * math.pi * 470 * t) * (0.6 + 0.4 * math.cos(2 * math.pi * 1.1 * t)))


def ffprobe(path, stream, entries):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", f"stream={entries}",
                        "-of", "json", path], capture_output=True, text=True).stdout
    return (json.loads(r).get("streams") or [{}])[0]


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null",
                        "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)),
            float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1)))


def side_ratio(path):
    """RMS(L - R) / RMS(L + R) of the decoded audio: 0 for a mono (or dual-mono) mix."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a", "-ac", "2", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 4 * 4])
    d = s = 0.0
    for k in range(0, len(a), 2):
        d += (a[k] - a[k + 1]) ** 2
        s += (a[k] + a[k + 1]) ** 2
    return math.sqrt(d / max(1.0, s))


td = KEEP or tempfile.mkdtemp(prefix="zd_test_finish_")
os.makedirs(td, exist_ok=True)
video = os.path.join(td, "picture.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30000/1001",
                "-frames:v", str(FRAMES), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", video],
               check=True)
write_wav(os.path.join(td, "stem.wav"), 2, 7.0, stem)
json.dump([[0.0, os.path.join(td, "stem.wav"), 0.0]], open(os.path.join(td, "sfx.json"), "w"))
pic_dur = FRAMES * 1001 / 30000
results = []
for case, fn, path_word in (("peaky", voice_peaky, "dynamic loudnorm"), ("tame", voice_tame, "one linear gain")):
    vo = os.path.join(td, f"voice_{case}.wav")
    write_wav(vo, 1, 4.5, fn)
    vi, vp = loudness(vo)
    out = os.path.join(td, f"out_{case}.mp4")
    r = subprocess.run([sys.executable, FINISH, "--video", video, "--vo", vo, "--sfx", os.path.join(td, "sfx.json"),
                        "--out", out], capture_output=True, text=True)
    log = r.stdout + r.stderr
    v = ffprobe(out, "v:0", "nb_frames") if os.path.exists(out) else {}
    au = ffprobe(out, "a:0", "channels,duration") if os.path.exists(out) else {}
    i, p = loudness(out) if os.path.exists(out) else (float("nan"), float("nan"))
    side = side_ratio(out) if os.path.exists(out) else 0.0
    checks = {
        "exit 0": r.returncode == 0,
        f"{FRAMES} frames": str(v.get("nb_frames")) == str(FRAMES),
        "stereo": au.get("channels") == 2 and side > 0.02,
        "audio as long as the picture": abs(float(au.get("duration") or 0) - pic_dur) < 1.5 / 29.97,
        "-12 LUFS +-0.3": abs(i + 12.0) <= 0.3,
        "true peak <= -2 dBTP": p <= -2.0,
        f"took its {path_word} path": path_word in log,
    }
    ok = all(checks.values())
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} {case:6s} voice {vi:.1f} LUFS / peak {vp:.1f} ({vp - vi:.1f} dB apart) -> "
          f"{v.get('nb_frames')} frames, {au.get('channels')} ch (side/mid {side:.2f}), "
          f"{float(au.get('duration') or 0):.3f} s audio for a {pic_dur:.3f} s picture, {i:.1f} LUFS, true peak "
          f"{p:.1f} dBTP" + ("" if ok else f"; failed: {[k for k, x in checks.items() if not x]}\n{log[-800:]}"))
if not KEEP:
    shutil.rmtree(td, ignore_errors=True)
print("ALL PASS" if all(results) else "SOME FAILED")
sys.exit(0 if all(results) else 1)

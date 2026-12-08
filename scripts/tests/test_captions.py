#!/usr/bin/env python3
"""Engine captions vs the reference captions.

    $ZPY -I $ZD/scripts/tests/test_captions.py         (needs numpy, opencv, Pillow)

1. Geometry and glyphs: engine PNG for two captions seen in the 9/11 Short (frames 150, 1380)
   vs the white-text masks of those frames (tests/data/ref_caption_*.png, the band y 1400-1600
   of the 1080x1920 frame): box within 2 px, glyph IoU >= 0.85.
2. Shadow: engine caption over a flat background, ring profile (luminance at 1-14 px from the
   glyphs, down/up/right/left, normalised to the far background) vs the median of 24 reference
   captions (tests/data/caption_shadow_profile.json): summed squared error <= 1.3 (soft 62 % shadow: 1.87).
3. Width: zdstyle/capfont.py is the caption font as Pillow lays it out now (every glyph's advance and ink edges,
   no kerning), timing.caption_width_px equals Pillow's ink width on 2,000 random strings of its characters, and
   on 12 captions drawn by finish.py it equals the drawn white letters' width to the pixel. If this fails after a
   font, size or Pillow change, re-run measure/caption_font_table.py.
"""
import json
import os
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PY = sys.executable
FIN = os.path.join(os.path.dirname(HERE), "finish.py")
OUT = tempfile.mkdtemp(prefix="zd_captest_")


def png(text, out):
    subprocess.run([PY, "-I", FIN, "--caption-png", text, out], check=True, capture_output=True)
    return np.array(Image.open(out))


def width_check():
    """capfont.py vs Pillow now, caption_width_px vs Pillow on random strings and vs finish.py's drawn letters."""
    import random
    from PIL import ImageFont
    sys.path.insert(0, os.path.dirname(HERE))
    from zdstyle import capfont, config, timing
    C = config.CAPTIONS
    font = ImageFont.truetype(C["font_file"], C["size_px"])
    problems = []
    if (capfont.FONT, capfont.SIZE) != (C["font"], C["size_px"]):
        problems.append(f"capfont is {capfont.FONT} {capfont.SIZE} px, config {C['font']} {C['size_px']} px")

    def ink(t):
        m, off = font.getmask2(t, mode="L")
        bb = m.getbbox()
        return (0, 0) if bb is None else (off[0] + bb[0], off[0] + bb[2])
    for ch, (adv, left, right) in capfont.GLYPHS.items():
        if (font.getlength(ch), ink(ch)) != (adv, (left, right)):
            problems.append(f"{ch!r}: Pillow {font.getlength(ch)} {ink(ch)}, table {adv} {(left, right)}")
    chars = "".join(capfont.GLYPHS)
    rnd = random.Random(7)
    strings = ["".join(rnd.choice(chars) for _ in range(rnd.randint(1, 24))) for _ in range(2000)]
    off = [s for s in strings if timing.caption_width_px(s) != (lambda i: i[1] - i[0])(ink(s))]
    if off:
        problems.append(f"{len(off)} of 2000 strings differ, e.g. {off[0]!r}")
    drawn = []
    for k, text in enumerate(["That's why the brakes", "so they couldn't grow", "self-cleaning air filters",
                              "Zouérat", "2.5 km", "22,000 tonnes", "50 °C", "medicine", "into your", "A", "f",
                              "keep this train"]):
        im = png(text, os.path.join(OUT, f"w{k}.png")).astype(int)
        lit = (im[..., 3] > 0) & (im[..., :3].min(axis=2) > 0)         # the white letters, over the black edge
        xs = np.nonzero(lit.any(axis=0))[0]
        if xs.max() + 1 - xs.min() != timing.caption_width_px(text):
            drawn.append(f"{text!r} drawn {xs.max() + 1 - xs.min()} vs {timing.caption_width_px(text)}")
    problems += drawn
    return not problems, ("; ".join(problems[:4]) if problems else
                          f"{len(capfont.GLYPHS)} glyphs, 2000 strings and 12 drawn captions exact")


def ref_mask(name):
    """White-text mask of the reference frame's band y 1400-1600 (darkest channel >= 225, glyph-sized blobs)."""
    return cv2.imread(os.path.join(DATA, name), cv2.IMREAD_GRAYSCALE) > 127


def main():
    ok_all, res = True, []
    for mask, text in [("ref_caption_she_told_the_crowd.png", "She told the crowd"), ("ref_caption_meaning.png", "Meaning")]:
        im = png(text, os.path.join(OUT, text.replace(" ", "_") + ".png"))[1400:1600]
        em = (im[..., 3] >= 128) & (im[..., 0] >= 200)
        rm = ref_mask(mask)
        ys, xs = np.nonzero(em)
        cols = np.arange(rm.shape[1])
        rm &= (cols[None, :] >= xs.min() - 30) & (cols[None, :] <= xs.max() + 30)
        ys2, xs2 = np.nonzero(rm)
        eb = [int(xs.min()), int(xs.max()), int(ys.min() + 1400), int(ys.max() + 1400)]
        rb = [int(xs2.min()), int(xs2.max()), int(ys2.min() + 1400), int(ys2.max() + 1400)]
        iou = float((em & rm).sum() / (em | rm).sum())
        ok = max(abs(a - b) for a, b in zip(eb, rb)) <= 2 and iou >= 0.85
        ok_all &= ok
        res.append(dict(text=text, engine_box=eb, ref_box=rb, iou=round(iou, 3), ok=ok))
        print(f"{'PASS' if ok else 'FAIL'} '{text}': box {eb} vs reference {rb}, glyph IoU {iou:.3f}")
    meas = json.load(open(os.path.join(DATA, "caption_shadow_profile.json")))
    im = png("She told the crowd", os.path.join(OUT, "She_told_the_crowd.png")).astype(np.float32) / 255
    a = im[..., 3:4]
    comp = (im[..., :3] * a + 0.33 * (1 - a)).mean(axis=2)
    L = comp[1420:1600]
    # same glyph mask rule as the reference measurement: composited pixel >= 225/255
    m = (L >= 225 / 255).astype(np.uint8)
    err, prof_out = 0.0, {}
    for dx, dy, name in [(0, 1, "down"), (0, -1, "up"), (1, 0, "right"), (-1, 0, "left")]:
        prof = []
        for d in range(1, 19):
            ring = (np.roll(np.roll(m, dy * d, axis=0), dx * d, axis=1) == 1) & (m == 0)
            prof.append(float(np.median(L[ring])))
        prof = np.array(prof) / np.mean(prof[-3:])
        prof_out[name] = [round(float(x), 3) for x in prof[:14]]
        err += float(np.sum((prof[1:14] - np.array(meas[name][1:14])) ** 2))
    ok = err <= 1.3
    ok_all &= ok
    res.append(dict(shadow_profile_err=round(err, 3), engine_profile=prof_out, ok=ok))
    print(f"{'PASS' if ok else 'FAIL'} shadow ring profile error {err:.3f} (soft 62 % shadow scored 1.87)")
    ok, detail = width_check()
    ok_all &= ok
    res.append(dict(width=detail, ok=ok))
    print(f"{'PASS' if ok else 'FAIL'} caption width vs Pillow and the drawn captions: {detail}")
    if "--json" in sys.argv:
        json.dump(res, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    print("ALL PASS" if ok_all else "SOME FAILED")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())

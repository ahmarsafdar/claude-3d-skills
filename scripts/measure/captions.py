#!/usr/bin/env python3
"""Burned-in caption timing, geometry and text for one Short.

    .venv/bin/python -I scripts/captions.py VIDEO.mp4 OUT.json [--crops DIR]

Reads only the caption band (70-88% of the height) at full resolution. A caption pixel is
white (darkest channel >= 230) with a darker pixel (by >= 70 levels) within 4 px: white text
with its dark shadow, which white walls and sky highlights do not have. Caption segments are
runs of frames whose text mask stays the same (XOR under 25% of the text pixels); each
segment's middle frame is OCR'd with tesseract.
"""
import argparse
import json
import os
import subprocess
import tempfile

import cv2
import numpy as np

FW, FH = 1080, 1920
Y0, Y1 = 1344, 1690


def band_frames(path):
    h = Y1 - Y0
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-an", "-sn", "-vf",
           f"scale={FW}:{FH},crop={FW}:{h}:0:{Y0}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=10 ** 8)
    n = FW * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, FW, 3)
    p.wait()


K5 = np.ones((9, 9), np.uint8)


def text_mask(rgb):
    g = rgb.min(axis=2)
    white = g >= 230
    lum = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    dark_near = cv2.erode(lum, K5)            # darkest value within 4 px
    m = white & (lum.astype(np.int16) - dark_near.astype(np.int16) >= 70)
    # keep blobs that look like glyph strokes: drop tiny specks
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 12
    return keep[lab]


def ocr(img):
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "c.png")
        # black text on white for tesseract
        cv2.imwrite(f, 255 - img)
        r = subprocess.run(["tesseract", f, "-", "--psm", "7", "-l", "eng"], capture_output=True, text=True)
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("out"); ap.add_argument("--crops")
    a = ap.parse_args()
    fps = 30000 / 1001
    boxes, small = [], []
    for i, rgb in enumerate(band_frames(a.video)):
        m = text_mask(rgb)
        ys, xs = np.nonzero(m)
        if len(xs) >= 150:
            boxes.append([int(len(xs)), int(xs.min()), int(xs.max()), int(ys.min() + Y0), int(ys.max() + Y0)])
        else:
            boxes.append([int(len(xs)), -1, -1, -1, -1])
        small.append(cv2.resize(m.astype(np.uint8), (FW // 4, (Y1 - Y0) // 4), interpolation=cv2.INTER_AREA) > 0)
    n = len(boxes)
    # segments of a stable caption
    segs, start = [], None
    for i in range(n):
        on = boxes[i][0] >= 150
        if start is None:
            if on:
                start = i
            continue
        changed = not on
        if on:
            a_, b_ = small[i - 1], small[i]
            union = np.logical_or(a_, b_).sum()
            changed = union > 0 and np.logical_xor(a_, b_).sum() / union > 0.25
        if changed:
            segs.append((start, i - 1))
            start = i if on else None
    if start is not None:
        segs.append((start, n - 1))
    segs = [(s, e) for s, e in segs if e - s + 1 >= 3]
    want = {(s + e) // 2 for s, e in segs}
    masks = {i: text_mask(rgb) for i, rgb in enumerate(band_frames(a.video)) if i in want}
    out = []
    if a.crops:
        os.makedirs(a.crops, exist_ok=True)
    for s, e in segs:
        mid = (s + e) // 2
        m = masks[mid]
        ys, xs = np.nonzero(m)
        box = [int(xs.min()), int(xs.max()), int(ys.min() + Y0), int(ys.max() + Y0)]
        crop = (m[max(0, ys.min() - 10):ys.max() + 10, max(0, xs.min() - 10):xs.max() + 10] * 255).astype(np.uint8)
        # glyph height: median height of components (letters) in the mask
        nn, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        hts = st[1:, cv2.CC_STAT_HEIGHT]
        txt = ocr(crop)
        if a.crops and len(out) < 400:
            cv2.imwrite(os.path.join(a.crops, f"{s:05d}.png"), crop)
        out.append(dict(start=s, end=e, t0=round(s / fps, 3), t1=round((e + 1) / fps, 3),
                        dur=round((e - s + 1) / fps, 3), text=txt, words=len(txt.split()),
                        box=box, cx=round((box[0] + box[1]) / 2, 1), glyph_h_med=int(np.median(hts)) if len(hts) else 0,
                        lines=1 + int((box[3] - box[2]) > 1.9 * np.percentile(hts, 90)) if len(hts) else 0))
    cover = sum(1 for b in boxes if b[0] >= 150) / max(n, 1)
    json.dump(dict(frames=n, caption_frames_frac=round(cover, 3), segments=out), open(a.out, "w"), indent=1)
    print(a.video, n, "frames;", len(out), "caption segments; on-screen", f"{cover:.0%}")


if __name__ == "__main__":
    main()

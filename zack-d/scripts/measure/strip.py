#!/usr/bin/env python3
"""Tile chosen frames of a video into one labelled PNG (for looking at frames, not measuring).

    .venv/bin/python -I scripts/strip.py VIDEO OUT.png 10 20 30-40 [--w 270] [--cols 8] [--step 1]

Frame specs are 0-based frame indices; A-B is inclusive and uses --step.
"""
import argparse
import subprocess

import cv2
import numpy as np


def parse(specs, step):
    out = []
    for s in specs:
        if "-" in s:
            a, b = s.split("-")
            out += list(range(int(a), int(b) + 1, step))
        else:
            out.append(int(s))
    return sorted(set(out))


def grab(path, idx, w):
    h = int(round(w * 16 / 9 / 2) * 2)
    want, got = set(idx), {}
    last = max(idx)
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-an", "-sn", "-vf", f"scale={w}:{h}:flags=area",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=10 ** 8)
    n = w * h * 3
    i = 0
    while i <= last:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        if i in want:
            got[i] = np.frombuffer(b, np.uint8).reshape(h, w, 3).copy()
        i += 1
    p.kill()
    return got, h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("out"); ap.add_argument("frames", nargs="+")
    ap.add_argument("--w", type=int, default=270); ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--step", type=int, default=1); ap.add_argument("--fps", type=float, default=29.97)
    a = ap.parse_args()
    idx = parse(a.frames, a.step)
    got, h = grab(a.video, idx, a.w)
    tiles = []
    for i in idx:
        im = got.get(i, np.zeros((h, a.w, 3), np.uint8))
        im = im.copy()
        lab = f"{i} {i / a.fps:.2f}s"
        cv2.rectangle(im, (0, 0), (a.w, 22), (0, 0, 0), -1)
        cv2.putText(im, lab, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(im)
    while len(tiles) % a.cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[r:r + a.cols]) for r in range(0, len(tiles), a.cols)]
    cv2.imwrite(a.out, np.vstack(rows))
    print(a.out, len(idx), "frames")


if __name__ == "__main__":
    main()

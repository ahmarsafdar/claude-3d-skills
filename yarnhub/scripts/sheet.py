#!/usr/bin/env python3
"""A labelled contact sheet of stills (yarnhub skill; needs Pillow: run it with $PY).

    $PY -I sheet.py DIR --match "look_*.png" --out out/look_sheet.jpg [--cols 4] [--width 480] [--labels DIR/look.json]
    $PY -I sheet.py a.png b.png c.png --out sheet.jpg

Each still gets its file name (or, with --labels, "<shot> <type> <move>  median NN %" from look_check.py's json)
under it. One picture to look at instead of twenty: the look check, the overlay preview and the frame review all
end in a sheet like this.
"""
import argparse
import fnmatch
import json
import os

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for p in ("~/Library/Fonts/Montserrat-SemiBold.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/System/Library/Fonts/Helvetica.ttc"):
        p = os.path.expanduser(p)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", nargs="+", help="a folder (with --match) or image files")
    ap.add_argument("--match", default="*.png")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--width", type=int, default=480, help="width of each still on the sheet")
    ap.add_argument("--labels", help="look_check.py's json, for shot, type, move and median on each label")
    a = ap.parse_args()
    files = []
    for s in a.src:
        if os.path.isdir(s):
            files += [os.path.join(s, f) for f in sorted(os.listdir(s)) if fnmatch.fnmatch(f, a.match)]
        else:
            files.append(s)
    if not files:
        raise SystemExit("sheet.py: no stills found")
    lab = {}
    if a.labels and os.path.exists(a.labels):
        for x in json.load(open(a.labels)).get("stills", []):
            lab[x["file"]] = f"{x['label']}  {x.get('type', '')} / {x.get('move', '')}   median {x['p50']:.0f} %"
    ims = [Image.open(f).convert("RGB") for f in files]
    w = a.width
    hs = [round(im.height * w / im.width) for im in ims]
    h, bar, gap = max(hs), 26, 6
    cols = min(a.cols, len(ims))
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (w + gap) + gap, rows * (h + bar + gap) + gap), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    f = font(15)
    for k, (im, path) in enumerate(zip(ims, files)):
        x, y = gap + (k % cols) * (w + gap), gap + (k // cols) * (h + bar + gap)
        sheet.paste(im.resize((w, hs[k]), Image.LANCZOS), (x, y))
        d.text((x + 4, y + h + 4), lab.get(os.path.basename(path), os.path.splitext(os.path.basename(path))[0]),
               fill=(235, 235, 235), font=f)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    sheet.save(a.out, quality=90)
    print(f"sheet: {len(ims)} stills, {sheet.width}x{sheet.height} -> {a.out}")


if __name__ == "__main__":
    main()

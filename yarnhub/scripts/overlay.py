#!/usr/bin/env python3
"""The graphics kit as transparent frames: slug, name, spec and photo cards, dialogue captions, labels, optics
(yarnhub skill; plain Python with Pillow: run it with $PY -I).

    $PY -I $YH/scripts/overlay.py PROJECT --check                 the cards' problems, nothing written
    $PY -I $YH/scripts/overlay.py PROJECT --preview               each card on its shot, out/overlay_preview/ + a sheet
    $PY -I $YH/scripts/overlay.py PROJECT [--frames 1-400]        renders/overlay/ov_####.png, one per film frame
        [--bg renders/final] [--ink light|dark] [--out renders/overlay] [--only 3,7]

It reads plan/cards.json (from plan_shots.py), plan/tracks.json (from build.py: where each caption's speaker and
each label's point are on screen) and film.json. Sizes are the reference films', as shares of the frame height
(yhstyle/config.py GRAPHICS; references/graphics.md has the kit and each card's options):
  slug    date and place, bold capitals typed on letter by letter, upper left ("at": "top" centres it)
  name    a person's first appearance: name in heavy capitals, rank / role / unit in light capitals, left third;
          "portrait": an archive photograph shown black and white beside the 3D likeness (needs "credit")
  spec    a machine's first appearance: "category", bold "title", a short list of figures
  say     a spoken line: white capitals, no box, one or two centred lines beside the speaker at 60-75 % height
  label   a floating label on a tracked point, with a leader line ("box": true for a readout)
          ("x", "y": a caption's centre or a label's point fixed by hand, 0-1 from the top left: the AI route's
          clips carry no tracks)
  optic   the mask of a view through a sight, slit, binoculars, scope or periscope, or a fighter's reflector sight
          (a ring and a dot, no mask); "image": your own reticle
  photo   the epilogue's photograph, half the frame wide, with a strip naming the person and the credit;
          "full": true for a full-frame archive insert
Ink is off-white on a dark picture and near-black on a bright one: read from the picture under the card when the
frames exist (--bg, default renders/final, then the look stills), else off-white; a card's own "ink" wins.
--check stops (exit 2) on a placeholder left in a card, a missing photograph or credit, text outside the safe
area, two cards on top of each other, a caption with no room, and a label whose point never shows.
Missing weights of the typeface are named once; the nearest installed weight stands in.
"""
import argparse
import io
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yhstyle import config  # noqa: E402

G = config.GRAPHICS
SAFE = 0.045                                       # text keeps this share of the frame clear at every edge
SS = 2                                             # text is drawn at twice the size and scaled down
PLACEHOLDER = ("TODO", "LOREM", "XXXX", "TBD", "PLACEHOLDER")
FALLBACK_FONTS = ("/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                  "/Library/Fonts/Arial.ttf")
notes = []


def jload(p, default=None):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return default


# ------------------------------------------------------------------------------------------------- type
_font_file, _fonts = {}, {}


def font_file(weight):
    if weight in _font_file:
        return _font_file[weight]
    found = None
    for k, name in enumerate(config.FONT_FILES[weight]):
        for d in config.FONT_DIRS:
            for ext in (".ttf", ".otf"):
                p = os.path.join(os.path.expanduser(d), name + ext)
                if os.path.exists(p):
                    found = p
                    if k:
                        notes.append(f"typeface: {config.FONT_FILES[weight][0]} is not installed; {name} stands in "
                                     f"for the {weight} weight")
                    break
            if found:
                break
        if found:
            break
    if not found:
        found = next((p for p in FALLBACK_FONTS if os.path.exists(p)), None)
        notes.append(f"typeface: no Montserrat found for the {weight} weight (looked in "
                     f"{', '.join(config.FONT_DIRS)}); {os.path.basename(found) if found else 'the built-in font'} "
                     "stands in. The kit is drawn for Montserrat: ask before downloading it.")
    _font_file[weight] = found
    return found


def font(weight, cap_px):
    """A font whose capital letters stand cap_px tall."""
    key = (weight, int(round(cap_px * 4)))
    if key not in _fonts:
        p = font_file(weight)
        if p is None:
            _fonts[key] = ImageFont.load_default()
        else:
            probe = ImageFont.truetype(p, 200)
            box = probe.getbbox("H")
            _fonts[key] = ImageFont.truetype(p, max(6, int(round(200 * cap_px / max(1, box[3] - box[1])))))
    return _fonts[key]


def text_block(lines, ink, align="left", gap=0.85, shadow=None):
    """Lines of capitals as one RGBA sprite. lines: [(text, weight, cap height in px)]. Returns (image, width,
    height) at frame size; the block's box is the capitals' own (descenders and the shadow hang outside it)."""
    shadow = G.get("shadow", 0.0) if shadow is None else shadow
    rows, y, wmax = [], 0.0, 0.0
    for k, (text, weight, cap) in enumerate(lines):
        f = font(weight, cap * SS)
        w = f.getlength(text) / SS
        if k:
            y += gap * cap
        rows.append((text, f, w, y, cap))
        y += cap
        wmax = max(wmax, w)
    pad = int(max(c for _, _, c in lines) * 0.9) + 2
    W, H = int(wmax + 2 * pad) + 1, int(y + 2 * pad) + 1
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    for text, f, w, yy, cap in rows:
        x = pad + (0 if align == "left" else (wmax - w) / 2 if align == "center" else wmax - w)
        dr.text((x * SS, (pad + yy + cap) * SS), text, font=f, fill=tuple(ink) + (255,), anchor="ls")
    if shadow and sum(ink) > 380:                        # a soft dark halo keeps off-white type readable on a bright patch
        a = im.getchannel("A").filter(ImageFilter.GaussianBlur(max(c for _, _, c in lines) * SS * 0.28))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(a.point(lambda v: int(min(255, v * 1.6) * shadow)))
        sh.alpha_composite(im)
        im = sh
    im = im.resize((W, H), Image.LANCZOS)
    return dict(im=im, pad=pad, w=wmax, h=y)


def wrap2(text, weight, cap, max_w):
    """One line, or two balanced ones when it is long or wider than max_w."""
    words = text.split()
    f = font(weight, cap * SS)
    if len(words) <= 3 and f.getlength(text) / SS <= max_w:
        return [text]
    best = None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        w = max(f.getlength(a), f.getlength(b)) / SS
        if best is None or w < best[0]:
            best = (w, [a, b])
    return best[1] if best else [text]


# ------------------------------------------------------------------------------------------------- pieces
def with_alpha(im, alpha):
    if alpha >= 0.999:
        return im
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    return out


def paste(canvas, im, x, y, alpha=1.0):
    """Alpha-composite im at (x, y), clipped to the canvas."""
    if alpha <= 0.003:
        return
    x, y = int(round(x)), int(round(y))
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.width, x + im.width), min(canvas.height, y + im.height)
    if x1 <= x0 or y1 <= y0:
        return
    part = im.crop((x0 - x, y0 - y, x1 - x, y1 - y)) if (x0 != x or y0 != y or x1 != x + im.width
                                                         or y1 != y + im.height) else im
    canvas.alpha_composite(with_alpha(part, alpha), (x0, y0))


def fade(card, f, fps, fin=True, fout=True):
    a = 1.0
    if fin and G["fade_in"] > 0:
        a = min(a, (f - card["f0"] + 1) / max(1.0, G["fade_in"] * fps))
    if fout and G["fade_out"] > 0:
        a = min(a, (card["f1"] - f + 1) / max(1.0, G["fade_out"] * fps))
    return max(0.0, min(1.0, a))


def photo(path, w, h, grey=True, centering=(0.5, 0.35)):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im).convert("RGB")
    if grey:
        im = ImageOps.grayscale(im).convert("RGB")
    return ImageOps.fit(im, (int(w), int(h)), Image.LANCZOS, centering=centering).convert("RGBA")


def optic_mask(kind, W, H, reticle=True):
    """Black outside the optic's aperture, a soft edge, and a plain reticle (ESTIMATE: a neutral drawing; give the
    card "image" for the true reticle of the sight in the story)."""
    u = min(W, H)
    cx, cy = W / 2, H / 2
    if kind == "reflector":
        # a fighter's reflector sight magnifies nothing and masks nothing: a ring and a dot of light on a glass
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if reticle:
            dr = ImageDraw.Draw(im)
            lw, ink, r = max(2, int(round(u * 0.0028))), (255, 196, 92, 215), u * 0.115
            dr.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ink, width=lw)
            dr.ellipse((cx - lw * 1.6, cy - lw * 1.6, cx + lw * 1.6, cy + lw * 1.6), fill=ink)
            im = Image.alpha_composite(im.filter(ImageFilter.GaussianBlur(u * 0.004)), im)   # a little glow
        return im
    hole = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(hole)
    if kind == "slit":
        w, h = W * 0.88, u * 0.20
        d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=h * 0.18, fill=255)
        blur = u * 0.012
    elif kind == "binoculars":
        r, off = u * 0.40, u * 0.24
        for s in (-1, 1):
            d.ellipse((cx + s * off - r, cy - r, cx + s * off + r, cy + r), fill=255)
        blur = u * 0.008
    elif kind == "periscope":
        w, h = min(W * 0.82, u * 1.25), u * 0.62
        d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=u * 0.05, fill=255)
        blur = u * 0.008
    else:                                           # sight, scope
        r = u * (0.44 if kind == "scope" else 0.46)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        blur = u * 0.006
    hole = hole.filter(ImageFilter.GaussianBlur(blur))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.putalpha(hole.point(lambda v: 255 - v))
    if reticle and kind in ("sight", "scope", "periscope"):
        lw = max(1, int(round(u * 0.0016)))
        ink = (8, 8, 8, 205)
        r = u * 0.44
        dr = ImageDraw.Draw(im)
        gapc = u * 0.022
        if kind == "scope":
            dr.line((cx - r, cy, cx - gapc, cy), fill=ink, width=lw)
            dr.line((cx + gapc, cy, cx + r, cy), fill=ink, width=lw)
            dr.line((cx, cy - r, cx, cy - gapc), fill=ink, width=lw)
            dr.line((cx, cy + gapc, cx, cy + r), fill=ink, width=lw)
        else:
            dr.line((cx, cy + gapc, cx, cy + r * 0.9), fill=ink, width=lw)
            for s in (-1, 1):
                dr.line((cx + s * gapc, cy, cx + s * r * 0.55, cy), fill=ink, width=lw)
                for k in (1, 2, 3):
                    x = cx + s * (gapc + (r * 0.55 - gapc) * k / 3)
                    dr.line((x, cy - u * 0.008, x, cy + u * 0.008), fill=ink, width=lw)
    return im


# ------------------------------------------------------------------------------------------------- the film
class Film:
    def __init__(self, root, a):
        self.root = root
        self.film = jload(os.path.join(root, "film.json")) or sys.exit("overlay.py: no film.json in " + root)
        self.cards = jload(os.path.join(root, "plan", "cards.json"))
        if self.cards is None:
            sys.exit("overlay.py: no plan/cards.json: run plan_shots.py")
        self.shots = jload(os.path.join(root, "plan", "shots.json"), [])
        self.tracks = jload(os.path.join(root, "plan", "tracks.json"), {}) or {}
        self.W, self.H = int(self.film["width"]), int(self.film["height"])
        self.fps = float(self.film.get("fps", config.FPS))
        self.frames = int(self.film["frames"])
        self.bg_dirs = [a.bg] if a.bg else ["renders/final", "renders/review"]
        self.force_ink = a.ink
        self.ai = self.film.get("route") == "ai"            # clips, no build: nothing is tracked
        self.problems, self.boxes, self.cache = [], {}, {}

    # ---- the picture under the cards
    def shot_at(self, f):
        return next((s for s in self.shots if s["f0"] <= f <= s["f1"]), None)

    def background(self, f):
        for d in self.bg_dirs:
            for nm in (f"f_{f:04d}.png", f"f_{f:04d}.jpg"):
                p = os.path.join(self.root, d, nm)
                if os.path.exists(p):
                    return Image.open(p).convert("RGB").resize((self.W, self.H), Image.BILINEAR), "frame"
        s = self.shot_at(f)
        if s:
            p = os.path.join(self.root, "renders", "stills", f"look_{s['name']}.png")
            if os.path.exists(p):
                return Image.open(p).convert("RGB").resize((self.W, self.H), Image.BILINEAR), "still"
        return None, None

    def ink_for(self, card, box, f):
        if card.get("ink") in ("light", "dark"):
            return G[card["ink"]]
        if self.force_ink:
            return G[self.force_ink]
        bg, _ = self.background(f)
        if bg is None:
            return G["light"]
        x0, y0, x1, y1 = [int(v) for v in box]
        reg = bg.crop((max(0, x0), max(0, y0), min(self.W, max(x1, x0 + 2)), min(self.H, max(y1, y0 + 2))))
        px = reg.convert("L").resize((16, 8), Image.BILINEAR).tobytes()
        return G["dark"] if sum(px) / len(px) > 150 else G["light"]

    def clear_side(self, f, y0, y1):
        """The side third with less going on in it at this height (the flatter patch of the picture), for a line
        whose speaker is off screen: "left" or "right". Left when there is no picture to read yet."""
        bg, _ = self.background(f)
        if bg is None:
            return "left"
        busy = {}
        for side, (x0, x1) in (("left", (0.08, 0.40)), ("right", (0.60, 0.92))):
            px = bg.crop((int(x0 * self.W), int(y0), int(x1 * self.W), int(y1))).convert("L").resize((32, 12)).tobytes()
            m = sum(px) / len(px)
            busy[side] = sum((v - m) ** 2 for v in px) / len(px)
        return "right" if busy["right"] < busy["left"] * 0.8 else "left"

    def optic_at(self, f):
        return any(c["kind"] == "optic" and c["f0"] <= f <= c["f1"] for c in self.cards)

    def track(self, i, f):
        t = self.tracks.get(str(i))
        if not t or not t.get("frames"):
            return None
        rows = t["frames"]
        k = min(max(f - rows[0][0], 0), len(rows) - 1)
        r = rows[k]
        return (r[1], r[2], bool(r[3])) if rows[0][0] <= f <= rows[-1][0] or k in (0, len(rows) - 1) else None

    def problem(self, i, card, text):
        self.problems.append(f"card {i} ({card['kind']} at {card['t0']:.1f} s): {text}")

    def texts(self, card):
        out = [str(card.get(k, "")) for k in ("name", "title", "text", "category", "caption", "credit")]
        return out + [str(x) for x in card.get("lines", [])]

    def file_of(self, i, card, key):
        p = card.get(key)
        if not p:
            return None
        full = p if os.path.isabs(p) else os.path.join(self.root, p)
        if not os.path.exists(full):
            self.problem(i, card, f"\"{key}\": no file {p}")
            return None
        return full

    # ---- each kind lays itself out once: a list of (sprite, x, y) and the box its text takes
    def layout(self, i, card):
        if i in self.cache:
            return self.cache[i]
        W, H, kind = self.W, self.H, card["kind"]
        u = H if W >= H else H * 0.62                     # sizes follow the frame height; a vertical frame's are smaller
        parts, box, extra = [], None, {}
        fmid = (card["f0"] + card["f1"]) // 2
        if kind == "slug":
            cap = G["slug_cap"] * u
            lines = [str(x).upper() for x in card.get("lines", [])]
            f = font("bold", cap * SS)
            wmax = max([f.getlength(x) / SS for x in lines] or [0])
            hh = len(lines) * cap + max(0, len(lines) - 1) * cap * 0.85
            centred = card.get("at") == "top"
            x = (W - wmax) / 2 if centred else G["slug_inset"] * W
            y = (0.09 if centred else 0.12) * H
            box = (x, y, x + wmax, y + hh)
            extra.update(lines=lines, cap=cap, centred=centred, ink=self.ink_for(card, box, card["f1"] - 2))
        elif kind in ("name", "spec"):
            right = str(card.get("side", "left" if kind == "name" else "right")).lower() == "right"
            if kind == "name":
                lines = [(str(card.get("name", "")).upper(), "heavy", G["name_cap"] * u)]
                lines += [(str(x).upper(), "light", G["detail_cap"] * u) for x in card.get("lines", [])]
            else:
                lines = ([(str(card["category"]).upper(), "light", G["detail_cap"] * u)] if card.get("category") else [])
                lines += [(str(card.get("title", "")).upper(), "bold", G["spec_cap"] * u)]
                lines += [(str(x).upper(), "light", G["detail_cap"] * u) for x in card.get("lines", [])]
            pw = G["portrait_w"] * W
            pf = self.file_of(i, card, "portrait") if kind == "name" else None
            ph = pw * 1.25 if pf else 0.0
            probe = text_block(lines, G["light"], shadow=0)
            tw, th = probe["w"], probe["h"]
            gap = 0.03 * u if pf else 0.0
            if kind == "name":
                x = W * (1 - 0.07) - max(tw, pw if pf else 0) if right else W * 0.07
                top = (H - (ph + gap + th)) * 0.52 if pf else float(card.get("y", 0.64)) * H
            else:
                x = W * (1 - 0.07) - tw if right else (W * 0.07 if str(card.get("side", "")).lower() == "left" else W * 0.62)
                x = min(x, W * (1 - SAFE) - tw)
                top = float(card.get("y", 0.24)) * H
            if pf:
                px = x + (max(tw, pw) - pw if right else 0)
                parts.append((photo(pf, pw, ph), px, top))
                key = Image.new("RGBA", (int(pw) + 4, int(ph) + 4), (0, 0, 0, 0))
                ImageDraw.Draw(key).rectangle((0, 0, int(pw) + 3, int(ph) + 3), outline=tuple(G["light"]) + (190,), width=2)
                parts.append((key, px - 2, top - 2))
            ty = top + ph + gap
            tx = x + (max(tw, pw if pf else 0) - tw if right else 0)
            box = (tx, ty, tx + tw, ty + th)
            ink = self.ink_for(card, box, fmid)
            blk = text_block(lines, ink, align="right" if right else "left")
            parts.append((blk["im"], tx - blk["pad"], ty - blk["pad"]))
            if pf:
                box = (min(tx, x), top, max(tx + tw, x + pw), ty + th)
        elif kind == "say":
            cap = G["say_cap"] * u
            text = str(card.get("text", "")).upper()
            rows = wrap2(text, "medium", cap, W * 0.36)
            probe = text_block([(r, "medium", cap) for r in rows], G["light"], align="center", shadow=0)
            tw, th = probe["w"], probe["h"]
            tr = self.track(i, card["f0"])
            side = str(card.get("side", "auto")).lower()
            y_lo, y_hi = G["say_y"]
            if "x" in card and "y" in card:
                cx, cy = float(card["x"]) * W, float(card["y"]) * H
            elif self.optic_at(card["f0"]):               # inside an optic's aperture: centred, low in the circle
                cx, cy = 0.5 * W, 0.70 * H
            elif tr and tr[2] and -0.1 <= tr[0] <= 1.1 and -0.1 <= tr[1] <= 1.1:
                to_right = side == "right" or (side == "auto" and tr[0] < 0.5)
                cx = (tr[0] + (0.24 if to_right else -0.24)) * W
                cy = min(max(tr[1] + 0.14, y_lo + 0.02), y_hi - 0.02) * H
            else:                                        # the speaker is off screen: the clearer side third
                cy = (y_lo + y_hi) / 2 * H
                if side == "auto":
                    side = self.clear_side(card["f0"], cy - 0.07 * H, cy + 0.07 * H)
                cx = (0.74 if side == "right" else 0.26) * W
                if str(i) not in self.tracks and card.get("speaker"):
                    self.problem(i, card, "clips carry no screen tracks: give the line \"x\" and \"y\" (0-1 from the top "
                                          "left: the caption's centre, beside the speaker in the clip)" if self.ai else
                                 "no screen track for its speaker (plan/tracks.json is older than the plan): "
                                 "run build.py, or give the card \"x\" and \"y\"")
            cx = min(max(cx, W * SAFE + tw / 2), W * (1 - SAFE) - tw / 2)
            box = (cx - tw / 2, cy - th / 2, cx + tw / 2, cy + th / 2)
            ink = self.ink_for(card, box, card["f0"])
            blk = text_block([(r, "medium", cap) for r in rows], ink, align="center")
            parts.append((blk["im"], box[0] - blk["pad"], box[1] - blk["pad"]))
            if len(text.split()) > 6:
                self.problem(i, card, f"{len(text.split())} words: a caption is one to six")
            if tw > W * 0.5:
                self.problem(i, card, "the caption is wider than half the frame: shorten the line")
        elif kind == "label":
            cap = G["label_cap"] * u
            text = str(card.get("text", "")).upper()
            ink = G[card["ink"]] if card.get("ink") in ("light", "dark") else G[self.force_ink or "light"]
            blk = text_block([(text, "bold", cap)], ink, align="center")
            if card.get("box"):                           # a readout: the text in a thin frame on a dark plate
                m = int(cap * 0.7)
                im = Image.new("RGBA", (int(blk["w"]) + 2 * m, int(blk["h"]) + 2 * m), (10, 10, 10, 150))
                ImageDraw.Draw(im).rectangle((0, 0, im.width - 1, im.height - 1), outline=tuple(ink) + (220,), width=2)
                im.alpha_composite(blk["im"].crop((blk["pad"] - m, blk["pad"] - m, blk["pad"] - m + im.width,
                                                   blk["pad"] - m + im.height)))
                extra.update(sprite=im, sw=im.width, sh=im.height)
            else:
                extra.update(sprite=blk["im"], pad=blk["pad"], sw=blk["w"], sh=blk["h"])
            extra.update(ink=ink, cap=cap, rise=float(card.get("rise", 0.07)) * H)
            if "x" in card and "y" in card:               # the point fixed by hand: a clip has no tracks
                fx, fy = float(card["x"]), float(card["y"])
                box = (fx * W - extra["sw"] / 2, fy * H - extra["rise"] - extra["sh"],
                       fx * W + extra["sw"] / 2, fy * H - extra["rise"])
            elif str(i) not in self.tracks:
                self.problem(i, card, "clips carry no screen tracks: give the label \"x\" and \"y\" (0-1 from the top "
                                      "left: the point it names in the clip)" if self.ai else
                             f"no screen track for {card.get('at')!r}: run build.py after the plan changes")
            else:
                seen = [r for r in self.tracks[str(i)]["frames"] if r[3] and 0.02 <= r[1] <= 0.98 and 0.08 <= r[2] <= 0.98]
                if not seen:
                    self.problem(i, card, f"its point {card.get('at')!r} is never in the picture while the label is up")
                else:
                    r = seen[len(seen) // 2]
                    box = (r[1] * W - extra["sw"] / 2, r[2] * H - extra["rise"] - extra["sh"],
                           r[1] * W + extra["sw"] / 2, r[2] * H - extra["rise"])
        elif kind == "optic":
            pf = self.file_of(i, card, "image")
            if pf:
                im = Image.open(pf).convert("RGBA").resize((W, H), Image.LANCZOS)
            else:
                im = optic_mask(str(card.get("optic", "sight")), W, H, card.get("reticle", True))
            parts.append((im, 0, 0))
        elif kind == "photo":
            pf = self.file_of(i, card, "image")
            if not card.get("image"):
                self.problem(i, card, "a photo card needs \"image\": the photograph's file in the project")
            if not card.get("credit"):
                self.problem(i, card, "its photograph needs a \"credit\": who holds it and the licence")
            if pf:
                src = ImageOps.exif_transpose(Image.open(pf)).convert("RGB")
                if card.get("grey"):
                    src = ImageOps.grayscale(src).convert("RGB")
                full = bool(card.get("full"))
                pw = W * (1.0 if full else G["photo_w"])
                ph = pw * src.height / src.width
                hmax = H * (1.0 if full else 0.74)
                if ph > hmax:
                    pw, ph = pw * hmax / ph, hmax
                right = str(card.get("side", "left")).lower() == "right"
                cx = W / 2 if full else W * (0.64 if right else 0.36)
                x, y = cx - pw / 2, (H - ph) / 2 - (0 if full else 0.02 * H)
                im = src.resize((int(pw), int(ph)), Image.LANCZOS).convert("RGBA")
                lines = [(str(card["caption"]).upper(), "bold", G["detail_cap"] * u)] if card.get("caption") else []
                if card.get("credit"):
                    lines.append((str(card["credit"]), "light", G["detail_cap"] * u * 0.78))
                if lines:                                 # the strip inside the photograph's lower edge
                    blk = text_block(lines, G["light"], shadow=0)
                    m = G["detail_cap"] * u * 0.9
                    sh = int(blk["h"] + 2 * m)
                    strip = Image.new("RGBA", (im.width, sh), (8, 8, 8, 185))
                    im.alpha_composite(strip, (0, im.height - sh))
                    im.alpha_composite(blk["im"], (int(m - blk["pad"]), int(im.height - sh + m - blk["pad"])))
                    if blk["w"] > im.width - 2 * m:
                        self.problem(i, card, "the caption or credit is wider than the photograph: shorten it")
                if full:
                    back = Image.new("RGBA", (W, H), (0, 0, 0, 255))
                    back.alpha_composite(im, (int(x), int(y)))
                    parts.append((back, 0, 0))
                else:
                    key = Image.new("RGBA", (im.width + 6, im.height + 6), (0, 0, 0, 0))
                    ImageDraw.Draw(key).rectangle((0, 0, im.width + 5, im.height + 5),
                                                  outline=tuple(G["light"]) + (215,), width=3)
                    parts.append((im, x, y))
                    parts.append((key, x - 3, y - 3))
                    box = (x, y, x + pw, y + ph)
        else:
            self.problem(i, card, f"unknown kind (one of slug, name, spec, say, label, optic, photo)")
        if any(w in t.upper() for t in self.texts(card) for w in PLACEHOLDER):
            self.problem(i, card, "a placeholder is still in its text")
        if kind in ("name", "photo") and card.get("portrait") and not card.get("credit"):
            self.problem(i, card, "its portrait needs a \"credit\": who holds it and the licence")
        if box and kind != "photo":
            x0, y0, x1, y1 = box
            if x0 < W * SAFE - 1 or x1 > W * (1 - SAFE) + 1 or y0 < H * SAFE - 1 or y1 > H * (1 - SAFE) + 1:
                self.problem(i, card, f"its text runs outside the safe area (x {x0 / W:.2f}-{x1 / W:.2f}, "
                                      f"y {y0 / H:.2f}-{y1 / H:.2f}): shorten it or move the card")
        if box:
            self.boxes[i] = box
        self.cache[i] = dict(parts=parts, box=box, **extra)
        return self.cache[i]

    def draw(self, canvas, i, card, f):
        L = self.layout(i, card)
        kind, fps = card["kind"], self.fps
        if kind == "slug":
            n = int((f - card["f0"] + 1) / fps * G["type_cps"])
            a = fade(card, f, fps, fin=False)
            shown, y = n, L["box"][1]
            for line in L["lines"]:
                part = line[:max(0, shown)]
                shown -= len(line)
                if part:
                    key = ("slug", line, len(part), tuple(L["ink"]))
                    if key not in self.cache:
                        self.cache[key] = text_block([(part, "bold", L["cap"])], L["ink"])
                    blk = self.cache[key]
                    x = L["box"][0]
                    if L["centred"]:                       # each line centred on its own full width
                        fw = font("bold", L["cap"] * SS).getlength(line) / SS
                        x = (self.W - fw) / 2
                    paste(canvas, blk["im"], x - blk["pad"], y - blk["pad"], a)
                y += L["cap"] * 1.85
        elif kind == "label":
            tr = (float(card["x"]), float(card["y"]), True) if "x" in card and "y" in card else self.track(i, f)
            if not tr or not tr[2] or not (0.0 <= tr[0] <= 1.0 and 0.0 <= tr[1] <= 1.0):
                return
            a = fade(card, f, fps)
            px, py = tr[0] * self.W, tr[1] * self.H
            x, y = px - L["sw"] / 2, py - L["rise"] - L["sh"]
            x = min(max(x, self.W * SAFE), self.W * (1 - SAFE) - L["sw"])
            y = max(y, self.H * SAFE)
            line = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
            dr = ImageDraw.Draw(line)
            lw = max(1, int(round(self.H * 0.0016)))
            y_from = y + L["sh"] + L["cap"] * 0.6
            if py - L["cap"] * 0.5 > y_from:
                dr.line((x + L["sw"] / 2, y_from, px, py - L["cap"] * 0.5), fill=tuple(L["ink"]) + (175,), width=lw)
            paste(canvas, line, 0, 0, a)
            paste(canvas, L["sprite"], x - L.get("pad", 0), y - L.get("pad", 0), a)
        else:
            a = 1.0 if kind in ("say", "optic") else fade(card, f, fps)
            for k, (im, x, y) in enumerate(L["parts"]):
                if kind == "photo" and card.get("full") and card.get("push", True):
                    s = 1.0 + 0.03 * (f - card["f0"]) / max(1, card["f1"] - card["f0"])     # a slow push on a still
                    w, h = int(im.width * s), int(im.height * s)
                    im = im.resize((w, h), Image.BILINEAR).crop(((w - self.W) // 2, (h - self.H) // 2,
                                                                 (w - self.W) // 2 + self.W, (h - self.H) // 2 + self.H))
                paste(canvas, im, x, y, a)

    def overlaps(self):
        rows = [(i, c) for i, c in enumerate(self.cards) if i in self.boxes and c["kind"] not in ("optic",)]
        for a in range(len(rows)):
            for b in range(a + 1, len(rows)):
                (i, c), (j, d) = rows[a], rows[b]
                if c["f1"] < d["f0"] or d["f1"] < c["f0"]:
                    continue
                A, B = self.boxes[i], self.boxes[j]
                if min(A[2], B[2]) - max(A[0], B[0]) > 4 and min(A[3], B[3]) - max(A[1], B[1]) > 4:
                    self.problem(j, d, f"sits on top of card {i} ({c['kind']}) while both are up: move one "
                                       "(\"side\", \"y\", \"x\") or stagger them")

    def frame(self, f, only=None):
        canvas = None
        order = sorted(range(len(self.cards)), key=lambda i: (self.cards[i]["kind"] != "photo",
                                                              self.cards[i]["kind"] != "optic", i))
        for i in order:
            c = self.cards[i]
            if c["f0"] <= f <= c["f1"] and (only is None or i in only):
                if canvas is None:
                    canvas = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
                self.draw(canvas, i, c, f)
        return canvas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--frames")
    ap.add_argument("--only", help="card numbers, as --check and --preview list them")
    ap.add_argument("--bg")
    ap.add_argument("--ink", choices=("light", "dark"))
    ap.add_argument("--out", default="renders/overlay")
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.project))
    F = Film(root, a)
    only = {int(x) for x in a.only.split(",")} if a.only else None
    for i, c in enumerate(F.cards):
        F.layout(i, c)
    F.overlaps()
    kinds = {}
    for c in F.cards:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    print(f"overlay: {len(F.cards)} card(s) ({', '.join(f'{v} {k}' for k, v in sorted(kinds.items()))}), "
          f"{F.W}x{F.H} at {F.fps:g} fps, {F.frames} frames")
    for i, c in enumerate(F.cards):
        what = c.get("name") or c.get("title") or c.get("text") or " / ".join(c.get("lines", [])) or c.get("optic") \
            or os.path.basename(str(c.get("image", "")))
        b = F.boxes.get(i)
        where = f"x {b[0] / F.W:.2f}-{b[2] / F.W:.2f} y {b[1] / F.H:.2f}-{b[3] / F.H:.2f}" if b else "full frame"
        print(f"  {i:2d} {c['kind']:6s} {c['t0']:7.2f}-{c['t1']:7.2f} s  f{c['f0']}-{c['f1']}  {where:28s} {str(what)[:44]}")
    for n in dict.fromkeys(notes):
        print("note: " + n)
    for p in F.problems:
        print("FIX: " + p)
    if a.check:
        print("overlay check: " + (f"{len(F.problems)} problem(s)" if F.problems else "no problems"))
        sys.exit(2 if F.problems else 0)

    if a.preview:
        out = os.path.join(root, "out", "overlay_preview")
        os.makedirs(out, exist_ok=True)
        tiles = []
        for i, c in enumerate(F.cards):
            if only is not None and i not in only:
                continue
            f = (c["f0"] + c["f1"]) // 2
            if c["kind"] == "slug":                       # typed out in full, before it fades
                f = max(c["f0"], c["f1"] - int(G["fade_out"] * F.fps) - 2)
            bg, how = F.background(f)
            if bg is None:
                bg = Image.new("RGB", (F.W, F.H), (58, 60, 62))
                how = "no picture yet: flat grey"
            over = F.frame(f)
            im = bg.convert("RGBA")
            if over is not None:
                im.alpha_composite(over)
            p = os.path.join(out, f"card_{i:02d}_{c['kind']}.jpg")
            im.convert("RGB").save(p, quality=90)
            tiles.append((im.convert("RGB"), f"{i} {c['kind']} f{f} ({how})"))
        if tiles:
            cols = 3 if F.W >= F.H else 5
            tw = 640 if F.W >= F.H else 300
            th = int(tw * F.H / F.W)
            rows = (len(tiles) + cols - 1) // cols
            sheet = Image.new("RGB", (cols * (tw + 6) + 6, rows * (th + 30) + 6), (24, 24, 24))
            dr = ImageDraw.Draw(sheet)
            fnt = font("medium", 11)
            for k, (im, label) in enumerate(tiles):
                x, y = 6 + (k % cols) * (tw + 6), 6 + (k // cols) * (th + 30)
                sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
                dr.text((x + 2, y + th + 6), label, font=fnt, fill=(230, 230, 230))
            sp = os.path.join(root, "out", "overlay_sheet.jpg")
            sheet.save(sp, quality=88)
            print(f"preview: {len(tiles)} card(s) in out/overlay_preview/, the sheet out/overlay_sheet.jpg: look at it")
        sys.exit(2 if F.problems else 0)

    if F.problems:
        sys.exit("overlay.py: fix the problems above first (nothing was written)")
    f0, f1 = 1, F.frames
    if a.frames:
        f0, f1 = [int(x) for x in a.frames.split("-")]
    out = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
    os.makedirs(out, exist_ok=True)
    buf = io.BytesIO()
    Image.new("RGBA", (F.W, F.H), (0, 0, 0, 0)).save(buf, "PNG", compress_level=6)
    empty = buf.getvalue()
    n_drawn = 0
    for f in range(f0, f1 + 1):
        im = F.frame(f, only)
        p = os.path.join(out, f"ov_{f:04d}.png")
        if im is None:
            with open(p, "wb") as fh:
                fh.write(empty)
        else:
            im.save(p, "PNG", compress_level=3)
            n_drawn += 1
        if (f - f0) % 500 == 499:
            print(f"  ... frame {f} of {f1}", flush=True)
    json.dump(dict(frames=[f0, f1], drawn=n_drawn, size=[F.W, F.H],
                   cards=[dict(i=i, kind=c["kind"], f0=c["f0"], f1=c["f1"],
                               box=[round(v, 1) for v in F.boxes[i]] if i in F.boxes else None)
                          for i, c in enumerate(F.cards)]),
              open(os.path.join(out, "overlay.json"), "w"), indent=1)
    print(f"wrote {os.path.relpath(out, root)}/ov_{f0:04d}.png to ov_{f1:04d}.png: {n_drawn} frame(s) carry graphics, "
          f"{f1 - f0 + 1 - n_drawn} are empty")


if __name__ == "__main__":
    main()

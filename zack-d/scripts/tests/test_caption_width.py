#!/usr/bin/env python3
"""Captions never wider than config.CAPTIONS["max_width_px"] (820 px of ink).

    python3 $ZD/scripts/tests/test_caption_width.py        (pure Python, no packages needed)

Before 2026-11-27 nothing capped a caption's width: long words made 9 of 119 Sahara phrases 856-1,062 px and 13 of
169 Padma phrases 824-1,093 (one wider than the frame), under the Shorts like/comment column (x >= ~960).
1. timing.caption_width_px gives Pillow's ink width to the pixel (values measured with Pillow 13, basic layout,
   Tahoma Bold 75 px: tests/test_captions.py checks the whole table against Pillow and finish.caption_png)
2. fit_width splits the way its rules say: most even; never after a STOP word while another split exists ("In a |
   once-in-a-century" only because nothing else is left); a number keeps the word after it; a name stays whole;
   after a comma first; before a function word; no 3-frame flash; a part still too wide is split again; a single
   word comes back alone; a phrase that fits is untouched
3. caption_phrases on synthetic narrations full of long words: every phrase fits, the words and their order are
   the same as without the limit, every unlimited phrase start is still a start, each phrase still shows from
   2 frames before its first word until the next phrase; max_px=0 turns the limit off
4. fit_widths splits a director pass's own word-index groups and leaves the ones that fit alone
5. finish.py stops before encoding (exit 2, "STOPPED", no file) on a caption wider than the limit, and lets a
   narrow set through to the encode
"""
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
from zdstyle import config, timing  # noqa: E402

MAX = config.CAPTIONS["max_width_px"]
FPS = config.FPS_REAL
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))


def texts(phrase, parts):
    return [" ".join(phrase[i] for i in p) for p in parts]


def main():
    # 1. the width, to the pixel
    pillow = {"A": 53, "f": 32, "a b": 112, "self-cleaning": 481, "That's why the brakes": 831,
              "so they couldn't grow": 813, "2.5 km": 248, "22,000 tonnes": 536, "Zouérat": 294, "°C": 83,
              "difference across your body": 1045, "Spain’s": 268, " ": 0, "medicine into your bloodstream": 1192}
    got = {t: timing.caption_width_px(t) for t in pillow}
    check("caption_width_px = Pillow's ink width", got == pillow,
          ", ".join(f"{t!r} {got[t]} vs {w}" for t, w in pillow.items() if got[t] != w))
    check("the limit sits between the reference's widest caption and the Shorts buttons",
          timing.caption_width_px("so they couldn't grow") <= MAX <= 840, f"max_width_px {MAX}")

    # 2. fit_width's rules
    cases = [
        ("most even", "That's why the brakes".split(), None, None, None, MAX, ["That's why", "the brakes"]),
        # Soyuz's timing: "behind" lasts 0.22 s (a short part costs a little), the break before "your" still wins
        ("before a function word", "behind your heat shield".split(), None, [3.0, 3.22, 3.45, 3.7], 4.3, MAX,
         ["behind", "your heat shield"]),
        ("never after a STOP word while another split exists", "keep this train moving".split(), None, None, None,
         600, ["keep this train", "moving"]),
        # Padma's timing: "In" alone would flash for 3 frames, so the split ends on "a" (nothing else is left)
        ("a STOP end only when nothing else is left", ["In", "a", "once-in-a-century"], None, [5.0, 5.1, 5.19],
         6.2, MAX, ["In a", "once-in-a-century"]),
        ("between two STOP ends, before the article", ["In", "a", "once-in-a-century"], None, None, None, MAX,
         ["In", "a once-in-a-century"]),
        ("a number keeps its word", ["about", "22,000", "tonnes"], None, None, None, 600, ["about", "22,000 tonnes"]),
        ("a spelled-out number keeps its word", "down to fifteen percent".split(), None, None, None, MAX,
         ["down", "to fifteen percent"]) if timing.caption_width_px("down to fifteen percent") > MAX else
        ("a spelled-out number keeps its word", "down to fifteen percent".split(), None, None, None, 600,
         ["down", "to fifteen percent"]),
        ("a name stays whole", ["across", "Western", "Sahara", "today"], None, None, None, 600,
         ["across", "Western Sahara", "today"]),
        ("after a comma", ["Loaded", "it", "weighs", "about"], ["Loaded,", "it", "weighs", "about"], None, None, 600,
         ["Loaded", "it weighs about"]),
        ("without the comma, most even", ["Loaded", "it", "weighs", "about"], None, None, None, 600,
         ["Loaded it", "weighs about"]),
        ("no 3-frame flash", ["through", "its", "pantograph"], None, [10.0, 10.04, 10.28], 11.2, MAX,
         ["through its", "pantograph"]),
        ("too wide twice", "medicine into your bloodstream".split(), None, None, None, MAX,
         ["medicine", "into your", "bloodstream"]),
        ("a phrase that fits is untouched", "keep this train moving".split(), None, None, None, 900,
         ["keep this train moving"]),
        ("a single word comes back alone", ["Llanfairpwllgwyngyllgogerychwyrndrobwll"], None, None, None, MAX,
         ["Llanfairpwllgwyngyllgogerychwyrndrobwll"]),
    ]
    for name, shown, raw, onsets, end_t, mx, want in cases:
        parts = timing.fit_width(shown, raw, onsets, end_t, mx)
        got = texts(shown, parts)
        flat = [i for p in parts for i in p]
        ok = got == want and flat == list(range(len(shown)))
        check(f"fit_width: {name}", ok, f"{' | '.join(got)!r}" + ("" if ok else f", wanted {' | '.join(want)!r}"))

    # 3. caption_phrases on narrations full of long words
    long_words = ["maintenance", "locomotives", "self-cleaning", "electromagnets", "temperature", "substation",
                  "pantograph", "unimmergible", "bloodstream", "earthquake-proof", "Mauritania's", "once-in-a-century"]
    short = ["the", "of", "a", "to", "and", "in", "your", "train", "pulls", "air", "brakes", "fuel", "wing", "six",
             "rock", "it", "weighs", "about", "22,000", "tonnes", "Western", "Sahara"]
    worst, n_split, n_bad = 0, 0, []
    for seed in range(40):
        rnd = random.Random(seed)
        words, t = [], 0.1
        for s in range(rnd.randint(8, 16)):
            n = rnd.randint(4, 14)
            for k in range(n):
                w = rnd.choice(long_words) if rnd.random() < 0.35 else rnd.choice(short)
                if k == 0:
                    w = w[:1].upper() + w[1:]
                if k == n - 1:
                    w += "."
                elif rnd.random() < 0.08:
                    w += ","
                words.append((round(t, 3), w))
                t += 0.18 + 0.03 * len(w) * rnd.uniform(0.7, 1.3)
            t += rnd.uniform(0.25, 0.6)
        free = timing.caption_phrases(words, max_px=0)
        caps = timing.caption_phrases(words)
        worst = max(worst, max(timing.caption_width_px(c[2]) for c in caps))
        n_split += len(caps) - len(free)
        starts = {round(c[0], 6) for c in caps}
        onset_of = {round(max(0.0, w0 - 2 / FPS), 6) for w0, _ in words}
        if " ".join(c[2] for c in caps) != " ".join(c[2] for c in free):
            n_bad.append((seed, "words changed"))
        if not {round(c[0], 6) for c in free} <= starts:
            n_bad.append((seed, "an unlimited phrase start was lost"))
        if not starts <= onset_of:
            n_bad.append((seed, "a phrase doesn't start 2 frames before a word"))
        if any(abs(a[1] - b[0]) > 1e-9 for a, b in zip(caps, caps[1:])):
            n_bad.append((seed, "a gap or overlap between phrases"))
        if any(timing.caption_width_px(c[2]) > MAX for c in caps if " " in c[2]):
            n_bad.append((seed, "a phrase of 2+ words is too wide"))
    check("caption_phrases: every phrase fits; words, starts and timing kept", not n_bad and worst <= MAX and n_split > 0,
          f"40 narrations, {n_split} phrases split, widest {worst} px" + (f"; {n_bad[:3]}" if n_bad else ""))
    words = [(0.0, "And"), (0.15, "new"), (0.3, "maintenance"), (0.75, "bases.")]
    check("caption_phrases: max_px=0 is the old grouping",
          [c[2] for c in timing.caption_phrases(words, max_px=0)] == ["And new maintenance bases"]
          and [c[2] for c in timing.caption_phrases(words)] == ["And new", "maintenance bases"],
          f"{[c[2] for c in timing.caption_phrases(words, max_px=0)]} -> {[c[2] for c in timing.caption_phrases(words)]}")

    # 4. a director pass's own groups
    narr = [(0.0, "The"), (0.2, "train"), (0.4, "has"), (0.6, "self-cleaning"), (1.1, "air"), (1.3, "filters."),
            (1.9, "And"), (2.05, "new"), (2.2, "maintenance"), (2.8, "bases.")]
    groups = [[0, 1, 2], [3, 4, 5], [6, 7, 8, 9]]
    got = timing.fit_widths(groups, narr)
    check("fit_widths: splits only the wide groups, by word index", got == [[0, 1, 2], [3], [4, 5], [6, 7], [8, 9]],
          str(got))

    # 5. finish.py's guard
    td = tempfile.mkdtemp(prefix="zd_capwidth_")
    wide = os.path.join(td, "wide.json")
    json.dump([[0.0, 1.0, "fine"], [1.0, 2.0, "difference across your body"]], open(wide, "w"))
    out = os.path.join(td, "out.mp4")
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "finish.py"), "--video", os.path.join(td, "none.mp4"),
                        "--captions", wide, "--out", out], capture_output=True, text=True)
    check("finish.py stops on a wide caption before encoding",
          r.returncode == 2 and "STOPPED" in r.stdout and "1045 px" in r.stdout and not os.path.exists(out),
          f"exit {r.returncode}, {r.stdout.strip().splitlines()[0] if r.stdout.strip() else r.stderr[-200:]!r}")
    narrow = os.path.join(td, "narrow.json")
    json.dump([[0.0, 1.0, "fine"], [1.0, 2.0, "difference across"]], open(narrow, "w"))
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "finish.py"), "--video", os.path.join(td, "none.mp4"),
                        "--captions", narrow, "--out", out], capture_output=True, text=True)
    check("finish.py lets narrow captions through to the encode", r.returncode != 2 and "STOPPED" not in r.stdout,
          f"exit {r.returncode} (no video here, so the encode itself fails)")
    print("ALL PASS" if all(RESULTS) else "SOME FAILED")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())

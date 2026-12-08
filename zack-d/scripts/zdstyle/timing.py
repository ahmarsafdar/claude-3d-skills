"""Narration-driven timing: word timings in, caption phrases and a shot plan out. Pure Python.

    words = [(0.00, "She"), (0.10, "pointed"), ...]          # onsets in seconds
    caps = caption_phrases(words)                              # [(t0, t1, "She pointed"), ...]
    plan = shot_plan(words, beats=[...])                       # frames, moves, transitions

Measured rules (config.CAPTIONS / PACING):
- phrases of 1-4 words, aiming at 3 and 0.8 s; never across a sentence end; a new phrase
  after a comma when the current one already has 2+ words
- never wider than config.CAPTIONS["max_width_px"] (820 px of ink: the reference's widest is 813, the Shorts
  buttons start near x 960): a wider phrase is split where its parts come out most even (fit_width), measured
  in the caption font by caption_width_px; fit_widths does the same for a director pass's own grouping
- sentence case: only a sentence's first word keeps its capital; punctuation stripped
- each phrase shows from 2 frames before its first word until the next phrase starts
- shot lengths are drawn from the measured 2026 distribution (p10 0.6, p25 1.1, median 2.0, p75 3.4,
  p90 6.3 s) and cut on a caption-phrase start (a sentence start when one is close); on the 20 reference
  narrations this gives 0.8 / 1.0 / 1.9 / 2.8 / 5.1 s; transitions drawn from the measured mix

It also holds the frame count build.py keys each shot by (default_beats, beat_frames, beat_overruns), so
shot_plan drafts only shots build.py accepts and the two can't drift apart.
"""
import math
import random
import re

from . import capfont, config

FPS = config.FPS_REAL      # 29.97: narration seconds <-> frame numbers


STOP = {"a", "an", "the", "of", "to", "into", "onto", "in", "on", "at", "by", "for", "from", "with", "and", "or",
        "but", "that", "this", "these", "those", "his", "her", "its", "their", "your", "my", "our", "is", "are",
        "was", "were", "be", "as", "than", "so", "if", "when", "which", "who"}


def speech_only(words):
    """Drop non-speech tokens the recognisers emit: [music], [Music], (applause), [BLANK_AUDIO]."""
    return [(t, w) for t, w in words if not re.fullmatch(r"\s*[\[(].*[\])]\s*[.,!?]?", w)]


def _clean(w):
    """A word as the caption shows it: punctuation off, but a number keeps its decimal point and thousands commas
    ("2.5", "14.7", "22,000") and a unit its degree sign ("°C"). Before 2026-11-26 "2.5 km" came out "25 km" (the
    Sahara ore-train draft)."""
    w = re.sub(r"(?<=\d)\.(?=\d)", "․", w)          # protect a decimal point between digits
    w = re.sub(r"(?<=\d),(?=\d{3})", "‚", w)        # and a thousands comma
    w = re.sub(r"[^\w'%$/°․‚-]", "", w)
    return w.replace("․", ".").replace("‚", ",")


def caption_width_px(text, size_px=None):
    """Ink width in pixels of one caption as finish.caption_png draws it (config.CAPTIONS' font and size): from the
    left edge of its leftmost glyph's ink to the right edge of its rightmost (the outline and shadow add ~1 px on
    the left and ~4 on the right). Pure Python from capfont.py (the font's hinted advances and ink edges; Pillow's
    basic layout doesn't kern Tahoma Bold), so plain python3 and Blender can run it; exact against Pillow at
    75 px (tests/test_captions.py), scaled for another size. A character the table lacks counts as an "n"."""
    pen, lo, hi = 0, None, None
    for ch in text:
        adv, left, right = capfont.GLYPHS.get(ch) or capfont.GLYPHS["n"]
        if right > left:
            lo = pen + left if lo is None else min(lo, pen + left)
            hi = pen + right if hi is None else max(hi, pen + right)
        pen += adv
    if lo is None:
        return 0
    size = config.CAPTIONS["size_px"] if size_px is None else size_px
    return hi - lo if size == capfont.SIZE else (hi - lo) * size / capfont.SIZE


def _capitalised(w):
    c = _clean(w)
    return c[:1].isupper() and c != "I"


# a number, in digits or words ("22,000", "2.5", "fifteen", "twenty-one", "hundred"): it stays with the next word
_NUMBER = re.compile(r"(\d|^(?:[a-z]+-)?(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
                     r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
                     r"eighty|ninety|hundred|thousand|million|billion|trillion|dozen))$")


def fit_width(shown, raw=None, onsets=None, end_t=None, max_px=None):
    """Split one caption phrase wider than max_px (default config.CAPTIONS["max_width_px"], 820) into phrases that
    fit. shown: its words as the caption shows them; raw: the same words as spoken, with their punctuation and
    case (default shown); onsets: their onset times, and end_t when the phrase gives way to the next. Returns lists
    of word indices in order, [[0, 1, 2]] when it fits.
    Each split goes where the two parts come out most even in width, and avoids, while another split fits: a part
    shorter than 0.15 s (a flash: "Now" for 3 frames), a part ending on a STOP word ("the", "of", "this", ...: only
    when nothing else is left, like "In a | once-in-a-century"; the channel itself does it before a long word,
    "the tire to the | recommended"), a number split from the word after it ("22,000 | tonnes", "fifteen |
    percent"), two capitalised words split ("Western | Sahara"), a part under 0.25 s. Good places: after a comma,
    and before a function word (a STOP word starts the second part: "behind | your heat shield", "These are | the
    floodlights"), the subtitle rule. A part still too wide is split again; a single word can't be, so it comes
    back alone however wide (finish.py stops on it).
    On the 42 reference narrations, 28 of the 39 phrases caption_phrases made too wide split where the channel's
    own captions break ("herself | with her hands", "for the | glow-in-the-dark", "medicine | into your |
    bloodstream"); at most of the rest the channel ends on a function word before a long word ("you have an |
    indestructible")."""
    raw = shown if raw is None else raw
    max_px = config.CAPTIONS["max_width_px"] if max_px is None else max_px

    def text(a, b):
        return " ".join(s for s in shown[a:b] if s)

    def ends(b):
        return onsets[b] if b < len(shown) else end_t

    def go(a, b):
        if b - a < 2 or caption_width_px(text(a, b)) <= max_px:
            return [list(range(a, b))]
        best = None
        for k in range(a + 1, b):
            if not text(a, k) or not text(k, b):
                continue
            wa, wb = caption_width_px(text(a, k)), caption_width_px(text(k, b))
            pause = bool(re.search(r"[,;:]$", raw[k - 1]))
            cost = max(wa, wb) + (1000 if max(wa, wb) > max_px else 0)
            if not pause:
                if _clean(raw[k - 1]).lower() in STOP:
                    cost += 10000
                if _NUMBER.search(_clean(raw[k - 1]).lower()):
                    cost += 3000
                if _capitalised(raw[k - 1]) and _capitalised(raw[k]):
                    cost += 2000        # a name: worse than a third caption ("across | Western Sahara | today")
            else:
                cost -= 120
            if _clean(raw[k]).lower() in STOP:
                cost -= 150             # break before a function word: "behind | your heat shield"
            if onsets is not None:
                durs = [onsets[k] - onsets[a]] + ([ends(b) - onsets[k]] if ends(b) is not None else [])
                if min(durs) < 0.15:
                    cost += 20000       # a flash nobody can read: worse than ending on "the" (the channel does that)
                elif min(durs) < 0.25:
                    cost += 150
            if best is None or cost < best[0]:
                best = (cost, k)
        if best is None:
            return [list(range(a, b))]
        return go(a, best[1]) + go(best[1], b)

    return go(0, len(shown))


def fit_widths(groups, words, shown=None, max_px=None, end_pad_s=0.6):
    """fit_width over a whole narration, for a director pass that groups the captions itself: run it LAST, after
    anything that joins words (a tidy-up that merges lone words can rebuild a wide phrase). groups: lists of word
    indices, in order; words: the narration as [(onset, raw_word, ...), ...]; shown: every word as the captions
    show it (default the raw word cleaned, in its own case). Returns the new groups; one that fits is unchanged."""
    shown = [_clean(w[1]) for w in words] if shown is None else shown
    out = []
    for k, g in enumerate(groups):
        end_t = words[groups[k + 1][0]][0] if k + 1 < len(groups) else words[g[-1]][0] + end_pad_s
        parts = fit_width([shown[i] for i in g], [words[i][1] for i in g], [words[i][0] for i in g], end_t, max_px)
        out += [[g[j] for j in p] for p in parts]
    return out


def caption_phrases(words, max_words=4, three_s=0.30, two_s=0.50, max_s=0.90, lead_frames=2, end_pad_s=0.6,
                    max_px=None):
    """Group words into on-screen phrases the way the reference captions are cut. Checked on the narration of
    20 Shorts from 2026: these thresholds give phrases of 0.52/0.64/0.80/1.10/1.30 s (p10-p90) and 2-3 words
    where the channel's own captions run 0.47/0.63/0.83/1.07/1.29 s and 2-4 words.
    A phrase closes at a sentence end,
    at a comma (once it has 2 words or lasts 0.3 s), at 4 words, at 3 words lasting three_s, at 2 words
    lasting two_s, or at max_s whatever its length; it never ends on an article, preposition or conjunction
    (it takes the next word too). A phrase wider than max_px (default config.CAPTIONS["max_width_px"]; 0 = no
    limit) is split by fit_width. Each shows from lead_frames before its first word until the next starts."""
    words = speech_only(words)
    if not words:
        return []
    phrases, cur = [], []
    for i, (t, w) in enumerate(words):
        cur.append((t, w))
        end_sentence = bool(re.search(r"[.!?]$", w))
        next_ends = i + 1 < len(words) and bool(re.search(r"[.!?]$", words[i + 1][1])) and not end_sentence
        comma = w.endswith(",")
        nxt = words[i + 1][0] if i + 1 < len(words) else t + end_pad_s
        span = nxt - cur[0][0]
        n = len(cur)
        dangling = _clean(w).lower() in STOP and not end_sentence      # never end a phrase on "the", "of", ...
        if end_sentence or n >= max_words + (1 if dangling else 0) or span >= max_s + (0.4 if dangling else 0):
            close = True
        elif dangling or (next_ends and n < max_words):     # keep a sentence's last word with its phrase
            close = False
        else:
            close = (comma and (n >= 2 or span >= 0.3)) or (n >= 3 and span >= three_s) or (n >= 2 and span >= two_s)
        if close:
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    max_px = config.CAPTIONS["max_width_px"] if max_px is None else max_px
    out, sentence_start = [], True
    for k, ph in enumerate(phrases):
        txt = []
        for j, (_, w) in enumerate(ph):
            c = _clean(w)
            if not (sentence_start and j == 0) and c[:1].isupper() and not c.isupper() and c != "I":
                c = c[:1].lower() + c[1:]
            txt.append(c)
        sentence_start = bool(re.search(r"[.!?]$", ph[-1][1]))
        end_t = phrases[k + 1][0][0] if k + 1 < len(phrases) else words[-1][0] + end_pad_s
        parts = (fit_width(txt, [w for _, w in ph], [t for t, _ in ph], end_t, max_px) if max_px
                 else [list(range(len(ph)))])
        for part in parts:
            t0 = max(0.0, ph[part[0]][0] - lead_frames / FPS)
            out.append([t0, None, " ".join(txt[j] for j in part if txt[j])])
    for k in range(len(out)):
        out[k][1] = out[k + 1][0] if k + 1 < len(out) else words[-1][0] + end_pad_s
    return [tuple(x) for x in out]


def sentences(words):
    out, cur = [], []
    for t, w in words:
        cur.append((t, w))
        if re.search(r"[.!?]$", w):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def _sample_shot_s(rnd, q=None):
    """Inverse-CDF draw from the measured shot-length quantiles (2026: p10 0.60, p25 1.14, p50 2.00,
    p75 3.36, p90 6.25 s), tails held at 0.4 and 7.5 s."""
    q = q or config.PACING["shot_s"]
    xs = [0.0, 0.10, 0.25, 0.50, 0.75, 0.90, 1.0]
    ys = [0.4, q["p10"], q["p25"], q["median"], q["p75"], q["p90"], 7.5]
    u = rnd.random()
    for i in range(len(xs) - 1):
        if u <= xs[i + 1]:
            f = (u - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + f * (ys[i + 1] - ys[i])
    return ys[-1]


def default_beats(move, frames, direction=None):
    """Measured median rates (config.CAMERA) for a shot without explicit beats. direction: "left"/"right"
    for pans (right: the camera turns right, the picture slides left), "up"/"down" for tilts. Any other move gets the
    filler drift (CameraRig.filler: 0.03 ln/s the way the shot's whip-in went, or on a `continue` shot the way the shot
    before was going; forward without either)."""
    C = config.CAMERA
    if move == "crash_in":
        rest = frames - config.PRESETS["crash_in"]["frames"]
        return [["crash_in"]] + ([["drift", rest]] if rest > 0 else [])
    if move in ("push", "pull"):
        rate = C["push_in" if move == "push" else "pull_out"]["rate_ln_s"]["median"]
        return [["push", math.exp((1 if move == "push" else -1) * rate * frames / config.FPS_REAL), frames, "out_quad"]]
    if move in ("pan", "tilt"):
        sign = -1 if direction in ("left", "down") else 1
        return [[move, sign * C[move]["rate_fw_s"]["median"] * frames / config.FPS_REAL, frames, "inout_sine"]]
    if move == "orbit":
        return [["orbit", 12.0, frames, "inout_sine"]]
    # any other move: the slow filler drift (CameraRig.filler), the way a whip-in went; it was ["drift", frames, 0.03]
    # (always forward) before 2026-11-29
    return [["filler", frames]]


# Where each beat keeps its frame count among its args (CameraRig's signatures); crash_in defaults to its preset.
BEAT_FRAMES_ARG = {"hold": 0, "drift": 0, "filler": 0, "crash_in": 1, "push": 1, "pull": 1, "orbit": 1, "crane": 1,
                   "pan": 1, "tilt": 1, "truck": 1, "zoom_lens": 1}


def beat_frames(b):
    """Frames a beat keys, counted the way CameraRig.run counts them (rounded, at least 1). 0 when it can't be
    read (an unknown beat or a missing frame count): build() raises on that beat itself when it gets there."""
    i = BEAT_FRAMES_ARG.get(b[0]) if b else None
    if i is None:
        return 0
    n = b[i + 1] if len(b) > i + 1 else None
    if b[0] == "crash_in":
        n = n or config.PRESETS["crash_in"]["frames"]
    try:
        return max(1, int(round(n)))
    except (TypeError, ValueError):
        return 0


def beat_overruns(plan):
    """[(shot, frames its beats need, frames it has for them, what needs them, the frame sum)] for each shot whose
    beats need more frames than it has. Counts the way build() does: a shot of N frames is keyed on
    start .. start+N-1, a whip in or out takes whip_ramp_out / whip_ramp_in frames of it (11, at most half the
    shot), and its beats, or the default move of a shot without beats, get the rest. Pure Python, so build()
    refuses before anything is keyed; check_markers() after the build catches anything this count misses."""
    shots = plan["shots"]
    rin = config.PACING["whip_ramp_in"]["median"]
    rout = config.PACING["whip_ramp_out"]["median"]
    out = []
    for k, sh in enumerate(shots):
        nxt = shots[k + 1] if k + 1 < len(shots) else None
        span = sh["frames"] - 1
        n_in = min(rout, span // 2) if sh.get("transition_in") == "whip" else 0
        n_out = min(rin, span // 2) if nxt is not None and nxt.get("transition_in") == "whip" else 0
        has = span - n_in - n_out
        beats = sh.get("beats") or default_beats(sh.get("move", "push"), has, sh.get("direction"))
        need = sum(beat_frames(b) for b in beats)
        if need > has:
            what = "beats" if sh.get("beats") else f"{sh.get('move', 'push')} move (no beats)"
            how = f"{sh['frames']} - 1" + (f" - {n_in} whip in" if n_in else "") + \
                (f" - {n_out} whip out" if n_out else "")
            out.append((sh["name"], need, has, what, how))
    return out


# shot_plan's measured moves (config.CAMERA move_share) as build.py's plan names them: (move, direction)
PLAN_MOVE = {"push_in": ("push", None), "pull_out": ("pull", None), "tilt_up": ("tilt", "up"),
             "tilt_down": ("tilt", "down"), "pan_left": ("pan", "left"), "pan_right": ("pan", "right")}


def _draft_overruns(cf, trans, moves):
    """beat_overruns of a draft: cut frames cf (one more than shots), each shot's transition in and move."""
    shots = []
    for k, (tr, mv) in enumerate(zip(trans, moves)):
        move, direction = PLAN_MOVE.get(mv, (mv, None))
        shots.append(dict(name=k, frames=cf[k + 1] - cf[k], transition_in=tr, move=move, direction=direction))
    return beat_overruns(dict(shots=shots))


def _fit_draft(cf, trans, moves):
    """Leave every drafted shot the frames its move takes, as build.py counts them (beat_overruns), so the draft
    builds as soon as the director pass has filled it. The cuts' draw already gives the hook its crash-in and a
    whip out. An odd shot of 23 frames or fewer, whipped in and out, has no frame left between its whips: its end
    cut moves a frame earlier (an even one keeps a frame; the cut lands at most ~1.5 frames ahead of its word)
    and the next shot, a frame longer, is checked in turn. Changes cf and moves in place."""
    for k in range(1, len(trans) - 1):
        if any(o[0] == k for o in _draft_overruns(cf, trans, moves)):
            cf[k + 1] -= 1
    if len(moves) == 1 and moves[0] == "crash_in" and _draft_overruns(cf, trans, moves):
        moves[0] = "push_in"        # a whole narration shorter than the crash-in (under 19 frames)
    left = _draft_overruns(cf, trans, moves)
    if left:
        raise RuntimeError(f"shot_plan drafted shots build.py would refuse: {left}")


def shot_plan(words, seed=7, min_s=0.4, first_move="crash_in", family=None, snap_s=0.35):
    """Cut the narration into shots whose lengths follow the measured distribution, and give each a
    transition and a camera move. Each shot's length is drawn from the 2026 quantiles; the cut goes on the
    caption-phrase start nearest that length, or on a sentence start when one is within snap_s of it. The
    plan is a starting point for a human/AI director: subjects and framings still have to be chosen.
    family "explainer" or "story" picks that family's 2026 transition mix (config.PACING).
    Every shot leaves its move the frames build.py gives it (beat_overruns): a crash-in hook runs at least
    30 frames (the 18-frame crash-in, then an 11-frame whip out), and an odd shot of 23 frames or fewer, whipped
    in and out, ends a frame earlier (_fit_draft)."""
    rnd = random.Random(seed)
    P = config.PACING
    # build.py gives a shot of N frames N - 1 for its moves: a crash-in hook needs the crash-in and a whip out
    hook_min = beat_frames(["crash_in"]) + P["whip_ramp_in"]["median"] + 1 if first_move == "crash_in" else 0
    words = speech_only(words)
    caps = caption_phrases(words)
    phrase_starts = sorted({round(c[0] + 2 / FPS, 3) for c in caps})        # back to the word onset
    sent_starts = {round(words[0][0], 3)}
    for i in range(1, len(words)):
        if re.search(r"[.!?]$", words[i - 1][1]):
            sent_starts.add(round(words[i][0], 3))
    prev_word = {round(words[i][0], 3): words[i - 1][1] for i in range(1, len(words))}
    # a cut at c that leaves c's sentence with one word before its end, e.g. "... a metal | tip."
    lone_end = {}
    for i in range(1, len(words)):
        if re.search(r"[.!?]$", words[i][1]) and not re.search(r"[.!?]$", words[i - 1][1]):
            lone_end[round(words[i][0], 3)] = True
    end = words[-1][0] + 0.6
    cuts, last = [0.0], 0.0
    while True:
        want = last + _sample_shot_s(rnd)
        if want >= end - min_s:
            break

        def fits(c):        # long enough, leaves the rest long enough, and the hook holds its crash-in
            return c - last >= min_s and end - c >= min_s and (len(cuts) > 1 or int(round(c * FPS)) >= hook_min)
        cands = [c for c in phrase_starts if fits(c)]
        if not cands:
            break

        def cost(c):
            # cut where the language breaks: after a comma or a sentence end (cheaper), never right after an
            # article or preposition ("a metal | tip"), never leaving the sentence's last word alone
            prev = prev_word.get(c, "")
            k = abs(c - want)
            if re.search(r"[.!?,;:]$", prev):
                k -= 0.25
            if _clean(prev).lower() in STOP:
                k += 0.6
            if lone_end.get(c):
                k += 0.6
            return k
        best = min(cands, key=cost)
        near_sent = [c for c in sent_starts if abs(c - want) <= snap_s and fits(c)]
        if near_sent:
            best = min(near_sent, key=lambda c: abs(c - want))
        if best <= last:
            break
        cuts.append(best)
        last = best
    cuts.append(end)
    mix = P["family_mix_2026"].get(family, P["transition_mix"]) if family else P["transition_mix"]
    moves = config.CAMERA["move_share"]
    cf = [int(round(c * FPS)) for c in cuts]           # the cuts' frames
    trans, mvs = [], []
    for k in range(len(cuts) - 1):
        trans.append("start" if k == 0 else rnd.choices(list(mix), weights=list(mix.values()))[0])
        mvs.append(first_move if k == 0 else rnd.choices([m for m in moves if m != "static"],
                                                         weights=[v for m, v in moves.items() if m != "static"])[0])
    _fit_draft(cf, trans, mvs)
    shots = []
    for k in range(len(cuts) - 1):
        line = " ".join(w for t, w in words if cuts[k] <= t < cuts[k + 1])
        shots.append(dict(shot=f"S{k + 1:02d}", f0=cf[k] + 1, f1=cf[k + 1], frames=cf[k + 1] - cf[k],
                          t0=round(cuts[k], 3), transition_in=trans[k], move=mvs[k], narration=line))
    rin, rout = P["whip_ramp_in"]["median"], P["whip_ramp_out"]["median"]
    for a, b in zip(shots, shots[1:]):
        if b["transition_in"] == "whip":
            a["depart_frames"] = min(rin, a["frames"] // 2)
            b["arrive_frames"] = min(rout, b["frames"] // 2)
    return shots

"""Word times to cut times, and the rhythm check (yarnhub skill). Pure Python.

    words      [{w, t0, t1}] from transcribe.py
    find()     a key ("word", "two words", "word@T" or seconds) -> the time it names
    phrases()  the narration split at punctuation and pauses
    draft()    cut points that follow a pace's shot-length mix, each on a phrase or a word
    resolve()  a director's shot list -> shots with times and frames (frame 1 = 0.000 s)
    rhythm()   the plan measured the way the reference films were, with IN / OUT against the pace
"""
import math
import re
import statistics

from . import config

MIX = (("under_1", 0, 1), ("s1_2", 1, 2), ("s2_4", 2, 4), ("s4_8", 4, 8), ("over_8", 8, 1e9))
MIX_NAMES = {"under_1": "under 1 s", "s1_2": "1-2 s", "s2_4": "2-4 s", "s4_8": "4-8 s", "over_8": "over 8 s"}
REP = {"under_1": 0.8, "s1_2": 1.5, "s2_4": 3.0, "s4_8": 5.6, "over_8": 10.5}     # a typical length in each bucket


def norm(w):
    return re.sub(r"[^a-z0-9]", "", str(w).lower())


def find(words, key, after=0.0):
    """(seconds, word index or None) for a key. A number is that time. "word" or "a few words" is the first use at
    or after `after`. "word@T" is the use nearest T seconds (for a word said more than once)."""
    if isinstance(key, (int, float)):
        return float(key), None
    key = str(key).strip()
    try:
        return float(key), None
    except ValueError:
        pass
    near = None
    if "@" in key:
        key, _, t = key.rpartition("@")
        near = float(t)
    want = [norm(x) for x in key.split() if norm(x)]
    if not want:
        raise ValueError(f"empty key {key!r}")
    ws = [norm(w["w"]) for w in words]
    hits = [i for i in range(len(ws) - len(want) + 1) if ws[i:i + len(want)] == want]
    if not hits:
        raise ValueError(f"key {key!r} is not in the narration (plan/words.json). Words near it: "
                         + " ".join(w["w"] for w in words if abs(w["t0"] - (near if near is not None else after)) < 4))
    if near is not None:
        i = min(hits, key=lambda i: abs(words[i]["t0"] - near))
    else:
        later = [i for i in hits if words[i]["t0"] >= after - 0.01]
        if not later:
            raise ValueError(f"key {key!r} is only said before {after:.2f} s; use \"{key}@T\" with its time")
        i = later[0]
    return float(words[i]["t0"]), i


def phrases(words, gap=0.35):
    """The narration as phrases: split after punctuation and at pauses of `gap` seconds."""
    out, i0 = [], 0
    for i, w in enumerate(words):
        last = i + 1 == len(words)
        pause = 0.0 if last else words[i + 1]["t0"] - w["t1"]
        if last or re.search(r"[.,;:!?…—]$", w["w"]) or pause >= gap:
            out.append(dict(i0=i0, i1=i + 1, t0=words[i0]["t0"], t1=w["t1"], pause=pause,
                            stop=bool(re.search(r"[.!?]$", w["w"])), text=" ".join(x["w"] for x in words[i0:i + 1])))
            i0 = i + 1
    return out


def narration(words, length=None):
    """Pace of the voice: words a minute while speaking and over the runtime, the share of the runtime it covers,
    its first word, its pauses, its sentences."""
    if not words:
        return {}
    spoken = sum(w["t1"] - w["t0"] for w in words)
    gaps = [(a["t1"], b["t0"] - a["t1"]) for a, b in zip(words, words[1:])]
    # speaking time: the words plus the short gaps inside phrases
    talk = spoken + sum(g for _, g in gaps if g < 0.5)
    length = length or words[-1]["t1"]
    sents = [len(s.split()) for s in re.split(r"(?<=[.!?])\s+", " ".join(w["w"] for w in words)) if s.strip()]
    return dict(words=len(words), first_word=round(words[0]["t0"], 2), wpm_speaking=round(len(words) / talk * 60, 1),
                wpm_runtime=round(len(words) / length * 60, 1), runtime_share=round(talk / length, 3),
                pauses_2s=[(round(t, 2), round(g, 2)) for t, g in gaps if g >= 2.0],
                sentence_words=round(statistics.mean(sents), 1) if sents else 0.0)


# ------------------------------------------------------------------------------------------------- the draft
class Mixer:
    """Chooses each next shot's length so the running mix follows the pace: mostly 2-4 s, short shots in runs of
    two or three (a firing beat), a take over 8 s about as often as the reference has one. It counts the lengths
    the cuts really got, so a cut that had to move to a phrase start is made up for by the ones after it."""

    def __init__(self, pace, length):
        self.mix, self.every, self.length = pace["mix"], pace.get("long_every_s") or 1e9, length
        self.count = {k: 0 for k in self.mix}
        self.n, self.run, self.prev = 0, 0, None
        self.last_long = -0.5 * min(self.every, 1e6)        # the first long take falls due about two thirds in

    def want(self, t):
        if self.n == 0:
            return "s4_8"                                   # the opening image holds
        mix = self.mix
        deficit = {k: mix[k] * (self.n + 1) - self.count[k] for k in mix}
        if t - self.last_long < 0.6 * self.every or self.prev == "over_8" or self.length - t < 9:
            deficit["over_8"] = -9
        elif t - self.last_long > 1.15 * self.every and mix["over_8"] > 0.03:
            deficit["over_8"] = 9                           # overdue: the geography shot
        short = ("under_1", "s1_2")
        if self.prev in short and self.run < 3:
            for k in short:
                deficit[k] += 0.6                           # short shots come together
        elif self.prev in short:
            for k in short:
                deficit[k] -= 2.0
        return max(deficit, key=lambda k: (deficit[k], REP[k]))

    def took(self, t, d):
        b = next((k for k, lo, hi in MIX if lo <= d < hi), "over_8")
        self.count[b] += 1
        self.n += 1
        self.run = self.run + 1 if b in ("under_1", "s1_2") else 0
        if b == "over_8":
            self.last_long = t
        self.prev = b
        return b


def targets(pace, length):
    """The nominal run of shot lengths for `length` seconds in a pace: [(bucket, seconds)]."""
    m, out, t = Mixer(pace, length), [], 0.0
    while t < length - 0.4:
        b = m.want(t)
        d = min(REP[b], max(0.6, length - t))
        out.append((b, d))
        m.took(t, d)
        t += d
    return out


def draft(words, pace, length, lead=config.LEAD):
    """Cut points for the whole voice-over: [{name, key, t, said}]. A cut goes on the start of a sentence where one
    is near its target, else on the start of a phrase, else on a word that follows a breath, and only then inside a
    phrase. A starting rhythm for the director's pass, not a finished plan."""
    ph = phrases(words)
    price = {0: 0.0}                                        # word index -> what cutting there costs, in seconds
    for a, b in zip(ph, ph[1:]):
        price[b["i0"]] = 0.0 if a["stop"] else 0.12
    mixer = Mixer(pace, length)
    cuts = [dict(t=0.0, key=0.0)]
    t = 0.0
    while True:
        d = min(REP[mixer.want(t)], max(0.6, length - t))
        want = t + d
        if want >= length - 0.5:
            break
        tol = max(0.4 * d, 0.5)
        best = None
        for i, w in enumerate(words):
            c = w["t0"] - lead
            if c - t < 0.6 or c > length - 0.6:
                continue
            off = abs(c - want)
            if i in price:
                cost, reach = price[i], 1.6 * tol
            else:
                breath = max(0.0, w["t0"] - words[i - 1]["t1"]) if i else 0.0
                cost, reach = 0.8 * tol + 0.25 - min(0.2, breath), tol
            if off <= reach and (best is None or off + cost < best[0]):
                best = (off + cost, c, i)
        if best:
            _, c, i = best
            key = f"{words[i]['w'].strip('.,;:!?')}@{words[i]['t0']:.2f}"
        else:
            c, key = want, round(want, 2)                   # a cut in a pause, where the action plays on sound alone
        cuts.append(dict(t=c, key=key))
        mixer.took(t, c - t)
        t = c
    out = []
    for k, c in enumerate(cuts):
        t1 = cuts[k + 1]["t"] if k + 1 < len(cuts) else length
        lo = -1e9 if k == 0 else c["t"] - 0.05
        said = " ".join(w["w"] for w in words if lo <= w["t0"] - lead < t1 - 0.05)
        out.append(dict(name=f"A{k + 1:02d}", key=c["key"], t=round(c["t"], 3), said=said))
    return out


# ------------------------------------------------------------------------------------------------- resolve
def resolve(shot_list, words, fps=config.FPS):
    """The director's shots with times and frames. A cut keyed to a word sits `lead` seconds before it; a cut keyed to
    a number sits on it; "offset" seconds moves either (a cut a second before the word that names what it shows).
    Frame 1 is 0.000 s; a shot's last frame is the one before the next shot's first."""
    lead = float(shot_list.get("lead", config.LEAD))
    shots = shot_list["shots"]
    starts, after, opens = [], 0.0, []
    for k, sh in enumerate(shots):
        off = float(sh.get("offset", 0.0))
        if k == 0:
            t, i = 0.0, 0
        else:
            tk, i = find(words, sh["key"], after)
            t = tk - (lead if i is not None else 0.0) + off
            after = tk
        starts.append(max(0.0, t))
        opens.append(i if (i is not None and not off) else None)     # the word this shot opens on, when it has one
    if "end" in shot_list:
        end = float(shot_list["end"])
    else:
        end = (words[-1]["t1"] if words else starts[-1]) + 0.8
    f0s = [int(round(t * fps)) + 1 for t in starts]
    fend = int(round(end * fps))
    # The words said over each shot. A shot keyed to a word begins with that word (its cut is rounded to a frame,
    # so comparing times would hand the word to the shot before it on about one cut in five); a cut on a time
    # takes the first word that starts at or after it.
    for k in range(len(shots)):
        if opens[k] is None:
            t0 = (f0s[k] - 1) / fps
            opens[k] = next((j for j, w in enumerate(words) if w["t0"] >= t0 - 1e-6), len(words))
        if k:
            opens[k] = max(opens[k], opens[k - 1])
    out = []
    for k, sh in enumerate(shots):
        f0 = f0s[k]
        f1 = (f0s[k + 1] - 1) if k + 1 < len(shots) else fend
        if f1 < f0 + 1:
            raise ValueError(f"shot {sh['name']} (key {sh.get('key')!r}) would be {f1 - f0 + 1} frame(s) long: its cut "
                             f"lands at or after the next one. Give the keys times (\"word@T\").")
        t0, t1 = (f0 - 1) / fps, f1 / fps
        said = " ".join(w["w"] for w in words[opens[k]:(opens[k + 1] if k + 1 < len(shots) else len(words))])
        d = {k_: v for k_, v in sh.items() if k_ not in ("key",)}
        d.update(t0=round(t0, 3), t1=round(t1, 3), f0=f0, f1=f1, dur=round(t1 - t0, 3), said=said)
        out.append(d)
    return out, end


# ------------------------------------------------------------------------------------------------- the check
def rhythm(shots, pace, words=None, kind="sequence"):
    """(metrics, rows, problems). rows are (status, measure, value, reference): IN, OUT, or -- for information.
    problems are the things to fix before building (banned moves, a late first word)."""
    lens = [s["dur"] for s in shots]
    n = len(lens)
    length = shots[-1]["t1"]
    asl, med = sum(lens) / n, statistics.median(lens)
    m = dict(shots=n, length=round(length, 2), asl=round(asl, 2), median=round(med, 2),
             cuts_per_min=round(60 * (n - 1) / length, 1),
             mix={k: round(sum(1 for x in lens if lo <= x < hi) / n, 3) for k, lo, hi in MIX})
    rows, problems = [], []

    def row(ok, name, value, ref):
        rows.append(("--" if ok is None else "IN" if ok else "OUT", name, value, ref))
    mc0 = pace.get("minute_cuts")
    if kind == "sequence" and mc0:
        # one engagement is a minute or two of a film, and the films' own minutes run from quiet to a firing peak:
        # the average is held to that spread rather than to the whole films' averages
        lo, hi = 60.0 / (mc0["max"] + 1), 60.0 / max(mc0["p10"], 1)
        why = f"a minute of these films has {mc0['p10']}-{mc0['max']} cuts; whole films average {pace['asl']:.2f}"
        k_med = pace["median"] / pace["asl"]
        row(lo <= asl <= hi, "average shot", f"{asl:.2f} s", f"{lo:.2f}-{hi:.2f} s ({why})")
        row(lo * k_med <= med <= hi * k_med, "median shot", f"{med:.2f} s",
            f"{lo * k_med:.2f}-{hi * k_med:.2f} s (whole films: {pace['median']:.2f})")
    else:
        lo, hi = pace["asl_range"][0] * 0.85, pace["asl_range"][1] * 1.15
        row(lo <= asl <= hi, "average shot", f"{asl:.2f} s", f"{lo:.2f}-{hi:.2f} s ({pace['name']}: {pace['asl']:.2f})")
        lo, hi = pace["median_range"][0] * 0.82, pace["median_range"][1] * 1.18
        row(lo <= med <= hi, "median shot", f"{med:.2f} s", f"{lo:.2f}-{hi:.2f} s ({pace['name']}: {pace['median']:.2f})")
    for k, _, _ in MIX:
        p = pace["mix"][k]
        tol = max(0.08, 1.5 * math.sqrt(max(p * (1 - p), 0.01) / n))
        lo, hi = max(0.0, p - tol), min(1.0, p + tol)
        own = (pace.get("mix_range") or {}).get(k)          # never narrower than the spread of the pace's own films
        if own:
            lo, hi = min(lo, own[0]), max(hi, own[1])
        row(lo - 0.005 <= m["mix"][k] <= hi + 0.005, f"shots {MIX_NAMES[k]}", f"{100 * m['mix'][k]:.0f} %",
            f"{100 * lo:.0f}-{100 * hi:.0f} % ({pace['name']}: {100 * p:.0f} %)")
    every = pace.get("long_every_s")
    longs = [s["t0"] for s in shots if s["dur"] > 8]
    m["long_takes"] = len(longs)
    if every and every < 120:
        need = int(length // (every * 1.6))
        row(len(longs) >= need, "takes over 8 s", f"{len(longs)} in {length:.0f} s",
            f"about one every {every:.0f} s: at least {need} here" if need else f"about one every {every:.0f} s (none due yet)")
    else:
        row(None, "takes over 8 s", f"{len(longs)} in {length:.0f} s", "rare in this pace")
    mc = pace.get("minute_cuts")
    whole = int(length // 60)
    if mc and whole >= 1:
        per = [sum(1 for s in shots[1:] if mi * 60 <= s["t0"] < (mi + 1) * 60) for mi in range(whole)]
        m["by_minute"] = per
        # every minute inside the films' own quietest and busiest minute
        row(all(mc["min"] <= c <= mc["max"] for c in per), "cuts in each minute", " ".join(map(str, per)),
            f"{mc['p10']}-{mc['p90']} steady, {mc['max']} at a peak, {mc['min']} in the quietest minute")
    elif mc:
        cpm = m["cuts_per_min"]
        row(mc["min"] <= cpm <= mc["max"] + 3, "cuts a minute", f"{cpm:.1f}",
            f"{mc['p10']}-{mc['p90']} steady, {mc['max']} at a peak, {mc['min']} in the quietest minute")
    else:
        row(None, "cuts a minute", f"{m['cuts_per_min']:.1f}", f"{pace['name']}: {pace['cuts_per_min']}")
    # ---- the camera: about two shots in three move, about one in ten is a big move, and nothing whips
    cls = [config.MOVES.get(s.get("move"), (None,))[0] for s in shots]
    known = [c for c in cls if c]
    for s in shots:
        mv = str(s.get("move", "")).lower()
        if any(b in mv for b in config.BANNED_MOVES):
            problems.append(f"{s['name']}: move {s.get('move')!r} is not in this style (no whip pans, crash zooms, "
                            "wipes or effect cuts: hard cuts and heavy, slow moves)")
        elif s.get("move") not in config.MOVES and s.get("move") != "TODO":
            problems.append(f"{s['name']}: move {s.get('move')!r} is not one of {', '.join(config.MOVES)}")
        if s.get("type") not in config.SHOT_TYPES and s.get("type") != "TODO":
            problems.append(f"{s['name']}: type {s.get('type')!r} is not one of {', '.join(config.SHOT_TYPES)}")
    if known:
        moving = sum(1 for c in known if c != "still") / len(known)
        big = sum(1 for c in known if c == "big") / len(known)
        m["moving_share"], m["big_share"] = round(moving, 3), round(big, 3)
        tol = max(0.12, 1.5 * math.sqrt(0.22 / len(known)))
        row(abs(moving - 0.67) <= tol, "shots with a moving camera", f"{100 * moving:.0f} %",
            f"{100 * (0.67 - tol):.0f}-{100 * min(1, 0.67 + tol):.0f} % (about two in three)")
        tol = max(0.07, 1.5 * math.sqrt(0.09 / len(known)))
        row(big <= 0.10 + tol and (big > 0 or len(known) < 12), "big travelling moves", f"{100 * big:.0f} %",
            f"up to {100 * (0.10 + tol):.0f} % (about one in ten)")
    for a, b, c in zip(shots, shots[1:], shots[2:]):
        if a.get("type") == b.get("type") == c.get("type") != "TODO" and a.get("type"):
            problems.append(f"{a['name']}-{c['name']}: three {a['type']} shots in a row; neighbours should differ in "
                            "type, size or side")
            break
    for s in shots:
        if s["dur"] < 0.6:
            problems.append(f"{s['name']}: {s['dur']:.2f} s is too short to read (the reference's shortest tenth "
                            f"is under {pace['p10']:.2f} s, but almost none are under 0.6)")
    if shots[0].get("type") in ("top", "connect") and kind != "trailer":
        problems.append(f"{shots[0]['name']}: the film opens on the action (a vehicle, a face, a gun), not on a map "
                        "or overview")
    if words:
        nar = narration(words, length)
        m["narration"] = nar
        N = config.NARRATION
        row(nar["first_word"] <= 1.0, "first word of narration", f"{nar['first_word']:.2f} s",
            f"within the first second ({N['first_word_s'][0]}-{N['first_word_s'][1]} s): no intro, no logo")
        row(None, "narration pace while speaking", f"{nar['wpm_speaking']:.0f} wpm",
            f"{N['wpm_speaking'][0]}-{N['wpm_speaking'][1]} wpm in the reference; keep the narrator's own pace")
        row(None, "runtime under narration", f"{100 * nar['runtime_share']:.0f} %",
            f"{100 * N['runtime_share'][0]:.0f}-{100 * N['runtime_share'][1]:.0f} %: the rest is character lines "
            "and action on sound alone")
        if nar["first_word"] > 1.0:
            problems.append(f"the narration starts at {nar['first_word']:.2f} s: trim the voice-over's head so the "
                            "first word lands inside the first second")
    return m, rows, problems

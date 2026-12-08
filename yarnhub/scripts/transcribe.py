"""Word timings for the voice-over, offline (whisper.cpp large-v3-turbo with DTW; yarnhub skill, the zack-d skill's
transcriber with this style's numbers).

    $PY -I transcribe.py VO_AUDIO PROJECT/plan/words.json [--script SCRIPT.txt] [--script-wins] [--lang en] [--cpu]
        -> words.json [{w, t0, t1, dtw, t0_whisper, t1_whisper, how}] in seconds, the raw whisper JSON next to it
           (vo_whisper.json), and the project's audio/voice.wav (48 kHz, 24-bit, its own channels: what mix.py
           mixes) when PROJECT/audio exists

plan_shots.py cuts on the words' t0, and events, character lines and cards are keyed to them. It prints the
transcript with times, the pace (words a minute; the reference narrator runs 180-201 while speaking and 148-170 over
the whole runtime) and the gaps over 0.6 s: the gaps are where character lines and action on sound alone go.
--cpu keeps whisper off the GPU: use it whenever a film is rendering.

Onsets (t0): whisper's own token times run early inside sentences: after a comma pause the next word's token time
sat 0.2-0.3 s before the voice came back (up to 0.58 s; the magnets test, 2026-11-22), so captions and cuts would
lead the voice. whisper.cpp's DTW time (t_dtw) marks where a word ENDS, so each word starts where the previous one's
DTW time is, or where a pause ends if one sits there (a pause: >= 80 ms with no voicing, 90-900 Hz, and no
fricative, 2.5-8 kHz, so breaths count as pause and an "s" does not); a segment's first word never starts before
whisper's segment time. That matched every pause in the test voice to 0.01 s. Each word keeps whisper's times as
t0_whisper/t1_whisper and says how its onset was found ("how"). Needs numpy + scipy ($PY); with plain python3, or
--no-retime, the words keep whisper's token times (and it says so).

--script (always pass it when the user gave the script): whisper mishears names and terms (the history films got
"galls" for Gauls, "Zammu" for Zama; expect the same for unit names, ranks and foreign place names), and the keys in
the shot plan would not find them. The words are aligned to the script:
  FIXED     a misheard word or phrase (same first sound and similar letters) takes the script's spelling, with the
            heard word's timing shared out by length;
  KEPT      a real difference keeps what was heard: the recording wins (Zama's narrator said "Still," where the script
            says "Until");
  EXTRA     heard but not in the script: kept;
  INSERTED  in the script but not heard (whisper dropped a short word): put in with a share of the gap.
--script-wins: the script is what was said (a TTS voice made from that exact script): KEPT words take the script's
words and EXTRA words are DROPPED, with the timing from the audio. whisper hears words a TTS never said (it heard
"two are in an emergency" for "two are an emergency" four times out of four).
Every change is printed and saved in plan/word_fixes.json; read them, and put any FIXED that the narrator really said
differently back by editing words.json; tell the user about every KEPT and EXTRA (they may be slips to re-record).
The raw whisper words stay in plan/words_heard.json. If a segment spans ~30 s with only a few words, whisper dropped
a window (it happens under loud music): run 10 s windows instead (see the local-ai-stack note in memory).
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import tempfile

MODEL = os.path.expanduser("~/.cache/whisper-cpp/ggml-large-v3-turbo.bin")


def words_from(d):
    """whisper.cpp -ojf JSON (with -dtw) -> [{w, t0, t1, dtw}]; dtw: the DTW time of the word's last spelled token."""
    words = []
    for seg in d["transcription"]:
        cur = None
        for tk in seg["tokens"]:
            txt = tk["text"]
            if txt.startswith("[_") or not txt.strip() and not txt:
                continue
            t0 = tk["offsets"]["from"] / 1000
            t1 = tk["offsets"]["to"] / 1000
            dtw = tk.get("t_dtw", -1)
            if txt.startswith(" ") or cur is None:
                if cur:
                    words.append(cur)
                cur = {"w": txt.strip(), "t0": t0, "t1": t1, "dtw": dtw / 100 if dtw >= 0 else None}
            else:
                cur["w"] += txt
                cur["t1"] = t1
                if dtw >= 0 and re.search(r"\w", txt):    # the word ends with its last spelled token
                    cur["dtw"] = dtw / 100
        if cur:
            words.append(cur)
    return [w for w in words if w["w"]]


def retime(words, audio, d):
    """Onsets from DTW word ends and the audio's pauses (see the docstring); returns (words, note)."""
    try:
        import numpy as np
        from scipy.signal import butter, sosfilt
    except ImportError:
        return words, "no numpy/scipy here (run with $PY): onsets are whisper's token times, often 0.2-0.3 s early"
    if not any(w.get("dtw") is not None for w in words):
        return words, "whisper gave no DTW times: onsets are whisper's token times"
    sr = 16000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(float) / 32768
    hop = sr // 100                                                   # 10 ms frames

    def env(lo, hi):
        y = sosfilt(butter(4, [lo, hi], btype="band", fs=sr, output="sos"), x)
        n = len(y) // hop
        return 20 * np.log10(np.sqrt((y[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-12)
    LO, HI = env(90, 900), env(2500, 7800)
    ref = np.percentile(LO, 99)
    quiet = (LO < ref - 23) & (HI < ref - 28)
    pauses, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if j - i >= 8:
                pauses.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    loud = np.flatnonzero(~quiet)
    if not len(loud):
        return words, "no speech found in the audio: onsets are whisper's token times"
    speech_start, speech_end = loud[0] / 100, (loud[-1] + 1) / 100
    seg_starts = {round(sg["offsets"]["from"] / 1000, 2) for sg in d["transcription"]}
    out = []
    for k, q in enumerate(words):
        t0w, t1w = q["t0"], q["t1"]
        if k == 0:
            on, how = max(speech_start, 0.0), "speech start"
        else:
            prev = words[k - 1]
            e = prev["dtw"] if prev.get("dtw") is not None else prev["t1"]
            own_end = q["dtw"] if q.get("dtw") is not None else t1w
            # a pause that begins at the previous word's end belongs to this word ("you." ends where it begins)
            p = next((b for a, b in pauses if e - 0.08 <= a <= e + 0.25 and a < own_end - 0.05), None)
            on, how = (p, "pause end") if p is not None else (e, "prev dtw")
        if round(t0w, 2) in seg_starts and t0w > on:
            on, how = t0w, "segment start"
        if out:
            on = max(on, out[-1]["t0"] + 0.04)
        out.append(dict(q, t0=round(on, 3), t0_whisper=t0w, t1_whisper=t1w, how=how))
    for k, q in enumerate(out):
        nxt = out[k + 1]["t0"] if k + 1 < len(out) else speech_end
        end = speech_end if k + 1 == len(out) else (q["dtw"] if q.get("dtw") is not None else nxt)
        q["t1"] = round(min(max(end, q["t0"] + 0.04), max(nxt, q["t0"] + 0.04)), 3)
    moved = [abs(q["t0"] - q["t0_whisper"]) for q in out]
    return out, (f"onsets from DTW word ends and {len(pauses)} pauses: {sum(m > 0.1 for m in moved)} of {len(out)} "
                 f"words moved over 0.1 s from whisper's token time (max {max(moved):.2f} s)")


def _n(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def _misheard(heard, said):
    """A mishearing sounds alike: the same first sound (a leading h dropped) and similar letters."""
    a, b = _n(heard), _n(said)
    if not a or not b:
        return False
    r = difflib.SequenceMatcher(None, a, b).ratio()
    return r >= 0.75 or (r >= 0.5 and a.lstrip("h")[:1] == b.lstrip("h")[:1])


_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_ORDINALS = dict(first=1, second=2, third=3, fifth=5, eighth=8, ninth=9, twelfth=12)


def _number(text):
    """The number a word or a few words say, in digits ("1,418", "24th") or in words ("six", "twenty-fourth",
    "three hundred and five"), or None."""
    t = re.sub(r"[.;:!?,]+(?=\s|$)", "", text.lower().strip())
    m = re.fullmatch(r"(\d[\d,]*)(st|nd|rd|th)?", t)
    if m:
        return int(m.group(1).replace(",", ""))
    total, cur, seen = 0, 0, False
    for tok in re.split(r"[\s\-]+", t):
        if not tok or tok == "and":
            continue
        if tok in ("hundred", "hundredth"):
            cur, seen = max(cur, 1) * 100, True
            continue
        if tok in ("thousand", "thousandth"):
            total, cur, seen = total + max(cur, 1) * 1000, 0, True
            continue
        if tok in _ORDINALS:
            v = _ORDINALS[tok]
        elif tok in _UNITS:
            v = _UNITS[tok]
        elif tok in _TENS:
            v = _TENS[tok]
        elif tok.endswith("ieth") and tok[:-4] + "y" in _TENS:
            v = _TENS[tok[:-4] + "y"]
        elif tok.endswith("th") and tok[:-2] in _UNITS:
            v = _UNITS[tok[:-2]]
        else:
            return None
        cur, seen = cur + v, True
    return total + cur if seen else None


def _same_number(heard, said):
    """Whisper writes "6" where the script has "six": one word, two spellings, and nothing to tell the user."""
    a, b = _number(heard), _number(said)
    return a is not None and a == b


def align(words, script, script_wins=False):
    """Whisper's words aligned to the script's: (words with the script's spellings where misheard, changes).
    script_wins: every difference takes the script (KEPT -> the script's words, EXTRA -> DROPPED)."""
    toks = script.split()
    a, b = [_n(w["w"]) for w in words], [_n(t) for t in toks]
    out, changes = [], []

    def share(t0, t1, new):
        lens = [max(1, len(_n(x))) for x in new]
        tot, acc = float(sum(lens)), 0.0
        res = []
        for x, ln in zip(new, lens):
            a0 = t0 + (t1 - t0) * acc / tot
            acc += ln
            res.append({"w": x, "t0": round(a0, 3), "t1": round(t0 + (t1 - t0) * acc / tot, 3), "dtw": None})
        return res
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                out.append(dict(words[i], w=toks[j]))
            continue
        heard = " ".join(w["w"] for w in words[i1:i2])
        said = " ".join(toks[j1:j2])
        if op == "replace" and (script_wins or _misheard(heard, said) or _same_number(heard, said)):
            new = share(words[i1]["t0"], words[i2 - 1]["t1"], toks[j1:j2])
            out += new
            changes.append(dict(kind="FIXED", t0=words[i1]["t0"], heard=heard, now=said))
        elif op == "delete" and script_wins:
            changes.append(dict(kind="DROPPED", t0=words[i1]["t0"], heard=heard, now=""))
        elif op in ("replace", "delete"):
            out += [dict(w) for w in words[i1:i2]]
            changes.append(dict(kind="KEPT" if op == "replace" else "EXTRA", t0=words[i1]["t0"], heard=heard,
                                now=heard, script=said if op == "replace" else ""))
        else:                                                   # insert: a word the script has and whisper dropped
            t0 = out[-1]["t1"] if out else 0.0
            t1 = words[i1]["t0"] if i1 < len(words) else t0
            out += share(t0, max(t0, t1), toks[j1:j2])
            changes.append(dict(kind="INSERTED", t0=round(t0, 3), heard="", now=said))
    return out, changes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio")
    ap.add_argument("out", help="PROJECT/plan/words.json")
    ap.add_argument("--script", help="the script the voice-over was read from: fixes misheard words (see above)")
    ap.add_argument("--lang", default="en")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--cpu", action="store_true", help="whisper on the CPU (-ng): use it while a film renders on the GPU")
    ap.add_argument("--script-wins", action="store_true",
                    help="the script is exactly what was said (TTS made from it): differences take the script")
    ap.add_argument("--no-retime", action="store_true", help="keep whisper's token times as onsets (not advised)")
    a = ap.parse_args()
    out = os.path.abspath(os.path.expanduser(a.out))
    src = os.path.abspath(os.path.expanduser(a.audio))
    proj = os.path.dirname(os.path.dirname(out))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "vo16k.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav],
                       check=True)
        base = os.path.join(tmp, "vo")
        r = subprocess.run(["whisper-cli", "-m", a.model, "-l", a.lang, "-dtw", "large.v3.turbo", "-nfa", "-ojf",
                            "-of", base, "-f", wav] + (["-ng"] if a.cpu else []), capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(r.stderr[-2000:])
        d = json.load(open(base + ".json"))
    raw = os.path.join(os.path.dirname(out), "vo_whisper.json")
    json.dump(d, open(raw, "w"))
    words = words_from(d)
    note = "onsets are whisper's token times (--no-retime)"
    if not a.no_retime:
        words, note = retime(words, src, d)
    changes = []
    if a.script:
        json.dump(words, open(os.path.join(os.path.dirname(out), "words_heard.json"), "w"), indent=0)
        words, changes = align(words, open(os.path.expanduser(a.script)).read(), a.script_wins)
        json.dump(changes, open(os.path.join(os.path.dirname(out), "word_fixes.json"), "w"), indent=1)
    json.dump(words, open(out, "w"), indent=0)
    if os.path.isdir(os.path.join(proj, "audio")):
        voice = os.path.join(proj, "audio", "voice.wav")
        if not os.path.exists(voice):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ar", "48000", "-c:a", "pcm_s24le", voice],
                           check=True)          # keeps its channels; mix.py mixes it
            print(f"wrote {voice}")
    for seg in d["transcription"]:
        a0, a1 = seg["offsets"]["from"] / 1000, seg["offsets"]["to"] / 1000
        n = len(seg["text"].split())
        flag = "  <- ~30 s with few words: a dropped window? run 10 s windows" if a1 - a0 > 25 and n < 25 else ""
        print(f"{a0:6.2f}-{a1:6.2f}  {seg['text'].strip()}{flag}")
    dur = words[-1]["t1"] - words[0]["t0"]
    gaps = [(x["t1"], y["t0"] - x["t1"]) for x, y in zip(words, words[1:]) if y["t0"] - x["t1"] > 0.6]
    print(f"{len(words)} words over {dur:.1f} s: {len(words) / dur * 60:.0f} words a minute over this span (the reference: 148-170 over the runtime, 180-201 while speaking); "
          f"gaps over 0.6 s: " + (", ".join(f"{g:.2f} s at {t:.2f}" for t, g in gaps) or "none"))
    for c in changes:
        extra = f"  (script: {c['script']})" if c.get("script") else ""
        print(f"{c['kind']:8} {c['t0']:6.2f}  heard '{c['heard']}' -> '{c['now']}'{extra}")
    if a.script:
        print(f"{len(changes)} differences from the script: FIXED takes the script's spelling, KEPT/EXTRA keep the "
              "recording, DROPPED/INSERTED follow the script (check each; plan/word_fixes.json)")
    print(note)
    print(f"wrote {out} (and {raw})")


if __name__ == "__main__":
    main()

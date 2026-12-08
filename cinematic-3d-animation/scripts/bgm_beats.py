"""The film's beat map for the background-music prompt. The user's rule: always give them the prompt to make the
BGM. This prints what the prompt's timings come from, as markdown to paste into BGM_PROMPT.md:
  - the length, and the length to ask for (a few seconds over: the take is fitted to the cut by whole bars);
  - suggested sections, split at the narration's longest pauses and at whip-ins, 8 s or longer, with the feelings
    of the shots inside them (from camrig's plan notes): the skeleton of the timed version;
  - the narration's pauses (where the music can swell, between ducks under the voice);
  - the hits (whip-ins), and the final shot (where the last hit lands);
  - every shot's time, move and feeling: the film-beats table.

    python3 bgm_beats.py --plan camera_plan.json[@offset] ... [--voice voice.wav[@offset]] [--length 172.3]
                         [--pause 0.45] [--min-section 8] [--md beats.md]

--plan    camrig's camera_plan.json, one per scene (@offset = where it starts in the film, in seconds)
--voice   the narration: its pauses of --pause seconds or more (under -40 dBFS) are where the music can swell
--length  the film's length, if not the plan's end
Writes the markdown to --md as well as printing it. Needs ffmpeg for --voice; plain python3.
"""
import json, re, subprocess, sys


def mmss(t):
    t = round(t, 1)                      # round first: 119.97 s is 2:00.0, not 1:60.0
    return f"{int(t // 60)}:{t % 60:04.1f}"


def main():
    argv = sys.argv[1:]
    opts, plans = {}, []
    i = 0
    while i < len(argv):
        k, v = argv[i][2:], argv[i + 1]
        i += 2
        if k == "plan":
            p, _, off = v.partition("@")
            plans.append((p, float(off or 0)))
        else:
            opts[k] = v
    if not plans:
        sys.exit(__doc__)
    shots = []
    for p, off in plans:
        for d in json.load(open(p)):
            note = d.get("note") or {}
            shots.append(dict(name=d.get("name", d.get("id")), t0=d["t0"] + off, t1=d.get("t1", d["t0"]) + off,
                              move=note.get("move", ""), feel=note.get("feel", ""), whip=bool(d.get("whip_in"))))
    shots.sort(key=lambda s: s["t0"])
    length = float(opts["length"]) if "length" in opts else max(s["t1"] for s in shots)
    MIN_PAUSE, MIN_SEC = float(opts.get("pause", 0.45)), float(opts.get("min-section", 8))

    pauses, none = [], "no voice given: --voice adds its pauses"
    if "voice" in opts:
        path, _, off = opts["voice"].partition("@")
        off = float(off or 0)
        # every quiet stretch from 0.1 s, so that a voice with no pause long enough can say how long its longest
        # one is (until 2026-12-06 this said "no voice given, or no pauses" when a voice was given)
        run = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                              f"silencedetect=n=-40dB:d={min(0.1, MIN_PAUSE)}", "-f", "null", "-"],
                             capture_output=True, text=True)
        err = run.stderr
        if run.returncode != 0:
            sys.exit(f"bgm_beats.py: ffmpeg could not read the voice {path}:\n{err.strip()[-600:]}")
        starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
        ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
        longest = 0.0
        for a, b in zip(starts, ends + [None] * (len(starts) - len(ends))):
            a, b = a + off, (b + off if b is not None else length)
            if a < length:
                longest = max(longest, b - a)
            if b - a >= MIN_PAUSE and a < length:
                pauses.append((max(0.0, a), min(b, length)))
        none = (f"none of {MIN_PAUSE:g} s or more under -40 dBFS in {path}: its longest is {longest:.2f} s; "
                f"--pause sets the length" if longest else f"no quiet stretch under -40 dBFS in {path}")

    # ---- sections: cut at whip-ins and at the shot starts nearest the longest pauses, each MIN_SEC or longer
    cands = {s["t0"]: 100.0 for s in shots if s["whip"] and s["t0"] > 0}
    for a, b in pauses:
        near = min(shots, key=lambda s: abs(s["t0"] - b))
        if abs(near["t0"] - b) <= 1.0 and near["t0"] > 0:
            cands[near["t0"]] = max(cands.get(near["t0"], 0), b - a)
    cuts = []
    for t, w in sorted(cands.items(), key=lambda kv: -kv[1]):
        edges = [0.0] + sorted(cuts) + [length]
        k = max(j for j in range(len(edges)) if edges[j] <= t)
        if t - edges[k] >= MIN_SEC and edges[k + 1] - t >= MIN_SEC:
            cuts.append(t)
    edges = [0.0] + sorted(cuts) + [length]
    while True:                                      # a section over 30 s splits at the shot nearest its middle
        for a, b in zip(edges, edges[1:]):
            mids = [s["t0"] for s in shots if a + MIN_SEC <= s["t0"] <= b - MIN_SEC]
            if b - a > 30 and mids:
                edges = sorted(edges + [min(mids, key=lambda t: abs(t - (a + b) / 2))])
                break
        else:
            break

    out = [f"## Beat map ({len(shots)} shots)", "",
           f"- **Length:** {mmss(length)} ({length:.1f} s). Ask for about {mmss(length + 3)}: the take gets fitted to "
           f"the cut by whole bars, with its last hit on the last shot.",
           f"- **Last shot:** {shots[-1]['name']} from {mmss(shots[-1]['t0'])}: the final hit lands at {mmss(length)}.",
           "", "### Sections (the skeleton of the timed version)", ""]
    for a, b in zip(edges, edges[1:]):
        inside = [s for s in shots if a - 1e-6 <= s["t0"] < b - 1e-6]
        feels = "; ".join(dict.fromkeys(s["feel"] for s in inside if s["feel"]))
        why = " (a whip-in)" if any(s["whip"] and abs(s["t0"] - a) < 1e-6 for s in shots) else ""
        out.append(f"- **{mmss(a)}-{mmss(b)}**{why} {inside[0]['name'] if inside else ''}"
                   f"{'-' + inside[-1]['name'] if len(inside) > 1 else ''}: {feels}")
    out += ["", "### Pauses in the narration (the music can swell)", ""]
    out += [f"- {mmss(a)}-{mmss(b)} ({b - a:.1f} s)" for a, b in pauses] or [f"- ({none})"]
    out += ["", "### Hits", ""]
    out += [f"- {mmss(s['t0'])} {s['name']}: whip-in" for s in shots if s["whip"]] or ["- (no whip-ins)"]
    out += [f"- {mmss(length)}: the end, one clean final hit", "", "### Film beats", "",
            "| Time | Shot | Move | Feel |", "|---|---|---|---|"]
    out += [f"| {mmss(s['t0'])} | {s['name']} | {s['move']} | {s['feel']} |" for s in shots]
    text = "\n".join(out) + "\n"
    print(text)
    if "md" in opts:
        open(opts["md"], "w").write(text)
        print("wrote", opts["md"])


main()

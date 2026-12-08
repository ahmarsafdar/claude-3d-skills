#!/usr/bin/env python3
"""Rebuilds ../yhstyle/reference.json from the raw per-film measurements (yarnhub skill).

    python3 -I build_reference.py ANALYSIS_DIR [--out ../yhstyle/reference.json]

ANALYSIS_DIR holds full/<id>/, trailers/<id>/ and shorts/<id>/, each with cuts.json, palette.json, motion.json (films
only) and loudness.txt, as measured on 5 December 2026 with the code that is now video_stats.py. The skill ships the
built reference.json, so this only needs running again when films are added: measure each with
`video_stats.py VIDEO DIR`, add it to FILMS below, and run this.

What the file holds:
    films     every measured film, trailer and Short with its own numbers
    pace      the cutting targets per kind of story: land, jets, ships, pooled (all five current films), trailer, short
    bands     lowest and highest value of each picture and sound measure across the five current films
    fixed     numbers that came from other measurements (narration from the caption files, graphics sizes from 1080p
              frames, the camera hand check); see references/style.md for how each was measured
"""
import argparse
import json
import os
import re
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import video_stats as V  # noqa: E402

# id, kind, year, short title, theatre, pace group, current style?
FILMS = [
    ("ZCMIlZ2-eIU", "full", 2026, "Tigers and IS-2s (tanks, summer)", "land", "land", True),
    ("r1cE1Qsl5qc", "full", 2026, "Wake Island (island defence)", "island", "land", True),
    ("2ZKANCH80-M", "full", 2026, "Tokyo raid (carrier and bombers)", "carrier", "land", True),
    ("60PK9NYZ1JE", "full", 2026, "Harriers and Skyhawks (jets)", "air", "jets", True),
    ("d7KRJ1YUKFs", "full", 2025, "Scharnhorst (battleships, arctic night)", "sea-night", "ships", True),
    ("Zd88lzCWjpA", "full", 2024, "Nighthawk (stealth jet, night)", "air-night", "jets", False),
    ("tPO4eHQCT-A", "full", 2023, "Cockroaches and Panzers (tanks, autumn)", "land", "land", False),
    ("dLR3UOdTJLU", "full", 2022, "Yamato (naval and air)", "sea", "ships", False),
    ("UELuC69pszE", "full", 2021, "1 tank against 22 (early 3D)", "land", "land", False),
    ("LpAJTURalIM", "full", 2019, "Bf-109 and B-17 (2D cartoon)", "air", "jets", False),
    ("On-fsDR0YFk", "trailers", 2026, "Wake Island trailer", "island", "trailer", True),
    ("ZG1_l3B89pA", "trailers", 2026, "Tokyo raid trailer", "carrier", "trailer", True),
    ("_IbKsk5mhwk", "trailers", 2026, "Harriers trailer", "air", "trailer", True),
    ("aCPqqdjRLyk", "trailers", 2026, "Ha-Go and Stuarts trailer (30 fps)", "land", "trailer", True),
    ("edbfdhLc50I", "trailers", 2026, "Tigers trailer", "land", "trailer", True),
    ("VbdQXgapio8", "shorts", 2022, "Short: gunner without a parachute", "air", "short", False),
    ("j4PBSo0goNI", "shorts", 2023, "Short: HMS Glowworm", "sea", "short", False),
    ("wOqnALBP1YI", "shorts", 2023, "Short: the 200 mm tankette", "land", "short", False),
]


def load(root, vid, kind):
    an = os.path.join(root, kind, vid)
    c = json.load(open(os.path.join(an, "cuts.json")))
    fps = c["fps"]
    dur = c["frames"] / fps
    out = dict(fps=fps, width=c["width"], height=c["height"], duration=round(dur, 1),
               edit=V.shot_metrics(c["shots"], fps, dur), by_minute=V.cuts_by_minute(c["shots"], fps))
    out["_lens"] = [(b - a) / fps for a, b in c["shots"]]
    p = os.path.join(an, "palette.json")
    if os.path.exists(p):
        pal = json.load(open(p))
        out["palette"] = {k: pal[k] for k in ("luma_pct", "sat_mean", "hue_share", "tint_shadows_Lab", "tint_mids_Lab",
                                                "tint_highlights_Lab")}
        out["hue_families"] = [(k, round(v, 3)) for k, v in V.hue_families(pal["hue_share"])]
    p = os.path.join(an, "motion.json")
    if os.path.exists(p):
        mo = json.load(open(p))
        out["motion"] = V.motion_summary(mo)
        out["_slow"] = [m["V"] for m in mo if m["cls"] == "slow drift"]
    p = os.path.join(an, "loudness.txt")
    if os.path.exists(p):
        s = open(p).read()

        def last(pat):
            m = re.findall(pat, s)
            return float(m[-1]) if m else None
        out["sound"] = dict(lufs=last(r"I:\s+(-?[\d.]+) LUFS"), lra=last(r"LRA:\s+([\d.]+) LU"),
                            true_peak=last(r"Peak:\s+(-?[\d.]+) dBFS"))
    return out


def pace_of(films, name, note):
    lens = sorted(x for f in films for x in f["_lens"])
    n = len(lens)

    def pct(q):
        return lens[min(n - 1, int(q * n))]
    dur = sum(f["duration"] for f in films)
    longs = sum(1 for x in lens if x > 8)
    mins = [c for f in films for c in f["by_minute"]]
    ms = sorted(mins)
    asl = [f["edit"]["asl"] for f in films]
    med = [f["edit"]["median"] for f in films]
    return dict(name=name, note=note, films=len(films), shots=n, asl=round(sum(lens) / n, 2), median=round(st.median(lens), 2),
                p10=round(pct(0.10), 2), p90=round(pct(0.90), 2), longest=round(max(lens), 1),
                asl_range=[round(min(asl), 2), round(max(asl), 2)], median_range=[round(min(med), 2), round(max(med), 2)],
                mix={k: round(sum(1 for x in lens if lo <= x < hi) / n, 3) for k, lo, hi in V.MIX},
                mix_range={k: [round(min(f["edit"]["mix"][k] for f in films), 3),
                               round(max(f["edit"]["mix"][k] for f in films), 3)] for k, _, _ in V.MIX},
                long_every_s=round(dur / longs, 1) if longs else None,
                long_runtime_share=round(sum(x for x in lens if x > 8) / sum(lens), 3),
                cuts_per_min=round(60 * (n - len(films)) / dur, 1),
                minute_cuts=dict(min=ms[0], p10=ms[int(0.10 * len(ms))], p50=ms[len(ms) // 2],
                                 p90=ms[min(len(ms) - 1, int(0.90 * len(ms)))], max=ms[-1]) if ms else None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("analysis")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "yhstyle", "reference.json"))
    a = ap.parse_args()
    films = []
    for vid, kind, year, title, theatre, pace, current in FILMS:
        m = load(a.analysis, vid, kind)
        m.update(id=vid, kind=kind, year=year, title=title, theatre=theatre, pace=pace, current=current)
        films.append(m)
    cur = [f for f in films if f["kind"] == "full" and f["current"]]
    pace = {
        "land": pace_of([f for f in cur if f["pace"] == "land"], "land",
                        "tanks, an island defence and a carrier raid (three 2026 films)"),
        "jets": pace_of([f for f in cur if f["pace"] == "jets"], "jets", "subsonic jets in a dogfight (one 2026 film)"),
        "ships": pace_of([f for f in cur if f["pace"] == "ships"], "ships", "capital ships at night (one 2025 film)"),
        "pooled": pace_of(cur, "pooled", "the five current films together"),
        "trailer": pace_of([f for f in films if f["kind"] == "trailers"], "trailer", "five 2026 trailers, 39-55 s"),
        "short": pace_of([f for f in films if f["kind"] == "shorts"], "short", "three 2022-23 Shorts, 47-59 s"),
    }

    def band(get, src=cur):
        vals = [get(f) for f in src if get(f) is not None]
        return [round(min(vals), 2), round(max(vals), 2)]
    slow = sorted(x for f in cur for x in f.get("_slow", []))
    bands = dict(
        luma_p05=band(lambda f: f["palette"]["luma_pct"]["p05"]),
        luma_p50=band(lambda f: f["palette"]["luma_pct"]["p50"]),
        luma_p95=band(lambda f: f["palette"]["luma_pct"]["p95"]),
        sat_mean=band(lambda f: f["palette"]["sat_mean"]),
        top_family_share=band(lambda f: f["hue_families"][0][1]),
        shadow_a=band(lambda f: f["palette"]["tint_shadows_Lab"][1]),
        shadow_b=band(lambda f: f["palette"]["tint_shadows_Lab"][2]),
        still_share=band(lambda f: f["motion"]["still"]),
        fast_share=band(lambda f: f["motion"]["share"].get("fast move", 0.0) + f["motion"]["share"].get("erratic/shake", 0.0)),
        slow_drift_median=band(lambda f: f["motion"]["slow_drift_median"]),
        slow_drift_speed=dict(p25=slow[len(slow) // 4], p50=slow[len(slow) // 2], p75=slow[3 * len(slow) // 4]),
        lufs=band(lambda f: f["sound"]["lufs"]), lra=band(lambda f: f["sound"]["lra"]),
        true_peak=band(lambda f: f["sound"]["true_peak"]),
        trailer_luma_p05=band(lambda f: f["palette"]["luma_pct"]["p05"], [f for f in films if f["kind"] == "trailers"]),
        trailer_luma_p50=band(lambda f: f["palette"]["luma_pct"]["p50"], [f for f in films if f["kind"] == "trailers"]),
        trailer_luma_p95=band(lambda f: f["palette"]["luma_pct"]["p95"], [f for f in films if f["kind"] == "trailers"]),
        trailer_sat_mean=band(lambda f: f["palette"]["sat_mean"], [f for f in films if f["kind"] == "trailers"]),
        trailer_top_family_share=band(lambda f: f["hue_families"][0][1], [f for f in films if f["kind"] == "trailers"]),
        trailer_lufs=band(lambda f: f["sound"]["lufs"], [f for f in films if f["kind"] == "trailers"]),
        trailer_lra=band(lambda f: f["sound"]["lra"], [f for f in films if f["kind"] == "trailers"]),
        trailer_length=band(lambda f: f["duration"], [f for f in films if f["kind"] == "trailers"]),
        short_length=band(lambda f: f["duration"], [f for f in films if f["kind"] == "shorts"]),
        film_length=band(lambda f: f["duration"]),
    )
    fixed = dict(
        fps=25, aspect="16:9, full frame, no bars", short_frame="9:16 (the sampled Shorts are 720x1280)",
        narration=dict(wpm_speaking=[180, 201], wpm_runtime=[148, 170], runtime_share=[0.79, 0.85], first_word_s=[0.04, 0.96],
                       sentence_words=[13, 14], lines_per_film=[15, 32],
                       how="caption files of four 2026 films; the first word from speech detection on all five"),
        camera=dict(moving_share=0.67, big_move_share=0.10, drift_pct_width_per_s=[1.1, 2.3],
                    how="a hand check of 32 shots in two films (first, middle and last frame compared), and the "
                        "deshake measure's slow-drift shots"),
        graphics=dict(slug_cap_height=0.025, name_cap_height=0.030, detail_cap_height=0.017, caption_cap_height=0.026,
                      portrait_width=0.22, caption_y=[0.60, 0.75], epilogue_photo_width=0.50,
                      how="1080p frames; sizes as a share of the frame height (widths of the frame width)"),
        sound=dict(no_silence="no stretch of 0.5 s under -40 dB in any of the five current films",
                   side_vs_mid_db=-15, band_levels_db={"20-60": -28.7, "60-250": -16.3, "250-2000": -19.6,
                                                       "2000-6000": -28.5, "6000-16000": -31.7}),
        structure=dict(chapters=[7, 11], chapter_minutes=[1.5, 2.0], trailer_days_before=[4, 6]),
    )
    for f in films:
        f.pop("_lens", None)
        f.pop("_slow", None)
    out = dict(measured="2026-12-05", note="Yarnhub's published films, measured with scripts/measure/video_stats.py. "
               "Shot counts are good to about +-10 % (cut detector hand-checked).", pace=pace, bands=bands, fixed=fixed,
               films=films)
    path = os.path.abspath(a.out)
    json.dump(out, open(path, "w"), indent=1)
    print("wrote", path)
    for k, p in pace.items():
        print(f"  {k:8s} {p['shots']:5d} shots  average {p['asl']:.2f}  median {p['median']:.2f}  p10 {p['p10']:.2f}  "
              f"p90 {p['p90']:.2f}  long take every {p['long_every_s']} s  mix "
              + " ".join(f"{100 * v:.0f}" for v in p["mix"].values()) + f"  minutes {p['minute_cuts']}")
    print("  bands", json.dumps(bands))


if __name__ == "__main__":
    main()

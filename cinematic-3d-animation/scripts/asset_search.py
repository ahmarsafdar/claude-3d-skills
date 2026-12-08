"""Searches the free 3D-model libraries for each asset a film needs, before anything gets built. The user's rule
(2026-11-15): when a project starts, search the free assets across the internet and use the best 3D model found;
build one only when none is good enough. What "best" means: references/asset-quality.md (their 100-point scale).

    python3 asset_search.py "fire extinguisher" ["knife switch" ...] [--count 6] [--rig] [--out search.json]
                            [--md shortlist.md] [--sheet candidates.jpg]

Searched directly (no login; nothing is downloaded but thumbnails):
  Sketchfab   downloadable models: licence, polygons, texture maps and resolution (from its glb), file size, likes,
              staff picks, animations
  BlenderKit  free models: licence (CC0 or royalty-free), polygons, texture resolution, pure PBR, UVs, rig, quad
              topology, real size, the community's quality rating, a native .blend
  Poly Haven  CC0 models: texture resolution, polygons, texel density, real size, downloads
Given as links to open in a browser, since they block scripts: CGTrader (free), TurboSquid (free), Free3D,
Smithsonian 3D (CC0 museum scans: real historical objects), CadNav, Pikbest.

Licence, for a monetised YouTube film: OK for CC0, CC BY (credit the author in the description), BlenderKit
royalty-free and Sketchfab Free Standard (Sketchfab's own licence; read the model page). NO for NonCommercial,
NoDerivatives, ShareAlike (the film could have to carry the same licence), editorial-only or personal-use models:
they are left out of the ranking and listed apart.
Listing points (out of the 45 a listing can show, from the 100-point scale): texture 15 (4K+ 15, 2K 12, 1K 8, under
4, unknown 6); materials 15 (pure PBR or 3+ maps 13, 1-2 maps 8, none 3, unknown 6); polygons 5 (5k-500k 5,
1k-5k or 500k-2M 3, else 1); rig 5 (--rig: rigged 5, not 0; without --rig everyone gets 5); file 5 (.blend 5, glb or
gltf 4, else 3). Geometry, proportions, fine details, UVs and lighting take the other 55, after looking at the model
from every side (the site's 3D viewer) and at asset_check.py after the download.
Ranking: relevance first (the share of the searched words found as whole words in the name, tags at half weight;
under 50 % is left out: a Poly Haven "fire" search otherwise brought a mantel clock), then listing points, then the
rating.
--sheet: each candidate's thumbnail, query by query in table order (4 across), to look at before listing any:
keyword hits lie (a "cave mask" search found a stone face).
Sketchfab allows about 120 quick searches, then HTTP 429: answers are cached for a week in ~/.cache/asset_search
and new searches are 4 s apart.
"""
import hashlib, json, os, re, subprocess, sys, tempfile, time, urllib.parse, urllib.request

CACHE = os.path.expanduser("~/.cache/asset_search")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
_last = {"t": 0.0}


def get(url, pause=0.0, ttl=7 * 86400):
    """URL -> parsed JSON, cached on disk; pause = seconds to keep between uncached calls."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest() + ".json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < ttl:
        return json.load(open(path))
    wait = _last["t"] + pause - time.time()
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.loads(r.read().decode("utf-8"))
    _last["t"] = time.time()
    json.dump(data, open(path, "w"))
    return data


def tex_points(res):
    return 6 if not res else 15 if res >= 4096 else 12 if res >= 2048 else 8 if res >= 1024 else 4


def poly_points(n):
    return 1 if not n else 5 if 5000 <= n <= 500000 else 3 if 1000 <= n <= 2000000 else 1


def words(text):
    """Whole lowercase words, a plural 's' dropped: "Extinguishers" -> "extinguisher"."""
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in re.findall(r"[a-z0-9]+", (text or "").lower())}


def relevance(q, name, tags=()):
    """The share of the searched words found as whole words in the name (or tags at half weight)."""
    want = words(q)
    if not want:
        return 0.0
    in_name, in_tags = words(name), words(" ".join(tags))
    return round(sum(1.0 if w in in_name else 0.5 if w in in_tags else 0.0 for w in want) / len(want), 2)


def licence_ok(label):
    """True for a licence that allows a monetised film (CC0, CC BY, royalty-free, Sketchfab Standard). NonCommercial,
    NoDerivatives, editorial and personal-use licences are out, and so is ShareAlike: the film could have to carry
    the same licence."""
    l = (label or "").lower()
    if re.search(r"noncommercial|non-commercial|\bnc\b|noderiv|\bnd\b|sharealike|share-alike|\bsa\b|editorial|"
                 r"personal", l):
        return False
    return bool(re.search(r"cc0|cc_zero|public domain|attribution|\bcc by\b|royalty|standard", l))


def sketchfab(q, n):
    url = "https://api.sketchfab.com/v3/search?" + urllib.parse.urlencode(
        dict(type="models", q=q, downloadable="true", count=max(n * 2, 12)))
    out = []
    for x in get(url, pause=4.0).get("results", []):
        glb = (x.get("archives") or {}).get("glb") or {}
        lic = (x.get("license") or {}).get("label", "")
        maps = glb.get("textureCount")
        out.append(dict(site="Sketchfab", rel=relevance(q, x.get("name", ""), [t.get("name", "") for t in
                                                                              x.get("tags") or []]),
                        name=x.get("name", ""), author=(x.get("user") or {}).get("username", ""),
                        licence=lic, ok=licence_ok(lic), polys=x.get("faceCount"), tex=glb.get("textureMaxResolution"),
                        maps=maps, pbr=None, rig=bool(x.get("animationCount")), file="glb",
                        size_mb=round(glb["size"] / 1e6, 1) if glb.get("size") else None,
                        rating=(x.get("likeCount") or 0) + (500 if x.get("staffpickedAt") else 0),
                        rating_text=f"{x.get('likeCount', 0)} likes" + (", staff pick" if x.get("staffpickedAt") else ""),
                        page=x.get("viewerUrl", ""), thumb=max((x.get("thumbnails") or {}).get("images", []) or [{}],
                                                            key=lambda t: abs((t.get("width") or 0) - 256)).get("url")))
    return out


def blenderkit(q, n):
    url = "https://www.blenderkit.com/api/v1/search/?query=" + urllib.parse.quote_plus(
        f"{q} asset_type:model is_free:true") + f"&page_size={max(n * 2, 12)}"
    out = []
    for x in get(url, pause=1.0).get("results", []):
        p = {d.get("parameterType"): d.get("value") for d in (x.get("parameters") or []) if isinstance(d, dict)}
        lic = {"cc_zero": "CC0", "royalty_free": "BlenderKit royalty-free"}.get(x.get("license"), x.get("license") or "")
        ra, rc = x.get("ratingsAverage") or {}, x.get("ratingsCount") or {}
        qual, nq = ra.get("quality"), rc.get("quality") or 0
        size = [p.get("dimensionX"), p.get("dimensionY"), p.get("dimensionZ")]
        out.append(dict(site="BlenderKit", rel=relevance(q, x.get("name", ""), x.get("tags") or []),
                        name=x.get("name", ""), author=(x.get("author") or {}).get("fullName", ""),
                        licence=lic, ok=licence_ok(lic), polys=p.get("faceCountRender") or p.get("faceCount"),
                        tex=p.get("textureResolutionMax"), maps=p.get("textureCount"), pbr=p.get("purePbr"),
                        rig=bool(p.get("rig")), file="blend",
                        size_mb=round(x["filesSize"] / 1e6, 1) if x.get("filesSize") else None,
                        rating=(qual or 0) * min(nq, 10) * 100,
                        rating_text=(f"quality {qual:.1f}/10 ({nq})" if qual else "unrated") +
                                    (f", {p.get('modelStyle')}" if p.get("modelStyle") else "") +
                                    (", quad" if p.get("meshPolyType") == "quad_dominant" else "") +
                                    (", no UVs" if p.get("uv") is False else ""),
                        dims_m=[round(d, 2) for d in size] if all(size) else None,
                        page="https://www.blenderkit.com/asset-gallery-detail/" + str(x.get("id", "")) + "/",
                        thumb=x.get("thumbnailMiddleUrl")))
    return out


def polyhaven(q, n):
    allm = get("https://api.polyhaven.com/assets?t=models", ttl=86400)
    hits = []
    for slug, x in allm.items():
        rel = relevance(q, x.get("name", slug), [*x.get("tags", []), *x.get("categories", [])])
        if rel >= 0.5:
            hits.append((rel, x.get("download_count", 0), slug, x))
    out = []
    for rel, dl, slug, x in sorted(hits, reverse=True)[:n * 2]:
        dims = x.get("dimensions")
        out.append(dict(site="Poly Haven", rel=rel, name=x.get("name", slug),
                        author=", ".join((x.get("authors") or {}).keys()),
                        licence="CC0", ok=True, polys=x.get("polycount"), tex=max(x.get("max_resolution") or [0]),
                        maps=None, pbr=True, rig=False, file="blend", size_mb=None, rating=dl,
                        rating_text=f"{dl} downloads", dims_m=[round(d / 1000, 2) for d in dims] if dims else None,
                        page=f"https://polyhaven.com/a/{slug}",
                        thumb=f"https://cdn.polyhaven.com/asset_img/thumbs/{slug}.png?width=256&height=256"))
    return out


def points(c, need_rig):
    mat = 13 if (c.get("pbr") or (c.get("maps") or 0) >= 3) else 8 if (c.get("maps") or 0) >= 1 else \
        3 if c.get("maps") == 0 else 6
    rig = (5 if c.get("rig") else 0) if need_rig else 5
    filep = 5 if c.get("file") == "blend" else 4 if c.get("file") in ("glb", "gltf") else 3
    return tex_points(c.get("tex")) + mat + poly_points(c.get("polys")) + rig + filep


def browser_links(q):
    slug, plus = "-".join(re.findall(r"\w+", q.lower())), urllib.parse.quote_plus(q)
    return {"CGTrader (free)": f"https://www.cgtrader.com/free-3d-models?keywords={plus}",
            "TurboSquid (free)": f"https://www.turbosquid.com/Search/3D-Models/free/{slug}",
            "Free3D": f"https://free3d.com/3d-models/{slug}",
            "Smithsonian 3D (CC0)": "https://3d.si.edu (search box)",
            "CadNav": "https://www.cadnav.com (search box; check each licence)",
            "Pikbest": "https://pikbest.com (search box; most need a paid licence for commercial use)",
            "Sketchfab (web)": f"https://sketchfab.com/search?q={plus}&type=models&features=downloadable",
            "BlenderKit (web)": f"https://www.blenderkit.com/asset-gallery?query={urllib.parse.quote(q)}",
            "Poly Haven (web)": f"https://polyhaven.com/models?s={urllib.parse.quote(q)}"}


def main():
    argv, opts, queries = sys.argv[1:], {}, []
    i = 0
    while i < len(argv):
        if argv[i] == "--rig":
            opts["rig"] = True
            i += 1
        elif argv[i].startswith("--"):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            queries.append(argv[i])
            i += 1
    if not queries:
        sys.exit(__doc__)
    n = int(opts.get("count", 6))
    report, md, thumbs = [], ["# Free 3D assets: search shortlist", ""], []
    for q in queries:
        cands, errors = [], []
        for name, fn in (("Sketchfab", sketchfab), ("BlenderKit", blenderkit), ("Poly Haven", polyhaven)):
            try:
                cands += fn(q, n)
            except Exception as e:
                errors.append(f"{name}: {e}")
        for c in cands:
            c["points"] = points(c, opts.get("rig"))
        ok = sorted([c for c in cands if c["ok"] and c["rel"] >= 0.5],
                    key=lambda c: (-c["rel"], -c["points"], -c["rating"]))[:n]
        no = [c for c in cands if not c["ok"]]
        print(f"\n== {q}: {len(cands)} found, {len(ok)} shown (licence OK), {len(no)} left out for their licence"
              + (f"; errors: {'; '.join(errors)}" if errors else ""))
        md += [f"## {q}", "", "| # | Site | Model | Match | Licence | Points /45 | Polygons | Textures | Size | Rating | Link |",
               "|---|---|---|---|---|---|---|---|---|---|---|"]
        for k, c in enumerate(ok, 1):
            tex = f"{c['tex'] // 1024}K" if c.get("tex") and c["tex"] >= 1024 else (str(c.get("tex")) if c.get("tex") else "?")
            maps = f", {c['maps']} maps" if c.get("maps") is not None else (", PBR" if c.get("pbr") else "")
            dims = f", {'x'.join(str(d) for d in c['dims_m'])} m" if c.get("dims_m") else ""
            print(f"  {k}. [{c['points']:2d}] {c['rel']:.0%} {c['site']:10s} {c['name'][:42]:42s} {c['licence'][:24]:24s} "
                  f"{c.get('polys') or '?'} polys, {tex}{maps}{dims}, {c['rating_text']}")
            md.append(f"| {k} | {c['site']} | {c['name']} | {c['rel']:.0%} | {c['licence']} | {c['points']} | {c.get('polys') or '?'} | "
                      f"{tex}{maps}{dims} | {c.get('size_mb') or '?'} MB | {c['rating_text']} | [page]({c['page']}) |")
            thumbs.append((q, k, c.get("thumb")))
        md += ["", "Search by hand (they block scripts): " + " · ".join(
            f"[{k}]({v})" if v.startswith("http") and " " not in v else f"{k}: {v}"
            for k, v in browser_links(q).items()), ""]
        report.append(dict(query=q, candidates=ok, licence_no=[dict(site=c["site"], name=c["name"],
                                                                    licence=c["licence"], page=c["page"]) for c in no],
                           browser=browser_links(q), errors=errors))
    if "out" in opts:
        json.dump(report, open(opts["out"], "w"), indent=1)
        print("\nwrote", opts["out"])
    if "md" in opts:
        open(opts["md"], "w").write("\n".join(md) + "\n")
        print("wrote", opts["md"])
    if "sheet" in opts and thumbs:
        with tempfile.TemporaryDirectory() as tmp:
            files = []
            for k, (q, rank, url) in enumerate(thumbs):
                path = os.path.join(tmp, f"t_{k:04d}.png")
                raw = os.path.join(tmp, f"raw_{k:04d}")
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": UA})
                    open(raw, "wb").write(urllib.request.urlopen(req, timeout=30).read())
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-vf",
                                    "scale=256:256:force_original_aspect_ratio=decrease,pad=256:256:(ow-iw)/2:(oh-ih)/2,"
                                    "format=rgb24", "-frames:v", "1", path], check=True)
                except Exception:
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=256x256",
                                    "-vf", "format=rgb24", "-frames:v", "1", path], check=True)
                files.append(path)
            cols = 4                                # one pixel format for all: a format change mid-sequence
            rows = -(-len(files) // cols)           # restarts ffmpeg's tile and only the last few survive
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(tmp, "t_%04d.png"),
                            "-vf", f"format=rgb24,tile={cols}x{rows}:padding=4:color=white", "-frames:v", "1",
                            "-q:v", "3",
                            opts["sheet"]], check=True)
        print(f"sheet: {opts['sheet']} ({cols} across, row by row: " +
              ", ".join(f"{k + 1}={q} #{rank}" for k, (q, rank, _) in enumerate(thumbs)) + ")")


main()

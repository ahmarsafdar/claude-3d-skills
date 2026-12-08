#!/usr/bin/env python3
"""One decode pass over a video; writes per-frame measurements to an .npz.

    .venv/bin/python -I scripts/analyze_video.py VIDEO.mp4 OUT.npz

Per frame (frame i compared with frame i-1), at 360x640 analysis size:
  mad      mean |gray_i - gray_{i-1}| / 255 on a 90x160 thumbnail (cut detector)
  hist     Bhattacharyya distance of 16x4x4 HSV histograms (cut detector)
  luma     mean gray / 255 (fades, flashes)
  sim      similarity transform i-1 -> i fitted to LK-tracked corners with RANSAC:
           [scale, rot_rad, tx_c, ty_c, inlier_ratio, n_tracked, outlier_med_px,
            homog_inlier_ratio]
           tx_c / ty_c are the shift of the frame CENTRE in analysis pixels, so a pure
           push-in has tx_c = ty_c = 0 and scale > 1.
  sharp    Laplacian variance of the whole frame and an 8x4 grid (rows x cols) of
           mean Laplacian energy (depth-of-field map)
  pc       phase correlation of the top 70% of 90x160 thumbnails i-1 -> i: [dx, dy,
           response] in analysis pixels; still works on motion-blurred frames where LK fails
  cap      caption band (70-88% of the height): [white px count, x0, x1, y0, y1] of
           pixels whose darkest channel is above 225, in analysis pixels
  thumb    36x64 RGB thumbnail of every frame (offline cut detection)
Every 10th frame also: Lab statistics, a chroma-weighted hue histogram, vignette
ratio and 400 random Lab pixels for palette clustering.
"""
import subprocess
import sys

import cv2
import numpy as np

W, H = 360, 640


def frames(path, w=W, h=H):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-an", "-sn",
           "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=10 ** 8)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.stdout.close()
    p.wait()


def probe_fps(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=avg_frame_rate", "-of", "default=nw=1:nk=1", path],
                         capture_output=True, text=True).stdout.strip()
    a, b = out.split("/")
    return float(a) / float(b)


LK = dict(winSize=(21, 21), maxLevel=3,
          criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
CENTER = np.array([W / 2.0, H / 2.0])
# Burned-in captions sit at 76-81% of the height. Static text corners would win the RANSAC
# vote and read as "camera still", and caption changes would read as cuts, so the band
# 70-88% is left out of every motion, cut and sharpness measure.
B0, B1 = int(0.70 * H), int(0.88 * H)
FEAT_MASK = np.full((H, W), 255, np.uint8)
FEAT_MASK[B0:B1] = 0
SB0, SB1 = int(0.70 * 160), int(np.ceil(0.88 * 160))
SMALL_ROWS = np.r_[0:SB0, SB1:160]
SMALL_MASK = np.full((160, 90), 255, np.uint8)
SMALL_MASK[SB0:SB1] = 0


def global_motion(prev, cur):
    nan = [np.nan] * 8
    p0 = cv2.goodFeaturesToTrack(prev, maxCorners=500, qualityLevel=0.005, minDistance=7, blockSize=7,
                                 mask=FEAT_MASK)
    if p0 is None or len(p0) < 12:
        return nan
    p1, st, _ = cv2.calcOpticalFlowPyrLK(prev, cur, p0, None, **LK)
    p0r, st2, _ = cv2.calcOpticalFlowPyrLK(cur, prev, p1, None, **LK)
    fb = np.linalg.norm((p0 - p0r).reshape(-1, 2), axis=1)
    good = (st.ravel() == 1) & (st2.ravel() == 1) & (fb < 0.5)
    if good.sum() < 12:
        return nan[:5] + [float(good.sum())] + nan[6:]
    a, b = p0.reshape(-1, 2)[good], p1.reshape(-1, 2)[good]
    M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=1.0,
                                         maxIters=2000, confidence=0.995)
    if M is None:
        return nan[:5] + [float(len(a))] + nan[6:]
    A, t = M[:, :2], M[:, 2]
    s = float(np.hypot(A[0, 0], A[1, 0]))
    th = float(np.arctan2(A[1, 0], A[0, 0]))
    tc = A @ CENTER + t - CENTER
    inl = inl.ravel().astype(bool)
    pred = a @ A.T + t
    res = np.linalg.norm(b - pred, axis=1)
    out_med = float(np.median(res[~inl])) if (~inl).sum() >= 3 else 0.0
    Hm, inlH = cv2.findHomography(a, b, cv2.RANSAC, 0.75)
    hr = float(inlH.mean()) if inlH is not None else np.nan
    return [s, th, float(tc[0]), float(tc[1]), float(inl.mean()), float(len(a)), out_med, hr]


def lab_stats(rgb, rng):
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    C = np.hypot(A, B)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    S = hsv[..., 1].astype(np.float32) / 255.0
    hue = (np.degrees(np.arctan2(B, A)) + 360.0) % 360.0
    hh, _ = np.histogram(hue, bins=36, range=(0, 360), weights=C)
    h, w = L.shape
    cy0, cy1, cx0, cx1 = h // 4, 3 * h // 4, w // 4, 3 * w // 4
    cm = L[cy0:cy1, cx0:cx1].mean()
    k = int(0.12 * min(h, w))
    corners = np.concatenate([L[:k, :k].ravel(), L[:k, -k:].ravel(), L[-k:, :k].ravel(), L[-k:, -k:].ravel()])
    pct = np.percentile(L, [1, 5, 25, 50, 75, 95, 99])
    stats = [L.mean(), L.std(), *pct, A.mean(), B.mean(), C.mean(), np.percentile(C, 90), S.mean(),
             float((L < 3).mean()), float((L > 97).mean()), corners.mean() / max(cm, 1e-3)]
    idx = rng.choice(L.size, 400, replace=False)
    px = lab.reshape(-1, 3)[idx]
    return np.array(stats, np.float32), hh.astype(np.float32), px.astype(np.float32)


def main(path, out):
    fps = probe_fps(path)
    rng = np.random.default_rng(0)
    mad, hist, luma, sim, sharp, grid = [], [], [], [], [], []
    pc, cap, thumbs = [], [], []
    win = cv2.createHanningWindow((90, SB0), cv2.CV_32F)
    y0b, y1b = int(0.70 * H), int(0.88 * H)
    cframes, cstats, chue, cpx = [], [], [], []
    prev_g = prev_small = prev_h = None
    for i, rgb in enumerate(frames(path)):
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        small = cv2.resize(g, (90, 160), interpolation=cv2.INTER_AREA).astype(np.float32)
        hsv = cv2.cvtColor(cv2.resize(rgb, (90, 160), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2HSV)
        hh = cv2.calcHist([hsv], [0, 1, 2], SMALL_MASK, [16, 4, 4], [0, 180, 0, 256, 0, 256])
        cv2.normalize(hh, hh)
        lap = cv2.Laplacian(g, cv2.CV_32F)
        e = lap * lap
        grid.append(e.reshape(8, H // 8, 4, W // 4).mean(axis=(1, 3)))
        sharp.append(float(np.concatenate([lap[:B0].ravel(), lap[B1:].ravel()]).var()))
        luma.append(float(g.mean()) / 255.0)
        thumbs.append(cv2.resize(rgb, (36, 64), interpolation=cv2.INTER_AREA))
        band = rgb[y0b:y1b].min(axis=2) > 225
        ys, xs = np.nonzero(band)
        cap.append([len(xs), xs.min(), xs.max(), ys.min() + y0b, ys.max() + y0b] if len(xs) else [0, -1, -1, -1, -1])
        if prev_g is None:
            mad.append(np.nan); hist.append(np.nan); sim.append([np.nan] * 8); pc.append([np.nan] * 3)
        else:
            mad.append(float(np.abs(small[SMALL_ROWS] - prev_small[SMALL_ROWS]).mean()) / 255.0)
            hist.append(float(cv2.compareHist(prev_h, hh, cv2.HISTCMP_BHATTACHARYYA)))
            sim.append(global_motion(prev_g, g))
            (dx, dy), resp = cv2.phaseCorrelate(prev_small[:SB0].copy(), small[:SB0].copy(), win)
            pc.append([dx * W / 90.0, dy * H / 160.0, resp])
        if i % 10 == 0:
            st, hu, px = lab_stats(rgb, rng)
            cframes.append(i); cstats.append(st); chue.append(hu); cpx.append(px)
        prev_g, prev_small, prev_h = g, small, hh
    np.savez_compressed(out, fps=fps, mad=np.array(mad, np.float32), hist=np.array(hist, np.float32),
                        luma=np.array(luma, np.float32), sim=np.array(sim, np.float32),
                        sharp=np.array(sharp, np.float32), grid=np.array(grid, np.float32),
                        cframes=np.array(cframes), cstats=np.array(cstats), chue=np.array(chue),
                        cpx=np.array(cpx), size=np.array([W, H]), pc=np.array(pc, np.float32),
                        cap=np.array(cap, np.int32), thumb=np.array(thumbs, np.uint8))
    print(f"{path}: {len(mad)} frames at {fps:.3f} fps")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

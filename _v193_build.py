"""v1.9.3 — 배너 애니메이션을 1080x360 고해상도로 다시 만든다.

raw 1280x720(또는 9:16) 영상 → 흰 바탕 정규화 → 골반(hip) 중심으로 프레임마다 가로 정렬
→ 1080x360 흰 캔버스에 캐릭터를 크게 배치 → 민트 바닥 톤(glow) + 바닥 그림자(shadow)
→ 루프 구간 탐색(시작/끝 자세 오차 최소) → Animated WebP

v1.9.2(_v192_build.py)와 같은 알고리즘이고, 캔버스만 720x240 → 1080x360(1.5배)로 키웠다.

사용:
  python3 _v193_build.py analyze m run-m-raw
  python3 _v193_build.py build run-m-raw m 57 24 0 out_dir      (start, loop_len, fade_frames)
"""
import os
import sys
import cv2
import numpy as np
from PIL import Image

SRC = "brand/run-src"

W, H = 1080, 360
TARGET_H = 334.0      # 캔버스 360 중 캐릭터 키 (v1.9.2 와 같은 비율: 223/240 = 0.929)
TOP_Y = 10
CX = W / 2.0
PAD = 60              # 크롭 여백 (1.5배)
FEATHER = 21


def _load_rgb(name, size=None):
    im = Image.open(os.path.join(SRC, name)).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im).astype(np.float32)


def _load_rgba(name, size=None):
    im = Image.open(os.path.join(SRC, name)).convert("RGBA")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im).astype(np.float32)


GLOW_RUN = _load_rgb("glow.png", (W, H))
GLOW_REST = _load_rgb("glow-rest.png", (W, H))
SHADOW = _load_rgba("shadow-run.png", (W, H))


def iter_frames(name, start=0, end=10 ** 9):
    """영상 프레임을 하나씩 넘겨준다 (전체를 메모리에 쌓지 않는다)."""
    cap = cv2.VideoCapture(os.path.join(SRC, name + ".mp4"))
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        if start <= i <= end:
            yield cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
        i += 1
    cap.release()


def normalize_bg(fr):
    small = cv2.resize(fr, (320, 180), interpolation=cv2.INTER_AREA)
    mn = small.min(axis=2)
    mask = (mn < 232).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((9, 9), np.uint8), iterations=2)
    bg = cv2.inpaint(small, mask, 5, cv2.INPAINT_TELEA)
    bg = cv2.GaussianBlur(bg, (0, 0), 12)
    bg = cv2.resize(bg, (fr.shape[1], fr.shape[0]), interpolation=cv2.INTER_CUBIC)
    gain = 255.0 / np.clip(bg.astype(np.float32), 1.0, 255.0)
    gain = np.clip(gain, 1.0, 1.9)
    return np.clip(fr.astype(np.float32) * gain, 0, 255)


def anchor(f):
    """(골반 x 중심, 머리끝 y, 캐릭터 높이, bbox)."""
    if True:
        dist = np.linalg.norm(255.0 - f, axis=2)
        m = (dist > 14).astype(np.uint8)
        n, lab, stats, _c = cv2.connectedComponentsWithStats(m, 8)
        if n < 2:
            return (CX, 0.0, 1.0, (0, 0, 1, 1))
        i = 1 + int(np.argmax(stats[1:, 4]))
        x0, y0, w, h0, _a = stats[i]
        blob = (lab == i).astype(np.uint8)
        ff = blob.copy()
        mask2 = np.zeros((blob.shape[0] + 2, blob.shape[1] + 2), np.uint8)
        cv2.floodFill(ff, mask2, (0, 0), 1)
        filled = blob | (1 - ff)
        yy, xx = np.where(filled > 0)
        y0f, y1f = int(yy.min()), int(yy.max())
        h = float(y1f - y0f)
        band = filled[int(y0f + h * 0.38):int(y0f + h * 0.55) + 1, :]
        ys2, xs2 = np.where(band > 0)
        hipx = float(np.median(xs2)) if len(xs2) else float((xx.min() + xx.max()) / 2)
        return (hipx, float(y0f), h, (int(xx.min()), y0f, int(xx.max()), y1f))


def feather(h, w, f):
    ax = np.minimum(1.0, np.minimum(np.arange(w), np.arange(w)[::-1]) / float(f))
    ay = np.minimum(1.0, np.minimum(np.arange(h), np.arange(h)[::-1]) / float(f))
    ax = ax * ax * (3 - 2 * ax)
    ay = ay * ay * (3 - 2 * ay)
    return (ay[:, None] * ax[None, :]).astype(np.float32)[:, :, None]


def compose_one(f, anch, s, y_ref, glow, shadow=True):
    hipx, y0, h, bb = anch
    x0, _y0, x1, _y1 = bb
    cx0, cy0 = max(0, int(x0 - PAD)), max(0, int(_y0 - PAD))
    cx1, cy1 = min(f.shape[1], int(x1 + PAD)), min(f.shape[0], int(_y1 + PAD))
    crop = f[cy0:cy1, cx0:cx1]
    nh = max(1, int(round(crop.shape[0] * s)))
    nw = max(1, int(round(crop.shape[1] * s)))
    rs = cv2.resize(crop.astype(np.uint8), (nw, nh), interpolation=cv2.INTER_AREA).astype(np.float32)
    px = int(round(CX - s * (hipx - cx0)))
    py = int(round(TOP_Y - s * (y_ref - cy0)))
    canvas = np.full((H, W, 3), 255.0, np.float32)
    sx0, sy0 = max(0, -px), max(0, -py)
    dx0, dy0p = max(0, px), max(0, py)
    w = min(nw - sx0, W - dx0)
    hh = min(nh - sy0, H - dy0p)
    if w > 0 and hh > 0:
        patch = rs[sy0:sy0 + hh, sx0:sx0 + w]
        a = feather(hh, w, FEATHER)
        base = canvas[dy0p:dy0p + hh, dx0:dx0 + w]
        canvas[dy0p:dy0p + hh, dx0:dx0 + w] = base * (1 - a) + patch * a
    img = np.clip(canvas * glow / 255.0, 0, 255)
    if shadow:
        sa = SHADOW[:, :, 3:4] / 255.0
        img = img * (1 - sa) + SHADOW[:, :, :3] * sa
    return np.clip(img, 0, 255).astype(np.uint8)


def _anchors(name, start, end):
    return [anchor(normalize_bg(fr)) for fr in iter_frames(name, start, end)]


def _norm_scale(anc, y_ref=None):
    s = TARGET_H / float(np.median([a[2] for a in anc]))
    if y_ref is None:
        y_ref = float(np.median([a[1] for a in anc]))
    return s, y_ref


def _sig(img):
    return cv2.resize(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), (180, 60),
                      interpolation=cv2.INTER_AREA).astype(np.float32)


def analyze(name, glow):
    anc = _anchors(name, 0, 10 ** 9)
    s, y_ref = _norm_scale(anc)
    sigs = [_sig(compose_one(normalize_bg(fr), a, s, y_ref, glow, shadow=False))
            for fr, a in zip(iter_frames(name), anc)]
    n = len(sigs)
    step = float(np.mean([np.abs(sigs[i] - sigs[i + 1]).mean() for i in range(n - 1)]))
    print("%s frames=%d scale=%.4f y_ref=%.1f mean_step=%.2f" % (name, n, s, y_ref, step))
    res = []
    for L in range(16, 73):
        if L >= n:
            break
        for i in range(0, n - L):
            res.append((float(np.abs(sigs[i + L] - sigs[i]).mean()), i, L))
    res.sort()
    for d, i, L in res[:10]:
        print("  seam %.2f start=%d L=%d (%.2fs) ratio %.2f" % (d, i, L, L / 24.0, d / max(step, 1e-6)))


def build(name, start, L, fade, outdir, glow, shadow=True):
    a0, a1 = start - 4, start + L + 4
    anc = _anchors(name, a0, a1)
    s, y_ref = _norm_scale(anc)
    os.makedirs(outdir, exist_ok=True)
    seg = []
    for k, (fr, a) in enumerate(zip(iter_frames(name, a0, a1), anc)):
        if 4 <= k < 4 + L:
            seg.append(compose_one(normalize_bg(fr), a, s, y_ref, glow, shadow=shadow))
        if k >= 4 + L:
            break
    if fade > 0:
        seg = [np.asarray(x, np.float32) for x in seg]
        for k in range(fade):
            j = L - fade + k
            w = (k + 1.0) / (fade + 1.0)
            seg[j] = seg[j] * (1 - w) + seg[k] * w
        seg = [np.clip(x, 0, 255).astype(np.uint8) for x in seg]
    for i, c in enumerate(seg):
        Image.fromarray(c).save(os.path.join(outdir, "f%03d.png" % i))
    print("built %s start=%d L=%d fade=%d -> %s (%d frames, %.2fs @24fps)"
          % (name, start, L, fade, outdir, len(seg), len(seg) / 24.0))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "analyze":
        g = sys.argv[2]
        analyze(sys.argv[3], GLOW_RUN if g == "run" else GLOW_REST)
    elif cmd == "build":
        name, g, start, L, fade, outdir = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]), sys.argv[7]
        build(name, start, L, fade, outdir, GLOW_RUN if g == "run" else GLOW_REST)

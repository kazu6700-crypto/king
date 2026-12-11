#!/usr/bin/env python3
"""여자아이 앞머리 주황 브릿지 정리 — 굵고 번진 두 줄 → 남자아이와 같은 결의 가는 한 획

1) 여자아이 머리의 주황(본체 + 안티에일리어싱 잔여)을 주변 머리카락 색으로 메운다.
2) 남자아이 브릿지 색(원본 추출)으로 가는 한 획만 절차적으로 그린다.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC = "_gen/twoshot_teal_v2_qr.png"
OUT = "_gen/twoshot_teal_v4_fringe.png"
ROI = (330, 340, 490, 580)
BOY = (500, 285, 575, 440)
SS = 4

SRC_IMG = Image.open(SRC).convert("RGB")
A = np.array(SRC_IMG)


def orange_mask(arr, tol=45):
    R = arr[..., 0].astype(np.int16); G = arr[..., 1].astype(np.int16); B = arr[..., 2].astype(np.int16)
    return (R - B >= tol) & (R - G >= tol) & (R >= 85)


def warm_mask(arr):
    """주황 본체 + AA 잔여. 피부(밝은 살구)는 제외."""
    R = arr[..., 0].astype(np.int16); G = arr[..., 1].astype(np.int16); B = arr[..., 2].astype(np.int16)
    skin = (R > 200) & (G > 165) & (B > 130)
    return (R >= 45) & (R - B >= 12) & (R - G >= 6) & ~skin


x0, y0, x1, y1 = ROI
roi = A[y0:y1, x0:x1].astype(np.float32)

bx0, by0, bx1, by1 = BOY
bm = orange_mask(A[by0:by1, bx0:bx1])
boy_col = np.median(A[by0:by1, bx0:bx1][bm], axis=0)
print("boy stroke color", boy_col)

H, W = roi.shape[:2]
target = warm_mask(roi)
print("warm px in roi", int(target.sum()))

hair = (roi[..., 2] > roi[..., 0] + 15) & (roi[..., 2] > 40) & (roi[..., 0] < 100) & ~target
done = hair.copy()
fill = target.copy()
for r in (6, 9, 14, 20, 28, 38):
    for y, x in np.argwhere(fill & ~done):
        y0w, y1w = max(0, y - r), min(H, y + r + 1)
        x0w, x1w = max(0, x - r), min(W, x + r + 1)
        win = done[y0w:y1w, x0w:x1w]
        if win.sum() >= 3:
            roi[y, x] = np.median(roi[y0w:y1w, x0w:x1w][win], axis=0)
            done[y, x] = True
    left = int((fill & ~done).sum())
    print("  r", r, "remaining", left)
    if left == 0:
        break
print("warm left", int(warm_mask(roi).sum()))

# 가는 한 획: 위(뾰족) → 아래(뾰족), 완만한 곡선. 최대 폭 8px(원본 928 기준)
P0, P1, P2 = (382.5, 384), (391, 416), (398.5, 460)
N = 240
pts = []
for i in range(N + 1):
    t = i / N
    pts.append(((1 - t) ** 2 * P0[0] + 2 * (1 - t) * t * P1[0] + t * t * P2[0],
                (1 - t) ** 2 * P0[1] + 2 * (1 - t) * t * P1[1] + t * t * P2[1]))
# 폭: 위쪽은 빠르게, 아래쪽은 천천히 좁아지는 잎 모양
def width_at(t):
    return 4.2 * (np.sin(np.pi * (t ** 0.85)) ** 0.8)

left_edge, right_edge = [], []
for i, (px, py) in enumerate(pts):
    t = i / N
    nx2, ny2 = pts[min(i + 1, N)]
    nx1, ny1 = pts[max(i - 1, 0)]
    dx, dy = nx2 - nx1, ny2 - ny1
    ln = max((dx * dx + dy * dy) ** 0.5, 1e-9)
    ux, uy = -dy / ln, dx / ln
    w = width_at(t)
    left_edge.append((px + ux * w, py + uy * w))
    right_edge.append((px - ux * w, py - uy * w))

layer = Image.new("L", (W * SS, H * SS), 0)
d = ImageDraw.Draw(layer)
poly = [(p[0] - x0, p[1] - y0) for p in left_edge] + [(p[0] - x0, p[1] - y0) for p in reversed(right_edge)]
d.polygon([(px * SS, py * SS) for px, py in poly], fill=255)
layer = layer.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.35))
alpha = np.array(layer).astype(np.float32) / 255.0

rgb = roi * (1 - alpha[..., None]) + np.array(boy_col, np.float32) * alpha[..., None]

# ── 3b) 주황이 있던 자리의 회색빛 AA 잔여 픽셀 정리(윤곽선·획은 보존)
import cv2 as _cv
dil = _cv.dilate(target.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
stray = dil & (rgb[..., 2] - rgb[..., 0] < 12) & (rgb.max(axis=-1) < 130) & (rgb.max(axis=-1) > 45) & (alpha < 0.05)
for y, x in np.argwhere(stray):
    y0w, y1w = max(0, y - 6), min(H, y + 7)
    x0w, x1w = max(0, x - 6), min(W, x + 7)
    win = hair[y0w:y1w, x0w:x1w]
    if win.sum() >= 6:
        rgb[y, x] = np.median(rgb[y0w:y1w, x0w:x1w][win], axis=0)
print("stray cleaned", int(stray.sum()))

# ── 3c) 주황이 지나간 자리의 회색·갈색 반점(윤곽선 아닌 중간 밝기) 정리
region = np.zeros((H, W), bool)
region[380 - y0:505 - y0, 385 - x0:435 - x0] = True
speck = region & (alpha < 0.02) & (rgb[..., 2] - rgb[..., 0] < 25) & (rgb[..., 0] < 150) \
        & (rgb.max(axis=-1) >= 45) & (rgb.max(axis=-1) < 150)
cnt = 0
for y, x in np.argwhere(speck):
    y0w, y1w = max(0, y - 8), min(H, y + 9)
    x0w, x1w = max(0, x - 8), min(W, x + 9)
    win = hair[y0w:y1w, x0w:x1w]
    if win.sum() >= 8:
        rgb[y, x] = np.median(rgb[y0w:y1w, x0w:x1w][win], axis=0)
        cnt += 1
print("speck cleaned", cnt, "of", int(speck.sum()))

out = A.copy()
out[y0:y1, x0:x1] = np.clip(rgb, 0, 255).astype(np.uint8)
Image.fromarray(out).save(OUT)
print("saved", OUT)

c = Image.fromarray(out).crop((355, 360, 430, 500))
c.resize((c.width * 8, c.height * 8), Image.LANCZOS).save("_check_fringe_a2.png")
c2 = Image.fromarray(out).crop((330, 330, 470, 560))
c2.resize((c2.width * 4, c2.height * 4), Image.LANCZOS).save("_fringe_fixed.png")

#!/usr/bin/env python3
"""흰 배경 마스터 → 투명 매트 → 인트로 밴드 크롭(928px, 하단은 흰색으로 페이드) → 파생본"""
import numpy as np, os, sys
from PIL import Image, ImageFilter
from collections import deque

SRC = sys.argv[1] if len(sys.argv) > 1 else "_gen/twoshot_teal_v3_mark.png"
TAG = sys.argv[2] if len(sys.argv) > 2 else "v3"
OUT = "brand"
CROP_BOTTOM = int(sys.argv[3]) if len(sys.argv) > 3 else 990

im = Image.open(SRC).convert("RGB")
w, h = im.size
a = np.array(im).astype(np.int16)
near_white = (a.min(axis=-1) >= 238) & ((a.max(axis=-1) - a.min(axis=-1)) <= 14)

H, W = near_white.shape
seed = np.zeros_like(near_white)
seed[0, :] = near_white[0, :]
seed[-1, :] = near_white[-1, :]
seed[:, 0] = near_white[:, 0]
seed[:, -1] = near_white[:, -1]
vis = seed.copy()
q = deque(zip(*np.nonzero(seed)))
while q:
    y, x = q.popleft()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ny, nx = y + dy, x + dx
        if 0 <= ny < H and 0 <= nx < W and near_white[ny, nx] and not vis[ny, nx]:
            vis[ny, nx] = True
            q.append((ny, nx))
bg = vis
print("bg fraction %.3f" % bg.mean())

alpha = np.where(bg, 0, 255).astype(np.uint8)
alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.MinFilter(3)))
alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.6)))

rgb = np.array(im).astype(np.float32)
al = alpha.astype(np.float32) / 255.0
solid = rgb.copy()
for _ in range(4):
    blur = np.array(Image.fromarray(np.clip(solid, 0, 255).astype(np.uint8))
                    .filter(ImageFilter.GaussianBlur(4))).astype(np.float32)
    solid = np.where(al[..., None] < 0.72, blur, solid)
master = Image.fromarray(np.clip(np.dstack([solid, alpha.astype(np.float32)]), 0, 255).astype(np.uint8), "RGBA")
master.save(f"{OUT}/intro_pair_master.png")

ys, xs = np.where(np.array(master)[..., 3] > 8)
print("bbox", xs.min(), ys.min(), xs.max(), ys.max())
top = max(ys.min() - 8, 0)
hero = master.crop((0, top, w, min(CROP_BOTTOM, master.height)))
hh = hero.height
print("hero", hero.size)

# 하단은 알파 대신 '흰색'으로 페이드 (흰 배경에서 회색 띠·계단 없이 사라지게)
arr = np.array(hero).astype(np.float32)
fade_start = int(hh * 0.90)
t = np.clip((np.arange(hh) - fade_start) / max(hh - fade_start - 1, 1), 0, 1)[:, None, None] ** 1.15
arr[..., :3] = arr[..., :3] * (1 - t) + 255.0 * t
hero = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
hero.save(f"{OUT}/intro_pair_hero.png")

for width, colors in ((928, 256), (640, 192)):
    img = hero.resize((width, round(hero.height * width / hero.width)), Image.LANCZOS)
    p = f"{OUT}/intro_pair_hero_{width}.png"
    img.quantize(colors=colors, method=Image.FASTOCTREE, dither=Image.FLOYDSTEINBERG).save(p, optimize=True)
    print(p, img.size, os.path.getsize(p) // 1024, "KB")
print("hero png", os.path.getsize(f"{OUT}/intro_pair_hero.png") // 1024, "KB")

prev_w = 267
pv = Image.new("RGB", (prev_w, round(hero.height * prev_w / hero.width)), (255, 255, 255))
r = hero.resize(pv.size, Image.LANCZOS)
pv.paste(r, (0, 0), r)
pv.save(f"_preview_white_{TAG}.png")
print("aspect %.3f" % (hero.width / hero.height))

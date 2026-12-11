#!/usr/bin/env python3
"""두 캐릭터(폰 든 투샷) 매트 + 인트로 배치용 크롭"""
import numpy as np
from PIL import Image, ImageFilter
from collections import deque

SRC = "/workspace/work/king-intro-art/_gen/twoshot_phone_v2.png"
OUT = "/workspace/work/king-intro-art/brand"

im = Image.open(SRC).convert("RGB")
w, h = im.size
a = np.array(im).astype(np.int16)
corners = [a[0, 0], a[0, w - 1], a[h - 1, 0], a[h - 1, w - 1]]
cream = np.median(np.array(corners), axis=0)
print("bg cream:", cream, "size", im.size)

dist = np.sqrt(((a - cream) ** 2).sum(axis=-1))
cand = dist < 16

# 1) 테두리에서 이어진 배경
H, W = cand.shape
seed = np.zeros_like(cand)
for sl in (np.s_[0, :], np.s_[-1, :], np.s_[:, 0], np.s_[:, -1]):
    seed[sl] = cand[sl]
vis = seed.copy()
q = deque(zip(*np.nonzero(seed)))
while q:
    y, x = q.popleft()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ny, nx = y + dy, x + dx
        if 0 <= ny < H and 0 <= nx < W and cand[ny, nx] and not vis[ny, nx]:
            vis[ny, nx] = True
            q.append((ny, nx))
bg = vis
print("flood bg %.3f" % bg.mean())

# 2) 캐릭터 몸 사이에 갇힌 크림도 제거 (전역, 아주 좁은 허용치)
bg_all = cand
print("after global key %.3f" % bg_all.mean())

alpha = np.where(bg_all, 0, 255).astype(np.uint8)
# 크림색 경계 테두리(라이트 halo) 제거: 1px 침식 + 밝은 경계 픽셀 제거
ai = Image.fromarray(alpha, "L").filter(ImageFilter.MinFilter(3))
am0 = np.array(ai)
for _ in range(2):
    tr = am0 < 8
    td = np.array(Image.fromarray(np.where(tr, 255, 0).astype(np.uint8), "L").filter(ImageFilter.MaxFilter(5))) > 127
    rim = td & ~tr
    light = (a.min(axis=-1) > 185)
    am0 = np.where(rim & light, 0, am0).astype(np.uint8)
ai = Image.fromarray(am0, "L").filter(ImageFilter.GaussianBlur(0.5))
al = np.array(ai).astype(np.float32) / 255.0
rgb = np.array(im).astype(np.float32)
solid = rgb.copy()
for _ in range(4):
    blur = np.array(Image.fromarray(np.clip(solid, 0, 255).astype(np.uint8))
                    .filter(ImageFilter.GaussianBlur(4))).astype(np.float32)
    solid = np.where(al[..., None] < 0.7, blur, solid)
out = Image.fromarray(np.clip(np.dstack([solid, al * 255.0]), 0, 255).astype(np.uint8), "RGBA")

am = np.array(out)[..., 3]
ys, xs = np.where(am > 8)
print("content bbox", xs.min(), ys.min(), xs.max(), ys.max())
out.save(f"{OUT}/intro_pair_master.png")
out.resize((464, 847), Image.LANCZOS).save(f"{OUT}/intro_pair_512.png")

# 인트로 하단 밴드용 크롭: 머리끝~허벅지 (다리 끝은 화면 아래로 잘림)
crop = (0, max(ys.min() - 10, 0), w, 1010)
hero = out.crop(crop)
hero.save(f"{OUT}/intro_pair_hero.png")
print("hero", hero.size, "aspect %.3f" % (hero.width / hero.height))

def on(bgcolor, path, size=(928, 1010)):
    c = Image.new("RGB", size, bgcolor)
    c.paste(hero.resize(size, Image.LANCZOS), (0, 0), hero.resize(size, Image.LANCZOS))
    c.save(path)

on((23, 52, 114), "/workspace/work/king-intro-art/_pair_hero_navy.png")

#!/usr/bin/env python3
"""홈 역할 카드용 캐릭터 PNG 만들기 (원본 → brand/role_boss_420.png · brand/role_worker_420.png)

원본(대표님 확정 그림): /workspace/downloads/출근온-홈-사업자-남자.png · 출근온-홈-근무자-여자.png
 - 인물이 흰 카드(검은 테두리)의 왼쪽/오른쪽 모서리를 두 손으로 잡고 있는 그림.
 - 앱에서는 카드를 CSS로 다시 그리므로, 카드 테두리와 카드 안쪽 흰색을 지우고
   '인물 + 손가락'만 남긴다. 손가락이 카드 테두리를 넘어오는 부분만 살린다.

처리 순서
 1) ink = 흰 배경이 아닌 픽셀 / skin = 살색 픽셀
 2) 카드 테두리(둥근 사각형 경로 ±6px)는 지운다 → 앱이 그리는 CSS 테두리가 그 자리를 대신한다
 3) 카드 사각형 안쪽은 '손가락 주변(skin 팽창)'만 남긴다
 4) 눈동자·이빨처럼 인물 안쪽에 갇힌 흰색 구멍은 작은 구멍(<8000px)만 메운다
 5) 420px 높이로 줄여 96색 팔레트 PNG(약 45KB)로 저장

실측값(이미지 좌표계, 1402x1122 기준)
 남자: 카드 테두리 중심선 왼쪽 x=427, 위 y=114, 아래 y=1016 · 카드 모서리 반지름 69
 여자: 카드 테두리 중심선 오른쪽 x=932, 위 y=72, 아래 y=1050 · 카드 모서리 반지름 50
 → CSS에서는 이 비율 그대로 쓴다: 남자 417/902·24/902, 여자 468/978·28/978
   (index.html 의 .role-pick-admin/.role-pick-worker .role-char 참고)
"""
from collections import deque
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

DL = "/workspace/downloads"
OUT = "brand"


def fill_small_holes(mask, max_area=8000):
    h, w = mask.shape
    free = ~mask
    seen = np.zeros((h, w), np.int32)
    cid, fills = 0, []
    for y0 in range(h):
        row = free[y0]
        for x0 in range(w):
            if row[x0] and seen[y0, x0] == 0:
                cid += 1
                dq = deque([(y0, x0)])
                seen[y0, x0] = cid
                pix, touch = [], False
                while dq:
                    y, x = dq.popleft()
                    pix.append((y, x))
                    if y == 0 or x == 0 or y == h - 1 or x == w - 1:
                        touch = True
                    for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                        if 0 <= ny < h and 0 <= nx < w and free[ny, nx] and seen[ny, nx] == 0:
                            seen[ny, nx] = cid
                            dq.append((ny, nx))
                if not touch and len(pix) <= max_area:
                    fills.append(pix)
    out = mask.copy()
    for pix in fills:
        ys = np.array([p[0] for p in pix])
        xs = np.array([p[1] for p in pix])
        out[ys, xs] = True
    return out


def build(src, out, card_rect, radius, crop):
    im = Image.open(src).convert("RGB")
    a = np.array(im).astype(int)
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    ink = np.minimum(np.minimum(R, G), B) < 246
    skin = (R > 235) & (G > 198) & (G < 238) & (B > 175) & (B < 222)

    x0, y0, x1, y1 = card_rect
    W, H = im.size
    path = Image.new("L", (W, H), 0)
    ImageDraw.Draw(path).rounded_rectangle([x0, y0, x1, y1], radius=radius, outline=255, width=3)
    band = np.array(Image.fromarray(np.array(path)).filter(ImageFilter.MaxFilter(13))) > 0
    near = np.array(Image.fromarray((skin * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15))) > 0
    in_card = np.zeros_like(ink)
    in_card[y0 - 2:y1 + 3, x0 - 2:x1 + 3] = True

    keep = fill_small_holes(ink & (~band) & ((~in_card) | near))
    alpha = np.array(Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)))
    rgba = np.dstack([a.astype(np.uint8), alpha])
    cropped = Image.fromarray(rgba, "RGBA").crop(crop)

    w = round(cropped.width * 420 / cropped.height)
    small = cropped.resize((w, 420), Image.LANCZOS)
    q = small.quantize(colors=96, method=Image.FASTOCTREE, dither=Image.NONE).convert("RGBA")
    q.save(out, optimize=True)
    print(out, q.size)


build(f"{DL}/출근온-홈-사업자-남자.png", f"{OUT}/role_boss_420.png",
      (427, 114, 1382, 1016), 69, (10, 90, 500, 1044))
build(f"{DL}/출근온-홈-근무자-여자.png", f"{OUT}/role_worker_420.png",
      (52, 72, 932, 1050), 50, (845, 44, 1400, 1072))

#!/usr/bin/env python3
"""홈 역할 카드용 캐릭터 PNG (최종 원본 = 인트로 아트와 같은 얼굴)

원본: /workspace/downloads/출근온-홈-사업자-남자-final.png  1286x1223
      /workspace/downloads/출근온-홈-근무자-여자-final.png  1177x1336
  인물이 흰 카드(검은 테두리)의 왼쪽/오른쪽 모서리를 두 손으로 잡은 그림, 흰 배경.

1) 배경 지우기 = 이미지 테두리에서 이어진 흰색만 flood fill 로 지운다.
   → 카드 안쪽 흰 면 · 눈 흰자처럼 갇힌 흰색은 그대로 남는다.
2) 원본 카드의 검은 테두리는 지운다(앱이 CSS로 그리는 테두리가 그 자리를 대신한다).
   손가락이 테두리를 넘어오는 부분의 검은 선은 살색에 붙어 있으므로 남긴다.
3) 카드 안쪽 흰 면은 남기되, CSS 카드 모양(둥근 사각형) 밖으로 삐져나오는 흰색만 지운다.
   → 그때 같이 뚫린 눈 흰자 같은 작은 구멍은 다시 메운다.
4) 인물 + 카드 모서리 일부(약 110px)만 잘라 640px 높이 PNG로 저장.

실측(원본 좌표)
 남자 1286x1223 · 카드 바깥 테두리 x 360..1227, y 191..1120 (높이 929, 두께 10, 모서리 60)
 여자 1177x1336 · 카드 바깥 테두리 x  36.. 681, y 118..1225 (높이 1107, 두께 7, 모서리 48)
 → CSS 비율(index.html .role-char): 남자 360/929·191/929·높이 1223/929,
   여자 (1177-681)/1107·118/1107·높이 1336/1107, 카드 모서리 반지름은 카드 높이의 18/122
"""
from collections import deque
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

DL = "/workspace/downloads"
OUT = "brand"
NEAR_WHITE = 243
CARD_RADIUS_RATIO = 18 / 122.0


def flood_background(a):
    """이미지 테두리에서 이어진 흰색만 배경으로(True)."""
    h, w = a.shape[:2]
    bright = np.minimum(np.minimum(a[:, :, 0], a[:, :, 1]), a[:, :, 2]) >= NEAR_WHITE
    bg = np.zeros((h, w), bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if bright[y, x] and not bg[y, x]:
                bg[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if bright[y, x] and not bg[y, x]:
                bg[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < h and 0 <= nx < w and bright[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True
                dq.append((ny, nx))
    return bg


def fill_small_holes(mask, max_area=6000):
    h, w = mask.shape
    free = ~mask
    seen = np.zeros((h, w), np.int32)
    cid, fills = 0, []
    for y0 in range(h):
        for x0 in range(w):
            if free[y0, x0] and seen[y0, x0] == 0:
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


def dilate(mask, k):
    return np.array(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(k))) > 0


def build(src, out, card, crop, art_radius, height=640, colors=128):
    """card = (edge_x, top_y, card_h, far_x, side). side 'left'=카드가 오른쪽에 있음."""
    edge_x, top_y, card_h, far_x, side = card
    im = Image.open(src).convert("RGB")
    a = np.array(im).astype(int)
    W, H = im.size
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    bg = flood_background(a)
    near_white = np.minimum(np.minimum(R, G), B) >= NEAR_WHITE
    lum = a.mean(axis=2)
    skin = (R >= 235) & (G >= 175) & (G <= 250) & (B >= 120) & (B <= 228) & (R >= G) & (G > B)
    near_skin = dilate(skin, 13)

    scale = card_h / 122.0                # 1 css px = scale 원본 px
    pad = 4.5 * scale                     # CSS 테두리 2px + 2.5px 여유 (안쪽 흰 카드가 가린다)
    cy0 = top_y + pad
    cy1 = top_y + card_h - pad
    if side == "left":
        cx0 = edge_x + pad
        cx1 = edge_x + 1000 * scale
    else:
        cx1 = edge_x - pad
        cx0 = edge_x - 1000 * scale
    r = (CARD_RADIUS_RATIO * 122.0 + 2) * scale
    cardmask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(cardmask).rounded_rectangle([cx0, cy0, cx1, cy1], radius=r, fill=255)
    in_card = np.array(cardmask) > 0

    # 원본 카드 테두리(검은 선) — 손가락이 지나가는 곳(살색 옆)만 남긴다
    strokemask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(strokemask).rounded_rectangle(
        [min(edge_x, far_x), top_y, max(edge_x, far_x), top_y + card_h],
        radius=art_radius, outline=255, width=18)
    stroke = np.array(strokemask) > 0
    cut_stroke = stroke & (lum < 135) & ~near_skin

    keep = (~bg) & ~(near_white & ~in_card) & ~cut_stroke
    keep = fill_small_holes(keep)
    alpha = np.array(Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)))
    rgba = np.dstack([a.astype(np.uint8), alpha])
    c = Image.fromarray(rgba, "RGBA").crop(crop)
    w = round(c.width * height / c.height)
    small = c.resize((w, height), Image.LANCZOS)
    # 색만 팔레트로 줄이고 투명도는 원본 그대로 (팔레트가 투명 영역에 흰 테를 남기는 것 방지)
    q = small.convert("RGB").quantize(colors=colors, method=Image.FASTOCTREE, dither=Image.NONE).convert("RGB")
    rgb = np.array(q)
    al = np.array(small)[:, :, 3]
    rgb[al < 10] = 255      # 투명 픽셀은 흰색으로 — 축소될 때 검은 테가 끼는 것 방지
    q = Image.fromarray(np.dstack([rgb, al]), "RGBA")
    q.save(out, optimize=True)
    print(out, q.size, "crop", crop)


build(f"{DL}/출근온-홈-사업자-남자-final.png", f"{OUT}/role_boss_640.png",
      (360, 191, 929, 1227, "left"), (0, 0, 470, 1223), art_radius=60)
build(f"{DL}/출근온-홈-근무자-여자-final.png", f"{OUT}/role_worker_640.png",
      (681, 118, 1107, 36, "right"), (571, 0, 1177, 1336), art_radius=48)

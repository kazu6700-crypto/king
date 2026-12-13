"""v1.9.14 — 중세 몬스터 3종(날개 슬라임 · 선인장 · 버섯) 시안에서 몬스터만 오려 투명 PNG로.

원본: 대표님이 보낸 3장 (여전사 + 불꽃 검 + 오른쪽 몬스터, 순백 배경 JPEG)
출력: brand/battle/foe-medieval-{bat,cactus,mushroom}.png  (+ www/brand/battle 동기화는 별도)

방식
  1) 테두리에 이어진 흰 배경만 flood-fill 로 지운다 (몸 안쪽 흰색: 눈 흰자·버섯 몸통·점박이는 남는다)
  2) 남은 덩어리 중 '가장 큰 하나'만 몬스터로 보고 나머지(불꽃 파편·검끝 부스러기)는 버린다
  3) 가장자리 1px 고리는 반투명으로 깎고, 속 색으로 물들여 흰 테두리(헤일로)를 없앤다
  4) 기존 foe-medieval.png(450x460, 여백 2px)와 같은 결로 높이 452px 에 맞추고 폭은 그림 비율대로

사용: python3 _prep_foes_v1914.py [--debug]
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "brand/battle")
SRC = {
    "foe-medieval-bat": "/workspace/attachments/2026-12-14/1000043921-de834100aba34fdbb696555e6d189d46.jpg",
    "foe-medieval-cactus": "/workspace/attachments/2026-12-14/1000043922-239a6a569fb14b528e044d1485190c90.jpg",
    "foe-medieval-mushroom": "/workspace/attachments/2026-12-14/1000043920-a62bfe29750e4203a367af9580904e02.jpg",
}
CANVAS_H = 460
MARGIN = 4          # 위아래 여백 (기존 foe-medieval.png 는 460 중 452 가 내용)
DEBUG = "--debug" in sys.argv
DEBUG_DIR = "/workspace/downloads/chulgeunon-v1914/_debug"

MAGIC = (255, 0, 255)


def dilate(m, n=1):
    out = m.copy()
    for _ in range(n):
        p = out
        out = (p | np.roll(p, 1, 0) | np.roll(p, -1, 0)
               | np.roll(p, 1, 1) | np.roll(p, -1, 1))
    return out


def monster_component(mask, width):
    """오른쪽(W*0.55 보다 오른쪽)에 있는 덩어리 중 가장 큰 것만 몬스터로 남긴다.
    왼쪽의 여전사·불꽃 검, 그리고 몬스터 옆에 떠 있는 불꽃 파편은 버린다."""
    import cv2
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    best, best_area = 0, 0
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if x <= width * 0.55:
            continue
        if area > best_area:
            best, best_area = i, area
    if best == 0:
        raise SystemExit("monster not found")
    return (lab == best), int(mask.sum() - best_area)


def cut(path):
    im = Image.open(path).convert("RGB")
    W, H = im.size

    # 1) 테두리에 이어진 흰 배경만 지운다
    for seed in [(1, 1), (W - 2, 1), (1, H - 2), (W - 2, H - 2),
                 (W // 2, 1), (W // 2, H - 2), (1, H // 2), (W - 2, H // 2)]:
        if im.getpixel(seed) == MAGIC:
            continue
        ImageDraw.floodfill(im, seed, MAGIC, thresh=26)
    arr = np.asarray(im).astype(np.int16)
    bgmask = (np.abs(arr - np.array(MAGIC)).sum(axis=2) <= 12)
    fg_raw = ~bgmask

    # 2) 몬스터 덩어리 하나만 (불꽃 파편·검 부스러기 제거)
    fg, dropped = monster_component(fg_raw, W)

    rgb = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    alpha = np.where(fg, 255.0, 0.0)

    # 3) 가장자리 3px 띠 — 흰색과 섞인 값을 풀어(unmix) 반투명으로 깎고, 안쪽 색으로 물들인다.
    #    흰 배경과 섞인 가장자리를 그대로 두면 흰 테두리(헤일로)가 남는다.
    import cv2
    lum = rgb.mean(axis=2)
    core = erode(fg, 3)
    # 안쪽 색을 바깥으로 4px 퍼뜨려 "이 자리가 원래 므슴 색이었는지"를 잡는다
    inner_rgb = np.where(core[:, :, None], rgb, 0.0)
    known = core.copy()
    k3 = np.ones((3, 3), np.uint8)
    for _ in range(4):
        grew_rgb = cv2.dilate(inner_rgb.astype(np.uint8), k3).astype(np.float32)
        grew = cv2.dilate(known.astype(np.uint8), k3).astype(bool)
        newpix = grew & ~known
        inner_rgb[newpix] = grew_rgb[newpix]
        known = grew
    band = fg & ~core & known
    Lc = inner_rgb.mean(axis=2)
    # a = (255 - 밝기) / (255 - 속 밝기) — 흰색과 섞인 정도로 투명도를 되돌린다
    a_band = np.clip((255.0 - lum) / np.maximum(255.0 - Lc, 45.0), 0.0, 1.0)
    alpha = np.where(band, np.minimum(alpha, a_band * 255.0), alpha)
    filled = rgb.copy()
    filled[band] = inner_rgb[band][:, :3]

    out = np.dstack([np.clip(filled, 0, 255).astype(np.uint8),
                     alpha.astype(np.uint8)])

    ys, xs = np.where(alpha > 8)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    img = Image.fromarray(out[y0:y1, x0:x1], "RGBA")

    if DEBUG:
        os.makedirs(DEBUG_DIR, exist_ok=True)
        name = os.path.basename(path).split("-")[0]
        Image.fromarray((fg_raw * 120).astype(np.uint8)).save(os.path.join(DEBUG_DIR, name + "_fgraw.png"))
        Image.fromarray((fg * 255).astype(np.uint8)).save(os.path.join(DEBUG_DIR, name + "_fg.png"))
    return img, dropped


def erode(m, n=1):
    out = m.copy()
    for _ in range(n):
        p = out
        out = (p & np.roll(p, 1, 0) & np.roll(p, -1, 0)
               & np.roll(p, 1, 1) & np.roll(p, -1, 1))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for name, src in SRC.items():
        img, dropped = cut(src)
        w0, h0 = img.size
        # 높이 452 (460 - 위아래 4px) 에 맞추고 폭은 비율대로
        target_h = CANVAS_H - 2 * MARGIN
        scale = target_h / h0
        new_w = max(1, int(round(w0 * scale)))
        body = img.resize((new_w, target_h), Image.LANCZOS)
        canvas = Image.new("RGBA", (new_w + 2 * MARGIN, CANVAS_H), (0, 0, 0, 0))
        canvas.paste(body, (MARGIN, MARGIN), body)
        p = os.path.join(OUT, name + ".png")
        canvas.save(p, optimize=True)
        # 웹·APK 용량: 256색 팔레트(알파 유지)로 줄인다 — 그림이 평면 채색이라 손실이 보이지 않는다
        canvas.quantize(colors=256, method=Image.FASTOCTREE).save(p, optimize=True)
        rows.append((name, (w0, h0), canvas.size, os.path.getsize(p), dropped))
    print("%-24s %-12s %-12s %8s %s" % ("file", "crop", "canvas", "bytes", "dropped_px"))
    for name, crop, size, nbytes, dropped in rows:
        print("%-24s %-12s %-12s %8d %d" % (name, "%dx%d" % crop, "%dx%d" % size, nbytes, dropped))


if __name__ == "__main__":
    main()

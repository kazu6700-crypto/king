"""v1.9.16 — 미래 모드 메카 보스 3종을 투명 PNG 로.

원본: 대표님이 보낸 3장 (미래 슈트 소년 + 오른쪽 메카 보스 · 어두운 SF 배경/불꽃/연기/배지)
      → 어두운 배경에서는 흰색 flood-fill 이 안 통하므로, images CLI 로
        '보스만 순백 배경에 남긴' 1차 정리본(downloads/chulgeunon-v1916/src/mecha{1,2,3}-iso1.png)을
        먼저 만들고, 여기서는 그 순백 배경을 정확히 투명으로 딴다.

방식 (중세 몬스터 _prep_foes_v1914.py 와 같은 결)
  1) 테두리에 이어진 흰 배경만 flood-fill 로 지운다 (몸 안쪽 밝은 하이라이트는 남는다)
  2) 남은 덩어리 중 작은 티끌(100px 미만)은 버린다
  3) 가장자리 3px 띠는 흰색과 섞인 값으로 보고 반투명으로 깎고 속 색으로 물들여 헤일로를 없앤다
  4) 높이 452px(460 캔버스 − 위아래 4px) 로 맞추고 폭은 그림 비율대로 · 256색 팔레트

사용: python3 _prep_mecha_v1916.py [--debug]
"""
import os
import sys

import numpy as np
import cv2
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "brand/battle")
SRC = {
    "foe-future-mecha1": "/workspace/downloads/chulgeunon-v1916/src/mecha1-iso1.png",
    "foe-future-mecha2": "/workspace/downloads/chulgeunon-v1916/src/mecha2-iso1.png",
    "foe-future-mecha3": "/workspace/downloads/chulgeunon-v1916/src/mecha3-iso1.png",
}
CANVAS_H = 460
MARGIN = 4
MIN_AREA = 100
DEBUG = "--debug" in sys.argv
DEBUG_DIR = "/workspace/downloads/chulgeunon-v1916/_debug"

MAGIC = (255, 0, 255)


def erode(m, n=1):
    out = m.copy()
    for _ in range(n):
        p = out
        out = (p & np.roll(p, 1, 0) & np.roll(p, -1, 0)
               & np.roll(p, 1, 1) & np.roll(p, -1, 1))
    return out


def cut(path):
    im = Image.open(path).convert("RGB")
    W, H = im.size

    # 1) 테두리에 이어진 흰 배경만 지운다
    t = im.copy()
    for seed in [(1, 1), (W - 2, 1), (1, H - 2), (W - 2, H - 2),
                 (W // 2, 1), (W // 2, H - 2), (1, H // 2), (W - 2, H // 2)]:
        if t.getpixel(seed) == MAGIC:
            continue
        ImageDraw.floodfill(t, seed, MAGIC, thresh=30)
    arr = np.asarray(t).astype(np.int16)
    bgmask = (np.abs(arr - np.array(MAGIC)).sum(axis=2) <= 12)
    fg_raw = ~bgmask

    # 2) 작은 티끌 버리기 (보스 몸통·발톱·뿔 같은 덩어리만 남긴다)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(fg_raw.astype(np.uint8), 8)
    keep = np.zeros_like(fg_raw)
    dropped = 0
    for i in range(1, n):
        area = int(stats[i][4])
        if area >= MIN_AREA:
            keep |= (lab == i)
        else:
            dropped += area
    fg = keep

    rgb = np.asarray(im).astype(np.float32)
    alpha = np.where(fg, 255.0, 0.0)
    lum = rgb.mean(axis=2)

    # 3) 가장자리 띠 — 흰색과 섞인 만큼 되돌려 반투명, 속 색으로 물들인다
    core = erode(fg, 3)
    inner_rgb = np.where(core[:, :, None], rgb, 0.0)
    known = core.copy()
    k3 = np.ones((3, 3), np.uint8)
    for _ in range(4):
        grew_rgb = cv2.dilate(inner_rgb, k3).astype(np.float32)
        grew = cv2.dilate(known.astype(np.uint8), k3).astype(bool)
        newpix = grew & ~known
        inner_rgb[newpix] = grew_rgb[newpix]
        known = grew
    band = fg & ~core & known
    Lc = inner_rgb.mean(axis=2)
    a_band = np.clip((255.0 - lum) / np.maximum(255.0 - Lc, 45.0), 0.0, 1.0)
    alpha = np.where(band, np.minimum(alpha, a_band * 255.0), alpha)
    filled = rgb.copy()
    filled[band] = inner_rgb[band][:, :3]

    out = np.dstack([np.clip(filled, 0, 255).astype(np.uint8), alpha.astype(np.uint8)])
    ys, xs = np.where(alpha > 8)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    img = Image.fromarray(out[y0:y1, x0:x1], "RGBA")

    if DEBUG:
        os.makedirs(DEBUG_DIR, exist_ok=True)
        name = os.path.basename(path).split("-")[0]
        Image.fromarray((fg * 255).astype(np.uint8)).save(os.path.join(DEBUG_DIR, name + "_fg.png"))
    return img, dropped


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for name, src in SRC.items():
        img, dropped = cut(src)
        w0, h0 = img.size
        target_h = CANVAS_H - 2 * MARGIN
        scale = target_h / h0
        new_w = max(1, int(round(w0 * scale)))
        body = img.resize((new_w, target_h), Image.LANCZOS)
        canvas = Image.new("RGBA", (new_w + 2 * MARGIN, CANVAS_H), (0, 0, 0, 0))
        canvas.paste(body, (MARGIN, MARGIN), body)
        p = os.path.join(OUT, name + ".png")
        canvas.quantize(colors=256, method=Image.FASTOCTREE).save(p, optimize=True)
        rows.append((name, (w0, h0), canvas.size, os.path.getsize(p), dropped))
    print("%-24s %-12s %-12s %8s %s" % ("file", "crop", "canvas", "bytes", "dropped_px"))
    for name, crop, size, nbytes, dropped in rows:
        print("%-24s %-12s %-12s %8d %d" % (name, "%dx%d" % crop, "%dx%d" % size, nbytes, dropped))


if __name__ == "__main__":
    main()

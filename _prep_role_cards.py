#!/usr/bin/env python3
"""홈 역할 카드용 캐릭터 PNG (v2 — 몸이 사각으로 끊기지 않게)

원본: /workspace/downloads/출근온-홈-사업자-남자-final.png  1286x1223
      /workspace/downloads/출근온-홈-근무자-여자-final.png  1177x1336
  인물이 흰 카드(검은 테두리)의 왼쪽/오른쪽 모서리를 두 손으로 잡은 그림, 흰 배경.

이번 판(v2)에서 바뀐 것

1) 카드(흰 면 + 남색 테두리)를 이미지에서 **완전히 뺀다**. 카드는 CSS가 그린다.
   예전 이미지는 카드 흰 면을 들고 있어서 CSS 카드 모서리와 1~2px 어긋나
   흰 사각형·계단이 보였다(특히 여자 카드 오른쪽 아래).
   - 테두리에서 이어진 무채색 = 배경 → 투명
   - 갇힌 무채색 덩어리 중 큰 것(카드 흰 면, 팔과 몸 사이 빈 곳, 턱 밑 빈 곳) → 투명
   - 작은 흰색(눈 흰자)은 캐릭터라서 남긴다
   - 카드 사각형 안쪽은 카드가 가리는 자리 → 남기지 않는다(손가락만 예외)
   - 카드 선(거의 검정·푸른기)과 그 회색 번짐은 지운다(손가락이 지나가는 곳은 살색이라 남음)

2) 몸 아래쪽은 아래로 갈수록 부드럽게 사라진다(아래 15% 페이드).
   원본 아트가 무릎 위에서 잘려 있어 다리가 없다. 카드 아래·옆으로 몸을 이어 보이게
   하려면 다리를 새로 그린 아트가 필요한데, 이 화면은 카드 2장+버튼이 한 화면에 들어와야
   해서 캐릭터를 카드 높이의 1.7배로 키울 자리가 없다(320x568에서 버튼 아래 여유 4px).
   그래서 잘린 선이 보이지 않도록 부드럽게 끝낸다.

실측(원본 좌표)
 남자 1286x1223 · 카드 바깥 테두리 x 360..1227, y 191..1120 (높이 929, 두께 10, 모서리 60)
 여자 1177x1336 · 카드 바깥 테두리 x  36.. 681, y 118..1225 (높이 1107, 두께 7, 모서리 48)
 → CSS(.role-char)는 카드 테두리 바깥선에 이미지의 카드 테두리 선을 맞춘다(오프셋 0).
"""
from collections import deque
from PIL import Image, ImageDraw, ImageFilter
import cv2
import numpy as np

DL = "/workspace/downloads"
OUT = "brand"
LIGHT = 190         # 밝기 기준 (흰색·아주 옅은 회색)
CHROMA = 18         # 이만큼도 색이 없으면 무채색(카드·배경)
HOLE_MAX = 400      # 이보다 큰 무채색 덩어리만 지운다 (눈 흰자는 남김)
FADE_FRAC = 0.15    # 이미지 높이의 아래 15%를 페이드 아웃


def components(mask):
    h, w = mask.shape
    seen = np.zeros((h, w), np.int32)
    cid = 0
    for y0 in range(h):
        for x0 in range(w):
            if mask[y0, x0] and seen[y0, x0] == 0:
                cid += 1
                dq = deque([(y0, x0)])
                seen[y0, x0] = cid
                pix = []
                while dq:
                    y, x = dq.popleft()
                    pix.append((y, x))
                    for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and seen[ny, nx] == 0:
                            seen[ny, nx] = cid
                            dq.append((ny, nx))
                yield cid, pix


def build(src, out, card, crop, art_radius, height=640, colors=128, verbose=True):
    """card = (edge_x, top_y, card_h, far_x, side). side 'left'=카드가 오른쪽에 있음."""
    edge_x, top_y, card_h, far_x, side = card
    im = Image.open(src).convert("RGB")
    a = np.array(im).astype(int)
    W, H = im.size
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    lum = a.mean(axis=2)
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    plain = (lum >= LIGHT) & ((mx - mn) <= CHROMA)      # 흰색·옅은 회색(카드/배경)

    # 1) 테두리에서 이어진 무채색 = 배경
    bg = np.zeros((H, W), bool)
    dq = deque()
    for x in range(W):
        for y in (0, H - 1):
            if plain[y, x] and not bg[y, x]:
                bg[y, x] = True
                dq.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if plain[y, x] and not bg[y, x]:
                bg[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < H and 0 <= nx < W and plain[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True
                dq.append((ny, nx))

    # 2) 갇힌 무채색 덩어리 — 큰 것(카드 흰 면, 몸 사이 빈 곳)은 지운다
    inner = plain & ~bg
    drop_plain = np.zeros_like(inner)
    big = []
    for cid, pix in components(inner):
        if len(pix) > HOLE_MAX:
            ys = np.array([p[0] for p in pix])
            xs = np.array([p[1] for p in pix])
            drop_plain[ys, xs] = True
            big.append(len(pix))
    if verbose:
        print("  갇힌 무채색 덩어리", sorted(big, reverse=True)[:6])

    # 3) 카드 선과 그 주변
    skin = (R >= 235) & (G >= 175) & (G <= 250) & (B >= 120) & (B <= 228) & (R >= G) & (G > B)
    near_skin = np.array(Image.fromarray((skin * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(25))) > 0
    x0, x1 = sorted((edge_x, far_x))

    def ring(width):
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).rounded_rectangle(
            [x0, top_y, x1, top_y + card_h], radius=art_radius, outline=255, width=width)
        return np.array(m) > 0

    # 카드 선 색(거의 검정·푸른기) — 캐릭터 남색(더 밝고 채도 큼)과 구분
    stroke_color = (B >= G) & (G >= R) & (B <= 46) & (lum <= 58)
    stroke_band = ring(8) & stroke_color                  # 카드 선 바로 위(가장자리 이음)
    cut_stroke = ring(34) & stroke_color & ~near_skin     # 손가락이 지나가는 곳은 남긴다
    halo = ring(60) & plain & ~near_skin                  # 카드 선 주변의 옅은 잔상
    gray_edge = ring(10) & ((mx - mn) <= 30) & (lum <= 215)   # 선의 회색 번짐
    # 카드 모양(CSS 카드와 같은 모서리 반지름) 안쪽은 카드가 가리는 자리
    # → 이미지에 남기지 않는다(손가락만 예외). 원본 아트의 카드 모서리는 CSS보다 덜 둥글어서
    #    원본 반지름으로 자르면 카드 둥근 모서리 옆에 캐릭터가 계단처럼 남는다.
    inside_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(inside_mask).rounded_rectangle(
        [x0, top_y, x1, top_y + card_h], radius=art_radius, fill=255)
    inside_card = (np.array(inside_mask) > 0) & ~near_skin
    # CSS 카드(모서리 18px)는 원본 카드보다 모서리가 더 둥글어서, 그 차이만큼 생기는
    # 초승달 틈에는 캐릭터가 비어 있다 → 아래 5)에서 캐릭터 색으로 메운다.
    css_radius = 18.0 * card_h / 122.0
    css_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(css_mask).rounded_rectangle(
        [x0, top_y, x1, top_y + card_h], radius=css_radius, fill=255)
    css_card = np.array(css_mask) > 0

    keep = ~(bg | drop_plain | cut_stroke | stroke_band | halo | gray_edge | inside_card)

    # 5) 카드 모서리 초승달 틈 메우기
    #    CSS 카드(모서리 18px)가 원본 아트의 카드(모서리 art_radius)보다 더 둥글다.
    #    그 차이만큼 카드 모서리 옆에서 캐릭터가 비어 '계단'처럼 보인다
    #    → 캐릭터 안쪽(진한 색)의 가장 가까운 색을 가져와 그 틈을 메운다.
    #      경계의 회색 번짐은 색으로 쓰지 않는다.
    art_card = Image.new("L", (W, H), 0)
    ImageDraw.Draw(art_card).rounded_rectangle(
        [x0, top_y, x1, top_y + card_h], radius=art_radius, fill=255)
    art_card = np.array(art_card) > 0
    crescent = art_card & ~css_card
    alpha = keep.astype(np.float32) * 255.0
    rgb_out = a.astype(np.uint8).copy()
    if crescent.any():
        core = cv2.erode((keep & ~plain).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        if core.any():
            _, labels = cv2.distanceTransformWithLabels(
                (~core).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
            table = np.zeros((int(labels.max()) + 1, 3), np.uint8)
            table[labels[core]] = a[core].astype(np.uint8)
            fill = table[labels]
            zone = cv2.dilate(crescent.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
            css_inner = cv2.erode(css_card.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            zone = zone & ~css_inner
            seam = zone & (~keep | ((mx - mn) <= 45))
            rgb_out[seam] = fill[seam]
            alpha[seam & ~keep] = 255.0
    a = rgb_out

    c = Image.fromarray(np.dstack([a.astype(np.uint8), alpha.astype(np.uint8)]), "RGBA").crop(crop)
    cw, ch = c.size
    fade = np.ones((ch, 1), np.float32)
    n = max(8, int(ch * FADE_FRAC))
    fade[ch - n:, 0] = np.linspace(1.0, 0.0, n, dtype=np.float32) ** 0.9
    arr = np.array(c).astype(np.float32)
    arr[:, :, 3] *= fade
    # 아주 작은 알파 조각(카드 선 잔상)은 지운다
    solid = arr[:, :, 3] > 30
    for cid, pix in components(solid):
        if len(pix) <= 150:
            ys = np.array([p[0] for p in pix])
            xs = np.array([p[1] for p in pix])
            arr[ys, xs, 3] = 0
    c = Image.fromarray(arr.astype(np.uint8), "RGBA")

    w = round(c.width * height / c.height)
    small = c.resize((w, height), Image.LANCZOS)
    # 색만 팔레트로 줄이고 투명도는 원본 그대로
    q = small.convert("RGB").quantize(colors=colors, method=Image.FASTOCTREE, dither=Image.NONE).convert("RGB")
    rgb = np.array(q)
    al = np.array(small)[:, :, 3]
    rgb[al < 10] = 255      # 투명 픽셀은 흰색 — 축소될 때 검은 테가 끼는 것 방지
    q = Image.fromarray(np.dstack([rgb, al]), "RGBA")
    q.save(out, optimize=True)
    print(out, q.size, "crop", crop)


build(f"{DL}/출근온-홈-사업자-남자-final.png", f"{OUT}/role_boss_640.png",
      (360, 191, 929, 1227, "left"), (0, 0, 470, 1223), art_radius=60)
build(f"{DL}/출근온-홈-근무자-여자-final.png", f"{OUT}/role_worker_640.png",
      (681, 118, 1107, 36, "right"), (571, 0, 1177, 1336), art_radius=48)

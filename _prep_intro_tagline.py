#!/usr/bin/env python3
"""출근온 인트로 아트 — 태그라인 교체 ("출근과 퇴근을 빠르게" → "출퇴근을 빠르고 정확하게")

1) 원본 1024 JPG에서 태그라인 글자만 지운다(주변 흰 배경과 이어지게 보간).
2) 원본과 같은 폰트 계열(NanumSquareEB) + 같은 기울기(≈9.6°)로 새 문구를 렌더해 얹는다.
3) 기존 마스터 가공(가장자리 flood fill + 머리 안쪽 흰색 보정)을 그대로 적용해 파생본을 만든다.

사용: python3 build_tagline.py [ink_h] [dash_shift]
  ink_h      : 태그라인 잉크 높이(px). 원본 50.
  dash_shift : 좌우 민트 대시를 바깥으로 미는 픽셀.
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from collections import deque

SRC = "/workspace/attachments/2026-12-11/1000043639-d98c7a51b16e4bd3ad6bcec057bf9bfe.jpg"
FONT = "/workspace/work/king-intro-tagline/fonts/NanumSquareEB.ttf"
OUT = "/workspace/work/king-intro-tagline/out"
INK_H = float(sys.argv[1]) if len(sys.argv) > 1 else 45.0
DASH_SHIFT = int(sys.argv[2]) if len(sys.argv) > 2 else 10
TAG = f"h{int(round(INK_H))}_d{DASH_SHIFT}"

TEAL = (18, 72, 84)      # 원본 태그라인 청록 (median #0F4551 계열)
ORANGE = (238, 132, 36)  # 원본 '빠르게' 주황 (#EC8426 계열)
SHEAR = 0.17             # 원본 기울기 dx/dy (≈9.6°)
SPACE_RATIO = 0.30
STROKE = 3               # 300px 렌더 기준 획 두께 보정(원본 획 7px에 맞춤)
CENTER_X = 512
CENTER_Y = 867.5

PHRASE_TEAL = "출퇴근을"
PHRASE_ORANGE = "빠르고 정확하게"


# ---------------------------------------------------------------- 1. 지우기
def erase_tagline(im):
    a = np.array(im.convert("RGB")).astype(np.float32)
    h, w = a.shape[:2]
    y0, y1, x0, x1 = 836, 897, 272, 752          # 옛 태그라인 잉크(843~892) + JPEG 번짐 여유

    # 태그라인 아래쪽(글자 없는 흰 영역)에서 열별 배경색을 잰다 — 위쪽은 그림자 때문에 쓸 수 없다
    bg_col = np.median(a[898:930, :, :], axis=0)                # (w,3)

    out = a.copy()
    rng = np.random.default_rng(12)
    fill = bg_col[None, x0:x1, :] + rng.normal(0, 0.5, (y1 - y0, x1 - x0, 1)).astype(np.float32)
    out[y0:y1, x0:x1] = np.clip(fill, 0, 255)                   # 글자·번짐 흔 자국까지 통째로 비움

    # 글자 위쪽의 옅은 파란 그림자를 아래로 이어 준다(원래는 글자에 가려져 끝나던 부분)
    src_row = np.array(Image.fromarray(a[835:836, x0:x1].astype(np.uint8))
                       .filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    dev = src_row - bg_col[None, x0:x1, :]
    keep = (dev[..., 2] > dev[..., 0] + 1.0) & (dev[..., 0] < -3.0)   # 파란 기운이 있는 그림자만
    dev = np.where(keep[..., None], dev, 0.0)
    for y in range(y0, min(y1, y0 + 16)):
        f = float(np.exp(-(y - 835) / 13.0))
        out[y:y + 1, x0:x1] = np.clip(bg_col[None, x0:x1, :] + dev * f, 0, 255)

    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB"), (y1 - y0) * (x1 - x0)


# ------------------------------------------------------- 2. 새 문구 렌더
def render_phrase(ink_h, shear=SHEAR):
    """글자별 색을 넣어 렌더 → shear → 잉크 bbox 크롭 → 잉크 높이 ink_h로 스케일."""
    px = 300
    fnt = ImageFont.truetype(FONT, px)
    chars = [(c, TEAL) for c in PHRASE_TEAL] + [(" ", TEAL)] + [(c, ORANGE) for c in PHRASE_ORANGE]
    W, H = px * len(chars) + 600, px * 2
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = 100.0
    for ch, color in chars:
        if ch == " ":
            x += SPACE_RATIO * px
            continue
        d.text((x, 90), ch, font=fnt, fill=color + (255,),
               stroke_width=STROKE, stroke_fill=color + (255,))
        x += d.textlength(ch, font=fnt)
    sheared = layer.transform((W, H), Image.AFFINE, (1, shear, -shear * 90, 0, 1, 0), resample=Image.BICUBIC)
    arr = np.array(sheared)[..., 3]
    ys, xs = np.where(arr > 8)
    crop = sheared.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    sc = ink_h / crop.height
    return crop.resize((max(1, round(crop.width * sc)), round(ink_h)), Image.LANCZOS)


# --------------------------------------------------------------- 3. 합성
def compose(im, tint=0.0015):
    base, n = erase_tagline(im)
    layer = render_phrase(INK_H)
    lw, lh = layer.size

    # 민트 대시는 원본 픽셀을 그대로 복사해 좌우로 밀어 둔다(색·그라데이션·AA 유지)
    if DASH_SHIFT:
        orig = np.array(im.convert("RGB")).astype(np.float32)
        arr = np.array(base).astype(np.float32)
        ytop, ybot = 856, 880
        for x0, x1, delta in [(188, 274, -DASH_SHIFT), (750, 836, +DASH_SHIFT)]:
            arr[ytop:ybot, x0:x1] = 253.9
            patch = orig[ytop:ybot, x0:x1].copy()
            arr[ytop:ybot, x0 + delta:x1 + delta] = patch
        base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    x0 = round(CENTER_X - lw / 2)
    y0 = round(CENTER_Y - lh / 2)
    layer = layer.filter(ImageFilter.GaussianBlur(0.35))
    base.paste(layer, (x0, y0), layer)
    return base, (x0, y0, lw, lh), n


# ------------------------------------------- 4. 기존과 같은 알파 가공 + 파생본
def make_master(out_rgb):
    im = out_rgb.convert("RGB")
    w, h = im.size
    a = np.array(im).astype(np.int16)
    minc = a.min(axis=-1)
    maxc = a.max(axis=-1)
    near_white = (minc >= 244) & ((maxc - minc) <= 16)

    H, W = near_white.shape
    seed = np.zeros_like(near_white)
    seed[0, :] = near_white[0, :]
    seed[-1, :] = near_white[-1, :]
    seed[:, 0] = near_white[:, 0]
    seed[:, -1] = near_white[:, -1]
    visited = seed.copy()
    q = deque(zip(*np.nonzero(seed)))
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and near_white[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    bg = visited

    head = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(head)
    d.ellipse([385, 205, 655, 470], fill=255)
    headm = np.array(head) > 127
    restore = bg & headm
    bg = bg & ~restore

    alpha = np.where(bg, 0, 255).astype(np.uint8)
    ai = Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.55))
    al = np.array(ai).astype(np.float32) / 255.0
    rgb = np.array(im).astype(np.float32)
    solid = rgb.copy()
    for _ in range(4):
        blur = np.array(Image.fromarray(np.clip(solid, 0, 255).astype(np.uint8))
                        .filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
        solid = np.where(al[..., None] < 0.75, blur, solid)
    rgba = np.dstack([solid, al * 255.0])
    out = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    return out


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    src = Image.open(SRC).convert("RGB")
    base, box, n = compose(src)
    print("erased text px:", n, "phrase box:", box)
    base.save(f"{OUT}/base_{TAG}.png")
    master = make_master(base)
    master.save(f"{OUT}/intro_art_master_1024_{TAG}.png")
    am = np.array(master)[..., 3]
    ys, xs = np.where(am > 8)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max()
    side = max(x1 - x0, y1 - y0)
    pad = int(side * 0.035)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    hs = side // 2 + pad
    boxc = (max(cx - hs, 0), max(cy - hs, 0), min(cx + hs, master.width), min(cy + hs, master.height))
    trim = master.crop(boxc)
    print("trim box", boxc)
    trim.save(f"{OUT}/intro_art_trim_1024_{TAG}.png")
    # 카드용(384) — index.html이 실제로 표시하는 파일
    card = trim.resize((384, 384), Image.LANCZOS)
    card.save(f"{OUT}/intro_art_card_384_{TAG}.png")
    # 360px 카드(196px) 미리보기
    prev = Image.new("RGB", (240, 240), "#ffffff")
    r = master.resize((196, 196), Image.LANCZOS)
    prev.paste(r, (22, 22), r)
    prev.resize((480, 480), Image.NEAREST).save(f"{OUT}/preview_card196_{TAG}.png")
    master.resize((512, 512), Image.LANCZOS).save(f"{OUT}/intro_art_512_{TAG}.png")
    master.resize((192, 192), Image.LANCZOS).save(f"{OUT}/intro_art_192_{TAG}.png")
    # 저장소에 그대로 넣을 표준 이름본
    fin = os.path.join(OUT, "final")
    os.makedirs(fin, exist_ok=True)
    master.save(f"{fin}/intro_art_master_1024.png")
    master.resize((512, 512), Image.LANCZOS).save(f"{fin}/intro_art_512.png")
    master.resize((192, 192), Image.LANCZOS).save(f"{fin}/intro_art_192.png")
    trim.save(f"{fin}/intro_art_trim_1024.png")
    card.save(f"{fin}/intro_art_card_384.png")
    print("done", TAG)

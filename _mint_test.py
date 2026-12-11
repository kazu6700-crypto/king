#!/usr/bin/env python3
"""민트 스웨터 톤 × 가슴 마크(공식 2색) 후보를 360px 실표시 크기로 비교 (v2: 확대 크롭 수정)"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PLAIN = "_gen/twoshot_teal_v2_qr.png"
MARK = "brand/logo_mark_512.png"
PLACE = [(332, 742, 74, -4.0), (618, 716, 74, 3.0)]
ORANGE_DEEP = (224, 124, 60)


def build_mark(size, color=None, white_edge=0.0):
    m = np.array(Image.open(MARK).convert("RGBA")).astype(np.float32)
    rgb, al = m[..., :3], m[..., 3]
    if color is not None:
        rgb = np.ones_like(rgb) * np.array(color, np.float32)
    im = Image.fromarray(np.clip(np.dstack([rgb, al]), 0, 255).astype(np.uint8), "RGBA")
    ys, xs = np.where(np.array(im)[..., 3] > 8)
    im = im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    pad = 8
    canvas = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    canvas.alpha_composite(im, (pad, pad))
    if white_edge:
        am = np.array(canvas)[..., 3]
        r = max(1, int(round(white_edge)))
        grown = np.array(Image.fromarray(am, "L").filter(ImageFilter.MaxFilter(r * 2 + 1)))
        ring = np.clip(grown.astype(np.int16) - am.astype(np.int16), 0, 255).astype(np.uint8)
        under = Image.fromarray(np.dstack([np.full_like(ring, 255)] * 3 + [ring]), "RGBA")
        out = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        out.alpha_composite(under)
        out.alpha_composite(canvas)
        canvas = out
    sc = size / max(im.width, im.height)
    return canvas.resize((max(1, round(canvas.width * sc)), max(1, round(canvas.height * sc))), Image.LANCZOS)


def recolor(base_c, shadow, mark_size, mark_color, white_edge=0.0):
    im = Image.open(PLAIN).convert("RGB")
    a = np.array(im).astype(np.float32)
    hsv = np.array(im.convert("HSV")).astype(np.int16)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    sel = (H > 100) & (H < 150) & (S > 24) & (V > 88)
    lum = a @ np.array([0.299, 0.587, 0.114])
    lo, hi = np.percentile(lum[sel], [3, 97])
    t = np.clip((lum - lo) / max(hi - lo, 1e-6), 0, 1)[..., None]
    sh = np.array(shadow, np.float32)
    ba = np.array(base_c, np.float32)
    col = sh + (ba - sh) * (t ** 0.85)
    out = a.copy()
    out[sel] = col[sel]
    im2 = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    mk = build_mark(mark_size, mark_color, white_edge)
    for cx, cy, _, ang in PLACE:
        mm = mk.rotate(ang, resample=Image.BICUBIC, expand=False)
        im2.alpha_composite(mm, (int(cx - mm.width / 2), int(cy - mm.height / 2)))
    return im2


TONES = [
    ("A", (206, 237, 230), (126, 189, 177)),
    ("B", (188, 229, 219), (114, 180, 167)),
    ("C", (170, 221, 208), (100, 170, 157)),
]
MARKS = [
    ("m74", 74, None, 0.0),
    ("m86", 86, None, 0.0),
    ("m86d", 86, ORANGE_DEEP, 0.0),
    ("m86w", 86, None, 0.9),
]

DISP_H = 241.8


def timeline(im):
    hero = im.crop((0, 0, 928, 990))
    w = round(DISP_H * hero.width / hero.height)
    small = hero.resize((w, round(DISP_H)), Image.LANCZOS)
    on = Image.new("RGB", (w, round(DISP_H)), (255, 255, 255))
    on.paste(small, (0, 0), small)
    return hero, on


rows = []
for tname, base_c, shadow in TONES:
    for mname, msize, mcol, edge in MARKS:
        im = recolor(base_c, shadow, msize, mcol, edge)
        hero, on = timeline(im)
        sc = on.width / hero.width
        for (cx, cy) in [(332, 742), (618, 716)]:
            box = (int((cx - 58) * sc), int((cy - 42) * sc), int((cx + 58) * sc), int((cy + 42) * sc))
            # 고해상 크롭(원본 해상도에서) → 화면 픽셀 6배로 확대
            hb = (int(cx - 58), int(cy - 42), int(cx + 58), int(cy + 42))
            hc = hero.crop(hb).convert("RGB")
            white = Image.new("RGB", hc.size, (255, 255, 255))
            white.paste(hc, (0, 0), hero.crop(hb))
            rows.append((tname, mname, on, white))

cell_w = rows[0][2].width
z_w = 104 * 2
sheet = Image.new("RGB", (cell_w * 4, (rows[0][2].height + 10) * len(TONES) + 4), (250, 250, 250))
d = ImageDraw.Draw(sheet)
y = 0
for i in range(len(TONES)):
    for j in range(len(MARKS)):
        tname, mname, on, white = rows[i * 4 + j]
        sheet.paste(on, (j * cell_w, y))
        d.text((j * cell_w + 4, y + 2), f"{tname} {mname}", fill=(190, 0, 0))
    y += rows[0][2].height + 10
sheet.save("_mint_sheet.png")

# 확대 크롭 별도 시트(가슴 2곳, 화면픽셀 기준 6배)
zsheet = Image.new("RGB", (z_w * 4, (z_w // 2 + 24) * len(TONES)), (255, 255, 255))
d2 = ImageDraw.Draw(zsheet)
yy = 0
for i in range(len(TONES)):
    for j in range(len(MARKS)):
        tname, mname, on, white = rows[i * 4 + j]
        z = white.resize((z_w, z_w // 2), Image.LANCZOS)
        zsheet.paste(z, (j * z_w, yy + 16))
        d2.text((j * z_w + 4, yy + 2), f"{tname} {mname}", fill=(190, 0, 0))
    yy += z_w // 2 + 24
zsheet.save("_mint_zoom.png")
print("ok", sheet.size, zsheet.size, "cell", cell_w)

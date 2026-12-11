#!/usr/bin/env python3
"""가슴 공식 로고 마크(단색 흰색, 링만) 합성 — AI 재생성 아님, 실제 로고 파일 사용"""
import numpy as np
from PIL import Image

SRC = "_gen/twoshot_teal_v2_qr.png"
MARK = "brand/logo_mark_512.png"
OUT = "_gen/twoshot_teal_v3_mark.png"

mark = Image.open(MARK).convert("RGBA")
m = np.array(mark).astype(np.float32)
rgb, al = m[..., :3], m[..., 3]
# 청록 링만: 어두운 픽셀(살구색 획 제외)
lum = rgb @ np.array([0.299, 0.587, 0.114])
ring = (al > 60) & (lum < 110)
print("ring px", int(ring.sum()), "of", ring.size)

# 알파를 부드럽게 유지
alpha = np.where(ring, 255, 0).astype(np.uint8)
ys, xs = np.where(alpha > 8)
pad = 6
base = Image.fromarray(np.dstack([np.full_like(alpha, 255)] * 3 + [alpha]), "RGBA")
base = base.crop((xs.min() - pad, ys.min() - pad, xs.max() + pad, ys.max() + pad))
print("mark crop", base.size)

im = Image.open(SRC).convert("RGBA")

# (cx, cy, size, angle)
PLACE = [(332, 742, 74, -4.0), (618, 716, 74, 3.0)]
for cx, cy, size, ang in PLACE:
    mm = base.resize((size, size), Image.LANCZOS).rotate(ang, resample=Image.BICUBIC, expand=False)
    im.alpha_composite(mm, (int(cx - size / 2), int(cy - size / 2)))

im.save(OUT)
print("saved", OUT)

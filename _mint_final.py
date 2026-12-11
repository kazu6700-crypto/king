#!/usr/bin/env python3
"""출근온 인트로 — 민트 스웨터 + 공식 2색 마크(청록 링 + 주황 획) 최종 합성

원본: _gen/twoshot_teal_v2_qr.png (마크 없는 청록 스웨터, 928x1694)
- 스웨터 청록 영역만 민트(base 170,221,208 / shadow 100,170,157)로 치환
- 가슴에는 brand/logo_mark_512.png 의 '전체' 마크(청록 링 #284E52 + 주황 획 #EB9564)를
  86px(표시 360px 화면에서 약 21px)로 합성
"""
import numpy as np
from PIL import Image

PLAIN = "_gen/twoshot_teal_v4_fringe.png"
MARK = "brand/logo_mark_512.png"
OUT = "_gen/twoshot_mint_mark.png"
PLACE = [(332, 742, 86, -4.0), (618, 716, 86, 3.0)]
BASE = (170, 221, 208)     # #AADDD0 민트 (스웨터 밝은 면)
SHADOW = (100, 170, 157)   # #64AA9D 민트 (그늘)

im = Image.open(PLAIN).convert("RGB")
a = np.array(im).astype(np.float32)
hsv = np.array(im.convert("HSV")).astype(np.int16)
H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
R_, G_, B_ = a[..., 0], a[..., 1], a[..., 2]
# 청록 스웨터만: 남색 머리(B가 G보다 훨씬 큼)·피부·윤곽선 제외
sel = (G_ >= 78) & (R_ < G_ - 30) & (np.abs(G_ - B_) <= 16) & (B_ >= 70)
print("sweater px", int(sel.sum()), "%.3f" % sel.mean())

lum = a @ np.array([0.299, 0.587, 0.114])
lo, hi = np.percentile(lum[sel], [3, 97])
t = np.clip((lum - lo) / max(hi - lo, 1e-6), 0, 1)[..., None]
col = np.array(SHADOW, np.float32) + (np.array(BASE, np.float32) - np.array(SHADOW, np.float32)) * (t ** 0.85)
out = a.copy()
out[sel] = col[sel]
im2 = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
print("sweater median now", np.median(np.array(im2.convert("RGB"))[sel], axis=0))

mk = Image.open(MARK).convert("RGBA")
ys, xs = np.where(np.array(mk)[..., 3] > 8)
mk = mk.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
for cx, cy, size, ang in PLACE:
    mm = mk.resize((size, size), Image.LANCZOS).rotate(ang, resample=Image.BICUBIC, expand=False)
    im2.alpha_composite(mm, (int(cx - mm.width / 2), int(cy - mm.height / 2)))
im2.save(OUT)
print("saved", OUT, im2.size)

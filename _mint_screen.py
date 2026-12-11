#!/usr/bin/env python3
"""민트 3톤 × m86 마크: 360px 인트로 실배치 목업 비교"""
import numpy as np
from PIL import Image, ImageDraw
import _mint_test as MT   # 재사용

TONES = MT.TONES
W, H = 360, 780
logo = Image.open("brand/intro_art_card_384.png").convert("RGBA")
pair_src = {}

out = Image.new("RGB", (W * 3 + 20, H), (230, 232, 235))
d = ImageDraw.Draw(out)
for i, (tname, base_c, shadow) in enumerate(TONES):
    im = MT.recolor(base_c, shadow, 86, None, 0.0)
    hero = im.crop((0, 0, 928, 990))
    ph = 241.8
    pw = round(ph * hero.width / hero.height)
    small = hero.resize((pw, round(ph)), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    lh = 196
    lg = logo.resize((lh, lh), Image.LANCZOS)
    canvas.paste(lg, ((W - lh) // 2, 60), lg)
    canvas.paste(small, ((W - pw) // 2, 268), small)
    x0 = i * (W + 10)
    d.text((x0 + 8, 8), f"{tname}  base {base_c}", fill=(150, 0, 0))
    out.paste(canvas, (x0, 0))
out.save("_mint_on_screen.png")
print("ok", out.size)

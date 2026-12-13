"""v1.9.15 — 중세 모드 '쉬는 중' 일러스트 2장(남/여)을 배너용으로 다듬어 넣는다.

대표님이 보낸 1280x714 JPEG 2장(해질녘 폐허에 앉아 쉬는 기사)을
brand/battle/rest-medieval-{m,f}.jpg 로 넣는다.
  · 배너는 가로로 넓고 낮은 칸(360px 폰에서 약 336x162)이라, 원본 비율(1.79)을 그대로 쓰면
    위아래가 조금 잘린다. 얼굴·방패가 잘리지 않도록 살짝 다듬고(object-position 은 CSS 담당),
    파일은 1280 폭 그대로 두되 progressive JPEG 로 가볍게 만든다.
"""
from PIL import Image
import os

SRC = {
    "m": "/workspace/attachments/2026-12-14/1000043930-2855c96297c44874bc008113e7c7cad5.jpg",
    "f": "/workspace/attachments/2026-12-14/1000043929-3ef633a88e3746188306dc999c458d1f.jpg",
}
OUT = "brand/battle"

for g, p in SRC.items():
    im = Image.open(p).convert("RGB")
    w, h = im.size
    if w > 1280:
        im = im.resize((1280, round(h * 1280 / w)), Image.LANCZOS)
    dst = os.path.join(OUT, "rest-medieval-%s.jpg" % g)
    im.save(dst, "JPEG", quality=86, optimize=True, progressive=True, subsampling=1)
    print(dst, im.size, os.path.getsize(dst), "bytes")

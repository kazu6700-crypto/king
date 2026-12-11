#!/usr/bin/env python3
"""폰 화면에 선명한 QR을 원근 합성 (앱 화면 목업: 상태바 + QR 카드 + 아래 여백)"""
import numpy as np, cv2, random, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else "_gen/twoshot_teal_v1.png"
OUT = sys.argv[2] if len(sys.argv) > 2 else "_gen/twoshot_teal_v2_qr.png"

im = cv2.imread(SRC)
H, W = im.shape[:2]
print("src", W, H)

b, g, r = cv2.split(im)
white = ((b > 225) & (g > 225) & (r > 225)).astype(np.uint8)
white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
n, lab, stats, cent = cv2.connectedComponentsWithStats(white, 8)
cands = []
for i in range(1, n):
    x, y, w, h, area = stats[i]
    if area < 3000:
        continue
    if x <= 1 or y <= 1 or x + w >= W - 1 or y + h >= H - 1:
        continue
    if not (1.4 < h / w < 2.8):
        continue
    if area / (w * h) < 0.72:
        continue
    cands.append((area, i, x, y, w, h))
cands.sort(reverse=True)
print("screen candidates", [(a, x, y, w, h) for a, i, x, y, w, h in cands[:4]])
screens = cands[:2]


def order_quad(pts):
    pts = np.array(pts, dtype=np.float32).reshape(-1, 2)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], np.float32)


def qr_matrix(n=21, seed=7):
    rng = random.Random(seed)
    m = np.zeros((n, n), np.uint8)

    def finder(r0, c0):
        for dr in range(7):
            for dc in range(7):
                edge = dr in (0, 6) or dc in (0, 6)
                core = 2 <= dr <= 4 and 2 <= dc <= 4
                m[r0 + dr, c0 + dc] = 1 if (edge or core) else 0
        for k in range(-1, 8):
            for rr, cc in ((r0 + k, c0 - 1), (r0 + k, c0 + 7), (r0 - 1, c0 + k), (r0 + 7, c0 + k)):
                if 0 <= rr < n and 0 <= cc < n:
                    m[rr, cc] = 0

    finder(0, 0); finder(0, n - 7); finder(n - 7, 0)
    for k in range(8, n - 8):
        m[6, k] = 1 if k % 2 == 0 else 0
        m[k, 6] = 1 if k % 2 == 0 else 0
    ar0 = ac0 = n - 9
    for dr in range(5):
        for dc in range(5):
            m[ar0 + dr, ac0 + dc] = 1 if (dr in (0, 4) or dc in (0, 4) or (dr == 2 and dc == 2)) else 0
    for rr in range(n):
        for cc in range(n):
            if m[rr, cc] or (rr < 9 and cc < 9) or (rr < 9 and cc > n - 10) or (rr > n - 10 and cc < 9):
                continue
            if 5 <= rr <= 7 or 5 <= cc <= 7:
                continue
            if ar0 - 1 <= rr <= ar0 + 5 and ac0 - 1 <= cc <= ac0 + 5:
                continue
            m[rr, cc] = 1 if rng.random() < 0.42 else 0
    return m


DARK = (69, 59, 18)  # BGR of #123B45
GREY = (150, 145, 120)


def build_screen(cw, ch, seed):
    """cw x ch (4배 해상도) 앱 화면 목업: 흰 바탕 + 얇은 상태바 + QR 카드 + 아래 여백"""
    img = np.full((ch, cw, 3), 255, np.uint8)
    bar_h = max(int(ch * 0.052), 12)
    top = int(bar_h * 0.40)
    x = int(cw * 0.075)
    for k, hh in enumerate((0.30, 0.46, 0.62)):
        bw = max(int(cw * 0.016), 3)
        bh = int(bar_h * hh)
        xx = x + k * int(cw * 0.026)
        cv2.rectangle(img, (xx, top + int(bar_h * 0.55) - bh), (xx + bw, top + int(bar_h * 0.55)), DARK, -1)
    bw_, bh_ = int(cw * 0.085), int(bar_h * 0.30)
    bx = int(cw * 0.925) - bw_
    by = top + int(bar_h * 0.12)
    cv2.rectangle(img, (bx, by), (bx + bw_, by + bh_), GREY, 2)
    cv2.rectangle(img, (bx + 4, by + 4), (bx + int(bw_ * 0.60), by + bh_ - 4), GREY, -1)

    card = (int(cw * 0.075), int(ch * 0.135), int(cw * 0.925), int(ch * 0.735))
    cv2.rectangle(img, (card[0] + 5, card[1] + 5), (card[2] - 5, card[3] - 5), (248, 250, 249), -1)
    cv2.rectangle(img, card[:2], card[2:], (226, 234, 231), 3, cv2.LINE_AA)

    m = qr_matrix(seed=seed)
    nn = m.shape[0]
    side = int(min(card[2] - card[0], card[3] - card[1]) * 0.86)
    x0 = card[0] + (card[2] - card[0] - side) // 2
    y0 = card[1] + (card[3] - card[1] - side) // 2
    mod = side / nn
    for rr in range(nn):
        for cc in range(nn):
            if not m[rr, cc]:
                continue
            px0, py0 = int(x0 + cc * mod), int(y0 + rr * mod)
            px1, py1 = int(x0 + (cc + 1) * mod), int(y0 + (rr + 1) * mod)
            cv2.rectangle(img, (px0, py0), (max(px1, px0 + 2), max(py1, py0 + 2)), DARK, -1)
    return img


SS = 4
for k, (area, idx, x, y, w, h) in enumerate(sorted(screens, key=lambda t: t[2])):
    mask = (lab == idx).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cnts, key=cv2.contourArea)
    hull = cv2.convexHull(c)
    peri = cv2.arcLength(hull, True)
    quad = None
    for eps in (0.02, 0.03, 0.05, 0.08):
        ap = cv2.approxPolyDP(hull, eps * peri, True)
        if len(ap) == 4:
            quad = ap.reshape(4, 2).astype(np.float32)
            break
    if quad is None:
        quad = cv2.boxPoints(cv2.minAreaRect(hull)).astype(np.float32)
    quad = order_quad(quad)
    ctr = quad.mean(axis=0)
    quad = ctr + (quad - ctr) * 0.968
    print("quad", k, quad.round(1).tolist())

    tw = int(max(np.linalg.norm(quad[0] - quad[1]), np.linalg.norm(quad[3] - quad[2])))
    th = int(max(np.linalg.norm(quad[0] - quad[3]), np.linalg.norm(quad[1] - quad[2])))
    content = build_screen(tw * SS, th * SS, seed=11 + k)

    pad = 4
    bx0 = max(int(np.floor(quad[:, 0].min())) - pad, 0)
    by0 = max(int(np.floor(quad[:, 1].min())) - pad, 0)
    bx1 = min(int(np.ceil(quad[:, 0].max())) + pad, W)
    by1 = min(int(np.ceil(quad[:, 1].max())) + pad, H)
    cw, chh = (bx1 - bx0) * SS, (by1 - by0) * SS

    src_pts = np.array([[0, 0], [content.shape[1] - 1, 0],
                        [content.shape[1] - 1, content.shape[0] - 1], [0, content.shape[0] - 1]], np.float32)
    dst_pts = (quad - np.array([bx0, by0], np.float32)) * SS
    Mmat = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped = cv2.warpPerspective(content, Mmat, (cw, chh), flags=cv2.INTER_LANCZOS4,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
    wmask = cv2.warpPerspective(np.full(content.shape[:2], 255, np.uint8), Mmat, (cw, chh),
                                flags=cv2.INTER_NEAREST)
    wmask = cv2.erode(wmask, np.ones((SS, SS), np.uint8))

    small = cv2.resize(warped, (cw // SS, chh // SS), interpolation=cv2.INTER_AREA)
    small_mask = cv2.resize(wmask, (cw // SS, chh // SS), interpolation=cv2.INTER_AREA) > 127

    roi = im[by0:by0 + small.shape[0], bx0:bx0 + small.shape[1]]
    roi[small_mask] = small[small_mask]

cv2.imwrite(OUT, im)
print("saved", OUT)

#!/usr/bin/env python3
"""코스터비트2(115MiB 단일 HTML) → coasterbeat/index.html + coasterbeat/assets/* 분리.

v1.9.24 때와 같은 방식. data URI 190개(중복 포함, 고유 115개)를 실제 파일로 꺼내고
HTML/JS 안의 같은 문자열을 상대경로(assets/<name>?v=<VER>)로 바꾼다.
?v=<VER> 는 GitHub Pages 10분 캐시 때문에 mr-1~20 내용이 바뀐 이번 버전에서
옛 mr 파일이 섞여 들지 않게 하는 캐시버스터다.
"""
import base64
import hashlib
import os
import re
import sys

SRC = "/workspace/downloads/coasterbeat2.html"
REPO = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(REPO, "coasterbeat")
ASSET_DIR = os.path.join(OUT_DIR, "assets")
VER = "1.9.25"

# ASSETS 맵에 없는(=인라인으로만 쓰인) 리소스의 이름 — 코드 문맥으로 확인한 역할
EXTRA_NAMES = {
    "a7676495": "hat.mp3",          # hats: the pulse (인트로·상시 하이햇)
    "8bef22aa": "hat-open.mp3",     # inten>=4 오프비트 오픈 하이햇
    "533e8a37": "shaker.mp3",       # shaker bounce
    "6eeba2c1": "tambourine.mp3",   # tambourine backbeat
    "6bc2438a": "riser.mp3",        # 섹션 하이라이트 라이저/스윕
    "a496df6c": "mr-15.mp3",        # 징글벨
    "eacb576a": "mr-16.mp3",        # 고요한 밤
    "bbde213b": "mr-17.mp3",        # 메리 크리스마스
    "34d22dbe": "mr-18.mp3",        # 덱 더 홀
    "57acf1ff": "mr-19.mp3",        # 기쁘다 구주 오셨네
    "1fb7815f": "mr-20.mp3",        # 캐롤 오브 더 벨
}

DATA_RE = re.compile(r"data:([a-zA-Z0-9.+/;\-]+);base64,([A-Za-z0-9+/=]*)")


def main():
    src = open(SRC, encoding="utf-8", errors="replace").read()
    a = src.find("var ASSETS = {")
    b = src.find("\n  };", a)
    if a < 0 or b < 0:
        sys.exit("ASSETS block not found")

    os.makedirs(ASSET_DIR, exist_ok=True)
    name_by_b64 = {}
    written = {}

    # 1) ASSETS 블록 안의 항목 이름을 먼저 확정한다 (같은 내용이 인라인에도 쓰이므로)
    for m in DATA_RE.finditer(src):
        if not (a <= m.start() < b):
            continue
        pre = src[max(a, m.start() - 240):m.start()]
        km = re.findall(r'"([^"]+)":\s*"$', pre)
        if not km:
            sys.exit("asset key not parsed near %d" % m.start())
        name_by_b64[m.group(2)] = km[0]

    stats = {}
    for m in DATA_RE.finditer(src):
        b64 = m.group(2)
        if b64 in name_by_b64:
            continue
        h = hashlib.sha256(base64.b64decode(b64)).hexdigest()[:8]
        nm = EXTRA_NAMES.get(h)
        if not nm:
            sys.exit("unnamed inline asset %s (%d bytes) at %d" % (h, len(b64) * 3 // 4, m.start()))
        name_by_b64[b64] = nm

    # 2) 파일로 쓰고, HTML 문자열은 상대경로로 바꾼다
    def repl(m):
        b64 = m.group(2)
        name = name_by_b64[b64]
        if name not in written:
            raw = base64.b64decode(b64)
            with open(os.path.join(ASSET_DIR, name), "wb") as f:
                f.write(raw)
            written[name] = len(raw)
        stats[name] = stats.get(name, 0) + 1
        return "assets/" + name + "?v=" + VER

    out = DATA_RE.sub(repl, src)
    # 동적 이름 폴백도 같은 캐시버스터를 붙인다
    out = out.replace(
        'function assetUrl(name) { return ASSETS[name] || ("assets/" + name); }',
        'function assetUrl(name) { return ASSETS[name] || ("assets/" + name + "?v=' + VER + '"); }',
    )
    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(out)

    total = sum(written.values())
    print("files written : %d" % len(written))
    print("total bytes   : %d (%.2f MB)" % (total, total / 1e6))
    print("html bytes    : %d (%.1f KB)" % (len(out.encode()), len(out.encode()) / 1024))
    print("largest file  : %s" % (max(written.items(), key=lambda kv: kv[1]),))
    left = len(re.findall(r"data:[a-zA-Z0-9.+/;\-]+;base64,", out))
    print("data URIs left in html: %d" % left)
    multi = {k: v for k, v in stats.items() if v > 1}
    print("names used more than once: %d" % len(multi))


if __name__ == "__main__":
    main()

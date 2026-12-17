"""v1.9.24 — 코스터비트 로딩 바이트 측정 (게임 열기 → 곡 선택 → 플레이 시작)

    python3 _probe_v1924_bytes.py
"""
import asyncio, mimetypes, os
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "http://local.test"
USER = {"name": "테스트근무자", "phone": "01055551234", "gender": "M", "role": "worker",
        "userKey": "01055551234", "job": "보세사", "birth6": "830918", "nationality": "KR"}

BYTES = {"n": 0}
FILES = []


def mime_for(path):
    mt, _ = mimetypes.guess_type(path)
    if not mt:
        mt = "application/javascript" if path.endswith((".js", ".mjs")) else "application/octet-stream"
    if mt.startswith("text/") or mt in ("application/javascript", "application/json"):
        mt += "; charset=utf-8"
    return mt


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")

        async def handler(route):
            url = route.request.url
            if "supabase" in url:
                return await route.fulfill(status=200, content_type="application/json", body="[]")
            if url.startswith(ORIGIN):
                path = url[len(ORIGIN):].split("?")[0]
                if path.startswith("/king"):
                    path = path[len("/king"):] or "/"
                if path in ("", "/"):
                    path = "/index.html"
                fp = os.path.join(ROOT, path.lstrip("/"))
                if os.path.isfile(fp):
                    b = open(fp, "rb").read()
                    if "coasterbeat" in path:
                        BYTES["n"] += len(b)
                        FILES.append((path, len(b)))
                    return await route.fulfill(status=200, content_type=mime_for(fp), body=b)
                return await route.fulfill(status=404, body="")
            return await route.fulfill(status=200, content_type="application/javascript", body="")
        await ctx.route("**/*", handler)

        pg = await ctx.new_page()
        await pg.goto(ORIGIN + "/king/")
        await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", USER)
        await pg.reload(); await pg.wait_for_timeout(1800)
        if await pg.is_visible(".role-pick-worker"):
            await pg.click(".role-pick-worker"); await pg.wait_for_timeout(900)
        base = 0
        await pg.click("#brinbeatBtn")
        await pg.wait_for_timeout(3500)
        print("게임 열기(인트로까지): %.2f MB / %d파일" % (BYTES["n"] / 1e6, len(FILES)), flush=True)
        fr = [f for f in pg.frames if "coasterbeat" in f.url][0]
        await fr.click("#introBtn", force=True)
        await pg.wait_for_timeout(2500)
        print("곡 선택까지     : 누적 %.2f MB" % (BYTES["n"] / 1e6), flush=True)
        await fr.click("#startBtn", force=True)
        for _ in range(120):
            if await fr.evaluate("()=>window.BrinbeatTest.state()") == "playing":
                break
            await pg.wait_for_timeout(250)
        print("플레이 시작까지 : 누적 %.2f MB" % (BYTES["n"] / 1e6), flush=True)
        big = sorted(FILES, key=lambda x: -x[1])[:8]
        for n, s in big:
            print("   %-46s %7.2f KB" % (n.split("/coasterbeat/")[-1], s / 1024))
        await br.close()

asyncio.run(main())

"""v1.9.24 — 라이브(GitHub Pages) 코스터비트 단독 확인: 로드·에셋 200·플레이·결과"""
import asyncio, os
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
URL = "https://kazu6700-crypto.github.io/king/coasterbeat/index.html"
OUT = "/workspace/downloads/chulgeunon-v1924"


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2)
        pg = await ctx.new_page()
        bad, errs = [], []
        pg.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until="load")
        await pg.wait_for_timeout(3500)
        info = await pg.evaluate("()=>({title:document.title, three:typeof window.THREE, intro:!document.getElementById('introScreen').hidden, host:window.BrinbeatTest.hosted()})")
        print("로드:", info, flush=True)
        await pg.screenshot(path=f"{OUT}/live-1-intro.png")
        await pg.click("#introBtn", force=True)
        await pg.wait_for_timeout(3000)
        await pg.screenshot(path=f"{OUT}/live-2-select.png")
        await pg.click("#startBtn", force=True)
        for _ in range(120):
            if await pg.evaluate("()=>window.BrinbeatTest.state()") == "playing":
                break
            await pg.wait_for_timeout(250)
        print("플레이:", await pg.evaluate("()=>window.BrinbeatTest.state()"), flush=True)
        await pg.wait_for_timeout(2500)
        await pg.screenshot(path=f"{OUT}/live-3-playing.png")
        ok = await pg.evaluate("()=>window.BrinbeatTest.finish(123456)")
        await pg.wait_for_timeout(1200)
        res = await pg.evaluate("()=>({score:document.getElementById('finalScore').textContent, over:!document.getElementById('overScreen').hidden})")
        print("결과:", ok, res, flush=True)
        await pg.screenshot(path=f"{OUT}/live-4-result.png")
        print("4xx/5xx:", bad[:5], "| JS오류:", errs[:3], flush=True)
        await br.close()

asyncio.run(main())

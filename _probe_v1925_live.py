"""v1.9.25 — 라이브(GitHub Pages) 출근온 → 코스터비트2 전체 실주행 확인.
출근온 홈 → [게임에서 캐릭 키우기] → iframe?v=1.9.25 → 인트로 → 곡 선택 → 플레이 → 결과(마일리지).
운영 Supabase 는 라우터로 막아 쓰지 않는다.
"""
import asyncio, os, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
URL = "https://kazu6700-crypto.github.io/king/"
OUT = "/workspace/downloads/chulgeunon-v1925"
USER = {"name": "테스트근무자", "phone": "01055551234", "gender": "M", "role": "worker",
        "userKey": "01055551234", "job": "보세사", "birth6": "830918", "nationality": "KR"}


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2)

        async def handler(route):
            u = route.request.url
            if "sojlcsdrmgqxykokocoj.supabase.co" in u:
                return await route.fulfill(status=200, content_type="application/json", body="[]")
            return await route.continue_()
        await ctx.route("**/*", handler)

        pg = await ctx.new_page()
        bad, errs, cons = [], [], []
        pg.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)

        await pg.goto(URL + "?t=live", wait_until="load")
        await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", USER)
        await pg.evaluate("()=>localStorage.setItem('king_logs','[]')")
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(2000)
        if await pg.is_visible(".role-pick-worker"):
            await pg.click(".role-pick-worker")
            await pg.wait_for_timeout(1100)
        build = await pg.evaluate("()=>window.APP_BUILD")
        print("호스트 BUILD:", build, flush=True)
        await pg.click("#brinbeatBtn")
        fr = None
        for _ in range(60):
            for f in pg.frames:
                if "coasterbeat" in f.url:
                    fr = f
            if fr:
                break
            await pg.wait_for_timeout(200)
        print("iframe:", fr.url if fr else None, flush=True)
        await pg.wait_for_timeout(3000)
        info = await fr.evaluate("()=>({title:document.title, three:typeof window.THREE, intro:!document.getElementById('introScreen').hidden, hosted:window.BrinbeatTest.hosted(), src:(document.getElementById('bgVideo')||{}).getAttribute('src')})")
        print("로드:", info, flush=True)
        await pg.screenshot(path=f"{OUT}/live-1-intro.png")
        await fr.click("#introBtn", force=True)
        await pg.wait_for_timeout(2500)
        await pg.screenshot(path=f"{OUT}/live-2-select.png")
        await fr.click("#startBtn", force=True)
        for _ in range(120):
            if await fr.evaluate("()=>window.BrinbeatTest.state()") == "playing":
                break
            await pg.wait_for_timeout(250)
        print("플레이:", await fr.evaluate("()=>window.BrinbeatTest.state()"), flush=True)
        await pg.wait_for_timeout(2500)
        await pg.screenshot(path=f"{OUT}/live-3-playing.png")
        ok = await fr.evaluate("()=>window.BrinbeatTest.finish(123456)")
        await pg.wait_for_timeout(1400)
        res = await fr.evaluate("""()=>({score:document.getElementById('finalScore').textContent,
            over:!document.getElementById('overScreen').hidden,
            reward:document.getElementById('hostRewardMain').textContent,
            sub:document.getElementById('hostRewardSub').textContent,
            change:!!document.querySelector('#overScreen .panel #changeBtn'),
            logoHidden:document.getElementById('logoBtn').hidden,
            changeBottom:Math.round(document.getElementById('changeBtn').getBoundingClientRect().bottom),
            panelBottom:Math.round(document.querySelector('#overScreen .panel').getBoundingClientRect().bottom)})""")
        host = await pg.evaluate("""()=>({sub:document.getElementById('brinbeatLeft').textContent,
            mile:Number((JSON.parse(localStorage.getItem('king_user')||'{}').mileage)||0),
            plays:Number((JSON.parse(localStorage.getItem('king_user')||'{}').brinbeatPlays)||0),
            label:document.getElementById('brinbeatBtnLabel').textContent})""")
        print("결과:", ok, res, flush=True)
        print("호스트:", host, flush=True)
        await pg.screenshot(path=f"{OUT}/live-4-result.png")
        print("4xx/5xx:", bad[:6], "| JS오류:", errs[:3], "| 콘솔오류:", cons[:3], flush=True)
        await br.close()

asyncio.run(main())

"""v1.9.5 라이브 스모크 — 실제 Pages 주소에서 마이페이지가 뜨는지 확인
   (Supabase REST 는 가로채서 실제 DB에는 쓰지 않는다)"""
import asyncio, json, os
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
OUT = "/workspace/downloads/chulgeunon-v195"
URL = "https://kazu6700-crypto.github.io/king/"


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3)

        async def supa(route):
            if route.request.method == "POST":
                return await route.fulfill(status=201, content_type="application/json", body="[]")
            if route.request.method in ("DELETE", "PATCH"):
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/rest/v1/**", supa)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL)
        await pg.wait_for_timeout(1500)
        await pg.evaluate("""()=>{ localStorage.setItem('king_user', JSON.stringify({name:'김근무',phone:'01022223333',role:'worker',gender:'M',nationality:'KR',birth6:'830918'}));
          sessionStorage.setItem('king_intro_seen','1');
          localStorage.setItem('kingBuildReloaded','1.9.5-20261213-1620'); }""")
        await pg.reload()
        await pg.wait_for_timeout(2500)
        out = {"build": await pg.evaluate("()=>window.APP_BUILD"),
               "btn": await pg.evaluate("()=>getComputedStyle(document.getElementById('mypageBtn')).display")}
        await pg.locator("#mypageBtn").click()
        await pg.wait_for_timeout(700)
        out["screen"] = await pg.evaluate("()=>getComputedStyle(document.getElementById('screenMypage')).display")
        out["tabs"] = await pg.evaluate("()=>[...document.querySelectorAll('#screenMypage .myp-tab')].map(b=>b.textContent)")
        out["home_below"] = await pg.evaluate("()=>getComputedStyle(document.getElementById('screenHome')).display")
        await pg.screenshot(path=OUT + "/13-live-mypage-360.png")
        out["errs"] = errs[:5]
        print(json.dumps(out, ensure_ascii=False, indent=1))
        await ctx.close()
        await br.close()

asyncio.run(main())

"""v1.9.25 결과 화면 배치 측정: 패널 안 요소별 위치·높이를 찍는다."""
import asyncio, json, mimetypes, os, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "http://local.test"
USER = {"name": "테스트근무자", "phone": "01055551234", "gender": "M", "role": "worker",
        "userKey": "01055551234", "job": "보세사", "birth6": "830918", "nationality": "KR"}


def mime_for(path):
    mt, _ = mimetypes.guess_type(path)
    if not mt:
        mt = "application/javascript" if path.endswith((".js", ".mjs")) else "application/octet-stream"
    if mt.startswith("text/") or mt in ("application/javascript", "application/json"):
        mt += "; charset=utf-8"
    return mt


async def install(ctx):
    async def handler(route):
        url = route.request.url
        if "sojlcsdrmgqxykokocoj.supabase.co" in url:
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if url.startswith(ORIGIN):
            path = url[len(ORIGIN):].split("?")[0].split("#")[0]
            if path == "/king" or path.startswith("/king/"):
                path = path[len("/king"):] or "/"
            if path in ("", "/"):
                path = "/index.html"
            fp = os.path.join(ROOT, path.lstrip("/"))
            if os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return await route.fulfill(status=200, content_type=mime_for(fp), body=f.read())
            return await route.fulfill(status=404, body="not found")
        return await route.fulfill(status=200, content_type="application/javascript", body="")
    await ctx.route("**/*", handler)


JS = """()=>{
  const q=(s)=>document.querySelector(s);
  const r=(e)=>{if(!e) return null; const b=e.getBoundingClientRect(); return {t:Math.round(b.top),b:Math.round(b.bottom),h:Math.round(b.height)};};
  const panel=q('#overScreen .panel');
  const kids=Array.from(panel.children).map(e=>({id:e.id||e.className||e.tagName, ...r(e)}));
  return {vh:innerHeight, vw:innerWidth, hud:r(q('#hud')), playArea:r(q('#playArea')), keyboard:r(q('#keyboard')),
          over:r(q('#overScreen')), panel:r(panel), scrollH:panel.scrollHeight, clientH:panel.clientHeight,
          logoBtn:q('#logoBtn').hidden?null:r(q('#logoBtn')), kids};
}"""


async def main():
    w = int(sys.argv[1]) if len(sys.argv) > 1 else 390
    h = int(sys.argv[2]) if len(sys.argv) > 2 else 792
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": w, "height": h}, locale="ko-KR", device_scale_factor=2)
        await install(ctx)
        pg = await ctx.new_page()
        await pg.goto(ORIGIN + "/king/coasterbeat/index.html")
        await pg.wait_for_timeout(1800)
        await pg.click("#introBtn", force=True); await pg.wait_for_timeout(900)
        await pg.click("#startBtn", force=True)
        for _ in range(120):
            if await pg.evaluate("()=>window.BrinbeatTest.state()") == "playing":
                break
            await pg.wait_for_timeout(250)
        await pg.evaluate("()=>window.BrinbeatTest.finish(150000)")
        await pg.wait_for_timeout(900)
        data = await pg.evaluate(JS)
        print(json.dumps(data, ensure_ascii=False, indent=1))
        await pg.screenshot(path=f"/workspace/downloads/chulgeunon-v1925/probe-{w}x{h}.png")
        await br.close()

asyncio.run(main())

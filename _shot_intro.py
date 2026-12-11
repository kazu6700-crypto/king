#!/usr/bin/env python3
"""인트로 화면 캡처(로컬) — 360x780 / 360x640, 콘솔 에러 수집"""
import asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8823
BASE = f"http://127.0.0.1:{PORT}/index.html"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/workspace/downloads/chulgeun-ons-intro-light"


class FakeDB:
    async def handle(self, route):
        req = route.request
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=200, content_type="application/json", body="[]")


async def main():
    os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME if os.path.exists(CHROME) else None,
                                        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            for w, h in ((360, 780), (360, 640)):
                ctx = await b.new_context(viewport={"width": w, "height": h}, locale="ko-KR", device_scale_factor=3)
                await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", FakeDB().handle)
                pg = await ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
                await pg.add_init_script("localStorage.setItem('king_lang','ko');")
                await pg.goto(BASE)
                await pg.wait_for_timeout(1600)
                st = await pg.evaluate("""() => {
                  const s = document.getElementById('screenIntro');
                  const q = (sel) => { const e = document.querySelector(sel); if (!e) return null;
                    const r = e.getBoundingClientRect(); return {t: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height)}; };
                  return {screenH: s.scrollHeight, clientH: s.clientHeight, docW: document.documentElement.scrollWidth,
                          art: q('.intro-logo-card'), pair: q('.intro-pair'), cta: q('.intro-cta'),
                          pairImg: (()=>{const e=document.querySelector('.intro-pair'); return e?[e.naturalWidth,e.naturalHeight]:null})()};
                }""")
                await pg.screenshot(path=f"{OUT}/intro-{w}x{h}.png")
                print(json.dumps({"vp": f"{w}x{h}", "state": st, "errors": errs}, ensure_ascii=False))
                await ctx.close()
            await b.close()
    finally:
        srv.terminate()


asyncio.run(main())

import asyncio, functools, http.server, os, socketserver, threading
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
SITE = "/workspace/work/attendance/king-repo"
PORT = 9093
OUT = "/workspace/downloads/chulgeunon-v194"


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=SITE))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3)
        async def fake(route):
            if route.request.method == "DELETE":
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)
        pg = await ctx.new_page()
        await pg.goto(f"http://127.0.0.1:{PORT}/index.html")
        await pg.wait_for_timeout(1500)
        await pg.evaluate("()=>{ localStorage.clear(); sessionStorage.clear(); }")
        await pg.reload()
        await pg.wait_for_timeout(1600)
        await pg.evaluate("()=>{ try{ finishIntro(); }catch(e){ window.__e=String(e); } }")
        await pg.wait_for_timeout(900)
        print("auth screen:", await pg.evaluate("()=>getComputedStyle(document.getElementById('screenAuth')).display"))
        print("detail:", await pg.evaluate("()=>getComputedStyle(document.getElementById('signupDetailWrap')).display"))
        print("hint:", await pg.evaluate("()=>getComputedStyle(document.getElementById('signupLockHint')).display"))
        await pg.evaluate("()=>window.scrollTo(0,0)")
        await pg.screenshot(path=OUT + "/07-auth-screen-locked-360.png")
        await br.close()

asyncio.run(main())

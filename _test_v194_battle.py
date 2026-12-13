import asyncio, functools, http.server, os, socketserver, threading
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
SITE = "/workspace/work/attendance/king-repo"
PORT = 9095
OUT = "/workspace/downloads/chulgeunon-v194"
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=SITE))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()

USER = {"name": "김근무", "phone": "01022223333", "role": "worker", "gender": "M",
        "workerType": "일반직", "nationality": "KR", "birth6": "830918"}


async def page(br, reduced=False):
    ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3,
                               reduced_motion="reduce" if reduced else "no-preference")
    async def fake(route):
        if route.request.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=200, content_type="application/json", body="[]")
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"http://127.0.0.1:{PORT}/index.html")
    await pg.wait_for_timeout(1800)
    return ctx, pg, errs


PROBE = """()=>{ const s=Battle.state; return {mode:s.mode, dm:document.getElementById('btStage').getAttribute('data-mode'),
  chip:document.getElementById('btChip').textContent,
  run:getComputedStyle(document.getElementById('btRun')).visibility+'/'+getComputedStyle(document.getElementById('btRun')).opacity,
  rest:getComputedStyle(document.getElementById('btRest')).visibility+'/'+getComputedStyle(document.getElementById('btRest')).opacity,
  still:getComputedStyle(document.getElementById('btStill')).display, working:Battle.working()}; }"""


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
        # 퇴근: work → done → idle
        ctx, pg, errs = await page(br)
        await pg.evaluate("""(u)=>{ localStorage.setItem('king_user',JSON.stringify(u));
          localStorage.setItem('king_logs','[]'); localStorage.setItem('king_workspaces','[]');
          localStorage.setItem('king_lang','ko'); sessionStorage.setItem('king_intro_seen','1'); }""", USER)
        await pg.reload(); await pg.wait_for_timeout(2000)
        await pg.evaluate("()=>openRole('worker')"); await pg.wait_for_timeout(700)
        print("idle:", await pg.evaluate(PROBE))
        print("play 출근:", await pg.evaluate("()=>Battle.play({},'출근','출근 완료')"))
        await pg.wait_for_timeout(800)
        print("work:", await pg.evaluate(PROBE))
        print("play 퇴근:", await pg.evaluate("()=>Battle.play({},'퇴근','퇴근 완료 · 17:00')"))
        await pg.wait_for_timeout(500)
        print("done:", await pg.evaluate(PROBE))
        await pg.locator("#battleBanner").screenshot(path=OUT + "/08-done.png")
        await pg.wait_for_timeout(2800)
        print("after done:", await pg.evaluate(PROBE))
        print("errs:", errs[:4])
        await ctx.close()

        # 움직임 줄이기 — 정지 그림 폴백
        ctx, pg, errs = await page(br, reduced=True)
        await pg.evaluate("""(u)=>{ localStorage.setItem('king_user',JSON.stringify(u));
          localStorage.setItem('king_logs',JSON.stringify([{date:'%s',time:'08:00',wsName:'현장',wsId:'ws1',mode:'출근',name:u.name,phone:u.phone,userPhone:u.phone}]));
          localStorage.setItem('king_workspaces','[]'); localStorage.setItem('king_lang','ko'); sessionStorage.setItem('king_intro_seen','1'); }""" % TODAY, USER)
        await pg.reload(); await pg.wait_for_timeout(2000)
        await pg.evaluate("()=>openRole('worker')"); await pg.wait_for_timeout(700)
        print("reduced:", await pg.evaluate(PROBE))
        await pg.locator("#battleBanner").screenshot(path=OUT + "/09-reduced-still.png")
        print("errs2:", errs[:4])
        await br.close()

asyncio.run(main())

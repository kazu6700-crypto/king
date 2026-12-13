"""v1.9.8 문구 QA용 스크린샷 (360x780) — 가입 동의문·도움말·근무자/사업자 화면."""
import asyncio, functools, http.server, os, socketserver, threading
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
PORT = 8897
OUT = "/workspace/downloads/chulgeunon-v198/_qa"


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
httpd = socketserver_.ThreadingTCPServer if False else socketserver.ThreadingTCPServer
srv = httpd(("127.0.0.1", PORT), functools.partial(Q, directory="/workspace"))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/work/attendance/king-repo/" % PORT

WORKER = {"name": "김하늘", "phone": "01028467391", "role": "worker", "gender": "F",
          "birth6": "900115", "birthDate": "1990-01-15", "nationality": "KR",
          "career": "3년", "skill1": "피패킹", "skill2": "상하차·분류",
          "userKey": "01028467391", "kakaoId": "k-qa-198"}


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**",
                        lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
        errs = []
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(BASE + "index.html?qa=198", wait_until="load")
        await pg.wait_for_timeout(1700)
        await pg.evaluate("""(u) => {
            window.syncAll = async () => {}; window.syncSince = async () => {}; window.dbSaveUser = async () => true;
            sessionStorage.setItem('king_intro_seen', '1');
            localStorage.setItem('king_user', JSON.stringify(u));
            kazu6700 = { user: u };
            try { initScreen(); } catch (e) {}
        }""", WORKER)
        await pg.wait_for_timeout(1200)

        # 가입 동의문
        await pg.evaluate("""() => { localStorage.removeItem('king_user'); location.hash=''; }""")
        await pg.evaluate("""() => { kakaoSession = { kakaoId: 'k-qa-198b' }; try { initScreen(); openSignupDetail(); pickSignupRole('worker'); } catch (e) {} }""")
        await pg.wait_for_timeout(900)
        await pg.evaluate("() => document.getElementById('authConsentBox').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=OUT + "/a1_consent.png")

        # 설정 상단 (언어·테마·국적·성별)
        await pg.evaluate("""(u) => { localStorage.setItem('king_user', JSON.stringify(u)); try { initScreen(); openSettings(); } catch (e) {} }""", WORKER)
        await pg.wait_for_timeout(1000)
        await pg.evaluate("() => document.getElementById('setNat').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=OUT + "/a2_settings_top.png")

        # 국적 도움말
        await pg.evaluate("() => { try { openHelp({stopPropagation(){},preventDefault(){},currentTarget:document.querySelector('[data-help=\"set.nat\"]')}, 'set.nat'); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        await pg.screenshot(path=OUT + "/a3_help_nat.png")
        await pg.evaluate("() => { try { closeHelp(); } catch (e) {} }")
        await pg.wait_for_timeout(400)

        # 마이페이지 Q&A
        await pg.evaluate("() => { try { closeSettings(); openMypage('qna'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        await pg.screenshot(path=OUT + "/a4_mypage_qna.png")

        # 근무자 홈
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        await pg.screenshot(path=OUT + "/a5_worker_home.png")

        # 회원 탈퇴 모달
        await pg.evaluate("() => { try { openWithdrawModal(); } catch (e) { try { openWithdraw(); } catch (e2) {} } }")
        await pg.wait_for_timeout(700)
        await pg.screenshot(path=OUT + "/a6_withdraw.png")

        print("errors:", errs[:5])
        await br.close()


asyncio.run(main())

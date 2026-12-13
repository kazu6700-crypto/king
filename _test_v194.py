"""v1.9.4 검증 — 대표님 제보 4건 (360x780 · DSF 3)
  1) QR 출근 뒤 캐릭터가 실제로 달리는지 (모드·배지·두 시점 픽셀 차이), 캠프 날짜가 어제여도 유지되는지
  2) 출근 버튼 → 카메라 화면이 '오늘 근무' 제목보다 위에 열리는지
  3) 인증 없이는 가입 입력란이 숨겨지고 verifyLogin 이 막는지 / 구글 콜백이 계정을 여는지
  4) 01077777777 같은 가짜 번호·아무 이름이 거부되는지
"""
import asyncio, functools, http.server, json, os, socketserver, threading
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
SITE = "/workspace/work/attendance/king-repo"
PORT = 9081
OUT = "/workspace/downloads/chulgeunon-v194"
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")
YDAY = (datetime.now(ZoneInfo("Asia/Seoul")) - timedelta(days=1)).strftime("%Y-%m-%d")
LAT, LNG = 37.2720, 127.4430
GOOGLE_UUID = "8f1c2c9e-1111-4a2b-9c3d-000000000001"
GOOGLE_USER = {"id": GOOGLE_UUID, "email": "yongho83@gmail.com",
               "user_metadata": {"full_name": "유용호", "avatar_url": ""}}
RES = {}


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=SITE))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()

PROBE = """()=>{ const st=Battle.state; const stage=document.getElementById('btStage');
  const run=document.getElementById('btRun'); const rest=document.getElementById('btRest');
  return { mode: st.mode, dataMode: stage.getAttribute('data-mode'), act: document.getElementById('battleBanner').getAttribute('data-act'),
    chip: document.getElementById('btChip').textContent,
    runVis: getComputedStyle(run).visibility, runOpacity: getComputedStyle(run).opacity,
    restVis: getComputedStyle(rest).visibility, restOpacity: getComputedStyle(rest).opacity,
    working: Battle.working(), logs: getLogs().map(l=>[l.date,l.mode,!!l.checkedInAt]) }; }"""


async def new_page(br, hash_=""):
    ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR",
                               device_scale_factor=3, geolocation={"latitude": LAT, "longitude": LNG},
                               permissions=["geolocation", "camera"])
    async def fake(route):
        if route.request.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=200, content_type="application/json", body="[]")
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)
    async def guser(route):
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps(GOOGLE_USER))
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/auth/v1/user**", guser)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text[:160]) if m.type == "error" else None)
    await pg.goto(f"http://127.0.0.1:{PORT}/index.html" + hash_)
    await pg.wait_for_timeout(2200)
    return ctx, pg, errs


async def moving(pg):
    a = await pg.locator("#battleBanner").screenshot()
    await pg.wait_for_timeout(340)
    b = await pg.locator("#battleBanner").screenshot()
    return a != b


def seed_worker(pg, date_override=None):
    return pg.evaluate("""(a)=>{ const d=a.date;
      localStorage.setItem('king_user', JSON.stringify({name:'김근무',phone:'01022223333',role:'worker',gender:'M',workerType:'일반직',nationality:'KR',birth6:'830918'}));
      localStorage.setItem('king_logs','[]');
      localStorage.setItem('king_workspaces', JSON.stringify([{id:'ws01',date:d,name:'셰프스푸드',gps:{lat:%f,lng:%f},gpsRadius:150,pays:{'일반직':110000,'특수보직1':120000,'특수보직2':130000}}]));
      localStorage.setItem('king_lang','ko'); sessionStorage.setItem('king_intro_seen','1'); }""" % (LAT, LNG),
                        {"date": date_override or TODAY})


async def qr_scan(pg, date):
    raw = "KING|ws01|%s|%%EC%%85%%B0%%ED%%94%%84%%ED%%91%%B8%%EB%%93%%9C|%s,%s,150|110000,120000,130000|" % (date, LAT, LNG)
    task = asyncio.create_task(pg.evaluate("(raw)=>handleQrScanned(raw)", raw))
    await pg.wait_for_timeout(700)
    await pg.evaluate("()=>{ const b=document.querySelector('#askChoices .ask-choice'); if(b) b.click(); }")
    try:
        return await asyncio.wait_for(task, timeout=15)
    except Exception as e:
        return "EXC:" + type(e).__name__


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])

        # ── 1) QR 출근 → 달리기 (오늘 캠프) ─────────────────────────────
        ctx, pg, errs = await new_page(br)
        await seed_worker(pg)
        await pg.reload()
        await pg.wait_for_timeout(2300)
        await pg.evaluate("()=>openRole('worker')")
        await pg.wait_for_timeout(900)
        RES["before"] = await pg.evaluate(PROBE)
        RES["qr_today_result"] = await qr_scan(pg, TODAY)
        await pg.wait_for_timeout(1600)
        RES["after_qr_today"] = await pg.evaluate(PROBE)
        RES["after_qr_today_moving"] = await moving(pg)
        await pg.wait_for_timeout(7000)   # 6초 syncState 지나간 뒤에도 달리는지
        RES["after_qr_today_7s"] = await pg.evaluate(PROBE)
        RES["after_qr_today_7s_moving"] = await moving(pg)
        await pg.evaluate("()=>window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=OUT + "/01-qr-work-home-360.png")
        await pg.locator("#battleBanner").screenshot(path=OUT + "/02-banner-work.png")
        RES["errs_qr"] = errs[:6]
        await ctx.close()

        # ── 1b) 캠프 날짜가 '어제'인 QR → 오늘 찍어도 달리기가 유지되는지 ──
        ctx, pg, errs = await new_page(br)
        await seed_worker(pg, date_override=YDAY)
        await pg.reload()
        await pg.wait_for_timeout(2300)
        await pg.evaluate("()=>openRole('worker')")
        await pg.wait_for_timeout(900)
        RES["qr_yday_result"] = await qr_scan(pg, YDAY)
        await pg.wait_for_timeout(1600)
        RES["after_qr_yday"] = await pg.evaluate(PROBE)
        await pg.wait_for_timeout(7000)
        RES["after_qr_yday_7s"] = await pg.evaluate(PROBE)
        RES["after_qr_yday_7s_moving"] = await moving(pg)
        await pg.screenshot(path=OUT + "/03-qr-yday-7s-360.png")
        RES["errs_qr2"] = errs[:6]
        await ctx.close()

        # ── 2) 출근 버튼 → 카메라 화면 위치 ─────────────────────────────
        ctx, pg, errs = await new_page(br)
        await seed_worker(pg)
        await pg.reload()
        await pg.wait_for_timeout(2300)
        await pg.evaluate("()=>openRole('worker')")
        await pg.wait_for_timeout(700)
        RES["cam_start"] = await pg.evaluate("async ()=>{ try{ await startCamera('출근'); }catch(e){ return 'ERR '+e; } return 'ok'; }")
        await pg.wait_for_timeout(1200)
        RES["cam_geom"] = await pg.evaluate("""()=>{ const c=document.getElementById('camWrap'); const t=document.querySelector('#oneTapCard > .wt-status-title');
          const cr=c.getBoundingClientRect(), tr=t.getBoundingClientRect();
          return { camDisplay: getComputedStyle(c).display, stopDisplay: getComputedStyle(document.getElementById('camStopBtn')).display,
                   camTop: Math.round(cr.top), camBottom: Math.round(cr.bottom), titleTop: Math.round(tr.top),
                   above: cr.top < tr.top, h: Math.round(cr.height), inView: cr.top >= 0 && cr.bottom <= window.innerHeight,
                   scrollY: Math.round(window.scrollY) }; }""")
        await pg.screenshot(path=OUT + "/04-camera-above-title-360.png")
        RES["errs_cam"] = errs[:5]
        await ctx.close()

        # ── 3) 인증 없이는 가입 불가 ────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await pg.evaluate("()=>{ localStorage.clear(); sessionStorage.clear(); }")
        await pg.reload()
        await pg.wait_for_timeout(2000)
        RES["lock_hidden"] = await pg.evaluate("()=>getComputedStyle(document.getElementById('signupDetailWrap')).display")
        RES["lock_hint"] = await pg.evaluate("()=>getComputedStyle(document.getElementById('signupLockHint')).display")
        # 인증 없이 verifyLogin
        pre = await pg.evaluate("()=>!!localStorage.getItem('king_user')")
        await pg.evaluate("""()=>{ document.getElementById('authName').value='홍길동';
          document.getElementById('authPhone').value='010-3344-5566';
          document.getElementById('agreePrivacy').checked=true; document.getElementById('agreeExpose').checked=true;
          try{ verifyLogin(); }catch(e){ window.__e=String(e); } }""")
        await pg.wait_for_timeout(900)
        RES["block_without_auth"] = {
            "user_before": pre,
            "user_after": await pg.evaluate("()=>!!localStorage.getItem('king_user')"),
            "toast": await pg.evaluate("()=>document.getElementById('toastBox').textContent.trim()"),
            "detail": await pg.evaluate("()=>getComputedStyle(document.getElementById('signupDetailWrap')).display"),
        }
        await pg.screenshot(path=OUT + "/05-auth-locked-360.png")
        RES["errs_auth"] = errs[:5]
        await ctx.close()

        # ── 3b) 구글 콜백 → 가입 입력란 열림 → 가입 통과 ─────────────────
        ctx, pg, errs = await new_page(br, hash_="#access_token=FAKE_TOKEN_123&token_type=bearer&expires_in=3600&refresh_token=r")
        try:
            await pg.wait_for_function("()=>!!googleSession", timeout=12000)
        except Exception as e:
            RES["google_session_timeout"] = True
        await pg.wait_for_timeout(700)
        RES["google_session"] = await pg.evaluate("()=>googleSession")
        RES["google_badge"] = await pg.evaluate("()=>[getComputedStyle(document.getElementById('googleAfterBadge')).display, document.getElementById('googleEmailText').textContent]")
        RES["google_detail_open"] = await pg.evaluate("()=>getComputedStyle(document.getElementById('signupDetailWrap')).display")
        RES["google_name_filled"] = await pg.evaluate("()=>document.getElementById('authName').value")
        RES["hash_cleared"] = await pg.evaluate("()=>window.location.hash")
        await pg.screenshot(path=OUT + "/06-google-signup-open-360.png")
        # 가입 통과 확인 (인증 완료 상태)
        await pg.evaluate("""()=>{ document.getElementById('authName').value='유용호';
          document.getElementById('authPhone').value='010-6700-1331';
          document.getElementById('authBirth').value='830918';
          const n=document.getElementById('authNat'); n.value='KR';
          document.getElementById('agreePrivacy').checked=true; document.getElementById('agreeExpose').checked=true; }""")
        await pg.evaluate("()=>{ try{ verifyLogin(); }catch(e){ window.__e=String(e); } }")
        await pg.wait_for_timeout(1600)
        RES["google_signup"] = {
            "user": await pg.evaluate("()=>{ const u=getUser(); return u && {name:u.name, phone:u.phone, googleId:u.googleId, authProvider:u.authProvider, key:u.userKey||''}; }"),
            "toast": await pg.evaluate("()=>document.getElementById('toastBox').textContent.trim()"),
        }
        RES["errs_google"] = errs[:6]
        await ctx.close()

        # ── 3c) 이미 있는 구글 계정으로 돌아오면 바로 로그인 ─────────────
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3)
        async def fake2(route):
            if route.request.method == "DELETE":
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake2)
        async def guser2(route):
            return await route.fulfill(status=200, content_type="application/json", body=json.dumps(GOOGLE_USER))
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/auth/v1/user**", guser2)
        ROW = [{"user_key": "google:" + GOOGLE_UUID, "name": "유용호", "phone": "01067001331", "role": "worker",
                "job_type": "일반직", "profile": {"name": "유용호", "phone": "01067001331", "role": "worker",
                "googleId": GOOGLE_UUID, "googleEmail": "yongho83@gmail.com", "nationality": "KR",
                "birth6": "830918", "gender": "M", "workerType": "일반직"}}]
        async def rows(route):
            return await route.fulfill(status=200, content_type="application/json", body=json.dumps(ROW))
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/rest/v1/king_users?user_key=eq.**", rows)
        pg = await ctx.new_page()
        errs2 = []
        pg.on("pageerror", lambda e: errs2.append(str(e)))
        await pg.goto(f"http://127.0.0.1:{PORT}/index.html#access_token=FAKE_TOKEN_456")
        try:
            await pg.wait_for_function("()=>!!(getUser() && getUser().googleId)", timeout=12000)
        except Exception:
            pass
        await pg.wait_for_timeout(600)
        RES["existing_google_login"] = {
            "user": await pg.evaluate("()=>{ const u=getUser(); return u && {name:u.name, googleId:u.googleId, key:u.userKey||''}; }"),
            "toast": await pg.evaluate("()=>document.getElementById('toastBox').textContent.trim()"),
            "detail": await pg.evaluate("()=>getComputedStyle(document.getElementById('signupDetailWrap')).display"),
        }
        RES["errs_existing"] = errs2[:5]
        await ctx.close()

        # ── 4) 가짜 번호·아무 이름 거부 (인증 세션을 가진 상태에서) ──────
        ctx, pg, errs = await new_page(br, hash_="#access_token=FAKE_TOKEN_123&token_type=bearer&expires_in=3600")
        await pg.wait_for_timeout(2500)
        await pg.evaluate("()=>{ if(!googleSession){ googleSession={googleId:'g-test-1',email:'test@test.com',name:'테스트'}; } openSignupDetail(); }")
        async def try_signup(name, phone, nat="KR"):
            return await pg.evaluate("""async (a)=>{
              if (a.nat) { const n=document.getElementById('authNat'); n.value=a.nat; }
              document.getElementById('authName').value=a.name;
              document.getElementById('authPhone').value=a.phone;
              document.getElementById('authBirth').value='830918';
              document.getElementById('agreePrivacy').checked=true; document.getElementById('agreeExpose').checked=true;
              localStorage.removeItem('king_user');
              try{ await verifyLogin(); }catch(e){ return 'EXC '+e; }
              await new Promise(r=>setTimeout(r,700));
              return { saved: !!localStorage.getItem('king_user'), toast: document.getElementById('toastBox').textContent.trim() };
            }""", {"name": name, "phone": phone, "nat": nat})
        cases = [("01077777777", "01077777777"), ("01000000000", "01000000000"),
                 ("01012345678", "01012345678"), ("01011112222", "01011112222"),
                 ("01012341234", "01012341234"), ("0101234", "010-1234"), ("01099998888", "010-9999-8888")]
        RES["phone_cases"] = {}
        for label, ph in cases:
            RES["phone_cases"][label] = await try_signup("김근무", ph)
        RES["name_cases"] = {}
        for nm in ["ㅋㅋㅋ", "aaa", "111", "!!", "a"]:
            RES["name_cases"][nm] = await try_signup(nm, "010-3344-5566")
        RES["valid_case"] = await try_signup("김근무", "010-3344-5566")
        RES["errs_phone"] = errs[:6]
        await ctx.close()
        await br.close()

    print(json.dumps(RES, ensure_ascii=False, indent=1))

asyncio.run(main())

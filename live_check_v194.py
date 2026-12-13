"""v1.9.4 라이브(GitHub Pages) 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).
  1) QR 출근 → 배너가 달리기(work) + 실제로 움직임 + 6초 뒤에도 유지
  2) 출근 버튼 → 카메라 화면이 '오늘 근무' 제목 위 + 화면 안
  3) 인증 없이 가입 차단 / 구글 세션이 있으면 가입 통과
  4) 01077777777 · ㅋㅋㅋ 같은 가짜 정보 거부
사용: python3 live_check_v194.py
"""
import asyncio, json, os
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
LIVE = "https://kazu6700-crypto.github.io/king/"
OUT = "/workspace/downloads/chulgeunon-v194-live"
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")
LAT, LNG = 37.2720, 127.4430
USER = {"name": "김근무", "phone": "01022223333", "role": "worker", "gender": "M",
        "workerType": "일반직", "nationality": "KR", "birth6": "830918"}
GOOGLE_USER = {"id": "live-test-uuid-1", "email": "live@gmail.com", "user_metadata": {"full_name": "유용호"}}
fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:260]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


async def ctx_page(br, hash_=""):
    ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3,
                               geolocation={"latitude": LAT, "longitude": LNG}, permissions=["geolocation", "camera"])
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
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
    await pg.goto(LIVE + hash_, wait_until="load")
    await pg.wait_for_timeout(2500)
    return ctx, pg, errs


PROBE = """()=>{ const s=Battle.state; return {mode:s.mode, dm:document.getElementById('btStage').getAttribute('data-mode'),
  chip:document.getElementById('btChip').textContent, runVis:getComputedStyle(document.getElementById('btRun')).visibility,
  working:Battle.working(), ver:document.querySelector('.intro-ver')?document.querySelector('.intro-ver').textContent:''}; }"""


async def moving(pg):
    a = await pg.locator("#battleBanner").screenshot()
    await pg.wait_for_timeout(340)
    b = await pg.locator("#battleBanner").screenshot()
    return a != b


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])

        # 1) QR 출근 → 달리기
        ctx, pg, errs = await ctx_page(br)
        await pg.evaluate("""(a)=>{ localStorage.setItem('king_user',JSON.stringify(a.u));
          localStorage.setItem('king_logs','[]');
          localStorage.setItem('king_workspaces', JSON.stringify([{id:'ws01',date:a.d,name:'셰프스푸드',gps:{lat:%f,lng:%f},gpsRadius:150,pays:{'일반직':110000}}]));
          localStorage.setItem('king_lang','ko'); sessionStorage.setItem('king_intro_seen','1'); }""" % (LAT, LNG),
                          {"u": USER, "d": TODAY})
        await pg.reload()
        await pg.wait_for_timeout(2500)
        await pg.evaluate("()=>{ try{ openRole('worker'); }catch(e){} }")
        await pg.wait_for_timeout(800)
        raw = "KING|ws01|%s|%%EC%%85%%B0%%ED%%94%%84%%ED%%91%%B8%%EB%%93%%9C|%s,%s,150|110000,120000,130000|" % (TODAY, LAT, LNG)
        task = asyncio.create_task(pg.evaluate("(raw)=>handleQrScanned(raw)", raw))
        await pg.wait_for_timeout(800)
        await pg.evaluate("()=>{ const b=document.querySelector('#askChoices .ask-choice'); if(b) b.click(); }")
        try:
            r = await asyncio.wait_for(task, timeout=15)
        except Exception as e:
            r = "EXC " + type(e).__name__
        await pg.wait_for_timeout(1500)
        pr = await pg.evaluate(PROBE)
        check("QR 출근 저장", r == "ok", r)
        check("배너가 근무 중(work)", pr["mode"] == "work" and pr["dm"] == "work", pr)
        check("달리기 그림이 실제로 움직임", await moving(pg))
        check("배지 🏃 근무 중", "근무 중" in pr["chip"], pr["chip"])
        await pg.wait_for_timeout(6500)
        pr2 = await pg.evaluate(PROBE)
        check("6초 뒤에도 근무 중 유지", pr2["mode"] == "work" and await moving(pg), pr2)
        await pg.evaluate("()=>window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=OUT + "/live-01-qr-work-360.png")
        check("콘솔 에러 없음(QR)", not errs, errs[:3])
        await ctx.close()

        # 2) 카메라 위치
        ctx, pg, errs = await ctx_page(br)
        await pg.evaluate("""(a)=>{ localStorage.setItem('king_user',JSON.stringify(a.u)); localStorage.setItem('king_logs','[]');
          localStorage.setItem('king_workspaces','[]'); sessionStorage.setItem('king_intro_seen','1'); }""", {"u": USER})
        await pg.reload(); await pg.wait_for_timeout(2200)
        await pg.evaluate("()=>{ try{ openRole('worker'); }catch(e){} }")
        await pg.wait_for_timeout(700)
        await pg.evaluate("async ()=>{ try{ await startCamera('출근'); }catch(e){ return 'ERR'; } }")
        await pg.wait_for_timeout(1200)
        g = await pg.evaluate("""()=>{ const c=document.getElementById('camWrap'); const t=document.querySelector('#oneTapCard > .wt-status-title');
          const cr=c.getBoundingClientRect(), tr=t.getBoundingClientRect();
          return {disp:getComputedStyle(c).display, camTop:Math.round(cr.top), titleTop:Math.round(tr.top), above: cr.top<tr.top,
                  inView: cr.top>=0 && cr.bottom<=window.innerHeight}; }""")
        check("카메라가 '오늘 근무' 제목 위", g["above"], g)
        check("카메라가 화면 안에 보임", g["inView"], g)
        await pg.screenshot(path=OUT + "/live-02-camera-360.png")
        await ctx.close()

        # 3) 인증 게이트 + 4) 가짜 정보
        ctx, pg, errs = await ctx_page(br, "#access_token=LIVE_FAKE&token_type=bearer&expires_in=3600")
        await pg.evaluate("()=>{ localStorage.clear(); }")
        try:
            await pg.wait_for_function("()=>!!googleSession", timeout=12000)
        except Exception:
            pass
        await pg.wait_for_timeout(600)
        d = await pg.evaluate("""async ()=>{
          const open = getComputedStyle(document.getElementById('signupDetailWrap')).display;
          googleSession = null; saveGoogleSession(null); initScreen();
          const locked = getComputedStyle(document.getElementById('signupDetailWrap')).display;
          document.getElementById('authName').value='홍길동'; document.getElementById('authPhone').value='010-3344-5566';
          document.getElementById('agreePrivacy').checked=true; document.getElementById('agreeExpose').checked=true;
          localStorage.removeItem('king_user');
          try{ await verifyLogin(); }catch(e){}
          await new Promise(r=>setTimeout(r,600));
          return { openWithGoogle: open, lockedWithout: locked, savedWithout: !!localStorage.getItem('king_user'),
                   toastWithout: document.getElementById('toastBox').textContent.trim() };
        }""")
        check("구글 인증 후 가입란 열림", d["openWithGoogle"] == "block", d)
        check("인증 없으면 가입란 닫힘", d["lockedWithout"] == "none", d)
        check("인증 없이 verifyLogin 차단", (not d["savedWithout"]) and "인증" in d["toastWithout"], d)
        await pg.screenshot(path=OUT + "/live-03-auth-gate-360.png")

        await pg.evaluate("""()=>{ googleSession={googleId:'live-test-uuid-1',email:'live@gmail.com',name:'유용호'}; saveGoogleSession(googleSession); openSignupDetail(); }""")
        async def try_signup(name, phone):
            return await pg.evaluate("""async (a)=>{ document.getElementById('authName').value=a.name;
              document.getElementById('authPhone').value=a.phone; document.getElementById('authBirth').value='830918';
              const n=document.getElementById('authNat'); n.value='KR';
              document.getElementById('agreePrivacy').checked=true; document.getElementById('agreeExpose').checked=true;
              localStorage.removeItem('king_user');
              try{ await verifyLogin(); }catch(e){}
              await new Promise(r=>setTimeout(r,500));
              return { saved: !!localStorage.getItem('king_user'), toast: document.getElementById('toastBox').textContent.trim() }; }""",
                                      {"name": name, "phone": phone})
        fakes = [("홍길동", "01077777777"), ("홍길동", "01000000000"), ("홍길동", "01012345678"),
                 ("홍길동", "01011112222"), ("ㅋㅋㅋ", "010-3344-5566"), ("aaa", "010-3344-5566")]
        bad = []
        for nm, ph in fakes:
            rr = await try_signup(nm, ph)
            if rr["saved"]:
                bad.append((nm, ph, rr["toast"]))
        check("가짜 번호·아무 이름 전부 거부", not bad, bad)
        ok = await try_signup("김근무", "010-3344-5566")
        check("정상 정보는 가입 통과", ok["saved"], ok)
        check("콘솔 에러 없음(가입)", not errs, errs[:3])
        await ctx.close()
        await br.close()

    print("\n=== " + ("ALL PASS" if not fails else ("FAIL: " + ", ".join(fails))) + " ===")

asyncio.run(main())

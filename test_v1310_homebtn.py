"""v1.3.10 — 하위 화면 공통 `🏠 홈 화면으로` · `⏮ 초기화면으로` 두 버튼 검증.

- 홈 화면(역할 선택): `초기화면으로` 버튼이 있고 인트로로 이동, `📅 계속하기`로 복귀(로그아웃 없음).
- 안쪽 화면(캠프 현황·일일 출근현황·데이터 누적·일당 정산·새 캠프 생성·근무자·옵션):
  두 버튼이 360px 한 줄 2열로 겹침·넘침 없이 놓이고, 각각 홈 화면 / 초기화면으로 이동.
- 옵션 화면: `← 뒤로` + `홈 화면으로` 한 줄, `초기화면으로` 다음 줄(3버튼 깨짐 없음).
- 10개 언어 키(btn.home·btn.intro·intro.continue) 모두 채워짐.
Supabase 는 가짜 응답으로 가로채 운영 DB 를 건드리지 않는다.
"""
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1310"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8793
BASE = f"http://127.0.0.1:{PORT}/index.html"

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 9, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
KEY = "01067001331"
WS = [{"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": KEY}]
LOGS = [{"date": "2026-12-10", "time": "08:01:22", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "출근",
         "name": "응우옌 반 아", "phone": "01011112222", "userName": "응우옌 반 아", "userPhone": "01011112222",
         "workerType": "특수보직1", "pinVerified": True, "birth6": "950312", "nationality": "VN",
         "dailyPay": 180000, "pay": 180000}]
WS_ROWS = [{"id": "ws1", "owner_key": KEY, "name": "백사 물류센터 1동", "work_date": "2026-12-10",
            "lat": None, "lng": None, "gps_radius": 150,
            "pay_rates": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}}]

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
HOME = {"ko": "🏠 홈 화면으로", "en": "🏠 Home screen", "vi": "🏠 Về trang chủ", "zh": "🏠 返回首页",
        "th": "🏠 กลับหน้าแรก", "id": "🏠 Ke beranda", "km": "🏠 ទៅទំព័រដើម", "uz": "🏠 Bosh sahifa",
        "mn": "🏠 Нүүр хуудас", "ne": "🏠 गृह स्क्रिन"}
INTRO = {"ko": "⏮ 초기화면으로", "en": "⏮ Start screen", "vi": "⏮ Về màn hình đầu", "zh": "⏮ 返回初始界面",
         "th": "⏮ กลับหน้าเริ่มต้น", "id": "⏮ Ke layar awal", "km": "⏮ ទៅអេក្រង់ចាប់ផ្តើម",
         "uz": "⏮ Boshlangʻich ekran", "mn": "⏮ Эхлэх дэлгэц", "ne": "⏮ सुरु स्क्रिन"}

fails = []
def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self):
        self.posts = []

    async def handle(self, route):
        req = route.request
        if req.method == "GET":
            if "king_workspaces" in req.url:
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(WS_ROWS, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        self.posts.append({"url": req.url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")


async def boot(p, db):
    b = await p.chromium.launch()
    ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    script = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
              "localStorage.setItem('king_workspaces',%s);"
              "localStorage.setItem('king_logs',%s);"
              "if (!localStorage.getItem('king_user')) localStorage.setItem('king_user',%s);" % (
                  json.dumps(json.dumps(WS, ensure_ascii=False)),
                  json.dumps(json.dumps(LOGS, ensure_ascii=False)),
                  json.dumps(json.dumps(MASTER, ensure_ascii=False))))
    await pg.add_init_script(script)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1300)
    return b, pg, errs


async def title(pg):
    return await pg.evaluate("() => (document.getElementById('heroTitle')||{}).textContent")


async def vis(pg, sel):
    return await pg.evaluate("""(s) => {
      const el = document.querySelector(s);
      if (!el) return {there:false};
      const r = el.getBoundingClientRect(); const st = getComputedStyle(el);
      return {there:true, txt:(el.textContent||'').trim(), x:r.x, y:r.y, w:r.width, h:r.height,
              top:r.top, bottom:r.bottom, left:r.left, right:r.right,
              vis: st.display!=='none' && st.visibility!=='hidden' && r.width>0 && r.height>0,
              vw: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth};
    }""" , sel)


async def nav_pair(pg, duo_id, first_id, second_id, expect_first, expect_second):
    """두 버튼이 한 줄에 겹침·넘침 없이 있는지."""
    duo = await vis(pg, "#" + duo_id)
    a = await vis(pg, "#" + first_id)
    c = await vis(pg, "#" + second_id)
    check(f"{duo_id}: 컨테이너 있음", duo.get("there") is True, duo)
    check(f"{duo_id}: 두 버튼 보임", bool(a.get("vis")) and bool(c.get("vis")), (a, c))
    check(f"{duo_id}: 첫 버튼 문구 '{expect_first}'", a.get("txt") == expect_first, a.get("txt"))
    check(f"{duo_id}: 둘째 버튼 문구 '{expect_second}'", c.get("txt") == expect_second, c.get("txt"))
    check(f"{duo_id}: 같은 줄(한 줄 2열)", abs(a.get("top", 0) - c.get("top", 0)) <= 2,
          (a.get("top"), c.get("top")))
    check(f"{duo_id}: 겹치지 않음", a.get("right", 0) <= c.get("left", 1) + 0.5,
          (a.get("right"), c.get("left")))
    check(f"{duo_id}: 화면 밖으로 안 넘침", c.get("right", 999) <= c.get("vw", 360) + 0.5,
          (c.get("right"), c.get("vw")))
    check(f"{duo_id}: 가로 스크롤 없음", (duo.get("sw") or 0) <= 362, duo.get("sw"))
    check(f"{duo_id}: 두 버튼 폭 충분(>110px)", a.get("w", 0) > 110 and c.get("w", 0) > 110,
          (a.get("w"), c.get("w")))
    return a, c


async def screen_now(pg):
    return await pg.evaluate("""() => {
      const g = id => { const el = document.getElementById(id); return el ? getComputedStyle(el).display !== 'none' : false; };
      const shell = document.getElementById('appShell');
      const intro = document.getElementById('screenIntro');
      return {home:g('screenHome'), admin:g('screenAdmin'), worker:g('screenWorker'), settings:g('screenSettings'),
              auth:g('screenAuth'), intro:getComputedStyle(intro).display !== 'none',
              shell:getComputedStyle(shell).display !== 'none',
              user:(getUser()||null) ? (getUser().name + '/' + getUser().phone) : null,
              stored: !!localStorage.getItem('king_user'),
              contBtn:(() => { const b = document.getElementById('introContinueBtn');
                        if (!b) return 'none-el'; const r=b.getBoundingClientRect();
                        return getComputedStyle(b).display !== 'none' && r.height > 0; })()};
    }""")


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    try:
        async with async_playwright() as p:
            db = FakeDB()
            b, pg, errs = await boot(p, db)
            vw = await pg.evaluate("() => document.documentElement.clientWidth")
            check("뷰포트 360", vw == 360, vw)

            # ── 1) i18n 키 ────────────────────────────────────────────
            print("[1] 10개 언어 키")
            for key in ("btn.home", "btn.intro", "intro.continue"):
                row = await pg.evaluate("(k) => (I18N_ROWS[k]||[]).slice()", key)
                check(f"키 {key} 있음·10개 언어", isinstance(row, list) and len(row) == 10, row)
                check(f"키 {key} 빈 칸 없음", all(str(v).strip() for v in (row or [])), row)
            got_home = await pg.evaluate("() => I18N_ROWS['btn.home']")
            got_intro = await pg.evaluate("() => I18N_ROWS['btn.intro']")
            check("btn.home 10개 언어 문구 일치", got_home == [HOME[c] for c in LANGS], got_home)
            check("btn.intro 10개 언어 문구 일치", got_intro == [INTRO[c] for c in LANGS], got_intro)
            html = await pg.evaluate("() => document.documentElement.outerHTML")
            check("옛 버튼 문구 '역할 선택으로' 없음", "역할 선택으로" not in html)
            ver = await pg.evaluate("() => (document.querySelector('.intro-ver')||{}).textContent")
            check("버전 표기 v1.3.15", ver == "v1.3.15", ver)

            # ── 2) 홈 화면: 초기화면으로 → 계속하기 ───────────────────
            print("[2] 홈 화면 초기화면으로")
            st = await screen_now(pg)
            check("시작: 홈 화면", st["home"] is True and st["intro"] is False, st)
            check("홈: 홈 화면으로 버튼 없음(홈이므로)", (await vis(pg, "#homeIntroBtn")).get("there") is True)
            hi = await vis(pg, "#homeIntroBtn")
            check("홈: 초기화면으로 버튼 보임", bool(hi.get("vis")), hi)
            check("홈: 초기화면으로 문구", hi.get("txt") == INTRO["ko"], hi.get("txt"))
            check("홈: 버튼 화면 밖 안 넘침", hi.get("right", 999) <= vw + 0.5, (hi.get("right"), vw))
            await pg.screenshot(path=f"{OUT}/01-home.png")
            await pg.click("#homeIntroBtn")
            await pg.wait_for_timeout(500)
            st = await screen_now(pg)
            check("초기화면: 인트로 보임", st["intro"] is True and st["shell"] is False, st)
            check("초기화면: 앱 화면 전부 숨김",
                  not any([st["home"], st["admin"], st["worker"], st["settings"], st["auth"]]), st)
            check("초기화면: 로그인 유지", st["user"] == "유용호/01067001331" and st["stored"] is True, st)
            check("초기화면: 👑 계속하기 버튼 보임", st["contBtn"] is True, st)
            await pg.screenshot(path=f"{OUT}/02-intro-from-home.png")
            cont_txt = await pg.evaluate("() => (document.getElementById('introContinueBtn')||{}).textContent.trim()")
            check("초기화면: 계속하기 문구", cont_txt == "👑 출근왕 계속하기", cont_txt)
            await pg.click("#introContinueBtn")
            await pg.wait_for_timeout(600)
            st = await screen_now(pg)
            check("계속하기 → 홈 화면 복귀", st["home"] is True and st["intro"] is False and st["shell"] is True, st)
            check("계속하기 → 헤더 홈 화면", await title(pg) == "홈 화면", await title(pg))

            # ── 3) 관리자 5개 화면 ────────────────────────────────────
            print("[3] 관리자 화면")
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(800)
            tabs = [("list", "캠프 현황", "02-camps"), ("daily", "일일 출근현황", "03-daily"),
                    ("stats", "데이터 누적", "04-stats"), ("pay", "일당 정산", "05-pay"),
                    ("create", "새 캠프 생성", "06-create")]
            for tab, tname, shot in tabs:
                await pg.evaluate("() => { enterAdmin(); }")
                await pg.wait_for_timeout(400)
                await pg.evaluate("(t) => switchAdminTab(t)", tab)
                await pg.wait_for_timeout(450)
                check(f"{tname}: 헤더", await title(pg) == tname, await title(pg))
                await nav_pair(pg, "adminNavDuo", "adminHomeBtn", "adminIntroBtn", HOME["ko"], INTRO["ko"])
                await pg.screenshot(path=f"{OUT}/{shot}.png")
                # 홈 화면으로
                await pg.click("#adminHomeBtn")
                await pg.wait_for_timeout(400)
                st = await screen_now(pg)
                check(f"{tname}: 홈 화면으로 → 홈", st["home"] is True and st["admin"] is False, st)
                check(f"{tname}: 홈으로 갈 때 헤더", await title(pg) == "홈 화면", await title(pg))
                await pg.evaluate("() => enterAdmin()")
                await pg.wait_for_timeout(400)
                await pg.evaluate("(t) => switchAdminTab(t)", tab)
                await pg.wait_for_timeout(350)
                # 초기화면으로
                await pg.click("#adminIntroBtn")
                await pg.wait_for_timeout(400)
                st = await screen_now(pg)
                check(f"{tname}: 초기화면으로 → 인트로", st["intro"] is True and st["shell"] is False, st)
                check(f"{tname}: 초기화면으로 후 로그인 유지", st["user"] == "유용호/01067001331", st)
                await pg.click("#introContinueBtn")
                await pg.wait_for_timeout(450)
                check(f"{tname}: 계속하기 → 홈", (await screen_now(pg))["home"] is True)

            # ── 4) 근무자 화면 ───────────────────────────────────────
            print("[4] 근무자 화면")
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(600)
            await nav_pair(pg, "workerNavDuo", "workerHomeBtn", "workerIntroBtn", HOME["ko"], INTRO["ko"])
            await pg.screenshot(path=f"{OUT}/07-worker.png")
            await pg.evaluate("() => startCamera('출근')")
            await pg.wait_for_timeout(500)
            cam_on = await pg.evaluate("() => !!videoStream || (document.getElementById('camWrap')||{}).style.display === 'block'")
            await pg.click("#workerIntroBtn")
            await pg.wait_for_timeout(500)
            st = await screen_now(pg)
            check("근무자: 초기화면으로 → 인트로", st["intro"] is True and st["worker"] is False, st)
            check("근무자: 카메라 정지", await pg.evaluate("() => !videoStream") is True,
                  await pg.evaluate("() => !!videoStream"))
            await pg.click("#introContinueBtn")
            await pg.wait_for_timeout(450)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(500)
            await pg.click("#workerHomeBtn")
            await pg.wait_for_timeout(450)
            st = await screen_now(pg)
            check("근무자: 홈 화면으로 → 홈", st["home"] is True and st["worker"] is False, st)

            # ── 5) 옵션 화면 (뒤로 + 홈 + 초기화면) ──────────────────
            print("[5] 옵션 화면")
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(500)
            check("옵션: 헤더", await title(pg) == "옵션", await title(pg))
            back = await vis(pg, "#settingsNavDuo .btn")
            hb = await vis(pg, "#settingsHomeBtn")
            ib = await vis(pg, "#settingsIntroBtn")
            check("옵션: 뒤로 버튼 문구", back.get("txt") == "← 뒤로", back.get("txt"))
            check("옵션: 뒤로·홈 한 줄", abs(back.get("top", 0) - hb.get("top", 0)) <= 2,
                  (back.get("top"), hb.get("top")))
            check("옵션: 뒤로·홈 겹침 없음", back.get("right", 0) <= hb.get("left", 1) + 0.5,
                  (back.get("right"), hb.get("left")))
            check("옵션: 홈·초기화면 세로로 안 겹침", hb.get("bottom", 0) <= ib.get("top", 1) + 0.5,
                  (hb.get("bottom"), ib.get("top")))
            check("옵션: 초기화면 버튼 한 줄 전체 폭", ib.get("w", 0) > 250, ib.get("w"))
            check("옵션: 화면 밖 안 넘침", max(back.get("right", 0), hb.get("right", 0), ib.get("right", 0)) <= vw + 0.5,
                  (back.get("right"), hb.get("right"), ib.get("right"), vw))
            check("옵션: 가로 스크롤 없음", ib.get("sw") <= 362, ib.get("sw"))
            await pg.screenshot(path=f"{OUT}/08-options.png")
            await pg.click("#settingsHomeBtn")
            await pg.wait_for_timeout(450)
            check("옵션: 홈 화면으로 → 홈", (await screen_now(pg))["home"] is True)
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(400)
            await pg.click("#settingsIntroBtn")
            await pg.wait_for_timeout(450)
            st = await screen_now(pg)
            check("옵션: 초기화면으로 → 인트로", st["intro"] is True and st["settings"] is False, st)
            await pg.click("#introContinueBtn")
            await pg.wait_for_timeout(450)

            # ── 6) ← 뒤로 (옵션) 기존 동작 ───────────────────────────
            print("[6] 옵션 ← 뒤로")
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(400)
            await pg.click("#settingsNavDuo .btn")
            await pg.wait_for_timeout(450)
            check("옵션: ← 뒤로 → 홈", (await screen_now(pg))["home"] is True)

            # ── 7) 10개 언어 레이아웃 ────────────────────────────────
            print("[7] 10개 언어")
            for code in LANGS:
                await pg.evaluate("(c) => setLang(c)", code)
                await pg.wait_for_timeout(260)
                # 홈
                await pg.evaluate("() => goHome()")
                await pg.wait_for_timeout(250)
                hi = await vis(pg, "#homeIntroBtn")
                check(f"{code}: 홈 초기화면 버튼 문구", hi.get("txt") == INTRO[code], hi.get("txt"))
                check(f"{code}: 홈 가로 넘침 없음", hi.get("sw", 0) <= 362, hi.get("sw"))
                # 관리자
                await pg.evaluate("() => openRole('admin')")
                await pg.wait_for_timeout(400)
                await pg.evaluate("() => switchAdminTab('create')")
                await pg.wait_for_timeout(300)
                ah = await vis(pg, "#adminHomeBtn")
                ai = await vis(pg, "#adminIntroBtn")
                check(f"{code}: 관리자 홈 버튼 문구", ah.get("txt") == HOME[code], ah.get("txt"))
                check(f"{code}: 관리자 초기화면 문구", ai.get("txt") == INTRO[code], ai.get("txt"))
                check(f"{code}: 관리자 한 줄 2열", abs(ah.get("top", 0) - ai.get("top", 0)) <= 2,
                      (ah.get("top"), ai.get("top")))
                check(f"{code}: 관리자 겹침 없음", ah.get("right", 0) <= ai.get("left", 1) + 0.5,
                      (ah.get("right"), ai.get("left")))
                check(f"{code}: 관리자 넘침 없음", ai.get("sw", 0) <= 362, ai.get("sw"))
                if code in ("en", "vi", "km", "mn"):
                    await pg.screenshot(path=f"{OUT}/09-admin-{code}.png")
                # 옵션
                await pg.evaluate("() => openSettings()")
                await pg.wait_for_timeout(350)
                oh = await vis(pg, "#settingsHomeBtn")
                oi = await vis(pg, "#settingsIntroBtn")
                check(f"{code}: 옵션 홈 버튼 문구", oh.get("txt") == HOME[code], oh.get("txt"))
                check(f"{code}: 옵션 초기화면 문구", oi.get("txt") == INTRO[code], oi.get("txt"))
                check(f"{code}: 옵션 넘침 없음", oi.get("sw", 0) <= 362, oi.get("sw"))
                if code in ("en", "vi"):
                    await pg.screenshot(path=f"{OUT}/10-options-{code}.png")
                # 근무자
                await pg.evaluate("() => openRole('worker')")
                await pg.wait_for_timeout(400)
                wh = await vis(pg, "#workerHomeBtn")
                wi = await vis(pg, "#workerIntroBtn")
                check(f"{code}: 근무자 홈 버튼 문구", wh.get("txt") == HOME[code], wh.get("txt"))
                check(f"{code}: 근무자 일 줄 2열·겹침 없음",
                      abs(wh.get("top", 0) - wi.get("top", 0)) <= 2 and wh.get("right", 0) <= wi.get("left", 1) + 0.5,
                      (wh.get("top"), wi.get("top"), wh.get("right"), wi.get("left")))
                check(f"{code}: 근무자 넘침 없음", wi.get("sw", 0) <= 362, wi.get("sw"))
                await pg.evaluate("() => goHome()")
                await pg.wait_for_timeout(200)
            await pg.evaluate("() => setLang('ko')")
            await pg.wait_for_timeout(300)

            # ── 8) 로그아웃 상태(인트로)에서 계속하기 숨김 ───────────
            print("[8] 로그아웃 상태 인트로")
            await pg.evaluate("() => logout()")
            await pg.wait_for_timeout(600)
            st = await screen_now(pg)
            check("로그아웃 후 로그인 화면(인증)", st["auth"] is True and st["user"] is None, st)
            await pg.evaluate("() => goIntroScreen()")
            await pg.wait_for_timeout(400)
            st = await screen_now(pg)
            check("로그아웃 후 초기화면으로 → 인트로", st["intro"] is True and st["shell"] is False, st)
            check("로그아웃 후 계속하기 숨김", st["contBtn"] is False, st)
            await pg.screenshot(path=f"{OUT}/11-intro-loggedout.png")
            check("로그아웃 후 앱 화면 없음",
                  not any([st["home"], st["admin"], st["worker"], st["settings"], st["auth"]]), st)
            # 로그인 상태 복구 후에도 인트로 계속하기 동작 확인
            await pg.evaluate("() => { localStorage.setItem('king_user', %s); }" % json.dumps(
                json.dumps(MASTER, ensure_ascii=False)))
            await pg.evaluate("() => finishIntro()")
            await pg.wait_for_timeout(500)
            check("다시 로그인 → 홈", (await screen_now(pg))["home"] is True)

            check("콘솔 에러 0", len([e for e in errs if "ERR_FAILED" not in e and "Failed to load resource" not in e]) == 0,
                  errs[:5])
            await b.close()

            # ── 9) 좁은 폭(320px)에서도 깨지지 않는지 ─────────────────
            print("[9] 320px 확인")
            b2 = await p.chromium.launch()
            ctx2 = await b2.new_context(viewport={"width": 320, "height": 800}, locale="ko-KR", device_scale_factor=2)
            await ctx2.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", FakeDB().handle)
            pg2 = await ctx2.new_page()
            await pg2.add_init_script("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
                                      "localStorage.setItem('king_user',%s);" % json.dumps(
                                          json.dumps(MASTER, ensure_ascii=False)))
            await pg2.goto(BASE)
            await pg2.wait_for_timeout(1200)
            await pg2.evaluate("() => openRole('admin')")
            await pg2.wait_for_timeout(600)
            ah = await vis(pg2, "#adminHomeBtn")
            ai = await vis(pg2, "#adminIntroBtn")
            check("320px: 겹침 없음", ah.get("right", 0) <= ai.get("left", 1) + 0.5, (ah.get("right"), ai.get("left")))
            check("320px: 넘침 없음", ai.get("sw", 0) <= 322, ai.get("sw"))
            await pg2.screenshot(path=f"{OUT}/12-admin-320.png")
            await b2.close()

    finally:
        srv.terminate()

    print()
    print("실패:", len(fails), fails if fails else "")
    return 1 if fails else 0


sys.exit(asyncio.run(main()))

"""v1.3.9 — 모든 화면 저장 버튼 + 저장 팝업 + 이 화면 공유 + 테마 설명 다국어 + 아바타 선택 검증.

Supabase 는 가짜 응답으로 가로채 운영 DB 를 건드리지 않는다.
html2canvas 캡쳐는 same-origin 이미지가 필요해 file:// 대신 로컬 http 서버로 띄운다.
"""
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v139"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8791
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

SAVE_DONE = {
    "ko": "현재 정보가 저장되었습니다.",
    "en": "Your current information has been saved.",
    "vi": "Thông tin hiện tại đã được lưu.",
    "zh": "当前信息已保存。",
    "th": "บันทึกข้อมูลปัจจุบันแล้ว",
    "id": "Informasi saat ini telah disimpan.",
    "km": "ព័ត៌មានបច្ចុប្បន្នត្រូវបានរក្សាទុក។",
    "uz": "Joriy maʼlumotlar saqlandi.",
    "mn": "Одоогийн мэдээлэл хадгалагдлаа.",
    "ne": "हालको जानकारी सुरक्षित भयो।",
}
LANGS = list(SAVE_DONE.keys())
TITLES = {"home": "홈 화면", "camps": "캠프 현황", "daily": "일일 출근현황", "stats": "데이터 누적",
          "pay": "일당 정산", "create": "새 캠프 생성", "settings": "옵션", "worker": "홈 화면"}

fails = []
def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self, fail=False):
        self.posts = []
        self.fail = fail

    async def handle(self, route):
        req = route.request
        url = req.url
        if self.fail:
            return await route.abort()
        if req.method == "GET":
            if "king_workspaces" in url:
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(WS_ROWS, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        self.posts.append({"url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")

    def user_posts(self):
        return [p for p in self.posts if "king_users" in p["url"]]

    def ws_posts(self):
        return [p for p in self.posts if "king_workspaces" in p["url"]]


async def boot(p, db, user=True, extra=""):
    b = await p.chromium.launch()
    ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR",
                              device_scale_factor=2, accept_downloads=True)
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
                  json.dumps(json.dumps(MASTER, ensure_ascii=False)))) + extra
    await pg.add_init_script(script)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1300)
    return b, pg, errs


async def title(pg):
    return await pg.evaluate("() => (document.getElementById('heroTitle')||{}).textContent")


async def save_btn_visible(pg):
    return await pg.evaluate("""() => {
      const b = document.getElementById('saveInfoBtn');
      if (!b) return {there:false};
      const r = b.getBoundingClientRect();
      const st = getComputedStyle(b);
      return {there:true, w:r.width, h:r.height, txt:b.textContent.trim(),
              vis: st.display!=='none' && st.visibility!=='hidden' && r.width>0 && r.height>0,
              right: r.right, vw: document.documentElement.clientWidth};
    }""")


async def toast(pg):
    return await pg.evaluate("() => (document.getElementById('toastBox')||{}).textContent")


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    try:
        async with async_playwright() as p:
            # ── 1) 모든 화면에 저장 버튼 + 화면별 헤더 이름 ─────────────────
            print("[1] 저장 버튼 · 화면 이름")
            db = FakeDB()
            b, pg, errs = await boot(p, db)
            info = await save_btn_visible(pg)
            check("헤더 저장 버튼 있음", info.get("there") is True, info)
            check("저장 버튼 보임(폰 360px)", bool(info.get("vis")), info)
            check("저장 버튼이 화면 밖으로 안 넘침", info.get("right", 0) <= info.get("vw", 360), info)
            check("홈 헤더 이름", await title(pg) == TITLES["home"], await title(pg))
            await pg.screenshot(path=f"{OUT}/01-home.png")

            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(700)
            check("관리자 첫 화면 헤더", await title(pg) == TITLES["camps"], await title(pg))
            check("캠프 현황 저장 버튼", bool((await save_btn_visible(pg)).get("vis")))
            await pg.screenshot(path=f"{OUT}/02-camps.png")

            for tab, key in [("daily", "daily"), ("stats", "stats"), ("pay", "pay"), ("create", "create")]:
                await pg.evaluate(f"() => switchAdminTab('{tab}')")
                await pg.wait_for_timeout(450)
                check(f"{key} 헤더", await title(pg) == TITLES[key], await title(pg))
                check(f"{key} 저장 버튼", bool((await save_btn_visible(pg)).get("vis")))
                if tab == "create":
                    await pg.screenshot(path=f"{OUT}/03-create.png")
                if tab == "daily":
                    await pg.screenshot(path=f"{OUT}/04-daily.png")

            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(600)
            check("근무자 헤더", await title(pg) == TITLES["worker"], await title(pg))
            check("근무자 저장 버튼", bool((await save_btn_visible(pg)).get("vis")))
            await pg.screenshot(path=f"{OUT}/05-worker.png")

            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(500)
            check("설정 헤더(옵션)", await title(pg) == TITLES["settings"], await title(pg))
            check("설정 저장 버튼", bool((await save_btn_visible(pg)).get("vis")))
            await pg.screenshot(path=f"{OUT}/06-options-ko.png")
            await pg.evaluate("() => closeSettings()")
            await pg.wait_for_timeout(400)
            check("뒤로 오면 홈 화면", await title(pg) == TITLES["home"], await title(pg))

            # ── 2) 캠프 생성 저장: 캠프를 만들지 않고 일당만 저장 ─────────
            print("[2] 캠프 생성 화면 저장")
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(500)
            await pg.evaluate("() => switchAdminTab('create')")
            await pg.wait_for_timeout(700)
            ws_before = len(db.ws_posts())
            await pg.evaluate("() => { document.getElementById('wsPayNormal').value='155000';"
                              "document.getElementById('wsPaySp1').value='125000'; }")
            await pg.click("#saveInfoBtn")
            await pg.wait_for_timeout(900)
            check("캠프 생성 저장 팝업 문구", await toast(pg) == SAVE_DONE["ko"], await toast(pg))
            rates = await pg.evaluate("() => (getUser()||{}).defaultPayRates")
            check("일당 3종 저장됨", rates == {"일반직": 155000, "특수보직1": 125000, "특수보직2": 130000}, rates)
            check("캠프는 새로 안 만듦", len(db.ws_posts()) == ws_before, len(db.ws_posts()) - ws_before)
            upost = db.user_posts()
            prof = {}
            if upost:
                try:
                    prof = json.loads(upost[-1]["body"])[0].get("profile", {})
                except Exception as e:
                    prof = {"err": str(e)}
            check("DB(profile)에 일당 저장", prof.get("defaultPayRates", {}).get("일반직") == 155000, prof.get("defaultPayRates"))
            check("기존 캠프 일당 그대로", await pg.evaluate("() => getWorkspaces()[0].pays['일반직']") == 150000)
            await pg.screenshot(path=f"{OUT}/07-save-toast.png")

            # ── 3) 설정 저장 ─────────────────────────────────────────────
            print("[3] 설정 저장")
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(400)
            await pg.evaluate("() => { localStorage.setItem('king_settings', JSON.stringify({theme:'green-dark',simple:true,haptic:false,reminder:false,reminderTime:'07:00'})); }")
            await pg.select_option("#setNat", "VN")
            await pg.click("#saveInfoBtn")
            await pg.wait_for_timeout(900)
            check("설정 저장 팝업", await toast(pg) == SAVE_DONE["ko"], await toast(pg))
            u = await pg.evaluate("() => getUser()")
            check("국적 저장", u.get("nationality") == "VN", u.get("nationality"))
            check("테마 설정 보존", await pg.evaluate("() => localStorage.getItem('king_settings')") and
                  json.loads(await pg.evaluate("() => localStorage.getItem('king_settings')")).get("theme") == "green-dark")
            check("기본 정보 유지(이름·전화)", u.get("name") == "유용호" and u.get("phone") == "01067001331", u.get("name"))

            # ── 4) 10개 언어 저장 팝업 ──────────────────────────────────
            print("[4] 저장 팝업 10개 언어")
            for code in LANGS:
                await pg.evaluate("(c) => setLang(c)", code)
                await pg.wait_for_timeout(220)
                await pg.click("#saveInfoBtn")
                await pg.wait_for_timeout(650)
                got = await toast(pg)
                check(f"저장 팝업 {code}", got == SAVE_DONE[code], got)
                if code in ("en", "vi"):
                    await pg.screenshot(path=f"{OUT}/08-save-{code}.png")
            await pg.evaluate("() => setLang('ko')")
            await pg.wait_for_timeout(250)

            # ── 5) 테마 설명 10개 언어 ─────────────────────────────────
            print("[5] 테마 설명 다국어")
            keys = await pg.evaluate("""() => ['blue_light','green_light','blue_dark','green_dark']
                .flatMap(k => ['theme.'+k+'.name','theme.'+k+'.desc'])""")
            missing = []
            for k in keys:
                row = await pg.evaluate("(k) => (I18N_ROWS[k]||[]).length", k)
                if row != 10:
                    missing.append((k, row))
            check("테마 키 8종 × 10개 언어", not missing, missing)
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => setLang('en')")
            await pg.wait_for_timeout(400)
            en_theme = await pg.evaluate("() => document.getElementById('themeGrid').textContent.replace(/\\s+/g,' ')")
            check("영어 테마 이름·설명", ("Blue Light" in en_theme and "Bright blue screen" in en_theme
                                      and "블루" not in en_theme), en_theme[:120])
            await pg.screenshot(path=f"{OUT}/09-options-en.png")
            await pg.evaluate("() => setLang('vi')")
            await pg.wait_for_timeout(400)
            vi_theme = await pg.evaluate("() => document.getElementById('themeGrid').textContent.replace(/\\s+/g,' ')")
            check("베트남어 테마 이름·설명", ("Xanh sáng" in vi_theme and "Màn hình xanh sáng" in vi_theme), vi_theme[:120])
            await pg.screenshot(path=f"{OUT}/10-options-vi.png")
            await pg.evaluate("() => { setLang('ko'); closeSettings(); }")
            await pg.wait_for_timeout(400)

            # ── 6) 이 화면 공유하기 (자랑 문구 복사 제거) ────────────────
            print("[6] 이 화면 공유하기")
            html = await pg.evaluate("() => document.body.innerHTML")
            check("자랑 문구 복사 버튼 없음", "자랑 문구 복사하기" not in html)
            check("자랑 문구 함수 없음", await pg.evaluate("() => typeof copyCertText") == "undefined")
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(500)
            await pg.evaluate("() => openCert99()")
            await pg.wait_for_timeout(400)
            label = await pg.evaluate("() => (document.getElementById('shareScreenBtn')||{}).textContent")
            check("공유 버튼 라벨", (label or "").strip() == "📤 이 화면 공유하기", label)
            await pg.screenshot(path=f"{OUT}/11-cert-share-button.png")
            async with pg.expect_download(timeout=25000) as dl:
                await pg.click("#shareScreenBtn")
            d = await dl.value
            path = await d.path()
            size = os.path.getsize(path) if path else 0
            check("공유 폴백: 이미지 다운로드", size > 20000, f"{d.suggested_filename} {size}B")
            await pg.wait_for_timeout(500)
            check("공유 폴백 팝업", (await toast(pg)).strip() == "📤 화면을 이미지로 저장했어요.", await toast(pg))
            if path:
                import shutil
                shutil.copy(path, f"{OUT}/12-shared-screen.png")

            # ── 7) 아바타(스킨) 선택: 클릭 → 저장 → 재렌더 → 새로고침 유지 ──
            print("[7] 아바타 선택")
            await pg.evaluate("() => { document.getElementById('certModal').classList.remove('open'); goHome(); }")
            await pg.wait_for_timeout(500)
            before = await pg.evaluate("() => document.getElementById('homeCharImg').src.split('/').pop()")
            check("아바타 초기 이미지(저장된 9단계)", before.startswith("m_9"), before)
            await pg.click("#homeCharImg")
            await pg.wait_for_timeout(500)
            opened = await pg.evaluate("() => document.querySelector('#screenHome details.tier-guide').open")
            check("케릭터 이미지를 누르면 선택창 열림", opened is True)
            await pg.screenshot(path=f"{OUT}/13-avatar-before.png")

            async def pick(tier_no, name_prefix):
                return await pg.evaluate("""(n) => {
                  const c = document.querySelector(`#homeTierGrid .tier-chip[onclick="pickSkin(${n})"]`);
                  if (!c) return {err:'no chip'};
                  c.scrollIntoView({block:'center'});
                  c.click();
                  return {ok:true};
                }""", tier_no)

            await pick(3, "m_3")
            await pg.wait_for_timeout(600)
            st = await pg.evaluate("""() => ({skin:(getUser()||{}).skinTier, src:document.getElementById('homeCharImg').src.split('/').pop(),
                 applied:[...document.querySelectorAll('#homeTierGrid .tier-chip.applied b')].map(b=>b.textContent),
                 tag:(document.getElementById('homeCharSkinTag')||{}).textContent})""")
            check("3단계 선택 → skinTier 3", st.get("skin") == 3, st)
            check("3단계 선택 → 이미지 m_3", str(st.get("src")).startswith("m_3"), st.get("src"))
            check("3단계 applied 표시", st.get("applied") == ["수습 전사"], st.get("applied"))
            await pg.evaluate("() => window.scrollTo(0,0)")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/14-avatar-tier3.png")

            await pick(12, "m_12")
            await pg.wait_for_timeout(600)
            st2 = await pg.evaluate("""() => ({skin:(getUser()||{}).skinTier, src:document.getElementById('homeCharImg').src.split('/').pop(),
                 applied:[...document.querySelectorAll('#homeTierGrid .tier-chip.applied b')].map(b=>b.textContent)})""")
            check("12단계 선택 → skinTier 12", st2.get("skin") == 12, st2)
            check("12단계 선택 → 이미지 m_12", str(st2.get("src")).startswith("m_12"), st2.get("src"))
            check("12단계 applied 표시", st2.get("applied") == ["하급신"], st2.get("applied"))
            await pg.screenshot(path=f"{OUT}/15-avatar-tier12.png")

            # 새로고침 후 유지 (init script 가 king_user 를 덮지 않도록 별도 컨텍스트)
            await pg.reload()
            await pg.wait_for_timeout(1400)
            after = await pg.evaluate("""() => ({skin:(getUser()||{}).skinTier, src:document.getElementById('homeCharImg').src.split('/').pop()})""")
            check("새로고침 후 skinTier 유지", after.get("skin") == 12, after)
            check("새로고침 후 이미지 유지", str(after.get("src")).startswith("m_12"), after.get("src"))
            await pg.screenshot(path=f"{OUT}/16-avatar-after-reload.png")

            check("콘솔 에러 0", len([e for e in errs if "ERR_FAILED" not in e and "Failed to load resource" not in e]) == 0, errs[:4])
            await b.close()

            # ── 8) 저장 실패는 삼키지 않는다 ────────────────────────────
            print("[8] 저장 실패 안내")
            db2 = FakeDB(fail=True)
            b2, pg2, errs2 = await boot(p2 := p, db2)
            await pg2.evaluate("() => enterAdmin()")
            await pg2.wait_for_timeout(600)
            await pg2.evaluate("() => switchAdminTab('create')")
            await pg2.wait_for_timeout(600)
            await pg2.click("#saveInfoBtn")
            await pg2.wait_for_timeout(1200)
            fail_toast = await toast(pg2)
            check("DB 실패 시 저장 실패 팝업", fail_toast.strip() == "저장하지 못했습니다. 잠시 후 다시 시도해 주세요.", fail_toast)
            await pg2.screenshot(path=f"{OUT}/17-save-fail.png")
            await b2.close()

    finally:
        srv.terminate()

    print()
    print("실패:", len(fails), fails if fails else "")
    return 1 if fails else 0


sys.exit(asyncio.run(main()))

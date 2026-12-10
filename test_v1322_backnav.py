"""v1.3.22 — 안드로이드 뒤로가기(화면 뒤로·모달 닫기·두 번 눌러 종료) 검증 (로컬/라이브 공용).

환경변수
  V1322_ROOT  검사할 저장소 (기본 work/attendance/king-repo)
  V1322_PORT  로컬 http 포트
  V1322_OUT   스크린샷 폴더
  V1322_VER   기대 버전 (기본 v1.3.22)
  V1322_NET   1 이면 route 흉내 없이 그대로 (라이브 확인용)

뒤로가기는 history.back() 으로 실제 발생시킨다(가짜 호출 아님).
"""
import asyncio, hashlib, json, os, socket, subprocess, sys
from playwright.async_api import async_playwright

ROOT = os.environ.get("V1322_ROOT", "/workspace/work/attendance/king-repo")
PORT = int(os.environ.get("V1322_PORT", "8832"))
OUT = os.environ.get("V1322_OUT", "/workspace/tmp/v1322")
VER = os.environ.get("V1322_VER", "v1.3.22")
NET = os.environ.get("V1322_NET", "0") == "1"
os.makedirs(OUT, exist_ok=True)
BASE = f"http://127.0.0.1:{PORT}/index.html"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "isMaster": True, "nationality": "KR"}
WORKER = {"name": "박피킹", "phone": "01077778888", "role": "worker", "kakaoId": "8000044",
          "workerType": "일반직", "nationality": "KR"}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


async def main():
    log = open("/tmp/v1322_srv.log", "wb")
    srv = None
    if not NET:
        srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                               cwd=ROOT, stdout=log, stderr=log)
        for _ in range(60):
            try:
                c = socket.create_connection(("127.0.0.1", PORT), timeout=0.5)
                c.close()
                break
            except Exception:
                if srv.poll() is not None:
                    print("SERVER FAILED\n", open("/tmp/v1322_srv.log").read()[-600:])
                    sys.exit(1)
                await asyncio.sleep(0.25)
    try:
        async with async_playwright() as p:
            kw = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
            browser = await p.chromium.launch(**kw, args=[
                "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--no-zygote",
                "--renderer-process-limit=1", "--js-flags=--max-old-space-size=256",
                "--disable-features=site-per-process,Translate,BackForwardCache"])
            ctx = await browser.new_context(viewport={"width": 360, "height": 800},
                                            locale="ko-KR", device_scale_factor=2)

            if not NET:
                async def empty_js(route):
                    await route.fulfill(status=200, content_type="application/javascript", body="")
                for u in ("**://sojlcsdrmgqxykokocoj.supabase.co/**", "**://nominatim.openstreetmap.org/**",
                          "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**", "**://dapi.kakao.com/**"):
                    await ctx.route(u, empty_js)
                await ctx.route("**://api.odcloud.kr/**", lambda route: route.fulfill(
                    status=200, content_type="application/json",
                    body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01"}}]})))

            pg = await ctx.new_page()
            pg.set_default_timeout(9000)
            errs = []
            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            await pg.add_init_script("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}")

            for _try in range(6):
                try:
                    await pg.goto(BASE, timeout=25000, wait_until="domcontentloaded")
                    break
                except Exception as e:
                    print("   goto retry:", str(e)[:90])
                    await pg.wait_for_timeout(800)
            await pg.wait_for_timeout(1500)

            # ── A. 정적 ────────────────────────────────────────────────────
            print("[A] 정적 — 버전 · 파일 동기화 · 뒤로가기 코드 · 10개 언어")
            if not NET:
                h1 = hashlib.md5(open(f"{ROOT}/index.html", "rb").read()).hexdigest()
                h2 = hashlib.md5(open(f"{ROOT}/www/index.html", "rb").read()).hexdigest()
                check("index.html = www/index.html (MD5)", h1 == h2, f"{h1} / {h2}")
                src = open(f"{ROOT}/index.html", encoding="utf-8").read()
                check(f"화면 버전 {VER}", f"출근왕 {VER}" in src and f'>{VER} · ☁️' in src, src.count(VER))
                check("옛 버전 표기 v1.3.21 화면에 없음",
                      f"출근왕 v1.3.21" not in src and ">v1.3.21 ·" not in src)
                check("KingBack 설치", "window.KingBack = {" in src and "backInstall();" in src)
                check("센티널 pushState + popstate", "function backArmSentinel" in src and 'addEventListener("popstate"' in src)
                check("화면 이력 기록(backRecordScreen)", "function backRecordScreen" in src)
                check("모달 닫기 매핑(closeHelp 등)",
                      '"helpModal": "closeHelp"' in src or "helpModal: \"closeHelp\"" in src)
                check("두 번 눌러 종료 문구 키", '"back.twice": [' in src)
                pj = json.load(open(f"{ROOT}/package.json"))
                check("package.json 에 @capacitor/app", pj["dependencies"].get("@capacitor/app", "").startswith("^6"),
                      pj["dependencies"])
                cap = json.load(open(f"{ROOT}/capacitor.config.json"))
                check("capacitor App 백버튼 핸들러 켜짐",
                      cap.get("plugins", {}).get("App", {}).get("disableBackButtonHandler") is False, cap.get("plugins"))

            rows = await pg.evaluate("""() => {
              const r = I18N_ROWS['back.twice'];
              return {cols: I18N_COLS, row: r ? r.map(v => String(v || '')) : null,
                      ko: (typeof t === 'function') ? t('back.twice') : '', has: !!window.KingBack};
            }""")
            check("back.twice 10개 언어", isinstance(rows["row"], list) and len(rows["row"]) == 10
                  and all(x.strip() for x in rows["row"]), rows["row"])
            check("한국어 문구 '한 번 더 누르면 종료됩니다'", rows["ko"] == "한 번 더 누르면 종료됩니다", rows["ko"])
            check("KingBack 노출", rows["has"])

            async def boot(user, lang="ko"):
                """앱 상태만 갈아 끼운다(샌드박스 재접속 불안정 회피)."""
                await pg.evaluate("""([u, l]) => {
                    try { localStorage.clear(); } catch (e) {}
                    localStorage.setItem('king_lang', l);
                    if (u) localStorage.setItem('king_user', JSON.stringify(u));
                    try { sessionStorage.setItem('king_intro_seen','1'); } catch (e) {}
                    try { if (KingBack && KingBack.state) { KingBack.state.screens.length = 0; KingBack.state.modals.length = 0; KingBack.state.homeAt = 0; } } catch (e) {}
                    if (typeof applyLang === 'function') applyLang();
                    if (typeof initScreen === 'function') initScreen();
                }""", [user, lang])
                await pg.wait_for_timeout(600)

            async def back():
                """실제 뒤로가기 — history.back() (웹뷰 뒤로가기와 같은 경로)."""
                await pg.evaluate("() => history.back()")
                await pg.wait_for_timeout(420)

            async def state():
                return await pg.evaluate("""() => ({
                    screen: backScreenKey(),
                    screens: KingBack.state.screens.slice(),
                    modals: KingBack.state.modals.slice(),
                    exitAsked: KingBack.state.exitAsked,
                    homeAt: KingBack.state.homeAt,
                    hist: history.length,
                    alive: window.__bootMark || '',
                    toast: (document.getElementById('toastBox') || {}).textContent || '',
                    toastOn: ((document.getElementById('toastBox') || {}).style || {}).display,
                    docW: document.documentElement.scrollWidth
                })""")

            async def mark():
                await pg.evaluate("() => { window.__bootMark = 'B' + Math.random().toString(36).slice(2, 8); }")

            # ── B. 근무자: 홈 → 설정 → 뒤로 = 홈 (페이지 유지) ────────────
            print("[B] 근무자 — 홈 → 설정 → 뒤로 = 홈 (페이지가 닫히지 않음)")
            await boot(WORKER)
            await mark()
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(500)
            s1 = await state()
            check("설정 화면 열림", s1["screen"] == "settings", s1["screen"])
            check("이력 [home, settings]", s1["screens"] == ["home", "settings"], s1["screens"])
            await back()
            s2 = await state()
            check("뒤로 → 홈", s2["screen"] == "home", s2["screen"])
            check("이력 [home]", s2["screens"] == ["home"], s2["screens"])
            check("페이지가 그대로 (리로드 없음)", s2["alive"] and s2["alive"] == s1["alive"], (s1["alive"], s2["alive"]))
            await pg.screenshot(path=f"{OUT}/worker_back_home_360.png")

            # ── C. 여러 단계: 홈 → 사업자 → 설정 → 뒤로 = 사업자 → 뒤로 = 홈 ─
            print("[C] 여러 단계 — 한 번에 한 화면씩 (사업자 → 설정 → 뒤로)")
            await boot(MASTER)
            await mark()
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(500)
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(500)
            s3 = await state()
            check("이력 [home, admin, settings]", s3["screens"] == ["home", "admin", "settings"], s3["screens"])
            await back()
            s4 = await state()
            check("뒤로 1회 → 사업자 화면 (홈 아님)", s4["screen"] == "admin", s4["screen"])
            check("이력 [home, admin]", s4["screens"] == ["home", "admin"], s4["screens"])
            await pg.screenshot(path=f"{OUT}/back_to_admin_360.png")
            await back()
            s5 = await state()
            check("뒤로 2회 → 홈", s5["screen"] == "home", s5["screen"])
            check("이력 [home]", s5["screens"] == ["home"], s5["screens"])

            # ── D. 모달 우선: 팝업이 열려 있으면 팝업만 닫힌다 ──────────────
            print("[D] 팝업 우선 — 도움말·아바타가 열려 있으면 그것만 닫힘")
            await boot(MASTER)
            await mark()
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(500)
            await pg.evaluate("() => openHelp(null, 'home.admin')")
            await pg.wait_for_timeout(400)
            d1 = await state()
            check("도움말 열림", await pg.evaluate("() => isHelpOpen()"), d1["modals"])
            await back()
            d2 = await state()
            check("뒤로 → 도움말만 닫힘", not await pg.evaluate("() => isHelpOpen()"), d2)
            check("화면은 그대로 사업자", d2["screen"] == "admin", d2["screen"])
            check("이력 유지 [home, admin]", d2["screens"] == ["home", "admin"], d2["screens"])
            await back()
            d3 = await state()
            check("한 번 더 → 홈", d3["screen"] == "home", d3["screen"])

            print("[D2] 홈에서 아바타 팝업 → 뒤로는 종료가 아니라 팝업 닫기")
            await boot(WORKER)
            await mark()
            await pg.evaluate("() => openAvatarPicker('home')")
            await pg.wait_for_timeout(400)
            check("아바타 팝업 열림", await pg.evaluate("() => isAvatarPickerOpen()"))
            await back()
            d4 = await state()
            check("뒤로 → 팝업 닫힘", not await pg.evaluate("() => isAvatarPickerOpen()"), d4["modals"])
            check("종료 요청 없음", d4["exitAsked"] == 0, d4["exitAsked"])
            check("화면 홈 유지", d4["screen"] == "home", d4["screen"])

            print("[D3] 질문 모달(askModal) — 뒤로는 '취소'로 닫혀 약속이 정상 종료")
            await boot(WORKER)
            res = await pg.evaluate("""() => { window.__askVal = 'PENDING';
                askDialog({ title: 'test', body: 'x', input: true }).then(v => { window.__askVal = v === null ? 'NULL' : String(v); });
                return new Promise(r => setTimeout(() => r(true), 250)); }""")
            await back()
            d5 = await pg.evaluate("""() => ({open: document.getElementById('askModal').classList.contains('open'), val: window.__askVal})""")
            check("askModal 닫힘", d5["open"] is False, d5)
            check("약속이 null 로 종료(멈춤 없음)", d5["val"] == "NULL", d5["val"])

            # ── E. 첫 화면(홈)에서 두 번 눌러 종료 ───────────────────────
            print("[E] 홈에서 뒤로 두 번 = 종료 (한 번은 안내만)")
            await boot(WORKER)
            await mark()
            e1 = await pg.evaluate("() => KingBack.state.exitAsked")
            await back()
            e2 = await state()
            check("한 번: 안내 토스트", "한 번 더 누르면 종료됩니다" in e2["toast"], e2["toast"])
            check("한 번: 아직 종료 안 함", e2["exitAsked"] == e1, e2["exitAsked"])
            check("한 번: 화면 홈 유지", e2["screen"] == "home", e2["screen"])
            await pg.screenshot(path=f"{OUT}/home_press_once_toast_360.png")
            await back()
            e3 = await state()
            check("두 번: 종료 요청", e3["exitAsked"] == e1 + 1, e3["exitAsked"])
            check("두 번: 웹에서는 페이지가 살아 있음(창닫기 불가)", e3["alive"] == e2["alive"], (e2["alive"], e3["alive"]))
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(500)
            e4 = await state()
            check("종료 뒤에도 앱 정상 동작(설정 열림)", e4["screen"] == "settings", e4["screen"])

            print("[E2] 2초가 지나면 다시 '한 번 더'부터")
            await boot(WORKER)
            await back()
            await pg.wait_for_timeout(2300)
            x1 = await state()
            check("2초 뒤 homeAt 초기화 아님(첫 입력 유지)", x1["homeAt"] > 0, x1["homeAt"])
            base_exit = x1["exitAsked"]
            await back()
            x2 = await state()
            check("2초 뒤 다시 누르면 안내만(종료 아님)", x2["exitAsked"] == base_exit, (base_exit, x2["exitAsked"]))
            check("안내 토스트 다시", "한 번 더" in x2["toast"], x2["toast"])
            await back()
            x3 = await state()
            check("연이어 누르면 종료", x3["exitAsked"] == base_exit + 1, x3["exitAsked"])

            # ── F. history 길이 폭주 없음 (센티널 1칸 유지) ───────────────
            print("[F] 뒤로가기를 여러 번 눌러도 history 가 쌓이지 않는다")
            await boot(WORKER)
            h0 = (await state())["hist"]
            for _ in range(8):
                await back()
            h1 = (await state())["hist"]
            check("history 길이 6 이하 유지", h1 <= 6, (h0, h1))
            check("8회 뒤에도 앱 살아 있음", (await state())["alive"] != "", h1)

            # ── G. 사업자 미승인 계정: 갈 수 없는 화면은 건너뛴다 ─────────
            print("[G] 승인 안 된 사업자 — 뒤로가기가 막히지 않는다")
            await boot({"name": "신청자", "phone": "01012345678", "role": "admin", "kakaoId": "7000001",
                        "adminRequested": True, "nationality": "KR"})
            await mark()
            await pg.evaluate("() => { try { openRole('admin'); } catch(e) {} }")
            await pg.wait_for_timeout(500)
            g1 = await state()
            if g1["modals"]:
                await back()
            await back()
            g2 = await state()
            check("막힌 화면에서도 뒤로가기 동작(모달 닫힘 또는 홈)", g2["screen"] in ("home", "auth"), (g1, g2))
            check("페이지 유지", g2["alive"] != "")

            # ── H. 360px 레이아웃·콘솔 ───────────────────────────────────
            print("[H] 360px 넘침 없음 · 콘솔 에러")
            await boot(WORKER)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(500)
            hh = await state()
            check("360px 가로 넘침 없음", hh["docW"] <= 360, hh["docW"])
            allerrs = [e for e in errs if "Failed to load resource" not in e and "ERR_" not in e]
            check("콘솔·페이지 에러 0", not allerrs, allerrs[:4])
            await pg.screenshot(path=f"{OUT}/worker_home_360.png")

            await ctx.close()
            await browser.close()
    finally:
        if srv:
            srv.terminate()

    print()
    if fails:
        print("FAILED %d:" % len(fails))
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS — 스크린샷:", OUT)


asyncio.run(main())

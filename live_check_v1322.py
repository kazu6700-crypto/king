"""v1.3.22 라이브(GitHub Pages) 확인 — 뒤로가기(화면 뒤로·팝업 닫기·두 번 눌러 종료).

- 라이브 index.html = 로컬 index.html (MD5) · 화면 표기 v1.3.22
- 라이브에서 history.back() 실호출: 홈 → 설정 → 뒤로 = 홈 (페이지 리로드 없음)
- 홈 → 사업자 → 설정 → 뒤로 = 사업자 → 뒤로 = 홈 (한 단계씩)
- 팝업(도움말·아바타) 열림 → 뒤로 = 팝업만 닫힘
- 홈에서 두 번 → 종료 요청 1회, 그 뒤에도 앱 정상
- 스크린숏 → downloads/chulgeunwang-v1322/
"""
import asyncio, hashlib, json, os, re, sys, urllib.request
from urllib.parse import unquote
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1322"
os.makedirs(OUT, exist_ok=True)
LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_PAGE = "https://kazu6700-crypto.github.io/king/"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"
VER = "v1.3.22"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True, "nationality": "KR"}
WORKER = {"name": "박피킹", "phone": "01077778888", "role": "worker", "kakaoId": "8000044",
          "workerType": "일반직", "nationality": "KR", "career": "물류센터 3년, 식품센터 피킹",
          "skill1": "피킹", "skill2": "지게차(리치)", "skill3": "재고관리"}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:280]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


async def main():
    # ── 1. 라이브 파일 = 로컬 파일 ──────────────────────────────
    print("[A] 라이브 배포본 대조")
    live = urllib.request.urlopen(LIVE_HTML + "?t=" + str(os.getpid()), timeout=30).read()
    loc = open(LOCAL, "rb").read()
    m_live, m_loc = hashlib.md5(live).hexdigest(), hashlib.md5(loc).hexdigest()
    check("라이브 MD5 = 로컬 MD5", m_live == m_loc, f"live={m_live} local={m_loc}")
    txt = live.decode("utf-8", "replace")
    check(f"라이브 표기 {VER}", f"출근왕 {VER}" in txt, txt.count("출근왕"))
    check("라이브에 뒤로가기 코드", "function kingBackAction" in txt and "backArmSentinel" in txt)
    check("옛 표기 없음(출근왕 v1.3.21)", "출근왕 v1.3.21" not in txt)
    print("   MD5", m_live, len(live), "bytes")

    async with async_playwright() as p:
        kw = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
        browser = await p.chromium.launch(**kw, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--no-zygote",
            "--renderer-process-limit=1", "--js-flags=--max-old-space-size=256",
            "--disable-features=site-per-process,Translate,BackForwardCache"])
        ctx = await browser.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", device_scale_factor=2)

        async def fake_db(route):
            # 운영 DB 무접촉 — 전부 빈 목록으로 응답
            req = route.request
            if req.method != "GET":
                return await route.fulfill(status=201, content_type="application/json", body="[]")
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake_db)

        async def empty_js(route):
            await route.fulfill(status=200, content_type="application/javascript", body="")
        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, empty_js)
        await ctx.route("**://api.odcloud.kr/**", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01"}}]})))

        pg = await ctx.new_page()
        pg.set_default_timeout(10000)
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        await pg.add_init_script("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}")

        for _ in range(6):
            try:
                await pg.goto(LIVE_PAGE, timeout=30000, wait_until="domcontentloaded")
                break
            except Exception as e:
                print("   goto retry:", str(e)[:90])
                await pg.wait_for_timeout(800)
        await pg.wait_for_timeout(1800)

        async def boot(user):
            await pg.evaluate("""(u) => {
                try { localStorage.clear(); } catch (e) {}
                localStorage.setItem('king_lang', 'ko');
                if (u) localStorage.setItem('king_user', JSON.stringify(u));
                try { sessionStorage.setItem('king_intro_seen', '1'); } catch (e) {}
                try { KingBack.state.screens.length = 0; KingBack.state.modals.length = 0; KingBack.state.homeAt = 0; } catch (e) {}
                if (typeof applyLang === 'function') applyLang();
                if (typeof initScreen === 'function') initScreen();
            }""", user)
            await pg.wait_for_timeout(700)

        async def back():
            await pg.evaluate("() => history.back()")
            await pg.wait_for_timeout(450)

        async def state():
            return await pg.evaluate("""() => ({
                screen: backScreenKey(), screens: KingBack.state.screens.slice(),
                modals: KingBack.state.modals.slice(), exitAsked: KingBack.state.exitAsked,
                hist: history.length, alive: window.__bootMark || '',
                toast: (document.getElementById('toastBox') || {}).textContent || '',
                url: location.href, docW: document.documentElement.scrollWidth })""")

        async def mark():
            await pg.evaluate("() => { window.__bootMark = 'L' + Math.random().toString(36).slice(2, 8); }")

        # ── 2. 홈 → 설정 → 뒤로 = 홈 ─────────────────────────────
        print("[B] 라이브 — 홈 → 설정 → 뒤로 = 홈 (페이지 유지)")
        await boot(WORKER)
        await mark()
        await pg.click("#settingsBtn")
        await pg.wait_for_timeout(600)
        b1 = await state()
        check("설정 화면", b1["screen"] == "settings", b1["screen"])
        await back()
        b2 = await state()
        check("뒤로 → 홈", b2["screen"] == "home", b2["screen"])
        check("페이지 리로드 없음", b2["alive"] == b1["alive"] and b2["alive"] != "", (b1["alive"], b2["alive"]))
        check("주소 그대로", b2["url"].startswith(LIVE_PAGE), b2["url"])
        await pg.screenshot(path=f"{OUT}/live-back-home-360.png")

        # ── 3. 한 단계씩: 홈 → 사업자 → 설정 → 뒤로 ──────────────
        print("[C] 라이브 — 홈 → 사업자 → 설정 → 뒤로 = 사업자 → 뒤로 = 홈")
        await boot(MASTER)
        await mark()
        await pg.evaluate("() => openRole('admin')")
        await pg.wait_for_timeout(600)
        await pg.click("#settingsBtn")
        await pg.wait_for_timeout(600)
        c1 = await state()
        check("이력 [home, admin, settings]", c1["screens"] == ["home", "admin", "settings"], c1["screens"])
        await back()
        c2 = await state()
        check("뒤로 1회 → 사업자", c2["screen"] == "admin", c2["screen"])
        await pg.screenshot(path=f"{OUT}/live-back-to-admin-360.png")
        await back()
        c3 = await state()
        check("뒤로 2회 → 홈", c3["screen"] == "home", c3["screen"])

        # ── 4. 팝업 닫기 ────────────────────────────────────────
        print("[D] 라이브 — 팝업이 열려 있으면 그것만 닫힘")
        await boot(MASTER)
        await mark()
        await pg.evaluate("() => openRole('admin')")
        await pg.wait_for_timeout(600)
        await pg.evaluate("() => openHelp(null, 'home.admin')")
        await pg.wait_for_timeout(500)
        await back()
        d1 = await state()
        check("도움말 닫힘", not await pg.evaluate("() => isHelpOpen()"), d1["modals"])
        check("화면은 사업자 유지", d1["screen"] == "admin", d1["screen"])
        await pg.evaluate("() => openAvatarPicker('home')")
        await pg.wait_for_timeout(400)
        await back()
        d2 = await state()
        check("아바타 팝업 닫힘", not await pg.evaluate("() => isAvatarPickerOpen()"), d2["modals"])
        check("종료 요청 없음", d2["exitAsked"] == 0, d2["exitAsked"])

        # ── 5. 홈에서 두 번 눌러 종료 ───────────────────────────
        print("[E] 라이브 — 홈에서 뒤로 두 번 = 종료 요청")
        await boot(WORKER)
        await mark()
        base = (await state())["exitAsked"]
        await back()
        e1 = await state()
        check("한 번: 안내 토스트", "한 번 더 누르면 종료됩니다" in e1["toast"], e1["toast"])
        check("한 번: 종료 안 함", e1["exitAsked"] == base, e1["exitAsked"])
        await pg.screenshot(path=f"{OUT}/live-home-toast-360.png")
        await back()
        e2 = await state()
        check("두 번: 종료 요청", e2["exitAsked"] == base + 1, e2["exitAsked"])
        await pg.click("#settingsBtn")
        await pg.wait_for_timeout(600)
        e3 = await state()
        check("종료 뒤에도 앱 정상", e3["screen"] == "settings", e3["screen"])

        # ── 6. history 폭주 없음 · 콘솔 ─────────────────────────
        print("[F] 라이브 — history 길이 · 콘솔")
        await boot(WORKER)
        for _ in range(6):
            await back()
        f1 = await state()
        check("history 6 이하", f1["hist"] <= 6, f1["hist"])
        bad = [e for e in errs if "Failed to load resource" not in e and "ERR_" not in e]
        check("콘솔·페이지 에러 0", not bad, bad[:4])
        await ctx.close()
        await browser.close()

    print()
    if fails:
        print("FAILED %d:" % len(fails))
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS — 스크린샷:", OUT)


asyncio.run(main())

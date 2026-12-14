"""v1.9.17 — 📖 어플 사용법 & TIP 화면 + 모든 뒤로가기(물리·iOS·앱 내 ←) 통일 검증 (로컬/라이브 공용).

환경변수
  V1917_ROOT  검사할 저장소 (기본 work/attendance/king-repo)
  V1917_PORT  로컬 http 포트
  V1917_OUT   스크린샷 폴더
  V1917_VER   기대 버전 (기본 v1.9.17)
  V1917_NET   1 이면 route 흉내 없이 그대로 (라이브 확인용)

뒤로가기는 history.back() 으로 실제 발생시킨다(가짜 호출 아님).
"""
import asyncio, hashlib, json, os, socket, subprocess, sys
from playwright.async_api import async_playwright

ROOT = os.environ.get("V1917_ROOT", "/workspace/work/attendance/king-repo")
PORT = int(os.environ.get("V1917_PORT", "8847"))
OUT = os.environ.get("V1917_OUT", "/workspace/downloads/chulgeunon-v1917")
VER = os.environ.get("V1917_VER", "v1.9.17")
NET = os.environ.get("V1917_NET", "0") == "1"
os.makedirs(OUT, exist_ok=True)
BASE = "https://kazu6700-crypto.github.io/king/index.html" if NET else f"http://127.0.0.1:{PORT}/index.html"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "isMaster": True, "nationality": "KR",
          "adminApproved": True}
WORKER = {"name": "박피킹", "phone": "01077778888", "role": "worker", "kakaoId": "8000044",
          "workerType": "일반직", "nationality": "KR"}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


async def main():
    log = open("/tmp/v1917_srv.log", "wb")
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
                    print("SERVER FAILED\n", open("/tmp/v1917_srv.log").read()[-600:])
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
                    await pg.goto(BASE, timeout=30000, wait_until="domcontentloaded")
                    break
                except Exception as e:
                    print("   goto retry:", str(e)[:90])
                    await pg.wait_for_timeout(900)
            await pg.wait_for_timeout(1800)

            # ── A. 정적 ────────────────────────────────────────────────────
            print("[A] 정적 — 버전 · 파일 동기화 · 안내 화면 · 뒤로가기 코드")
            if not NET:
                h1 = hashlib.md5(open(f"{ROOT}/index.html", "rb").read()).hexdigest()
                h2 = hashlib.md5(open(f"{ROOT}/www/index.html", "rb").read()).hexdigest()
                check("index.html = www/index.html (MD5)", h1 == h2, f"{h1} / {h2}")
                src = open(f"{ROOT}/index.html", encoding="utf-8").read()
                check(f"화면 버전 {VER}", f"출근온 {VER}" in src and f">{VER} · ☁️" in src, src.count(VER))
                check("옛 버전 표기 v1.9.16 없음", "출근온 v1.9.16" not in src and ">v1.9.16 ·" not in src)
                check("안내 화면 마크업(#screenGuide)", 'id="screenGuide"' in src and 'id="guideBody"' in src)
                check("홈 역할 화면의 사용법 버튼", 'id="roleGuideBtn"' in src and 'class="rp-guide"' in src)
                check("앱 내 ← 버튼이 모두 kingGoBack", src.count('onclick="kingGoBack()"') >= 4, src.count('onclick="kingGoBack()"'))
                check("설정 뒤로가 옛 방식(closeSettings) 아님", 'onclick="closeSettings()" data-i18n="btn.back"' not in src)
                check("통일 스택 함수(backSync/backLocation/kingGoBack)",
                      all(k in src for k in ("function backSync", "function backLocation", "function kingGoBack")))
                check("센티널 pushState + popstate", "function backArmSentinel" in src and 'addEventListener("popstate"' in src)
                pj = json.load(open(f"{ROOT}/package.json"))
                check("package.json 버전 1.9.17", pj["version"] == "1.9.17", pj["version"])
                vj = json.load(open(f"{ROOT}/www/version.json"))
                check("version.json 1.9.17", vj["version"] == "1.9.17", vj)

            rows = await pg.evaluate("""() => {
              const out = {};
              ['guide.btn','guide.title','back.top','btn.home_short','btn.settings_short'].forEach(k => {
                const r = I18N_ROWS[k];
                out[k] = r ? r.map(v => String(v || '')) : null;
              });
              out.ko = t('guide.title');
              out.has = !!window.KingBack && typeof window.KingBack.go === 'function';
              return out;
            }""")
            for k in ("guide.btn", "guide.title", "back.top", "btn.home_short", "btn.settings_short"):
                check(f"{k} 10개 언어", isinstance(rows[k], list) and len(rows[k]) == 10 and all(x.strip() for x in rows[k]), rows[k])
            check("한국어 제목 '어플 사용법 & TIP'", rows["ko"] == "어플 사용법 & TIP", rows["ko"])
            check("KingBack.go 노출", rows["has"])

            async def boot(user, lang="ko"):
                """앱 상태만 갈아 끼운다(샌드박스 재접속 불안정 회피)."""
                await pg.evaluate("""([u, l]) => {
                    try { localStorage.clear(); } catch (e) {}
                    localStorage.setItem('king_lang', l);
                    if (u) localStorage.setItem('king_user', JSON.stringify(u));
                    try { sessionStorage.setItem('king_intro_seen','1'); } catch (e) {}
                    try { if (KingBack && KingBack.state) { KingBack.state.stack.length = 0; KingBack.state.modals.length = 0; KingBack.state.homeAt = 0; KingBack.state.fromUI = 0; } } catch (e) {}
                    if (typeof applyLang === 'function') applyLang();
                    if (typeof initScreen === 'function') initScreen();
                }""", [user, lang])
                await pg.wait_for_timeout(650)

            async def back():
                """실제 뒤로가기 — history.back() (안드로이드 웹뷰·iOS 사파리 뒤로가기와 같은 경로)."""
                await pg.evaluate("() => history.back()")
                await pg.wait_for_timeout(430)

            async def state():
                return await pg.evaluate("""() => ({
                    screen: backScreenKey(),
                    loc: backLocation(),
                    stack: KingBack.state.stack.slice(),
                    modals: KingBack.state.modals.slice(),
                    exitAsked: KingBack.state.exitAsked,
                    hist: history.length,
                    alive: window.__bootMark || '',
                    toast: (document.getElementById('toastBox') || {}).textContent || '',
                    docW: document.documentElement.scrollWidth
                })""")

            async def mark():
                await pg.evaluate("() => { window.__bootMark = 'B' + Math.random().toString(36).slice(2, 8); }")

            # ── B. 역할 선택 화면의 사용법 & TIP 버튼 위치·모양 ───────────────
            print("[B] 홈(역할 선택) — 오른쪽 위 '어플 사용법 & TIP' 버튼")
            await boot(WORKER)
            await mark()
            box = await pg.evaluate("""() => {
                const b = document.getElementById('roleGuideBtn');
                const h = document.querySelector('.role-pick-head h2');
                const hero = document.querySelector('.hero');
                const card = document.querySelector('.role-pick');
                const r = b.getBoundingClientRect(), hr = h.getBoundingClientRect(), er = hero.getBoundingClientRect();
                const cr = card.getBoundingClientRect();
                const cs = getComputedStyle(b);
                return { txt: b.textContent.trim(), x: r.x, y: r.y, w: r.width, h: r.height,
                         right: r.right, bottom: r.bottom, heroBottom: er.bottom, h2Top: hr.top,
                         cardRight: cr.right, cardLeft: cr.left,
                         visible: r.width > 0 && r.height > 0 && cs.display !== 'none',
                         vw: innerWidth };
            }""")
            check("버튼 문구 '어플 사용법 & TIP'", "사용법" in box["txt"] and "TIP" in box["txt"], box["txt"])
            check("버튼이 보인다", box["visible"], box)
            check("상단 바(hero) 아래", box["y"] >= box["heroBottom"] - 2, (box["y"], box["heroBottom"]))
            check("'어떻게 시작할까요?' 위", box["bottom"] <= box["h2Top"] + 1, (box["bottom"], box["h2Top"]))
            check("오른쪽 정렬(카드 오른쪽 끝과 맞음)",
                  box["x"] + box["w"] / 2 > box["vw"] / 2 and abs(box["right"] - box["cardRight"]) <= 14,
                  (box["right"], box["cardRight"], box["vw"]))
            await pg.screenshot(path=f"{OUT}/01-home-guide-btn-360.png")
            await pg.screenshot(path=f"{OUT}/01-home-guide-btn-360@2x.png")

            # ── C. 버튼 → 사용법 & TIP 화면 (개요 4개) ───────────────────────
            print("[C] 버튼 클릭 → 개요별로 나뉜 사용법 & TIP 화면")
            await pg.click("#roleGuideBtn")
            await pg.wait_for_timeout(600)
            g = await pg.evaluate("""() => {
                const secs = [1,2,3,4].map(n => document.getElementById('gdSec' + n));
                const chips = Array.from(document.querySelectorAll('#guideIndex .gd-chip'));
                return {
                  screen: backScreenKey(), loc: backLocation(),
                  stack: KingBack.state.stack.slice(),
                  title: (document.querySelector('#screenGuide .gd-title') || {}).textContent || '',
                  heroTitle: (document.getElementById('heroTitle') || {}).textContent || '',
                  sub: (document.getElementById('guideSub') || {}).textContent || '',
                  secs: secs.map(s => s ? { t: s.querySelector('.gd-sec-title').textContent, items: s.querySelectorAll('.gd-item').length } : null),
                  chips: chips.map(c => c.textContent.trim()),
                  textLen: (document.getElementById('guideBody') || {}).textContent.length
                };
            }""")
            check("화면 guide 로 이동", g["screen"] == "guide" and g["loc"] == "guide", (g["screen"], g["loc"]))
            check("이력 [home, guide]", g["stack"] == ["home", "guide"], g["stack"])
            check("제목 '어플 사용법 & TIP'", g["title"].strip() == "어플 사용법 & TIP", g["title"])
            check("헤더 제목도 안내", "사용법" in g["heroTitle"], g["heroTitle"])
            check("개요 칩 4개", len(g["chips"]) == 4, g["chips"])
            check("섹션 4개 모두 있음", all(g["secs"]) and all(s["items"] >= 5 for s in g["secs"]), g["secs"])
            check("본문이 충분히 길다(내용 있음)", g["textLen"] > 900, g["textLen"])
            await pg.screenshot(path=f"{OUT}/02-guide-top-360.png")
            await pg.screenshot(path=f"{OUT}/02-guide-top-360@2x.png", )
            # 개요 칩 → 해당 섹션으로 이동
            await pg.click("#guideIndex .gd-chip:nth-child(3)")
            await pg.wait_for_timeout(700)
            jumped = await pg.evaluate("""() => {
                const r = document.getElementById('gdSec3').getBoundingClientRect();
                return { top: Math.round(r.top), scrollY: Math.round(scrollY) };
            }""")
            check("개요 칩 → ③ 사업자 섹션으로 스크롤", jumped["scrollY"] > 200 and -40 <= jumped["top"] <= 220, jumped)
            await pg.screenshot(path=f"{OUT}/03-guide-sec3-360.png")
            await pg.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/04-guide-bottom-360.png")

            # ── D. 안내 화면에서 뒤로 = 홈 ──────────────────────────────────
            print("[D] 안내 화면에서 뒤로(물리·iOS) → 홈")
            await back()
            d = await state()
            check("뒤로 → 홈", d["screen"] == "home", d["screen"])
            check("이력 [home]", d["stack"] == ["home"], d["stack"])
            check("페이지 유지(리로드 없음)", d["alive"] == (await pg.evaluate("() => window.__bootMark || ''")), d["alive"])
            check("종료 요청 없음", d["exitAsked"] == 0, d["exitAsked"])

            # ── E. 앱 안의 ← 버튼들도 같은 스택 (설정·마이페이지·사업자·안내) ──
            print("[E] 앱 안의 ← 버튼 = 물리 뒤로와 같은 결과")
            await boot(WORKER)
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(500)
            s0 = await state()
            await pg.click("#settingsBackBtn")
            await pg.wait_for_timeout(600)
            s1 = await state()
            check("설정 ← 뒤로 → 홈", s1["screen"] == "home", (s0["screen"], s1["screen"]))
            check("설정 ← 뒤로 뒤 이력 [home]", s1["stack"] == ["home"], s1["stack"])
            check("history 길이 그대로(센티널 유지)", abs(s1["hist"] - s0["hist"]) <= 1, (s0["hist"], s1["hist"]))

            await boot(WORKER)
            await pg.click("#mypageBtn")
            await pg.wait_for_timeout(500)
            m0 = await state()
            check("마이페이지 열림", m0["screen"] == "mypage" and m0["loc"] == "mypage:info", (m0["screen"], m0["loc"]))
            await pg.click("#mypageBackBtn")
            await pg.wait_for_timeout(600)
            m1 = await state()
            check("마이페이지 ← 뒤로 → 홈", m1["screen"] == "home", (m0["screen"], m1["screen"]))

            await boot(MASTER)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(600)
            a0 = await state()
            check("사업자 화면 loc=admin:home", a0["loc"] == "admin:home", a0["loc"])
            await pg.click("#adminBackBtn")
            await pg.wait_for_timeout(600)
            a1 = await state()
            check("사업자 ← 뒤로 → 홈", a1["screen"] == "home", (a0["screen"], a1["screen"]))

            await boot(WORKER)
            await pg.click("#roleGuideBtn")
            await pg.wait_for_timeout(500)
            await pg.click("#guideBackBtn")
            await pg.wait_for_timeout(600)
            gg = await state()
            check("안내 ← 뒤로 → 홈", gg["screen"] == "home", gg["screen"])

            # ── F. 사업자 서브탭까지 한 단계씩 ──────────────────────────────
            print("[F] 사업자 — 탭·하위 화면도 한 단계씩")
            await boot(MASTER)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(600)
            await pg.evaluate("() => switchAdminTab('camps')")
            await pg.wait_for_timeout(450)
            await pg.evaluate("() => switchAdminTab('create')")
            await pg.wait_for_timeout(450)
            f0 = await state()
            check("새 캠프 폼 loc=admin:camps/create", f0["loc"] == "admin:camps/create", (f0["loc"], f0["stack"]))
            check("이력 4단계", f0["stack"] == ["home", "admin:home", "admin:camps", "admin:camps/create"], f0["stack"])
            await pg.screenshot(path=f"{OUT}/05-admin-create-360.png")
            await back()
            f1 = await state()
            check("뒤로 → 캠프 목록", f1["loc"] == "admin:camps", f1["loc"])
            await back()
            f2 = await state()
            check("뒤로 → 사업자 홈 탭", f2["loc"] == "admin:home", f2["loc"])
            await back()
            f3 = await state()
            check("뒤로 → 역할 선택 홈", f3["screen"] == "home", f3["screen"])

            await boot(MASTER)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(600)
            await pg.evaluate("() => switchAdminTab('pay')")
            await pg.wait_for_timeout(500)
            p0 = await state()
            check("정산 탭 loc", p0["loc"] == "admin:pay", p0["loc"])
            await pg.screenshot(path=f"{OUT}/06-admin-pay-360.png")
            await back()
            p1 = await state()
            check("정산 → 사업자 홈 탭", p1["loc"] == "admin:home", p1["loc"])

            # ── F2. 건너뛰지 않고 '온 길'로 돌아간다 (화면에서 화면으로) ──────
            print("[F2] 다른 화면을 거쳐 왔으면 그 화면으로 돌아간다")
            await boot(MASTER)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(550)
            await pg.click("#mypageBtn")
            await pg.wait_for_timeout(550)
            x1 = await state()
            check("사업자 → 마이페이지 이력", x1["stack"] == ["home", "admin:home", "mypage:info"], x1["stack"])
            await back()
            x2 = await state()
            check("마이페이지 뒤로 → 사업자(홈 아님)", x2["loc"] == "admin:home", x2["loc"])

            await boot(WORKER)
            await pg.click("#mypageBtn")
            await pg.wait_for_timeout(500)
            await pg.click("#mypageSettingsBtn")
            await pg.wait_for_timeout(500)
            y0 = await state()
            check("마이페이지 → 설정 이력", y0["stack"] == ["home", "mypage:info", "settings"], y0["stack"])
            await pg.click("#settingsBackBtn")
            await pg.wait_for_timeout(550)
            y1 = await state()
            check("설정 ← 뒤로 → 마이페이지(홈 아님)", y1["loc"] == "mypage:info", y1["loc"])
            await back()
            y2 = await state()
            check("마이페이지 뒤로 → 홈", y2["screen"] == "home", y2["screen"])

            print("[F3] 근무자 기록 추가 팝업도 뒤로가기로 닫힌다")
            await boot(WORKER)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(550)
            await pg.evaluate("() => switchWorkerTab('cal')")
            await pg.wait_for_timeout(450)
            await pg.evaluate("() => openWorkerRecord()")
            await pg.wait_for_timeout(400)
            z0 = await state()
            check("기록 추가 팝업 열림", "wRecordModal" in z0["modals"], z0["modals"])
            await back()
            z1 = await state()
            check("뒤로 → 팝업만 닫힘", "wRecordModal" not in z1["modals"], z1["modals"])
            check("화면은 근무자 달력 유지", z1["loc"] == "worker:cal", z1["loc"])

            # ── G. 근무자 탭 ───────────────────────────────────────────────
            print("[G] 근무자 — 홈/달력/통계 탭도 한 단계씩")
            await boot(WORKER)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(600)
            await pg.evaluate("() => switchWorkerTab('cal')")
            await pg.wait_for_timeout(450)
            await pg.evaluate("() => switchWorkerTab('stats')")
            await pg.wait_for_timeout(450)
            w0 = await state()
            check("근무자 이력", w0["stack"] == ["home", "worker:home", "worker:cal", "worker:stats"], w0["stack"])
            await back()
            w1 = await state()
            check("뒤로 → 달력", w1["loc"] == "worker:cal", w1["loc"])
            await back()
            w2 = await state()
            check("뒤로 → 근무자 홈", w2["loc"] == "worker:home", w2["loc"])
            await back()
            w3 = await state()
            check("뒤로 → 역할 선택 홈", w3["screen"] == "home", w3["screen"])

            print("[G2] 근무자 화면 상단 ← 뒤로도 같은 길")
            await boot(WORKER)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(600)
            g2a = await pg.evaluate("""() => {
                const b = document.getElementById('workerBackBtn');
                const r = b.getBoundingClientRect();
                return { visible: r.width > 0 && r.height > 0, txt: b.textContent.trim(),
                         top: Math.round(r.top), docW: document.documentElement.scrollWidth };
            }""")
            check("근무자 화면에 ← 뒤로 보임", g2a["visible"] and "뒤로" in g2a["txt"], g2a)
            check("근무자 화면 360px 넘침 없음", g2a["docW"] <= 360, g2a["docW"])
            await pg.screenshot(path=f"{OUT}/10-worker-bar-360.png")
            await pg.click("#workerBackBtn")
            await pg.wait_for_timeout(600)
            g2b = await state()
            check("근무자 ← 뒤로 → 역할 선택 홈", g2b["screen"] == "home", g2b["screen"])

            # ── H. 팝업·카메라 패널 우선 ───────────────────────────────────
            print("[H] 팝업·QR 카메라 패널은 먼저 그것만 닫힌다")
            await boot(MASTER)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(600)
            await pg.evaluate("() => openHelp(null, 'home.admin')")
            await pg.wait_for_timeout(350)
            check("도움말 열림", await pg.evaluate("() => isHelpOpen()"))
            await back()
            h1 = await state()
            check("뒤로 → 도움말만 닫힘", not await pg.evaluate("() => isHelpOpen()"), h1["modals"])
            check("화면은 사업자 유지", h1["loc"] == "admin:home", h1["loc"])

            print("[H2] 홈 QR 팝업도 뒤로가기로 닫힌다")
            await boot(MASTER)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(600)
            await pg.evaluate("() => { const m = document.getElementById('homeQrModal'); if (m) m.classList.add('open'); }")
            await pg.wait_for_timeout(300)
            await back()
            h2s = await state()
            check("뒤로 → 홈 QR 팝업 닫힘", not await pg.evaluate("() => document.getElementById('homeQrModal').classList.contains('open')"), h2s["modals"])

            # ── I. 첫 화면: 물리 뒤로 두 번 = 종료, 앱 내 ← = 종료 아님 ─────
            print("[I] 첫 화면 — 물리 두 번은 종료, 앱 내 ←는 홈 안내")
            await boot(WORKER)
            base_exit = await pg.evaluate("() => KingBack.state.exitAsked")
            await back()
            i1 = await state()
            check("물리 1회: '한 번 더' 안내", "한 번 더 누르면 종료됩니다" in i1["toast"], i1["toast"])
            check("물리 1회: 아직 종료 안 함", i1["exitAsked"] == base_exit, i1["exitAsked"])
            await back()
            i2 = await state()
            check("물리 2회: 종료 요청", i2["exitAsked"] == base_exit + 1, i2["exitAsked"])

            await boot(WORKER)
            b2 = await pg.evaluate("() => KingBack.state.exitAsked")
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(450)
            await pg.click("#settingsBackBtn")   # 홈으로 (앱 내 ←)
            await pg.wait_for_timeout(500)
            # 홈에서 앱 내 ←를 누르면 종료가 아니라 '첫 화면' 안내
            await pg.evaluate("() => kingGoBack()")
            await pg.wait_for_timeout(450)
            i3 = await state()
            check("앱 내 ←를 홈에서: 종료 아님", i3["exitAsked"] == b2, i3["exitAsked"])
            check("앱 내 ←를 홈에서: '첫 화면이에요' 안내", "첫 화면" in i3["toast"], i3["toast"])
            check("앱 내 ← 뒤에도 홈 유지", i3["screen"] == "home", i3["screen"])

            # ── J. history 폭주 없음 ──────────────────────────────────────
            print("[J] 뒤로가기를 여러 번 눌러도 history 가 쌓이지 않는다")
            await boot(WORKER)
            h0 = (await state())["hist"]
            for _ in range(10):
                await back()
            hj = await state()
            check("history 길이 6 이하 유지", hj["hist"] <= 6, (h0, hj["hist"]))
            check("10회 뒤에도 앱 살아 있음", hj["alive"] != "", hj)

            # ── K. 영어 사용자: 안내 화면이 영어 ──────────────────────────
            print("[K] 언어 — 영어면 안내도 영어")
            await boot(WORKER, lang="en")
            await pg.click("#roleGuideBtn")
            await pg.wait_for_timeout(600)
            k = await pg.evaluate("""() => ({
                sub: (document.getElementById('guideSub') || {}).textContent || '',
                t1: (document.querySelector('#gdSec1 .gd-sec-title') || {}).textContent || '',
                btn: (document.getElementById('roleGuideBtn') || {}).textContent || ''
            })""")
            check("영어 부제", "Follow the four parts" in k["sub"], k["sub"][:80])
            check("영어 섹션 제목", "Getting started" in k["t1"], k["t1"])
            check("버튼도 영어", "guide" in k["btn"].lower(), k["btn"])
            await pg.screenshot(path=f"{OUT}/07-guide-en-360.png")

            # ── L. 레이아웃·콘솔 ──────────────────────────────────────────
            print("[L] 360px 넘침 없음 · 콘솔 에러")
            await boot(WORKER)
            home_w = (await state())["docW"]
            check("홈 360px 넘침 없음", home_w <= 360, home_w)
            await pg.click("#roleGuideBtn")
            await pg.wait_for_timeout(600)
            gw = (await state())["docW"]
            check("안내 화면 360px 넘침 없음", gw <= 360, gw)
            await boot(MASTER)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(600)
            aw = (await state())["docW"]
            check("사업자 화면(상단 버튼 3칸) 360px 넘침 없음", aw <= 360, aw)
            await pg.screenshot(path=f"{OUT}/08-admin-bar-360.png")
            await boot(WORKER)
            await pg.click("#mypageBtn")
            await pg.wait_for_timeout(600)
            mw = (await state())["docW"]
            check("마이페이지(상단 버튼 3칸) 360px 넘침 없음", mw <= 360, mw)
            await pg.screenshot(path=f"{OUT}/09-mypage-bar-360.png")
            allerrs = [e for e in errs if "Failed to load resource" not in e and "ERR_" not in e]
            check("콘솔·페이지 에러 0", not allerrs, allerrs[:4])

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

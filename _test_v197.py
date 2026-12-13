"""v1.9.7 — 가입 화면 성별 선택(필수) · 고른 성별 캐릭터 미리보기 · 가입 직후 캐릭터 반영 실측.

사용:  python3 _test_v197.py <base_url> <out_dir>
  예) python3 _test_v197.py http://127.0.0.1:8899/ /workspace/downloads/chulgeunon-v197/_local
      python3 _test_v197.py https://kazu6700-crypto.github.io/king/ /workspace/downloads/chulgeunon-v197
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://kazu6700-crypto.github.io/king/").rstrip("/") + "/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v197"

RESULT = {"base": BASE, "checks": {}, "shots": []}


def chk(name, ok, detail=None):
    RESULT["checks"][name] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name + ((" · " + str(detail)) if detail is not None else ""), flush=True)


async def shot(pg, name, full=False, clip_sel=None):
    path = os.path.join(OUT, name + ".png")
    if clip_sel:
        el = await pg.query_selector(clip_sel)
        if el:
            await el.screenshot(path=path)
            RESULT["shots"].append(path)
            return path
    await pg.screenshot(path=path, full_page=full)
    RESULT["shots"].append(path)
    return path


async def boot(pg):
    """인증을 마친 것처럼 가입 입력란을 연다 (실제 카카오 왕복 없이 화면만)."""
    await pg.evaluate("""() => {
        window.syncAll = async () => {};
        window.syncSince = async () => {};
        window.dbSaveUser = async () => true;
        window.dbLoadUser = async () => null;
        sessionStorage.setItem('king_intro_seen', '1');
        localStorage.removeItem('king_user');
        try { finishIntro(); } catch (e) {}
        kakaoSession = { kakaoId: 'k-test-197' };
        try { initScreen(); } catch (e) {}
        try { openSignupDetail(); } catch (e) {}
        try { pickSignupRole('worker'); } catch (e) {}
        try { paintGenderSegs(); } catch (e) {}
    }""")
    await pg.wait_for_timeout(600)


async def signup_fields(pg, name, phone, birth):
    await pg.evaluate("""(a) => {
        document.getElementById('authName').value = a.name;
        document.getElementById('authPhone').value = a.phone;
        document.getElementById('authBirth').value = a.birth;
        const nat = document.getElementById('authNat');
        nat.value = 'KR'; if (nat.selectedIndex <= 0) nat.selectedIndex = 1;
        document.getElementById('agreePrivacy').checked = true;
        document.getElementById('agreeExpose').checked = true;
        pendingFaceDescriptor = Array.from({length: 128}, (_, i) => ((i % 7) - 3) / 100);
        pendingFaceAt = new Date().toISOString();
    }""", {"name": name, "phone": phone, "birth": birth})
    await pg.wait_for_timeout(150)


async def state(pg):
    return await pg.evaluate("""() => {
        const q = s => document.querySelector(s);
        const home = q('#homeCharImg'), w = q('#wCharImg'), setF = q('#setGenderF'), setM = q('#setGenderM');
        const u = (() => { try { return JSON.parse(localStorage.getItem('king_user') || 'null'); } catch (e) { return null; } })();
        return {
            ver: (q('.intro-ver') || {}).textContent,
            build: window.APP_BUILD,
            genderSel: (typeof authGenderSel === 'string') ? authGenderSel : 'n/a',
            touched: (typeof authGenderTouched === 'boolean') ? authGenderTouched : null,
            pickM: !!(q('#authGenderM') || {}).classList && q('#authGenderM').classList.contains('on'),
            pickF: !!(q('#authGenderF') || {}).classList && q('#authGenderF').classList.contains('on'),
            note: (q('#authGenderNote') || {}).textContent || '',
            previewM: ((q('#authGenderM .gnd-thumb') || {}).getAttribute ? q('#authGenderM .gnd-thumb').getAttribute('src') : ''),
            previewF: ((q('#authGenderF .gnd-thumb') || {}).getAttribute ? q('#authGenderF .gnd-thumb').getAttribute('src') : ''),
            genderFieldShown: !!q('#authGenderField') && getComputedStyle(q('#authGenderField')).display !== 'none',
            workerGroupShown: !!q('#workerTypeGroup') && getComputedStyle(q('#workerTypeGroup')).display !== 'none',
            toast: (q('#toastBox') || {}).textContent || '',
            userGender: u && u.gender, userName: u && u.name, userRole: u && u.role,
            homeImg: home ? (home.getAttribute('src') || '') : '',
            workerImg: w ? (w.getAttribute('src') || '') : '',
            avatarThumbs: Array.from(document.querySelectorAll('#avatarPickerModal .ap-thumb')).map(i => i.getAttribute('src') || '').slice(0, 3),
            avatarOpen: !!q('#avatarPickerModal') && q('#avatarPickerModal').classList.contains('open'),
            setOnF: setF ? setF.classList.contains('on') : null,
            setOnM: setM ? setM.classList.contains('on') : null,
            battleGender: (window.Battle && typeof Battle.genderNow === 'function') ? Battle.genderNow() : null,
            screenHome: (q('#screenHome') || {}).style ? q('#screenHome').style.display : '',
            formLeft: ['authName','authPhone','authBirth'].map(id => ((document.getElementById(id)||{}).value||'')).filter(Boolean),
            overflowX: document.documentElement.scrollWidth
        };
    }""")


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                       "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**",
                        lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
        errs = []
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        await pg.goto(BASE + "index.html?t=197", wait_until="load")
        await pg.wait_for_timeout(1600)
        await pg.wait_for_function("() => typeof pickAuthGender === 'function'")

        # ── 1. 가입 화면: 성별 미선택 상태 ────────────────────────────
        await boot(pg)
        st = await state(pg)
        chk("버전 v1.9.7", st["ver"] == "v1.9.7" and str(st["build"]).startswith("1.9.7"), f"{st['ver']} / {st['build']}")
        chk("미선택: 둘 다 안 눌림", not st["pickM"] and not st["pickF"], f"M={st['pickM']} F={st['pickF']} sel='{st['genderSel']}'")
        chk("미선택: 안내 문구", "성별을 골라" in st["note"], st["note"])
        chk("사업자/근무자 공통 위치(근무자 탭)", st["genderFieldShown"] and st["workerGroupShown"], st["genderFieldShown"])
        await pg.evaluate("() => document.getElementById('authGenderField').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "01_gender_unselected")

        # ── 2. 미선택 가입 차단 ─────────────────────────────────────
        await signup_fields(pg, "김하늘", "010-2846-7391", "900115")
        await pg.click("#authSubmitBtn")
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("미선택 가입 차단 토스트", "성별을 선택해 주세요" in st["toast"], st["toast"])
        chk("미선택 가입 차단: 계정 저장 안 됨", st["userGender"] is None, st["userGender"])
        await shot(pg, "02_blocked_toast")

        # ── 3. 여성 선택 → 미리보기 ─────────────────────────────────
        await pg.click("#authGenderF")
        await pg.wait_for_timeout(2600)
        st = await state(pg)
        chk("여성 선택 표시", st["pickF"] and not st["pickM"], f"F={st['pickF']}")
        chk("여성 선택 안내", "여성 캐릭터로 시작" in st["note"], st["note"])
        chk("여성 미리보기 이미지", "f_1.jpg" in st["previewF"] and "m_1.jpg" in st["previewM"], st["previewF"])
        await shot(pg, "03_pick_female")

        # ── 4. 여성으로 가입 → 홈·카드·설정 반영 ────────────────────
        await pg.click("#authSubmitBtn")
        await pg.wait_for_timeout(2400)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1800)
        st = await state(pg)
        chk("가입 완료 user.gender=F", st["userGender"] == "F" and st["userName"] == "김하늘", f"{st['userName']}/{st['userGender']}")
        chk("근무자 홈 캐릭터 f_1.jpg", "chars/f_1.jpg" in st["workerImg"], st["workerImg"])
        chk("설정 성별 '여성' 활성", st["setOnF"] is True and st["setOnM"] is False, f"F={st['setOnF']} M={st['setOnM']}")
        chk("홈 배너 성별 F", st["battleGender"] == "F", st["battleGender"])
        await shot(pg, "04_home_female", full=False)

        await pg.evaluate("() => { try { openAvatarPicker('w'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("아바타 목록도 여성 그림", st["avatarOpen"] and len(st["avatarThumbs"]) > 0 and all("chars/f_" in x for x in st["avatarThumbs"]), st["avatarThumbs"])
        await shot(pg, "05_avatar_female")
        await pg.evaluate("() => { try { closeAvatarPicker(); } catch (e) {} }")
        await pg.wait_for_timeout(500)

        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        await pg.evaluate("() => { const c = document.getElementById('setGenderCard'); if (c) c.scrollIntoView({block:'center'}); }")
        await pg.wait_for_timeout(300)
        await shot(pg, "06_settings_female")
        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(400)

        # ── 5. 로그아웃 → 성별 선택 초기화 ──────────────────────────
        await pg.evaluate("() => { try { goHome(); } catch (e) {} }")
        await pg.wait_for_timeout(300)
        await pg.evaluate("() => { try { logout(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("로그아웃 후 선택 초기화", st["genderSel"] == "" and not st["pickM"] and not st["pickF"], f"sel='{st['genderSel']}'")
        chk("로그아웃 후 안내 초기 문구", "성별을 골라" in st["note"], st["note"])
        chk("로그아웃 후 가입 입력란 비움", st["formLeft"] == [], st["formLeft"])
        await pg.evaluate("() => { kakaoSession = { kakaoId: 'k-test-197b' }; initScreen(); openSignupDetail(); pickSignupRole('worker'); }")
        await pg.wait_for_timeout(600)
        await pg.evaluate("() => document.getElementById('authGenderField').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "07_after_logout_reset")

        # ── 6. 남성 가입 ────────────────────────────────────────────
        await signup_fields(pg, "박하람", "010-5937-2764", "880203")
        await pg.click("#authGenderM")
        await pg.wait_for_timeout(2600)
        st = await state(pg)
        chk("남성 선택 표시", st["pickM"] and not st["pickF"], f"M={st['pickM']}")
        chk("남성 선택 안내", "남성 캐릭터로 시작" in st["note"], st["note"])
        await shot(pg, "08_pick_male")
        await pg.click("#authSubmitBtn")
        await pg.wait_for_timeout(2400)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1800)
        st = await state(pg)
        chk("가입 완료 user.gender=M", st["userGender"] == "M", st["userGender"])
        chk("근무자 홈 캐릭터 m_1.jpg", "chars/m_1.jpg" in st["workerImg"], st["workerImg"])
        chk("설정 성별 '남성' 활성", st["setOnM"] is True and st["setOnF"] is False, f"M={st['setOnM']}")
        chk("홈 배너 성별 M", st["battleGender"] == "M", st["battleGender"])
        await shot(pg, "09_home_male")

        # ── 7. 사업자 가입 탭에서도 성별 선택이 보인다 ───────────────
        await pg.evaluate("() => { try { logout(); } catch (e) {} }")
        await pg.wait_for_timeout(600)
        await pg.evaluate("() => { kakaoSession = { kakaoId: 'k-test-197c' }; initScreen(); openSignupDetail(); pickSignupRole('admin'); }")
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("사업자 탭: 성별 UI 보임", st["genderFieldShown"], st["genderFieldShown"])
        chk("사업자 탭: 근무자 필드 숨김", st["workerGroupShown"] is False, st["workerGroupShown"])
        chk("사업자 탭: 성별 미선택", not st["pickM"] and not st["pickF"], f"sel='{st['genderSel']}'")
        await pg.evaluate("() => document.getElementById('authGenderField').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "10_admin_gender")
        await pg.evaluate("() => { pickAuthGender('F'); }")
        await pg.wait_for_timeout(400)
        st = await state(pg)
        chk("사업자 탭: 여성 선택 반영", st["pickF"] and "여성 캐릭터로 시작" in st["note"], st["note"])
        await shot(pg, "11_admin_pick_female")

        chk("가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        RESULT["pageerrors"] = errs[:8]
        print("pageerrors:", errs[:4], flush=True)
        await br.close()

    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    RESULT["summary"] = {"total": len(RESULT["checks"]), "failed": fails}
    with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    print("\n=== SUMMARY:", len(RESULT["checks"]), "checks /", len(fails), "failed ===", flush=True)
    for k in fails:
        print("  FAILED:", k, RESULT["checks"][k]["detail"], flush=True)


asyncio.run(main())

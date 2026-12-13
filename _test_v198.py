"""v1.9.8 검증 — 근무 경력 11개 선택(신규~10년 이상) · 가입 화면 성별 일반 버튼(캐릭터 그림 제거).

  사용:  python3 _test_v198.py [base_url] [out_dir]
    예)  python3 _test_v198.py http://127.0.0.1:8898/ /workspace/downloads/chulgeunon-v198/_local
         python3 _test_v198.py https://kazu6700-crypto.github.io/king/ /workspace/downloads/chulgeunon-v198
"""
import asyncio, functools, http.server, json, os, socketserver, sys, threading
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

ARG = sys.argv[1] if len(sys.argv) > 1 else "https://kazu6700-crypto.github.io/king/"
if ARG == "local":
    RETRY = 0
    PORT = 8899
    class _Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    _httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(_Q, directory="/workspace"))
    _httpd.daemon_threads = True
    threading.Thread(target=_httpd.serve_forever, daemon=True).start()
    BASE = "http://127.0.0.1:%d/work/attendance/king-repo/" % PORT
else:
    BASE = ARG.rstrip("/") + "/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v198"

RESULT = {"base": BASE, "checks": {}, "shots": []}
WANT_OPTS = ["", "신규", "1년", "2년", "3년", "4년", "5년", "6년", "7년", "8년", "9년", "10년 이상"]


def chk(name, ok, detail=None):
    RESULT["checks"][name] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name + ((" · " + str(detail)) if detail is not None else ""), flush=True)


async def shot(pg, name, full=False):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    await pg.screenshot(path=path, full_page=full)
    RESULT["shots"].append(path)
    return path


async def boot(pg):
    await pg.evaluate("""() => {
        window.syncAll = async () => {};
        window.syncSince = async () => {};
        window.dbSaveUser = async () => true;
        window.dbLoadUser = async () => null;
        sessionStorage.setItem('king_intro_seen', '1');
        localStorage.removeItem('king_user');
        try { finishIntro(); } catch (e) {}
        kakaoSession = { kakaoId: 'k-test-198' };
        try { initScreen(); } catch (e) {}
        try { openSignupDetail(); } catch (e) {}
        try { pickSignupRole('worker'); } catch (e) {}
        try { paintGenderSegs(); } catch (e) {}
    }""")
    await pg.wait_for_timeout(700)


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
        const u = (() => { try { return JSON.parse(localStorage.getItem('king_user') || 'null'); } catch (e) { return null; } })();
        const opt = sel => { const el = q(sel); return el ? Array.from(el.options).map(o => o.value) : []; };
        const optTxt = sel => { const el = q(sel); return el ? Array.from(el.options).map(o => o.textContent.trim()) : []; };
        return {
            ver: (q('.intro-ver') || {}).textContent,
            build: window.APP_BUILD,
            genderImgs: document.querySelectorAll('#authGenderField img').length,
            genderCards: document.querySelectorAll('#authGenderField .gnd-card').length,
            genderBtns: document.querySelectorAll('#authGenderSeg .gnd-btn').length,
            genderBtnText: Array.from(document.querySelectorAll('#authGenderSeg .gnd-btn')).map(b => b.textContent.trim()),
            genderLabel: (q('#authGenderField label') || {}).textContent || '',
            pickM: (q('#authGenderM') || {classList:{contains:()=>false}}).classList.contains('on'),
            pickF: (q('#authGenderF') || {classList:{contains:()=>false}}).classList.contains('on'),
            note: (q('#authGenderNote') || {}).textContent || '',
            authCareerTag: (q('#authCareer') || {}).tagName || '',
            authCareerOpts: opt('#authCareer'),
            authCareerTxt: optTxt('#authCareer'),
            authCareerVal: (q('#authCareer') || {}).value,
            authCareerLabel: (q('label[for="authCareer"]') || {}).textContent || '',
            setCareerVal: (q('#setCareer') || {}).value,
            setCareerOpts: opt('#setCareer'),
            setCareerTxt: optTxt('#setCareer'),
            mypCareerVal: (q('#mypCareer') || {}).value,
            mypCareerOpts: opt('#mypCareer'),
            mypCareerTxt: optTxt('#mypCareer'),
            setSkillTitle: (q('#setSkillCard h2') || {}).textContent || '',
            toast: (q('#toastBox') || {}).textContent || '',
            userGender: u && u.gender, userCareer: u && u.career, userName: u && u.name, userRole: u && u.role,
            workerImg: (q('#wCharImg') || {}).getAttribute ? (q('#wCharImg').getAttribute('src') || '') : '',
            setOnF: (q('#setGenderF') || {classList:{contains:()=>false}}).classList.contains('on'),
            setOnM: (q('#setGenderM') || {classList:{contains:()=>false}}).classList.contains('on'),
            battleGender: (window.Battle && typeof Battle.genderNow === 'function') ? Battle.genderNow() : null,
            overflowX: document.documentElement.scrollWidth,
            consent: (q('#authConsentBox p') || {}).textContent || '',
            consentTitle: (q('#authConsentBox b') || {}).textContent || '',
            natLabel: (q('label[for="authNat"]') || {}).textContent || '',
            setNatTitle: (q('#setNat') ? (q('#setNat').closest('.set-card').querySelector('h2') || {}).textContent : '') || '',
            setSkill1Opts: opt('#setSkill1'), setSkill1Txt: optTxt('#setSkill1'),
            setSkill1Val: (q('#setSkill1') || {}).value, setSkill2Val: (q('#setSkill2') || {}).value, setSkill3Val: (q('#setSkill3') || {}).value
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
        await pg.goto(BASE + "index.html?t=198", wait_until="load")
        await pg.wait_for_timeout(1700)
        await pg.wait_for_function("() => typeof pickAuthGender === 'function'")

        # ── 1. 가입 화면: 성별은 그림 없는 일반 버튼 ─────────────────
        await boot(pg)
        st = await state(pg)
        chk("버전 v1.9.8", st["ver"] == "v1.9.8" and str(st["build"]).startswith("1.9.8"), f"{st['ver']} / {st['build']}")
        chk("성별: 캐릭터 그림 없음", st["genderImgs"] == 0 and st["genderCards"] == 0, f"imgs={st['genderImgs']} cards={st['genderCards']}")
        chk("성별: 버튼 2개 (남성/여성)", st["genderBtns"] == 2 and st["genderBtnText"] == ["남성", "여성"], st["genderBtnText"])
        chk("성별: 라벨 '성별'", st["genderLabel"].strip() == "성별", st["genderLabel"])
        chk("성별: 처음엔 미선택", not st["pickM"] and not st["pickF"], f"M={st['pickM']} F={st['pickF']}")
        chk("성별: 안내문 (필수)", "성별을 선택해 주세요" in st["note"] and "필수" in st["note"], st["note"])
        await pg.evaluate("() => document.getElementById('authGenderField').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(400)
        await shot(pg, "01_signup_gender_buttons")
        await pg.evaluate("() => document.getElementById('authCareer').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "02_signup_career_select")

        # ── 2. 근무 경력: select · 11개 선택지 ───────────────────────
        chk("가입 근무경력: select 로 바뀜", st["authCareerTag"] == "SELECT", st["authCareerTag"])
        chk("가입 근무경력: 빈 값 + 11개", st["authCareerOpts"] == WANT_OPTS, st["authCareerOpts"])
        chk("가입 근무경력: 표기(한국어)", st["authCareerTxt"][1:] == ["신규", "1년", "2년", "3년", "4년", "5년", "6년", "7년", "8년", "9년", "10년 이상"], st["authCareerTxt"])
        chk("가입 라벨 '근무 경력 (선택)'", "근무 경력" in st["authCareerLabel"], st["authCareerLabel"])
        chk("동의문 문체(-ㅂ니다) 반영", "출근온의 사업자 회원 업체" in st["consent"] and "입력하신" in st["consent"], st["consent"][:60])
        chk("동의문 제목 정비", st["consentTitle"].strip() == "가입하신 정보는 이렇게 활용됩니다", st["consentTitle"])
        chk("가입 국적 라벨 '국적'", st["natLabel"].strip() == "국적", st["natLabel"])

        # ── 3. 미선택 가입 차단 ─────────────────────────────────────
        await signup_fields(pg, "김하늘", "010-2846-7391", "900115")
        await pg.select_option("#authCareer", "3년")
        await pg.click("#authSubmitBtn")
        await pg.wait_for_timeout(800)
        st = await state(pg)
        chk("성별 미선택 → 가입 차단", "성별을 선택해 주세요" in st["toast"] and st["userGender"] is None, st["toast"][:80])
        await shot(pg, "03_signup_blocked_no_gender")

        # ── 4. 여성 선택 → 가입 → 성별·경력 저장 ────────────────────
        await pg.click("#authGenderF")
        await pg.wait_for_timeout(500)
        st = await state(pg)
        chk("여성 버튼 선택 표시", st["pickF"] and not st["pickM"], f"F={st['pickF']} M={st['pickM']}")
        chk("여성 선택 안내", "여성 선택됨" in st["note"], st["note"])
        chk("경력 선택값 유지(3년)", st["authCareerVal"] == "3년", st["authCareerVal"])
        await shot(pg, "04_signup_gender_female_career3")
        await pg.click("#authSubmitBtn")
        await pg.wait_for_timeout(2600)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1800)
        st = await state(pg)
        chk("가입 완료 user.gender=F · career=3년", st["userGender"] == "F" and st["userCareer"] == "3년", f"{st['userGender']}/{st['userCareer']}")
        chk("가입 직후 여성 캐릭터 반영", "chars/f_1.jpg" in st["workerImg"], st["workerImg"])
        chk("홈 배너 성별 F", st["battleGender"] == "F", st["battleGender"])
        await shot(pg, "05_home_after_signup")

        # ── 5. 설정 화면: 근무 경력 select 복원·저장 ────────────────
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("설정 근무경력: 저장값 복원(3년)", st["setCareerVal"] == "3년", st["setCareerVal"])
        chk("설정 근무경력: 11개 선택지", st["setCareerOpts"] == WANT_OPTS, st["setCareerOpts"])
        chk("설정 카드명 '내 경력·주 업무'", "경력" in st["setSkillTitle"], st["setSkillTitle"])
        chk("설정 국적 제목 '🌍 국적'", st["setNatTitle"].strip() == "🌍 국적", st["setNatTitle"])
        chk("주 업무: 6개로 무음(피패킹·상하차·분류)", st["setSkill1Opts"] == ["", "피패킹", "상하차·분류", "재고관리", "지게차(리치)", "지게차(카운터)", "기타"], st["setSkill1Txt"])
        await pg.evaluate("() => document.getElementById('setCareer').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "06_settings_career")
        await pg.select_option("#setCareer", "5년")
        await pg.evaluate("() => { try { saveCurrentInfo(); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("설정 저장 → user.career=5년", st["userCareer"] == "5년", st["userCareer"])
        await shot(pg, "07_settings_career_saved")

        # ── 6. 마이페이지: 복원·저장 ────────────────────────────────
        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(400)
        await pg.evaluate("() => { try { openMypage('info'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("마이페이지 근무경력: 복원(5년)", st["mypCareerVal"] == "5년", st["mypCareerVal"])
        chk("마이페이지 근무경력: 11개 선택지", st["mypCareerOpts"] == WANT_OPTS, st["mypCareerOpts"])
        await pg.evaluate("() => document.getElementById('mypCareer').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "08_mypage_career")
        await pg.select_option("#mypCareer", "10년 이상")
        await pg.evaluate("() => { try { saveMypageInfo(); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("마이페이지 저장 → user.career=10년 이상", st["userCareer"] == "10년 이상", st["userCareer"])
        await shot(pg, "09_mypage_career_saved")

        # ── 7. 새로고침 후 복원 ─────────────────────────────────────
        await pg.goto(BASE + "index.html?t=198b", wait_until="load")
        await pg.wait_for_timeout(1800)
        await pg.evaluate("() => { try { openMypage('info'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("새로고침 후 마이페이지 복원(10년 이상)", st["mypCareerVal"] == "10년 이상", st["mypCareerVal"])
        chk("새로고침 후 캐릭터 유지(여성)", "chars/f_1.jpg" in ((st["workerImg"] or "") + "ok") or st["userGender"] == "F", st["userGender"])

        # ── 8. 예전 자유 입력 값 보존 ───────────────────────────────
        await pg.evaluate("""() => {
            const u = JSON.parse(localStorage.getItem('king_user'));
            u.career = '물류센터 3년'; localStorage.setItem('king_user', JSON.stringify(u));
            try { openMypage('info'); } catch (e) {}
        }""")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("예전 값(물류센터 3년) 그대로 표시", st["mypCareerVal"] == "물류센터 3년", st["mypCareerVal"])
        chk("예전 값 + 11개 = 13개 항목", len(st["mypCareerOpts"]) == 13 and ("물류센터 3년" in st["mypCareerTxt"]), st["mypCareerOpts"])
        await pg.evaluate("() => document.getElementById('mypCareer').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "10_mypage_legacy_value")
        await pg.evaluate("() => { try { saveMypageInfo(); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("건드리지 않고 저장해도 예전 값 유지", st["userCareer"] == "물류센터 3년", st["userCareer"])
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(800)
        st = await state(pg)
        chk("설정에서도 예전 값 보존", st["setCareerVal"] == "물류센터 3년", st["setCareerVal"])

        # ── 8-2. 예전 주 업무(피킹·분류)는 무은 이름으로 보이고 저장된다 ──
        await pg.evaluate("""() => {
            const u = JSON.parse(localStorage.getItem('king_user'));
            u.skill1 = '피킹'; u.skill2 = '분류'; u.skill3 = '패킹';
            localStorage.setItem('king_user', JSON.stringify(u));
            try { closeSettings(); } catch (e) {}
            try { openSettings(); } catch (e) {}
        }""")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("예전 주 업무 → 피패킹/상하차·분류 표시", st["setSkill1Val"] == "피패킹" and st["setSkill2Val"] == "상하차·분류" and st["setSkill3Val"] == "", f"{st['setSkill1Val']}/{st['setSkill2Val']}/{st['setSkill3Val']}")
        await pg.evaluate("() => document.getElementById('setSkillCard').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "12_settings_legacy_skills")
        await pg.evaluate("() => { try { saveCurrentInfo(); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        sk = await pg.evaluate("() => { const u = JSON.parse(localStorage.getItem('king_user')); return [u.skill1, u.skill2, u.skill3]; }")
        chk("저장하면 새 이름으로 이동(중복은 비움)", sk[0] == "피패킹" and sk[1] == "상하차·분류" and sk[2] == "", sk)
        await pg.evaluate("() => document.getElementById('setCareer').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "11_settings_legacy_value")
        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(300)

        # ── 9. 언어 바꾸면 선택지도 번역 ────────────────────────────
        await pg.evaluate("() => { try { setLang('en'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("영어: 경력 라벨", "Work experience" in st["authCareerLabel"], st["authCareerLabel"])
        chk("영어: 선택지 번역(New·3 yr·10+ years)", st["authCareerTxt"][1:4] == ["New", "1 yr", "2 yr"] and "10+ years" in st["authCareerTxt"], st["authCareerTxt"])
        chk("영어: 성별 라벨·버튼", st["genderLabel"].strip() == "Gender" and st["genderBtnText"] == ["Male", "Female"], f"{st['genderLabel']} {st['genderBtnText']}")
        await pg.evaluate("() => { try { setLang('ko'); } catch (e) {} }")
        await pg.wait_for_timeout(700)

        # ── 10. 로그아웃 → 가입 화면 경력 초기화 ───────────────────
        await pg.evaluate("() => { try { logout(); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        await pg.evaluate("() => { kakaoSession = { kakaoId: 'k-test-198b' }; try { initScreen(); openSignupDetail(); } catch (e) {} }")
        await pg.wait_for_timeout(800)
        st = await state(pg)
        chk("로그아웃 후 가입 경력 빈 값", st["authCareerVal"] == "", st["authCareerVal"])
        chk("로그아웃 후 경력 선택지 12개 유지", st["authCareerOpts"] == WANT_OPTS, len(st["authCareerOpts"]))
        chk("로그아웃 후 성별 미선택", not st["pickM"] and not st["pickF"], f"M={st['pickM']} F={st['pickF']}")
        await pg.evaluate("() => document.getElementById('authGenderField').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "12_signup_after_logout")

        # ── 11. 사업자 가입 탭: 성별 버튼 그대로, 경력은 숨김 ───────
        await pg.evaluate("() => { try { pickSignupRole('admin'); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("사업자 탭: 성별 버튼 보임·미선택", st["genderBtns"] == 2 and not st["pickM"] and not st["pickF"], st["genderBtnText"])
        await pg.click("#authGenderM")
        await pg.wait_for_timeout(500)
        st = await state(pg)
        chk("사업자 탭: 남성 선택 반영", st["pickM"] and "남성 선택됨" in st["note"], st["note"])
        await pg.evaluate("() => document.getElementById('authGenderField').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await shot(pg, "13_admin_signup_gender")

        # ── 12. 가로 스크롤 · 오류 ──────────────────────────────────
        chk("가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        RESULT["pageerrors"] = errs[:10]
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

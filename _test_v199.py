"""v1.9.9 검증 — 마이페이지 가입자 성별 수정 · 설정 '캐릭터 성별' 제거 · 시대 모드(중세·현재·미래) 전투씬.

  사용:  python3 _test_v199.py [base_url] [out_dir]
    예)  python3 _test_v199.py local /workspace/downloads/chulgeunon-v199/_local
         python3 _test_v199.py https://kazu6700-crypto.github.io/king/ /workspace/downloads/chulgeunon-v199
"""
import asyncio, functools, http.server, json, os, socketserver, sys, threading
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

ARG = sys.argv[1] if len(sys.argv) > 1 else "https://kazu6700-crypto.github.io/king/"
if ARG == "local":
    PORT = 8909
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
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v199"

RESULT = {"base": BASE, "checks": {}, "shots": [], "posts": []}
USER = {"name": "김근무", "phone": "01028467391", "role": "worker", "gender": "M",
        "workerType": "일반직", "nationality": "KR", "birthDate": "1990-01-15", "birth6": "900115"}


def chk(name, ok, detail=None):
    RESULT["checks"][name] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name + ((" · " + str(detail)) if detail is not None else ""), flush=True)


async def shot(pg, name, full=False):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    await pg.screenshot(path=path, full_page=full)
    RESULT["shots"].append(path)
    return path


async def shot_el(pg, sel, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    try:
        await pg.locator(sel).screenshot(path=path)
        RESULT["shots"].append(path)
    except Exception as e:
        print("shot_el fail", sel, e, flush=True)
    return path


SEED = ("()=>{localStorage.setItem('king_user',JSON.stringify(%s));"
        "localStorage.setItem('king_lang','ko');"
        "sessionStorage.setItem('king_intro_seen','1');}" % json.dumps(USER, ensure_ascii=False))


async def state(pg):
    return await pg.evaluate("""() => {
        const q = s => document.querySelector(s);
        const u = (() => { try { return JSON.parse(localStorage.getItem('king_user') || 'null'); } catch (e) { return null; } })();
        const btn = id => q('#' + id);
        const on = id => !!(btn(id) && btn(id).classList.contains('on'));
        const txt = s => (q(s) || {}).textContent || '';
        const img = id => { const el = q('#' + id); return el ? { src: el.getAttribute('src') || '', w: el.naturalWidth, shown: !!(el.offsetWidth || el.offsetHeight) } : null; };
        const scene = q('#btScene');
        return {
            ver: txt('.intro-ver').trim(),
            build: window.APP_BUILD,
            eraAttr: document.documentElement.getAttribute('data-era'),
            bodyEra: document.body.className,
            mypGenderWrap: !!q('#mypGenderWrap'),
            mypGenderLabel: txt('#mypGenderLabel').trim(),
            mypGenderBtns: Array.from(document.querySelectorAll('#mypGenderSeg .gnd-btn')).map(b => b.textContent.trim()),
            mypOnM: on('mypGenderM'), mypOnF: on('mypGenderF'),
            setGenderCard: !!q('#setGenderCard'),
            avatarGenderSeg: !!q('#avatarGenderSeg'),
            erasCard: !!q('#setEraCard'),
            eraBtns: Array.from(document.querySelectorAll('#setEraSeg .gnd-btn')).map(b => b.textContent.trim()),
            eraOn: { medieval: on('setEraMedieval'), present: on('setEraPresent'), future: on('setEraFuture') },
            userGender: u && u.gender, userEra: u && u.eraMode,
            toast: txt('#toastBox'),
            bannerEra: (q('#battleBanner') || {}).getAttribute ? q('#battleBanner').getAttribute('data-era') : null,
            sceneDisplay: scene ? getComputedStyle(scene).display : null,
            stageMode: (q('#btStage') || {}).getAttribute ? q('#btStage').getAttribute('data-mode') : null,
            foe: img('btFoe'), ally: img('btAlly'), bgImage: (q('#btBg') || {}).style ? q('#btBg').style.backgroundImage : '',
            dlgName: txt('#btDlgName'), dlgText: txt('#btDlgText'),
            chip: txt('#btChip'),
            restSrc: (q('#btRest') || {}).getAttribute ? (q('#btRest').getAttribute('src') || '') : '',
            workerImg: (q('#wCharImg') || {}).getAttribute ? (q('#wCharImg').getAttribute('src') || '') : '',
            avatarImgs: Array.from(document.querySelectorAll('#avatarModalGrid img')).map(i => i.getAttribute('src') || ''),
            charGenderText: document.body.innerText.indexOf('캐릭터 성별') >= 0,
            overflowX: document.documentElement.scrollWidth,
            eraHelpTitle: (document.querySelector('#setEraCard h2') || {}).textContent || '',
            authNote: txt('#authGenderNote')
        };
    }""")


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)

        async def supabase(route):
            req = route.request
            if req.method in ("POST", "PATCH"):
                try:
                    RESULT["posts"].append({"url": req.url, "body": req.post_data})
                except Exception:
                    pass
                return await route.fulfill(status=201, content_type="application/json", body="[]")
            if req.method == "DELETE":
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=200, content_type="application/json", body="[]")

        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errs = []
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)

        await pg.goto(BASE + "index.html?t=199", wait_until="load")
        await pg.wait_for_timeout(1800)
        await pg.wait_for_function("() => typeof pickEra === 'function' && !!window.Battle")
        await pg.evaluate(SEED)
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(2000)
        await pg.wait_for_function("() => typeof openRole === 'function' && !!window.Battle")
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)

        st = await state(pg)
        chk("버전 v1.9.9 / build", st["ver"] == "v1.9.9" and str(st["build"]).startswith("1.9.9"), f"{st['ver']} / {st['build']}")
        chk("기본 시대 = 현재", st["eraAttr"] == "present", st["eraAttr"])

        # ── 1. 마이페이지 성별 ────────────────────────────────────────
        await pg.evaluate("() => { try { openMypage('info'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("마이페이지: 성별 항목 있음", st["mypGenderWrap"], st["mypGenderWrap"])
        chk("마이페이지: 라벨 '성별'", st["mypGenderLabel"] == "성별", st["mypGenderLabel"])
        chk("마이페이지: 남성/여성 두 버튼", st["mypGenderBtns"] == ["남성", "여성"], st["mypGenderBtns"])
        chk("마이페이지: 저장된 성별(M) 선택", st["mypOnM"] and not st["mypOnF"], f"M={st['mypOnM']} F={st['mypOnF']}")
        await pg.evaluate("() => document.getElementById('mypGenderWrap').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(400)
        await shot(pg, "01_mypage_gender_male")

        await pg.click("#mypGenderF")
        await pg.wait_for_timeout(400)
        st = await state(pg)
        chk("여성 누르면 선택만 바뀜(저장 전 user.gender=M)", st["mypOnF"] and st["userGender"] == "M", f"F={st['mypOnF']} user={st['userGender']}")
        await shot(pg, "02_mypage_gender_pick_female")

        RESULT["posts"].clear()
        await pg.evaluate("() => { try { saveMypageInfo(); } catch (e) {} }")
        await pg.wait_for_timeout(1600)
        st = await state(pg)
        chk("저장 → user.gender=F", st["userGender"] == "F", st["userGender"])
        chk("저장 후 마이페이지 여성 선택", st["mypOnF"] and not st["mypOnM"], f"F={st['mypOnF']} M={st['mypOnM']}")
        await shot(pg, "03_mypage_gender_saved")

        # 공용 DB(king_users.profile.gender) 반영 확인
        prof = None
        for post in RESULT["posts"]:
            if "king_users" in post_url(post):
                try:
                    row = json.loads(post["body"])[0]
                    prof = row.get("profile") or {}
                except Exception:
                    pass
        chk("Supabase king_users.profile.gender=F", bool(prof) and prof.get("gender") == "F", (prof or {}).get("gender"))

        # 홈 배너·근무자 카드·아바타 목록 반영
        await pg.evaluate("() => { try { closeMypage(); } catch (e) {} try { goHome(); } catch (e) {} try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("근무자 카드 여자 캐릭터(f_1)", "chars/f_1.jpg" in st["workerImg"], st["workerImg"])
        chk("현재 모드 배너 = 여자 마스코트", "rest-f.webp" in st["restSrc"], st["restSrc"])
        await shot(pg, "04_home_female_present")
        await pg.evaluate("() => { try { openAvatarPicker('w'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("아바타 목록 여자(f_)", len([s for s in st["avatarImgs"] if "/f_" in s]) > 0 and len([s for s in st["avatarImgs"] if "/m_" in s]) == 0,
            st["avatarImgs"][:3])
        chk("아바타 모달 성별 전환 버튼 없음", not st["avatarGenderSeg"], st["avatarGenderSeg"])
        await shot(pg, "05_avatar_list_female")
        await pg.evaluate("() => { try { closeAvatarPicker(); } catch (e) {} }")
        await pg.wait_for_timeout(400)

        # ── 2. 설정: 캐릭터 성별 제거 · 모드 3종 ──────────────────────
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("설정: '캐릭터 성별' 카드 없음", not st["setGenderCard"], st["setGenderCard"])
        chk("화면 어디에도 '캐릭터 성별' 문구 없음", not st["charGenderText"], st["charGenderText"])
        chk("설정: 모드 카드 제목", "모드" in st["eraHelpTitle"], st["eraHelpTitle"])
        chk("설정: 중세/현재/미래 3버튼", st["eraBtns"] == ["중세", "현재", "미래"], st["eraBtns"])
        chk("설정: 기본 현재 선택", st["eraOn"]["present"] and not st["eraOn"]["medieval"] and not st["eraOn"]["future"], st["eraOn"])
        await pg.evaluate("() => document.getElementById('setEraCard').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(400)
        await shot(pg, "06_settings_era_default_present")

        # ── 3. 중세 모드 ────────────────────────────────────────────
        RESULT["posts"].clear()
        await pg.click("#setEraMedieval")
        await pg.wait_for_timeout(1400)
        st = await state(pg)
        chk("중세: user.eraMode=medieval", st["userEra"] == "medieval", st["userEra"])
        chk("중세: html[data-era]", st["eraAttr"] == "medieval", st["eraAttr"])
        chk("중세: 토스트 안내", "중세 모드로 변경되었습니다." in st["toast"], st["toast"])
        chk("중세: 설정 버튼 선택 표시", st["eraOn"]["medieval"], st["eraOn"])
        prof = None
        for post in RESULT["posts"]:
            if "king_users" in post_url(post):
                try:
                    prof = (json.loads(post["body"])[0].get("profile") or {})
                except Exception:
                    pass
        chk("중세: Supabase profile.eraMode", bool(prof) and prof.get("eraMode") == "medieval", (prof or {}).get("eraMode"))

        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1400)
        await pg.evaluate("() => { try { Battle.refresh(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("중세: 배너 data-era", st["bannerEra"] == "medieval", st["bannerEra"])
        chk("중세: 전투씬 보임", st["sceneDisplay"] == "block", st["sceneDisplay"])
        chk("중세: 배경 그림 로드", "bg-medieval.jpg" in st["bgImage"], st["bgImage"])
        chk("중세: 몬스터 그림 로드", bool(st["foe"]) and "foe-medieval" in st["foe"]["src"] and st["foe"]["w"] > 0, st["foe"])  # v1.9.14 — 중세 몬스터 4종
        chk("중세: 아군(여자) 어깨 너머 그림", bool(st["ally"]) and "ally-medieval-f.png" in st["ally"]["src"] and st["ally"]["w"] > 0, st["ally"])
        chk("중세 idle 문구", "슬라임" in st["dlgName"] and "나타났다" in st["dlgText"], st["dlgName"] + " | " + st["dlgText"])
        await shot_el(pg, "#battleBanner", "07_medieval_idle_banner")
        await shot(pg, "07_medieval_idle_full")

        await pg.evaluate("() => { try { Battle.seek(null, 'work'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("중세 work: 무대 상태", st["stageMode"] == "work", st["stageMode"])
        chk("중세 work 문구", "교전 중" in st["dlgText"] and "Lv." in st["dlgName"], st["dlgName"] + " | " + st["dlgText"])
        await shot_el(pg, "#battleBanner", "08_medieval_work_banner")

        await pg.evaluate("() => { try { Battle.seek(null, 'done'); } catch (e) {} }")
        await pg.wait_for_timeout(800)
        st = await state(pg)
        chk("중세 done 문구", "물리쳤다" in st["dlgText"] and "퇴근 완료" in st["dlgText"], st["dlgText"])
        await shot_el(pg, "#battleBanner", "09_medieval_done_banner")

        # ── 4. 미래 모드 ────────────────────────────────────────────
        await pg.evaluate("() => { try { Battle.seek(null, 'idle'); } catch (e) {} }")
        await pg.wait_for_timeout(400)
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        await pg.click("#setEraFuture")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("미래: user.eraMode=future", st["userEra"] == "future", st["userEra"])
        chk("미래: 토스트 안내", "미래 모드로 변경되었습니다." in st["toast"], st["toast"])
        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1300)
        await pg.evaluate("() => { try { Battle.refresh(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("미래: 배너 data-era", st["bannerEra"] == "future", st["bannerEra"])
        chk("미래: 배경 그림 로드", "bg-future.jpg" in st["bgImage"], st["bgImage"])
        chk("미래: 드론 그림 로드", bool(st["foe"]) and "foe-future.png" in st["foe"]["src"] and st["foe"]["w"] > 0, st["foe"])
        chk("미래: 아군(여자) 어깨 너머 그림", bool(st["ally"]) and "ally-future-f.png" in st["ally"]["src"] and st["ally"]["w"] > 0, st["ally"])
        chk("미래 idle 문구", "경비 드론" in st["dlgName"] and "감지" in st["dlgText"], st["dlgName"] + " | " + st["dlgText"])
        await shot_el(pg, "#battleBanner", "10_future_idle_banner")
        await shot(pg, "10_future_idle_full")

        await pg.evaluate("() => { try { Battle.seek(null, 'work'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("미래 work 문구", "타깃 교전 중" in st["dlgText"] and "Lv." in st["dlgName"], st["dlgName"] + " | " + st["dlgText"])
        await shot_el(pg, "#battleBanner", "11_future_work_banner")

        # ── 5. 현재로 복귀 + 새로고침 유지 ──────────────────────────
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        await pg.click("#setEraPresent")
        await pg.wait_for_timeout(1000)
        st = await state(pg)
        chk("현재: user.eraMode=present", st["userEra"] == "present", st["userEra"])
        chk("현재: 전투씬 숨김", st["sceneDisplay"] == "none", st["sceneDisplay"])
        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1000)
        st = await state(pg)
        chk("현재: 마스코트 배너 복귀(rest-f)", "rest-f.webp" in st["restSrc"], st["restSrc"])
        await shot_el(pg, "#battleBanner", "12_present_banner")

        # 중세로 바꾼 뒤 새로고침해도 유지되는지
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(600)
        await pg.click("#setEraMedieval")
        await pg.wait_for_timeout(900)
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(2200)
        await pg.wait_for_function("() => !!window.Battle")
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("새로고침 후 중세 유지", st["eraAttr"] == "medieval" and st["userEra"] == "medieval", f"{st['eraAttr']}/{st['userEra']}")
        chk("새로고침 후 성별 유지(F)", st["userGender"] == "F", st["userGender"])
        await pg.evaluate("() => { try { openMypage('info'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("새로고침 후 마이페이지 여성 선택", st["mypOnF"], st["mypOnF"])

        # 영어로 바꿔도 모드·성별 문구가 번역되는지
        await pg.evaluate("() => { try { setLang('en'); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("영어: 마이페이지 성별 라벨", st["mypGenderLabel"] == "Gender", st["mypGenderLabel"])
        chk("영어: 모드 버튼", st["eraBtns"] == ["Medieval", "Present", "Future"], st["eraBtns"])
        await pg.evaluate("() => { try { setLang('ko'); } catch (e) {} }")
        await pg.wait_for_timeout(600)

        # ── 6. 가입 화면 성별 안내도 마이페이지로 ──────────────────
        await pg.evaluate("() => { try { logout(); } catch (e) {} }")
        await pg.wait_for_timeout(1000)
        await pg.evaluate("() => { try { kakaoSession = { kakaoId: 'k-test-199' }; initScreen(); openSignupDetail(); } catch (e) {} }")
        await pg.wait_for_timeout(900)
        await pg.evaluate("() => { try { pickAuthGender('F'); } catch (e) {} }")
        await pg.wait_for_timeout(400)
        st = await state(pg)
        chk("가입 화면 성별 안내 → 마이페이지", "마이페이지" in st["authNote"] and "여성 선택됨" in st["authNote"], st["authNote"])

        # ── 7. 가로 스크롤 · 오류 ──────────────────────────────────
        st = await state(pg)
        chk("가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        RESULT["pageerrors"] = errs[:12]
        print("pageerrors:", errs[:5], flush=True)
        chk("pageerror 0", len([e for e in errs if e.startswith("pageerror")]) == 0,
            [e for e in errs if e.startswith("pageerror")][:3])
        await br.close()

    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    RESULT["summary"] = {"total": len(RESULT["checks"]), "failed": fails}
    with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    print("\n=== SUMMARY:", len(RESULT["checks"]), "checks /", len(fails), "failed ===", flush=True)
    for k in fails:
        print("  FAILED:", k, RESULT["checks"][k]["detail"], flush=True)


def post_url(post):
    return post.get("url", "")


asyncio.run(main())

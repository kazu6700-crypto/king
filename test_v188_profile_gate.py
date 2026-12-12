"""v1.8.8 — 카카오 가입·로그인 나이(생년월일)·국적 필수 게이트 검증.

① 카카오 기존 계정에 나이·국적이 비어 있으면 '프로필 완성' 화면이 뜨고 홈으로 넘어가지 않는다
   (뒤로가기·바깥 탭으로도 닫히지 않는다)
② 두 값을 채우고 저장하면 홈으로 들어간다 (로컬·공용 DB·나이/국적 캐시까지)
③ 국적 미선택·생년월일 빈 값이면 가입 완료가 막힌다
④ 저장 뒤 명단 데이터(ageBandOfRecord / natLabelForRecord)에 나이(연령대)·국적이 나온다
+ 카카오가 준 생년월일은 숨기지 않고 화면에 보여 준다 (가입 폼·완성 화면)

사용: python3 test_v188_profile_gate.py [--site DIR] [--out DIR]
"""
import argparse, asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

SITE = "/workspace/work/attendance/_v188_prep"
OUT = "/workspace/downloads/chulgeunon-v188"
PORT = 8928

KAKAO_ID = "7000001"
SAVED = {
    "name": "김카카오", "phone": "01022223333", "role": "worker", "kakaoId": KAKAO_ID,
    "workerType": "일반직", "gender": "M"
}  # 나이·국적이 비어 있는 기존 카카오 계정
ROW = {"user_key": "kakao:" + KAKAO_ID, "kakao_id": KAKAO_ID, "name": SAVED["name"],
       "phone": SAVED["phone"], "role": "worker", "is_master": False, "profile": SAVED}

ME = {"id": int(KAKAO_ID), "kakao_account": {"profile": {"nickname": "김카카오"},
      "phone_number": "+82 10-2222-3333", "birthyear": "1983", "birthday": "0918"}}
ME_NOBIRTH = {"id": 7000002, "kakao_account": {"profile": {"nickname": "박신규"}, "phone_number": "+82 10-4444-5555"}}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self, user_row=None):
        self.posts = []
        self.user_row = user_row

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_users" in url:
                rows = [self.user_row] if self.user_row else []
                return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        self.posts.append({"url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")


KAKAO_STUB = """(me) => {
  window.__kakaoMe = me;
  const orig = window.fetch;
  window.fetch = function(u, o) {
    const url = String(u && u.url ? u.url : u);
    if (url.indexOf('kauth.kakao.com/oauth/token') >= 0) {
      return Promise.resolve(new Response(JSON.stringify({access_token: 'stub-token'}), {status: 200, headers: {'Content-Type': 'application/json'}}));
    }
    if (url.indexOf('kapi.kakao.com/v2/user/me') >= 0) {
      return Promise.resolve(new Response(JSON.stringify(window.__kakaoMe), {status: 200, headers: {'Content-Type': 'application/json'}}));
    }
    return orig.apply(this, arguments);
  };
}"""

STATE = """() => {
  const g = document.getElementById('profileGateModal');
  const vis = id => { const e = document.getElementById(id); return !!(e && getComputedStyle(e).display !== 'none'); };
  const txt = id => { const e = document.getElementById(id); return e ? (e.textContent || '').trim() : null; };
  return {
    gateOpen: !!(g && g.classList.contains('open')),
    gateZ: g ? getComputedStyle(g).zIndex : null,
    title: txt('pgTitle'), desc: txt('pgBody'), saveBtn: txt('pgSaveBtn'),
    err: txt('pgErr'), errShown: vis('pgErr'),
    natIdx: (document.getElementById('pgNat') || {}).selectedIndex,
    natVal: (document.getElementById('pgNat') || {}).value,
    natOptions: [...document.querySelectorAll('#pgNat option')].map(o => o.value + '|' + o.textContent.trim()),
    birth: (document.getElementById('pgBirth') || {}).value,
    birthNote: txt('pgBirthNote'), birthNoteShown: vis('pgBirthNote'),
    authBirthShown: vis('authBirth'),
    authBirthNote: txt('authBirthKakaoNote'), authBirthNoteShown: vis('authBirthKakaoNote'),
    authNatIdx: (document.getElementById('authNat') || {}).selectedIndex,
    home: vis('screenHome'), auth: vis('screenAuth'),
    user: (() => { try { return JSON.parse(localStorage.getItem('king_user') || 'null'); } catch (e) { return null; } })(),
    toast: txt('toastBox'),
    docW: document.documentElement.scrollWidth
  };
}"""


async def boot(br, db, me, query="?code=stub", init_user=None, lang="ko"):
    ctx = await br.new_context(viewport={"width": 360, "height": 820}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def serve(route):
        u = route.request.url
        rel = u.split("localhost/", 1)[1].split("?")[0] if "localhost/" in u else "index.html"
        fp = os.path.join(SITE, rel)
        if not os.path.isfile(fp):
            return await route.fulfill(status=404, body="")
        ext = os.path.splitext(fp)[1].lower()
        mime = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".png": "image/png",
                ".jpg": "image/jpeg", ".json": "application/json", ".css": "text/css",
                ".ico": "image/x-icon", ".svg": "image/svg+xml"}.get(ext, "application/octet-stream")
        return await route.fulfill(status=200, content_type=mime, body=open(fp, "rb").read())
    await ctx.route("http://localhost/**", serve)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")
    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)

    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
    init += "localStorage.setItem('king_lang',%s);" % json.dumps(lang)
    if init_user is not None:
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(init_user, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.add_init_script("(%s)(%s);" % (KAKAO_STUB, json.dumps(me, ensure_ascii=False)))
    await pg.goto("http://localhost/index.html" + query, wait_until="domcontentloaded")
    await pg.wait_for_timeout(2200)
    return ctx, pg, errs


async def main():
    global SITE, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=SITE)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    SITE, OUT = a.site, a.out
    os.makedirs(OUT, exist_ok=True)

    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=SITE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists(CHROME):
                kw["executable_path"] = CHROME
            br = await p.chromium.launch(**kw)

            # ── ① 카카오 기존 계정 (나이·국적 없음) → 완성 화면, 홈 진입 없음
            print("[1] 카카오 기존 계정에 나이·국적이 없으면 완성 화면이 뜨고 홈으로 넘어가지 않는다")
            db = FakeDB(ROW)
            ctx, pg, errs = await boot(br, db, ME)
            s = await pg.evaluate(STATE)
            print("   ", json.dumps({k: s[k] for k in ("gateOpen", "title", "natIdx", "natVal", "birth", "birthNote", "home", "auth")}, ensure_ascii=False))
            check("완성 화면(모달)이 열린다", s["gateOpen"] is True, s["gateOpen"])
            check("홈 화면으로 넘어가지 않는다", s["home"] is False, s["home"])
            check("제목 = 프로필 완성", "프로필 완성" in (s["title"] or ""), s["title"])
            check("국적은 미선택(selectedIndex 0) + 안내 옵션", s["natIdx"] == 0 and s["natOptions"][0].startswith("|"), s["natOptions"][:2])
            check("카카오가 준 생년월일이 칸에 채워진다(830918)", s["birth"] == "830918", s["birth"])
            check("'카카오에서 받은 생년월일' 안내가 보인다", s["birthNoteShown"] and "830918" in (s["birthNote"] or ""), s["birthNote"])
            check("360px 넘침 없음", s["docW"] <= 360, s["docW"])
            await pg.screenshot(path=f"{OUT}/01-gate-360.png")

            print("[1-2] 닫기·뒤로가기·바깥 탭으로 통과되지 않는다")
            await pg.evaluate("() => { document.getElementById('profileGateModal').click(); }")
            await pg.wait_for_timeout(250)
            s = await pg.evaluate(STATE)
            check("바깥(배경) 탭으로 안 닫힘", s["gateOpen"] is True, s["gateOpen"])
            r = await pg.evaluate("() => window.KingBack.action()")
            s = await pg.evaluate(STATE)
            check("뒤로가기는 게이트를 닫지 않는다", r == "gate" and s["gateOpen"] is True, (r, s["gateOpen"]))
            check("뒤로가기 안내 토스트", "프로필" in (s["toast"] or ""), s["toast"])

            print("[1-3] 값이 비면 저장되지 않고 오류 안내")
            await pg.evaluate("() => saveProfileGate()")
            await pg.wait_for_timeout(400)
            s = await pg.evaluate(STATE)
            check("국적 미선택이면 저장 막힘 + 오류 문구", s["gateOpen"] and s["errShown"] and "국가" in (s["err"] or ""), (s["err"], s["errShown"]))
            check("저장 안 됐으니 계정에 국적 없음", not (s["user"] or {}).get("nationality"), s["user"])
            check("공용 DB에 쓰지 않았다", len(db.posts) == 0, db.posts)

            # ── ② 두 값 채우고 저장 → 홈 진입
            print("[2] 국적·생년월일을 채우고 저장하면 홈으로 들어간다")
            await pg.select_option("#pgNat", "KR")
            await pg.evaluate("() => saveProfileGate()")
            await pg.wait_for_timeout(1400)
            s = await pg.evaluate(STATE)
            print("   ", json.dumps({k: s[k] for k in ("gateOpen", "home", "user")}, ensure_ascii=False)[:400])
            check("게이트가 닫힌다", s["gateOpen"] is False, s["gateOpen"])
            check("홈 화면으로 들어간다", s["home"] is True, s["home"])
            u = s["user"] or {}
            check("계정에 국적 저장(nationality=KR)", u.get("nationality") == "KR", u.get("nationality"))
            check("계정에 생년월일 6자리 저장(birth6)", u.get("birth6") == "830918", u.get("birth6"))
            check("카카오 날짜도 함께 저장(birthDate)", u.get("birthDate") == "1983-09-18", u.get("birthDate"))
            posts = [(x["url"], x["body"]) for x in db.posts]
            check("공용 DB(dbSaveUser)에 올라갔다",
                  any("king_users" in u and "830918" in b and "KR" in b for u, b in posts),
                  posts[-1] if posts else "no POST")
            await pg.screenshot(path=f"{OUT}/02-after-save-home-360.png")

            print("[2-2] 다시 열어도 게이트가 뜨지 않는다(로그인 게이트 통과 상태)")
            await pg.reload(wait_until="domcontentloaded")
            await pg.wait_for_timeout(1600)
            s = await pg.evaluate(STATE)
            check("재방문 시 게이트 없음", s["gateOpen"] is False, s["gateOpen"])
            check("홈 유지", s["home"] is True, s["home"])

            # ── ④ 명단 데이터에 나이·국적
            print("[4] 저장 뒤 사업자 명단 데이터에 나이(연령대)·국적이 나온다")
            roster = await pg.evaluate("""() => {
              const rec = {worker_key: 'kakao:7000001', userPhone: '01022223333', name: '김카카오'};
              const natKey = getWorkerNatCache()['01022223333'] || null;
              const ageKey = getWorkerAgeCache()['kakao:7000001'];
              return { age: ageBandOfRecord(rec), nat: natLabelForRecord(rec), ageKey: ageKey,
                       natKey: natKey, ageBand: ageLabelFromAge(42), recDirect: ageBandOfRecord({birth6: '830918'}) };
            }""")
            print("   ", json.dumps(roster, ensure_ascii=False))
            check("명단 나이 = 40대", roster["age"] == "40대", roster["age"])
            check("명단 국적 = 🇰🇷 한국", roster["nat"] and "한국" in roster["nat"], roster["nat"])
            check("나이 캐시(king_worker_ages) 채워짐", roster["ageKey"] == 43, roster["ageKey"])  # 1983-09-18 → 2026-12-12 기준 만 43세
            check("국적 캐시(king_worker_nats) 채워짐", (roster["natKey"] or {}).get("code") == "KR", roster["natKey"])
            check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
            await ctx.close()

            # ── ③ 가입 폼: 국적·생년월일 필수
            print("[3] 가입 폼 — 국적 미선택·생년월일 빈 값이면 가입 완료가 막힌다")
            db2 = FakeDB(None)
            ctx, pg, errs = await boot(br, db2, ME_NOBIRTH)
            s = await pg.evaluate(STATE)
            check("가입 폼 생년월일 칸이 보인다", s["authBirthShown"] is True, s["authBirthShown"])
            check("카카오가 생년월일을 안 줬으면 직접 입력 안내", s["authBirthNoteShown"] and "직접" in (s["authBirthNote"] or ""), s["authBirthNote"])
            check("국적은 미선택 상태(몰래 KR 채우지 않음)", s["authNatIdx"] == 0, s["authNatIdx"])
            await pg.screenshot(path=f"{OUT}/03-signup-form-360.png")
            await pg.fill("#authName", "박신규")
            await pg.fill("#authPhone", "010-4444-5555")
            await pg.check("#agreePrivacy")
            await pg.check("#agreeExpose")
            await pg.fill("#authBirth", "990101")
            await pg.evaluate("() => verifyLogin()")
            await pg.wait_for_timeout(700)
            s = await pg.evaluate(STATE)
            check("국적 미선택 → 가입 안 됨", s["user"] is None, s["user"])
            check("국적을 골라 달라는 안내", "국가" in (s["toast"] or ""), s["toast"])

            await pg.select_option("#authNat", "KR")
            await pg.fill("#authBirth", "")
            await pg.evaluate("() => verifyLogin()")
            await pg.wait_for_timeout(700)
            s = await pg.evaluate(STATE)
            check("생년월일 빈 값 → 가입 안 됨", s["user"] is None, s["user"])
            check("생년월일을 적어 달라는 안내", "생년월일" in (s["toast"] or ""), s["toast"])

            await pg.fill("#authBirth", "990101")
            await pg.evaluate("() => verifyLogin()")
            await pg.wait_for_timeout(1200)
            s = await pg.evaluate(STATE)
            u = s["user"] or {}
            check("두 값 채우면 가입 완료", u.get("role") == "worker" and u.get("nationality") == "KR" and u.get("birth6") == "990101", u)
            check("가입 후 홈 진입", s["home"] is True and s["gateOpen"] is False, (s["home"], s["gateOpen"]))
            check("콘솔·페이지 에러 0 (가입)", len(errs) == 0, errs[:3])
            await ctx.close()

            # ── 10개 언어 키
            print("[5] 10개 언어 — 완성 화면 문구 번역")
            db3 = FakeDB(ROW)
            for lang in ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]:
                ctx, pg, errs = await boot(br, db3, ME, lang=lang)
                s = await pg.evaluate(STATE)
                raw = [k for k in ("title", "desc", "saveBtn") if (s[k] or "").startswith("pg.")]
                check(f"[{lang}] 게이트 문구 번역됨", s["gateOpen"] and not raw, raw)
                check(f"[{lang}] 360px 넘침 없음", s["docW"] <= 360, s["docW"])
                await ctx.close()

            # ── 추가: 카카오가 생년월일을 준 신규 가입 → 숨기지 않고 보여 준다
            print("[6] 카카오가 생년월일을 준 신규 가입 — 칸을 숨기지 않고 그대로 보여 준다")
            ctx, pg, errs = await boot(br, FakeDB(None), ME)
            s = await pg.evaluate(STATE)
            check("생년월일 칸이 보인다(숨김 없음)", s["authBirthShown"] is True, s["authBirthShown"])
            check("받은 값 830918 이 채워져 있다", (await pg.evaluate("() => (document.getElementById('authBirth')||{}).value")) == "830918")
            check("'카카오에서 받은 생년월일 830918' 안내", s["authBirthNoteShown"] and "830918" in (s["authBirthNote"] or ""), s["authBirthNote"])
            check("국적은 여전히 미선택(placeholder)", s["authNatIdx"] == 0, s["authNatIdx"])
            await ctx.close()

            # ── 추가: 외국인 기존 계정 → 완성 화면에 국적·비자 칸이 채워져 뜬다
            print("[7] 외국인 기존 계정 — 국적·비자 칸이 채워진 완성 화면, 생년월일만 비면 저장까지")
            foreign = dict(SAVED, nationality="VN", nationalityName="", visaType="E-9", visaUntil="2027-03-31")
            row = dict(ROW, profile=foreign)
            ctx, pg, errs = await boot(br, FakeDB(row), {"id": int(KAKAO_ID), "kakao_account": {"profile": {"nickname": "김카카오"}}})
            s = await pg.evaluate(STATE)
            vis = await pg.evaluate("() => ({visa: getComputedStyle(document.getElementById('pgVisaWrap')).display, nat: document.getElementById('pgNat').value})")
            check("국적 VN 이 선택된 채로 뜬다", s["natVal"] == "VN", s["natVal"])
            check("외국인은 비자 칸이 보인다", vis["visa"] != "none", vis)
            check("생년월일이 비어 있다", s["birth"] == "", s["birth"])
            await pg.fill("#pgBirth", "850701")
            await pg.evaluate("() => saveProfileGate()")
            await pg.wait_for_timeout(1200)
            s = await pg.evaluate(STATE)
            u = s["user"] or {}
            check("외국인도 저장 후 홈 진입", s["gateOpen"] is False and s["home"] is True, (s["gateOpen"], s["home"]))
            check("국적·비자·생년월일 모두 저장", u.get("nationality") == "VN" and u.get("visaType") == "E-9" and u.get("birth6") == "850701", u)
            check("콘솔·페이지 에러 0 (외국인)", len(errs) == 0, errs[:3])
            await ctx.close()

            # ── 추가: 이미 로그인된 기기(저장된 세션)에서도 나이·국적이 비면 게이트
            print("[8] 저장된 세션(앱 다시 열기)에서도 나이·국적이 비면 게이트가 뜬다")
            ctx, pg, errs = await boot(br, FakeDB(ROW), {"id": 1, "kakao_account": {}}, query="", init_user=SAVED)
            s = await pg.evaluate(STATE)
            check("앱을 다시 열면 완성 화면", s["gateOpen"] is True, s["gateOpen"])
            blocked = await pg.evaluate("""() => { const el = document.elementFromPoint(document.documentElement.clientWidth/2, 8); return !!(el && el.closest('#profileGateModal')); }""")
            check("게이트가 앱 화면을 덮어 조작이 막힌다", blocked is True, blocked)
            await pg.screenshot(path=f"{OUT}/04-gate-boot-360.png")
            await pg.evaluate("() => window.KingBack.action()")
            s = await pg.evaluate(STATE)
            check("뒤로가기로도 안 닫힘", s["gateOpen"] is True, s["gateOpen"])
            await ctx.close()

            await br.close()
    finally:
        srv.terminate()

    print("")
    if fails:
        print("실패 %d건: %s" % (len(fails), fails))
        sys.exit(1)
    print("✅ ALL PASS")


asyncio.run(main())

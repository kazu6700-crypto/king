"""v1.3.17 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 가짜 응답으로 처리해 운영 DB 를 건드리지 않는다.

- 라이브 배포본 = v1.3.17 (인트로 버전 · DB 배지) · 로컬 index.html 과 MD5 일치
- master 계정: 홈 상단 `👑 사업자 승인 관리` 배너 · 승인 관리 모달 (360x800)
- 일반 계정: 배너 없음 · 미승인 사업자: 승인 대기 안내
- 라이브 360x800 스크린샷 저장
"""
import asyncio, hashlib, json, os, sys
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1317"
os.makedirs(OUT, exist_ok=True)
LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_PAGE = "https://kazu6700-crypto.github.io/king/"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001", "workerType": "일반직"}
PENDING = {"name": "김사업", "phone": "01033334444", "role": "admin", "kakaoId": "8000001",
           "bizNo": "211-23-45678", "bizName": "김사업상사", "adminRequested": True,
           "adminRequestedAt": "2026-12-10T09:12:00.000Z", "adminApproved": False}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


async def open_page(p, user, stamp):
    kw = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
    b = await p.chromium.launch(**kw)
    ctx = await b.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=2, locale="ko-KR")
    seen = []

    async def fake(route):
        seen.append(route.request.url)
        body = "[]"
        if "king_users" in route.request.url:
            body = json.dumps([{"user_key": "kakao:5228290276", "name": "유용호", "phone": "01067001331",
                                "role": "admin", "is_master": True, "profile": MASTER}], ensure_ascii=False)
        await route.fulfill(status=200, content_type="application/json", body=body)

    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang','ko');"
    if user is not None:
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(user, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.goto(LIVE_PAGE + "?v=1317&cb=" + stamp, wait_until="domcontentloaded")
    await pg.wait_for_timeout(2600)
    return b, pg, errs, seen


async def main():
    live = await asyncio.get_event_loop().run_in_executor(None, lambda: None)
    import urllib.request
    raw = urllib.request.urlopen(LIVE_HTML + "?cb=" + str(int(asyncio.get_event_loop().time() * 1000))).read()
    local = open(LOCAL, "rb").read()
    live_md5 = hashlib.md5(raw).hexdigest()
    local_md5 = hashlib.md5(local).hexdigest()
    print("live md5", live_md5, "local md5", local_md5)
    check("라이브 index.html = 로컬 index.html (MD5)", live_md5 == local_md5, (live_md5, local_md5))
    check("라이브 HTML 에 v1.3.17 표기", b"v1.3.17" in raw)

    async with async_playwright() as p:
        stamp = str(int(asyncio.get_event_loop().time() * 1000))
        # 1) 인트로 (비로그인)
        b, pg, errs, seen = await open_page(p, None, stamp + "a")
        ver = await pg.evaluate("() => (document.querySelector('.intro-ver') || {}).textContent")
        check("라이브 인트로 버전 = v1.3.17", (ver or "").strip() == "v1.3.17", ver)
        await pg.screenshot(path=f"{OUT}/live-01-intro-360.png")
        await b.close()

        # 2) master — 배너 + 승인 관리 모달
        b, pg, errs, seen = await open_page(p, MASTER, stamp + "b")
        st = await pg.evaluate("""() => ({
          banner: getComputedStyle(document.getElementById('masterBanner')).display,
          badge: (document.getElementById('masterBannerBadge')||{}).textContent,
          docW: document.documentElement.scrollWidth,
          ver: (document.getElementById('dbBadge')||{}).textContent || ''
        })""")
        print("   MASTER", json.dumps(st, ensure_ascii=False))
        check("라이브 DB 배지 v1.3.17", "v1.3.17" in st["ver"], st["ver"])
        check("master 배너 표시", st["banner"] == "flex", st["banner"])
        check("360px 넘침 없음", st["docW"] <= 360, st["docW"])
        check("라이브 콘솔 에러 0", not errs, errs[:2])
        await pg.screenshot(path=f"{OUT}/live-02-master-home-360.png")
        await pg.evaluate("() => openApprove()")
        await pg.wait_for_timeout(900)
        ap = await pg.evaluate("""() => ({
          open: document.getElementById('approveModal').classList.contains('open'),
          tabs: [...document.querySelectorAll('.ap-tab span')].map(e => e.textContent.trim()),
          empty: (document.querySelector('#apList .ap-empty')||{}).innerText || '',
          docW: document.documentElement.scrollWidth,
          cardW: Math.round(document.querySelector('#approveModal .modal-card').getBoundingClientRect().width)
        })""")
        print("   APPROVE", json.dumps(ap, ensure_ascii=False))
        check("승인 관리 모달 열림", ap["open"] is True, ap["open"])
        check("필터 3종 표기", ap["tabs"] == ["승인 대기", "승인됨", "전체"], ap["tabs"])
        check("모달 360px 넘침 없음", ap["docW"] <= 362 and ap["cardW"] <= 366, (ap["docW"], ap["cardW"]))
        await pg.screenshot(path=f"{OUT}/live-03-approve-360.png")
        await b.close()

        # 3) 일반 계정 — 배너 없음
        b, pg, errs, seen = await open_page(p, WORKER, stamp + "c")
        w = await pg.evaluate("() => ({b: getComputedStyle(document.getElementById('masterBanner')).display, t: document.body.innerText})")
        check("일반 계정 배너 숨김", w["b"] == "none", w["b"])
        check("일반 계정에 승인 관리 문구 없음", "사업자 승인 관리" not in w["t"], "노출")
        await b.close()

        # 4) 미승인 사업자 — 승인 대기 안내
        b, pg, errs, seen = await open_page(p, PENDING, stamp + "d")
        await pg.evaluate("() => enterAdmin()")
        await pg.wait_for_timeout(700)
        pd = await pg.evaluate("""() => ({
          pending: document.getElementById('pendingModal').classList.contains('open'),
          admin: document.getElementById('screenAdmin').style.display,
          body: (document.getElementById('pendBody')||{}).innerText || ''
        })""")
        print("   PENDING", json.dumps(pd, ensure_ascii=False))
        check("미승인 사업자 관리자 진입 차단", pd["admin"] != "block", pd["admin"])
        check("승인 대기 안내", pd["pending"] is True and "승인 대기" in pd["body"], pd["body"])
        await pg.screenshot(path=f"{OUT}/live-04-pending-360.png")
        await b.close()

    print("\n" + ("✅ LIVE OK" if not fails else f"❌ LIVE {len(fails)} FAIL"))
    if fails:
        sys.exit(1)


asyncio.run(main())

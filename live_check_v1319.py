"""v1.3.19 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).

- 라이브 배포본 = v1.3.19 · 로컬 index.html 과 MD5 일치
- 라이브 홈 360x800: 사업자용/근무자용 라벨·짧은 부연설명·카드 사이 간격(≥20px)·넘침 없음
- `?` 도움말 안에 기능 나열(캠프 관리 · QR 및 GPS 설정 / QR 촬영 · GPS 인증 · 출퇴근 기록)
- 카드 진입(사업자용 → 관리자 화면, 근무자용 → 근무자 화면) · 콘솔 에러 0
- 라이브 360x800 스크린숏 저장
"""
import asyncio, hashlib, json, os, re, sys, urllib.request
from urllib.parse import unquote
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1319"
os.makedirs(OUT, exist_ok=True)
LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_PAGE = "https://kazu6700-crypto.github.io/king/"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"
TODAY = "2026-12-10"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001", "workerType": "일반직"}

USERS = [
    {"user_key": "kakao:5228290276", "name": "유용호", "phone": "01067001331", "role": "admin",
     "biz_no": "010-670-01331", "biz_name": "유용호", "is_master": True, "profile": MASTER},
    {"user_key": "kakao:7000001", "name": "김근무", "phone": "01022223333", "role": "worker", "profile": WORKER},
]
WS = [
    {"id": "L1", "owner_key": "kakao:5228290276", "name": "쉐프스", "work_date": TODAY, "lat": None, "lng": None,
     "pay_rates": {"일반직": 150000, "shortAddress": "이천시 호법면 동산리"}},
]
ATT = [
    {"id": "LA1", "ws_id": "L1", "worker_key": "kakao:7000001", "worker_phone": "01022223333", "worker_name": "김근무",
     "work_date": TODAY, "status": "checked_in", "check_in_time": "08:02"},
]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self):
        self.urls, self.writes = [], []

    @staticmethod
    def _eq(q, name):
        m = re.search(name + r"=eq\.([^&]+)", q)
        return unquote(m.group(1)) if m else None

    @staticmethod
    def _in(q, name):
        m = re.search(name + r"=in\.\(([^)]*)\)", q)
        return set(unquote(x) for x in m.group(1).split(",") if x) if m else None

    async def handle(self, route):
        req = route.request
        url = req.url
        self.urls.append(url)
        if req.method != "GET":
            self.writes.append({"m": req.method, "url": url, "body": req.post_data or ""})
            return await route.fulfill(status=201 if req.method == "POST" else 204, content_type="application/json", body="[]")
        q = url.split("?", 1)[1] if "?" in url else ""
        table = url.split("/rest/v1/", 1)[1].split("?", 1)[0] if "/rest/v1/" in url else ""
        rows = []
        if table == "king_users":
            rows = USERS
            k = self._eq(q, "user_key")
            if k:
                rows = [r for r in rows if r["user_key"] == k]
        elif table == "king_workspaces":
            rows = WS
            ok = self._eq(q, "owner_key")
            ids = self._in(q, "id")
            if ok is not None:
                rows = [r for r in rows if r["owner_key"] == ok]
            elif ids is not None:
                rows = [r for r in rows if r["id"] in ids]
        elif table == "king_attendance":
            rows = ATT
            ids = self._in(q, "ws_id")
            wk = self._eq(q, "worker_key")
            if ids is not None:
                rows = [r for r in rows if r["ws_id"] in ids]
            elif wk is not None:
                rows = [r for r in rows if r["worker_key"] == wk]
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows, ensure_ascii=False))


async def open_page(p, user, stamp, lang="ko"):
    kw = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
    b = await p.chromium.launch(**kw)
    ctx = await b.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=2, locale="ko-KR")
    db = FakeDB()
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def empty(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")

    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang',%s);" % json.dumps(lang))
    if user is not None:
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(user, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.goto(LIVE_PAGE + "?v=1319&cb=" + stamp, wait_until="domcontentloaded")
    await pg.wait_for_timeout(3000)
    return b, pg, errs, db


CARD = """() => {
  const a = document.querySelector('.role-admin'), w = document.querySelector('.role-worker');
  const b = el => { const r = el.getBoundingClientRect(); return {x:+r.x.toFixed(1), w:+r.width.toFixed(1), right:+r.right.toFixed(1), bottom:+r.bottom.toFixed(1)}; };
  const ad = a.querySelector('p[data-i18n="home.admin_desc"]'), wd = w.querySelector('p[data-i18n="home.worker_desc"]');
  return {
    adminTitle: a.querySelector('h3 span[data-i18n="home.admin_title"]').textContent.trim(),
    adminDesc: ad.textContent.trim(), workerTitle: w.querySelector('h3 span[data-i18n="home.worker_title"]').textContent.trim(),
    workerDesc: wd.textContent.trim(),
    adminColor: getComputedStyle(ad).color, workerColor: getComputedStyle(wd).color,
    gap: +((w.getBoundingClientRect().top) - a.getBoundingClientRect().bottom).toFixed(1),
    ab: b(a), wb: b(w), docW: document.documentElement.scrollWidth,
    home: document.getElementById('screenHome').style.display,
    badge: (document.getElementById('dbBadge')||{}).textContent || ''
  };
}"""


async def main():
    raw = urllib.request.urlopen(LIVE_HTML + "?cb=" + str(int(asyncio.get_event_loop().time() * 1000))).read()
    local = open(LOCAL, "rb").read()
    live_md5, local_md5 = hashlib.md5(raw).hexdigest(), hashlib.md5(local).hexdigest()
    print("live md5", live_md5, "local md5", local_md5)
    check("라이브 index.html = 로컬 index.html (MD5)", live_md5 == local_md5, (live_md5, local_md5))
    check("라이브 HTML 에 v1.3.19 표기", b"v1.3.19" in raw)

    async with async_playwright() as p:
        stamp = str(int(asyncio.get_event_loop().time() * 1000))
        # 1) 인트로
        b, pg, errs, db = await open_page(p, None, stamp + "a")
        ver = await pg.evaluate("() => (document.querySelector('.intro-ver') || {}).textContent")
        check("라이브 인트로 버전 = v1.3.19", (ver or "").strip() == "v1.3.19", ver)
        await b.close()

        # 2) master 홈 — 카드 워딩·간격·색
        b, pg, errs, db = await open_page(p, MASTER, stamp + "b")
        s = await pg.evaluate(CARD)
        print("   LIVE-HOME", json.dumps(s, ensure_ascii=False))
        check("라이브 사업자용 라벨", s["adminTitle"] == "사업자용", s["adminTitle"])
        check("라이브 근무자용 라벨", s["workerTitle"] == "근무자용", s["workerTitle"])
        check("라이브 사업자용 부연설명", s["adminDesc"] == "관리자만 클릭하세요", s["adminDesc"])
        check("라이브 근무자용 부연설명", s["workerDesc"] == "출퇴근 시 클릭하세요", s["workerDesc"])
        check("라이브 카드 사이 간격 ≥ 20px", s["gap"] >= 20, s["gap"])
        check("라이브 360px 넘침 없음", s["docW"] <= 360 and s["ab"]["right"] <= 360.5 and s["wb"]["right"] <= 360.5,
              (s["docW"], s["ab"], s["wb"]))
        check("라이브 부연설명 색(사업자=파랑 진한 톤)", s["adminColor"].startswith("rgb(29, 78, 216"), s["adminColor"])
        check("라이브 부연설명 색(근무자=초록 진한 톤)", s["workerColor"].startswith("rgb(4, 120, 87"), s["workerColor"])
        check("라이브 DB 배지 v1.3.19", "v1.3.19" in s["badge"], s["badge"])
        await pg.screenshot(path=f"{OUT}/live-01-home-360.png")
        await pg.screenshot(path=f"{OUT}/live-02-home-360-full.png", full_page=True)

        # 3) ? 도움말 — 기능 나열
        await pg.evaluate("() => openHelp(null,'home.admin')")
        await pg.wait_for_timeout(600)
        ha = await pg.evaluate("() => ({open: document.getElementById('helpModal').classList.contains('open'), t: document.getElementById('helpBody').innerText})")
        check("라이브 사업자용 도움말 열림", ha["open"], ha["open"])
        check("도움말에 '캠프 관리 · QR 및 GPS 설정'", "캠프 관리 · QR 및 GPS 설정" in ha["t"], ha["t"][:100])
        await pg.screenshot(path=f"{OUT}/live-03-help-business.png")
        await pg.evaluate("() => closeHelp()")
        await pg.wait_for_timeout(200)
        await pg.evaluate("() => openHelp(null,'home.worker')")
        await pg.wait_for_timeout(600)
        hw = await pg.evaluate("() => ({open: document.getElementById('helpModal').classList.contains('open'), t: document.getElementById('helpBody').innerText})")
        check("라이브 근무자용 도움말 열림", hw["open"], hw["open"])
        check("도움말에 'QR 촬영 · GPS 인증 · 출퇴근 기록'", "QR 촬영 · GPS 인증 · 출퇴근 기록" in hw["t"], hw["t"][:100])
        await pg.screenshot(path=f"{OUT}/live-04-help-worker.png")
        await pg.evaluate("() => closeHelp()")
        await pg.wait_for_timeout(200)

        # 4) 진입
        await pg.locator(".role-admin").click(position={"x": 60, "y": 30})
        await pg.wait_for_timeout(1400)
        nav = await pg.evaluate("() => ({a: document.getElementById('screenAdmin').style.display, h: document.getElementById('screenHome').style.display})")
        check("라이브 사업자용 카드 → 관리자 화면", nav["a"] == "block" and nav["h"] != "block", nav)
        await pg.evaluate("() => goHome()")
        await pg.wait_for_timeout(900)
        await pg.locator(".role-worker").click(position={"x": 60, "y": 30})
        await pg.wait_for_timeout(1400)
        nav2 = await pg.evaluate("() => ({w: document.getElementById('screenWorker').style.display, h: document.getElementById('screenHome').style.display})")
        check("라이브 근무자용 카드 → 근무자 화면", nav2["w"] == "block" and nav2["h"] != "block", nav2)
        check("라이브 콘솔 에러 0", not errs, errs[:2])
        check("모든 요청이 가짜 Supabase", all(u.startswith("https://sojlcsdrmgqxykokocoj.supabase.co/") for u in db.urls), db.urls[:2])
        await b.close()

        # 5) 영어 홈 — 번역 렌더
        b, pg, errs, db = await open_page(p, MASTER, stamp + "c", lang="en")
        se = await pg.evaluate(CARD)
        print("   LIVE-EN", json.dumps({k: se[k] for k in ("adminTitle", "adminDesc", "workerTitle", "workerDesc")}, ensure_ascii=False))
        check("영어 라벨/부연설명 렌더", se["adminTitle"] == "For business" and se["adminDesc"] == "Managers only — tap here"
              and se["workerDesc"] == "Tap when checking in or out", se)
        check("영어 360px 넘침 없음", se["docW"] <= 360, se["docW"])
        await pg.screenshot(path=f"{OUT}/live-05-home-en-360.png")
        await b.close()

        # 6) 근무자 계정 홈
        b, pg, errs, db = await open_page(p, WORKER, stamp + "d")
        sw = await pg.evaluate(CARD)
        check("근무자 계정 홈 문구 동일", sw["adminTitle"] == "사업자용" and sw["workerDesc"] == "출퇴근 시 클릭하세요",
              (sw["adminTitle"], sw["workerDesc"]))
        check("근무자 계정 콘솔 에러 0", not errs, errs[:2])
        await b.close()

    print("\n" + ("✅ LIVE OK" if not fails else f"❌ LIVE {len(fails)} FAIL"))
    if fails:
        sys.exit(1)


asyncio.run(main())

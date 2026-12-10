"""v1.3.18 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 가짜 응답으로 처리해 운영 DB 를 건드리지 않는다.

- 라이브 배포본 = v1.3.18 (인트로 버전 · DB 배지) · 로컬 index.html 과 MD5 일치
- master 계정: 홈 `📊 운영 현황` 배너 → 운영 현황 모달(요약 4칸 + 캠프별 행) 360x800
- 일반 계정: 운영 현황 진입점 없음
- 라이브 360x800 스크린샷 저장
"""
import asyncio, hashlib, json, os, re, sys, urllib.request
from urllib.parse import unquote
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1318"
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
    {"user_key": "kakao:8000002", "name": "박사장", "phone": "01077778888", "role": "admin",
     "biz_no": "123-45-67890", "biz_name": "박승인물산", "is_master": False,
     "profile": {"name": "박사장", "plan": "paid", "adminApproved": True}},
    {"user_key": "kakao:8000003", "name": "이근무", "phone": "01055556666", "role": "worker", "profile": {"name": "이근무"}},
    {"user_key": "kakao:8000004", "name": "최유료", "phone": "01066667777", "role": "worker", "profile": {"name": "최유료", "isPaid": True}},
]
WS = [
    {"id": "L1", "owner_key": "kakao:5228290276", "name": "쉐프스", "work_date": TODAY, "lat": None, "lng": None,
     "pay_rates": {"일반직": 150000, "shortAddress": "이천시 호법면 동산리"}},
    {"id": "L2", "owner_key": "kakao:5228290276", "name": "쉐프스", "work_date": "2026-12-09", "lat": None, "lng": None, "pay_rates": {"일반직": 150000}},
    {"id": "L3", "owner_key": "kakao:8000002", "name": "부산 항만 2부두", "work_date": TODAY, "lat": 35.1, "lng": 129.0, "pay_rates": {"일반직": 150000}},
    {"id": "L4", "owner_key": "kakao:8000002", "name": "김해 창고", "work_date": "2026-12-01", "lat": None, "lng": None, "pay_rates": {"일반직": 150000}},
]
ATT = [
    {"id": "LA1", "ws_id": "L1", "worker_key": "kakao:8000003", "worker_phone": "01055556666", "worker_name": "이근무", "work_date": TODAY, "check_in_time": "08:02"},
    {"id": "LA2", "ws_id": "L1", "worker_key": "kakao:8000004", "worker_phone": "01066667777", "worker_name": "최유료", "work_date": TODAY, "check_in_time": None},
    {"id": "LA3", "ws_id": "L3", "worker_key": "kakao:8000003", "worker_phone": "01055556666", "worker_name": "이근무", "work_date": TODAY, "check_in_time": "07:55"},
    {"id": "LA4", "ws_id": "L4", "worker_key": "kakao:8000004", "worker_phone": "01066667777", "worker_name": "최유료", "work_date": "2026-12-01", "check_in_time": None},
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


async def open_page(p, user, stamp):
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
    init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang','ko');"
    if user is not None:
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(user, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.goto(LIVE_PAGE + "?v=1318&cb=" + stamp, wait_until="domcontentloaded")
    await pg.wait_for_timeout(2800)
    return b, pg, errs, db


async def main():
    raw = urllib.request.urlopen(LIVE_HTML + "?cb=" + str(int(asyncio.get_event_loop().time() * 1000))).read()
    local = open(LOCAL, "rb").read()
    live_md5, local_md5 = hashlib.md5(raw).hexdigest(), hashlib.md5(local).hexdigest()
    print("live md5", live_md5, "local md5", local_md5)
    check("라이브 index.html = 로컬 index.html (MD5)", live_md5 == local_md5, (live_md5, local_md5))
    check("라이브 HTML 에 v1.3.18 표기", b"v1.3.18" in raw)

    async with async_playwright() as p:
        stamp = str(int(asyncio.get_event_loop().time() * 1000))
        # 1) 인트로
        b, pg, errs, db = await open_page(p, None, stamp + "a")
        ver = await pg.evaluate("() => (document.querySelector('.intro-ver') || {}).textContent")
        check("라이브 인트로 버전 = v1.3.18", (ver or "").strip() == "v1.3.18", ver)
        await pg.screenshot(path=f"{OUT}/live-01-intro-360.png")
        await b.close()

        # 2) master — 운영 현황 배너 → 모달
        b, pg, errs, db = await open_page(p, MASTER, stamp + "b")
        st = await pg.evaluate("""() => ({
          banner: getComputedStyle(document.getElementById('masterOpsBanner')).display,
          appr: getComputedStyle(document.getElementById('masterBanner')).display,
          docW: document.documentElement.scrollWidth,
          badge: (document.getElementById('dbBadge')||{}).textContent || ''
        })""")
        print("   MASTER", json.dumps(st, ensure_ascii=False))
        check("라이브 DB 배지 v1.3.18", "v1.3.18" in st["badge"], st["badge"])
        check("master 운영 현황 배너 표시", st["banner"] == "flex", st["banner"])
        check("360px 넘침 없음", st["docW"] <= 360, st["docW"])
        await pg.screenshot(path=f"{OUT}/live-02-master-home-360.png")
        await pg.evaluate("() => openOps()")
        await pg.wait_for_timeout(1200)
        op = await pg.evaluate("""() => ({
          open: document.getElementById('opsStatsModal').classList.contains('open'),
          members: (document.getElementById('opsSumMembers')||{}).textContent,
          membersSub: (document.getElementById('opsSumMembersSub')||{}).textContent,
          camps: (document.getElementById('opsSumCamps')||{}).textContent,
          campsSub: (document.getElementById('opsSumCampsSub')||{}).textContent,
          rows: [...document.querySelectorAll('#opsList .ops-row .ops-name')].map(e => e.textContent),
          docW: document.documentElement.scrollWidth,
          cardW: Math.round(document.querySelector('#opsStatsModal .modal-card').getBoundingClientRect().width)
        })""")
        print("   OPS", json.dumps(op, ensure_ascii=False))
        check("운영 현황 모달 열림", op["open"] is True, op["open"])
        check("전체 회원수 4명(무료 2·유료 2)", op["members"] == "4명" and op["membersSub"] == "무료 2유료 2", (op["members"], op["membersSub"]))
        check("전체 캠프 3개 · 활성 2", op["camps"] == "3개" and op["campsSub"] == "활성 2", (op["camps"], op["campsSub"]))
        check("캠프 3행", len(op["rows"]) == 3, op["rows"])
        check("모달 360px 넘침 없음", op["docW"] <= 362 and op["cardW"] <= 366, (op["docW"], op["cardW"]))
        check("라이브 콘솔 에러 0", not errs, errs[:2])
        await pg.screenshot(path=f"{OUT}/live-03-ops-360.png")
        await b.close()

        # 3) 일반 계정 — 배너 없음
        b, pg, errs, db = await open_page(p, WORKER, stamp + "c")
        w = await pg.evaluate("() => ({b: getComputedStyle(document.getElementById('masterOpsBanner')).display, t: document.body.innerText})")
        check("일반 계정 운영 현황 배너 숨김", w["b"] == "none", w["b"])
        check("일반 계정에 운영 현황 문구 없음", "운영 현황" not in w["t"], "노출")
        await b.close()

    print("\n" + ("✅ LIVE OK" if not fails else f"❌ LIVE {len(fails)} FAIL"))
    if fails:
        sys.exit(1)


asyncio.run(main())

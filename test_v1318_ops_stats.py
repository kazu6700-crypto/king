"""v1.3.18 — master 전용 '📊 운영 현황' 메뉴 검증.

- master(유용호 · 01067001331)에게만: 홈 배너 · ⚙ 설정 카드 · 관리자 화면 상단 버튼
- 일반 근무자·미승인 사업자·비로그인에서는 진입점 숨김, openOps() 직접 호출도 토스트로 차단
- 상단 요약: 전체 회원수(무료/유료) · 전체 캠프 수량(활성) · 오늘 출근 · 누적 출근
- 캠프별 행: 캠프명 · 위치(shortAddress/좌표/미등록) · 인원 · 무료/유료 구분 · 오늘 인원 · 사업자 정보
- 검색(캠프명·위치·사업자) · 정렬(최근순/인원순) · 새로고침
- 10개 언어 i18n · 360px 레이아웃 · 콘솔 에러 0 · 운영 Supabase 쓰기 0(모든 요청 가짜 응답)
"""
import asyncio, json, os, re, subprocess, sys
from urllib.parse import unquote
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1318"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8819
BASE = f"http://127.0.0.1:{PORT}/index.html"
TODAY = "2026-12-10"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True, "nationality": "KR"}
MASTER_KEY = "kakao:5228290276"
OWNER2 = {"name": "박사장", "phone": "01077778888", "role": "admin", "kakaoId": "8000002",
          "bizNo": "123-45-67890", "bizName": "박승인물산", "bizVerified": True,
          "adminRequested": True, "adminApproved": True, "plan": "paid", "nationality": "KR"}
OWNER2_KEY = "kakao:8000002"
WORKER1 = {"name": "이근무", "phone": "01055556666", "role": "worker", "kakaoId": "8000003",
           "workerType": "일반직", "nationality": "KR"}
WORKER1_KEY = "kakao:8000003"
WORKER2 = {"name": "최유료", "phone": "01066667777", "role": "worker", "kakaoId": "8000004",
           "workerType": "일반직", "isPaid": True, "nationality": "KR"}
WORKER2_KEY = "kakao:8000004"
WORKER3 = {"name": "김무료", "phone": "01088889999", "role": "worker", "kakaoId": "8000005",
           "workerType": "일반직", "nationality": "KR"}
WORKER3_KEY = "kakao:8000005"

USERS = [
    {"user_key": MASTER_KEY, "name": "유용호", "phone": "01067001331", "role": "admin",
     "biz_no": "010-670-01331", "biz_name": "유용호", "is_master": True, "profile": MASTER},
    {"user_key": OWNER2_KEY, "name": "박사장", "phone": "01077778888", "role": "admin",
     "biz_no": "123-45-67890", "biz_name": "박승인물산", "is_master": False, "profile": OWNER2},
    {"user_key": WORKER1_KEY, "name": "이근무", "phone": "01055556666", "role": "worker", "profile": WORKER1},
    {"user_key": WORKER2_KEY, "name": "최유료", "phone": "01066667777", "role": "worker", "profile": WORKER2},
    {"user_key": WORKER3_KEY, "name": "김무료", "phone": "01088889999", "role": "worker", "profile": WORKER3},
]

WS = [
    {"id": "W1", "owner_key": MASTER_KEY, "name": "쉐프스", "work_date": TODAY,
     "lat": None, "lng": None, "gps_radius": 150, "pay_rates": {"일반직": 150000, "shortAddress": "이천시 호법면 동산리"}},
    {"id": "W2", "owner_key": MASTER_KEY, "name": "쉐프스", "work_date": "2026-12-09",
     "lat": None, "lng": None, "gps_radius": 150, "pay_rates": {"일반직": 150000}},
    {"id": "W3", "owner_key": OWNER2_KEY, "name": "부산 항만 2부두", "work_date": TODAY,
     "lat": 35.1, "lng": 129.0, "gps_radius": 200, "pay_rates": {"일반직": 150000}},
    {"id": "W4", "owner_key": OWNER2_KEY, "name": "김해 창고", "work_date": "2026-12-01",
     "lat": None, "lng": None, "gps_radius": 150, "pay_rates": {"일반직": 150000}},
    {"id": "W5", "owner_key": MASTER_KEY, "name": "인천 물류", "work_date": "2026-12-01",
     "lat": None, "lng": None, "gps_radius": 150, "pay_rates": {"일반직": 150000, "shortAddress": "인천 서구 오류동"}},
]

ATT = [
    {"id": "A1", "ws_id": "W1", "ws_name": "쉐프스", "worker_key": WORKER1_KEY, "worker_phone": "01055556666",
     "worker_name": "이근무", "job_type": "일반직", "work_date": TODAY, "status": "checked_in", "check_in_time": "08:02"},
    {"id": "A2", "ws_id": "W1", "ws_name": "쉐프스", "worker_key": WORKER2_KEY, "worker_phone": "01066667777",
     "worker_name": "최유료", "job_type": "일반직", "work_date": TODAY, "status": "waiting", "check_in_time": None},
    {"id": "A3", "ws_id": "W3", "ws_name": "부산 항만 2부두", "worker_key": WORKER3_KEY, "worker_phone": "01088889999",
     "worker_name": "김무료", "job_type": "일반직", "work_date": TODAY, "status": "checked_in", "check_in_time": "07:55"},
    {"id": "A4", "ws_id": "W2", "ws_name": "쉐프스", "worker_key": WORKER1_KEY, "worker_phone": "01055556666",
     "worker_name": "이근무", "job_type": "일반직", "work_date": "2026-12-09", "status": "checked_out", "check_in_time": "08:00"},
    {"id": "A5", "ws_id": "W4", "ws_name": "김해 창고", "worker_key": WORKER2_KEY, "worker_phone": "01066667777",
     "worker_name": "최유료", "job_type": "일반직", "work_date": "2026-12-01", "status": "waiting", "check_in_time": None},
    {"id": "A6", "ws_id": "W5", "ws_name": "인천 물류", "worker_key": WORKER1_KEY, "worker_phone": "01055556666",
     "worker_name": "이근무", "job_type": "일반직", "work_date": "2026-12-01", "status": "checked_out", "check_in_time": "08:10"},
    {"id": "A7", "ws_id": "W5", "ws_name": "인천 물류", "worker_key": WORKER2_KEY, "worker_phone": "01066667777",
     "worker_name": "최유료", "job_type": "일반직", "work_date": "2026-12-01", "status": "checked_out", "check_in_time": "08:11"},
    {"id": "A8", "ws_id": "W5", "ws_name": "인천 물류", "worker_key": WORKER3_KEY, "worker_phone": "01088889999",
     "worker_name": "김무료", "job_type": "일반직", "work_date": "2026-12-01", "status": "checked_out", "check_in_time": "08:12"},
]

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
OPS_KEYS = ["ops.title", "ops.banner_desc", "ops.set_note", "ops.open_btn", "ops.admin_btn", "ops.desc",
            "ops.search", "ops.members", "ops.camps", "ops.today", "ops.cumulative", "ops.free", "ops.paid",
            "ops.active", "ops.people_value", "ops.camps_value", "ops.people_n", "ops.today_n", "ops.owner",
            "ops.no_owner", "ops.no_loc", "ops.empty", "ops.loading", "ops.fail", "ops.master_only",
            "ops.sort_recent", "ops.sort_members", "ops.latest", "ops.rows_n", "ops.set_state", "help.ops"]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    """Supabase REST 흉내 — 고정 시드, 쓰기는 기록만 하고 밖으로 나가지 않는다(운영 DB 보호)."""

    def __init__(self, users=None, workspaces=None, attendance=None):
        self.users = json.loads(json.dumps(users if users is not None else USERS, ensure_ascii=False))
        self.ws = json.loads(json.dumps(workspaces if workspaces is not None else WS, ensure_ascii=False))
        self.att = json.loads(json.dumps(attendance if attendance is not None else ATT, ensure_ascii=False))
        self.gets, self.writes, self.urls = [], [], []

    @staticmethod
    def _eq(q, name):
        m = re.search(name + r"=eq\.([^&]+)", q)
        return unquote(m.group(1)) if m else None

    @staticmethod
    def _in(q, name):
        m = re.search(name + r"=in\.\(([^)]*)\)", q)
        if not m:
            return None
        return set(unquote(x) for x in m.group(1).split(",") if x)

    async def handle(self, route):
        req = route.request
        url = req.url
        self.urls.append(url)
        q = url.split("?", 1)[1] if "?" in url else ""
        table = url.split("/rest/v1/", 1)[1].split("?", 1)[0] if "/rest/v1/" in url else ""
        if req.method != "GET":
            self.writes.append({"m": req.method, "table": table, "body": req.post_data or ""})
            if req.method == "POST" and table == "king_users":
                try:
                    data = json.loads(req.post_data or "[]")
                    for item in (data if isinstance(data, list) else [data]):
                        key = (item or {}).get("user_key")
                        found = next((r for r in self.users if r["user_key"] == key), None)
                        if found is None and key:
                            found = {"user_key": key}
                            self.users.append(found)
                        if found is not None:
                            found.update(item)
                except Exception:
                    pass
            code = 201 if req.method == "POST" else 204
            return await route.fulfill(status=code, content_type="application/json", body="[]")
        self.gets.append(url)
        rows = []
        if table == "king_users":
            rows = self.users
            key = self._eq(q, "user_key")
            keys = self._in(q, "user_key")
            if key is not None:
                rows = [r for r in rows if r["user_key"] == key]
            elif keys is not None:
                rows = [r for r in rows if r["user_key"] in keys]
        elif table == "king_workspaces":
            rows = self.ws
            ok = self._eq(q, "owner_key")
            ids = self._in(q, "id")
            if ok is not None:
                rows = [r for r in rows if (r.get("owner_key") or "") == ok]
            elif ids is not None:
                rows = [r for r in rows if r["id"] in ids]
        elif table == "king_attendance":
            rows = self.att
            ids = self._in(q, "ws_id")
            wk = self._eq(q, "worker_key")
            if ids is not None:
                rows = [r for r in rows if r["ws_id"] in ids]
            elif wk is not None:
                rows = [r for r in rows if (r.get("worker_key") or "") == wk]
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows, ensure_ascii=False))


async def boot(p, db, user=None, lang="ko", width=360, height=800):
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists(CHROME):
        kw["executable_path"] = CHROME
    b = await p.chromium.launch(**kw)
    ctx = await b.new_context(viewport={"width": width, "height": height}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")

    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)
    await ctx.route("**://api.odcloud.kr/**", lambda route: route.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01", "b_stt": "계속사업자"}}]})))
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang',%s);" % json.dumps(lang)
    if user is not None:
        init += ("if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);"
                 % json.dumps(json.dumps(user, ensure_ascii=False)))
    await pg.add_init_script(init)
    await pg.goto(BASE)
    await pg.wait_for_timeout(2000)
    return b, pg, errs


STATE = """() => {
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), right: +r.right.toFixed(1)}; };
  const disp = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display : null; };
  const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const rows = [...document.querySelectorAll('#opsList .ops-row')].map(r => ({
    key: r.getAttribute('data-key'),
    name: (r.querySelector('.ops-name')||{}).textContent || '',
    loc: (r.querySelector('.ops-loc')||{}).textContent || '',
    owner: (r.querySelector('.ops-owner')||{}).textContent || '',
    stats: (r.querySelector('.ops-stats')||{}).textContent || '',
    meta: (r.querySelector('.ops-meta')||{}).textContent || ''
  }));
  const modal = document.getElementById('opsStatsModal');
  const reloadBtn = document.getElementById('opsReloadBtn');
  const rb = reloadBtn ? reloadBtn.getBoundingClientRect() : null;
  return {
    opsBanner: disp('masterOpsBanner'), opsCard: disp('masterOpsSetCard'), masterBanner: disp('masterBanner'),
    adminRow: disp('adminMasterRow'),
    bannerBox: box(document.getElementById('masterOpsBanner')),
    cardState: txt('masterOpsSetState'),
    opsOpen: !!(modal && modal.classList.contains('open')),
    modalBox: box(modal ? modal.querySelector('.modal-card') : null),
    reloadBtn: rb ? {y: +rb.y.toFixed(1), b: +rb.bottom.toFixed(1)} : null,
    desc: txt('opsDesc'), placeholder: (document.getElementById('opsSearch')||{}).placeholder,
    sumMembers: txt('opsSumMembers'), sumMembersSub: txt('opsSumMembersSub'),
    sumCamps: txt('opsSumCamps'), sumCampsSub: txt('opsSumCampsSub'),
    sumToday: txt('opsSumToday'), sumCum: txt('opsSumCumulative'),
    rows: rows,
    empty: (document.querySelector('#opsList .ops-empty')||{}).innerText || '',
    sortRecent: ((document.getElementById('opsSortRecent')||{}).className) || '',
    sortMembers: ((document.getElementById('opsSortMembers')||{}).className) || '',
    toast: ((document.getElementById('toastBox') || {}).innerText) || '',
    docW: document.documentElement.scrollWidth,
    bodyText: document.body.innerText,
    foot: (document.getElementById('appFootTop')||{}).textContent || '',
    dbBadge: (document.getElementById('dbBadge')||{}).textContent || '',
    title: (document.getElementById('opsTitle')||{}).textContent || ''
  };
}"""


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. master 홈 — 전용 진입점 ══════════════════════════════
            print("[A] master — 홈 배너 · 설정 카드 · 관리자 버튼 노출")
            db = FakeDB()
            b, pg, errs = await boot(p, db, user=MASTER)
            s = await pg.evaluate(STATE)
            print("   A", json.dumps({k: s[k] for k in ("opsBanner", "opsCard", "masterBanner", "bannerBox", "docW")}, ensure_ascii=False))
            check("master 홈 운영 현황 배너", s["opsBanner"] == "flex", s["opsBanner"])
            check("기존 승인 관리 배너도 유지", s["masterBanner"] == "flex", s["masterBanner"])
            check("배너 360px 안", s["bannerBox"] and s["bannerBox"]["w"] <= 360 and s["bannerBox"]["right"] <= 360.5, s["bannerBox"])
            check("360px 넘침 없음", s["docW"] <= 360, s["docW"])
            check("버전 v1.3.21 DB 배지", "v1.3.21" in (s["dbBadge"] or ""), s["dbBadge"])
            await pg.screenshot(path=f"{OUT}/01-master-home.png")

            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(400)
            s2 = await pg.evaluate(STATE)
            check("설정에 운영 현황 카드", s2["opsCard"] == "block", s2["opsCard"])
            await pg.screenshot(path=f"{OUT}/02-master-settings.png", full_page=True)

            await pg.evaluate("() => goHome(); openRole('admin')")
            await pg.wait_for_timeout(700)
            s3 = await pg.evaluate(STATE)
            check("관리자 화면 상단 운영 현황 버튼", s3["adminRow"] == "block" and "📊" in (s3["bodyText"] or ""), (s3["adminRow"],))

            # ══ B. 운영 현황 모달 — 요약·캠프별 행 ═══════════════════════
            print("[B] 운영 현황 — 전체 회원(무료/유료) · 캠프 수량 · 캠프별 위치/인원/무료·유료")
            writes_before = len(db.writes)
            await pg.evaluate("() => openOps()")
            await pg.wait_for_timeout(1100)
            m = await pg.evaluate(STATE)
            print("   B", json.dumps({k: m[k] for k in ("sumMembers", "sumMembersSub", "sumCamps", "sumCampsSub", "sumToday", "sumCum", "cardState")}, ensure_ascii=False))
            print("   rows", json.dumps([{ "name": r["name"], "loc": r["loc"], "stats": r["stats"]} for r in m["rows"]], ensure_ascii=False))
            check("모달 열림", m["opsOpen"] is True, m["opsOpen"])
            check("안내 문구(읽기 전용)", "읽기 전용" in (m["desc"] or ""), m["desc"])
            check("검색 placeholder", m["placeholder"] == "캠프명·위치·사업자 검색", m["placeholder"])
            check("전체 회원수 5명", m["sumMembers"] == "5명", m["sumMembers"])
            check("무료 3 · 유료 2", m["sumMembersSub"] == "무료 3유료 2", m["sumMembersSub"])
            check("전체 캠프 4개", m["sumCamps"] == "4개", m["sumCamps"])
            check("활성 2", m["sumCampsSub"] == "활성 2", m["sumCampsSub"])
            check("오늘 출근 2명", m["sumToday"] == "2명", m["sumToday"])
            check("누적 출근 3명", m["sumCum"] == "3명", m["sumCum"])
            check("캠프 4행", len(m["rows"]) == 4, m["rows"])
            by = {r["name"]: r for r in m["rows"]}
            c = by.get("쉐프스") or {}
            print("   쉐프스", json.dumps(c, ensure_ascii=False))
            check("쉐프스 위치 = 시읍면리", "이천시 호법면 동산리" in (c.get("loc") or ""), c.get("loc"))
            check("쉐프스 인원 2명 · 무료 1 · 유료 1 · 오늘 1", all(x in (c.get("stats") or "") for x in ("인원 2명", "무료 1", "유료 1", "오늘 1명")), c.get("stats"))
            check("쉐프스 사업자 정보", "유용호" in (c.get("owner") or ""), c.get("owner"))
            check("쉐프스 최근 운영일·캠프 2회", "2026-12-10" in (c.get("meta") or "") and "캠프 2회" in (c.get("meta") or ""), c.get("meta"))
            bu = by.get("부산 항만 2부두") or {}
            print("   부산", json.dumps(bu, ensure_ascii=False))
            check("좌표 캠프는 위도·경도 표시", "35.1000" in (bu.get("loc") or "") and "129.0000" in (bu.get("loc") or ""), bu.get("loc"))
            check("부산 인원 1명 · 무료 1 · 유료 0", all(x in (bu.get("stats") or "") for x in ("인원 1명", "무료 1", "유료 0")), bu.get("stats"))
            check("부산 사업자 = 박사장 · 박승인물산 · 사업자번호", all(x in (bu.get("owner") or "") for x in ("박사장", "박승인물산", "123-45-67890")), bu.get("owner"))
            kh = by.get("김해 창고") or {}
            check("위치 없으면 '위치 미등록'", "위치 미등록" in (kh.get("loc") or ""), kh.get("loc"))
            check("김해 유료 1 · 무료 0", all(x in (kh.get("stats") or "") for x in ("유료 1", "무료 0")), kh.get("stats"))
            check("모달 카드 360px 안", m["modalBox"]["w"] <= 366 and m["docW"] <= 362, (m["modalBox"], m["docW"]))
            await pg.screenshot(path=f"{OUT}/03-ops-overview.png")
            check("설정 카드 상태 = 회원 5명 · 캠프 4개", m["cardState"] == "회원 5명 · 캠프 4개", m["cardState"])

            # ══ C. 검색 ════════════════════════════════════════════════
            print("[C] 검색 — 캠프명 · 사업자명 · 결과 없음")
            await pg.fill("#opsSearch", "부산")
            await pg.wait_for_timeout(350)
            sr = await pg.evaluate(STATE)
            check("캠프명 검색 1행", len(sr["rows"]) == 1 and sr["rows"][0]["name"] == "부산 항만 2부두", sr["rows"])
            await pg.fill("#opsSearch", "박사장")
            await pg.wait_for_timeout(350)
            sr2 = await pg.evaluate(STATE)
            check("사업자명 검색 2행", len(sr2["rows"]) == 2 and all("박사장" in r["owner"] for r in sr2["rows"]), sr2["rows"])
            await pg.fill("#opsSearch", "없는캠프")
            await pg.wait_for_timeout(300)
            sr3 = await pg.evaluate(STATE)
            check("결과 없음 안내", sr3["empty"] == "표시할 캠프가 없어요.", sr3["empty"])
            await pg.fill("#opsSearch", "")
            await pg.wait_for_timeout(250)

            # ══ D. 정렬 ════════════════════════════════════════════════
            print("[D] 정렬 — 최근순 ↔ 인원순")
            recent = [r["name"] for r in (await pg.evaluate(STATE))["rows"]]
            await pg.evaluate("() => setOpsSort('members')")
            await pg.wait_for_timeout(350)
            dm = await pg.evaluate(STATE)
            bymem = [r["name"] for r in dm["rows"]]
            print("   recent", recent, "members", bymem)
            check("인원순 1위 = 인원 3명 인천 물류", bymem[0] == "인천 물류", bymem)
            check("최근순 1위 = 오늘 캠프", recent[0] in ("쉐프스", "부산 항만 2부두"), recent)
            check("인원순 버튼 활성 표시", "on" in dm["sortMembers"], dm["sortMembers"])
            await pg.screenshot(path=f"{OUT}/04-ops-sort-members.png")
            await pg.evaluate("() => setOpsSort('recent')")
            await pg.wait_for_timeout(300)

            # ══ E. 쓰기 0회 · 새로고침 ═══════════════════════════════════
            print("[E] 읽기 전용 — 운영 DB 쓰기 0 · 새로고침")
            writes_after = len(db.writes)
            check("운영 현황 조회 중 쓰기 0회", writes_after == writes_before, (writes_before, writes_after, db.writes))
            check("세 테이블 모두 조회", all(any(t in u for u in db.gets) for t in ("king_users", "king_workspaces", "king_attendance")), db.gets[-4:])
            await pg.evaluate("() => loadOpsStats()")
            await pg.wait_for_timeout(900)
            rf = await pg.evaluate(STATE)
            check("새로고침 후에도 값 유지", rf["sumMembers"] == "5명" and len(rf["rows"]) == 4, (rf["sumMembers"], len(rf["rows"])))
            check("A~E 콘솔 에러 0", not errs, errs[:3])
            await pg.evaluate("() => closeOps()")
            await b.close()

            # ══ F. 일반 근무자 — 진입점 없음 ════════════════════════════
            print("[F] 일반 근무자 — 진입점 숨김 · 직접 호출 차단")
            db2 = FakeDB()
            b, pg, errs = await boot(p, db2, user=WORKER1)
            f = await pg.evaluate(STATE)
            check("근무자 홈에 운영 현황 배너 없음", f["opsBanner"] == "none", f["opsBanner"])
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(400)
            f2 = await pg.evaluate(STATE)
            check("근무자 설정에 운영 현황 카드 없음", f2["opsCard"] == "none", f2["opsCard"])
            await pg.evaluate("() => openOps()")
            await pg.wait_for_timeout(400)
            f3 = await pg.evaluate(STATE)
            check("근무자 openOps 모달 안 열림", f3["opsOpen"] is False, f3["opsOpen"])
            check("근무자 차단 토스트", "마스터" in (f3["toast"] or ""), f3["toast"])
            check("근무자 화면에 운영 현황 문구 없음", "운영 현황" not in (f3["bodyText"] or ""), "노출")
            await pg.screenshot(path=f"{OUT}/05-worker-blocked.png", full_page=True)
            check("F 콘솔 에러 0", not errs, errs[:2])
            await b.close()

            # ══ G. 미승인 사업자 · 비로그인 ════════════════════════════
            print("[G] 미승인 사업자 · 비로그인 — 차단")
            pending = {"name": "김사업", "phone": "01033334444", "role": "admin", "kakaoId": "8000001",
                       "bizNo": "211-23-45678", "bizName": "김사업상사", "adminRequested": True, "adminApproved": False}
            db3 = FakeDB()
            b, pg, errs = await boot(p, db3, user=pending)
            g = await pg.evaluate(STATE)
            check("미승인 사업자 배너 없음", g["opsBanner"] == "none", g["opsBanner"])
            await pg.evaluate("() => openOps()")
            await pg.wait_for_timeout(300)
            g2 = await pg.evaluate(STATE)
            check("미승인 사업자 모달 안 열림", g2["opsOpen"] is False and "마스터" in (g2["toast"] or ""), (g2["opsOpen"], g2["toast"]))
            await b.close()

            db4 = FakeDB()
            b, pg, errs = await boot(p, db4, user=None)
            h = await pg.evaluate(STATE)
            check("비로그인 배너 없음", h["opsBanner"] == "none", h["opsBanner"])
            await pg.evaluate("() => openOps()")
            await pg.wait_for_timeout(300)
            h2 = await pg.evaluate(STATE)
            check("비로그인 모달 안 열림 · 문구 노출 없음", h2["opsOpen"] is False and "운영 현황" not in (h2["bodyText"] or ""), (h2["opsOpen"],))
            check("G 콘솔 에러 0", not errs, errs[:2])
            await b.close()

            # ══ H. 10개 언어 ════════════════════════════════════════════
            print("[H] 10개 언어 — 새 키 누락/폴백 없음")
            for lang in LANGS:
                dbl = FakeDB()
                b, pg, errs = await boot(p, dbl, user=MASTER, lang=lang)
                await pg.evaluate("() => openOps()")
                await pg.wait_for_timeout(900)
                t = await pg.evaluate("""() => ({
                  title: (document.getElementById('opsTitle')||{}).textContent.trim(),
                  members: document.querySelector('#opsStatsModal .ops-card .k').textContent.trim(),
                  search: (document.getElementById('opsSearch')||{}).placeholder,
                  placeholderEmpty: (document.querySelector('#opsList .ops-empty')||{}).innerText || '',
                  rows: document.querySelectorAll('#opsList .ops-row').length,
                  keys: (() => { const bad = [];
                    %s.forEach(k => { const v = t(k, {n:1, c:1, d:'D'});
                      if (!v || v === k || /^[a-z]+\\./i.test(v)) bad.push(k); });
                    return bad; })()
                })""" % json.dumps(OPS_KEYS))
                print("   ", lang, json.dumps({"title": t["title"], "members": t["members"]}, ensure_ascii=False))
                check(f"[{lang}] 새 i18n 키 {len(OPS_KEYS)}개 모두 번역", not t["keys"], t["keys"])
                if lang != "ko":
                    check(f"[{lang}] 제목 번역", t["title"] != "📊 운영 현황", t["title"])
                    check(f"[{lang}] 회원 라벨 번역", t["members"] != "전체 회원수", t["members"])
                check(f"[{lang}] 캠프 4행 렌더", t["rows"] == 4, t["rows"])
                check(f"[{lang}] 콘솔 에러 0", not errs, errs[:2])
                if lang in ("en", "vi"):
                    await pg.screenshot(path=f"{OUT}/06-lang-{lang}.png")
                await b.close()

            # ══ I. 360px 레이아웃 · 접근성 ══════════════════════════════
            print("[I] 360px 레이아웃 — 넘침 없음 · 배지 줄바꿈")
            dbs = FakeDB()
            b, pg, errs = await boot(p, dbs, user=MASTER, width=360, height=800)
            await pg.evaluate("() => openOps()")
            await pg.wait_for_timeout(1000)
            i = await pg.evaluate(STATE)
            check("360px 문서 넘침 없음", i["docW"] <= 360, i["docW"])
            check("모달 카드 폭 ≤ 366", i["modalBox"]["w"] <= 366, i["modalBox"])
            check("닫기·새로고침 버튼 화면 안", i["reloadBtn"] and i["reloadBtn"]["b"] <= 800, i["reloadBtn"])
            await pg.screenshot(path=f"{OUT}/07-ops-360.png")
            await pg.screenshot(path=f"{OUT}/08-ops-360-full.png", full_page=True)

            # ══ J. 운영 DB 보호 ═════════════════════════════════════════
            print("[J] 운영 Supabase 쓰기 0 (모든 요청 가짜 응답)")
            check("모든 요청이 가짜 호스트", all(u.startswith("https://sojlcsdrmgqxykokocoj.supabase.co/") for u in dbs.urls), dbs.urls[:2])
            check("I~J 콘솔 에러 0", not errs, errs[:2])
            await b.close()
    finally:
        srv.terminate()

    print("\n" + ("✅ ALL PASS" if not fails else f"❌ {len(fails)} FAIL"))
    if fails:
        for f in fails:
            print("  -", f)
        sys.exit(1)


asyncio.run(main())

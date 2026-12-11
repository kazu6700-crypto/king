"""v1.4.7 — 사업자 화면 3탭(홈·캠프·정산) 검증 — Supabase는 전부 가짜 응답(운영 DB 무접촉).

확인하는 것
 1) 하단 고정 탭바(#adminTabBar) 홈·캠프·정산 3개, 현재 탭 강조, 홈 요약 숫자
 2) 탭 이동으로 패널이 제대로 열리고(홈=일일 출근현황, 캠프=목록·생성, 정산=일당 정산·데이터 누적),
    예전 탭 이름(list·create·daily·stats·pay)도 같은 곳으로 가는지
 3) 기존 기능·id·함수가 그대로인지 (캠프 생성 폼·GPS 반경·특수 PIN·QR·정산·누적·마스터 버튼·로그아웃)
 4) 실제로 캠프를 하나 만들어 QR까지 뜨는지 (가짜 DB에 POST)
 5) 근로자 화면은 그대로인지(회귀) · 360px 넘침 없음 · 콘솔 에러 0 · 스크린숏
사용: python3 test_v147_admin_tabs.py [--site DIR] [--out DIR]
"""
import argparse, asyncio, json, os, re, subprocess, sys, time
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

SITE = "/workspace/work/attendance/king-repo"
OUT = "/workspace/downloads/chulgeunwang-v147-admin"
PORT = 8921
TODAY = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 9 * 3600))
MYKEY = "kakao:7000002"

ADMIN = {"name": "박사장", "phone": "01055557777", "role": "admin", "adminApproved": True,
         "kakaoId": "7000002", "bizName": "린트물류", "bizNo": "1234567890", "workerType": "일반직"}
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "adminApproved": True,
          "kakaoId": "5228290276", "bizName": "린트리오", "bizNo": "01067001331", "workerType": "일반직"}
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR", "nationalityName": "한국"}

WS = [
    {"id": "ws1", "owner_key": MYKEY, "name": "백사 물류센터 1동", "work_date": TODAY,
     "lat": 37.2705, "lng": 127.4420, "gps_radius": 150,
     "pay_rates": {"일반직": 110000, "특수보직1": 120000, "특수보직2": 130000,
                   "shortAddress": "경기 이천시 백사면 이여로 204"}},
    {"id": "ws2", "owner_key": MYKEY, "name": "쿠팡 이천 2센터", "work_date": TODAY,
     "lat": None, "lng": None, "gps_radius": 150,
     "pay_rates": {"일반직": 120000, "특수보직1": 130000, "특수보직2": 140000,
                   "shortAddress": "경기 이천시 부발읍"}},
]


def att(name, phone, ws, wsid, cin, cout, pay, job="일반직", status=None, dist="반경 20m"):
    return {"id": wsid + "_" + phone, "ws_id": wsid, "ws_name": ws, "worker_key": phone,
            "worker_name": name, "worker_phone": phone, "job_type": job, "work_date": TODAY,
            "status": status or ("checked_out" if cout else "checked_in"), "daily_pay": pay,
            "check_in_time": cin, "check_out_time": cout, "dist_text": dist}


ATT = [
    att("김근무", "01022223333", "백사 물류센터 1동", "ws1", "08:01:00", "17:03:00", 110000),
    att("레방흥", "01033334444", "백사 물류센터 1동", "ws1", "08:12:00", None, 110000),
    att("쑤엔", "01044445555", "백사 물류센터 1동", "ws1", "08:20:00", None, 110000),
    att("바투", "01066667777", "쿠팡 이천 2센터", "ws2", "09:02:00", None, 120000),
    att("박철수", "01088889999", "백사 물류센터 1동", "ws1", None, None, 120000,
        job="특수보직1", status="waiting"),
]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:260]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self, user):
        self.user = user
        self.posts = []

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps(WS, ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(ATT, ensure_ascii=False)
            elif "king_users" in url:
                body = json.dumps([{"user_key": MYKEY, "name": self.user["name"], "phone": self.user["phone"],
                                    "role": "admin", "is_master": bool(self.user.get("_master")),
                                    "profile": self.user}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        self.posts.append({"url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")


async def boot(br, user, lang="ko", width=360, role="admin"):
    ctx = await br.new_context(viewport={"width": width, "height": 780}, locale="ko-KR", device_scale_factor=2)
    db = FakeDB(user)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def serve(route):
        u = route.request.url
        rel = u.split("localhost/", 1)[1].split("?")[0] if "localhost/" in u else "index.html"
        fp = os.path.join(SITE, rel)
        if not os.path.isfile(fp):
            return await route.fulfill(status=404, body="")
        ext = os.path.splitext(fp)[1].lower()
        mime = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".png": "image/png",
                ".jpg": "image/jpeg", ".json": "application/json", ".css": "text/css"}.get(
            ext, "application/octet-stream")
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
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang',%s);" % json.dumps(lang))
    init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(user, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.goto("http://localhost/index.html", wait_until="domcontentloaded")
    await pg.wait_for_timeout(1400)
    await pg.evaluate("() => openRole('%s')" % role)
    await pg.wait_for_timeout(900)
    return ctx, pg, errs, db


STATE = """() => {
  const t = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const vis = id => { const e = document.getElementById(id); return !!(e && getComputedStyle(e).display !== 'none'); };
  const rect = sel => { const e = document.querySelector(sel); if (!e) return null; const b = e.getBoundingClientRect();
    return [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)]; };
  const tabbar = document.getElementById('adminTabBar');
  return {
    tabs: [...document.querySelectorAll('#adminTabBar .ad-tab')].map(b => ({
      tab: b.getAttribute('data-tab'), label: b.textContent.trim(), on: b.classList.contains('on') })),
    tabbar: rect('#adminTabBar'),
    tabbarPos: tabbar ? getComputedStyle(tabbar).position : null,
    bodyClass: document.body.className,
    title: t('heroTitle'),
    panels: { home: vis('adTabHome'), camps: vis('adTabCamps'), pay: vis('adTabPay') },
    inner: { list: vis('adminPanelList'), create: vis('adminPanelCreate'),
             daily: vis('adminPanelDaily'), stats: vis('adminPanelStats'), pay: vis('adminPanelPay') },
    hero: [t('adHomeIn'), t('adHomeWorking'), t('adHomeWait'), t('adHomeCamps'), t('adHomePay')],
    date: t('adminTodayDate'),
    foot: (function(){ const f = document.getElementById('footLogout'); if (!f) return null;
      const b = f.getBoundingClientRect(); return {vis: getComputedStyle(f).display !== 'none', bottom: Math.round(b.bottom)}; })(),
    footPad: (function(){ const f = document.querySelector('.app-foot'); return f ? getComputedStyle(f).paddingBottom : null; })(),
    dailyRows: document.querySelectorAll('#dailyListBox .daily-row').length,
    payRows: document.querySelectorAll('#adminPaySummary .calc-site-row').length,
    statsBoxes: document.querySelectorAll('#adminStatsSummary > div').length,
    calCells: document.querySelectorAll('#adminStatsCalGrid button, #adminStatsCalGrid div').length,
    camps: document.querySelectorAll('#wsList .ws-item').length,
    docW: document.documentElement.scrollWidth,
    masterCard: vis('adminMasterRow')
  };
}"""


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

            print("[1] 사업자 홈 — 하단 3탭 · 요약 카드 · 일일 출근현황")
            ctx, pg, errs, db = await boot(br, ADMIN)
            s = await pg.evaluate(STATE)
            print("   ", json.dumps({k: s[k] for k in ("tabs", "tabbar", "title", "panels", "inner", "hero")},
                                    ensure_ascii=False))
            check("하단 탭 3개(홈·캠프·정산)",
                  [x["tab"] for x in s["tabs"]] == ["home", "camps", "pay"]
                  and [x["label"] for x in s["tabs"]] == ["홈", "캠프", "정산"], s["tabs"])
            check("탭바가 화면 아래 고정", s["tabbarPos"] == "fixed" and s["tabbar"] and s["tabbar"][1] > 600, s["tabbar"])
            check("탭바 폭 = 화면 폭", s["tabbar"] and s["tabbar"][2] == 360, s["tabbar"])
            check("입장은 홈 탭(홈 강조)", s["tabs"][0]["on"] and s["panels"]["home"] and not s["panels"]["camps"], s["panels"])
            check("홈 헤더 = 사업자", s["title"] == "사업자", s["title"])
            check("body.ad-mode", "ad-mode" in (s["bodyClass"] or ""), s["bodyClass"])
            check("요약: 오늘 출근 4 / 출근 중 3", s["hero"][0] == "4" and s["hero"][1] == "3", s["hero"])
            check("요약: 대기 1명 · 캠프 2곳 · 누적 인건비 450,000원",
                  s["hero"][2] == "1명" and s["hero"][3] == "2곳" and s["hero"][4] == "450,000원", s["hero"])
            check("홈에 오늘 날짜", bool(s["date"]) and "12" in (s["date"] or ""), s["date"])
            check("홈 안에 일일 출근현황 5명", s["inner"]["daily"] and s["dailyRows"] == 5, s["dailyRows"])
            check("맨 아래 로그아웃 보임", s["foot"] and s["foot"]["vis"], s["foot"])
            check("로그아웃이 탭바에 가리지 않음(아래 여백)", int(str(s["footPad"]).replace("px", "")) >= 78, s["footPad"])
            check("360px 가로 넘침 없음", s["docW"] == 360, s["docW"])
            await pg.screenshot(path=os.path.join(OUT, "1-home.png"), full_page=True)

            print("[2] 캠프 탭 — 목록 · 새 캠프 폼")
            await pg.click("#adminTabBar .ad-tab[data-tab='camps']")
            await pg.wait_for_timeout(500)
            s = await pg.evaluate(STATE)
            check("캠프 탭 강조·홈 숨김", s["tabs"][1]["on"] and s["panels"]["camps"] and not s["panels"]["home"], s["panels"])
            check("캠프 헤더", s["title"] == "캠프 현황", s["title"])
            check("캠프 목록 2곳", s["inner"]["list"] and s["camps"] == 2, s["camps"])
            check("생성 폼은 접힘", not s["inner"]["create"], s["inner"])
            await pg.screenshot(path=os.path.join(OUT, "2-camps.png"), full_page=True)
            await pg.click(".new-camp-banner")
            await pg.wait_for_timeout(400)
            s = await pg.evaluate(STATE)
            check("새 캠프 배너 → 생성 폼", s["inner"]["create"] and not s["inner"]["list"], s["inner"])
            check("생성 폼 헤더(뒤로 링크)", await pg.is_visible("#adminPanelCreate .ad-link"))
            fields = await pg.evaluate("""() => ['wsDate','wsName','wsPayNormal','wsPaySp1','wsPaySp2','wsSpPin',
                'wsUseGps','wsGpsRadius','gpsModeHere','gpsModeSite','gpsModeAddr','wsGpsLat','wsGpsLng',
                'wsAddrQuery','wsGpsRadiusVal','gpsRadiusBox'].filter(id => !document.getElementById(id))""")
            check("생성 폼 입력칸 모두 있음", fields == [], fields)
            await pg.click("#adminPanelCreate .ad-link")
            await pg.wait_for_timeout(300)
            s = await pg.evaluate(STATE)
            check("← 캠프 목록으로 돌아감", s["inner"]["list"] and not s["inner"]["create"], s["inner"])

            print("[3] 캠프 실제 생성 → QR")
            await pg.click(".new-camp-banner")
            await pg.wait_for_timeout(300)
            await pg.fill("#wsName", "테스트 현장 A")
            await pg.click("#wsUseGps")   # GPS 없이(헤드리스 위치 없음) 만들어 대기 시간을 줄인다
            await pg.wait_for_timeout(200)
            posts0 = len(db.posts)
            await pg.click("#adminPanelCreate button[onclick='createWorkspace()']")
            await pg.wait_for_timeout(1200)
            s = await pg.evaluate(STATE)
            check("생성 후 캠프 목록으로 복귀·3곳", s["inner"]["list"] and s["camps"] == 3, (s["inner"], s["camps"]))
            check("생성 후 QR 모달", await pg.evaluate("() => document.getElementById('qrModal').classList.contains('open')"))
            check("가짜 DB에 캠프 저장(POST)", len(db.posts) > posts0, len(db.posts) - posts0)
            await pg.click("#qrModal .qr-close, #qrModal button[onclick*='closeQr']")
            await pg.wait_for_timeout(400)

            print("[4] 정산 탭 — 일당 정산 · 데이터 누적")
            await pg.click("#adminTabBar .ad-tab[data-tab='pay']")
            await pg.wait_for_timeout(700)
            s = await pg.evaluate(STATE)
            check("정산 탭 강조", s["tabs"][2]["on"] and s["panels"]["pay"], s["panels"])
            check("정산 헤더", s["title"] == "일당 정산", s["title"])
            check("일당 정산 4명", s["inner"]["pay"] and s["payRows"] == 4, s["payRows"])
            check("데이터 누적 함께 보임", s["inner"]["stats"] and s["statsBoxes"] == 4, s["statsBoxes"])
            check("누적 달력 그려짐", s["calCells"] >= 28, s["calCells"])
            await pg.screenshot(path=os.path.join(OUT, "4-pay.png"), full_page=True)

            print("[5] 예전 탭 이름 호환 · 도움말 · 설정/홈 이동")
            await pg.evaluate("() => switchAdminTab('daily')")
            await pg.wait_for_timeout(300)
            s = await pg.evaluate(STATE)
            check("switchAdminTab('daily') → 홈 탭", s["panels"]["home"] and s["tabs"][0]["on"], s["panels"])
            await pg.evaluate("() => switchAdminTab('stats')")
            await pg.wait_for_timeout(500)
            s = await pg.evaluate(STATE)
            check("switchAdminTab('stats') → 정산 탭", s["panels"]["pay"] and s["tabs"][2]["on"], s["panels"])
            await pg.evaluate("() => switchAdminTab('list')")
            await pg.wait_for_timeout(300)
            s = await pg.evaluate(STATE)
            check("switchAdminTab('list') → 캠프 탭", s["panels"]["camps"] and s["inner"]["list"], s["panels"])
            await pg.evaluate("() => switchAdminTab('create')")
            await pg.wait_for_timeout(300)
            s = await pg.evaluate(STATE)
            check("switchAdminTab('create') → 캠프 탭 + 생성 폼", s["panels"]["camps"] and s["inner"]["create"], s["inner"])
            await pg.evaluate("() => switchAdminTab('pay')")
            await pg.wait_for_timeout(300)

            await pg.evaluate("() => openHelp(null,'admin.pay')")
            await pg.wait_for_timeout(300)
            check("정산 도움말 열림", await pg.evaluate(
                "() => document.getElementById('helpModal').classList.contains('open')"
                " && /일당 정산/.test(document.getElementById('helpTitle').textContent)"))
            await pg.evaluate("() => closeHelp()")
            await pg.click("#adminTabBar .ad-tab[data-tab='home']")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => openHelp(null,'admin.daily')")
            await pg.wait_for_timeout(200)
            check("일일 출근현황 도움말 열림", await pg.evaluate(
                "() => /일일 출근현황/.test(document.getElementById('helpTitle').textContent)"))
            await pg.evaluate("() => closeHelp()")

            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(400)
            chk = await pg.evaluate("() => ({ad: document.body.classList.contains('ad-mode'), admin: getComputedStyle(document.getElementById('screenAdmin')).display})")
            check("설정으로 나가면 ad-mode 해제·사업자 화면 숨김", (not chk["ad"]) and chk["admin"] == "none", chk)
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(500)
            chk = await pg.evaluate("() => ({ad: document.body.classList.contains('ad-mode'), tab: (document.querySelector('#adminTabBar .ad-tab.on')||{}).textContent})")
            check("다시 들어오면 홈 탭·ad-mode", chk["ad"] and "홈" in (chk["tab"] or ""), chk)
            await pg.evaluate("() => goHome()")
            await pg.wait_for_timeout(300)
            chk = await pg.evaluate("() => document.body.classList.contains('ad-mode')")
            check("홈 화면으로 → ad-mode 해제", chk is False, chk)
            check("사업자 화면 콘솔 에러 0", errs == [], errs[:4])
            await ctx.close()

            print("[6] 근로자 화면 회귀 확인")
            ctx2, pg2, errs2, _ = await boot(br, WORKER, role="worker")
            w = await pg2.evaluate("""() => ({tabs: [...document.querySelectorAll('#wTabBar .wt-tab')].map(b=>b.textContent.trim()),
                body: document.body.className,
                adbar: (function(){ const e = document.getElementById('adminTabBar'); return !!(e && e.offsetParent !== null); })(),
                adPanel: getComputedStyle(document.getElementById('screenAdmin')).display,
                docW: document.documentElement.scrollWidth})""")
            check("근로자 3탭 그대로", w["tabs"] == ["홈", "달력", "통계"], w["tabs"])
            check("근로자 화면에서 ad-mode 없음·사업자 탭바 안 보임",
                  "ad-mode" not in (w["body"] or "") and w["adPanel"] == "none" and not w["adbar"], w)
            check("근로자 화면 360px 넘침 없음", w["docW"] == 360, w["docW"])
            check("근로자 화면 콘솔 에러 0", errs2 == [], errs2[:4])
            await pg2.screenshot(path=os.path.join(OUT, "6-worker.png"), full_page=True)
            await ctx2.close()

            print("[7] 마스터 계정 — 마스터 전용 카드")
            m = dict(MASTER); m["_master"] = True
            ctx3, pg3, errs3, _ = await boot(br, m)
            s3 = await pg3.evaluate(STATE)
            check("마스터: 홈에 운영현황·승인관리 카드 보임", s3["masterCard"], s3["masterCard"])
            check("마스터: 콘솔 에러 0", errs3 == [], errs3[:4])
            await pg3.screenshot(path=os.path.join(OUT, "7-master.png"), full_page=True)
            await ctx3.close()

            print("[8] 언어(영어) — 새 탭 라벨 번역")
            ctx4, pg4, errs4, _ = await boot(br, ADMIN, lang="en")
            e = await pg4.evaluate("""() => ({tabs: [...document.querySelectorAll('#adminTabBar .ad-tab')].map(b=>b.textContent.trim()),
                kicker: (document.querySelector('.ad-hello')||{}).textContent,
                wait: (document.getElementById('adHomeWait')||{}).textContent,
                title: (document.getElementById('heroTitle')||{}).textContent})""")
            check("영어 탭 라벨", e["tabs"] == ["Home", "Camps", "Pay"], e["tabs"])
            check("영어 홈 요약 라벨", e["kicker"] == "Today at a glance", e["kicker"])
            check("영어 숫자 단위(명/곳 미사용)", e["wait"] == "1", e["wait"])
            await pg4.screenshot(path=os.path.join(OUT, "8-en.png"), full_page=True)
            await ctx4.close()
            await br.close()
    finally:
        srv.terminate()

    print("\n결과:", "전부 통과" if not fails else ("실패 %d개 — %s" % (len(fails), ", ".join(fails))))
    return 1 if fails else 0


sys.exit(asyncio.run(main()))

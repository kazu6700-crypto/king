"""v1.4.0 라이브(GitHub Pages) 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).

- 라이브 index.html = 로컬 index.html (MD5) · 표기 v1.4.0 · 예전 표기(v1.3.24) 없음
- 라이브 근무자 화면: 홈·달력·통계·설정 4탭 · 큰 [출근] 한 번이면 반경 안에서 QR 없이 기록
- 달력에 사업장 이름 · 통계 요약 · 설정(연차·근무 기준) 표시
- 360px 넘침 없음 · 콘솔 에러 0 · 스크린숏 → downloads/chulgeunwang-v140-live/
사용: python3 live_check_v140.py
"""
import asyncio, datetime, hashlib, json, os, sys, urllib.request
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_PAGE = "https://kazu6700-crypto.github.io/king/"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"
OUT = "/workspace/downloads/chulgeunwang-v141-live"
VER, PREV = "v1.4.1", "v1.3.24"
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d")
CAMP_LAT, CAMP_LNG, CAMP_R = 37.27050, 127.44200, 150

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR", "nationalityName": "한국"}
WKEY = "kakao:7000001"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self):
        self.posts = []

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps([{"id": "ws1", "owner_key": "kakao:5228290276", "name": "실크밸리",
                                    "work_date": TODAY, "lat": CAMP_LAT, "lng": CAMP_LNG,
                                    "gps_radius": CAMP_R, "pay_rates": PAYS}], ensure_ascii=False)
            elif "king_attendance" in url:
                body = "[]"
            elif "king_users" in url:
                body = json.dumps([{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"],
                                    "role": "worker", "is_master": False, "profile": WORKER}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        self.posts.append({"url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")

    def att_posts(self):
        return [p for p in self.posts if "king_attendance" in p["url"]]


async def boot(br, db, lang="ko"):
    ctx = await br.new_context(viewport={"width": 360, "height": 820}, locale="ko-KR", device_scale_factor=2,
                               geolocation={"latitude": CAMP_LAT + 0.00004, "longitude": CAMP_LNG, "accuracy": 5},
                               permissions=["geolocation", "camera"])
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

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
    init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(WORKER, ensure_ascii=False))
    await pg.add_init_script(init)
    url = LIVE_PAGE + "?invite=ws1&d=%s&n=%s&p=150000,180000,220000" % (TODAY, "실크밸리")
    await pg.goto(url, wait_until="domcontentloaded")
    try:
        await pg.wait_for_function("() => typeof openRole === 'function'", timeout=20000)
    except Exception:
        pass
    await pg.wait_for_timeout(1200)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(900)
    return ctx, pg, errs


async def main():
    os.makedirs(OUT, exist_ok=True)
    print("[A] 라이브 파일 = 로컬 파일")
    live = urllib.request.urlopen(LIVE_HTML, timeout=40).read()
    loc = open(LOCAL, "rb").read()
    check("MD5 동일", hashlib.md5(live).hexdigest() == hashlib.md5(loc).hexdigest(),
          (hashlib.md5(live).hexdigest(), hashlib.md5(loc).hexdigest()))
    html = live.decode("utf-8", "ignore")
    check("표기 %s" % VER, VER in html, html[:80])
    check("예전 표기(%s) 없음" % PREV, ("v1.3.24" not in html))

    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                       "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        print("[B] 라이브 근무자 홈 — 4탭·상태·큰 출근 버튼")
        db = FakeDB()
        ctx, pg, errs = await boot(br, db)
        s = await pg.evaluate("""() => {
          const t = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
          return { tabs: [...document.querySelectorAll('#wTabBar .wt-tab')].map(b => b.innerText.trim()),
                   status: t('wStatusText'), clock: t('wClock'),
                   inTxt: ((document.getElementById('oneTapInBtn')||{}).textContent||'').trim(),
                   outTxt: ((document.getElementById('oneTapOutBtn')||{}).textContent||'').trim(),
                   docW: document.documentElement.scrollWidth };
        }""")
        print("   ", json.dumps(s, ensure_ascii=False))
        check("탭 4개", s["tabs"] == ["홈", "달력", "통계", "설정"], s["tabs"])
        check("상태 = 출근 전", s["status"] == "출근 전", s["status"])
        check("시계 동작", bool(s["clock"]) and s["clock"].count(":") == 2, s["clock"])
        check("큰 [출근]/[퇴근]", s["inTxt"] == "출근" and s["outTxt"] == "퇴근", (s["inTxt"], s["outTxt"]))
        check("360px 넘침 없음", s["docW"] <= 360, s["docW"])
        await pg.screenshot(path=f"{OUT}/01-live-home-360.png")

        print("[C] 반경 안 [출근] 한 번 → 기록")
        await pg.click("#oneTapInBtn")
        await pg.wait_for_timeout(2200)
        s2 = await pg.evaluate("""() => ({status:(document.getElementById('wStatusText')||{}).textContent,
             state:(document.getElementById('oneTapState')||{}).textContent,
             logs: getLogs().map(l => l.mode + ' ' + l.wsName), ask: (document.getElementById('askModal')||{}).className||''})""")
        print("   ", json.dumps(s2, ensure_ascii=False))
        check("기록 1건(출근)", len(s2["logs"]) == 1 and "출근" in (s2["logs"][0] or ""), s2["logs"])
        check("상태 = 근무 중", s2["status"] == "근무 중", s2["status"])
        check("직종 질문 없이 처리", "open" not in (s2["ask"] or ""), s2["ask"])
        check("가짜 DB 출근 1행", len(db.att_posts()) == 1, len(db.att_posts()))
        await pg.screenshot(path=f"{OUT}/02-live-after-checkin-360.png")

        print("[D] 달력·통계·설정 탭")
        await pg.click("#wTabBar .wt-tab[data-tab='cal']")
        await pg.wait_for_timeout(500)
        cal = await pg.evaluate("""() => ({title:(document.getElementById('wCalTitle')||{}).textContent,
            labels:[...document.querySelectorAll('#wCalGrid .wt-cell .c')].map(e=>e.textContent),
            sum:(document.getElementById('wMonthSum')||{}).innerText,
            docW: document.documentElement.scrollWidth})""")
        check("달력에 사업장 이름", "실크밸리" in (cal["labels"] or []) or "실크밸" in " ".join(cal["labels"] or []), cal["labels"])
        check("이 달 요약", bool(cal["sum"]), cal["sum"])
        await pg.screenshot(path=f"{OUT}/03-live-calendar-360.png")
        await pg.click("#wTabBar .wt-tab[data-tab='stats']")
        await pg.wait_for_timeout(400)
        st = await pg.evaluate("""() => ({days:(document.getElementById('wStatsDays')||{}).textContent,
            bars: document.querySelectorAll('#wStatsBars .wt-bar-row').length, docW: document.documentElement.scrollWidth})""")
        check("통계 근무일수 표시", bool(st["days"]), st["days"])
        check("요일 막대 7줄", st["bars"] == 7, st["bars"])
        await pg.screenshot(path=f"{OUT}/04-live-stats-360.png")
        await pg.click("#wTabBar .wt-tab[data-tab='set']")
        await pg.wait_for_timeout(400)
        se = await pg.evaluate("""() => ({total:(document.getElementById('wSetLeaveTotal')||{}).value,
            std:(document.getElementById('wSetStdHours')||{}).value,
            radius:(document.getElementById('wSetRadiusVal')||{}).textContent,
            docW: document.documentElement.scrollWidth})""")
        check("설정 연차·소정근로·반경", se["total"] and se["std"] and se["radius"], se)
        check("설정 360px 넘침 없음", se["docW"] <= 360, se["docW"])
        await pg.screenshot(path=f"{OUT}/05-live-settings-360.png")
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await ctx.close()
        await br.close()

    print("")
    if fails:
        print("실패 %d건: %s" % (len(fails), fails))
        sys.exit(1)
    print("✅ ALL PASS")


asyncio.run(main())

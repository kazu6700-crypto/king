"""v1.4.1 — 근무자 화면 3탭(홈·달력·통계) 검증.

- 홈: 오늘 날짜·현재 시각, 상태(출근 전/근무 중/퇴근 완료), 큰 출근/퇴근 버튼 하나뿐,
  이번 주는 '출근 일수·근무 시간' 두 줄만 (연차·초과근무·주휴 없음)
- 달력: 날짜 칸에 사업장 이름, 날짜 선택 시 상세(사업장·출근~퇴근·근무시간), 이 달 사업장별 일수 한 줄
- 통계: 주간/월간 토글·기간 이동, 출근 일수·근무 시간 두 줄 (요일 막대·연차 없음)
- 설정 탭 없음 · 언어·계정·로그아웃은 헤더 ⚙ 설정으로 (근무자 화면에서도 보인다)
- 기록 추가가 달력에 반영, 10개 언어·360px 넘침 없음, 콘솔 에러 0
사용: python3 test_v140_worker_tabs.py [--site DIR] [--out DIR]
"""
import argparse, asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

SITE = "/workspace/work/attendance/king-repo"
OUT = "/workspace/downloads/chulgeunwang-v140"
PORT = 8914
TODAY = (time.strftime("%Y-%m-%d", time.gmtime(time.time() + 9 * 3600)))

WKEY = "kakao:7000001"
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR", "nationalityName": "한국"}


def day(n): return "2026-12-%02d" % n


def log(n, mode, hhmm, ws="셰프스푸드", wsid=None):
    wsid = wsid or ("ws12%02d" % n)
    return {"date": day(n), "time": hhmm + ":00", "wsName": ws, "wsId": wsid, "mode": mode,
            "name": WORKER["name"], "phone": WORKER["phone"], "userName": WORKER["name"],
            "userPhone": WORKER["phone"], "workerType": "일반직", "dailyPay": 0, "pay": 0,
            "wsDate": day(n), "nationality": "KR", "nationalityName": "한국"}


LOGS = [log(9, "출근", "08:00"), log(9, "퇴근", "17:30", "쿠팡", "ws1209b"),
        log(10, "출근", "09:00"), log(10, "퇴근", "18:00")]

ATT = []
for l in LOGS:
    row = next((r for r in ATT if r["ws_id"] == l["wsId"]), None)
    if not row:
        row = {"id": l["wsId"] + "_" + WKEY, "ws_id": l["wsId"], "ws_name": l["wsName"], "worker_key": WKEY,
               "worker_name": l["name"], "worker_phone": l["phone"], "job_type": "일반직",
               "work_date": l["date"], "status": "checked_in", "daily_pay": 0,
               "check_in_time": None, "check_out_time": None, "dist_text": None}
        ATT.append(row)
    if l["mode"] == "출근":
        row["check_in_time"] = l["time"]
    else:
        row["check_out_time"] = l["time"]
        row["status"] = "checked_out"

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:240]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self): self.posts = []

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps([{"id": "ws1211", "owner_key": "kakao:5228290276", "name": "셰프스푸드",
                                    "work_date": TODAY, "lat": 37.2705, "lng": 127.4420, "gps_radius": 150,
                                    "pay_rates": {"일반직": 110000}}], ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(ATT, ensure_ascii=False)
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


async def boot(br, db, lang="ko"):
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
                ".jpg": "image/jpeg", ".json": "application/json", ".css": "text/css"}.get(ext, "application/octet-stream")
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
    init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(WORKER, ensure_ascii=False))
    init += "localStorage.setItem('king_logs',%s);" % json.dumps(json.dumps(LOGS, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.goto("http://localhost/index.html", wait_until="domcontentloaded")
    await pg.wait_for_timeout(1500)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(700)
    return ctx, pg, errs


HOME = """() => {
  const t = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const vis = id => { const e = document.getElementById(id); return !!(e && getComputedStyle(e).display !== 'none'); };
  return {
    status: t('wStatusText'), state: t('oneTapState'), date: t('wTodayDate'), clock: t('wClock'),
    inTxt: ((document.getElementById('oneTapInBtn')||{}).textContent||'').trim(),
    outTxt: ((document.getElementById('oneTapOutBtn')||{}).textContent||'').trim(),
    inDis: (document.getElementById('oneTapInBtn')||{}).disabled,
    outDis: (document.getElementById('oneTapOutBtn')||{}).disabled,
    week: [t('wWeekDays'), t('wWeekWork')],
    weekLabels: [...document.querySelectorAll('#wtabHome .wt-kv > span')].map(e => e.textContent.trim()),
    tabs: [...document.querySelectorAll('#wTabBar .wt-tab')].map(b => b.innerText.trim()),
    active: ((document.querySelector('#wTabBar .wt-tab.on')||{}).textContent || '').trim(),
    hasLeave: vis('wLeaveVal') || !!document.getElementById('wLeaveVal'),
    settingsTab: !!document.querySelector('#wTabBar .wt-tab[data-tab="set"]'),
    gearShown: vis('settingsBtn'),
    extraBtns: [...document.querySelectorAll('#screenWorker button')].filter(b => /QR|현장 출근 등록|캐릭터 출퇴근|사업자|캠프|관리자/.test(b.textContent)).length,
    docW: document.documentElement.scrollWidth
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

            print("[A] 홈 — 오늘 상태·큰 버튼·이번 주(출근 일수·근무 시간)")
            db = FakeDB()
            ctx, pg, errs = await boot(br, db)
            s = await pg.evaluate(HOME)
            print("   ", json.dumps(s, ensure_ascii=False))
            check("날짜 표시", bool(s["date"]) and "12월" in (s["date"] or ""), s["date"])
            check("현재 시각 HH:MM:SS", bool(s["clock"]) and s["clock"].count(":") == 2, s["clock"])
            check("상태 = 출근 전", s["status"] == "출근 전", s["status"])
            check("큰 출근/퇴근 버튼 두 개(이모지 없음)", s["inTxt"] == "출근" and s["outTxt"] == "퇴근", (s["inTxt"], s["outTxt"]))
            check("출근 전엔 출근만 활성(퇴근 비활성)", s["inDis"] is False and s["outDis"] is True, (s["inDis"], s["outDis"]))
            check("이번 주 = 출근 일수·근무 시간 두 줄", s["weekLabels"] == ["출근 일수", "근무 시간"], s["weekLabels"])
            check("이번 주 값 표시", bool(s["week"][0]) and bool(s["week"][1]), s["week"])
            check("연차 요소 없음", s["hasLeave"] is False, s["hasLeave"])
            check("하단 탭 3개 = 홈·달력·통계", s["tabs"] == ["홈", "달력", "통계"], s["tabs"])
            check("설정 탭 없음", s["settingsTab"] is False, s["settingsTab"])
            check("헤더 ⚙ 설정 보임(언어·계정·로그아웃 진입)", s["gearShown"] is True, s["gearShown"])
            check("홈에서 QR·현장 등록·캐릭터 출퇴근·관리자 버튼 없음", s["extraBtns"] == 0, s["extraBtns"])
            check("360px 넘침 없음", s["docW"] <= 360, s["docW"])
            check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
            await pg.screenshot(path=f"{OUT}/01-home-360.png")

            print("[B] 탭 이동 — 달력·통계")
            await pg.click("#wTabBar .wt-tab[data-tab='cal']")
            await pg.wait_for_timeout(400)
            cal = await pg.evaluate("""() => ({
              title: (document.getElementById('wCalTitle')||{}).textContent,
              cells: document.querySelectorAll('#wCalGrid .wt-cell').length,
              labels: [...document.querySelectorAll('#wCalGrid .wt-cell .c')].map(e=>e.textContent),
              detail: (document.getElementById('wDayDetail')||{}).innerText,
              sum: (document.getElementById('wMonthSum')||{}).innerText,
              active: ((document.querySelector('#wTabBar .wt-tab.on')||{}).textContent || '').trim(),
              leaveBtn: [...document.querySelectorAll('#wtabCal button')].filter(b => b.textContent.indexOf('연차') >= 0).length,
              docW: document.documentElement.scrollWidth })""")
            print("   ", json.dumps(cal, ensure_ascii=False))
            check("달력 제목 = 2026년 12월", "2026" in (cal["title"] or "") and "12" in (cal["title"] or ""), cal["title"])
            check("월 그리드 7의 배수", cal["cells"] % 7 == 0 and cal["cells"] >= 28, cal["cells"])
            check("날짜 칸에 사업장 이름", "셰프스푸드" in cal["labels"] and "쿠팡" in cal["labels"], cal["labels"])
            check("이 달 사업장별 일수 한 줄", "셰프스푸드" in (cal["sum"] or "") and "일" in (cal["sum"] or ""), cal["sum"])
            check("연차 버튼 없음", cal["leaveBtn"] == 0, cal["leaveBtn"])
            check("탭 활성 표시 = 달력", cal["active"] == "달력", cal["active"])
            await pg.screenshot(path=f"{OUT}/02-calendar-360.png")

            print("[C] 날짜 선택 → 그 날 상세")
            await pg.evaluate("() => selectWorkerDay('2026-12-10')")
            await pg.wait_for_timeout(300)
            det = await pg.evaluate("() => (document.getElementById('wDayDetail')||{}).innerText")
            check("12/10 상세에 사업장·출근~퇴근·근무시간", "셰프스푸드" in det and "09:00" in det and "18:00" in det and "시간" in det, det)
            await pg.evaluate("() => selectWorkerDay('2026-12-05')")
            await pg.wait_for_timeout(250)
            det2 = await pg.evaluate("() => (document.getElementById('wDayDetail')||{}).innerText")
            check("기록 없는 날 = 기록 없음", "기록 없음" in det2, det2)

            print("[D] 통계 — 주간/월간·기간 이동")
            await pg.click("#wTabBar .wt-tab[data-tab='stats']")
            await pg.wait_for_timeout(350)
            st = await pg.evaluate("""() => ({
              range: (document.getElementById('wStatsRange')||{}).textContent,
              rows: [...document.querySelectorAll('#wtabStats .wt-big')].map(r => r.innerText.replace(/\\n/g,' ')),
              bars: document.querySelectorAll('#wStatsBars, #wtabStats .wt-bar-row').length,
              seg: [...document.querySelectorAll('#wStatsSeg .wt-seg-btn')].map(b=>b.textContent.trim()),
              docW: document.documentElement.scrollWidth })""")
            print("   ", json.dumps(st, ensure_ascii=False))
            check("주간/월간 세그먼트", st["seg"] == ["주간", "월간"], st["seg"])
            check("기간 표기", bool(st["range"]) and ("~" in (st["range"] or "")), st["range"])
            check("통계는 두 칸(출근 일수·근무 시간)", len(st["rows"]) == 2 and "출근 일수" in st["rows"][0] and "근무 시간" in st["rows"][1], st["rows"])
            check("요일 막대·연차 없음", st["bars"] == 0, st["bars"])
            await pg.evaluate("() => setWorkerStatsMode('month')")
            await pg.wait_for_timeout(300)
            mr = await pg.evaluate("() => (document.getElementById('wStatsRange')||{}).textContent")
            check("월간 전환 시 월 표기", "12" in (mr or ""), mr)
            await pg.evaluate("() => shiftWorkerStats(-1)")
            await pg.wait_for_timeout(250)
            mr2 = await pg.evaluate("() => (document.getElementById('wStatsRange')||{}).textContent")
            check("기간 이동(이전 달)", "11" in (mr2 or ""), mr2)
            await pg.evaluate("() => { setWorkerStatsMode('week'); }")
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=f"{OUT}/03-stats-360.png")

            print("[E] 기록 추가 → 달력 반영")
            await pg.click("#wTabBar .wt-tab[data-tab='cal']")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => selectWorkerDay('2026-12-06')")
            await pg.wait_for_timeout(200)
            await pg.evaluate("() => openWorkerRecord()")
            await pg.wait_for_timeout(250)
            await pg.fill("#wRecCamp", "쿠팡")
            await pg.fill("#wRecIn", "08:30")
            await pg.fill("#wRecOut", "12:30")
            await pg.evaluate("() => saveWorkerRecord()")
            await pg.wait_for_timeout(500)
            rec = await pg.evaluate("""() => ({
               logs: getLogs().filter(l => l.date === '2026-12-06').map(l => l.mode + ' ' + l.time + ' ' + l.wsName),
               detail: (document.getElementById('wDayDetail')||{}).innerText,
               labels: [...document.querySelectorAll('#wCalGrid .wt-cell')].map(c=>c.innerText.replace(/\\n/g,' ')).filter(x=>x.indexOf('쿠팡')>=0) })""")
            check("기록 추가 → 로컬 저장(출근·퇴근)", len(rec["logs"]) == 2 and "쿠팡" in (rec["logs"][0] or ""), rec["logs"])
            check("달력 상세에 반영", "08:30" in (rec["detail"] or "") and "쿠팡" in (rec["detail"] or ""), rec["detail"])
            check("달력 칸에 사업장 표시", any("쿠팡" in x for x in rec["labels"]), rec["labels"])

            print("[F] 헤더 ⚙ 설정 — 언어·계정·로그아웃 진입")
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(500)
            setState = await pg.evaluate("""() => ({
              settings: (document.getElementById('screenSettings')||{}).style.display,
              lang: !!document.getElementById('langGrid'),
              logout: ((document.getElementById('settingsLogout')||{}).style.display || ''),
              docW: document.documentElement.scrollWidth })""")
            check("⚙ → 설정 화면 열림", setState["settings"] == "block", setState["settings"])
            check("언어 그리드 있음", setState["lang"] is True, setState["lang"])
            await pg.evaluate("() => initScreen()")
            await pg.wait_for_timeout(300)
            check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
            await ctx.close()

            print("[G] 10개 언어 — 탭·상태·요약 문구 번역·넘침")
            for lang in ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]:
                ctx, pg, errs = await boot(br, FakeDB(), lang=lang)
                s = await pg.evaluate(HOME)
                ok = all([s["date"], s["clock"], s["status"], s["state"], s["week"][0], s["week"][1]]) and s["tabs"] and all(s["tabs"])
                bad = [k for k in ("date", "status", "state") if any(x in (s[k] or "") for x in ("wstatus.", "wdate."))]
                check(f"[{lang}] 번역 누락 없음", ok and not bad, (s, bad))
                check(f"[{lang}] 360px 넘침 없음", s["docW"] <= 360, s["docW"])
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

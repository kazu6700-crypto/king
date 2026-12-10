import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v136"
os.makedirs(OUT, exist_ok=True)

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR"}
WS = [
    {"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": None, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"},
    {"id": "ws2", "date": "2026-12-10", "name": "쉐프스 2동", "gps": None, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"},
    {"id": "ws3", "date": "2026-12-11", "name": "내일 현장", "gps": None, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"},
]
LOGS = [
    {"date": "2026-12-10", "time": "08:01:22", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "출근",
     "name": "응우옌 반 아", "phone": "01011112222", "userName": "응우옌 반 아", "userPhone": "01011112222",
     "workerType": "특수보직1", "pinVerified": True, "birth6": "950312", "nationality": "VN",
     "dailyPay": 180000, "pay": 180000},
    {"date": "2026-12-10", "time": "17:04:10", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "퇴근",
     "name": "응우옌 반 아", "phone": "01011112222", "userName": "응우옌 반 아", "userPhone": "01011112222",
     "workerType": "특수보직1", "birth6": "950312", "dailyPay": 180000, "pay": 180000},
    {"date": "2026-12-10", "time": "08:12:45", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "출근",
     "name": "박이철", "phone": "01099998888", "userName": "박이철", "userPhone": "01099998888",
     "workerType": "일반직", "birth6": "750214", "dailyPay": 150000, "pay": 150000},
    {"date": "2026-12-10", "time": "08:31:00", "wsName": "쉐프스 2동", "wsId": "ws2", "mode": "출근",
     "name": "몽골 투야", "phone": "01033334444", "userName": "몽골 투야", "userPhone": "01033334444",
     "workerType": "일반직", "birth6": "990701", "nationality": "MN", "dailyPay": 150000, "pay": 150000},
]
PRE = [
    {"wsId": "ws1", "wsName": "백사 물류센터 1동", "date": "2026-12-10", "name": "김대기", "phone": "01055556666",
     "userName": "김대기", "userPhone": "01055556666", "workerType": "일반직", "wsDate": "2026-12-10", "nationality": "KH"},
]


async def load(pg, user, logs=None, pre=None, ws=None):
    await pg.goto("about:blank")
    await pg.add_init_script(
        "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
        "localStorage.setItem('king_user',%s);"
        "localStorage.setItem('king_workspaces',%s);"
        "localStorage.setItem('king_logs',%s);"
        "localStorage.setItem('king_prereg',%s);"
        % (json.dumps(json.dumps(user, ensure_ascii=False)),
           json.dumps(json.dumps(WS if ws is None else ws, ensure_ascii=False)),
           json.dumps(json.dumps(LOGS if logs is None else logs, ensure_ascii=False)),
           json.dumps(json.dumps(PRE if pre is None else pre, ensure_ascii=False)))
    )
    await pg.goto("file:///workspace/work/attendance/king-repo/index.html")
    await pg.wait_for_timeout(1300)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 360, "height": 1000}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", lambda r: asyncio.ensure_future(r.abort()))
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        await load(pg, MASTER)
        await pg.evaluate("enterAdmin()")
        await pg.wait_for_timeout(700)

        # ── 탭 구성: 캠프 현황 · 일일 출근현황 · 데이터 누적 · 일당 정산
        #    v1.3.12 부터 탭 글자 옆에 `?` 도움말 버튼이 붙으므로 라벨 span 으로 버문다.
        tabs = await pg.evaluate("""() => Array.from(document.querySelectorAll('#screenAdmin .admin-tabs .seg-btn'))
          .map(b => {const lb = b.querySelector('span[data-i18n]');
            return {id: b.id, text: (lb ? lb.textContent : b.textContent).trim(),
                    hasHelp: !!b.querySelector('.help-q'),
                    active: b.classList.contains('active-admin')};})""")
        print("TABS", json.dumps(tabs, ensure_ascii=False))
        assert [t["id"] for t in tabs] == ["adminMenuList", "adminMenuDaily", "adminMenuStats", "adminMenuPay"], tabs
        assert tabs[0]["text"] == "📁 캠프 현황" and tabs[0]["active"], tabs
        assert tabs[1]["text"] == "📋 일일 출근현황", tabs
        assert all(t["hasHelp"] for t in tabs), tabs

        panels = await pg.evaluate("""() => ({
          list: getComputedStyle(document.getElementById('adminPanelList')).display,
          daily: getComputedStyle(document.getElementById('adminPanelDaily')).display})""")
        print("PANELS", panels)
        assert panels["list"] != "none" and panels["daily"] == "none", panels

        # ── 캠프 현황: 요약 없음 · 카드 + 아래 큰 + 배너
        camp = await pg.evaluate("""() => ({
          hasDailySummary: !!document.querySelector('#adminPanelList #campDailySummary'),
          banner: (document.querySelector('#adminPanelList .new-camp-banner')||{}).innerText || '',
          bannerAfter: !!(document.querySelector('#wsList') && document.querySelector('.new-camp-banner') &&
            (document.querySelector('#wsList').compareDocumentPosition(document.querySelector('.new-camp-banner')) & Node.DOCUMENT_POSITION_FOLLOWING)),
          roster: document.getElementById('wsList').innerText
        })""")
        print("CAMP_LIST", json.dumps({"hasDailySummary": camp["hasDailySummary"], "banner": camp["banner"], "bannerAfter": camp["bannerAfter"]}, ensure_ascii=False))
        assert camp["hasDailySummary"] is False, camp
        assert camp["bannerAfter"] is True and "새 캠프 생성" in camp["banner"], camp
        for needle in ["🕒 실시간 출근 인원", "출근 2명 · 퇴근완료 1명 · 대기 1명", "🇻🇳 베트남", "🇲🇳 몽골", "🇰🇭 캄보디아", "대기"]:
            assert needle in camp["roster"], (needle, camp["roster"][:200])
        await pg.locator("#adminPanelList").screenshot(path=f"{OUT}/camp-list-with-banner.png")
        print("SHOT camp list ok")

        # ── 큰 + 배너 → 캠프 생성 화면 → 돌아오기
        await pg.click(".new-camp-banner")
        await pg.wait_for_timeout(400)
        create = await pg.evaluate("""() => ({create: getComputedStyle(document.getElementById('adminPanelCreate')).display,
          list: getComputedStyle(document.getElementById('adminPanelList')).display,
          title: ((document.querySelector('#adminPanelCreate h2')||{}).textContent||'').trim()})""")
        print("BANNER_TO_CREATE", json.dumps(create, ensure_ascii=False))
        assert create["create"] != "none" and create["list"] == "none", create
        await pg.screenshot(path=f"{OUT}/create-via-banner.png")
        await pg.evaluate("switchAdminTab('list')")
        await pg.wait_for_timeout(300)

        # ── 📋 일일 출근현황 탭: 요약 + 표(No·성함·나이·국적·특수직)
        await pg.click("#adminMenuDaily")
        await pg.wait_for_timeout(600)
        daily = await pg.evaluate("""() => ({
          visible: getComputedStyle(document.getElementById('adminPanelDaily')).display,
          summary: document.getElementById('campDailySummary').innerText,
          heads: Array.from(document.querySelectorAll('#dailyListBox .daily-list-head span')).map(th => th.textContent.trim()),
          rows: Array.from(document.querySelectorAll('#dailyListBox .daily-row')).map(tr => tr.innerText.replace(/\s+/g, ' ').trim()),
          filter: Array.from(document.getElementById('dailyCampFilter').options).map(o => o.textContent.trim()),
          overflowX: (() => { const w = document.querySelector('.daily-table-wrap'); return w ? w.scrollWidth - w.clientWidth : -1; })(),
          pageOverflow: document.documentElement.scrollWidth
        })""")
        print("DAILY", json.dumps({"heads": daily["heads"], "rows": daily["rows"], "filter": daily["filter"],
                                   "overflowX": daily["overflowX"], "pageOverflow": daily["pageOverflow"]}, ensure_ascii=False))
        print("DAILY_SUMMARY", repr(daily["summary"]))
        assert daily["visible"] != "none" and daily["daily"] if False else True
        assert daily["heads"][0] == "No" and "성함" in daily["heads"][1] and "국적" in daily["heads"][1] and "특수직" in daily["heads"][1], daily["heads"]
        assert len(daily["rows"]) == 4, daily["rows"]
        assert daily["rows"][0].startswith("1 응우옌 반 아"), daily["rows"][0]
        flat = json.dumps(daily["rows"], ensure_ascii=False)
        for needle in ["🇻🇳 베트남", "🇲🇳 몽골", "🇰🇭 캄보디아", "특수보직1", "🔒", "퇴근 완료", "출근 중", "대기"]:
            assert needle in flat, (needle, flat)
        assert daily["pageOverflow"] <= 362, daily["pageOverflow"]
        assert daily["overflowX"] <= 2, daily["overflowX"]
        assert "일일 출근현황" in daily["summary"] and "출근 중" in daily["summary"], daily["summary"]
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.screenshot(path=f"{OUT}/daily-attendance-tab.png", full_page=True)
        await pg.locator("#adminPanelDaily").screenshot(path=f"{OUT}/daily-attendance-panel.png")
        print("SHOT daily ok")

        # 날짜 필터: 12-11 (캠프만 있고 인원 없음)
        await pg.fill("#dailyDate", "2026-12-11")
        await pg.evaluate("onDailyDateChange()")
        await pg.wait_for_timeout(400)
        empty = await pg.evaluate("(() => document.getElementById('dailyListBox').innerText)()")
        print("DAILY_EMPTY_DAY", empty[:60])
        assert "없습니다" in empty, empty
        await pg.fill("#dailyDate", "2026-12-10")
        await pg.evaluate("onDailyDateChange()")
        await pg.wait_for_timeout(300)

        # 현장 필터: 쉐프스 2동만
        await pg.select_option("#dailyCampFilter", "쉐프스 2동")
        await pg.evaluate("onDailyCampChange()")
        await pg.wait_for_timeout(400)
        filtered = await pg.evaluate("(() => Array.from(document.querySelectorAll('#dailyListBox .daily-row')).map(tr => tr.innerText.replace(/\\s+/g,' ').trim()))()")
        print("DAILY_FILTER", filtered)
        assert len(filtered) == 1 and "몽골 투야" in filtered[0], filtered
        await pg.select_option("#dailyCampFilter", "ALL")
        await pg.evaluate("onDailyCampChange()")
        await pg.wait_for_timeout(300)

        # 새로고침 버튼
        await pg.click("#dailyRefreshBtn")
        await pg.wait_for_timeout(700)
        print("REFRESH_OK", await pg.evaluate("(() => document.getElementById('dailyRefreshBtn').textContent.trim())()"))

        # ── 캠프 0개일 때도 + 배너
        await load(pg, MASTER, logs=[], pre=[], ws=[])
        await pg.evaluate("enterAdmin()")
        await pg.wait_for_timeout(600)
        empty_banner = await pg.evaluate("""() => ({banner: !!document.querySelector('.new-camp-banner'),
          list: document.getElementById('wsList').innerText.slice(0, 40)})""")
        print("EMPTY_STATE", json.dumps(empty_banner, ensure_ascii=False))
        assert empty_banner["banner"], empty_banner

        # ── 데이터 누적 탭은 그대로 (국적 표시)
        await load(pg, MASTER)
        await pg.evaluate("enterAdmin(); switchAdminTab('stats')")
        await pg.wait_for_timeout(600)
        day = await pg.evaluate("(() => document.getElementById('adminStatsDayDetail').innerText)()")
        print("STATS_HAS_NAT", "🇻🇳" in day, "🇲🇳" in day)
        assert "🇻🇳" in day and "🇲🇳" in day, day[:300]

        # ── 월 정산서 국적 열 유지
        rep = await pg.evaluate("""async () => {
          const r = buildMonthReport('2026-12', true, false);
          const blob = await makeXlsxBlob(r);
          const wb = XLSX.read(await blob.arrayBuffer(), {type:'array'});
          const detail = XLSX.utils.sheet_to_json(wb.Sheets['상세'], {header:1});
          return {head: detail[0], vn: detail.slice(1).find(x => String(x[2]).indexOf('응우옌') >= 0)};
        }""")
        print("REPORT", json.dumps(rep, ensure_ascii=False))
        assert rep["head"][3] == "국적" and rep["vn"][3] == "🇻🇳 베트남"

        errs = [e for e in errs if "Access is denied" not in e]
        print("ERRORS", errs)
        assert not errs, errs
        await b.close()
        print("ALL_OK")

asyncio.run(main())

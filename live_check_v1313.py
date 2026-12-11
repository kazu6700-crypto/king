"""v1.3.13 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 차단해 운영 DB 를 건드리지 않는다.

- 배포본 버전·베이스캠프명 표기·간단 주소 표시·일일 출근현황 엑셀 내보내기 버튼
- 역지오코딩은 고정 응답으로 대체(공개 API 호출 없음), 엑셀은 공유 시트 스텁으로만 확인
"""
import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1313"
os.makedirs(OUT, exist_ok=True)
LIVE = "https://kazu6700-crypto.github.io/king/?cb=" + str(int(asyncio.get_event_loop().time()))
DATE = "2026-12-10"
ADDR = "이천시 백사면 모전리"
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WS = [
    {"id": "ws_live", "date": DATE, "name": "1번", "gps": {"lat": 37.3055, "lng": 127.4660}, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "shortAddress": ADDR, "ownerKey": "kakao:5228290276"},
    {"id": "ws_live2", "date": DATE, "name": "2번", "gps": None, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "kakao:5228290276"},
]
LOGS = [
    {"wsId": "ws_live", "wsName": "1번", "date": DATE, "mode": "출근", "time": "08:05:00", "name": "라이브 점검",
     "userName": "라이브 점검", "phone": "01099990000", "userPhone": "01099990000", "workerType": "일반직",
     "dailyPay": 150000, "pay": 150000},
]
PREREG = [
    {"wsId": "ws_live", "wsName": "1번", "date": DATE, "wsDate": DATE, "name": "대기 점검", "userName": "대기 점검",
     "phone": "01088880000", "userPhone": "01088880000", "workerType": "일반직", "confirmed": False},
]
GEO = {"address": {"road": "이여로100번길", "village": "모전리", "town": "백사면", "city": "이천시",
                   "province": "경기도", "postcode": "17316", "country_code": "kr"}}
SHARE_STUB = """
try {
  window.__shared = [];
  Object.defineProperty(navigator, 'canShare', {configurable: true, value: (d) => !!(d && d.files && d.files.length)});
  Object.defineProperty(navigator, 'share', {configurable: true, value: async (d) => {
    window.__shared.push({title: d.title || '', files: (d.files || []).map(f => ({name: f.name, type: f.type, size: f.size}))});
  }});
} catch (e) {}
"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
        blocked, geo_calls = [], []

        async def block(route):
            blocked.append(route.request.url)
            await route.abort()

        async def fake_geo(route):
            geo_calls.append(route.request.url)
            await route.fulfill(status=200, content_type="application/json",
                                headers={"access-control-allow-origin": "*"},
                                body=json.dumps(GEO, ensure_ascii=False))

        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", block)
        await ctx.route("**://nominatim.openstreetmap.org/**", fake_geo)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        await pg.add_init_script(SHARE_STUB)
        await pg.add_init_script(
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);"
            "localStorage.setItem('king_workspaces',%s);"
            "localStorage.setItem('king_logs',%s);"
            "localStorage.setItem('king_prereg',%s);" % (
                json.dumps(json.dumps(MASTER, ensure_ascii=False)),
                json.dumps(json.dumps(WS, ensure_ascii=False)),
                json.dumps(json.dumps(LOGS, ensure_ascii=False)),
                json.dumps(json.dumps(PREREG, ensure_ascii=False))))
        await pg.goto(LIVE)
        await pg.wait_for_timeout(2200)

        info = await pg.evaluate("""() => ({
          ver: (document.querySelector('.intro-ver')||{}).textContent,
          home: document.getElementById('screenHome').style.display,
          hasExportFn: typeof exportDailyExcel === 'function',
          hasAddrFn: typeof shortAddressFromParts === 'function'
        })""")
        print("LIVE", json.dumps(info, ensure_ascii=False))
        assert info["ver"] == "v1.3.13", info
        assert info["home"] == "block" and info["hasExportFn"] and info["hasAddrFn"], info

        await pg.evaluate("() => enterAdmin()")
        await pg.wait_for_timeout(1800)
        card = await pg.evaluate("""() => ({
          name: (document.querySelector('#wsList .ws-name')||{}).textContent || '',
          addr: (document.querySelector('#wsList .ws-addr')||{}).textContent || '',
          cards: document.querySelectorAll('#wsList .ws-item').length,
          overflow: document.documentElement.scrollWidth
        })""")
        print("LIVE_CAMP", json.dumps(card, ensure_ascii=False))
        assert card["cards"] == 2 and card["name"] == "베이스캠프명 : 1번", card
        assert ADDR in card["addr"] and card["overflow"] <= 362, card
        await pg.screenshot(path=f"{OUT}/live-01-camp.png", full_page=True)

        await pg.evaluate("() => switchAdminTab('daily')")
        await pg.wait_for_timeout(600)
        await pg.evaluate(f"() => {{ const el=document.getElementById('dailyDate'); el.value='{DATE}'; onDailyDateChange(); }}")
        await pg.wait_for_timeout(900)
        daily = await pg.evaluate("""() => ({
          btn: (document.getElementById('dailyExportBtn')||{}).textContent || '',
          rows: [...document.querySelectorAll('#dailyListBox .daily-row')].map(r => (r.querySelector('.dr-camp')||{}).textContent || ''),
          overflow: document.documentElement.scrollWidth,
          docH: document.documentElement.scrollHeight
        })""")
        print("LIVE_DAILY", json.dumps(daily, ensure_ascii=False))
        assert "엑셀" in daily["btn"] and len(daily["rows"]) == 2, daily
        assert all(r.startswith("베이스캠프명 : 1번") and ADDR in r for r in daily["rows"]), daily
        assert daily["overflow"] <= 362, daily
        await pg.screenshot(path=f"{OUT}/live-02-daily.png", full_page=True)

        await pg.click("#dailyExportBtn")
        await pg.wait_for_timeout(1500)
        shared = await pg.evaluate("() => window.__shared || []")
        print("LIVE_SHARE", json.dumps(shared, ensure_ascii=False))
        assert len(shared) == 1, shared
        sf = shared[0]["files"][0]
        assert sf["name"] == f"출근왕_일일출근현황_{DATE}.xlsx" and sf["size"] > 2048, sf
        await pg.screenshot(path=f"{OUT}/live-03-export.png")

        await pg.evaluate("() => setLang('en')")
        await pg.wait_for_timeout(600)
        en = await pg.evaluate("""() => ({
          card: (document.querySelector('#wsList .ws-name')||{}).textContent || '',
          btn: (document.getElementById('dailyExportBtn')||{}).textContent || '',
          daily: (document.querySelector('#dailyListBox .dr-camp')||{}).textContent || ''
        })""")
        print("LIVE_EN", json.dumps(en, ensure_ascii=False))
        assert en["card"] == "Base camp : 1번" and en["btn"].strip().startswith("📊 Export"), en
        await pg.screenshot(path=f"{OUT}/live-04-en.png", full_page=True)
        await pg.evaluate("() => setLang('ko')")
        await pg.wait_for_timeout(400)

        errs = [e for e in errs if "Access is denied" not in e and "ERR_FAILED" not in e
                and "Failed to load resource" not in e]
        print("PAGEERRORS", errs)
        print("BLOCKED_SUPABASE", len(blocked), "GEO_STUBBED", len(geo_calls))
        assert not errs, errs
        assert len(blocked) >= 1, blocked
        assert all("sojlcsdrmgqxykokocoj" in u for u in blocked), blocked
        await b.close()
        print("LIVE_OK")


asyncio.run(main())

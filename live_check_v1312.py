"""v1.3.12 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 차단해 운영 DB 를 건드리지 않는다."""
import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1312"
os.makedirs(OUT, exist_ok=True)
LIVE = "https://kazu6700-crypto.github.io/king/?cb=" + str(int(asyncio.get_event_loop().time()))
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WS = [{"id": "ws_live", "date": "2026-12-10", "name": "라이브 점검 캠프", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"}]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
        blocked = []

        async def block(route):
            blocked.append(route.request.url)
            await route.abort()

        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", block)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script(
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);"
            "localStorage.setItem('king_workspaces',%s);"
            "localStorage.setItem('king_logs','[]');"
            "localStorage.setItem('king_prereg','[]');" % (
                json.dumps(json.dumps(MASTER, ensure_ascii=False)),
                json.dumps(json.dumps(WS, ensure_ascii=False))))
        await pg.goto(LIVE)
        await pg.wait_for_timeout(2000)

        info = await pg.evaluate("""() => ({
          ver: document.querySelector('.intro-ver').textContent,
          foot: (document.getElementById('appFootTop')||{}).textContent,
          home: document.getElementById('screenHome').style.display,
          helpModal: !!document.getElementById('helpModal'),
          qButtons: document.querySelectorAll('.help-q').length,
          qRadius: (()=>{const e=document.querySelector('.role-admin .help-q');
            return e ? [Math.round(e.getBoundingClientRect().width), getComputedStyle(e).borderTopLeftRadius] : null;})()
        })""")
        print("LIVE", json.dumps(info, ensure_ascii=False))
        assert info["ver"] == "v1.3.12", info
        assert info["helpModal"] and info["qButtons"] >= 3 and info["qRadius"] == [19, "50%"], info
        assert info["home"] == "block", info

        # 홈: 관리자용 ? → 팝업만
        await pg.click(".role-admin .help-q")
        await pg.wait_for_timeout(500)
        m = await pg.evaluate("""() => {
          const el = document.getElementById('helpModal'); const c = el.querySelector('.help-card').getBoundingClientRect();
          return {open: el.classList.contains('open'), title: document.getElementById('helpTitle').textContent,
                  lines: el.querySelectorAll('.help-line').length,
                  inside: c.left >= 0 && c.right <= document.documentElement.clientWidth + 0.5,
                  overflow: document.documentElement.scrollWidth,
                  screen: document.getElementById('screenAdmin').style.display};
        }""")
        print("HELP_HOME", json.dumps(m, ensure_ascii=False))
        assert m["open"] and m["title"] == "관리자용" and m["lines"] == 4, m
        assert m["inside"] and m["overflow"] <= 362 and m["screen"] == "none", m
        await pg.screenshot(path=f"{OUT}/12-live-help-home.png")
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(300)

        # 관리자: 탭 ? → 탭 전환 없이 팝업
        await pg.evaluate("() => enterAdmin()")
        await pg.wait_for_timeout(1200)
        tabs = await pg.evaluate("""() => {
          const t = [...document.querySelectorAll('.admin-tabs .seg-btn')];
          const w = document.querySelector('.admin-tabs');
          return {n: t.length, qs: t.filter(b=>b.querySelector('.help-q')).length,
                  rows: new Set(t.map(b=>Math.round(b.getBoundingClientRect().top))).size,
                  noScroll: w.scrollWidth <= w.clientWidth + 1,
                  overflow: document.documentElement.scrollWidth};
        }""")
        print("LIVE_TABS", json.dumps(tabs, ensure_ascii=False))
        assert tabs["n"] == 4 and tabs["qs"] == 4 and tabs["noScroll"] and tabs["overflow"] <= 362, tabs
        await pg.click("#adminMenuDaily .help-q")
        await pg.wait_for_timeout(500)
        a = await pg.evaluate("""() => ({open: document.getElementById('helpModal').classList.contains('open'),
          title: document.getElementById('helpTitle').textContent,
          active: (document.querySelector('.admin-tabs .seg-btn.active-admin')||{}).id})""")
        print("HELP_TAB", json.dumps(a, ensure_ascii=False))
        assert a["open"] and "일일 출근현황" in a["title"] and a["active"] == "adminMenuList", a
        await pg.screenshot(path=f"{OUT}/13-live-help-admin-tab.png")
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(300)

        # 근무자: 카드 ?
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(900)
        w = await pg.evaluate("""() => ({heads: [...document.querySelectorAll('#screenWorker .card-head')].length,
          qs: document.querySelectorAll('#screenWorker .card-head .help-q').length,
          overflow: document.documentElement.scrollWidth})""")
        print("LIVE_WORKER", json.dumps(w, ensure_ascii=False))
        assert w["heads"] == 5 and w["qs"] == 5 and w["overflow"] <= 362, w
        await pg.click("xpath=//h2[@data-i18n='worker.scan_title']/parent::div/span[contains(@class,'help-q')]")
        await pg.wait_for_timeout(500)
        wk = await pg.evaluate("() => ({open: document.getElementById('helpModal').classList.contains('open'),\n          title: document.getElementById('helpTitle').textContent, cam: document.getElementById('camWrap').style.display})")
        print("HELP_WORKER", json.dumps(wk, ensure_ascii=False))
        assert wk["open"] and "QR 카메라" in wk["title"] and wk["cam"] == "none", wk
        await pg.screenshot(path=f"{OUT}/14-live-help-worker-scan.png")
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(300)

        # 영어 전환 확인
        await pg.evaluate("() => { goHome(); setLang('en'); }")
        await pg.wait_for_timeout(500)
        await pg.evaluate("() => openHelp(null,'home.worker')")
        await pg.wait_for_timeout(400)
        en = await pg.evaluate("""() => ({title: document.getElementById('helpTitle').textContent,
          ok: document.getElementById('helpOkBtn').textContent, kicker: document.getElementById('helpKicker').textContent,
          first: (document.querySelector('#helpBody .help-line')||{}).innerText})""")
        print("LIVE_EN", json.dumps(en, ensure_ascii=False))
        assert en["title"] == "For workers" and en["ok"] == "OK", en
        await pg.screenshot(path=f"{OUT}/15-live-help-en.png")
        await pg.evaluate("() => { closeHelp(); setLang('ko'); }")

        errs = [e for e in errs if "Access is denied" not in e]
        print("PAGEERRORS", errs)
        print("BLOCKED_REQUESTS", len(blocked))
        assert not errs, errs
        await b.close()
        print("LIVE_OK")


asyncio.run(main())

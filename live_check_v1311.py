"""v1.3.11 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 차단해 운영 DB 를 건드리지 않는다."""
import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1311"
LIVE = "https://kazu6700-crypto.github.io/king/?cb=" + str(int(asyncio.get_event_loop().time()))
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WS = [{"id": "ws_live", "date": "2026-12-10", "name": "라이브 점검 캠프", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"}]
PRE = [
    {"wsId": "ws_live", "wsName": "라이브 점검 캠프", "date": "2026-12-10", "name": "유용호", "phone": "01067001331",
     "workerType": "일반직", "userName": "유용호", "userPhone": "01067001331", "wsDate": "2026-12-10", "confirmed": True},
]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
        blocked = []
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", lambda r: (blocked.append(r.request.url), asyncio.ensure_future(r.abort())) and None)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script(
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);"
            "localStorage.setItem('king_workspaces',%s);"
            "localStorage.setItem('king_logs','[]');"
            "localStorage.setItem('king_prereg',%s);" % (
                json.dumps(json.dumps(MASTER, ensure_ascii=False)),
                json.dumps(json.dumps(WS, ensure_ascii=False)),
                json.dumps(json.dumps(PRE, ensure_ascii=False))))
        await pg.goto(LIVE)
        await pg.wait_for_timeout(1800)
        info = await pg.evaluate("""() => ({
          ver: document.querySelector('.intro-ver').textContent,
          foot: (document.getElementById('appFootTop')||{}).textContent,
          home: document.getElementById('screenHome').style.display,
          modal: !!document.getElementById('avatarPickerModal'),
          badge: !!document.querySelector('#homeCharImg ~ .avatar-edit-badge')
        })""")
        print("LIVE", json.dumps(info, ensure_ascii=False))
        assert info["ver"] == "v1.3.11" and info["modal"] and info["badge"] and info["home"] == "block", info
        await pg.click("#homeCharImg")
        await pg.wait_for_timeout(500)
        m = await pg.evaluate("""() => {
          const el = document.getElementById('avatarPickerModal');
          const card = el.querySelector('.avatar-ap-card').getBoundingClientRect();
          return {open: el.classList.contains('open'), chips: el.querySelectorAll('.avatar-pick').length,
                  overflow: document.documentElement.scrollWidth,
                  inside: card.left >= 0 && card.right <= document.documentElement.clientWidth + 0.5};
        }""")
        print("MODAL", json.dumps(m, ensure_ascii=False))
        assert m["open"] and m["chips"] == 15 and m["overflow"] <= 362 and m["inside"], m
        await pg.screenshot(path=f"{OUT}/11-live-avatar-modal.png")
        await pg.evaluate("() => closeAvatarPicker()")
        await pg.evaluate("() => enterAdmin()")
        await pg.wait_for_timeout(900)
        r = await pg.evaluate("""() => ({
          rows: Array.from(document.querySelectorAll('#wsList .camp-person')).map(x=>x.innerText.replace(/\\s+/g,' ')),
          sum: (document.querySelector('#wsList .camp-live-sum')||{}).innerText,
          cancel: document.querySelectorAll('#wsList .cp-cancel').length
        })""")
        print("ROSTER", json.dumps(r, ensure_ascii=False))
        assert len(r["rows"]) == 1 and r["cancel"] == 1 and "출근 1명" in r["sum"], r
        await pg.screenshot(path=f"{OUT}/12-live-admin-roster.png", full_page=True)
        errs = [e for e in errs if "Access is denied" not in e]
        print("PAGEERRORS", errs)
        print("BLOCKED_REQUESTS", len(blocked))
        assert not errs, errs
        await b.close()
        print("LIVE_OK")


asyncio.run(main())

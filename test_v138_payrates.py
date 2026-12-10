"""v1.3.8 — 보직별 일당 기본값(11/12/13만) + 계정별 일당 기억 검증.

Supabase 는 가짜 응답으로 가로채서 운영 DB 를 건드리지 않는다.
"""
import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v138"
os.makedirs(OUT, exist_ok=True)

# v1.3.17 — 사업자 권한은 master 승인제. 승인된 사업자(adminApproved)만 캠프를 만든다.
ADMIN = {"name": "테스트사업자", "phone": "01099990001", "role": "admin", "birth6": "830918",
         "bizName": "테스트상사", "bizNo": "1234567890", "nationality": "KR",
         "adminRequested": True, "adminApproved": True}
KEY = "01099990001"
OLD_WS = [{"id": "ws-old", "date": "2026-12-09", "name": "기존 캠프", "gps": None, "gpsRadius": 150,
           "pays": {"일반직": 120000, "특수보직1": 130000, "특수보직2": 140000}, "ownerKey": KEY}]


class FakeDB:
    def __init__(self, user_rows=None):
        self.user_rows = user_rows or []
        self.posts = []
        self.gets = []

    async def handle(self, route):
        req = route.request
        url = req.url
        method = req.method
        if method == "GET":
            self.gets.append(url)
            if "king_users" in url:
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(self.user_rows, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        body = req.post_data or ""
        self.posts.append({"url": url, "body": body})
        return await route.fulfill(status=201, content_type="application/json", body="[]")


async def boot(p, init_user, init_ws, db, extra_js=""):
    b = await p.chromium.launch()
    ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    script = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
              "localStorage.setItem('king_user',%s);"
              "localStorage.setItem('king_workspaces',%s);"
              "localStorage.removeItem('king_pay_rates_cache');" % (
                  json.dumps(json.dumps(init_user, ensure_ascii=False)),
                  json.dumps(json.dumps(init_ws, ensure_ascii=False))))
    if extra_js:
        script += extra_js
    await pg.add_init_script(script)
    await pg.goto("file:///workspace/work/attendance/king-repo/index.html")
    await pg.wait_for_timeout(900)
    return b, pg, errs


async def open_create(pg):
    await pg.evaluate("enterAdmin()")
    await pg.wait_for_timeout(300)
    await pg.evaluate("switchAdminTab('create')")
    await pg.wait_for_timeout(700)


async def inputs(pg):
    return await pg.evaluate("""() => ({
      n: document.getElementById('wsPayNormal').value,
      s1: document.getElementById('wsPaySp1').value,
      s2: document.getElementById('wsPaySp2').value,
      shown: getComputedStyle(document.getElementById('adminPanelCreate')).display
    })""")


async def main():
    async with async_playwright() as p:
        # ── 1) 신규 계정: 11만/12만/13만 ────────────────────────────
        db = FakeDB()
        b, pg, errs = await boot(p, ADMIN, OLD_WS, db)
        await open_create(pg)
        got = await inputs(pg)
        print("1 FRESH", json.dumps(got, ensure_ascii=False))
        assert got["shown"] == "block", got
        assert (got["n"], got["s1"], got["s2"]) == ("110000", "120000", "130000"), got
        await pg.screenshot(path=f"{OUT}/1-fresh-defaults.png", full_page=True)

        # ── 2) 단가 수정 후 캠프 생성 → 계정 저장 ───────────────────
        await pg.evaluate("""() => {
          document.getElementById('wsPayNormal').value = '125000';
          document.getElementById('wsPaySp1').value = '135000';
          document.getElementById('wsPaySp2').value = '145000';
          document.getElementById('wsDate').value = '2026-12-11';
          document.getElementById('wsName').value = '수정단가 캠프';
          document.getElementById('wsUseGps').checked = false;
        }""")
        await pg.evaluate("createWorkspace()")
        await pg.wait_for_timeout(900)
        saved = await pg.evaluate("""() => {
          const u = JSON.parse(localStorage.getItem('king_user') || '{}');
          const c = JSON.parse(localStorage.getItem('king_pay_rates_cache') || '{}');
          const ws = JSON.parse(localStorage.getItem('king_workspaces') || '[]');
          const created = ws.find(w => w.name === '수정단가 캠프');
          const old = ws.find(w => w.id === 'ws-old');
          return { rates: u.defaultPayRates, cache: c['01099990001'], created: created && created.pays, old: old && old.pays };
        }""")
        print("2 SAVED", json.dumps(saved, ensure_ascii=False))
        want = {"일반직": 125000, "특수보직1": 135000, "특수보직2": 145000}
        assert saved["rates"] == want, saved
        assert saved["cache"] == want, saved
        assert saved["created"] == want, saved
        # 기존 캠프 일당은 그대로
        assert saved["old"] == {"일반직": 120000, "특수보직1": 130000, "특수보직2": 140000}, saved
        user_posts = [x for x in db.posts if "king_users" in x["url"]]
        print("2 DB POST", json.dumps([x["url"] for x in user_posts], ensure_ascii=False))
        assert user_posts, db.posts
        prof = None
        for x in user_posts:
            body = json.loads(x["body"])
            prof = body[0].get("profile", {}).get("defaultPayRates")
            if prof:
                break
        print("2 DB PROFILE", json.dumps(prof, ensure_ascii=False))
        assert prof == want, db.posts
        await pg.screenshot(path=f"{OUT}/2-saved-rates.png", full_page=True)

        # ── 3) 같은 기기에서 다시 열기(캐시 복원) ───────────────────
        await pg.evaluate("switchAdminTab('list'); switchAdminTab('create')")
        await pg.wait_for_timeout(700)
        got = await inputs(pg)
        print("3 REOPEN", json.dumps(got, ensure_ascii=False))
        assert (got["n"], got["s1"], got["s2"]) == ("125000", "135000", "145000"), got
        assert not errs, errs

        # ── 3b) 손대지 않고 두 번째 캠프 생성 → 기억한 값 그대로 ────
        await pg.evaluate("""() => {
          document.getElementById('wsDate').value = '2026-12-12';
          document.getElementById('wsName').value = '두번째 캠프';
          document.getElementById('wsUseGps').checked = false;
        }""")
        await pg.evaluate("createWorkspace()")
        await pg.wait_for_timeout(800)
        again = await pg.evaluate("""() => {
          const u = JSON.parse(localStorage.getItem('king_user') || '{}');
          const ws = JSON.parse(localStorage.getItem('king_workspaces') || '[]');
          return { rates: u.defaultPayRates, second: (ws.find(w => w.name === '두번째 캠프') || {}).pays };
        }""")
        print("3b SECOND", json.dumps(again, ensure_ascii=False))
        assert again["rates"] == want and again["second"] == want, again
        await b.close()

        # ── 4) 다른 기기(캐시 없음, king_user 에 저장값) ──────────────
        admin4 = dict(ADMIN, defaultPayRates={"일반직": 115000, "특수보직1": 125000, "특수보직2": 135000})
        b, pg, errs4 = await boot(p, admin4, [], FakeDB())
        await open_create(pg)
        got = await inputs(pg)
        print("4 OTHER DEVICE", json.dumps(got, ensure_ascii=False))
        assert (got["n"], got["s1"], got["s2"]) == ("115000", "125000", "135000"), got
        assert not errs4, errs4
        await b.close()

        # ── 5) DB 에만 저장된 값 → 생성 화면에서 DB 동기화 ───────────
        row = {"user_key": KEY, "name": ADMIN["name"], "phone": KEY, "role": "admin",
               "profile": dict(ADMIN, defaultPayRates={"일반직": 111000, "특수보직1": 122000, "특수보직2": 133000})}
        db5 = FakeDB([row])
        b, pg, errs5 = await boot(p, ADMIN, [], db5)
        await open_create(pg)
        await pg.wait_for_timeout(600)
        got = await inputs(pg)
        print("5 DB SYNC", json.dumps(got, ensure_ascii=False))
        assert (got["n"], got["s1"], got["s2"]) == ("111000", "122000", "133000"), got
        assert not errs5, errs5
        await b.close()

        print("ALL_OK")

asyncio.run(main())

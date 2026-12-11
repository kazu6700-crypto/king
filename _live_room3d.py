"""라이브(GitHub Pages) 3D 방 확인 — 360px 캐처.
DB 호출은 가짜 응답으로 막고, 화면만 라이브 주소에서 가져온다.
"""
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
LIVE = "https://kazu6700-crypto.github.io/king/"
OUT = "/workspace/downloads/chulgeunwang-room3d"
WKEY = "kakao:7000001"
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "F", "nationality": "KR", "nationalityName": "한국"}
ROOM = {"wall": "wall_basic", "floor": "floor_wood", "head": "wear_helmet", "body": "wear_apron",
        "chest": "wear_badge", "props": ["prop_coffee", "prop_plant", "prop_desk", "prop_frame",
                                          "prop_clock", "prop_lamp", "prop_shelf", "prop_bear"]}


def dates(n):
    out, y, m, d = [], 2025, 1, 1
    for i in range(n):
        out.append("%04d-%02d-%02d" % (y, m, d))
        d += 1
        if d > 28:
            d = 1; m += 1
            if m > 12:
                m = 1; y += 1
    return out


class FakeDB:
    def __init__(self, n=210):
        self.rows = [{"id": "ws01_%s" % ds, "ws_id": "ws01", "ws_name": "셰프스푸드", "worker_key": WKEY,
                      "worker_name": WORKER["name"], "worker_phone": WORKER["phone"], "job_type": "일반직",
                      "work_date": ds, "status": "checked_out", "daily_pay": 110000,
                      "check_in_time": "08:00:00", "check_out_time": "17:00:00"} for ds in dates(n)]

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps([{"id": "ws01", "owner_key": "kakao:5228290276", "name": "셰프스푸드",
                                    "work_date": dates(1)[0], "lat": 37.27, "lng": 127.44, "gps_radius": 150,
                                    "pay_rates": {"일반직": 110000}}], ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(self.rows, ensure_ascii=False)
            elif "king_users" in url:
                body = json.dumps([{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"],
                                    "role": "worker", "is_master": False, "profile": WORKER}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=201, content_type="application/json", body="[]")


async def main():
    bang = "?v=%d" % int(time.time())
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--use-gl=angle"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)
        db = FakeDB()
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

        async def empty_js(route):
            await route.fulfill(status=200, content_type="application/javascript", body="")
        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, empty_js)

        pg = await ctx.new_page()
        errs, failed = [], []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        pg.on("requestfailed", lambda r: failed.append(r.url))
        u0 = dict(WORKER, room=ROOM)
        init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang','ko');"
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(u0, ensure_ascii=False))
        init += "localStorage.setItem('king_logs','[]');"
        init += "localStorage.setItem('king_settings',%s);" % json.dumps(json.dumps({"theme": "blue-light"}))
        await pg.add_init_script(init)

        r = await pg.goto(LIVE + bang, wait_until="domcontentloaded")
        print("index status:", r.status if r else None)
        await pg.wait_for_timeout(2500)
        ver = await pg.evaluate("() => (document.querySelector('.intro-ver')||{}).textContent")
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(600)
        await pg.click("#roomPill")
        await pg.wait_for_timeout(2500)
        st = await pg.evaluate("""() => ({
          ver: (document.querySelector('.intro-ver')||{}).textContent,
          cats: [...document.querySelectorAll('#roomCats .room-cat')].map(b => b.innerText.trim()),
          r3d: !!window._room3d,
          calls: window.Room3D ? window.Room3D.stats().calls : null,
          props: window.Room3D ? window.Room3D.stats().props : null,
          canvas: !!document.querySelector('#roomScene canvas'),
          name: (document.getElementById('roomName')||{}).innerText,
          foot: [...document.querySelectorAll('#roomFoot .room-btn')].map(b=>b.innerText.trim()),
          docW: document.documentElement.scrollWidth })""")
        print(json.dumps(st, ensure_ascii=False))
        print("failed requests:", [u.split('/')[-1] for u in failed][:6])
        print("errs:", errs[:4])
        await pg.screenshot(path=f"{OUT}/30-live-360.png")
        await pg.locator("#roomScene").screenshot(path=f"{OUT}/30-live-scene.png")

        # 드래그 회전
        box = await pg.locator("#roomScene").bounding_box()
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        await pg.mouse.move(cx, cy); await pg.mouse.down()
        for i in range(10):
            await pg.mouse.move(cx - i * 7, cy); await pg.wait_for_timeout(16)
        await pg.mouse.up()
        await pg.wait_for_timeout(500)
        print("after drag:", json.dumps(await pg.evaluate("() => window.Room3D.stats()"), ensure_ascii=False))
        await pg.locator("#roomScene").screenshot(path=f"{OUT}/31-live-drag-scene.png")
        await ctx.close()

        # 출근 완료 알림 (라이브)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, empty_js)
        pg = await ctx.new_page()
        e2 = []
        pg.on("pageerror", lambda e: e2.append(str(e)))
        await pg.add_init_script(init)
        await pg.goto(LIVE + bang, wait_until="domcontentloaded")
        await pg.wait_for_timeout(2200)
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(500)
        await pg.evaluate("""async () => {
          await commitAttendance({wsId:'ws01', date: todayStr(), name:'셰프스푸드',
             pays:{'일반직':110000}}, '출근', {jobType:'일반직'});
        }""")
        await pg.wait_for_timeout(500)
        print("popup:", await pg.evaluate("() => !!document.getElementById('cdBg')"),
              "| errs:", e2[:3])
        await pg.screenshot(path=f"{OUT}/32-live-done-360.png")
        await ctx.close()
        await br.close()

asyncio.run(main())

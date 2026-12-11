"""2D 폴백 확인 — WebGL 을 끄고 방을 열어 기존 2D 그림이 그대로 뜨는지."""
import asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
SITE = "/workspace/work/attendance/king-repo"
OUT = "/workspace/downloads/chulgeunwang-room3d"
PORT = 8951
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
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=SITE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            kw = {"args": ["--no-sandbox", "--disable-webgl", "--disable-3d-apis",
                           "--disable-gpu", "--disable-software-rasterizer"]}
            if os.path.exists(CHROME):
                kw["executable_path"] = CHROME
            br = await p.chromium.launch(**kw)
            ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)
            db = FakeDB()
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
            u0 = dict(WORKER, room=ROOM)
            init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang','ko');"
            init += "if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(u0, ensure_ascii=False))
            init += "if(!localStorage.getItem('king_logs'))localStorage.setItem('king_logs','[]');"
            init += "localStorage.setItem('king_settings',%s);" % json.dumps(json.dumps({"theme": "blue-light"}))
            await pg.add_init_script(init)
            await pg.goto("http://localhost/index.html", wait_until="domcontentloaded")
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(500)
            await pg.click("#roomPill")
            await pg.wait_for_timeout(1500)
            st = await pg.evaluate("""() => ({
              gl: (() => { try { const c=document.createElement('canvas'); return !!(c.getContext('webgl')||c.getContext('webgl2')); } catch(e){ return false; } })(),
              r3d: !!window._room3d,
              r3dOk: window.Room3D ? window.Room3D.ok() : null,
              svg: !!document.querySelector('#roomScene svg'),
              char: !!document.querySelector('#roomScene .rs-char'),
              layers: document.querySelectorAll('#roomScene .rs-layer').length,
              items: document.querySelectorAll('#roomScene .ri').length,
              save: !!document.getElementById('roomSave'),
              docW: document.documentElement.scrollWidth })""")
            print(json.dumps(st, ensure_ascii=False))
            print("errs:", errs[:4])
            await pg.locator("#roomScene").screenshot(path=f"{OUT}/20-fallback-2d-scene.png")
            await pg.screenshot(path=f"{OUT}/20-fallback-2d-360.png")
            await ctx.close()
            await br.close()
    finally:
        srv.terminate()

asyncio.run(main())

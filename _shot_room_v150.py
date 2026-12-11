"""내 방 꾸미기 — 꾸민 상태(전체 해금) 확인용 스크린샷
사용: python3 shot_room_full.py [--out DIR] [--theme blue-light|green-light|blue-dark|green-dark]
"""
import argparse, asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
SITE = "/workspace/work/king-repo"
PORT = 8933

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "F", "nationality": "KR", "nationalityName": "한국"}
WORKER_M = dict(WORKER, name="박근무", phone="01044445555", kakaoId="7000002", gender="M")


def day(n):
    m, d = (12, n) if n <= 31 else (1, n - 31)
    return "2026-%02d-%02d" % (m, d)


def mk_logs(n, w):
    out = []
    for i in range(1, n + 1):
        for mode, tm in (("출근", "08:00:00"), ("퇴근", "17:00:00")):
            out.append({"date": day(i), "time": tm, "wsName": "셰프스푸드", "wsId": "ws%02d" % i,
                        "mode": mode, "name": w["name"], "phone": w["phone"], "userName": w["name"],
                        "userPhone": w["phone"], "workerType": "일반직", "dailyPay": 110000 if mode == "출근" else 0,
                        "pay": 0, "wsDate": day(i)})
    return out


class FakeDB:
    def __init__(self, w):
        self.w = w

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps([{"id": "ws01", "owner_key": "kakao:5228290276", "name": "셰프스푸드",
                                    "work_date": day(1), "lat": 37.27, "lng": 127.44, "gps_radius": 150,
                                    "pay_rates": {"일반직": 110000}}], ensure_ascii=False)
            elif "king_users" in url:
                body = json.dumps([{"user_key": "kakao:" + str(self.w["kakaoId"]), "name": self.w["name"],
                                    "phone": self.w["phone"], "role": "worker", "is_master": False,
                                    "profile": self.w}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=201, content_type="application/json", body="[]")


async def shot(br, out, name, worker, days, setup, theme="blue-light", lang="ko"):
    ctx = await br.new_context(viewport={"width": 360, "height": 820}, locale="ko-KR", device_scale_factor=2)
    db = FakeDB(worker)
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
    logs = mk_logs(days, worker)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang',%s);" % json.dumps(lang))
    init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(worker, ensure_ascii=False))
    init += "localStorage.setItem('king_logs',%s);" % json.dumps(json.dumps(logs, ensure_ascii=False))
    init += "localStorage.setItem('king_settings',%s);" % json.dumps(json.dumps({"theme": theme}))
    await pg.add_init_script(init)
    await pg.goto("http://localhost/index.html", wait_until="domcontentloaded")
    await pg.wait_for_timeout(1500)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(500)
    await pg.evaluate("(logs) => { saveLogs(logs); }", logs)
    await pg.wait_for_timeout(200)
    await pg.evaluate("() => { Room.items.forEach(i => { i.day = 0; }); }")
    if setup:
        await pg.evaluate(setup)
    await pg.evaluate("() => roomOpen()")
    await pg.wait_for_timeout(1500)
    await pg.screenshot(path=f"{out}/{name}.png")
    try:
        el = await pg.query_selector("#roomScene")
        await el.screenshot(path=f"{out}/{name}-scene.png")
        html = await pg.evaluate("() => document.querySelectorAll('#roomScene .rs-layer')[1].innerHTML.length")
        print("  floor html len:", html)
    except Exception as e:
        print("  scene shot fail", e)
    print(name, "errs:", errs[:4], "days:", await pg.evaluate("() => Room.days()"))
    print("  build:", await pg.evaluate("() => [Room.items.find(i=>i.id==='floor_wood').art('u').includes('68.2'), Room.items.find(i=>i.id==='wear_apron').wear.wFrac]"))
    print("  brick:", (await pg.evaluate("() => Room.items.find(i=>i.id==='wall_brick').art('u')"))[:260].replace("\n"," "))
    if "brick" in name:
        print("  room:", await pg.evaluate("() => JSON.stringify((getUser()||{}).room)"))
        print("  wallinuse:", await pg.evaluate("() => document.querySelectorAll('#roomScene .rs-layer')[0].innerHTML.slice(0,400)"))
    await ctx.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/downloads/room-shots")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=SITE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    FULL = """() => {
      const u = getUser();
      u.room = { wall:"wall_basic", floor:"floor_wood", head:"wear_helmet", body:"wear_apron",
                 chest:"wear_badge", props:["prop_clock","prop_frame","prop_lamp","prop_plant","prop_desk","prop_coffee","prop_shelf","prop_bear"] };
      localStorage.setItem("king_user", JSON.stringify(u));
    }"""
    MIN = """() => {
      const u = getUser();
      u.room = { wall:"wall_basic", floor:"floor_wood", head:"", body:"", chest:"", props:[] };
      localStorage.setItem("king_user", JSON.stringify(u));
    }"""
    try:
        async with async_playwright() as p:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists(CHROME):
                kw["executable_path"] = CHROME
            br = await p.chromium.launch(**kw)
            await shot(br, a.out, "10-full-f", WORKER, 40, FULL)
            await shot(br, a.out, "11-full-m", WORKER_M, 40, FULL.replace("wear_helmet", "wear_crown"))
            await shot(br, a.out, "12-empty-f", WORKER, 40, MIN)
            await shot(br, a.out, "13-night", WORKER, 40, FULL.replace('wall:"wall_basic"', 'wall:"wall_night"'))
            await shot(br, a.out, "14-rug-peach", WORKER, 40, FULL.replace('wall:"wall_basic"', 'wall:"wall_peach"').replace('floor:"floor_wood"', 'floor:"floor_rug"'))
            await shot(br, a.out, "15-brick-tile", WORKER, 40, FULL.replace('wall:"wall_basic"', 'wall:"wall_brick"').replace('floor:"floor_wood"', 'floor:"floor_tile"'))
            await shot(br, a.out, "16-dark", WORKER, 40, FULL, theme="blue-dark")
            await br.close()
    finally:
        srv.terminate()


asyncio.run(main())

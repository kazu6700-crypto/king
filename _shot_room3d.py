"""내 방 3D 디오라마 — 로컬 캐처·성능 측정.

360×780 / 320×568, 라이트·다크 테마. WebGL 은 SwiftShader(소프트)로 돈다.
사용: python3 shot_room3d.py [--site DIR] [--out DIR]
"""
import argparse, asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

SITE = "/workspace/work/attendance/king-repo"
OUT = "/workspace/downloads/chulgeunwang-room3d"
PORT = 8931
WKEY = "kakao:7000001"
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "F", "nationality": "KR", "nationalityName": "한국"}


def dates(n):
    out = []
    y, m, d = 2025, 1, 1
    for i in range(n):
        out.append("%04d-%02d-%02d" % (y, m, d))
        d += 1
        if d > 28:
            d = 1; m += 1
            if m > 12:
                m = 1; y += 1
    return out


def mk_logs(n):
    rows = []
    for ds in dates(n):
        for mode, tm, pay in (("출근", "08:00:00", 110000), ("퇴근", "17:00:00", 0)):
            rows.append({"date": ds, "time": tm, "wsName": "셰프스푸드", "wsId": "ws01",
                         "mode": mode, "name": WORKER["name"], "phone": WORKER["phone"],
                         "userName": WORKER["name"], "userPhone": WORKER["phone"], "workerType": "일반직",
                         "dailyPay": pay, "pay": 0, "wsDate": ds})
    return rows


def mk_att(n):
    return [{"id": "ws01_%s" % ds, "ws_id": "ws01", "ws_name": "셰프스푸드", "worker_key": WKEY,
             "worker_name": WORKER["name"], "worker_phone": WORKER["phone"], "job_type": "일반직",
             "work_date": ds, "status": "checked_out", "daily_pay": 110000,
             "check_in_time": "08:00:00", "check_out_time": "17:00:00", "dist_text": None}
            for ds in dates(n)]


class FakeDB:
    def __init__(self, n=210):
        self.att = mk_att(n)

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps([{"id": "ws01", "owner_key": "kakao:5228290276", "name": "셰프스푸드",
                                    "work_date": dates(1)[0], "lat": 37.27, "lng": 127.44, "gps_radius": 150,
                                    "pay_rates": {"일반직": 110000}}], ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(self.att, ensure_ascii=False)
            elif "king_users" in url:
                body = json.dumps([{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"],
                                    "role": "worker", "is_master": False, "profile": WORKER}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=201, content_type="application/json", body="[]")


ALL_ITEMS = ["wall_basic", "wall_peach", "wall_night", "wall_brick"]
ROOM = {"wall": "wall_basic", "floor": "floor_wood",
        "head": "wear_helmet", "body": "wear_apron", "chest": "wear_badge",
        "props": ["prop_coffee", "prop_plant", "prop_desk", "prop_frame", "prop_clock",
                  "prop_lamp", "prop_shelf", "prop_bear"]}


async def boot(br, vw, vh, n=210, lang="ko", theme="blue-light", room=None):
    ctx = await br.new_context(viewport={"width": vw, "height": vh}, locale="ko-KR", device_scale_factor=2)
    db = FakeDB(n)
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

    u0 = dict(WORKER)
    if room:
        u0["room"] = room
    logs = mk_logs(n)
    init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
    init += "localStorage.setItem('king_lang',%s);" % json.dumps(lang)
    init += "if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(u0, ensure_ascii=False))
    init += "if(!localStorage.getItem('king_logs'))localStorage.setItem('king_logs',%s);" % json.dumps(json.dumps(logs, ensure_ascii=False))
    init += "localStorage.setItem('king_settings',%s);" % json.dumps(json.dumps({"theme": theme}))
    await pg.add_init_script(init)
    await pg.goto("http://localhost/index.html", wait_until="domcontentloaded")
    await pg.wait_for_timeout(1600)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(600)
    await pg.evaluate("(logs) => { saveLogs(logs); }", logs)
    await pg.evaluate("() => { paintWorkerHome(); }")
    await pg.wait_for_timeout(400)
    return ctx, pg, errs


async def open_room(pg):
    await pg.click("#roomPill")
    await pg.wait_for_timeout(1800)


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
    report = {}
    try:
        async with async_playwright() as p:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage",
                           "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
                           "--use-gl=angle", "--ignore-gpu-blocklist"]}
            if os.path.exists(CHROME):
                kw["executable_path"] = CHROME
            br = await p.chromium.launch(**kw)

            for (vw, vh, tag) in ((360, 780, "360"), (320, 568, "320")):
                for theme in ("blue-light", "blue-dark"):
                    ctx, pg, errs = await boot(br, vw, vh, theme=theme, room=ROOM)
                    await open_room(pg)
                    st = await pg.evaluate("() => window.Room3D ? window.Room3D.stats() : null")
                    has = await pg.evaluate("""() => ({
                       canvas: !!document.querySelector('#roomScene canvas'),
                       svg: !!document.querySelector('#roomScene svg'),
                       r3d: !!window._room3d,
                       docW: document.documentElement.scrollWidth,
                       h: document.getElementById('roomScene').clientHeight })""")
                    path = f"{OUT}/{tag}-{theme}.png"
                    await pg.screenshot(path=path)
                    await pg.locator("#roomScene").screenshot(path=f"{OUT}/{tag}-{theme}-scene.png")
                    print(tag, theme, json.dumps(st, ensure_ascii=False), json.dumps(has, ensure_ascii=False),
                          "errs:", errs[:3])
                    report[f"{tag}-{theme}"] = {"stats": st, "dom": has, "errs": errs[:5]}

                    if tag == "360" and theme == "blue-light":
                        # 드래그 — 좌우 회전 + 프레임
                        box = await pg.locator("#roomScene").bounding_box()
                        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
                        await pg.mouse.move(cx, cy)
                        await pg.mouse.down()
                        for i in range(12):
                            await pg.mouse.move(cx - i * 6, cy)
                            await pg.wait_for_timeout(16)
                        await pg.mouse.up()
                        await pg.wait_for_timeout(500)
                        st2 = await pg.evaluate("() => window.Room3D.stats()")
                        await pg.locator("#roomScene").screenshot(path=f"{OUT}/drag-left-scene.png")
                        print("drag →", json.dumps(st2, ensure_ascii=False))
                        report["drag"] = st2
                        # 세로 스크롤이 막히지 않는지
                        await pg.mouse.move(cx, cy)
                        await pg.mouse.wheel(0, 260)
                        await pg.wait_for_timeout(300)
                        sc = await pg.evaluate("() => document.querySelector('.room-wrap').scrollTop")
                        print("scrollTop after wheel:", sc)
                        report["scroll"] = sc
                        # 아이템 교체 (벽돌 벽 + 타일 바닥)
                        await pg.evaluate("() => { Room.open(); }")
                        await pg.evaluate("() => { const b=[...document.querySelectorAll('[data-item]')]; }")
                        await pg.wait_for_timeout(200)
                    await ctx.close()

            # 아이템 적용 화면들 — 벽지 4종 · 바닥 3종
            ctx, pg, errs = await boot(br, 360, 780, room=dict(ROOM, wall="wall_brick", floor="floor_tile"))
            await open_room(pg)
            await pg.locator("#roomScene").screenshot(path=f"{OUT}/v-brick-tile-scene.png")
            await pg.screenshot(path=f"{OUT}/v-brick-tile-360.png")
            print("brick/tile errs:", errs[:3])
            await ctx.close()

            ctx, pg, errs = await boot(br, 360, 780, room=dict(ROOM, wall="wall_night", floor="floor_rug"))
            await open_room(pg)
            await pg.locator("#roomScene").screenshot(path=f"{OUT}/v-night-rug-scene.png")
            print("night errs:", errs[:3])
            await ctx.close()

            ctx, pg, errs = await boot(br, 360, 780, room=dict(ROOM, wall="wall_peach", floor="floor_wood",
                                                              head="wear_crown", body="", chest=""))
            await open_room(pg)
            await pg.locator("#roomScene").screenshot(path=f"{OUT}/v-crown-scene.png")
            print("crown errs:", errs[:3])
            await ctx.close()

            await br.close()
    finally:
        srv.terminate()
    with open(f"{OUT}/report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("done →", OUT)


asyncio.run(main())

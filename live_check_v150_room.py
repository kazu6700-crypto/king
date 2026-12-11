"""v1.5.0 — 라이브(깃허브 페이지스)에서 내 방 꾸미기 동작 확인.

공용 DB(Supabase) 요청은 가로채 빈 응답으로 돌려준다 → 실제 DB에는 아무것도 쓰지 않는다.
확인: 배포된 index.html·room.css·room.js 로드, 홈 '내 방' 버튼, 방 화면·캐릭터·아이템 그리드,
      360px 넘침 없음, 콘솔 에러 0
사용: python3 live_check_v150_room.py [--out DIR] [--url URL]
"""
import argparse, asyncio, json, os, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
URL = "https://kazu6700-crypto.github.io/king/"
OUT = "/workspace/downloads/chulgeunwang-v150-live"

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "F", "nationality": "KR", "nationalityName": "한국"}
fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:240]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def day(n):
    return "2026-12-%02d" % n if n <= 31 else "2027-01-%02d" % (n - 31)


def mk_logs(n):
    out = []
    for i in range(1, n + 1):
        for mode, tm in (("출근", "08:00:00"), ("퇴근", "17:00:00")):
            out.append({"date": day(i), "time": tm, "wsName": "셰프스푸드", "wsId": "ws%02d" % i, "mode": mode,
                        "name": WORKER["name"], "phone": WORKER["phone"], "userName": WORKER["name"],
                        "userPhone": WORKER["phone"], "workerType": "일반직", "dailyPay": 110000,
                        "pay": 0, "wsDate": day(i)})
    return out


async def main():
    global URL, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    URL, OUT = a.url, a.out
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 820}, locale="ko-KR", device_scale_factor=2)

        async def db_block(route):
            if route.request.method in ("GET", "HEAD"):
                return await route.fulfill(status=200, content_type="application/json", body="[]")
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db_block)
        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, lambda r: r.fulfill(status=200, content_type="application/javascript", body=""))

        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        assets = {}
        pg.on("response", lambda r: assets.update({r.url.split("king/")[-1].split("?")[0]: r.status})
              if "github.io/king/" in r.url else None)

        logs = mk_logs(12)
        init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
                "localStorage.setItem('king_lang','ko');")
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(WORKER, ensure_ascii=False))
        init += "localStorage.setItem('king_logs',%s);" % json.dumps(json.dumps(logs, ensure_ascii=False))
        await pg.add_init_script(init)
        await pg.goto(URL, wait_until="domcontentloaded")
        await pg.wait_for_timeout(2200)

        print("[1] 배포 파일")
        print("   ", {k: v for k, v in assets.items() if k in ("index.html", "room.js", "room.css")})
        check("room.js 200", assets.get("room.js") == 200, assets.get("room.js"))
        check("room.css 200", assets.get("room.css") == 200, assets.get("room.css"))
        ver = await pg.evaluate("() => [window.Room ? Room.items.length : -1, localStorage.getItem('king_lang')]")
        check("room.js 실행(아이템 19종)", ver[0] == 19, ver)

        print("[2] 홈 → 내 방")
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(700)
        # 공용 DB를 막아 둔 상태라 동기화가 기기 기록을 비운다 → 실제 근무자와 같은 상태로 다시 채운다
        await pg.evaluate("(logs) => { saveLogs(logs); paintWorkerHome(); }", logs)
        await pg.wait_for_timeout(300)
        home = await pg.evaluate("""() => ({
          pill: (document.getElementById('roomPill') || {}).innerText,
          tabs: [...document.querySelectorAll('#wTabBar .wt-tab')].map(b => b.innerText.trim()),
          docW: document.documentElement.scrollWidth })""")
        print("   ", json.dumps(home, ensure_ascii=False))
        check("'내 방' 버튼 있음", "내 방" in (home["pill"] or ""), home["pill"])
        check("하단 탭 3개 유지", home["tabs"] == ["홈", "달력", "통계"], home["tabs"])
        await pg.screenshot(path=f"{OUT}/live-01-home-360.png")

        await pg.click("#roomPill")
        await pg.wait_for_timeout(1500)
        room = await pg.evaluate("""() => ({
          open: document.getElementById('roomModal').classList.contains('open'),
          days: (document.getElementById('roomDayChip') || {}).innerText,
          cats: [...document.querySelectorAll('#roomCats .room-cat')].length,
          items: document.querySelectorAll('#roomGrid .room-item').length,
          char: !!document.querySelector('#roomScene .rs-char'),
          docW: document.documentElement.scrollWidth })""")
        print("   ", json.dumps(room, ensure_ascii=False))
        check("방 화면 열림", room["open"] is True)
        check("출근 12일 표시", "12" in (room["days"] or ""), room["days"])
        check("카테고리 4·아이템 4(배경)", room["cats"] == 4 and room["items"] == 4, room)
        check("캐릭터 그려짐", room["char"] is True)
        check("360px 넘침 없음", room["docW"] <= 360, room["docW"])
        await pg.screenshot(path=f"{OUT}/live-02-room-360.png")
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await br.close()

    print("\n결과:", "모두 통과" if not fails else ("실패: %s" % fails))
    return 1 if fails else 0


sys.exit(asyncio.run(main()))

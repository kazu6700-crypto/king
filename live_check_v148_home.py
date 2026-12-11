"""v1.4.9 라이브 확인 — 홈 역할 카드(인트로 아트와 같은 얼굴의 캐릭터가 카드를 잡은 구도). Supabase는 가짜 응답.
 - 라이브 index.html = 이 커밋 파일(MD5)
 - 라이브 카드 이미지 200 · 두 카드 위아래 · 캐릭터가 화면 안 · 클릭 동선 3개
 - 360px 넘침 없음 · 콘솔 에러 0 · 스크린숏 → downloads/chulgeunwang-v148-live/
사용: python3 live_check_v148_home.py
"""
import asyncio, hashlib, json, os, time, urllib.request
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE = "https://kazu6700-crypto.github.io/king/"
OUT = "/workspace/downloads/chulgeunwang-v148-live"
ADMIN = {"name": "박사장", "phone": "01055557777", "role": "admin", "adminApproved": True,
         "kakaoId": "7000002", "bizName": "린트물류", "workerType": "일반직"}
fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:240]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


async def main():
    os.makedirs(OUT, exist_ok=True)
    z = str(int(time.time() * 1000))
    raw = urllib.request.urlopen(LIVE + "index.html?z=" + z, timeout=25).read()
    local_md5 = hashlib.md5(open(LOCAL, "rb").read()).hexdigest()
    live_md5 = hashlib.md5(raw).hexdigest()
    print("    local md5", local_md5, "· 라이브 원본 md5", live_md5, "·", len(raw), "bytes")
    check("라이브 index.html = 이 커밋 파일", local_md5 == live_md5)
    check("라이브에 새 역할 카드 마크업", b"role_boss_640.png" in raw and b"role_worker_640.png" in raw)
    for f in ("brand/role_boss_640.png", "brand/role_worker_640.png"):
        r = urllib.request.urlopen(LIVE + f + "?z=" + z, timeout=25)
        check("라이브 " + f + " 200", r.status == 200 and len(r.read()) > 30000, r.status)

    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        for w, h in ((360, 640), (360, 780)):
            ctx = await br.new_context(viewport={"width": w, "height": h}, locale="ko-KR", device_scale_factor=3)

            async def fake(route):
                if route.request.method == "DELETE":
                    return await route.fulfill(status=204, body="")
                return await route.fulfill(status=200, content_type="application/json", body="[]")
            await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)

            async def empty_js(route):
                await route.fulfill(status=200, content_type="application/javascript", body="")
            for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
                await ctx.route(u, empty_js)

            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            bad = []
            pg.on("response", lambda r: bad.append(str(r.status) + " " + r.url[-60:]) if r.status >= 400 else None)
            init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang','ko');"
                    "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(ADMIN, ensure_ascii=False)))
            await pg.add_init_script(init)
            await pg.goto(LIVE + "?z=" + str(int(time.time() * 1000)), wait_until="domcontentloaded")
            await pg.wait_for_timeout(2000)
            s = await pg.evaluate("""() => { const R = s => { const e = document.querySelector(s); if (!e) return null;
                 const r = e.getBoundingClientRect(); return {l:Math.round(r.left), r:Math.round(r.right), t:Math.round(r.top), b:Math.round(r.bottom), w:Math.round(r.width), h:Math.round(r.height)}; };
               return {docW: document.documentElement.scrollWidth, vw: innerWidth,
                 c1: R('.role-pick-admin'), c2: R('.role-pick-worker'), ch1: R('.role-pick-admin .role-char'), ch2: R('.role-pick-worker .role-char'),
                 btn: R('#homeIntroBtn'), imgs: [...document.querySelectorAll('.role-char')].map(i => [i.naturalWidth, i.naturalHeight, i.complete]),
                 labels: [...document.querySelectorAll('.role-pick-name')].map(x => x.textContent.trim())}; }""")
            tag = f"{w}x{h}"
            check(f"{tag} 라이브 카드 이미지 로드", all(i[0] > 0 and i[2] for i in s["imgs"]), s["imgs"])
            check(f"{tag} 라이브 두 카드 위아래·같은 폭", s["c1"]["b"] <= s["c2"]["t"] and s["c1"]["w"] == s["c2"]["w"], (s["c1"], s["c2"]))
            check(f"{tag} 라이브 캐릭터가 화면 안", s["ch1"]["l"] >= 0 and s["ch2"]["r"] <= s["vw"], (s["ch1"], s["ch2"]))
            check(f"{tag} 라이브 카드+버튼 한 화면", s["btn"]["b"] <= h, (s["btn"], h))
            check(f"{tag} 라이브 넘침 없음", s["docW"] == s["vw"], (s["docW"], s["vw"]))
            check(f"{tag} 라이브 라벨", s["labels"] == ["사업자용", "근무자용"], s["labels"])
            check(f"{tag} 콘솔에러 없음", not errs, errs[:3])
            check(f"{tag} 4xx/5xx 없음", not bad, bad[:3])
            await pg.screenshot(path=os.path.join(OUT, f"live-home-{w}x{h}.png"), full_page=True)
            await pg.click(".role-pick-admin"); await pg.wait_for_timeout(700)
            a = await pg.evaluate("() => [getComputedStyle(document.getElementById('screenAdmin')).display, getComputedStyle(document.getElementById('screenHome')).display]")
            check(f"{tag} 사업자 카드 → 사업자 화면", a[0] != "none" and a[1] == "none", a)
            await pg.evaluate("() => goHome()"); await pg.wait_for_timeout(400)
            await pg.click(".role-pick-worker"); await pg.wait_for_timeout(700)
            b = await pg.evaluate("() => [getComputedStyle(document.getElementById('screenWorker')).display, getComputedStyle(document.getElementById('screenHome')).display]")
            check(f"{tag} 근무자 카드 → 근무자 화면", b[0] != "none" and b[1] == "none", b)
            await pg.evaluate("() => goHome()"); await pg.wait_for_timeout(400)
            await pg.click("#homeIntroBtn"); await pg.wait_for_timeout(500)
            c = await pg.evaluate("() => [getComputedStyle(document.getElementById('screenIntro')).display, getComputedStyle(document.getElementById('appShell')).display]")
            check(f"{tag} 초기화면으로", c[0] != "none" and c[1] == "none", c)
            await ctx.close()
        await br.close()
    print("FAILS:", fails if fails else "none")


asyncio.run(main())

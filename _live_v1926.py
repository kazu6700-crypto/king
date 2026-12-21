"""v1.9.26 라이브(GitHub Pages) 확인 — 헤드리스 390×844 스크린샷 포함.

- https://kazu6700-crypto.github.io/king/version.json 이 1.9.26 인지 확인
- 라이브 index.html 을 실제로 불러와 사업자(마스터) 3탭·상단 바를 확인하고 스크린샷 저장
- Supabase 요청은 전부 가로채 빈 응답만 준다(운영 DB 읽기·쓰기 0회)
"""
import asyncio, json, os, sys, urllib.request
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
LIVE = "https://kazu6700-crypto.github.io/king/"
OUT = "/workspace/downloads/chulgeunon-v1926"
os.makedirs(OUT, exist_ok=True)

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin",
          "userKey": "01067001331", "bizNo": "01067001331", "gender": "M",
          "birth6": "830918", "nationality": "KR"}
PENDING = [{"user_key": "01099990001", "name": "승인대기1", "phone": "01099990001", "role": "admin",
            "biz_no": "999-99-00001", "biz_name": "대기상사1", "is_master": False,
            "profile": {"adminRequested": True, "adminRequestedAt": "2026-12-20T01:00:00Z"}}]


def check(name, ok, detail=""):
    print(("  OK   " if ok else "  FAIL ") + name + ((" · " + str(detail)) if detail else ""), flush=True)
    return ok


async def main():
    ok = True
    req = urllib.request.Request(LIVE + "version.json?t=%d" % (__import__("time").time()), headers={"Cache-Control": "no-cache"})
    ver = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    ok &= check("라이브 version.json == 1.9.26", ver.get("version") == "1.9.26" and str(ver.get("build", "")).startswith("1.9.26-"), ver)

    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)

        async def handler(route):
            u = route.request.url
            if "sojlcsdrmgqxykokocoj.supabase.co" in u:
                if route.request.method != "GET":
                    return await route.fulfill(status=201, content_type="application/json", body="[]")
                body = "[]"
                if "rest/v1/king_users" in u and "select=user_key" in u:
                    body = json.dumps(PENDING, ensure_ascii=False)
                return await route.fulfill(status=200, content_type="application/json", body=body)
            return await route.continue_()
        await ctx.route("**/*", handler)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" and "supabase" not in m.text else None)
        await pg.goto(LIVE + "?t=live1926", wait_until="load")
        await pg.wait_for_timeout(1500)
        await pg.evaluate("(u)=>{localStorage.clear();localStorage.setItem('king_user',JSON.stringify(u));}", MASTER)
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(2000)
        if await pg.is_visible(".role-pick-admin"):
            await pg.click(".role-pick-admin")
            await pg.wait_for_timeout(1800)
        await pg.evaluate("()=>{window.syncAll = async () => {};}")
        info = await pg.evaluate("""()=>({
            build: window.APP_BUILD,
            tabs: [...document.querySelectorAll('#adminTabBar .ad-tab')].map(b=>[b.getAttribute('data-tab'), b.innerText.trim()]),
            nav: [...document.querySelectorAll('#adminNavDuo button')].map(b=>b.innerText.trim()),
            today: getComputedStyle(document.getElementById('adTabToday')).display,
            homeEl: !!document.getElementById('adTabHome'),
            badge: (()=>{const b=document.getElementById('tdApproveBadge');return {vis:!!(b&&b.getClientRects().length), txt:(b||{}).innerText||''};})(),
            export1: document.querySelectorAll('[onclick*="openExport"]').length
        })""")
        print("live:", info)
        ok &= check("라이브 빌드 1.9.26", str(info.get("build", "")).startswith("1.9.26-"), info.get("build"))
        ok &= check("라이브 하단 3탭(오늘·캠프·정산)", [t[0] for t in info["tabs"]] == ["today", "camps", "pay"] and [t[1] for t in info["tabs"]] == ["오늘", "캠프", "정산"], info["tabs"])
        ok &= check("라이브 상단 바(← 뒤로·🏠 역할 선택·↻)", info["nav"] == ["← 뒤로", "🏠 역할 선택", "↻"], info["nav"])
        ok &= check("라이브 기본 진입 today · adTabHome 없음", info["today"] == "block" and not info["homeEl"], (info["today"], info["homeEl"]))
        ok &= check("라이브 마스터 승인 대기 배지(1건)", info["badge"]["vis"] and "승인 대기 1건" in info["badge"]["txt"], info["badge"])
        ok &= check("라이브 openExport 버튼 1개", info["export1"] == 1, info["export1"])
        await pg.screenshot(path=f"{OUT}/live-today-tab.png")
        await pg.evaluate("()=>switchAdminTab('pay')")
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=f"{OUT}/live-pay-tab.png")
        ok &= check("라이브 JS 오류 없음", not errs, errs[:3])
        await ctx.close()
        await br.close()
    print("LIVE RESULT:", "ALL PASS" if ok else "FAILED")
    sys.exit(0 if ok else 1)


asyncio.run(main())

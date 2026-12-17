"""v1.9.21 — BRINBEAT 미니게임 검증 (직원 홈 버튼 → 전체화면 게임 → 하루 2판 → 마일리지)

v1.9.24 부터 게임 화면은 코스터비트 COASTERBEAT(coasterbeat/index.html)다.
호스트 규약(ready/limit/result/reward/back)은 그대로라 이 검사는 그대로 쓴다.
게임 자체(씬·에셋 분리)는 _test_v1924_coasterbeat.py 가 맡는다.

로컬 저장소 파일을 Playwright 라우터로 그대로 물려서 검사한다(외부 네트워크·운영 DB 쓰기 0회).
게임 한 판은 실제 연주 상태로 들어간 뒤 `BrinbeatTest.finish(점수)` 로 결과 화면까지 태운다.

    python3 _test_v1921_brinbeat.py
"""
import asyncio, mimetypes, os, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "http://local.test"
OUT = "/workspace/downloads/chulgeunon-v1921"
TODAY = None

USER = {"name": "테스트근무자", "phone": "01055551234", "gender": "M", "role": "worker",
        "userKey": "01055551234", "job": "보세사", "birth6": "830918", "nationality": "KR"}
MASTER = {"name": "유용호", "phone": "01067001331", "gender": "M", "role": "admin",
          "userKey": "01067001331", "bizNo": "01067001331", "birth6": "830918", "nationality": "KR"}

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  OK   " if ok else "  FAIL ") + name + ((" · " + str(detail)) if detail else ""), flush=True)


def mime_for(path):
    mt, _ = mimetypes.guess_type(path)
    if not mt:
        mt = "application/javascript" if path.endswith((".js", ".mjs")) else "application/octet-stream"
    if mt.startswith("text/") or mt in ("application/javascript", "application/json"):
        mt += "; charset=utf-8"
    return mt


async def install(ctx):
    async def handler(route):
        url = route.request.url
        if "sojlcsdrmgqxykokocoj.supabase.co" in url:      # 운영 DB는 절대 건드리지 않는다
            if route.request.method == "DELETE":
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if url.startswith(ORIGIN):
            path = url[len(ORIGIN):].split("?")[0].split("#")[0]
            if path == "/king" or path.startswith("/king/"):
                path = path[len("/king"):] or "/"
            if path in ("", "/"):
                path = "/index.html"
            fp = os.path.join(ROOT, path.lstrip("/"))
            if os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return await route.fulfill(status=200, content_type=mime_for(fp), body=f.read())
            return await route.fulfill(status=404, body="not found")
        return await route.fulfill(status=200, content_type="application/javascript", body="")
    await ctx.route("**/*", handler)


async def boot(pg, user, logs=None, lang=None):
    await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", user)
    await pg.evaluate("(l)=>localStorage.setItem('king_logs',JSON.stringify(l||[]))", logs)
    if lang:
        await pg.evaluate("(c)=>localStorage.setItem('king_lang',c)", lang)
    await pg.reload()
    await pg.wait_for_timeout(1700)
    try:
        if await pg.is_visible(".role-pick-worker"):
            await pg.click(".role-pick-worker")
            await pg.wait_for_timeout(1100)
    except Exception:
        pass


async def state(pg):
    return await pg.evaluate("""()=>({
      label: document.getElementById('brinbeatBtnLabel').textContent,
      sub: document.getElementById('brinbeatLeft').textContent,
      done: document.getElementById('brinbeatBtn').classList.contains('done'),
      ov: !document.getElementById('gameOverlay').hidden,
      earned: document.getElementById('wLvEarned').textContent,
      lv: document.getElementById('wCharLv').textContent,
      tier: document.getElementById('wLvTier').textContent,
      mile: Number((JSON.parse(localStorage.getItem('king_user')||'{}').mileage)||0),
      plays: Number((JSON.parse(localStorage.getItem('king_user')||'{}').brinbeatPlays)||0) })""")


async def play(pg, score):
    await pg.click("#brinbeatBtn")
    await pg.wait_for_timeout(2500)
    fr = [f for f in pg.frames if "coasterbeat" in f.url][0]
    await fr.click("#introBtn", force=True)
    await pg.wait_for_timeout(800)
    await fr.click("#startBtn", force=True)
    for _ in range(90):
        if await fr.evaluate("()=>window.BrinbeatTest.state()") == "playing":
            break
        await pg.wait_for_timeout(250)
    ok = await fr.evaluate("(s)=>window.BrinbeatTest.finish(s)", score)
    await pg.wait_for_timeout(1000)
    return fr, ok


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        # ── 1) 홈 버튼 → 게임 → 두 판 → 잠김
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2)
        await install(ctx)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(ORIGIN + "/king/?t=t1")
        await boot(pg, USER)
        a = await state(pg)
        check("홈 버튼 문구·남은 판", a["label"] == "게임에서 캐릭 키우기" and a["sub"] == "오늘 2판 중 2판 남음", a)
        geo = await pg.evaluate("""()=>{const b=document.getElementById('brinbeatBtn').getBoundingClientRect();
          const av=document.getElementById('wCharImg').getBoundingClientRect();
          return {btnTop:Math.round(b.top), avBottom:Math.round(av.bottom), h:Math.round(b.height)};}""")
        check("버튼이 아바타 바로 아래", geo["btnTop"] >= geo["avBottom"] and geo["h"] > 30, geo)
        await pg.screenshot(path=f"{OUT}/t1-home.png")

        fr, ok = await play(pg, 150000)
        b = await state(pg)
        check("1판 150,000점 → 마일리지 50,000", ok and b["mile"] == 50000 and b["plays"] == 1, b)
        check("결과 화면에 마일리지 표시", (await fr.evaluate("()=>document.getElementById('hostRewardMain').textContent")) == "마일리지 +50,000")
        check("남은 판 1", b["sub"] == "오늘 2판 중 1판 남음", b["sub"])
        await pg.screenshot(path=f"{OUT}/t1-result.png")

        await fr.click("#retryBtn", force=True)
        for _ in range(90):
            if await fr.evaluate("()=>window.BrinbeatTest.state()") == "playing":
                break
            await pg.wait_for_timeout(250)
        ok2 = await fr.evaluate("()=>window.BrinbeatTest.finish(90000)")
        await pg.wait_for_timeout(1000)
        c = await state(pg)
        check("2판 90,000점 → 누적 80,000", ok2 and c["mile"] == 80000, c)
        check("두 판 뒤 버튼 잠김", c["done"] and c["label"] == "오늘은 다 마쳤습니다")   # v1.9.22 — 문구 통일
        game = await fr.evaluate("""()=>({retry:document.getElementById('retryBtn').disabled,
            retryText:document.getElementById('retryBtn').textContent,
            start:document.getElementById('startBtn').disabled})""")
        check("게임 안 다시 연주도 잠김", game["retry"] and game["start"], game)
        await pg.screenshot(path=f"{OUT}/t2-locked.png")
        await pg.click("#gameCloseBtn")
        await pg.wait_for_timeout(800)
        d = await state(pg)
        check("닫으면 오버레이 사라지고 홈 유지", (not d["ov"]) and d["done"], d)

        # ── 2) 날짜가 바뀌면 초기화
        u = await pg.evaluate("()=>JSON.parse(localStorage.getItem('king_user'))")
        u["brinbeatDay"] = "2026-01-01"
        await pg.evaluate("(a)=>localStorage.setItem('king_user',JSON.stringify(a))", u)
        await pg.reload(); await pg.wait_for_timeout(1600)
        if await pg.is_visible(".role-pick-worker"):
            await pg.click(".role-pick-worker"); await pg.wait_for_timeout(1000)
        e = await state(pg)
        check("날짜가 바뀌면 2판으로 초기화", (not e["done"]) and e["sub"] == "오늘 2판 중 2판 남음", e)

        # ── 3) 마일리지가 레벨·등급을 올린다
        seed = dict(USER); seed["mileage"] = 1980000
        await boot(pg, seed)
        f = await state(pg)
        await play(pg, 150000)
        g = await state(pg)
        check("마일리지 1,980,000 → 한 판 뒤 Lv.11 · 수습 전사",
              f["lv"] == "Lv.10" and g["lv"] == "Lv.11" and g["tier"] == "수습 전사", {"before": f["lv"], "after": g["lv"], "tier": g["tier"]})

        # ── 4) 다국어
        for lang, want in [("en", "Grow your character in the game"), ("vi", "Luyện nhân vật trong game"), ("ko", "게임에서 캐릭 키우기")]:
            await pg.evaluate("(c)=>setLang(c)", lang)
            await pg.wait_for_timeout(500)
            got = await pg.evaluate("()=>document.getElementById('brinbeatBtnLabel').textContent")
            check("다국어 " + lang, got == want, got)

        # ── 5) 마스터: MAX 고정 유지 · 사업자 화면에는 게임 버튼 없음
        ctx2 = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2)
        await install(ctx2)
        pg2 = await ctx2.new_page()
        await pg2.goto(ORIGIN + "/king/?t=t2")
        await boot(pg2, MASTER)
        m = await state(pg2)
        check("마스터는 Lv.100 · 출근신 고정", m["lv"] == "Lv.100" and m["tier"] == "출근신", {"lv": m["lv"], "tier": m["tier"]})
        await pg2.evaluate("()=>openRole('admin')")
        await pg2.wait_for_timeout(1600)
        adm = await pg2.evaluate("""()=>({admin:(document.getElementById('screenAdmin')||{}).style.display,
            workerHidden: (()=>{const w=document.getElementById('wtabHome');return w?w.getClientRects().length===0:null;})(),
            btn:(()=>{const b=document.getElementById('brinbeatBtn');return b?b.getClientRects().length>0:null;})()})""")
        check("사업자 화면에는 게임 버튼이 보이지 않는다", adm["admin"] == "block" and adm["btn"] is False, adm)

        # ── 6) 짧은 화면
        for w, h in [(320, 568), (360, 600)]:
            ctx3 = await br.new_context(viewport={"width": w, "height": h}, locale="ko-KR", device_scale_factor=2)
            await install(ctx3)
            pg3 = await ctx3.new_page()
            await pg3.goto(ORIGIN + "/king/?t=t3%d" % w)
            await boot(pg3, USER)
            geo2 = await pg3.evaluate("()=>{const b=document.getElementById('brinbeatBtn').getBoundingClientRect();const a=document.querySelector('#wtabHome .wt-avatar').getBoundingClientRect();return {top:Math.round(b.top),h:Math.round(b.height),w:Math.round(b.width),avW:Math.round(a.width),vh:innerHeight};}")
            # v1.9.22 — 대표님 지시로 버튼 폭을 아바타 카드와 같은 136px로 맞췄다(예전 기준 'w > 200'은 폐기)
            check("짧은 화면 %dx%d 버튼이 아바타 폭으로 그려진다" % (w, h), geo2["h"] > 30 and geo2["w"] == geo2["avW"], geo2)
            await ctx3.close()

        check("자바스크립트 오류 없음", len(errs) == 0, errs[:3])
        await br.close()

    print("\n%d 통과 · %d 실패" % (len(PASS), len(FAIL)))
    if FAIL:
        print("실패:", FAIL)
        sys.exit(1)

asyncio.run(main())

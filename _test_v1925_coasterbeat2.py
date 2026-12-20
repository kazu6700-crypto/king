"""v1.9.25 — 코스터비트2 COASTERBEAT 미니게임 검증

출근온 홈 [게임에서 캐릭 키우기] → 앱 안 iframe 코스터비트 → 하루 2판 · 점수 1/3 마일리지.
로컬 저장소 파일을 Playwright 라우터로 그대로 물려서 검사한다(외부 네트워크·운영 DB 쓰기 0회).
한 판은 실제 플레이 상태까지 들어간 뒤 `BrinbeatTest.finish(점수)` 로 결과 화면까지 태운다.

    python3 _test_v1925_coasterbeat2.py
"""
import asyncio, mimetypes, os, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "http://local.test"
OUT = "/workspace/downloads/chulgeunon-v1925"

USER = {"name": "테스트근무자", "phone": "01055551234", "gender": "M", "role": "worker",
        "userKey": "01055551234", "job": "보세사", "birth6": "830918", "nationality": "KR"}

PASS, FAIL = [], []
MISSING = []          # 404 난 경로
SERVED = []           # 200 으로 실제 서빙된 경로
NETERR = []           # 리소스 로드 실패(미디어 중단 제외)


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
                    body = f.read()
                SERVED.append(path)
                return await route.fulfill(status=200, content_type=mime_for(fp), body=body)
            MISSING.append(path)
            return await route.fulfill(status=404, body="not found")
        return await route.fulfill(status=200, content_type="application/javascript", body="")
    await ctx.route("**/*", handler)


async def boot(pg, user, lang=None):
    await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", user)
    await pg.evaluate("()=>localStorage.setItem('king_logs',JSON.stringify([]))")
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
      src: (document.getElementById('gameFrame')||{}).getAttribute ? document.getElementById('gameFrame').getAttribute('src') : '',
      mile: Number((JSON.parse(localStorage.getItem('king_user')||'{}').mileage)||0),
      plays: Number((JSON.parse(localStorage.getItem('king_user')||'{}').brinbeatPlays)||0) })""")


async def frame_of(pg, timeout=8000):
    waited = 0
    while waited < timeout:
        for f in pg.frames:
            if "coasterbeat" in f.url:
                return f
        await pg.wait_for_timeout(200)
        waited += 200
    raise RuntimeError("coasterbeat frame not found")


async def open_game(pg):
    await pg.click("#brinbeatBtn")
    await pg.wait_for_timeout(2500)
    return await frame_of(pg)


async def to_playing(pg, fr):
    st = await fr.evaluate("()=>window.BrinbeatTest.state()")
    if st == "over":
        await fr.click("#changeBtn", force=True)
        await pg.wait_for_timeout(700)
        st = await fr.evaluate("()=>window.BrinbeatTest.state()")
    if st == "intro":
        await fr.click("#introBtn", force=True)
        await pg.wait_for_timeout(900)
    if not await fr.evaluate("()=>document.getElementById('selectScreen').hidden"):
        await fr.click("#startBtn", force=True)
    for _ in range(120):
        if await fr.evaluate("()=>window.BrinbeatTest.state()") == "playing":
            return True
        await pg.wait_for_timeout(250)
    return False


async def play(pg, score):
    fr = await open_game(pg)
    okp = await to_playing(pg, fr)
    ok = await fr.evaluate("(s)=>window.BrinbeatTest.finish(s)", score)
    await pg.wait_for_timeout(1200)
    return fr, (okp and ok)


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                       "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2)
        await install(ctx)
        pg = await ctx.new_page()
        errs, cons = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
        def _fail(r):
            why = str(r.failure or "")
            # 비디오/오디오 엘리먼트는 loop·src 교체 때 스스로 요청을 끊는다 (ERR_ABORTED 는 정상)
            if "ERR_ABORTED" in why and r.url.split("?")[0].endswith((".mp4", ".mp3", ".m4a")):
                return
            NETERR.append(r.url.split("?")[0] + " :: " + why)
        pg.on("requestfailed", _fail)
        await pg.goto(ORIGIN + "/king/?t=c1")
        await boot(pg, USER)
        a = await state(pg)
        check("홈 게임 버튼·남은 판", a["label"] == "게임에서 캐릭 키우기" and a["sub"] == "오늘 2판 중 2판 남음", a)

        # ── 게임 로드
        fr = await open_game(pg)
        b = await state(pg)
        check("오버레이가 코스터비트를 연다", b["ov"] and "coasterbeat/index.html" in (b["src"] or ""), b["src"])
        check("오버레이 제목·aria-label 이 코스터비트",
              await pg.evaluate("()=>[document.getElementById('gameOverlay').getAttribute('aria-label'), document.getElementById('gameFrame').getAttribute('title')]") ==
              ["코스터비트 COASTERBEAT", "코스터비트 COASTERBEAT"])
        loaded = await fr.evaluate("""()=>({
            title: document.title,
            logo: (document.querySelector('.logo-title')||{}).textContent,
            ko: (document.querySelector('.logo-ko')||{}).textContent,
            intro: !document.getElementById('introScreen').hidden,
            three: typeof window.THREE,
            imgs: Array.from(document.images).map(i=>({src:i.getAttribute('src'), w:i.naturalWidth})),
            bgVideo: (()=>{const v=document.getElementById('bgVideo');return {src:v.getAttribute('src'), rs:v.readyState};})(),
            styleSheets: document.styleSheets.length })""")
        check("코스터비트 인트로 화면", loaded["intro"] and "COASTERBEAT" in (loaded["logo"] or "") and loaded["ko"] == "코스터비트", loaded["logo"])
        check("three.js 외부 파일 로드", loaded["three"] == "object", loaded["three"])
        check("이미지 3장 실제 로드(브라우니·포스터)",
              len(loaded["imgs"]) >= 3 and all(i["w"] > 0 for i in loaded["imgs"]),
              loaded["imgs"])
        check("배경 영상 src 가 assets 경로(캐시버스터 ?v=1.9.25)", (loaded["bgVideo"]["src"] or "").startswith("assets/") and "?v=1.9.25" in (loaded["bgVideo"]["src"] or ""), loaded["bgVideo"])

        # ── 인트로 → 곡 선택
        await fr.click("#introBtn", force=True)
        await pg.wait_for_timeout(1200)
        sel = await fr.evaluate("""()=>({
            select: !document.getElementById('selectScreen').hidden,
            title: document.getElementById('selTitle').textContent,
            meta: document.getElementById('selMeta').textContent,
            vinyls: document.querySelectorAll('#vinylStage .vinyl').length,
            startText: document.getElementById('startBtn').textContent })""")
        check("곡 선택 화면 진입", sel["select"] and sel["vinyls"] > 0, sel)
        check("곡 선택 버튼 문구", sel["startText"] == "롤러코스터 출발", sel["startText"])
        vid = {"w": 0, "rs": 0}
        for _ in range(40):
            vid = await fr.evaluate("()=>{const v=document.getElementById('bgVideo');return {w:v.videoWidth, rs:v.readyState, paused:v.paused};}")
            if vid["w"] > 0 and vid["rs"] >= 2:
                break
            await pg.wait_for_timeout(250)
        check("배경 댄스 영상이 실제로 디코드된다", vid["w"] > 0 and vid["rs"] >= 2, vid)
        await pg.screenshot(path=f"{OUT}/t1-select.png")

        # ── 시작 → 플레이 → 결과
        okp = await to_playing(pg, fr)
        check("플레이 상태 진입(MR·샘플 로드)", okp)
        hud = await fr.evaluate("()=>({race:document.getElementById('app').classList.contains('race'), hud:document.getElementById('hudScore').textContent})")
        check("레이스 화면 전환", hud["race"], hud)
        await pg.screenshot(path=f"{OUT}/t2-playing.png")

        ok = await fr.evaluate("()=>window.BrinbeatTest.finish(150000)")
        await pg.wait_for_timeout(1200)
        res = await fr.evaluate("""()=>({
            over: !document.getElementById('overScreen').hidden,
            score: document.getElementById('finalScore').textContent,
            grade: document.getElementById('gradeText').textContent,
            reward: document.getElementById('hostRewardMain').textContent,
            rewardSub: document.getElementById('hostRewardSub').textContent,
            rewardShown: !document.getElementById('hostReward').hidden })""")
        c = await state(pg)
        check("결과 화면 표시", ok and res["over"] and res["score"] == "150,000점", res)
        check("결과 수신 → 마일리지 50,000 · 1판 차감", c["mile"] == 50000 and c["plays"] == 1, c)
        check("결과 화면에 마일리지·남은 판 표시", res["rewardShown"] and res["reward"] == "마일리지 +50,000", res)
        check("남은 판 1", c["sub"] == "오늘 2판 중 1판 남음", c["sub"])
        # ── 결과 화면 배치: ← 곡 선택으로 버튼이 곡 이름(#overKicker)과 겹치지 않고 패널 안에 들어온다
        lay = await fr.evaluate("""()=>{
            const r = (id)=>{const e=document.getElementById(id); if(!e) return null; const b=e.getBoundingClientRect(); return {t:b.top,b:b.bottom,l:b.left,r:b.right,h:b.height,w:b.width,hidden:e.hidden,text:(e.textContent||'').trim()};};
            const pn=document.querySelector('#overScreen .panel').getBoundingClientRect();
            const vw=innerWidth, vh=innerHeight;
            return {kicker:r('overKicker'), change:r('changeBtn'), retry:r('retryBtn'), grid:document.querySelector('#overScreen .result-grid').getBoundingClientRect(), panel:{t:pn.top,b:pn.bottom,l:pn.left,r:pn.right},
                    scrollH:document.querySelector('#overScreen .panel').scrollHeight, clientH:document.querySelector('#overScreen .panel').clientHeight, vw, vh};
        }""")
        check("결과 화면 곡 이름 줄에 곡 제목이 들어간다", "엘리제" in (lay["kicker"]["text"] or "") or "·" in (lay["kicker"]["text"] or ""), lay["kicker"]["text"])
        check("← 곡 선택으로 버튼이 곡 이름 줄과 겹치지 않는다", lay["change"]["t"] >= lay["kicker"]["b"] - 0.5, {"kicker_b": lay["kicker"]["b"], "change_t": lay["change"]["t"]})
        check("← 곡 선택으로 버튼이 패널·화면 안에 들어온다(잘림 없음)",
              lay["change"]["b"] <= lay["panel"]["b"] + 0.5 and lay["change"]["b"] <= lay["vh"] + 0.5 and lay["change"]["l"] >= 0 and lay["change"]["r"] <= lay["vw"] + 0.5,
              {"change": lay["change"], "panel": lay["panel"], "vh": lay["vh"]})
        check("다시 타기 버튼이 곡 선택 버튼 위에 온전히 보인다", lay["retry"]["b"] <= lay["change"]["t"] + 0.5 and lay["retry"]["h"] > 20, {"retry": lay["retry"], "change_t": lay["change"]["t"]})
        await pg.screenshot(path=f"{OUT}/t3-result.png")

        # ── 뒤로가기 3단 (연주 → 곡 선택 → 인트로 → 닫기)
        await fr.click("#retryBtn", force=True)
        for _ in range(120):
            if await fr.evaluate("()=>window.BrinbeatTest.state()") == "playing":
                break
            await pg.wait_for_timeout(250)
        await pg.evaluate("()=>document.getElementById('gameFrame').contentWindow.postMessage({type:'brinbeat:back'},'*')")
        await pg.wait_for_timeout(600)
        s1 = await fr.evaluate("()=>window.BrinbeatTest.state()")
        await pg.evaluate("()=>document.getElementById('gameFrame').contentWindow.postMessage({type:'brinbeat:back'},'*')")
        await pg.wait_for_timeout(600)
        s2 = await fr.evaluate("()=>window.BrinbeatTest.state()")
        await pg.evaluate("()=>document.getElementById('gameFrame').contentWindow.postMessage({type:'brinbeat:back'},'*')")
        await pg.wait_for_timeout(900)
        d = await state(pg)
        check("뒤로가기: 연주 → 곡 선택 → 인트로 → 닫기", s1 == "select" and s2 == "intro" and not d["ov"], (s1, s2, d["ov"]))

        # ── 두 번째 판 → 두 판 다 쓰면 잠김
        fr, ok2 = await play(pg, 90000)
        c2 = await state(pg)
        check("2판 90,000점 → 누적 80,000", ok2 and c2["mile"] == 80000 and c2["plays"] == 2, c2)
        check("두 판 뒤 홈 버튼 잠김", c2["done"] and c2["label"] == "오늘은 다 마쳤습니다", (c2["done"], c2["label"]))
        game = await fr.evaluate("""()=>({retry:document.getElementById('retryBtn').disabled,
            retryText:document.getElementById('retryBtn').textContent,
            start:document.getElementById('startBtn').disabled,
            startText:document.getElementById('startBtn').textContent,
            reward:document.getElementById('hostRewardSub').textContent})""")
        check("게임 안 시작·다시 타기도 잠김", game["retry"] and game["start"] and game["retryText"] == "오늘은 다 마쳤습니다", game)
        check("보상 아래 남은 판 문구", game["reward"] == "오늘은 다 마쳤습니다", game["reward"])
        await pg.screenshot(path=f"{OUT}/t4-locked.png")
        await pg.click("#gameCloseBtn")
        await pg.wait_for_timeout(800)
        e = await state(pg)
        check("닫으면 오버레이 사라지고 홈 유지", (not e["ov"]) and e["done"], e)

        # ── 날짜가 바뀌면 초기화
        u = await pg.evaluate("()=>JSON.parse(localStorage.getItem('king_user'))")
        u["brinbeatDay"] = "2026-01-01"
        await pg.evaluate("(a)=>localStorage.setItem('king_user',JSON.stringify(a))", u)
        await pg.reload(); await pg.wait_for_timeout(1600)
        if await pg.is_visible(".role-pick-worker"):
            await pg.click(".role-pick-worker"); await pg.wait_for_timeout(1000)
        f2 = await state(pg)
        check("날짜가 바뀌면 2판으로 초기화", (not f2["done"]) and f2["sub"] == "오늘 2판 중 2판 남음", f2)

        # ── 게임만 단독으로 열어도(iframe 밖) 그대로 동작
        ctx2 = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2)
        await install(ctx2)
        pg2 = await ctx2.new_page()
        e2 = []
        pg2.on("pageerror", lambda x: e2.append(str(x)))
        await pg2.goto(ORIGIN + "/king/coasterbeat/index.html")
        await pg2.wait_for_timeout(2200)
        solo = await pg2.evaluate("()=>({hosted:window.BrinbeatTest.hosted(), intro:!document.getElementById('introScreen').hidden, three:typeof window.THREE})")
        check("단독 실행: 호스트 아님 · 인트로 정상", solo["hosted"] is False and solo["intro"] and solo["three"] == "object", solo)
        check("단독 실행 JS 오류 없음", len(e2) == 0, e2[:2])
        await pg2.screenshot(path=f"{OUT}/t5-solo.png")
        await ctx2.close()

        served = set(SERVED)
        need_mr = [p for p in served if p.startswith("/coasterbeat/assets/mr-")]
        need_lead = [p for p in served if "/coasterbeat/assets/lead-" in p]
        need_drum = [p for p in served if any(k in p for k in ("/kick-", "/clap", "/snare", "/stick"))]
        check("MR·악기 샘플이 서버에서 실제로 내려받아졌다",
              len(need_mr) >= 1 and len(need_lead) >= 5 and len(need_drum) >= 2,
              {"mr": len(need_mr), "lead": len(need_lead), "drum": len(need_drum)})
        check("404 없음", len(MISSING) == 0, MISSING[:6])
        check("리소스 로드 실패 없음", len(NETERR) == 0, NETERR[:6])
        check("콘솔 오류 없음", len(cons) == 0, cons[:3])
        check("자바스크립트 오류 없음", len(errs) == 0, errs[:3])
        await br.close()

    print("\n%d 통과 · %d 실패" % (len(PASS), len(FAIL)))
    if FAIL:
        print("실패:", FAIL)
        sys.exit(1)

asyncio.run(main())

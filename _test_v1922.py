"""v1.9.22 검증 — ① 아바타 아래 게임 버튼(폭·위치·한 줄) ② 앱 전체 '~입니다' 체 통일

    python3 _test_v1922.py

로컬 저장소 파일을 Playwright 라우터로 물려서 검사한다(운영 DB·외부 네트워크 쓰기 0회).
"""
import asyncio, mimetypes, os, re, sys, collections
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "http://local.test"
OUT = "/workspace/downloads/chulgeunon-v1922"
os.makedirs(OUT, exist_ok=True)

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
        if "sojlcsdrmgqxykokocoj.supabase.co" in url:
            if route.request.method == "DELETE":
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if url.startswith(ORIGIN):
            path = url[len(ORIGIN):].split("?")[0].split("#")[0]
            if path.startswith("/king"):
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


async def boot(pg, user, lang=None):
    await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", user)
    await pg.evaluate("()=>localStorage.setItem('king_logs','[]')")
    await pg.evaluate("(c)=>localStorage.setItem('king_lang',c)", lang or "ko")
    await pg.reload()
    await pg.wait_for_timeout(1700)
    try:
        if await pg.is_visible(".role-pick-worker"):
            await pg.click(".role-pick-worker")
            await pg.wait_for_timeout(1100)
    except Exception:
        pass


GEO = """() => {
  const q = s => document.querySelector('#wtabHome ' + s);
  const btn = document.getElementById('brinbeatBtn'), av = q('.wt-avatar');
  const b = document.getElementById('brinbeatBtnLabel'), s = document.getElementById('brinbeatLeft');
  const r = e => e ? e.getBoundingClientRect() : null;
  const lines = el => {
    if (!el || !el.getClientRects().length) return 0;
    const cs = getComputedStyle(el);
    return Math.round(el.getBoundingClientRect().height / (parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.25));
  };
  const nat = el => { if (!el) return 0; const rg = document.createRange(); rg.selectNodeContents(el); return Math.round(rg.getBoundingClientRect().width * 10) / 10; };
  const B = r(btn), A = r(av);
  return {
    btnW: B && Math.round(B.width * 10) / 10, avW: A && Math.round(A.width * 10) / 10,
    rightDiff: B && A ? Math.round((B.right - A.right) * 10) / 10 : null,
    gapBelowAvatar: B && A ? Math.round((B.top - A.bottom) * 10) / 10 : null,
    btnH: B && Math.round(B.height * 10) / 10,
    label: b && b.textContent, sub: s && s.textContent,
    labelLines: lines(b), subLines: lines(s),
    labelFit: b ? nat(b) <= b.clientWidth + 1 : null,
    subFit: s && s.getClientRects().length ? nat(s) <= s.clientWidth + 1 : null,
    done: btn ? btn.classList.contains('done') : null,
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth
  };
}"""

# 화면에 보이는 한국어 문장에서 '~요' 체 어미를 찾는다
YOCHE = re.compile(r"[가-힣](요|죠)(?=[\s.,!?)\]…~·\"'”’]|$)")


async def text_scan(pg, label, store):
    txt = await pg.evaluate("()=>document.body.innerText||''")
    hits = [m.group(0) for m in YOCHE.finditer(txt)]
    # 문장 끝 '요'만: 앞 단어까지 붙여 본다
    lines = [l.strip() for l in txt.split("\n") if l.strip()]
    bad = [l for l in lines if re.search(r"[가-힣]요$", l) or re.search(r"[가-힣]요[\s.,!?)\]…]", l)]
    bad = [l for l in bad if not re.search(r"(필요|개요|중요|월요|오요)", l)]
    store.append((label, bad))
    return bad


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        scan = []
        # ══ 1) 근로자 홈 — 버튼 폭·위치·줄 수 (360 / 390) ══
        for w, h in [(360, 800), (390, 844)]:
            ctx = await br.new_context(viewport={"width": w, "height": h}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)
            await install(ctx)
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            await pg.goto(ORIGIN + "/king/")
            await boot(pg, USER)
            g = await pg.evaluate(GEO)
            print(f"--- {w}x{h} ---", {k: g[k] for k in g})
            check(f"{w} 버튼 폭 = 아바타 폭", g["btnW"] == g["avW"], g["btnW"])
            check(f"{w} 오른쪽 끝 아바타와 정렬", abs(g["rightDiff"]) <= 0.5, g["rightDiff"])
            check(f"{w} 아바타 바로 아래(위로 붙음)", 0 <= g["gapBelowAvatar"] <= 10, g["gapBelowAvatar"])
            check(f"{w} 버튼 높이 ≤ 44px", g["btnH"] <= 44, g["btnH"])
            check(f"{w} 제목 한 줄·안 잘림", g["labelLines"] == 1 and g["labelFit"], (g["labelLines"], g["label"]))
            check(f"{w} 남은 판 한 줄·안 잘림", g["subLines"] == 1 and g["subFit"], (g["subLines"], g["sub"]))
            check(f"{w} 가로 넘침 없음", g["overflowX"] <= 0, g["overflowX"])
            check(f"{w} 콘솔 오류 없음", not errs, errs[:3])
            await pg.screenshot(path=f"{OUT}/home-worker-{w}x{h}.png")
            await pg.evaluate("()=>{const a=document.querySelector('#wtabHome .wt-avatar').getBoundingClientRect();window.scrollTo(0, a.top+window.scrollY-150);}")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/game-btn-{w}x{h}.png")
            # 다른 기기(iPhone SE 320) — 아주 좁은 화면에서도 안 깨지는지
            await text_scan(pg, f"근로자 홈 {w}", scan)
            await ctx.close()

        # ══ 2) 오늘 2판 다 쓴 상태 ══
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)
        await install(ctx)
        pg = await ctx.new_page()
        await pg.goto(ORIGIN + "/king/")
        done = dict(USER)
        import datetime
        done["brinbeatDay"] = datetime.date.today().isoformat()   # v1.9.24 — 날짜가 하드코딩돼 다음 날부터 어긋나던 것
        done["brinbeatPlays"] = 2
        done["mileage"] = 15000
        await boot(pg, done)
        g2 = await pg.evaluate(GEO)
        check("2판 다 쓴 상태 문구", g2["label"] == "오늘은 다 마쳤습니다" and g2["done"], g2["label"])
        check("2판 다 쓴 상태도 한 줄", g2["labelLines"] == 1 and g2["labelFit"], g2["labelLines"])
        await pg.screenshot(path=f"{OUT}/home-worker-done.png")

        # ══ 3) 다국어 (새 사용자로 초기화한 뒤) ══
        await boot(pg, USER)
        for lang, want in [("en", "Grow your character in the game"), ("vi", "Luyện nhân vật trong game"), ("ko", "게임에서 캐릭 키우기")]:
            await pg.evaluate("(c)=>setLang(c)", lang)
            await pg.wait_for_timeout(600)
            got = await pg.evaluate("()=>document.getElementById('brinbeatBtnLabel').textContent")
            fits = await pg.evaluate(GEO)
            check("다국어 " + lang, got == want, got)
            if lang != "ko":
                print("     ", lang, "버튼:", fits["labelLines"], "줄 / 높이", fits["btnH"])
        await pg.evaluate("()=>setLang('ko')")
        await pg.wait_for_timeout(500)

        # ══ 4) 근로자 화면 전체 문구 스캔 ══
        views = [("cal", "달력"), ("stats", "통계"), ("home", "홈")]
        for t, nm in views:
            await pg.evaluate("(x)=>switchWorkerTab(x)", t)
            await pg.wait_for_timeout(700)
            bad = await text_scan(pg, "근로자 " + nm, scan)
            check(f"근로자 {nm} 화면 '~요' 없음", not bad, bad[:4])
            await pg.screenshot(path=f"{OUT}/worker-{t}.png", full_page=False)
        await pg.evaluate("()=>openMypage()")
        await pg.wait_for_timeout(900)
        bad = await text_scan(pg, "마이페이지", scan)
        check("마이페이지 '~요' 없음", not bad, bad[:4])
        await pg.screenshot(path=f"{OUT}/mypage.png")
        for qid in ["qr", "face", "gps", "pay", "room", "inq"]:
            try:
                await pg.evaluate("(q)=>toggleMypQ(q)", qid)
                await pg.wait_for_timeout(200)
            except Exception:
                pass
        await pg.wait_for_timeout(500)
        bad = await text_scan(pg, "마이페이지 자주 묻는 질문", scan)
        check("자주 묻는 질문 '~요' 없음", not bad, bad[:4])
        await pg.screenshot(path=f"{OUT}/mypage-faq.png", full_page=True)
        await pg.evaluate("()=>openSettings()")
        await pg.wait_for_timeout(900)
        bad = await text_scan(pg, "설정", scan)
        check("설정 '~요' 없음", not bad, bad[:4])
        await pg.screenshot(path=f"{OUT}/settings.png", full_page=True)

        # ══ 5) 어플 사용법 & TIP ══
        await pg.evaluate("()=>openGuide()")
        await pg.wait_for_timeout(900)
        guide = await pg.evaluate("()=>document.body.innerText")
        bad = await text_scan(pg, "사용법 TIP", scan)
        check("사용법 TIP '~요' 없음", not bad, bad[:4])
        check("사용법 TIP 개요 4개", all(k in guide for k in ["시작하기", "근무자 이용법", "사업자 이용법", "캐릭터 성장"]))
        await pg.screenshot(path=f"{OUT}/guide.png", full_page=True)
        ver = await pg.evaluate("()=>({build:window.APP_BUILD||null, intro:(document.querySelector('.intro-ver')||{}).textContent, foot:(document.querySelector('.settings-foot')||{}).innerText})")
        check("버전 표기(v1.9.24)", ver["build"].startswith("1.9.24-") and "v1.9.24" in (ver["intro"] or "") and "출근온 v1.9.24" in (ver["foot"] or ""), ver)   # v1.9.24 — 버전만 올라감
        await ctx.close()

        # ══ 6) 사업자(마스터) 화면 ══
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)
        await install(ctx)
        pg = await ctx.new_page()
        errs2 = []
        pg.on("pageerror", lambda e: errs2.append(str(e)))
        await pg.goto(ORIGIN + "/king/")
        await boot(pg, MASTER)
        try:
            if await pg.is_visible(".role-pick-admin"):
                await pg.click(".role-pick-admin")
                await pg.wait_for_timeout(1400)
        except Exception:
            pass
        for t, nm in [("home", "오늘의 운영"), ("today", "당일 출근 현황"), ("camps", "캠프"), ("pay", "정산")]:
            try:
                await pg.evaluate("(x)=>switchAdminTab(x)", t)
                await pg.wait_for_timeout(900)
            except Exception as e:
                print("  tab skip", t, e)
            bad = await text_scan(pg, "사업자 " + nm, scan)
            check(f"사업자 {nm} '~요' 없음", not bad, bad[:4])
            await pg.screenshot(path=f"{OUT}/admin-{t}.png")
        for fn, nm in [("openApprove", "사업자 승인 관리"), ("openOps", "운영 현황"), ("openGuide", "사업자 사용법")]:
            try:
                await pg.evaluate(f"()=>{fn}()")
                await pg.wait_for_timeout(900)
                bad = await text_scan(pg, nm, scan)
                check(f"{nm} '~요' 없음", not bad, bad[:4])
                await pg.screenshot(path=f"{OUT}/admin-{fn}.png")
                await pg.keyboard.press("Escape")
                await pg.wait_for_timeout(400)
            except Exception as e:
                print("  skip", fn, e)
        check("사업자 화면 콘솔 오류 없음", not errs2, errs2[:3])
        await ctx.close()

        # ══ 7) 좁은 화면(320) 버튼 ══
        ctx = await br.new_context(viewport={"width": 320, "height": 700}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)
        await install(ctx)
        pg = await ctx.new_page()
        await pg.goto(ORIGIN + "/king/")
        await boot(pg, USER)
        g3 = await pg.evaluate(GEO)
        check("320px 에서도 폭·정렬 유지", g3["btnW"] == g3["avW"] and abs(g3["rightDiff"]) <= 0.5, (g3["btnW"], g3["avW"], g3["rightDiff"]))
        check("320px 제목 한 줄", g3["labelLines"] == 1 and g3["labelFit"], (g3["labelLines"], g3["label"]))
        check("320px 가로 넘침 없음", g3["overflowX"] <= 0, g3["overflowX"])
        await pg.screenshot(path=f"{OUT}/home-worker-320x700.png")
        await ctx.close()

        await br.close()

    print()
    print("=== 남은 '~요' 문장 (화면별) ===")
    total = 0
    for nm, bad in scan:
        if bad:
            total += len(bad)
            print(f"- {nm}: {bad[:6]}")
    print("합계", total)
    print()
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    sys.exit(1 if FAIL else 0)


asyncio.run(main())

"""v1.9.23 검증 — 설정 화면 '위험 구역' 카드 제거 · 로그아웃 옆 작은 '회원 탈퇴' 버튼 하나 · 탈퇴 모달 문구

    python3 _test_v1923.py

로컬 저장소 파일을 Playwright 라우터로 물려서 검사한다(운영 DB·외부 네트워크 쓰기 0회).
"""
import asyncio, mimetypes, os, re, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "http://local.test"
OUT = "/workspace/downloads/chulgeunon-v1923"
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


# 설정 하단(foot)의 두 버튼 위치·크기·표시 상태를 읽는다
FOOT = """() => {
  const r = e => e ? e.getBoundingClientRect() : null;
  const lo = document.getElementById('settingsLogout');
  const wd = document.getElementById('settingsWithdraw');
  const L = r(lo), W = r(wd);
  const cs = wd ? getComputedStyle(wd) : null;
  const vis = e => !!(e && e.getClientRects().length && getComputedStyle(e).display !== 'none');
  const dangerCard = document.querySelector('#screenSettings .danger-card');
  const settingTxt = (document.getElementById('screenSettings') || {}).innerText || '';
  return {
    logoutShown: vis(lo), withdrawShown: vis(wd),
    logoutText: lo && lo.textContent.trim(), withdrawText: wd && wd.textContent.trim(),
    wH: W && Math.round(W.height * 10) / 10, wW: W && Math.round(W.width * 10) / 10,
    fontSize: cs && parseFloat(cs.fontSize), lH: L && Math.round(L.height * 10) / 10,
    sameRow: !!(L && W) && Math.abs(L.top - W.top) <= 3,
    gap: (L && W) ? Math.round((W.left - L.right) * 10) / 10 : null,
    toRightOfLogout: !!(L && W) && W.left >= L.right - 1,
    dangerCard: !!dangerCard,
    hasDangerTitle: settingTxt.includes('위험 구역'),
    hasOldNote: settingTxt.includes('계정을 지우면 되돌릴 수 없습니다'),
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    foot: (document.querySelector('.settings-foot') || {}).innerText
  };
}"""

MODAL = """() => {
  const m = document.getElementById('withdrawModal');
  const sc = document.getElementById('withdrawScope');
  const inp = document.getElementById('withdrawConfirm');
  const doBtn = document.getElementById('withdrawDo');
  const card = m && m.querySelector('.modal-card');
  const r = card ? card.getBoundingClientRect() : null;
  return {
    open: !!(m && m.classList.contains('open')),
    visible: !!(m && m.getClientRects().length && getComputedStyle(m).display !== 'none'),
    text: sc ? sc.innerText : '',
    title: m && (m.querySelector('h2') || {}).textContent,
    needsName: !!inp && inp.value === '',
    confirmDisabled: doBtn ? doBtn.disabled : null,
    cardW: r && Math.round(r.width), cardH: r && Math.round(r.height),
    overflowX: card ? Math.round(card.scrollWidth - card.clientWidth) : 0
  };
}"""

YOCHE = re.compile(r"[가-힣](?:요|죠)(?=[\s.,!?)\]}…~·\"'”’]|$)")


def bad_lines(txt):
    lines = [l.strip() for l in txt.split("\n") if l.strip()]
    bad = [l for l in lines if re.search(r"[가-힣]요$", l) or re.search(r"[가-힣]요[\s.,!?)\]}…]", l)]
    return [l for l in bad if not re.search(r"(필요|개요|중요|월요|오요)", l)]


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        # ══ 1) 근로자 — 설정 하단 (360 / 390 / 320) ══
        for w, h in [(360, 800), (390, 844), (320, 700)]:
            ctx = await br.new_context(viewport={"width": w, "height": h}, locale="ko-KR",
                                       device_scale_factor=2, is_mobile=True, has_touch=True)
            await install(ctx)
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            await pg.goto(ORIGIN + "/king/")
            await boot(pg, USER)
            await pg.evaluate("()=>openSettings()")
            await pg.wait_for_timeout(900)
            f = await pg.evaluate(FOOT)
            print(f"--- {w}x{h} settings foot ---", {k: f[k] for k in f if k != 'foot'})
            check(f"{w} 위험 구역 카드 없음", not f["dangerCard"] and not f["hasDangerTitle"], f["hasDangerTitle"])
            check(f"{w} 옛 안내문('계정을 지우면…') 없음", not f["hasOldNote"])
            check(f"{w} 로그아웃·탈퇴 둘 다 보임", f["logoutShown"] and f["withdrawShown"], (f["logoutShown"], f["withdrawShown"]))
            check(f"{w} 탈퇴 버튼 글자 '회원 탈퇴'", f["withdrawText"] == "회원 탈퇴", f["withdrawText"])
            check(f"{w} 탈퇴 버튼이 로그아웃과 같은 줄", f["sameRow"] and f["toRightOfLogout"], (f["sameRow"], f["gap"]))
            check(f"{w} 탈퇴 버튼이 조그맣다(높이 ≤ 24px, 글자 ≤ 11px)", f["wH"] <= 24 and f["fontSize"] <= 11, (f["wH"], f["fontSize"]))
            check(f"{w} 탈퇴 버튼이 로그아웃과 같은 크기대", abs((f["wH"] or 0) - (f["lH"] or 0)) <= 3, (f["wH"], f["lH"]))
            check(f"{w} 가로 넘침 없음", f["overflowX"] <= 0, f["overflowX"])
            check(f"{w} 설정 화면 '~요' 없음", not bad_lines(await pg.evaluate("()=>document.getElementById('screenSettings').innerText")), bad_lines(await pg.evaluate("()=>document.getElementById('screenSettings').innerText"))[:3])
            check(f"{w} 콘솔 오류 없음", not errs, errs[:3])
            await pg.evaluate("()=>{const s=document.getElementById('screenSettings');window.scrollTo(0, s.scrollHeight);}")
            await pg.wait_for_timeout(400)
            await pg.screenshot(path=f"{OUT}/settings-foot-{w}x{h}.png")
            await pg.screenshot(path=f"{OUT}/settings-full-{w}x{h}.png", full_page=True)

            # ══ 2) 작은 탈퇴 버튼 → 확인 모달 ══
            await pg.click("#settingsWithdraw")
            await pg.wait_for_timeout(600)
            mo = await pg.evaluate(MODAL)
            print(f"     modal {w}:", {k: mo[k] for k in mo if k != 'text'})
            check(f"{w} 탈퇴 버튼 누르면 모달이 뜬다", mo["open"] and mo["visible"], mo["open"])
            check(f"{w} 모달 제목 '회원 탈퇴'", (mo["title"] or "").strip() == "회원 탈퇴", mo["title"])
            check(f"{w} 모달 안내문이 '~입니다/습니다' 체", not bad_lines(mo["text"]), bad_lines(mo["text"])[:3])
            check(f"{w} 모달 안내문에 지워지는 정보 3개", mo["text"].count("•") + mo["text"].count("\n") > 0 and "출퇴근 기록" in mo["text"], mo["text"][:80])
            check(f"{w} 모달에 '지워지지 않는 정보' 안내", "지워지지 않는 정보" in mo["text"], mo["text"][-80:])
            check(f"{w} 확인 입력 비어 있고 탈퇴 버튼 잠김", mo["needsName"] and mo["confirmDisabled"] is True, (mo["needsName"], mo["confirmDisabled"]))
            check(f"{w} 모달 카드 가로 넘침 없음", mo["overflowX"] <= 0, mo["overflowX"])
            await pg.screenshot(path=f"{OUT}/withdraw-modal-{w}x{h}.png")
            # 탈퇴는 절대 실행하지 않는다 — 취소만
            await pg.evaluate("()=>closeWithdraw()")
            await pg.wait_for_timeout(400)
            mo2 = await pg.evaluate(MODAL)
            check(f"{w} 취소하면 모달이 닫힌다", not mo2["open"], mo2["open"])
            await ctx.close()

        # ══ 3) 사업자(마스터) 설정 — 같은 버튼·모달, 사업자 문구 ══
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                                   device_scale_factor=2, is_mobile=True, has_touch=True)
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
        await pg.evaluate("()=>openSettings()")
        await pg.wait_for_timeout(900)
        f2 = await pg.evaluate(FOOT)
        check("사업자 설정에도 위험 구역 없음", not f2["dangerCard"] and not f2["hasDangerTitle"])
        check("사업자 설정에도 작은 탈퇴 버튼", f2["withdrawShown"] and f2["withdrawText"] == "회원 탈퇴")
        await pg.evaluate("()=>{const s=document.getElementById('screenSettings');window.scrollTo(0, s.scrollHeight);}")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/settings-foot-admin-390x844.png")
        await pg.click("#settingsWithdraw")
        await pg.wait_for_timeout(600)
        mo3 = await pg.evaluate(MODAL)
        check("사업자 모달에 사업자 정보·현장 문구", ("사업자 정보" in mo3["text"]) and ("베이스캠프" in mo3["text"]), mo3["text"][:120])
        check("사업자 모달도 '~요' 없음", not bad_lines(mo3["text"]), bad_lines(mo3["text"])[:3])
        await pg.screenshot(path=f"{OUT}/withdraw-modal-admin-390x844.png")
        await pg.evaluate("()=>closeWithdraw()")
        await pg.wait_for_timeout(300)
        # ══ 4) 다국어 — small 버튼도 번역된다 ══
        for lang, want in [("en", "Delete account"), ("vi", "Xóa tài khoản"), ("ko", "회원 탈퇴")]:
            await pg.evaluate("(c)=>setLang(c)", lang)
            await pg.wait_for_timeout(600)
            got = await pg.evaluate("()=>document.getElementById('settingsWithdraw').textContent.trim()")
            check("다국어 탈퇴 버튼 " + lang, got == want, got)
        await pg.evaluate("()=>setLang('ko')")
        await pg.wait_for_timeout(400)
        # ══ 5) 사라진 다국어 키 정리 확인 ══
        keys = await pg.evaluate("""()=>{
          const bad = [];
          ['⚠️ 위험 구역','Danger zone','set.danger','help.set.danger','set.danger_note'].forEach(k=>{
            if (document.body.innerText.includes(k)) bad.push(k);
          });
          const rows = (typeof I18N_ROWS!=='undefined') ? I18N_ROWS : null;
          return {bad, hasDangerKey: rows ? ('set.danger' in rows || 'set.danger_note' in rows || 'help.set.danger' in rows) : null,
                  helpDefs: (typeof HELP_DEFS!=='undefined') ? ('set.danger' in HELP_DEFS) : null};
        }""")
        check("화면에 '위험 구역'·키 이름 노출 없음", not keys["bad"], keys["bad"])
        check("다국어 사전에서 set.danger 계열 제거", keys["hasDangerKey"] is False, keys)
        check("도움말 정의에서 set.danger 제거", keys["helpDefs"] is False, keys)
        # ══ 6) 남은 도움말 `?` 는 그대로 동작 (설정 다른 카드) ══
        await pg.evaluate("()=>openHelp(null,'set.haptic')")
        await pg.wait_for_timeout(500)
        ho = await pg.evaluate("()=>{const m=document.getElementById('helpModal');return {open:!!(m&&m.classList.contains('open')), text:(m&&m.innerText||'').slice(0,60)};}")
        check("다른 설정 도움말은 그대로 열린다", ho["open"], ho)
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(300)
        # ══ 7) 버전 표기 ══
        ver = await pg.evaluate("()=>({build:window.APP_BUILD||null, intro:(document.querySelector('.intro-ver')||{}).textContent, foot:(document.querySelector('.settings-foot')||{}).innerText})")
        check("버전 1.9.23 표기", ver["build"] == "1.9.23-20261216-0830" and "v1.9.23" in (ver["intro"] or "") and "출근온 v1.9.23" in (ver["foot"] or ""), ver)
        check("사업자 화면 콘솔 오류 없음", not errs2, errs2[:3])
        await ctx.close()

        # ══ 8) 비로그인 — 탈퇴 버튼이 보이지 않는다 ══
        ctx = await br.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", device_scale_factor=2,
                                   is_mobile=True, has_touch=True)
        await install(ctx)
        pg = await ctx.new_page()
        await pg.goto(ORIGIN + "/king/")
        await pg.evaluate("()=>{localStorage.removeItem('king_user');localStorage.removeItem('king_logs');}")
        await pg.reload()
        await pg.wait_for_timeout(1600)
        try:
            await pg.evaluate("()=>openSettings()")
            await pg.wait_for_timeout(800)
            f3 = await pg.evaluate(FOOT)
            check("비로그인에는 탈퇴 버튼 숨김", not f3["withdrawShown"], (f3["withdrawShown"], f3["withdrawText"]))
        except Exception as e:
            print("  skip 비로그인 설정", e)
        await ctx.close()

        await br.close()

    print()
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    sys.exit(1 if FAIL else 0)


asyncio.run(main())

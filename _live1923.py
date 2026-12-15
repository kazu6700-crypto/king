"""v1.9.23 라이브 실측 — https://kazu6700-crypto.github.io/king/

    python3 _live1923.py

운영 Supabase는 가짜 응답으로 막아 쓰기 0회. 라이브가 v1.9.23인지, 설정 하단에 큰 '위험 구역' 카드가
없고 로그아웃 옆 작은 '회원 탈퇴' 버튼 하나가 있는지, 누르면 탈퇴 확인 모달이 뜨는지 확인한다.
탈퇴(doWithdraw)는 절대 실행하지 않는다 — 취소만 누른다.
"""
import asyncio, os, re, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
OUT = "/workspace/downloads/chulgeunon-v1923"
LIVE = "https://kazu6700-crypto.github.io/king/"
os.makedirs(OUT, exist_ok=True)

USER = {"name": "테스트근무자", "phone": "01055551234", "gender": "M", "role": "worker",
        "userKey": "01055551234", "job": "보세사", "birth6": "830918", "nationality": "KR"}
MASTER = {"name": "유용호", "phone": "01067001331", "gender": "M", "role": "admin",
          "userKey": "01067001331", "bizNo": "01067001331", "birth6": "830918", "nationality": "KR"}

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  OK   " if ok else "  FAIL ") + name + ((" · " + str(detail)) if detail else ""), flush=True)


FOOT = """() => {
  const r = e => e ? e.getBoundingClientRect() : null;
  const vis = e => !!(e && e.getClientRects().length && getComputedStyle(e).display !== 'none');
  const lo = document.getElementById('settingsLogout'), wd = document.getElementById('settingsWithdraw');
  const L = r(lo), W = r(wd), cs = wd ? getComputedStyle(wd) : null;
  const txt = (document.getElementById('screenSettings') || {}).innerText || '';
  return { build: window.APP_BUILD || null,
    logoutShown: vis(lo), withdrawShown: vis(wd),
    logoutText: lo && lo.textContent.trim(), withdrawText: wd && wd.textContent.trim(),
    wH: W && Math.round(W.height * 10) / 10, wW: W && Math.round(W.width * 10) / 10,
    fontSize: cs && parseFloat(cs.fontSize),
    sameRow: !!(L && W) && Math.abs(L.top - W.top) <= 3,
    gap: (L && W) ? Math.round((W.left - L.right) * 10) / 10 : null,
    dangerCard: !!document.querySelector('#screenSettings .danger-card'),
    hasDangerTitle: txt.includes('위험 구역'),
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    foot: (document.querySelector('.settings-foot') || {}).innerText };
}"""

MODAL = """() => {
  const m = document.getElementById('withdrawModal'), sc = document.getElementById('withdrawScope');
  const card = m && m.querySelector('.modal-card'), r = card ? card.getBoundingClientRect() : null;
  return { open: !!(m && m.classList.contains('open')), title: m && (m.querySelector('h2') || {}).textContent,
    text: sc ? sc.innerText : '', cardW: r && Math.round(r.width),
    overflowX: card ? Math.round(card.scrollWidth - card.clientWidth) : 0 };
}"""


def bad_lines(txt):
    lines = [l.strip() for l in txt.split("\n") if l.strip()]
    bad = [l for l in lines if re.search(r"[가-힣]요$", l) or re.search(r"[가-힣]요[\s.,!?)\]}…]", l)]
    return [l for l in bad if not re.search(r"(필요|개요|중요|월요|오요)", l)]


async def supabase_block(ctx):
    async def fake(route):
        if route.request.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=200, content_type="application/json", body="[]")
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)


async def open_settings(pg, user, tag):
    await pg.goto(LIVE + f"?t=live1923-{tag}")
    await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", user)
    await pg.reload()
    await pg.wait_for_timeout(2600)
    try:
        if await pg.is_visible(".role-pick-worker"):
            await pg.click(".role-pick-worker")
            await pg.wait_for_timeout(1400)
    except Exception:
        pass
    try:
        if await pg.is_visible(".role-pick-admin"):
            await pg.click(".role-pick-admin")
            await pg.wait_for_timeout(1600)
    except Exception:
        pass
    await pg.evaluate("()=>openSettings()")
    await pg.wait_for_timeout(1000)
    await pg.evaluate("()=>{const s=document.getElementById('screenSettings');window.scrollTo(0, s.scrollHeight);}")
    await pg.wait_for_timeout(400)


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        for w, h in [(360, 800), (390, 844)]:
            ctx = await br.new_context(viewport={"width": w, "height": h}, locale="ko-KR",
                                       device_scale_factor=2, is_mobile=True, has_touch=True)
            await supabase_block(ctx)
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await open_settings(pg, USER, f"w{w}")
            f = await pg.evaluate(FOOT)
            print(f"--- LIVE {w}x{h} ---", {k: f[k] for k in f if k != 'foot'})
            check(f"{w} 라이브 빌드 1.9.23", f["build"] == "1.9.23-20261216-0830", f["build"])
            check(f"{w} 라이브에 위험 구역 카드 없음", not f["dangerCard"] and not f["hasDangerTitle"], f["hasDangerTitle"])
            check(f"{w} 라이브 로그아웃·탈퇴 둘 다 보임", f["logoutShown"] and f["withdrawShown"])
            check(f"{w} 라이브 탈퇴 버튼이 로그아웃 옆·같은 줄", f["sameRow"] and f["gap"] is not None and f["gap"] >= 0, f["gap"])
            check(f"{w} 라이브 탈퇴 버튼이 조그맣다", f["wH"] <= 24 and f["fontSize"] <= 11, (f["wH"], f["fontSize"]))
            check(f"{w} 라이브 가로 넘침 없음", f["overflowX"] <= 0, f["overflowX"])
            await pg.screenshot(path=f"{OUT}/live-settings-foot-{w}x{h}.png")
            await pg.click("#settingsWithdraw")
            await pg.wait_for_timeout(700)
            mo = await pg.evaluate(MODAL)
            check(f"{w} 라이브 탈퇴 버튼 → 확인 모달", mo["open"] and (mo["title"] or "").strip() == "회원 탈퇴", mo["title"])
            check(f"{w} 라이브 모달 문구 '~입니다' 체", not bad_lines(mo["text"]), bad_lines(mo["text"])[:3])
            check(f"{w} 라이브 모달 '지워지지 않는 정보' 안내", "지워지지 않는 정보" in mo["text"])
            check(f"{w} 라이브 모달 가로 넘침 없음", mo["overflowX"] <= 0, mo["overflowX"])
            await pg.screenshot(path=f"{OUT}/live-withdraw-modal-{w}x{h}.png")
            # 취소만 — 탈퇴는 실행하지 않는다
            await pg.evaluate("()=>closeWithdraw()")
            await pg.wait_for_timeout(400)
            check(f"{w} 라이브 취소하면 닫힘", not (await pg.evaluate(MODAL))["open"])
            check(f"{w} 라이브 콘솔 오류 없음", not errs, errs[:3])
            await ctx.close()

        # 사업자(마스터) 라이브
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                                   device_scale_factor=2, is_mobile=True, has_touch=True)
        await supabase_block(ctx)
        pg = await ctx.new_page()
        await open_settings(pg, MASTER, "admin")
        f2 = await pg.evaluate(FOOT)
        check("라이브 사업자도 위험 구역 없음", not f2["dangerCard"] and not f2["hasDangerTitle"])
        check("라이브 사업자도 작은 탈퇴 버튼", f2["withdrawShown"] and f2["withdrawText"] == "회원 탈퇴")
        await pg.screenshot(path=f"{OUT}/live-settings-foot-admin-390x844.png")
        await pg.click("#settingsWithdraw")
        await pg.wait_for_timeout(700)
        mo2 = await pg.evaluate(MODAL)
        check("라이브 사업자 모달에 사업자 정보·현장 문구", ("사업자 정보" in mo2["text"]) and ("베이스캠프" in mo2["text"]))
        await pg.screenshot(path=f"{OUT}/live-withdraw-modal-admin-390x844.png")
        await pg.evaluate("()=>closeWithdraw()")
        await ctx.close()
        await br.close()

    print()
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    sys.exit(1 if FAIL else 0)


asyncio.run(main())

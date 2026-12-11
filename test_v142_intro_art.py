"""v1.4.3 — 출근온 첫 화면(인트로) 흰 배경 개편 검증.

- 배경: 남색 그라데이션 → 흰색(#ffffff). 카드 없이 로고 아트를 흰 바탕에 바로 얹음
- 아래: 남녀 캐릭터(청록 스웨터·공식 로고 마크)가 선명한 QR 폰을 들고 나란히 섬
- 흰 배경 대비: 뱃지·카카오/휴대폰 버튼·계속하기·하단 링크·버전 표기 가독성
- 기존 10개 언어·360px 한 화면, CHAR_TIERS(10단계 출근왕·15단계 출근신)·3탭 유지
사용: python3 test_v142_intro_art.py
"""
import asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")


def launch_kw():
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists(CHROME):
        kw["executable_path"] = CHROME
    return kw


ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8811
BASE = f"http://127.0.0.1:{PORT}/index.html"
OUT = "/workspace/downloads/chulgeun-ons-intro/test"
os.makedirs(OUT, exist_ok=True)

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
EXPECT_KO = {
    "badge": "일용직 출퇴근 · 정산 통합 관리",
    "kakao": "💬 카카오톡으로 시작하기",
    "phone": "휴대폰 번호로 직접 입력하기",
    "member_q": "이미 회원이신가요?",
    "login_link": "카카오 로그인",
    "continue": "출근온 계속하기",
}
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self):
        self.posts, self.deletes, self.gets = [], [], []

    async def handle(self, route):
        req = route.request
        if req.method == "GET":
            self.gets.append(req.url)
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if req.method == "DELETE":
            self.deletes.append(req.url)
            return await route.fulfill(status=204, body="")
        if req.method in ("POST", "PATCH"):
            self.posts.append({"m": req.method, "url": req.url, "body": req.post_data or ""})
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        return await route.fulfill(status=200, content_type="application/json", body="[]")


INTRO_JS = """() => {
  const txt = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.trim() : null; };
  const box = (sel) => { const e = document.querySelector(sel); if (!e) return null;
    const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    return {t: Math.round(r.top), b: Math.round(r.bottom), l: Math.round(r.left), r: Math.round(r.right),
            w: Math.round(r.width), h: Math.round(r.height), clip: e.scrollWidth - e.clientWidth,
            radius: cs.borderTopLeftRadius, bg: cs.backgroundColor}; };
  const img = (sel) => { const e = document.querySelector(sel);
    return e ? {ok: e.complete && e.naturalWidth > 0, src: e.currentSrc || e.src,
                nw: e.naturalWidth, nh: e.naturalHeight} : null; };
  const lumc = (c) => { const m = (c.match(/[0-9.]+/g) || []).slice(0, 3).map(Number)
      .map(v => v / 255).map(v => v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4));
    return 0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]; };
  const contrast = (a, b) => { const la = lumc(a), lb = lumc(b); const hi = Math.max(la, lb), lo = Math.min(la, lb);
    return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100; };
  const css = (sel) => { const e = document.querySelector(sel); if (!e) return null; const cs = getComputedStyle(e);
    return {color: cs.color, bg: cs.backgroundColor, border: cs.borderTopColor, shadow: cs.boxShadow}; };
  const screen = document.getElementById('screenIntro');
  const bgc = getComputedStyle(screen).backgroundColor;
  return {
    screenBgColor: bgc,
    badgeCss: css('.intro-badge'), ghostCss: css('.btn-intro-ghost'),
    footerCss: css('.intro-footer'), linkCss: css('.intro-footer a'), verCss: css('.intro-ver'),
    cBadge: contrast(css('.intro-badge').color, bgc),
    cGhost: contrast(css('.btn-intro-ghost').color, css('.btn-intro-ghost').bg),
    cFooter: contrast(css('.intro-footer').color, bgc),
    cLink: contrast(css('.intro-footer a').color, bgc),
    cVer: contrast(css('.intro-ver').color, bgc),
    visible: getComputedStyle(screen).display,
    ver: txt('.intro-ver'),
    badge: txt('.intro-badge'), badgeBox: box('.intro-badge'),
    art: box('.intro-logo-card'), artImg: img('.intro-logo-art'),
    pair: box('.intro-pair'), pairImg: img('.intro-pair'),
    primary: txt('.btn-intro-primary'),
    primaryBg: getComputedStyle(document.querySelector('.btn-intro-primary')).backgroundColor,
    primaryOnclick: (document.querySelector('.btn-intro-primary') || {}).getAttribute('onclick'),
    ghost: txt('.btn-intro-ghost'), ghostOnclick: (document.querySelector('.btn-intro-ghost') || {}).getAttribute('onclick'),
    footerQ: txt('.intro-footer > span'), footerA: txt('.intro-footer a'),
    cont: txt('#introContinueBtn'), contDisp: getComputedStyle(document.getElementById('introContinueBtn')).display,
    cta: box('.intro-cta'),
    screenH: screen.scrollHeight, clientH: screen.clientHeight,
    docW: document.documentElement.scrollWidth,
    order: [...screen.querySelectorAll('.intro-badge, .intro-logo-card, .intro-pair, .intro-cta')]
             .map(e => e.className.split(' ')[0]),
    screenBg: getComputedStyle(screen).backgroundImage
  };
}"""


async def boot(p, db, lang="ko", user=None, width=360, height=800, intro_seen=False):
    b = await p.chromium.launch(**launch_kw())
    ctx = await b.new_context(viewport={"width": width, "height": height}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = "localStorage.setItem('king_lang',%s);" % json.dumps(lang)
    if intro_seen:
        init += "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
    if user:
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(user, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1400)
    return b, pg, errs


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. 새 인트로 (ko · 360x800) ══
            print("[A] 새 인트로 — 로고 아트 + 폰 든 남녀 캐릭터")
            b, pg, errs = await boot(p, FakeDB())
            d = await pg.evaluate(INTRO_JS)
            print("   INTRO", json.dumps({k: d[k] for k in ("ver", "badge", "primary", "ghost", "contDisp", "order")},
                                         ensure_ascii=False))
            check("인트로 화면 표시", d["visible"] == "flex", d["visible"])
            check("버전 표기 v1.4.5", d["ver"] == "v1.4.5", d["ver"])
            check("뱃지 문구 유지", d["badge"] == EXPECT_KO["badge"], d["badge"])
            check("로고 아트 로드", d["artImg"]["ok"] and d["artImg"]["nw"] >= 384, d["artImg"])
            check("캐릭터 아트 로드(고해상 928px)", d["pairImg"]["ok"] and d["pairImg"]["nw"] >= 900, d["pairImg"])
            check("로고 아트는 카드 없이 흰 배경에", d["art"]["bg"] == "rgba(0, 0, 0, 0)" and d["art"]["radius"] == "0px",
                  (d["art"]["bg"], d["art"]["radius"]))
            check("배치 순서: 뱃지 → 로고 → 캐릭터 → 버튼", d["order"] == ["intro-badge", "intro-logo-card", "intro-pair", "intro-cta"],
                  d["order"])
            check("로고 ↔ 캐릭터 겹침 없음", d["art"]["b"] <= d["pair"]["t"] + 6, (d["art"]["b"], d["pair"]["t"]))
            check("캐릭터 ↔ 버튼 겹침 없음", d["pair"]["b"] <= d["cta"]["t"] + 1, (d["pair"]["b"], d["cta"]["t"]))
            check("로고·캐릭터 모두 화면 폭 안", d["art"]["r"] <= 360 and d["pair"]["r"] <= 360, (d["art"], d["pair"]))
            check("360x800 한 화면", d["screenH"] <= d["clientH"] + 2, (d["screenH"], d["clientH"]))
            check("360px 가로 넘침 없음", d["docW"] <= 362, d["docW"])
            check("배경 흰색(그라데이션 아님)", d["screenBgColor"] == "rgb(255, 255, 255)" and d["screenBg"] == "none",
                  (d["screenBgColor"], d["screenBg"]))
            check("뱃지 대비 ≥ 4.5", d["cBadge"] >= 4.5, d["cBadge"])
            check("휴대폰 버튼 대비 ≥ 4.5", d["cGhost"] >= 4.5, (d["cGhost"], d["ghostCss"]))
            check("하단 문구 대비 ≥ 4.5", d["cFooter"] >= 4.5, d["cFooter"])
            check("하단 링크 대비 ≥ 4.5", d["cLink"] >= 4.5, d["cLink"])
            check("버전 표기 대비 ≥ 4.5", d["cVer"] >= 4.5, d["cVer"])
            check("버튼 테두리 흰 배경에서 보임", d["ghostCss"]["border"] not in ("rgb(255, 255, 255)", "rgba(0, 0, 0, 0)"),
                  d["ghostCss"]["border"])
            check("메인 버튼 문구·색 유지", d["primary"] == EXPECT_KO["kakao"] and d["primaryBg"] == "rgb(254, 229, 0)",
                  (d["primary"], d["primaryBg"]))
            check("메인 버튼 → loginWithKakao", "loginWithKakao" in (d["primaryOnclick"] or ""), d["primaryOnclick"])
            check("보조 버튼 → finishIntro", "finishIntro" in (d["ghostOnclick"] or ""), d["ghostOnclick"])
            check("하단 문구 유지", d["footerQ"] == EXPECT_KO["member_q"] and d["footerA"] == EXPECT_KO["login_link"],
                  (d["footerQ"], d["footerA"]))
            check("비로그인 → 계속하기 숨김", d["contDisp"] == "none" and d["cont"] == EXPECT_KO["continue"],
                  (d["contDisp"], d["cont"]))
            check("콘솔 에러 0", len(errs) == 0, errs[:3])
            struct = await pg.evaluate("""() => ({t10: CHAR_TIERS[9].name, t15: CHAR_TIERS[14].name, n: CHAR_TIERS.length,
                 tabs: ['wtabHome','wtabCal','wtabStats'].map(id => !!document.getElementById(id))})""")
            check("15단계 · 10단계 '출근왕' · 15단계 '출근신' 유지",
                  struct["n"] == 15 and struct["t10"] == "출근왕" and struct["t15"] == "출근신", struct)
            check("근무자 3탭(홈·달력·통계) 유지", struct["tabs"] == [True, True, True], struct["tabs"])
            await pg.screenshot(path=f"{OUT}/01-intro-ko-360x800.png")

            for w, h, tag in [(360, 740, "360x740"), (320, 680, "320x680")]:
                await pg.set_viewport_size({"width": w, "height": h})
                await pg.wait_for_timeout(450)
                s = await pg.evaluate(INTRO_JS)
                print(f"   [{tag}]", json.dumps({"art": s["art"], "pair": s["pair"], "cta": s["cta"],
                                                 "screenH": s["screenH"], "clientH": s["clientH"]}, ensure_ascii=False))
                check(f"{tag} 한 화면", s["screenH"] <= s["clientH"] + 2, (s["screenH"], s["clientH"]))
                check(f"{tag} 가로 넘침 없음", s["docW"] <= w + 2, s["docW"])
                check(f"{tag} 뱃지 잘림 없음", s["badgeBox"]["clip"] <= 1, s["badgeBox"])
                check(f"{tag} 로고·캐릭터 겹침 없음", s["art"]["b"] <= s["pair"]["t"] + 6, (s["art"]["b"], s["pair"]["t"]))
                check(f"{tag} 버튼 폭 안", s["cta"]["r"] <= w + 1, s["cta"])
                await pg.screenshot(path=f"{OUT}/02-intro-ko-{tag}.png")
            await pg.set_viewport_size({"width": 360, "height": 800})
            await pg.wait_for_timeout(400)

            # 진입 동작
            await pg.click("text=휴대폰 번호로 직접 입력하기")
            await pg.wait_for_timeout(900)
            after = await pg.evaluate("""() => ({intro: getComputedStyle(document.getElementById('screenIntro')).display,
                                                 shell: getComputedStyle(document.getElementById('appShell')).display})""")
            check("인트로 → 앱 진입", after["intro"] == "none" and after["shell"] != "none", after)
            await b.close()

            # ══ B. 로그인 상태 — 계속하기 ══
            print("[B] 로그인 상태 계속하기")
            b, pg, errs2 = await boot(p, FakeDB(), user=MASTER)
            await pg.evaluate("() => goIntroScreen()")
            await pg.wait_for_timeout(700)
            c = await pg.evaluate(INTRO_JS)
            check("로그인 → 계속하기 표시", c["contDisp"] == "block" and c["cont"] == EXPECT_KO["continue"],
                  (c["contDisp"], c["cont"]))
            check("로그인 + 계속하기에도 한 화면", c["screenH"] <= c["clientH"] + 2, (c["screenH"], c["clientH"]))
            check("로그인 + 겹침 없음", c["pair"]["b"] <= c["cta"]["t"] + 1, (c["pair"]["b"], c["cta"]["t"]))
            check("콘솔 에러 0(로그인)", len(errs2) == 0, errs2[:3])
            await pg.screenshot(path=f"{OUT}/03-intro-loggedin.png")
            await pg.click("#introContinueBtn")
            await pg.wait_for_timeout(900)
            back = await pg.evaluate("""() => ({intro: getComputedStyle(document.getElementById('screenIntro')).display,
                                                home: document.getElementById('screenHome').style.display})""")
            check("계속하기 → 인트로 닫고 홈", back["intro"] == "none" and back["home"] == "block", back)
            await b.close()

            # ══ C. 10개 언어 ══
            print("[C] 10개 언어")
            b, pg, errs3 = await boot(p, FakeDB())
            rows = await pg.evaluate("() => I18N_ROWS")
            lang_state = {}
            for code in LANGS:
                await pg.evaluate("(c) => setLang(c)", code)
                await pg.wait_for_timeout(240)
                await pg.evaluate("() => goIntroScreen()")
                await pg.wait_for_timeout(240)
                s = await pg.evaluate(INTRO_JS)
                lang_state[code] = s
                i = LANGS.index(code)
                check(f"[{code}] 뱃지·버튼 문구가 번역값과 일치",
                      s["badge"] == rows["intro.badge"][i].strip() and s["primary"] == rows["intro.kakao"][i].strip()
                      and s["ghost"] == rows["intro.phone"][i].strip(), (s["badge"], s["primary"], s["ghost"]))
                check(f"[{code}] 한 화면 · 가로 넘침 없음",
                      s["screenH"] <= s["clientH"] + 2 and s["docW"] <= 362, (s["screenH"], s["clientH"], s["docW"]))
                check(f"[{code}] 뱃지 잘림 없음", s["badgeBox"]["clip"] <= 1, s["badgeBox"])
            await pg.evaluate("(c) => setLang(c)", "en")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => goIntroScreen()")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/04-intro-en-360x800.png")
            check("콘솔 에러 0(언어)", len(errs3) == 0, errs3[:3])
            await b.close()
    finally:
        srv.terminate()
    print("\n결과:", "모두 통과" if not fails else f"실패 {len(fails)}: {fails}")
    return 0 if not fails else 1


sys.exit(asyncio.run(main()))

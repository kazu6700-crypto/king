"""v1.3.14 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 차단해 운영 DB 를 건드리지 않는다.

- 배포본 버전 v1.3.14 · 인트로 2안 문구(뱃지·카피·서브·버튼)
- 360px 한 화면·넘침/겹침 없음 · 10개 언어 뱃지/카피 표시
- Lv.99 인증서 제목 `🏆 불멸의 출근왕`
"""
import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1314"
os.makedirs(OUT, exist_ok=True)
LIVE = "https://kazu6700-crypto.github.io/king/?cb=" + str(int(asyncio.get_event_loop().time() * 1000)) + "&v=1314"
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}

EXPECT = {
    "badge": "일용직 출퇴근 · 정산 통합 관리",
    "head": ["출근은 가볍게,", "정산은 정확하게"],
    "sub": "현장 출퇴근 확인부터 일당 계산·정산까지 한곳에서",
    "kakao": "💬 카카오톡으로 시작하기",
    "phone": "휴대폰 번호로 직접 입력하기",
    "cert": "🏆 불멸의 출근왕",
}

INFO = """() => {
  const txt = (s) => { const e = document.querySelector(s); return e ? e.textContent.trim() : null; };
  const screen = document.getElementById('screenIntro');
  return {
    ver: txt('.intro-ver'), badge: txt('.intro-badge'),
    head: [...document.querySelectorAll('.intro-headline > span')].map(s => s.textContent.trim()),
    logo: txt('.intro-logo-text'), sub: txt('.intro-sub'),
    kakao: txt('.btn-intro-primary'), phone: txt('.btn-intro-ghost'),
    footer: txt('.intro-footer'), cont: getComputedStyle(document.getElementById('introContinueBtn')).display,
    badgeRadius: getComputedStyle(document.querySelector('.intro-badge')).borderTopLeftRadius,
    screenH: screen.scrollHeight, clientH: screen.clientHeight,
    docW: document.documentElement.scrollWidth,
    hdr: Math.round(document.querySelector('.intro-header').getBoundingClientRect().bottom),
    art: Math.round(document.querySelector('.intro-art-wrap').getBoundingClientRect().top),
    artB: Math.round(document.querySelector('.intro-art-wrap').getBoundingClientRect().bottom),
    ctaT: Math.round(document.querySelector('.intro-cta').getBoundingClientRect().top)
  };
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        blocked = []

        async def block(route):
            blocked.append(route.request.url)
            await route.abort()

        ctx = await b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", block)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        await pg.add_init_script("localStorage.clear(); sessionStorage.clear(); localStorage.setItem('king_lang','ko');")
        await pg.goto(LIVE)
        await pg.wait_for_timeout(2500)

        info = await pg.evaluate(INFO)
        print("LIVE", json.dumps(info, ensure_ascii=False))
        assert info["ver"] == "v1.3.14", info
        assert info["badge"] == EXPECT["badge"], info
        assert info["head"] == EXPECT["head"], info
        assert info["sub"] == EXPECT["sub"], info
        assert info["kakao"] == EXPECT["kakao"] and info["phone"] == EXPECT["phone"], info
        assert info["logo"] == "출근왕" and "카카오 로그인" in (info["footer"] or ""), info
        assert info["cont"] == "none", info
        assert info["badgeRadius"] == "999px", info
        assert info["docW"] <= 362 and info["screenH"] <= info["clientH"] + 2, info
        assert info["hdr"] <= info["art"] and info["artB"] <= info["ctaT"], info
        await pg.screenshot(path=f"{OUT}/live-01-intro-ko-360x800.png")

        await pg.set_viewport_size({"width": 360, "height": 740})
        await pg.wait_for_timeout(400)
        small = await pg.evaluate(INFO)
        print("LIVE_740", json.dumps({k: small[k] for k in ("screenH", "clientH", "docW")}, ensure_ascii=False))
        assert small["screenH"] <= small["clientH"] + 2, small
        await pg.screenshot(path=f"{OUT}/live-02-intro-ko-360x740.png")
        await pg.set_viewport_size({"width": 360, "height": 800})

        # 10개 언어 뱃지·카피
        langs = {}
        for code in ["en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]:
            await pg.evaluate("(c) => setLang(c)", code)
            await pg.wait_for_timeout(300)
            s = await pg.evaluate(INFO)
            langs[code] = {"badge": s["badge"], "head": s["head"], "w": s["docW"], "h": s["screenH"] - s["clientH"]}
            assert s["docW"] <= 362, (code, s["docW"])
            assert s["badge"] and s["head"][0] and s["head"][1], (code, s)
            assert s["screenH"] - s["clientH"] <= 40, (code, s["screenH"], s["clientH"])
            if code == "en":
                await pg.screenshot(path=f"{OUT}/live-03-intro-en.png")
        print("LIVE_LANGS", json.dumps(langs, ensure_ascii=False))
        await pg.evaluate("() => setLang('ko')")
        await pg.wait_for_timeout(300)
        await b.close()

        # 로그인 상태 인증서 제목 (인트로 시드 없이 바로 앱)
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", block)
        pg = await ctx.new_page()
        errs2 = []
        pg.on("pageerror", lambda e: errs2.append(str(e)))
        await pg.add_init_script(
            "localStorage.setItem('king_lang','ko');"
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(MASTER, ensure_ascii=False)))
        await pg.goto(LIVE + "&c=1")
        await pg.wait_for_timeout(2200)
        cert = await pg.evaluate("""() => { openCert99();
          const h = document.querySelector('#certModal h2');
          return {title: h.textContent.trim(), open: document.getElementById('certModal').classList.contains('open'),
                  right: Math.round(h.getBoundingClientRect().right), overflow: document.documentElement.scrollWidth}; }""")
        print("LIVE_CERT", json.dumps(cert, ensure_ascii=False))
        assert cert["title"] == EXPECT["cert"], cert
        assert cert["open"] and cert["right"] <= 361 and cert["overflow"] <= 362, cert
        await pg.screenshot(path=f"{OUT}/live-04-cert.png")
        # 인트로도 한 번 더 (로그인 상태 계속하기)
        await pg.evaluate("() => goIntroScreen()")
        await pg.wait_for_timeout(600)
        c2 = await pg.evaluate(INFO)
        assert c2["cont"] == "block", c2
        assert c2["screenH"] <= c2["clientH"] + 2, c2
        await pg.screenshot(path=f"{OUT}/live-05-intro-loggedin.png")

        noise = ("Access is denied", "ERR_FAILED", "Failed to load resource", "net::ERR")
        errs = [e for e in errs + errs2 if not any(n in e for n in noise)]
        print("PAGEERRORS", errs)
        print("BLOCKED", len(blocked), "all_supabase", all("sojlcsdrmgqxykokocoj" in u for u in blocked))
        assert not errs, errs
        assert blocked and all("sojlcsdrmgqxykokocoj" in u for u in blocked), blocked
        await b.close()
        print("LIVE_OK")


asyncio.run(main())

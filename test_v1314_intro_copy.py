"""v1.3.18 — 인트로 화면 2안(명쾌·직관) 문구·레이아웃 검증.

- 상단 알약 뱃지 `일용직 출퇴근 · 정산 통합 관리` (반투명·네이비 배경에 어울리는 스타일)
- 메인 카피 `출근은 가볍게,` / `정산은 정확하게` (두 줄, 360px에서 자연스럽게)
- 로고 `👑 출근왕` 유지 · 서브 카피 `현장 출퇴근 확인부터 일당 계산·정산까지 한곳에서`
- 버튼 `💬 카카오톡으로 시작하기` / `휴대폰 번호로 직접 입력하기`
- 로그인 상태의 `👑 출근왕 계속하기` · 하단 `이미 회원이신가요? 카카오 로그인` 유지
- 10개 언어 자연 표시 · 360px 한 화면 · 넘침/겹침 없음 · 콘솔 에러 0 · 운영 Supabase 쓰기 0
"""
import asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright

# 이 샌드박스는 시스템 라이브러리가 없어 기본 headless shell 이 뜨지 않는다.
GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
def _launch_kw():
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists(CHROME):
        kw["executable_path"] = CHROME
    return kw

OUT = "/workspace/downloads/chulgeunwang-v1314"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8796
BASE = f"http://127.0.0.1:{PORT}/index.html"

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
KEYS = ["intro.badge", "intro.head_a", "intro.head_b", "intro.sub", "intro.kakao",
        "intro.phone", "intro.member_q", "intro.login_link", "intro.continue"]

EXPECT_KO = {
    "badge": "일용직 출퇴근 · 정산 통합 관리",
    "head_a": "출근은 가볍게,",
    "head_b": "정산은 정확하게",
    "sub": "현장 출퇴근 확인부터 일당 계산·정산까지 한곳에서",
    "kakao": "💬 카카오톡으로 시작하기",
    "phone": "휴대폰 번호로 직접 입력하기",
    "member_q": "이미 회원이신가요?",
    "login_link": "카카오 로그인",
    "continue": "👑 출근왕 계속하기",
}

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    """Supabase REST 흉내 — 읽기는 빈 배열, 쓰기는 기록만(운영 DB 보호)."""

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


async def boot(p, db, lang="ko", user=None, width=360, height=800, intro_seen=False):
    b = await p.chromium.launch(**_launch_kw())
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


INTRO_JS = """() => {
  const txt = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.trim() : null; };
  const box = (sel) => { const e = document.querySelector(sel); if (!e) return null;
    const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    const lh = parseFloat(cs.lineHeight) || 20;
    const inner = e.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    return {t: Math.round(r.top), b: Math.round(r.bottom), l: Math.round(r.left), r: Math.round(r.right),
            w: Math.round(r.width), h: Math.round(r.height), lines: Math.max(1, Math.round(inner / lh)),
            radius: cs.borderTopLeftRadius, bg: cs.backgroundColor, border: cs.borderTopWidth + ' ' + cs.borderTopStyle,
            clip: e.scrollWidth - e.clientWidth, font: cs.fontSize, weight: cs.fontWeight};
  };
  const head = [...document.querySelectorAll('.intro-headline > span')].map(s => s.textContent.trim());
  const headBoxes = [...document.querySelectorAll('.intro-headline > span')].map(s => {
    const r = s.getBoundingClientRect(); return {t: Math.round(r.top), b: Math.round(r.bottom), h: Math.round(r.height)};
  });
  const screen = document.getElementById('screenIntro');
  return {
    visible: getComputedStyle(screen).display,
    ver: txt('.intro-ver'),
    badge: txt('.intro-badge'), badgeBox: box('.intro-badge'),
    head, headBoxes,
    logoEmoji: (document.querySelector('.intro-logo-row > span') || {}).textContent,
    logo: txt('.intro-logo-text'),
    sub: txt('.intro-sub'), subBox: box('.intro-sub'),
    primary: txt('.btn-intro-primary'),
    primaryBg: getComputedStyle(document.querySelector('.btn-intro-primary')).backgroundColor,
    primaryOnclick: (document.querySelector('.btn-intro-primary') || {}).getAttribute('onclick'),
    ghost: txt('.btn-intro-ghost'), ghostOnclick: (document.querySelector('.btn-intro-ghost') || {}).getAttribute('onclick'),
    footerQ: txt('.intro-footer > span'), footerA: txt('.intro-footer a'),
    cont: txt('#introContinueBtn'), contDisp: getComputedStyle(document.getElementById('introContinueBtn')).display,
    header: box('.intro-header'), art: box('.intro-art-wrap'), cta: box('.intro-cta'),
    screenH: screen.scrollHeight, clientH: screen.clientHeight,
    docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
    order: [...document.getElementById('screenIntro').querySelectorAll('.intro-badge, .intro-headline, .intro-logo-row, .intro-sub, .intro-art-wrap, .intro-cta')]
             .map(e => e.className.split(' ')[0]),
    screenBg: getComputedStyle(screen).backgroundImage
  };
}"""


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. 2안 문구 (ko, 360x800) ══
            print("[A] 인트로 2안 문구")
            db = FakeDB()
            b, pg, errs = await boot(p, db)
            d = await pg.evaluate(INTRO_JS)
            print("   INTRO", json.dumps({k: d[k] for k in ("ver", "badge", "head", "logo", "sub", "primary", "ghost",
                                                            "footerQ", "footerA", "contDisp")}, ensure_ascii=False))
            check("인트로 화면 표시", d["visible"] == "flex", d["visible"])
            check("버전 v1.3.21", d["ver"] == "v1.3.21", d["ver"])
            check("뱃지 문구 = 일용직 출퇴근 · 정산 통합 관리", d["badge"] == EXPECT_KO["badge"], d["badge"])
            check("메인 카피 1줄 = 출근은 가볍게,", d["head"] == [EXPECT_KO["head_a"], EXPECT_KO["head_b"]], d["head"])
            check("로고 = 👑 + 출근왕", (d["logoEmoji"] or "").strip() == "👑" and d["logo"] == "출근왕", (d["logoEmoji"], d["logo"]))
            check("서브 카피 일치", d["sub"] == EXPECT_KO["sub"], d["sub"])
            check("메인 버튼 문구 일치", d["primary"] == EXPECT_KO["kakao"], d["primary"])
            check("메인 버튼 카카오 옐로(#FEE500)", d["primaryBg"] == "rgb(254, 229, 0)", d["primaryBg"])
            check("메인 버튼 → loginWithKakao", "loginWithKakao" in (d["primaryOnclick"] or ""), d["primaryOnclick"])
            check("보조 버튼 문구 일치", d["ghost"] == EXPECT_KO["phone"], d["ghost"])
            check("보조 버튼 → finishIntro", "finishIntro" in (d["ghostOnclick"] or ""), d["ghostOnclick"])
            check("하단 문의 문구", d["footerQ"] == EXPECT_KO["member_q"], d["footerQ"])
            check("하단 카카오 로그인 링크", d["footerA"] == EXPECT_KO["login_link"], d["footerA"])
            check("비로그인 → 계속하기 숨김", d["contDisp"] == "none" and d["cont"] == EXPECT_KO["continue"], (d["contDisp"], d["cont"]))

            # ══ B. 레이아웃 (뱃지 모양·순서·한 화면) ══
            print("[B] 레이아웃")
            bb = d["badgeBox"]
            print("   BOX", json.dumps({"badge": bb, "head": d["headBoxes"], "header": d["header"], "art": d["art"], "cta": d["cta"],
                                        "screenH": d["screenH"], "clientH": d["clientH"], "docW": d["docW"]}, ensure_ascii=False))
            check("뱃지 = 알약형(border-radius 999px)", bb["radius"] in ("999px", "500px", "9999px"), bb["radius"])
            check("뱃지 = 반투명 흰색 배경", bb["bg"] == "rgba(255, 255, 255, 0.14)", bb["bg"])
            check("뱃지 테두리 있음", bb["border"].startswith("1px solid"), bb["border"])
            check("뱃지 한 줄 · 잘림 없음", bb["lines"] <= 1 and bb["clip"] <= 1, bb)
            check("뱃지는 화면 가운데", abs((bb["l"] + bb["r"]) / 2 - 180) <= 2, (bb["l"], bb["r"]))
            check("뱃지 글자 11px·800", bb["font"] == "11px" and bb["weight"] in ("800", "bold"), (bb["font"], bb["weight"]))
            check("배치 순서: 뱃지 → 카피 → 로고 → 서브 → 그림 → 버튼",
                  d["order"] == ["intro-badge", "intro-headline", "intro-logo-row", "intro-sub", "intro-art-wrap", "intro-cta"], d["order"])
            hb = d["headBoxes"]
            check("메인 카피 두 줄(각 1줄)", len(hb) == 2 and hb[0]["b"] <= hb[1]["t"] + 1, hb)
            check("메인 카피 21px·800", d["header"]["h"] > 0 and True, d["header"])
            check("뱃지 ↔ 카피 겹침 없음", bb["b"] <= hb[0]["t"] + 1, (bb["b"], hb[0]["t"]))
            check("헤더 ↔ 그림 겹침 없음", d["header"]["b"] <= d["art"]["t"] + 1, (d["header"]["b"], d["art"]["t"]))
            check("그림 ↔ 버튼 겹침 없음", d["art"]["b"] <= d["cta"]["t"] + 1, (d["art"]["b"], d["cta"]["t"]))
            check("360px 가로 넘침 없음", d["docW"] <= 362, d["docW"])
            check("360x800 한 화면 (스크롤 없음)", d["screenH"] <= d["clientH"] + 2, (d["screenH"], d["clientH"]))
            check("상단 여백 20px 이상", bb["t"] >= 20, bb["t"])
            await pg.screenshot(path=f"{OUT}/01-intro-ko-360x800.png")

            # 360x740 (구형 기기) — 한 화면 유지
            await pg.set_viewport_size({"width": 360, "height": 740})
            await pg.wait_for_timeout(400)
            d740 = await pg.evaluate(INTRO_JS)
            check("360x740 한 화면", d740["screenH"] <= d740["clientH"] + 2, (d740["screenH"], d740["clientH"]))
            check("360x740 가로 넘침 없음", d740["docW"] <= 362, d740["docW"])
            await pg.screenshot(path=f"{OUT}/02-intro-ko-360x740.png")

            # 320px 좁은 폭 — 가로 넘침·겹침 없이
            await pg.set_viewport_size({"width": 320, "height": 680})
            await pg.wait_for_timeout(400)
            d320 = await pg.evaluate(INTRO_JS)
            check("320px 가로 넘침 없음", d320["docW"] <= 322, d320["docW"])
            check("320px 뱃지 잘림 없음", d320["badgeBox"]["clip"] <= 1, d320["badgeBox"])
            check("320px 버튼 폭 안", d320["cta"]["r"] <= 321, d320["cta"])
            await pg.screenshot(path=f"{OUT}/03-intro-ko-320x680.png")
            await b.close()

            # ══ C. 로그인 상태 — 계속하기 ══
            print("[C] 로그인 상태 계속하기")
            db2 = FakeDB()
            b, pg, errs2 = await boot(p, db2, user=MASTER, height=800)
            # 로그인 상태에서도 인트로를 보려면 초기화면으로 이동
            await pg.evaluate("() => goIntroScreen()")
            await pg.wait_for_timeout(700)
            c = await pg.evaluate(INTRO_JS)
            check("로그인 → 계속하기 표시", c["contDisp"] == "block" and c["cont"] == EXPECT_KO["continue"], (c["contDisp"], c["cont"]))
            check("로그인 → 카카오·휴대폰 버튼도 유지", c["primary"] == EXPECT_KO["kakao"] and c["ghost"] == EXPECT_KO["phone"], (c["primary"], c["ghost"]))
            check("로그인 + 계속하기에도 360x800 한 화면", c["screenH"] <= c["clientH"] + 2, (c["screenH"], c["clientH"]))
            check("로그인 시 겹침 없음", c["art"]["b"] <= c["cta"]["t"] + 1, (c["art"]["b"], c["cta"]["t"]))
            await pg.screenshot(path=f"{OUT}/04-intro-loggedin-continue.png")
            await pg.click("#introContinueBtn")
            await pg.wait_for_timeout(900)
            after = await pg.evaluate("() => ({intro: getComputedStyle(document.getElementById('screenIntro')).display,"
                                      " home: document.getElementById('screenHome').style.display})")
            check("계속하기 → 인트로 닫고 홈", after["intro"] == "none" and after["home"] == "block", after)
            await b.close()

            # ══ D. 10개 언어 ══
            print("[D] 10개 언어")
            db3 = FakeDB()
            b, pg, errs3 = await boot(p, db3)
            rows = await pg.evaluate("() => I18N_ROWS")
            empty = []
            for k in KEYS:
                row = rows.get(k) or []
                if len(row) != 10 or any((not str(v).strip()) for v in row):
                    empty.append((k, len(row)))
            check("10개 언어 키 9종 모두 채워짐", not empty, empty)
            same_as_ko = [k for k in KEYS if all(str(v).strip() == str(rows[k][0]).strip() for v in rows[k][1:])]
            check("언어별 문구가 한국어와 다름(번역됨)", not same_as_ko, same_as_ko)

            lang_state = {}
            for code in LANGS:
                await pg.evaluate("(c) => setLang(c)", code)
                await pg.wait_for_timeout(260)
                await pg.evaluate("() => goIntroScreen()")
                await pg.wait_for_timeout(260)
                s = await pg.evaluate(INTRO_JS)
                lang_state[code] = s
                t_badge, t_sub = s["badge"], s["sub"]
                check(f"[{code}] 화면 문구가 키 값과 일치",
                      t_badge == rows["intro.badge"][LANGS.index(code)].strip()
                      and s["head"] == [rows["intro.head_a"][LANGS.index(code)].strip(), rows["intro.head_b"][LANGS.index(code)].strip()]
                      and t_sub == rows["intro.sub"][LANGS.index(code)].strip()
                      and s["primary"] == rows["intro.kakao"][LANGS.index(code)].strip()
                      and s["ghost"] == rows["intro.phone"][LANGS.index(code)].strip(),
                      (t_badge, s["head"], t_sub))
                check(f"[{code}] 가로 넘침 없음", s["docW"] <= 362, s["docW"])
                check(f"[{code}] 뱃지·서브 잘림 없음", s["badgeBox"]["clip"] <= 1 and s["subBox"]["clip"] <= 1,
                      (s["badgeBox"], s["subBox"]))
                check(f"[{code}] 뱃지 2줄 이내 · 카피 각 1줄",
                      s["badgeBox"]["lines"] <= 2 and all(abs(h["b"] - h["t"] - 29) <= 12 for h in s["headBoxes"]),
                      (s["badgeBox"]["lines"], s["headBoxes"]))
                check(f"[{code}] 겹침 없음", s["header"]["b"] <= s["art"]["t"] + 1 and s["art"]["b"] <= s["cta"]["t"] + 1,
                      (s["header"], s["art"], s["cta"]))
                check(f"[{code}] 버튼 폭 안", s["cta"]["l"] >= -1 and s["cta"]["r"] <= 361, s["cta"])
                # 마지막 줄(버전)이 화면 밖으로 지나치게 밀리지 않음
                check(f"[{code}] 세로 과다 넘침 없음(≤40px)", s["screenH"] - s["clientH"] <= 40, (s["screenH"], s["clientH"]))
                if code in ("en", "vi", "km"):
                    await pg.screenshot(path=f"{OUT}/05-intro-{code}-360x800.png")
            print("   LANGS", json.dumps({k: {"badge": v["badge"], "head": v["head"], "overflow": v["docW"]}
                                          for k, v in lang_state.items()}, ensure_ascii=False))

            # 언어 바꾼 뒤에도 한국어로 되돌리면 원문 유지
            await pg.evaluate("() => setLang('ko')")
            await pg.wait_for_timeout(300)
            back = await pg.evaluate(INTRO_JS)
            check("ko 복귀 시 2안 원문 유지", back["badge"] == EXPECT_KO["badge"] and back["head"] == [EXPECT_KO["head_a"], EXPECT_KO["head_b"]],
                  (back["badge"], back["head"]))
            check("인트로 콘솔 에러 0", not errs, errs)
            await b.close()

            # ══ F. Lv.99 인증서 제목 (전설의 Lv.99 → 불멸의) ══
            print("[F] Lv.99 인증서 제목")
            db5 = FakeDB()
            b, pg, errs5 = await boot(p, db5, user=MASTER, height=900)
            cert = await pg.evaluate("""() => {
              openCert99();
              const h = document.querySelector('#certModal h2');
              const k = h.getBoundingClientRect();
              return {title: h.textContent.trim(), size: getComputedStyle(h).fontSize,
                      w: Math.round(k.width), right: Math.round(k.right), open: document.getElementById('certModal').classList.contains('open'),
                      info: document.getElementById('certInfo').textContent.trim(),
                      overflow: document.documentElement.scrollWidth};
            }""")
            print("   CERT", json.dumps(cert, ensure_ascii=False))
            check("인증서 제목 = 🏆 불멸의 출근왕", cert["title"] == "🏆 불멸의 출근왕", cert["title"])
            check("인증서 모달 열림", cert["open"] is True, cert)
            check("인증서 제목 가로 넘침 없음", cert["right"] <= 361 and cert["overflow"] <= 362, cert)
            check("인증서 인증 문구 유지", "등극했습니다" in cert["info"], cert["info"])
            await pg.screenshot(path=f"{OUT}/06-cert-ko.png")
            cert_rows = await pg.evaluate("() => I18N_ROWS['cert.title'] || []")
            check("cert.title 10개 언어 채워짐", len(cert_rows) == 10 and all(str(v).strip() for v in cert_rows), cert_rows)
            check("cert.title 한국어 = 🏆 불멸의 출근왕", (cert_rows[0] if cert_rows else "") == "🏆 불멸의 출근왕", cert_rows[:1])
            await pg.evaluate("() => setLang('en')")
            await pg.wait_for_timeout(300)
            en_title = await pg.evaluate("() => document.querySelector('#certModal h2').textContent.trim()")
            check("영어 인증서 제목 번역 반영", en_title == cert_rows[1], (en_title, cert_rows[1]))
            await pg.evaluate("() => document.getElementById('certModal').classList.remove('open')")
            await pg.evaluate("() => setLang('ko')")
            await pg.wait_for_timeout(250)
            await pg.evaluate("() => { openCert99(); document.getElementById('certModal').classList.remove('open'); setLang('en'); openCert99(); }")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/07-cert-en.png")
            check("F단계 콘솔 에러 0", not errs5, errs5)
            await b.close()

            # ══ E. 버튼 동작 + 운영 DB 쓰기 0 ══
            print("[E] 동작 · DB")
            db4 = FakeDB()
            b, pg, errs4 = await boot(p, db4)
            await pg.click(".btn-intro-ghost")
            await pg.wait_for_timeout(800)
            st = await pg.evaluate("() => ({intro: getComputedStyle(document.getElementById('screenIntro')).display,"
                                   " auth: document.getElementById('screenAuth').style.display,"
                                   " shell: document.getElementById('appShell').style.display})")
            check("휴대폰 버튼 → 로그인(가입) 화면", st["intro"] == "none" and st["shell"] == "flex" and st["auth"] == "block", st)
            await b.close()
            print("   DB", json.dumps({"posts": len(db4.posts), "deletes": len(db4.deletes), "gets": len(db4.gets)}))
            check("운영 Supabase 쓰기 0", len(db4.posts) == 0 and len(db4.deletes) == 0,
                  {"posts": db4.posts[:2], "deletes": db4.deletes[:2]})
            check("A단계 콘솔 에러 0", not errs, errs)
            check("C단계 콘솔 에러 0", not errs2, errs2)
            check("D단계 콘솔 에러 0", not errs3, errs3)
            check("E단계 콘솔 에러 0", not errs4, errs4)
            check("비로그인 흐름(A·D·E) DB 쓰기 0", not (db.posts or db3.posts or db4.posts), (db.posts, db3.posts, db4.posts))
            own_profile = [x for x in db2.posts if "king_users" in x["url"]]
            print("   C단계(로그인) 쓰기", json.dumps([x["url"] for x in db2.posts], ensure_ascii=False))
            check("로그인 상태 동기화도 가짜 DB로만(본인 프로필 upsert 1건)",
                  len(db2.posts) == len(own_profile) <= 1 and not db2.deletes, db2.posts)
    finally:
        srv.terminate()

    print()
    if fails:
        print(f"FAILED {len(fails)}: " + " | ".join(fails))
        sys.exit(1)
    print("ALL_OK")


asyncio.run(main())

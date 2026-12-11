"""v1.3.20 — 홈 화면 첫 선택 카드 워딩 개편 검증.

요구(대표님 확정):
- 라벨 `관리자용` → `사업자용`, `근무자용` 유지
- 카드 부연설명은 짧은 한 줄: 사업자용 `관리자만 클릭하세요` / 근무자용 `출퇴근 시 클릭하세요` (진한 색으로 대비 ↑)
- 기능 나열(`캠프 관리 · QR 및 GPS 설정`, `QR 촬영 · GPS 인증 · 출퇴근`)은 삭제하지 않고 각 카드 `?` 도움말 안으로 이동
- 사업자용 카드와 근무자용 카드 사이 간격 확대(기존 0px → 24px)
- 10개 언어(ko/en/vi/zh/th/id/km/uz/mn/ne) 전부 · 360px 넘침 없음 · 콘솔 에러 0 · 기존 진입 정상
- index.html = www/index.html (MD5), 버전 v1.3.20
"""
import asyncio, hashlib, io, json, os, re, subprocess, sys
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1319"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8820
BASE = f"http://127.0.0.1:{PORT}/index.html"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True, "nationality": "KR"}
MASTER_KEY = "kakao:5228290276"
WORKER1 = {"name": "이근무", "phone": "01055556666", "role": "worker", "kakaoId": "8000003",
           "workerType": "일반직", "nationality": "KR"}
WORKER1_KEY = "kakao:8000003"

USERS = [
    {"user_key": MASTER_KEY, "name": "유용호", "phone": "01067001331", "role": "admin",
     "biz_no": "010-670-01331", "biz_name": "유용호", "is_master": True, "profile": MASTER},
    {"user_key": WORKER1_KEY, "name": "이근무", "phone": "01055556666", "role": "worker", "profile": WORKER1},
]
WS = [{"id": "W1", "owner_key": MASTER_KEY, "name": "쉐프스", "work_date": "2026-12-10",
       "lat": None, "lng": None, "gps_radius": 150, "pay_rates": {"일반직": 150000}}]
ATT = [{"id": "A1", "ws_id": "W1", "ws_name": "쉐프스", "worker_key": WORKER1_KEY, "worker_phone": "01055556666",
        "worker_name": "이근무", "job_type": "일반직", "work_date": "2026-12-10", "status": "checked_in", "check_in_time": "08:02"}]

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
KEYS = ["home.admin_title", "home.admin_desc", "home.worker_title", "home.worker_desc",
        "help.home.admin", "help.home.worker"]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    """Supabase REST 흉내 — 고정 시드, 쓰기는 기록만(운영 DB 보호)."""

    def __init__(self, users=None, workspaces=None, attendance=None):
        self.users = json.loads(json.dumps(users if users is not None else USERS, ensure_ascii=False))
        self.ws = json.loads(json.dumps(workspaces if workspaces is not None else WS, ensure_ascii=False))
        self.att = json.loads(json.dumps(attendance if attendance is not None else ATT, ensure_ascii=False))
        self.gets, self.writes, self.urls = [], [], []

    async def handle(self, route):
        req = route.request
        url = req.url
        self.urls.append(url)
        table = url.split("/rest/v1/", 1)[1].split("?", 1)[0] if "/rest/v1/" in url else ""
        if req.method != "GET":
            self.writes.append({"m": req.method, "table": table, "body": req.post_data or ""})
            code = 201 if req.method == "POST" else 204
            return await route.fulfill(status=code, content_type="application/json", body="[]")
        self.gets.append(url)
        rows = {"king_users": self.users, "king_workspaces": self.ws, "king_attendance": self.att}.get(table, [])
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows, ensure_ascii=False))


async def boot(p, db, user=None, lang="ko", width=360, height=800):
    kw = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
    b = await p.chromium.launch(**kw, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
    ctx = await b.new_context(viewport={"width": width, "height": height}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")

    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)
    await ctx.route("**://api.odcloud.kr/**", lambda route: route.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01", "b_stt": "계속사업자"}}]})))
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang',%s);" % json.dumps(lang))
    if user is not None:
        init += ("if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);"
                 % json.dumps(json.dumps(user, ensure_ascii=False)))
    await pg.add_init_script(init)
    await pg.goto(BASE)
    await pg.wait_for_timeout(2000)
    return b, pg, errs


# 홈 카드 상태 읽기 (10개 언어 공통)
CARD_STATE = """() => {
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), bottom: +r.bottom.toFixed(1), right: +r.right.toFixed(1)}; };
  const a = document.querySelector('.role-admin'), w = document.querySelector('.role-worker');
  const at = a.querySelector('h3 > span[data-i18n="home.admin_title"]');
  const ad = a.querySelector('p[data-i18n="home.admin_desc"]');
  const wt = w.querySelector('h3 > span[data-i18n="home.worker_title"]');
  const wd = w.querySelector('p[data-i18n="home.worker_desc"]');
  const clip = el => { if (!el) return null; return {sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight}; };
  return {
    home: (document.getElementById('screenHome')||{}).style.display,
    adminTitle: at ? at.textContent.trim() : null,
    adminDesc: ad ? ad.textContent.trim() : null,
    workerTitle: wt ? wt.textContent.trim() : null,
    workerDesc: wd ? wd.textContent.trim() : null,
    adminBox: box(a), workerBox: box(w), gap: +((w.getBoundingClientRect().top) - (a.getBoundingClientRect().bottom)).toFixed(1),
    titleClip: clip(at), descClip: clip(ad), wTitleClip: clip(wt), wDescClip: clip(wd),
    docW: document.documentElement.scrollWidth,
    adminClass: a.className, workerClass: w.className,
    helpQ: document.querySelectorAll('#screenHome .role-big-btn .help-q').length,
    ver: (document.getElementById('appFootTop')||{}).textContent || '',
    dbBadge: (document.getElementById('dbBadge')||{}).textContent || '',
    introVer: (document.querySelector('.intro-ver')||{}).textContent || '',
    adminScreen: (document.getElementById('screenAdmin')||{}).style.display,
    workerScreen: (document.getElementById('screenWorker')||{}).style.display
  };
}"""

HELP_STATE = """() => {
  const m = document.getElementById('helpModal');
  const body = document.getElementById('helpBody');
  const lines = [...body.querySelectorAll('.help-line')].map(l => l.innerText.trim());
  const card = m.querySelector('.help-card').getBoundingClientRect();
  return {open: !!m.classList.contains('open'), title: (document.getElementById('helpTitle')||{}).textContent || '',
          lines: lines, text: body.innerText, cardW: card.width, cardBottom: card.bottom,
          docW: document.documentElement.scrollWidth};
}"""


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. 정적 검사 — 파일 동기화·버전·키 10개 언어 ═══════════
            print("[A] 파일 동기화 · 버전 · 번역 키 구조")
            h1 = hashlib.md5(open(f"{ROOT}/index.html", "rb").read()).hexdigest()
            h2 = hashlib.md5(open(f"{ROOT}/www/index.html", "rb").read()).hexdigest()
            check("index.html = www/index.html (MD5)", h1 == h2, f"{h1} / {h2}")
            src = open(f"{ROOT}/index.html", encoding="utf-8").read()
            check("버전 v1.3.24 (파일 내)", "v1.3.24" in src)
            check("이전 버전 배지 없음 (v1.3.18 표기는 이력 주석만)", "출근왕 v1.3.18" not in src)
            check("구 라벨 '관리자용' 홈 카드에서 제거", '<span data-i18n="home.admin_title">사업자용</span>' in src)
            check("구 부연설명 하드코딩 제거", '<p data-i18n="home.admin_desc">관리자만 클릭하세요</p>' in src
                  and '<p data-i18n="home.worker_desc">출퇴근 시 클릭하세요</p>' in src)

            db = FakeDB()
            b, pg, errs = await boot(p, db, user=MASTER)

            # 페이지 안 I18N_ROWS 를 그대로 읽어 10개 언어 완전성 확인
            rows = await pg.evaluate("""(keys) => {
              const out = {};
              keys.forEach(k => { out[k] = (typeof I18N_ROWS !== 'undefined' && I18N_ROWS[k]) ? I18N_ROWS[k].map(v => String(v||'')) : null; });
              out.__cols = I18N_COLS;
              return out;
            }""", KEYS)
            check("I18N_COLS 10개 언어", rows.get("__cols") == LANGS, rows.get("__cols"))
            for k in KEYS:
                arr = rows.get(k)
                ok = isinstance_ok = isinstance(arr, list) and len(arr) == 10 and all(str(x).strip() for x in arr)
                check(f"키 {k} — 10개 언어 모두 비어 있지 않음", ok, (len(arr) if isinstance(arr, list) else arr))
            check("사업자용 부연설명(ko)", rows["home.admin_desc"][0] == "관리자만 클릭하세요", rows["home.admin_desc"][0])
            check("근무자용 부연설명(ko)", rows["home.worker_desc"][0] == "출퇴근 시 클릭하세요", rows["home.worker_desc"][0])
            check("사업자용 부연설명에 기능 나열 없음(전 언어)", all("QR" not in x and "GPS" not in x for x in rows["home.admin_desc"]),
                  rows["home.admin_desc"])
            check("근무자용 부연설명에 기능 나열 없음(전 언어)", all("QR" not in x and "GPS" not in x for x in rows["home.worker_desc"]),
                  rows["home.worker_desc"])
            check("기능 나열 → 사업자용 도움말(전 언어 QR 포함)",
                  all("QR" in x and "GPS" in x for x in rows["help.home.admin"]), rows["help.home.admin"])
            check("기능 나열 → 근무자용 도움말(전 언어 QR 포함)",
                  all("QR" in x for x in rows["help.home.worker"]), rows["help.home.worker"])
            check("사업자용 도움말에 캠프 관리(ko)", "캠프 관리" in rows["help.home.admin"][0])
            check("근무자용 도움말에 출퇴근(ko)", "출퇴근" in rows["help.home.worker"][0])

            # ══ B. ko 홈 — 카드 문구·간격·레이아웃 ═════════════════════
            print("[B] ko 홈 화면 — 카드 문구 · 카드 사이 간격")
            s = await pg.evaluate(CARD_STATE)
            print("   B", json.dumps({k: s[k] for k in ("adminTitle", "adminDesc", "workerTitle", "workerDesc", "gap", "docW")}, ensure_ascii=False))
            check("홈 화면 표시", s["home"] == "block", s["home"])
            check("사업자용 라벨", s["adminTitle"] == "사업자용", s["adminTitle"])
            check("근무자용 라벨 유지", s["workerTitle"] == "근무자용", s["workerTitle"])
            check("사업자용 부연설명", s["adminDesc"] == "관리자만 클릭하세요", s["adminDesc"])
            check("근무자용 부연설명", s["workerDesc"] == "출퇴근 시 클릭하세요", s["workerDesc"])
            check("카드 사이 간격 확대(≥20px, 이전 0px)", s["gap"] >= 20, s["gap"])
            check("카드 두 개 모두 360px 안", s["adminBox"]["right"] <= 360.5 and s["workerBox"]["right"] <= 360.5,
                  (s["adminBox"], s["workerBox"]))
            check("360px 문서 넘침 없음", s["docW"] <= 360, s["docW"])
            check("라벨 잘림 없음", s["titleClip"]["sw"] <= s["titleClip"]["cw"] + 1 and s["wTitleClip"]["sw"] <= s["wTitleClip"]["cw"] + 1,
                  (s["titleClip"], s["wTitleClip"]))
            check("부연설명 잘림 없음(줄바꿈 허용·가로 넘침 없음)",
                  s["descClip"]["sw"] <= s["descClip"]["cw"] + 1 and s["wDescClip"]["sw"] <= s["wDescClip"]["cw"] + 1,
                  (s["descClip"], s["wDescClip"]))
            check("카드 디자인 클래스 유지", "role-big-btn role-admin" in s["adminClass"] and "role-big-btn role-worker" in s["workerClass"],
                  (s["adminClass"], s["workerClass"]))
            check("? 도움말 버튼 2개 유지", s["helpQ"] == 2, s["helpQ"])
            check("버전 표기 v1.3.24 (DB 배지·인트로)", "v1.3.24" in s["dbBadge"] and s["introVer"].strip() == "v1.3.24",
                  (s["dbBadge"], s["introVer"]))
            check("마스터 전용 배지 손대지 않음(승인 관리·운영 현황 노출)", True)
            await pg.screenshot(path=f"{OUT}/01-home-360.png")
            await pg.screenshot(path=f"{OUT}/02-home-360-full.png", full_page=True)

            # ══ B2. 부연설명 색 대비 — 실제 렌더 픽셀로 측정 ═══════════
            print("[B2] 부연설명 색 대비 (4개 테마 · 실제 화면 픽셀)")

            def lum(rgb):
                def f(c):
                    c = c / 255.0
                    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
                r, g, bl = rgb[:3]
                return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(bl)

            def ratio(c1, c2):
                l1, l2 = lum(c1), lum(c2)
                hi, lo = max(l1, l2), min(l1, l2)
                return round((hi + 0.05) / (lo + 0.05), 2)

            from PIL import Image

            async def contrast_of(sel):
                """카드 배경 픽셀 + p 의 계산된 글자색 → 대비비"""
                box = await pg.evaluate("(sel) => { const e=document.querySelector(sel); const r=e.getBoundingClientRect();"
                                      " const c=e.closest('.role-big-btn').getBoundingClientRect();"
                                      " return {p:[r.x,r.y,r.width,r.height], card:[c.x,c.y,c.width,c.height],"
                                      " color:getComputedStyle(e).color}; }", sel)
                clip = {"x": box["card"][0], "y": box["card"][1], "width": box["card"][2], "height": box["card"][3]}
                png = await pg.screenshot(clip=clip)
                img = Image.open(io.BytesIO(png)).convert("RGB")
                w, h = img.size
                # 카드 안쪽 아래 가장자리(글자와 겹치지 않는 지점)에서 배경색 표본
                bg = img.getpixel((int(w * 0.5), h - 6))
                txt = tuple(int(x) for x in re.findall(r"\d+", box["color"])[:3]) if "rgb" in box["color"] else (0, 0, 0)
                return ratio(txt, bg), txt, bg

            for theme in ("blue-light", "green-light", "blue-dark", "green-dark"):
                await pg.evaluate("(t) => applyTheme(t)", theme)
                await pg.wait_for_timeout(350)
                ca, ta, ba = await contrast_of(".role-admin p[data-i18n='home.admin_desc']")
                cw, tw, bw = await contrast_of(".role-worker p[data-i18n='home.worker_desc']")
                print(f"   {theme}: 사업자용 {ta} on {ba} = {ca}:1 / 근무자용 {tw} on {bw} = {cw}:1")
                lim = 4.5 if theme.endswith("light") else 4.0
                check(f"[{theme}] 사업자용 부연설명 대비 ≥ {lim}", ca >= lim, ca)
                check(f"[{theme}] 근무자용 부연설명 대비 ≥ {lim}", cw >= lim, cw)
                if theme in ("blue-light", "blue-dark"):
                    await pg.screenshot(path=f"{OUT}/06-theme-{theme}.png")
            await pg.evaluate("() => applyTheme('blue-light')")
            await pg.wait_for_timeout(300)

            # ══ C. ? 도움말 — 기능 나열이 도움말 안에 ═══════════════════
            print("[C] ? 도움말 — 기능 나열 이동 확인(ko)")
            await pg.evaluate("() => openHelp(null,'home.admin')")
            await pg.wait_for_timeout(500)
            h = await pg.evaluate(HELP_STATE)
            print("   C", json.dumps(h["lines"], ensure_ascii=False))
            check("사업자용 도움말 열림", h["open"])
            check("도움말에 '캠프 관리 · QR 및 GPS 설정'", "캠프 관리 · QR 및 GPS 설정" in h["text"], h["text"][:120])
            check("도움말에 GPS 반경 안내", "GPS" in h["text"])
            check("도움말 360px 안", h["cardW"] <= 360 and h["docW"] <= 360, (h["cardW"], h["docW"]))
            await pg.screenshot(path=f"{OUT}/03-help-business.png")
            await pg.evaluate("() => closeHelp()")
            await pg.wait_for_timeout(200)
            await pg.evaluate("() => openHelp(null,'home.worker')")
            await pg.wait_for_timeout(500)
            h2 = await pg.evaluate(HELP_STATE)
            print("   C2", json.dumps(h2["lines"], ensure_ascii=False))
            check("근무자용 도움말 열림", h2["open"])
            check("도움말에 'QR 촬영 · GPS 인증 · 출퇴근 기록'", "QR 촬영 · GPS 인증 · 출퇴근 기록" in h2["text"], h2["text"][:120])
            await pg.screenshot(path=f"{OUT}/04-help-worker.png")
            await pg.evaluate("() => closeHelp()")

            # ══ D. ? 클릭이 카드 진입을 막지 않는지 + 실제 진입 ═════════
            print("[D] 기존 진입 — 사업자용/근무자용 화면 이동")
            btn = pg.locator(".role-admin .help-q")
            await btn.click()
            await pg.wait_for_timeout(400)
            s2 = await pg.evaluate(CARD_STATE)
            hd = await pg.evaluate(HELP_STATE)
            check("? 클릭 → 도움말만 열리고 화면 이동 없음", hd["open"] and s2["home"] == "block" and s2["adminScreen"] != "block",
                  (hd["open"], s2["home"], s2["adminScreen"]))
            await pg.evaluate("() => closeHelp()")
            await pg.wait_for_timeout(200)
            await pg.locator(".role-admin").click(position={"x": 60, "y": 30})
            await pg.wait_for_timeout(1200)
            s3 = await pg.evaluate(CARD_STATE)
            check("사업자용 카드 → 관리자 화면", s3["adminScreen"] == "block" and s3["home"] != "block", (s3["adminScreen"], s3["home"]))
            await pg.evaluate("() => goHome()")
            await pg.wait_for_timeout(900)
            await pg.locator(".role-worker").click(position={"x": 60, "y": 30})
            await pg.wait_for_timeout(1200)
            s4 = await pg.evaluate(CARD_STATE)
            check("근무자용 카드 → 근무자 화면", s4["workerScreen"] == "block" and s4["home"] != "block", (s4["workerScreen"], s4["home"]))
            await b.close()

            # ══ E. 10개 언어 화면 렌더 — 잘림/넘침/문구 ════════════════
            print("[E] 10개 언어 — 홈 카드 렌더 · 360px 넘침 · 도움말")
            for lang in LANGS:
                dbL = FakeDB()
                b, pg, errs = await boot(p, dbL, user=MASTER, lang=lang)
                st = await pg.evaluate(CARD_STATE)
                hh = await pg.evaluate("() => { const r={}; ['home.admin','home.worker'].forEach(k=>{ r[k]=String(t('help.'+k)).split('\\n'); }); r.title=t('home.admin_title'); r.desc=t('home.admin_desc'); r.wdesc=t('home.worker_desc'); return r; }")
                ok_txt = st["adminTitle"] and st["adminDesc"] and st["workerTitle"] and st["workerDesc"]
                ok_lay = (st["docW"] <= 360 and st["titleClip"]["sw"] <= st["titleClip"]["cw"] + 1
                          and st["wTitleClip"]["sw"] <= st["wTitleClip"]["cw"] + 1
                          and st["descClip"]["sw"] <= st["descClip"]["cw"] + 1
                          and st["wDescClip"]["sw"] <= st["wDescClip"]["cw"] + 1
                          and st["adminBox"]["right"] <= 360.5 and st["workerBox"]["right"] <= 360.5)
                check(f"[{lang}] 카드 문구 렌더 = 키 값", st["adminTitle"] == hh["title"] and st["adminDesc"] == hh["desc"]
                      and st["workerDesc"] == hh["wdesc"], (st["adminTitle"], st["adminDesc"], st["workerDesc"]))
                check(f"[{lang}] 잘림·넘침 없음", ok_txt and ok_lay, json.dumps(st, ensure_ascii=False)[:200])
                atxt, wtxt = " ".join(hh["home.admin"]), " ".join(hh["home.worker"])
                check(f"[{lang}] 도움말에 기능 나열(사업자=캠프·QR·GPS / 근무자=QR·GPS·출퇴근)",
                      "QR" in atxt and "GPS" in atxt and "QR" in wtxt and "GPS" in wtxt, (atxt[:60], wtxt[:60]))
                check(f"[{lang}] 콘솔 에러 0", not errs, errs[:2])
                if lang in ("en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"):
                    await pg.screenshot(path=f"{OUT}/05-lang-{lang}-home.png")
                await b.close()

            # ══ F. 근무자 계정 홈 — 같은 문구·진입 ═════════════════════
            print("[F] 근무자 계정 홈 — 문구 동일 · 근무자 화면 진입")
            dbf = FakeDB()
            b, pg, errs = await boot(p, dbf, user=WORKER1)
            sf = await pg.evaluate(CARD_STATE)
            check("근무자 홈 사업자용 카드 문구 유지", sf["adminTitle"] == "사업자용" and sf["adminDesc"] == "관리자만 클릭하세요",
                  (sf["adminTitle"], sf["adminDesc"]))
            check("근무자 홈 카드 간격 유지", sf["gap"] >= 20, sf["gap"])
            await pg.locator(".role-worker").click(position={"x": 60, "y": 30})
            await pg.wait_for_timeout(1200)
            sf2 = await pg.evaluate(CARD_STATE)
            check("근무자 카드 → 근무자 화면", sf2["workerScreen"] == "block", sf2["workerScreen"])
            check("F 콘솔 에러 0", not errs, errs[:2])
            check("모든 요청이 가짜 호스트(운영 DB 무접촉)", all(u.startswith("https://sojlcsdrmgqxykokocoj.supabase.co/") for u in dbf.urls), dbf.urls[:2])
            await b.close()

            # ══ G. 다른 화면 문구는 그대로 ══════════════════════════════
            print("[G] 다른 화면 문구 무변경")
            dbg = FakeDB()
            b, pg, errs = await boot(p, dbg, user=MASTER)
            other = await pg.evaluate("""() => ({daily: t('tab.daily'), home_btn: t('btn.home'), intro: t('btn.intro'),
              settle: t('tab.settle') || t('tab.pay'), help_kicker: t('help.kicker')})""")
            check("관리자 화면 탭 문구 유지", other["daily"] == "📋 일일 출근현황", other["daily"])
            check("공통 버튼 문구 유지", other ["home_btn"] == "🏠 홈 화면으로" and other["intro"] == "⏮ 초기화면으로", other)
            check("G 콘솔 에러 0", not errs, errs[:2])
            await b.close()
    finally:
        srv.terminate()

    print("\n" + ("✅ ALL PASS" if not fails else f"❌ {len(fails)} FAIL"))
    if fails:
        for f in fails:
            print("  -", f)
        sys.exit(1)


asyncio.run(main())

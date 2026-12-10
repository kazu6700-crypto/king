"""v1.3.23 — 급여 계산기 카드 '기본 접힘' 검증 (로컬 정적 서버 · Supabase는 전부 가짜 응답).

- 처음 열면 카드에 금액·합계·건수가 없고 '🔒 눌러서 보기' 한 줄만
- 누르면 비밀번호(미설정이면 설정) → 맞으면 같은 자리에서 금액
- '접기'로 다시 가려지고, 새로고침하면 다시 접힘 (localStorage king_paycard_open)
- 헤더 🔒 상태·360px 넘침·10개 언어 라벨/도움말·콘솔 에러 0
사용: python3 test_v1323_paycard_fold.py [--site DIR] [--out DIR]
"""
import argparse, asyncio, json, os, re, subprocess, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

SITE = "/workspace/work/attendance/paycard/site"
OUT = "/workspace/downloads/chulgeunwang-v1323"
PORT = 8823
DATE1, DATE2 = "2026-12-03", "2026-12-04"
PASS = "2468"

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR"}
WKEY = "kakao:7000001"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
WS = [
    {"id": "ws1", "date": DATE1, "name": "1번", "gpsRadius": 150, "pays": PAYS, "ownerKey": "kakao:5228290276"},
    {"id": "ws2", "date": DATE2, "name": "2번", "gpsRadius": 150, "pays": PAYS, "ownerKey": "kakao:5228290276"},
]
MONEY = ["150,000", "180,000", "330,000", "319,110", "1일", "2일", "70,000", "●●●"]
LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def launch_kw():
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists(CHROME):
        kw["executable_path"] = CHROME
    return kw


def ws_rows():
    return [{"id": w["id"], "owner_key": w["ownerKey"], "name": w["name"], "work_date": w["date"],
             "lat": None, "lng": None, "gps_radius": w["gpsRadius"], "pay_rates": dict(w["pays"])} for w in WS]


def att_rows():
    return [
        {"id": "ws1_01022223333", "ws_id": "ws1", "ws_name": "1번", "worker_key": WKEY, "worker_name": "김근무",
         "worker_phone": "01022223333", "job_type": "일반직", "work_date": DATE1, "daily_pay": 150000,
         "status": "checked_out", "check_in_time": "08:12:03", "check_out_time": "17:03:41", "dist_text": "32m"},
        {"id": "ws2_01022223333", "ws_id": "ws2", "ws_name": "2번", "worker_key": WKEY, "worker_name": "김근무",
         "worker_phone": "01022223333", "job_type": "특수보직1", "work_date": DATE2, "daily_pay": 180000,
         "status": "checked_in", "check_in_time": "08:20:19", "check_out_time": None, "dist_text": "48m"},
    ]


class FakeDB:
    def __init__(self, user=None, pwhash=""):
        self.user, self.pwhash = user or WORKER, pwhash
        self.posts, self.urls = [], []

    async def handle(self, route):
        req, url = route.request, route.request.url
        self.urls.append(url)
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps(ws_rows(), ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(att_rows(), ensure_ascii=False)
            elif "king_users" in url:
                u = dict(self.user)
                if self.pwhash:
                    u["payHidePassHash"] = self.pwhash
                body = json.dumps([{"user_key": WKEY, "name": u.get("name"), "phone": u.get("phone"),
                                    "role": u.get("role"), "is_master": False, "profile": u}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        self.posts.append({"m": req.method, "url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")


MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".png": "image/png",
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".json": "application/json",
        ".webp": "image/webp", ".svg": "image/svg+xml", ".css": "text/css"}


async def boot(p, db, lang="ko", user=WORKER, storage=None):
    b = await p.chromium.launch(**launch_kw())
    ctx = await b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def serve_site(route):
        rel = route.request.url.split("localhost/", 1)[1].split("?")[0] if "localhost/" in route.request.url else "index.html"
        fp = os.path.join(SITE, rel)
        if not os.path.isfile(fp):
            return await route.fulfill(status=404, body="")
        data = open(fp, "rb").read()
        return await route.fulfill(status=200, content_type=MIME.get(os.path.splitext(fp)[1].lower(), "application/octet-stream"), body=data)
    await ctx.route("http://localhost/**", serve_site)
    await ctx.route("**://api.odcloud.kr/**", lambda r: r.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01", "b_stt": "계속사업자"}}]})))

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")
    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)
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
    await pg.goto("http://localhost/index.html")
    await pg.wait_for_timeout(1800)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(1000)
    return b, pg, errs


CARD = """() => {
  const card = document.getElementById('workerPayCard');
  const row = document.getElementById('payOpenRow');
  const body = document.getElementById('payCardBody');
  const calc = document.getElementById('payCalcBody');
  const pad = document.getElementById('payPad');
  const fold = document.getElementById('payFoldBtn');
  const vis = el => !!(el && getComputedStyle(el).display !== 'none');
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1), right:+r.right.toFixed(1)}; };
  const btn = document.getElementById('payLockBtn');
  return {
    rowShown: vis(row), rowText: row ? row.innerText.trim() : null, rowAria: row ? row.getAttribute('aria-expanded') : null,
    bodyShown: vis(body), calcShown: vis(calc), padShown: vis(pad), foldShown: vis(fold),
    foldText: fold ? fold.innerText.trim() : null,
    cardText: card ? card.innerText : '', cardHtml: card ? card.innerHTML : '',
    cardRect: box(card), rowRect: box(row), padRect: box(pad),
    total: (document.getElementById('calcTotalPay')||{}).textContent,
    net: (document.getElementById('calcNetPay')||{}).textContent,
    siteText: (document.getElementById('workerSiteCalc')||{}).innerText,
    padLabel: (document.getElementById('payPadLabel')||{}).textContent,
    lockText: btn ? btn.textContent.trim() : null,
    stored: localStorage.getItem('king_paycard_open'),
    docW: document.documentElement.scrollWidth,
    err: (document.getElementById('payPadErr')||{}).textContent
  };
}"""


def leaked(txt):
    return [m for m in MONEY if m in (txt or "")]


async def main():
    global SITE, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=SITE)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    SITE, OUT = a.site, a.out
    os.makedirs(OUT, exist_ok=True)
    try:
        async with async_playwright() as p:
            print("[A] 처음 열면 접힘 — 금액·합계·건수 없음")
            db = FakeDB()
            b, pg, errs = await boot(p, db)
            s = await pg.evaluate(CARD)
            print("   ", json.dumps({k: s[k] for k in ("rowShown", "rowText", "bodyShown", "cardRect")}, ensure_ascii=False))
            check("접힌 한 줄 표시", s["rowShown"] is True, s["rowShown"])
            check("한 줄 문구 = 🔒 눌러서 보기", "눌러서 보기" in (s["rowText"] or "") and "🔒" in (s["rowText"] or ""), s["rowText"])
            check("펼친 본문 숨김", s["bodyShown"] is False and s["calcShown"] is False, (s["bodyShown"], s["calcShown"]))
            check("펼침 표시 aria-expanded=false", s["rowAria"] == "false", s["rowAria"])
            check("접힌 카드에 금액·합계·건수 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
            check("접힌 카드에 가림점(●●●) 없음", "●●●" not in (s["cardText"] or ""), s["cardText"])
            check("접힌 카드 HTML 에도 금액 없음", not [m for m in ("150,000", "180,000", "330,000", "319,110") if m in (s["cardHtml"] or "")], s["cardHtml"][:200])
            check("기본 저장 상태 = 0(접힘)", s["stored"] == "0", s["stored"])
            check("헤더 금액 버튼 = 🔒 숨김", s["lockText"] == "🔒 숨김", s["lockText"])
            check("360px 넘침 없음", s["docW"] <= 360, s["docW"])
            check("한 줄이 카드 폭 안에", s["rowRect"]["right"] <= s["cardRect"]["right"] + 0.5, (s["rowRect"], s["cardRect"]))
            await pg.evaluate("() => document.getElementById('workerPayCard').scrollIntoView({block:'center'})")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/01-folded-worker-360.png")

            print("[B] 한 줄 누르기 — 비밀번호 먼저(가림+잠금 겹침 없음)")
            await pg.click("#payOpenRow")
            await pg.wait_for_timeout(500)
            s = await pg.evaluate(CARD)
            print("   ", json.dumps({k: s[k] for k in ("rowShown", "bodyShown", "padShown", "padLabel", "cardText")}, ensure_ascii=False))
            check("누르면 본문 펼침", s["bodyShown"] is True, s["bodyShown"])
            check("한 줄 숨김", s["rowShown"] is False, s["rowShown"])
            check("비밀번호 칸 먼저(미설정 → 설정 안내)", s["padShown"] is True and "처음 한 번" in (s["padLabel"] or ""), s["padLabel"])
            check("비밀번호 단계에서도 금액 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
            check("비밀번호 단계에서도 가림점 없음", "●●●" not in (s["cardText"] or ""), s["cardText"])
            await pg.screenshot(path=f"{OUT}/02-pad-setup-360.png")

            print("[C] 비밀번호 정하고 열기 — 같은 자리에서 금액")
            await pg.fill("#payPadInput", PASS)
            await pg.click("#payPadOk")
            await pg.wait_for_timeout(400)
            s = await pg.evaluate(CARD)
            check("설정 2단계 안내", "한 번 더" in (s["padLabel"] or ""), s["padLabel"])
            check("2단계에서도 금액 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
            await pg.fill("#payPadInput", PASS)
            await pg.click("#payPadOk")
            await pg.wait_for_timeout(1200)
            s = await pg.evaluate(CARD)
            print("   ", json.dumps({k: s[k] for k in ("total", "net", "foldShown", "padShown", "lockText")}, ensure_ascii=False))
            check("맞으면 계산 내용 표시", s["calcShown"] is True and s["padShown"] is False, (s["calcShown"], s["padShown"]))
            check("이번 달 합계 330,000원", s["total"] == "330,000원", s["total"])
            check("3.3% 공제 후 319,110원", "319,110원" in (s["net"] or ""), s["net"])
            check("현장별 일수·금액", "1일 × 150,000원" in (s["siteText"] or "") and "180,000원" in (s["siteText"] or ""), s["siteText"])
            check("접기 버튼 표시", s["foldShown"] is True and s["foldText"] == "접기", (s["foldShown"], s["foldText"]))
            check("헤더 금액 버튼 = 🔓 표시", s["lockText"] == "🔓 표시", s["lockText"])
            check("펼침 상태 저장 = 1", s["stored"] == "1", s["stored"])
            await pg.evaluate("() => document.getElementById('workerPayCard').scrollIntoView({block:'center'})")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/03-open-amounts-360.png")

            print("[D] 접기 — 다시 가리고 접힌 한 줄로")
            await pg.click("#payFoldBtn")
            await pg.wait_for_timeout(900)
            s = await pg.evaluate(CARD)
            check("접기 → 한 줄로 돌아옴", s["rowShown"] is True and s["bodyShown"] is False, (s["rowShown"], s["bodyShown"]))
            check("접기 → 금액 다시 가림", not leaked(s["cardText"]), leaked(s["cardText"]))
            check("접기 → 헤더도 🔒 숨김", s["lockText"] == "🔒 숨김", s["lockText"])
            check("접기 → 저장 상태 0", s["stored"] == "0", s["stored"])
            await pg.screenshot(path=f"{OUT}/04-folded-again-360.png")

            print("[E] 다시 열기 — 비밀번호 틀리면 계속 가림 · 맞으면 금액")
            await pg.click("#payOpenRow")
            await pg.wait_for_timeout(500)
            s = await pg.evaluate(CARD)
            check("설정된 비번 → 입력 단계", s["padShown"] is True and "4~8" in (s["padLabel"] or ""), s["padLabel"])
            await pg.fill("#payPadInput", "1111")
            await pg.click("#payPadOk")
            await pg.wait_for_timeout(700)
            s = await pg.evaluate(CARD)
            check("틀린 비번 → 안내 + 계속 가림", "비밀번호가 맞지 않아요" in (s["err"] or ""), s["err"])
            check("틀린 비번 → 금액 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
            await pg.fill("#payPadInput", PASS)
            await pg.click("#payPadOk")
            await pg.wait_for_timeout(1000)
            s = await pg.evaluate(CARD)
            check("맞는 비번 → 금액 표시", s["calcShown"] is True and s["total"] == "330,000원", s["total"])

            print("[F] 새로 열기(새로고침) — 기본은 접힘")
            await pg.reload()
            await pg.wait_for_timeout(2000)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(1000)
            s = await pg.evaluate(CARD)
            check("새로 열면 접힘", s["rowShown"] is True and s["bodyShown"] is False, (s["rowShown"], s["bodyShown"]))
            check("새로 열면 금액 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
            check("새로 열면 잠금(🔒 숨김)", s["lockText"] == "🔒 숨김", s["lockText"])
            await pg.screenshot(path=f"{OUT}/05-reopen-folded-360.png")
            check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
            await b.close()

            print("[G] 10개 언어 — 한 줄·접기 라벨과 도움말")
            for lang in LANGS:
                b, pg, errs2 = await boot(p, FakeDB(), lang=lang)
                st = await pg.evaluate("""() => {
                  const row = document.getElementById('payOpenRow');
                  const t = (k) => (typeof I18N_ROWS !== 'undefined' && I18N_ROWS[k]) ? (I18N_ROWS[k][0] || '') : '';
                  return {row: row ? row.innerText.trim() : '', openTxt: t('paycard.open'), foldTxt: t('paycard.fold'),
                          help: t('help.worker.calc'), docW: document.documentElement.scrollWidth,
                          rowRight: row ? +row.getBoundingClientRect().right.toFixed(1) : null,
                          cardRight: +document.getElementById('workerPayCard').getBoundingClientRect().right.toFixed(1),
                          err: (document.getElementById('payPadErr')||{}).textContent};
                }""")
                ok_label = st["row"] and "paycard.open" not in st["row"] and st["row"] != "🔒"
                check(f"[{lang}] 한 줄 라벨 번역", bool(ok_label), st["row"])
                check(f"[{lang}] 접기 라벨 번역", bool(st["foldTxt"]) and st["foldTxt"] != "paycard.fold", st["foldTxt"])
                check(f"[{lang}] 도움말 4줄 번역", (st["help"] or "").count("\n") == 3 and "help.worker.calc" not in st["help"], (st["help"] or "")[:60])
                check(f"[{lang}] 360px 넘침 없음", st["docW"] <= 360 and st["rowRight"] <= st["cardRight"] + 0.5, (st["docW"], st["rowRight"], st["cardRight"]))
                open(f"{OUT}/lang-{lang}.txt", "w", encoding="utf-8").write(
                    f"row={st['row']}\nfold={st['foldTxt']}\nhelp={st['help']}\n")
                if lang in ("ko", "en", "vi"):
                    await pg.evaluate("() => document.getElementById('workerPayCard').scrollIntoView({block:'center'})")
                    await pg.wait_for_timeout(200)
                    await pg.screenshot(path=f"{OUT}/lang-{lang}-folded-360.png")
                await b.close()

            print("[H] 360px 펼친 상태 레이아웃")
            b, pg, errs3 = await boot(p, FakeDB())
            await pg.click("#payOpenRow")
            await pg.wait_for_timeout(500)
            s = await pg.evaluate(CARD)
            check("펼친 비밀번호 칸 360px 안", s["padRect"] and s["padRect"]["right"] <= s["cardRect"]["right"] + 0.5, (s["padRect"], s["cardRect"]))
            check("펼친 상태 문서 넘침 없음", s["docW"] <= 360, s["docW"])
            await pg.screenshot(path=f"{OUT}/06-pad-360.png")
            await b.close()
    finally:
        pass
    print("\n결과:", "전부 통과" if not fails else ("실패 %d건: %s" % (len(fails), fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

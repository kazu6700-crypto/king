"""v1.3.23 라이브(GitHub Pages) 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).

- 라이브 index.html = 로컬 index.html (MD5) · 표기 v1.3.23 · 이전 표기(v1.3.22) 없음
- 라이브 근무자 화면: 처음엔 접힘(금액·합계·건수 없음) → 눌러서 비밀번호 → 금액 → 접기 → 새로고침하면 다시 접힘
- 360px 넘침 없음 · 콘솔 에러 0
- 스크린숏 → downloads/chulgeunwang-v1323-live/
사용: python3 live_check_v1323.py
"""
import asyncio, hashlib, json, os, sys, urllib.request
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_PAGE = "https://kazu6700-crypto.github.io/king/"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"
OUT = "/workspace/downloads/chulgeunwang-v1323-live"
VER = "v1.3.23"
PREV = "v1.3.22"
DATE1, DATE2 = "2026-12-03", "2026-12-04"
PASS = "2468"

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR"}
WKEY = "kakao:7000001"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
WS = [{"id": "ws1", "date": DATE1, "name": "1번", "pays": PAYS}, {"id": "ws2", "date": DATE2, "name": "2번", "pays": PAYS}]
MONEY = ["150,000", "180,000", "330,000", "319,110", "1일", "2일", "●●●"]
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


class FakeDB:
    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                rows = [{"id": w["id"], "owner_key": "kakao:5228290276", "name": w["name"], "work_date": w["date"],
                         "lat": None, "lng": None, "gps_radius": 150, "pay_rates": dict(w["pays"])} for w in WS]
            elif "king_attendance" in url:
                rows = [
                    {"id": "ws1_01022223333", "ws_id": "ws1", "ws_name": "1번", "worker_key": WKEY, "worker_name": "김근무",
                     "worker_phone": "01022223333", "job_type": "일반직", "work_date": DATE1, "daily_pay": 150000,
                     "status": "checked_out", "check_in_time": "08:12:03", "check_out_time": "17:03:41", "dist_text": "32m"},
                    {"id": "ws2_01022223333", "ws_id": "ws2", "ws_name": "2번", "worker_key": WKEY, "worker_name": "김근무",
                     "worker_phone": "01022223333", "job_type": "특수보직1", "work_date": DATE2, "daily_pay": 180000,
                     "status": "checked_in", "check_in_time": "08:20:19", "check_out_time": None, "dist_text": "48m"}]
            elif "king_users" in url:
                rows = [{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"], "role": "worker",
                         "is_master": False, "profile": WORKER}]
            else:
                rows = []
            return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows, ensure_ascii=False))
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=201, content_type="application/json", body="[]")


CARD = """() => {
  const card = document.getElementById('workerPayCard');
  const row = document.getElementById('payOpenRow');
  const body = document.getElementById('payCardBody');
  const pad = document.getElementById('payPad');
  const fold = document.getElementById('payFoldBtn');
  const vis = el => !!(el && getComputedStyle(el).display !== 'none');
  const rb = row ? row.getBoundingClientRect() : null;
  const cb = card ? card.getBoundingClientRect() : null;
  return {rowShown: vis(row), rowText: row ? row.innerText.trim() : null, bodyShown: vis(body),
          padShown: vis(pad), foldShown: vis(fold), padLabel: (document.getElementById('payPadLabel')||{}).textContent,
          cardText: card ? card.innerText : '', total: (document.getElementById('calcTotalPay')||{}).textContent,
          net: (document.getElementById('calcNetPay')||{}).textContent,
          siteText: (document.getElementById('workerSiteCalc')||{}).innerText,
          lockText: (document.getElementById('payLockBtn')||{}).textContent,
          err: (document.getElementById('payPadErr')||{}).textContent,
          docW: document.documentElement.scrollWidth,
          rowRight: rb ? +rb.right.toFixed(1) : null, cardRight: cb ? +cb.right.toFixed(1) : null};
}"""


def leaked(txt):
    return [m for m in MONEY if m in (txt or "")]


async def main():
    os.makedirs(OUT, exist_ok=True)
    print("[A] 라이브 배포본 대조")
    live = urllib.request.urlopen(LIVE_HTML + "?t=" + str(os.getpid()), timeout=40).read()
    loc = open(LOCAL, "rb").read()
    m_live, m_loc = hashlib.md5(live).hexdigest(), hashlib.md5(loc).hexdigest()
    check("라이브 MD5 = 로컬 MD5", m_live == m_loc, f"live={m_live} local={m_loc}")
    txt = live.decode("utf-8", "replace")
    check("라이브 표기 v1.3.23", f"출근왕 {VER}" in txt, txt.count("출근왕"))
    check("이전 표기(v1.3.22) 없음", f"출근왕 {PREV}" not in txt and f'">{PREV} ·' not in txt)
    check("라이브에 접힌 카드 마크업", 'id="payOpenRow"' in txt and "paycard.open" in txt and "foldPayCard" in txt)
    print("   MD5", m_live, len(live), "bytes")

    async with async_playwright() as p:
        b = await p.chromium.launch(**launch_kw())
        ctx = await b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", FakeDB().handle)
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
        await pg.add_init_script("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}")
        await pg.goto(LIVE_PAGE, wait_until="domcontentloaded", timeout=40000)
        await pg.wait_for_timeout(2200)
        await pg.evaluate("""(u) => { localStorage.setItem('king_lang','ko');
            localStorage.setItem('king_user', JSON.stringify(u));
            try { applyLang(); initScreen(); } catch (e) {} }""", WORKER)
        await pg.wait_for_timeout(1200)
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(1200)

        print("[B] 라이브 기본 = 접힘")
        s = await pg.evaluate(CARD)
        print("   ", json.dumps({k: s[k] for k in ("rowShown", "rowText", "bodyShown", "docW")}, ensure_ascii=False))
        check("접힌 한 줄 표시", s["rowShown"] is True and "눌러서 보기" in (s["rowText"] or ""), s["rowText"])
        check("본문 숨김", s["bodyShown"] is False, s["bodyShown"])
        check("접힌 카드에 금액·건수 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
        check("헤더 = 🔒 숨김", s["lockText"] == "🔒 숨김", s["lockText"])
        check("360px 넘침 없음", s["docW"] <= 360 and s["rowRight"] <= s["cardRight"] + 0.5, (s["docW"], s["rowRight"], s["cardRight"]))
        await pg.evaluate("() => document.getElementById('workerPayCard').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/live-folded-worker-360.png")

        print("[C] 라이브 눌러서 보기 → 비밀번호 → 금액")
        await pg.click("#payOpenRow")
        await pg.wait_for_timeout(500)
        s = await pg.evaluate(CARD)
        check("비밀번호 단계 먼저", s["padShown"] is True and "4~8" in (s["padLabel"] or ""), s["padLabel"])
        check("비밀번호 단계에서 금액 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
        await pg.screenshot(path=f"{OUT}/live-pad-360.png")
        await pg.fill("#payPadInput", PASS)
        await pg.click("#payPadOk")
        await pg.wait_for_timeout(400)
        await pg.fill("#payPadInput", PASS)
        await pg.click("#payPadOk")
        await pg.wait_for_timeout(1400)
        s = await pg.evaluate(CARD)
        print("   ", json.dumps({k: s[k] for k in ("total", "net", "foldShown")}, ensure_ascii=False))
        check("맞으면 합계 330,000원", s["total"] == "330,000원", s["total"])
        check("실수령 319,110원", "319,110원" in (s["net"] or ""), s["net"])
        check("현장별 내역", "1일 × 150,000원" in (s["siteText"] or ""), s["siteText"])
        check("접기 버튼", s["foldShown"] is True, s["foldShown"])
        check("헤더 = 🔓 표시", s["lockText"] == "🔓 표시", s["lockText"])
        await pg.screenshot(path=f"{OUT}/live-open-360.png")

        print("[D] 라이브 접기 → 다시 접힘 · 새로고침 후에도 접힘")
        await pg.click("#payFoldBtn")
        await pg.wait_for_timeout(900)
        s = await pg.evaluate(CARD)
        check("접기 → 한 줄", s["rowShown"] is True and s["bodyShown"] is False, (s["rowShown"], s["bodyShown"]))
        check("접기 → 금액 가림", not leaked(s["cardText"]), leaked(s["cardText"]))
        await pg.screenshot(path=f"{OUT}/live-folded-again-360.png")
        await pg.reload(wait_until="domcontentloaded")
        await pg.wait_for_timeout(2200)
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(1200)
        s = await pg.evaluate(CARD)
        check("새로고침 후 접힘", s["rowShown"] is True and s["bodyShown"] is False, (s["rowShown"], s["bodyShown"]))
        check("새로고침 후 금액 없음", not leaked(s["cardText"]), leaked(s["cardText"]))
        await pg.screenshot(path=f"{OUT}/live-reload-folded-360.png")
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await b.close()

    print("\n결과:", "전부 통과" if not fails else ("실패 %d건: %s" % (len(fails), fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

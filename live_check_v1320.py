"""v1.3.20 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).

- 라이브 배포본 = v1.3.20 · 로컬 index.html 과 MD5 일치
- 라이브 근무자 화면: 급여 계산기 카드가 잠금 패널(●●●,●●● 원 · 🔒 급여 보기)로 뜨고 실제 금액은 DOM에 없음
- 라이브에서 🔒 급여 보기 → 카드 안 비번 칸(모달 아님) → 맞는 번호로 같은 자리 금액 표시
- 360x800 스크린숏 2장 저장 · 콘솔 에러 0
"""
import asyncio, hashlib, json, os, re, sys, urllib.request
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1320"
os.makedirs(OUT, exist_ok=True)
LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"
TODAY = "2026-12-10"
WKEY = "kakao:7000001"
PASS = "2468"
HASH = hashlib.sha256(("KING_PAYPASS:" + WKEY + ":" + PASS).encode()).hexdigest()
MONEY = ["150,000", "180,000", "330,000", "319,110"]

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001", "workerType": "일반직", "gender": "M"}
WS = [
    {"id": "L1", "owner_key": "kakao:5228290276", "name": "1번", "work_date": "2026-12-03", "lat": None, "lng": None,
     "pay_rates": {"일반직": 150000, "특수보직1": 180000}},
    {"id": "L2", "owner_key": "kakao:5228290276", "name": "2번", "work_date": "2026-12-04", "lat": None, "lng": None,
     "pay_rates": {"일반직": 150000, "특수보직1": 180000}},
]
ATT = [
    {"id": "A1", "ws_id": "L1", "worker_key": WKEY, "worker_phone": "01022223333", "worker_name": "김근무",
     "job_type": "일반직", "work_date": "2026-12-03", "daily_pay": 150000, "status": "checked_out",
     "check_in_time": "08:12:03", "check_out_time": "17:03:41"},
    {"id": "A2", "ws_id": "L2", "worker_key": WKEY, "worker_phone": "01022223333", "worker_name": "김근무",
     "job_type": "특수보직1", "work_date": "2026-12-04", "daily_pay": 180000, "status": "checked_out",
     "check_in_time": "08:20:19", "check_out_time": "17:00:02"},
]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self):
        self.writes = []

    async def handle(self, route):
        req = route.request
        url = req.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps(WS, ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(ATT, ensure_ascii=False)
            elif "king_users" in url:
                body = json.dumps([{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"],
                                    "role": "worker", "is_master": False, "profile": WORKER}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        self.writes.append(url)
        return await route.fulfill(status=201, content_type="application/json", body="[]")


async def shot(pg, path):
    data = await pg.screenshot()
    with open(path, "wb") as f:
        f.write(data)


async def main():
    print("[0] 라이브 배포본 = 로컬 (MD5)")
    req = urllib.request.Request(LIVE_HTML, headers={"Cache-Control": "no-cache", "User-Agent": "pickle-check"})
    live = urllib.request.urlopen(req, timeout=30).read()
    local = open(LOCAL, "rb").read()
    check("라이브 MD5 = 로컬 MD5", hashlib.md5(live).hexdigest() == hashlib.md5(local).hexdigest(),
          (hashlib.md5(live).hexdigest(), hashlib.md5(local).hexdigest()))
    check("라이브 HTML 에 v1.3.21", b"v1.3.21" in live)
    check("라이브 HTML 에 잠금 패널(🔒 급여 보기)", "🔒 급여 보기".encode() in live)
    open(f"{OUT}/live_index.html", "wb").write(live)

    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        b = await p.chromium.launch(**kw)
        ctx = await b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR")
        db = FakeDB()
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

        async def empty_js(route):
            await route.fulfill(status=200, content_type="application/javascript", body="")

        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, empty_js)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        init = ("try{sessionStorage.setItem('king_intro_seen','1')}catch(e){}localStorage.setItem('king_lang','ko');"
                "localStorage.setItem('king_pay_pass'," + json.dumps(json.dumps({WKEY: HASH})) + ");"
                "localStorage.setItem('king_user'," + json.dumps(json.dumps(WORKER, ensure_ascii=False)) + ");")
        await pg.add_init_script(init)
        await pg.goto(LIVE_HTML, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(3000)

        print("[1] 라이브 근무자 화면 — 잠금 상태")
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(1200)
        s = await pg.evaluate("""() => {
          const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
          const disp = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display : null; };
          const w = document.getElementById('screenWorker');
          return { ver: (document.querySelector('.intro-ver')||{}).textContent,
            panel: disp('payLockPanel'), body: disp('payCalcBody'), amt: txt('payLockAmt'), view: txt('payViewBtn'),
            total: txt('calcTotalPay'), modal: !!(document.getElementById('payPassModal')||{}).classList.contains('open'),
            docW: document.documentElement.scrollWidth, html: w ? w.innerHTML : '', text: w ? w.innerText : '' };
        }""")
        print("   ", json.dumps({k: s[k] for k in ("ver", "panel", "body", "amt", "view", "total")}, ensure_ascii=False))
        check("라이브 버전 v1.3.21", (s["ver"] or "").strip() == "v1.3.21", s["ver"])
        check("잠금 패널 표시", s["panel"] == "flex", s["panel"])
        check("금액 영역 숨김", s["body"] == "none", s["body"])
        check("가린 금액 ●●●,●●● 원", s["amt"] == "●●●,●●● 원", s["amt"])
        check("🔒 급여 보기 버튼", s["view"] == "🔒 급여 보기", s["view"])
        check("실제 금액 DOM 비노출", not any(m in s["html"] for m in MONEY), [m for m in MONEY if m in s["html"]])
        check("360px 넘침 없음", s["docW"] <= 360, s["docW"])
        await pg.evaluate("() => document.getElementById('workerPayCard').scrollIntoView({ block: 'center' })")
        await pg.wait_for_timeout(300)
        await shot(pg, f"{OUT}/live-01-locked.png")

        print("[2] 라이브에서 카드 안 비번 → 같은 자리 금액")
        await pg.click("#payViewBtn")
        await pg.wait_for_timeout(400)
        s2 = await pg.evaluate("""() => ({pad: getComputedStyle(document.getElementById('payPad')).display,
            label: (document.getElementById('payPadLabel')||{}).textContent,
            modal: !!(document.getElementById('payPassModal')||{}).classList.contains('open')})""")
        check("카드 안 입력칸 펼침(모달 아님)", s2["pad"] == "flex" and s2["modal"] is False, s2)
        await pg.fill("#payPadInput", PASS)
        await pg.click("#payPadOk")
        await pg.wait_for_timeout(900)
        s3 = await pg.evaluate("""() => {
          const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
          const disp = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display : null; };
          return { panel: disp('payLockPanel'), body: disp('payCalcBody'), total: txt('calcTotalPay'),
                   net: txt('calcNetPay'), modal: !!(document.getElementById('payPassModal')||{}).classList.contains('open') };
        }""")
        print("   ", json.dumps(s3, ensure_ascii=False))
        # 카드가 계산한 값(원 단위)이 그대로 표시되는지 — 실수령은 총액의 3.3% 공제 후 반올림
        tot = int(re.sub(r"[^0-9]", "", s3["total"] or "") or 0)
        net_ok = s3["net"] == f"3.3% 공제 후 예상 실수령: {round(tot * 0.967):,}원"
        check("열리면 금액 표시(원 단위 실값)", s3["body"] == "block" and tot > 0 and s3["total"].endswith("원"), (s3["body"], s3["total"]))
        check("실수령 = 총액 3.3% 공제", net_ok, (s3["net"], tot))
        check("열림도 모달 없음", s3["modal"] is False, s3["modal"])
        await pg.wait_for_timeout(250)
        await shot(pg, f"{OUT}/live-02-unlocked.png")

        hard = [e for e in errs if "Failed to load resource" not in e]
        check("콘솔 에러 0", len(hard) == 0, hard[:3])
        # 첫 동기화의 계정 저장(POST king_users)은 정상 — 현장·출석 쓰기가 없으면 된다
        check("현장·출석 DB 쓰기 0", not any(("king_attendance" in u) or ("king_workspaces" in u) for u in db.writes), db.writes[:2])
        await b.close()

    print()
    if fails:
        print(f"FAILED {len(fails)}: " + ", ".join(fails))
        sys.exit(1)
    print(f"LIVE OK · screenshots → {OUT}")


asyncio.run(main())

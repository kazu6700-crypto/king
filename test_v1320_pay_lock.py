"""v1.3.20 — 급여 계산기 카드 안 잠금 (모달 없이 · 같은 자리에서 비밀번호)

검증 항목
 (a) 잠금 상태: 카드에 자물쇠 · ●●●,●●● 원 · 🔒 급여 보기, 실제 금액은 DOM 어디에도 없음
 (b) 🔒 급여 보기 → 카드 안에 비밀번호 칸이 펼쳐짐(모달 아님) · 틀린 번호는 열리지 않음
 (c) 맞는 번호 → 같은 자리에서 금액이 바로 표시
 (d) 새로고침 → 다시 잠김
 + 입력칸 밖을 누르면 조용히 잠금 화면으로 복귀 · 높이 흔들림 없음 · 360px 넘침 없음
 + 비번 미설정 계정: 카드 안에서 4~8자리 정하기(한 번 더 확인) → 저장 즉시 열림
 + 해시(SHA-256)만 저장 · 평문 없음 · 콘솔 에러 0 · 운영 Supabase 쓰기 0(모든 요청 가짜 응답)
"""
import asyncio, functools, hashlib, http.server, json, os, re, sys, threading
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
def _launch_kw():
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--disable-extensions"]}
    if os.path.exists(CHROME):
        kw["executable_path"] = CHROME
    return kw

OUT = "/workspace/downloads/chulgeunwang-v1320"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8820
BASE = f"http://127.0.0.1:{PORT}/index.html"
DATE1, DATE2 = "2026-12-03", "2026-12-04"

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR"}
WKEY = "kakao:7000001"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
WS = [
    {"id": "ws1", "date": DATE1, "name": "1번", "gps": None, "gpsRadius": 150, "pays": PAYS, "ownerKey": "kakao:5228290276"},
    {"id": "ws2", "date": DATE2, "name": "2번", "gps": None, "gpsRadius": 150, "pays": PAYS, "ownerKey": "kakao:5228290276"},
]
TOTAL = 330000      # 150,000 + 180,000
NET = 319110        # 330,000 × 0.967
MONEY = ["150,000", "180,000", "330,000", "319,110", "70,000"]

PASS_A = "2468"
PASS_B = "1357"
HASH_A = hashlib.sha256(("KING_PAYPASS:" + WKEY + ":" + PASS_A).encode()).hexdigest()

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def ws_rows():
    out = []
    for w in WS:
        out.append({"id": w["id"], "owner_key": w["ownerKey"], "name": w["name"], "work_date": w["date"],
                    "lat": None, "lng": None, "gps_radius": w["gpsRadius"], "pay_rates": dict(w["pays"])})
    return out


def att_rows():
    a = {"id": "ws1_01022223333", "ws_id": "ws1", "ws_name": "1번", "worker_key": WKEY,
         "worker_name": "김근무", "worker_phone": "01022223333", "job_type": "일반직", "work_date": DATE1,
         "daily_pay": 150000, "status": "checked_out", "check_in_time": "08:12:03",
         "check_out_time": "17:03:41", "dist_text": "32m"}
    b = {"id": "ws2_01022223333", "ws_id": "ws2", "ws_name": "2번", "worker_key": WKEY,
         "worker_name": "김근무", "worker_phone": "01022223333", "job_type": "특수보직1", "work_date": DATE2,
         "daily_pay": 180000, "status": "checked_in", "check_in_time": "08:20:19",
         "check_out_time": None, "dist_text": "48m"}
    return [a, b]


class FakeDB:
    """Supabase REST 흉내 — 시드만 돌려주고 쓰기는 기록만 한다(운영 DB 보호)."""

    def __init__(self, pass_hash=""):
        self.ws, self.att = ws_rows(), att_rows()
        self.pass_hash = pass_hash
        self.posts, self.deletes, self.gets = [], [], []

    async def handle(self, route):
        req = route.request
        url = req.url
        if req.method == "GET":
            self.gets.append(url)
            if "king_workspaces" in url:
                body = json.dumps(self.ws, ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(self.att, ensure_ascii=False)
            elif "king_users" in url:
                u = dict(WORKER)
                if self.pass_hash:
                    u["payHidePassHash"] = self.pass_hash
                body = json.dumps([{"user_key": WKEY, "name": u.get("name"), "phone": u.get("phone"),
                                    "role": u.get("role"), "is_master": False, "profile": u}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            self.deletes.append(url)
            return await route.fulfill(status=204, body="")
        if req.method in ("POST", "PATCH"):
            self.posts.append(req.post_data or "")
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        return await route.fulfill(status=200, content_type="application/json", body="[]")

    def all_text(self):
        return "\n".join(self.posts)


async def boot(b, db, user=None, pass_map=None, width=360, height=800):
    ctx = await b.new_context(viewport={"width": width, "height": height}, locale="ko-KR")
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")

    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("requestfailed", lambda r: errs.append("reqfail:" + r.url + " " + str(r.failure)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang','ko');")
    if pass_map:
        init += "localStorage.setItem('king_pay_pass',%s);" % json.dumps(json.dumps(pass_map))
    if user is not None:
        init += ("if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);"
                 % json.dumps(json.dumps(user, ensure_ascii=False)))
    await pg.add_init_script(init)
    await pg.goto(BASE, wait_until="domcontentloaded", timeout=45000)
    await pg.wait_for_timeout(2500)
    return ctx, pg, errs


STATE = """() => {
  const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const disp = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display : null; };
  const h = id => { const e = document.getElementById(id); return e ? Math.round(e.getBoundingClientRect().height) : null; };
  const m = document.getElementById('payPassModal');
  const worker = document.getElementById('screenWorker');
  return {
    panel: disp('payLockPanel'), body: disp('payCalcBody'), view: disp('payLockView'), pad: disp('payPad'),
    lockAmt: txt('payLockAmt'), lockSub: txt('payLockSub'), viewBtn: txt('payViewBtn'),
    padLabel: txt('payPadLabel'), padOk: txt('payPadOk'), padErr: txt('payPadErr'),
    padValue: (document.getElementById('payPadInput') || {}).value,
    calcTotal: txt('calcTotalPay'), calcNet: txt('calcNetPay'), site: txt('workerSiteCalc'),
    modalOpen: !!(m && m.classList.contains('open')),
    cardH: h('workerPayCard'), panelH: h('payLockPanel'),
    docW: document.documentElement.scrollWidth,
    workerText: worker ? worker.innerText : '', workerHtml: worker ? worker.innerHTML : '',
    bodyText: document.body.innerText
  };
}"""


async def shot(pg, path, full=False):
    """스크린샷을 파일로 쓴다 — playwright 의 기본 executor 스레드 생성에 기대지 않는다"""
    data = await pg.screenshot(full_page=full)
    with open(path, "wb") as f:
        f.write(data)


def leaked(txt):
    return [m for m in MONEY if m in (txt or "")]


async def main():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    httpd = http.server.HTTPServer(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    await asyncio.sleep(0.6)
    try:
        async with async_playwright() as p:
            # ══ A. 잠금 상태 ════════════════════════════════════════════
            print("[A] 잠금 상태 — 카드에 자물쇠 · 금액은 DOM에도 없음")
            br = await p.chromium.launch(**_launch_kw())
            db = FakeDB(pass_hash=HASH_A)
            ctx, pg, errs = await boot(br, db, user=WORKER, pass_map={WKEY: HASH_A})
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(1000)
            s = await pg.evaluate(STATE)
            print("   A", json.dumps({k: s[k] for k in ("panel", "body", "lockAmt", "lockSub", "viewBtn", "calcTotal", "cardH")}, ensure_ascii=False))
            check("잠금 패널 표시", s["panel"] == "flex", s["panel"])
            check("금액 영역 숨김", s["body"] == "none", s["body"])
            check("가린 금액 표기 ●●●,●●● 원", s["lockAmt"] == "●●●,●●● 원", s["lockAmt"])
            check("🔒 급여 보기 버튼", s["viewBtn"] == "🔒 급여 보기", s["viewBtn"])
            check("월 표기 유지(2026년 12월)", s["lockSub"] == "2026년 12월 총 예상 급여", s["lockSub"])
            check("잠금 상태 실제 금액 없음(화면 텍스트)", not leaked(s["workerText"]), leaked(s["workerText"]))
            check("잠금 상태 실제 금액 없음(DOM)", not leaked(s["workerHtml"]), leaked(s["workerHtml"]))
            check("잠금 상태 총액도 가림", s["calcTotal"] == "***원", s["calcTotal"])
            check("360px 넘침 없음", s["docW"] <= 360, s["docW"])
            check("모달 없음(잠금)", s["modalOpen"] is False, s["modalOpen"])
            await shot(pg, f"{OUT}/01-locked-worker.png")
            await pg.evaluate("() => document.getElementById('workerPayCard').scrollIntoView({ block: 'center' })")
            await pg.wait_for_timeout(400)
            await shot(pg, f"{OUT}/01-locked-paycard.png")

            # ══ B. 카드 안에서 입력칸 펼침 · 틀린 번호 ══════════════════
            print("[B] 🔒 급여 보기 → 카드 안 비번 칸 · 틀린 번호는 안 열림")
            h_before = s["cardH"]
            await pg.click("#payViewBtn")
            await pg.wait_for_timeout(400)
            b1 = await pg.evaluate(STATE)
            print("   B", json.dumps({k: b1[k] for k in ("panel", "view", "pad", "padLabel", "padOk", "cardH", "modalOpen")}, ensure_ascii=False))
            check("같은 자리에 비번 칸 펼침", b1["pad"] == "flex", b1["pad"])
            check("잠금 화면은 그 자리에서 접힘", b1["view"] == "none", b1["view"])
            check("모달 뜨지 않음", b1["modalOpen"] is False, b1["modalOpen"])
            check("비번 안내 문구", b1["padLabel"] == "비밀번호 4~8자리", b1["padLabel"])
            check("버튼 = 열기(닫기/취소 아님)", b1["padOk"] == "열기", b1["padOk"])
            check("카드 높이 흔들림 12px 이내", abs(b1["cardH"] - h_before) <= 12, (h_before, b1["cardH"]))
            check("입력 중에도 금액 없음", not leaked(b1["workerHtml"]), leaked(b1["workerHtml"]))
            await shot(pg, f"{OUT}/02-pad-open.png")

            await pg.fill("#payPadInput", "1111")
            await pg.click("#payPadOk")
            await pg.wait_for_timeout(400)
            b2 = await pg.evaluate(STATE)
            print("   B-WRONG", json.dumps({k: b2[k] for k in ("padErr", "padValue", "calcTotal", "modalOpen")}, ensure_ascii=False))
            check("틀린 번호 안내 + 남은 시도", b2["padErr"] == "비밀번호가 맞지 않아요. 금액은 계속 가려져 있어요. (남은 시도 4번)", b2["padErr"])
            check("틀리면 입력칸 비움", b2["padValue"] == "", b2["padValue"])
            check("틀리면 금액 계속 가림", b2["calcTotal"] == "***원", b2["calcTotal"])
            check("틀린 뒤에도 실금액 없음", not leaked(b2["workerHtml"]), leaked(b2["workerHtml"]))
            await shot(pg, f"{OUT}/03-wrong-pass.png")

            # ══ C. 맞는 번호 → 같은 자리에서 금액 ═════════════════════════
            print("[C] 맞는 번호 → 같은 자리에서 금액 표시")
            await pg.fill("#payPadInput", PASS_A)
            await pg.click("#payPadOk")
            await pg.wait_for_timeout(800)
            c = await pg.evaluate(STATE)
            print("   C", json.dumps({k: c[k] for k in ("panel", "body", "pad", "calcTotal", "calcNet", "site", "modalOpen")}, ensure_ascii=False))
            check("열리면 잠금 패널 사라짐", c["panel"] == "none", c["panel"])
            check("금액 영역 표시", c["body"] == "block", c["body"])
            check("입력칸 자동으로 접힘", c["pad"] == "none", c["pad"])
            check("총 예상 급여 표시", c["calcTotal"] == "330,000원", c["calcTotal"])
            check("실수령 표시", c["calcNet"] == "3.3% 공제 후 예상 실수령: 319,110원", c["calcNet"])
            check("사업장별 합계 표시", "1일 × 150,000원" in (c["site"] or "") and "180,000원" in (c["site"] or ""), c["site"])
            check("열림도 모달 없음", c["modalOpen"] is False, c["modalOpen"])
            check("열린 뒤 360px 넘침 없음", c["docW"] <= 360, c["docW"])
            await pg.evaluate("() => document.getElementById('workerPayCard').scrollIntoView({ block: 'center' })")
            await pg.wait_for_timeout(400)
            await shot(pg, f"{OUT}/04-unlocked-paycard.png")
            await shot(pg, f"{OUT}/04-unlocked-worker-full.png", full=True)

            # ══ D. 다시 잠금(상단 🔒) → 카드도 같이 잠김 ═════════════════
            print("[D] 상단 🔒 → 카드도 즉시 잠금")
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(500)
            d = await pg.evaluate(STATE)
            check("재잠금 → 패널 복귀", d["panel"] == "flex" and d["body"] == "none", (d["panel"], d["body"]))
            check("재잠금 → 금액 가림", d["calcTotal"] == "***원", d["calcTotal"])
            check("재잠금 → DOM 실금액 없음", not leaked(d["workerHtml"]), leaked(d["workerHtml"]))

            # ══ E. 입력칸 밖을 누르면 조용히 복귀(모달 없음) ═══════════════
            print("[E] 입력칸 밖 클릭 → 조용히 잠금 화면")
            await pg.click("#payViewBtn")
            await pg.wait_for_timeout(300)
            await pg.click("#heroTitle")
            await pg.wait_for_timeout(300)
            e = await pg.evaluate(STATE)
            check("밖 클릭 → 입력칸 닫힘", e["pad"] == "none", e["pad"])
            check("밖 클릭 → 잠금 화면 복귀", e["view"] == "flex" and e["panel"] == "flex", (e["view"], e["panel"]))
            check("밖 클릭 → 모달 없음", e["modalOpen"] is False, e["modalOpen"])

            # ══ F. 새로고침 → 다시 잠김 ══════════════════════════════════
            print("[F] 새로고침 → 다시 잠김")
            try:
                await pg.reload(wait_until="domcontentloaded", timeout=25000)
            except Exception:
                await pg.goto(BASE, wait_until="domcontentloaded", timeout=25000)
            await pg.wait_for_timeout(2500)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(900)
            f = await pg.evaluate(STATE)
            print("   F", json.dumps({k: f[k] for k in ("panel", "body", "lockAmt", "calcTotal")}, ensure_ascii=False))
            check("새로고침 후 잠금", f["panel"] == "flex" and f["body"] == "none", (f["panel"], f["body"]))
            check("새로고침 후 금액 가림", f["calcTotal"] == "***원", f["calcTotal"])
            check("새로고침 후 DOM 실금액 없음", not leaked(f["workerHtml"]), leaked(f["workerHtml"]))
            # 새로고침 순간 끊긴 정적 파일 요청(reqfail / Failed to load resource)은 앱 오류가 아니다
            hard = [e for e in errs if not e.startswith("reqfail:") and "Failed to load resource" not in e]
            print("   A~F reqfail(무시):", [e for e in errs if e not in hard][:3])
            check("콘솔 에러 0(A~F)", len(hard) == 0, hard[:3])
            # 첫 동기화 때 계정 저장(POST king_users)은 정상 — 출석·현장 쓰기가 없고 평문 비번이 없으면 된다
            check("현장·출석 DB 쓰기 0", not any(("king_attendance" in b) or ("king_workspaces" in b) for b in db.posts), db.posts[:2])
            check("DB 요청 본문에 평문 비번 없음(A)", PASS_A not in db.all_text(), "plaintext")
            await ctx.close()

            # ══ G. 비번 미설정 → 카드 안에서 첫 설정 ══════════════════════
            print("[G] 비번 미설정 → 카드 안에서 4~8자리 정하기")
            db2 = FakeDB(pass_hash="")
            ctx2, pg2, errs2 = await boot(br, db2, user=WORKER)
            await pg2.evaluate("() => openRole('worker')")
            await pg2.wait_for_timeout(900)
            await pg2.click("#payViewBtn")
            await pg2.wait_for_timeout(400)
            g0 = await pg2.evaluate(STATE)
            check("미설정 → 정하기 안내", g0["padLabel"] == "처음 한 번, 비밀번호 4~8자리를 정해 주세요", g0["padLabel"])
            check("미설정 → 버튼 다음", g0["padOk"] == "다음", g0["padOk"])
            check("미설정 → 모달 없음", g0["modalOpen"] is False, g0["modalOpen"])

            await pg2.fill("#payPadInput", "123")
            await pg2.click("#payPadOk")
            await pg2.wait_for_timeout(300)
            g1 = await pg2.evaluate(STATE)
            check("3자리 거부 안내", g1["padErr"] == "비밀번호는 4~8자리 숫자로 정해 주세요.", g1["padErr"])
            check("3자리에서는 저장 안 됨", await pg2.evaluate("() => !localStorage.getItem('king_pay_pass')") is True)

            await pg2.fill("#payPadInput", PASS_B)
            await pg2.click("#payPadOk")
            await pg2.wait_for_timeout(300)
            g2 = await pg2.evaluate(STATE)
            check("두 번째 입력 안내", g2["padLabel"] == "한 번 더 입력해 주세요", g2["padLabel"])
            check("두 번째 버튼 = 저장", g2["padOk"] == "저장", g2["padOk"])
            await pg2.fill("#payPadInput", PASS_A)
            await pg2.click("#payPadOk")
            await pg2.wait_for_timeout(300)
            g3 = await pg2.evaluate(STATE)
            check("두 번 불일치 안내", g3["padErr"] == "두 번 입력한 비밀번호가 서로 달라요.", g3["padErr"])
            check("불일치 → 처음 단계로", g3["padLabel"] == "처음 한 번, 비밀번호 4~8자리를 정해 주세요", g3["padLabel"])

            await pg2.fill("#payPadInput", PASS_B)
            await pg2.click("#payPadOk")
            await pg2.wait_for_timeout(250)
            await pg2.fill("#payPadInput", PASS_B)
            await pg2.click("#payPadOk")
            await pg2.wait_for_timeout(900)
            g4 = await pg2.evaluate(STATE)
            st = await pg2.evaluate("""() => ({
              hash: (JSON.parse(localStorage.getItem('king_user')||'{}')).payHidePassHash || '',
              map: localStorage.getItem('king_pay_pass') || '',
              dump: JSON.stringify(localStorage),
              sess: JSON.stringify(sessionStorage)
            })""")
            check("저장 즉시 열림", g4["body"] == "block" and g4["calcTotal"] == "330,000원", (g4["body"], g4["calcTotal"]))
            want = hashlib.sha256(("KING_PAYPASS:" + WKEY + ":" + PASS_B).encode()).hexdigest()
            check("해시 SHA-256 64자리 저장", st["hash"] == want, st["hash"][:16])
            check("기기 저장소에 해시 보관", want in st["map"], st["map"][:40])
            check("평문 비번 localStorage에 없음", PASS_B not in st["dump"], "plaintext")
            check("해제 플래그 sessionStorage에 없음", "unlock" not in st["sess"].lower() and PASS_B not in st["sess"], st["sess"][:60])
            check("DB에 해시만 전송", want in db2.all_text() and PASS_B not in db2.all_text(), db2.all_text()[:120])
            check("카드 설정 중 모달 없음", g4["modalOpen"] is False, g4["modalOpen"])
            hard2 = [e for e in errs2 if not e.startswith("reqfail:") and "Failed to load resource" not in e]
            check("콘솔 에러 0(G)", len(hard2) == 0, hard2[:3])
            await shot(pg2, f"{OUT}/05-setup-opened.png")
            await ctx2.close()
            await br.close()

            print()
            if fails:
                print(f"FAILED {len(fails)}: " + ", ".join(fails))
                sys.exit(1)
            print(f"ALL PASSED · screenshots → {OUT}")
    finally:
        try:
            httpd.shutdown()
        except Exception:
            pass


asyncio.run(main())

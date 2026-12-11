"""v1.3.18 — 금액 숨기기(기본 잠금 · 비밀번호 해제) + 근무자 화면 전 금액 마스킹 검증.

- 앱을 열면 **항상 기본 잠금**: 홈 캐릭터 카드(누적·다음 레벨)·근무자 급여 계산기·사업장별 누적·
  출근 등록 일당·인증서 누적·직종 선택 일당이 모두 `***원`(다른 언어 `*** KRW`)
- 새로고침하면 다시 잠김(해제 상태는 페이지 메모리에만)
- 비번 미설정 + 🔒 클릭 → 설정 모달(새 비번 + 확인) → 저장 즉시 해제
- 비번 설정 + 🔒 클릭 → 입력 모달 → 틀리면 계속 가림 · 맞으면 해제
- 🔓 상태에서 다시 클릭 → 비밀번호 없이 즉시 잠금
- ⚙ 설정 → 💰 금액 숨기기 비밀번호: 설정/변경(지금 비번 확인 또는 재설정)
- 해시(SHA-256)만 저장: king_user.payHidePassHash + localStorage king_pay_pass + king_users.profile jsonb
- 10개 언어 · 360px 한 줄 헤더([화면명][🔒 숨김][💾 저장][⚙ 설정]) 넘침/겹침 없음
- 관리자 화면·설정 화면에서는 상단 버튼 숨김 · 콘솔 에러 0 · 운영 Supabase 쓰기 0(모든 요청 가짜 응답)
"""
import asyncio, json, os, re, subprocess, sys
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

OUT = "/workspace/downloads/chulgeunwang-v1316"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8817
BASE = f"http://127.0.0.1:{PORT}/index.html"
DATE1, DATE2 = "2026-12-03", "2026-12-04"

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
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
REM = 70000         # 400,000 - 330,000

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
PP_KEYS = ["pay.hide", "pay.show", "pay.unlock_title", "pay.relock_title", "pay.locked_toast",
           "pp.unlock_title", "pp.unlock_desc", "pp.setup_title", "pp.setup_desc", "pp.change_title",
           "pp.change_desc", "pp.cur", "pp.new", "pp.confirm", "pp.pass", "pp.open", "pp.save",
           "pp.err_len", "pp.err_match", "pp.err_cur", "pp.err_wrong", "pp.err_wrong_many", "pp.err_save",
           "pp.unlocked", "pp.saved", "pp.saved_open", "set.paypass", "set.paypass_note",
           "set.paypass_on", "set.paypass_off", "help.set.paypass"]

PASS_A = "2468"
PASS_B = "8642"
PASS_C = "9753"

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def ws_rows():
    out = []
    for w in WS:
        rates = dict(w["pays"])
        out.append({"id": w["id"], "owner_key": w["ownerKey"], "name": w["name"], "work_date": w["date"],
                    "lat": None, "lng": None, "gps_radius": w["gpsRadius"], "pay_rates": rates})
    return out


def att_rows(worker_key=WKEY, worker_phone="01022223333"):
    a = {"id": "ws1_01022223333", "ws_id": "ws1", "ws_name": "1번", "worker_key": worker_key,
         "worker_name": "김근무", "worker_phone": worker_phone, "job_type": "일반직", "work_date": DATE1,
         "daily_pay": 150000, "status": "checked_out", "check_in_time": "08:12:03",
         "check_out_time": "17:03:41", "dist_text": "32m"}
    b = {"id": "ws2_01022223333", "ws_id": "ws2", "ws_name": "2번", "worker_key": worker_key,
         "worker_name": "김근무", "worker_phone": worker_phone, "job_type": "특수보직1", "work_date": DATE2,
         "daily_pay": 180000, "status": "checked_in", "check_in_time": "08:20:19",
         "check_out_time": None, "dist_text": "48m"}
    return [a, b]


PASS_HOLDER = {}


class FakeDB:
    """Supabase REST 흉내 — 시드만 돌려주고 쓰기는 기록만 한다(운영 DB 보호)."""

    def __init__(self, user=None, with_pass=False, pwhash=""):
        self.ws = ws_rows()
        self.att = att_rows()
        self.user = user or WORKER
        self.with_pass = with_pass
        self.pwhash = pwhash
        self.posts, self.deletes, self.gets, self.urls = [], [], [], []

    async def handle(self, route):
        req = route.request
        url = req.url
        self.urls.append(url)
        if req.method == "GET":
            self.gets.append(url)
            if "king_workspaces" in url:
                body = json.dumps(self.ws, ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(self.att, ensure_ascii=False)
            elif "king_users" in url:
                u = dict(self.user)
                if self.with_pass:
                    u["payHidePassHash"] = self.pwhash or PASS_HOLDER.get("h", "")
                body = json.dumps([{"user_key": WKEY, "name": u.get("name"), "phone": u.get("phone"),
                                    "role": u.get("role"), "is_master": False, "profile": u}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            self.deletes.append({"url": url})
            return await route.fulfill(status=204, body="")
        if req.method in ("POST", "PATCH"):
            self.posts.append({"m": req.method, "url": url, "body": req.post_data or ""})
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        return await route.fulfill(status=200, content_type="application/json", body="[]")

    def all_text(self):
        return "\n".join(p["body"] for p in self.posts)


async def boot(p, db, lang="ko", user=None, width=360, height=800):
    b = await p.chromium.launch(**_launch_kw())
    ctx = await b.new_context(viewport={"width": width, "height": height}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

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
        # 새로고침(reload)에서도 이 기기의 최신 계정 정보를 덮어쓰지 않는다
        init += ("if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);"
                 % json.dumps(json.dumps(user, ensure_ascii=False)))
    await pg.add_init_script(init)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1800)
    return b, pg, errs


STATE = """() => {
  const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), right: +r.right.toFixed(1),
            cx: +(r.x + r.width / 2).toFixed(1), cy: +(r.y + r.height / 2).toFixed(1)}; };
  const btn = document.getElementById('payLockBtn');
  const worker = document.getElementById('screenWorker');
  const home = document.getElementById('screenHome');
  return {
    lockText: btn ? btn.textContent.trim() : null,
    lockShown: btn ? getComputedStyle(btn).display !== 'none' : false,
    lockBox: box(btn), saveBox: box(document.getElementById('saveInfoBtn')),
    setBox: box(document.getElementById('settingsBtn')), titleBox: box(document.getElementById('heroTitle')),
    lockNext: btn && btn.nextElementSibling ? btn.nextElementSibling.id : null,
    homeEarned: txt('homeCharEarned'), homeNext: txt('homeCharNext'),
    wEarned: txt('wCharEarned'), wNext: txt('wCharNext'),
    calcTotal: txt('calcTotalPay'), calcNet: txt('calcNetPay'),
    site: txt('workerSiteCalc'), pre: txt('preRegList'), logs: txt('myLogList'),
    cert: txt('certInfo'),
    homeText: home ? home.innerText : '', workerText: worker ? worker.innerText : '',
    workerHtml: worker ? worker.innerHTML : '', homeHtml: home ? home.innerHTML : '',
    docW: document.documentElement.scrollWidth,
    bodyText: document.body.innerText
  };
}"""

PP = """() => {
  const m = document.getElementById('payPassModal');
  const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const disp = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display : null; };
  return {
    open: !!(m && m.classList.contains('open')),
    title: txt('ppTitle'), desc: txt('ppDesc'),
    curBox: disp('ppCurBox'), newBox: disp('ppNewBox'), unlockBox: disp('ppUnlockBox'),
    curLabel: txt('ppCurLabel'), newLabel: txt('ppNewLabel'), confirmLabel: txt('ppConfirmLabel'),
    passLabel: txt('ppPassLabel'), save: txt('ppSaveBtn'), cancel: txt('ppCancel'), err: txt('ppErr'),
    passValue: (document.getElementById('ppPass') || {}).value,
    docW: document.documentElement.scrollWidth,
    cardW: m ? Math.round(m.querySelector('.modal-card').getBoundingClientRect().width) : null
  };
}"""

MONEY = ["150,000", "180,000", "330,000", "319,110", "70,000"]


def leaked(txt):
    return [m for m in MONEY if m in (txt or "")]


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. 기본 잠금 ═════════════════════════════════════════════
            print("[A] 기본 잠금 — 근무자 화면 전 금액 마스킹")
            db = FakeDB()
            b, pg, errs = await boot(p, db, user=WORKER)
            s = await pg.evaluate(STATE)
            print("   A", json.dumps({k: s[k] for k in ("lockText", "lockShown", "homeEarned", "homeNext", "docW")}, ensure_ascii=False))
            check("로그인 직후 상단 금액 버튼 표시", s["lockShown"] is True, s["lockShown"])
            check("기본 상태 라벨 = 🔒 숨김", s["lockText"] == "🔒 숨김", s["lockText"])
            check("버튼은 💾 저장 버튼 바로 왼쪽", s["lockNext"] == "saveInfoBtn", s["lockNext"])
            check("홈 캐릭터 누적 금액 가림", s["homeEarned"] == "누적 ***원 · 1단계", s["homeEarned"])
            check("홈 다음 레벨 금액 가림", s["homeNext"] == "다음 레벨까지 ***원", s["homeNext"])
            check("단계·레벨 표기는 유지", "1단계" in (s["homeEarned"] or ""), s["homeEarned"])
            check("잠금 상태 홈 화면에 실제 금액 없음", not leaked(s["homeText"]), leaked(s["homeText"]))
            check("잠금 상태 홈 HTML 에도 금액 없음", not leaked(s["homeHtml"]), leaked(s["homeHtml"]))
            # 360px 한 줄 배치
            check("360px 문서 넘침 없음", s["docW"] <= 360, s["docW"])
            check("제목-금액버튼 겹침 없음", s["titleBox"]["right"] <= s["lockBox"]["x"] + 0.5, (s["titleBox"], s["lockBox"]))
            check("금액버튼-저장버튼 겹침 없음", s["lockBox"]["right"] <= s["saveBox"]["x"] + 0.5, (s["lockBox"], s["saveBox"]))
            check("금액·저장·설정 같은 줄(세로 중심 1.5px 이내)",
                  abs(s["lockBox"]["cy"] - s["saveBox"]["cy"]) <= 1.5 and abs(s["saveBox"]["cy"] - s["setBox"]["cy"]) <= 1.5,
                  (s["lockBox"]["cy"], s["saveBox"]["cy"], s["setBox"]["cy"]))
            await pg.screenshot(path=f"{OUT}/01-locked-home.png")

            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(1200)
            w = await pg.evaluate(STATE)
            print("   A-WORKER", json.dumps({k: w[k] for k in ("calcTotal", "calcNet", "lockText")}, ensure_ascii=False))
            check("급여 계산기 총액 가림", w["calcTotal"] == "***원", w["calcTotal"])
            check("실수령 금액 가림", w["calcNet"] == "3.3% 공제 후 예상 실수령: ***원", w["calcNet"])
            check("사업장별 일수×일당 가림", (w["site"] or "").count("***원") >= 4, w["site"])
            check("출근 등록 일당 가림", "일당 ***원" in (w["pre"] or ""), w["pre"])
            check("잠금 상태 근무자 화면에 실제 금액 없음", not leaked(w["workerText"]), leaked(w["workerText"]))
            check("잠금 상태 근무자 HTML 에도 금액 없음", not leaked(w["workerHtml"]), leaked(w["workerHtml"]))
            check("내 출퇴근 기록에는 금액 미표시", "원" not in (w["logs"] or ""), w["logs"])
            await pg.screenshot(path=f"{OUT}/02-locked-worker.png", full_page=True)

            await pg.evaluate("() => openCert99()")
            await pg.wait_for_timeout(400)
            c = await pg.evaluate(STATE)
            check("인증서 누적 금액 가림", "누적 ***원" in (c["cert"] or ""), c["cert"])
            check("인증서에 실제 금액 없음", not leaked(c["cert"]), leaked(c["cert"]))
            await pg.screenshot(path=f"{OUT}/03-locked-cert.png")
            await pg.evaluate("() => document.getElementById('certModal').classList.remove('open')")

            # 잠금 상태 직종 선택 모달
            job = await pg.evaluate("""async () => {
              window.__parsed = {wsId:'ws1', date:'2026-12-10', name:'1번', gps:null, spPinHash:'', pays:{'일반직':150000,'특수보직1':180000,'특수보직2':220000}};
              askJobType(window.__parsed);
              await new Promise(r => setTimeout(r, 200));
              return [...document.querySelectorAll('#askChoices .ask-choice')].map(b => b.textContent.trim());
            }""")
            print("   A-JOB", job)
            check("직종 선택 일당 가림(특수보직 단가 포함)", all("***원" in x for x in job) and not any(leaked(x) for x in job), job)
            await pg.screenshot(path=f"{OUT}/04-locked-jobtype.png")
            await pg.evaluate("() => document.getElementById('askCancel').click()")
            await pg.wait_for_timeout(200)

            # ══ B. 비번 미설정 → 설정 후 즉시 해제 ═══════════════════════
            print("[B] 비번 미설정 + 🔒 → 설정 모달 · 유효성 · 저장")
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(500)
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(500)
            m0 = await pg.evaluate(PP)
            print("   B", json.dumps({k: m0[k] for k in ("open", "title", "newBox", "unlockBox", "curBox", "save")}, ensure_ascii=False))
            check("비번 미설정 → 설정 모달 열림", m0["open"] is True, m0["open"])
            check("설정 모달 제목", m0["title"] == "🔒 금액 숨기기 비밀번호 설정", m0["title"])
            check("설정 안내 문구", "비밀번호를 먼저 설정해 주세요" in (m0["desc"] or ""), m0["desc"])
            check("새 비번·확인 입력칸 표시", m0["newBox"] == "block", m0["newBox"])
            check("해제용 입력칸 숨김", m0["unlockBox"] == "none", m0["unlockBox"])
            check("지금 비번 칸 숨김(미설정)", m0["curBox"] == "none", m0["curBox"])
            check("설정 모달 버튼 = 저장", m0["save"] == "저장", m0["save"])
            check("설정 모달 360px 넘침 없음", m0["docW"] <= 362 and m0["cardW"] <= 340, (m0["docW"], m0["cardW"]))
            await pg.screenshot(path=f"{OUT}/05-setup-modal.png")

            await pg.fill("#ppNew", "123")
            await pg.fill("#ppConfirm", "123")
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(300)
            m1 = await pg.evaluate(PP)
            no_hash = await pg.evaluate("() => !(JSON.parse(localStorage.getItem('king_user')||'{}')).payHidePassHash")
            check("3자리 거부 + 안내", m1["err"] == "비밀번호는 4~8자리 숫자로 정해 주세요.", m1["err"])
            check("길이 오류 시 해시 저장 안 됨", no_hash is True, no_hash)

            await pg.fill("#ppNew", PASS_A)
            await pg.fill("#ppConfirm", "1357")
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(300)
            m2 = await pg.evaluate(PP)
            check("두 번 입력 불일치 안내", m2["err"] == "두 번 입력한 비밀번호가 서로 달라요.", m2["err"])

            await pg.fill("#ppConfirm", PASS_A)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(900)
            u = await pg.evaluate(STATE)
            st = await pg.evaluate("""() => ({
              hash: (JSON.parse(localStorage.getItem('king_user')||'{}')).payHidePassHash || '',
              map: localStorage.getItem('king_pay_pass') || '',
              dump: JSON.stringify(localStorage),
              sess: JSON.stringify(sessionStorage),
              state: (document.getElementById('payPassState')||{}).textContent.trim()
            })""")
            PASS_HOLDER["h"] = st["hash"]
            print("   B-UNLOCK", json.dumps({k: u[k] for k in ("lockText", "wEarned", "wNext", "calcTotal", "calcNet")}, ensure_ascii=False))
            check("저장 즉시 해제(🔓 표시)", u["lockText"] == "🔓 표시", u["lockText"])
            check("해제 후 누적 금액 표시", u["wEarned"] == "누적 330,000원 · 1단계", u["wEarned"])
            check("해제 후 다음 레벨 금액 표시", u["wNext"] == "다음 레벨까지 70,000원", u["wNext"])
            check("해제 후 계산기 총액", u["calcTotal"] == "330,000원", u["calcTotal"])
            check("해제 후 실수령", u["calcNet"] == "3.3% 공제 후 예상 실수령: 319,110원", u["calcNet"])
            check("해제 후 사업장별 합계", "1일 × 150,000원" in (u["site"] or "") and "180,000원" in (u["site"] or ""), u["site"])
            check("해제 후 출근 등록 일당", "일당 150,000원" in (u["pre"] or ""), u["pre"])
            check("해시는 SHA-256 64자리", bool(re.fullmatch(r"[0-9a-f]{64}", st["hash"])), st["hash"][:16])
            check("기기 저장소에 해시 보관(king_pay_pass)", PASS_HOLDER["h"] in st["map"], st["map"][:40])
            check("평문 비번은 localStorage 어디에도 없음", PASS_A not in st["dump"], "plaintext found")
            check("sessionStorage 에 해제 플래그 없음", "unlock" not in st["sess"].lower() and PASS_A not in st["sess"], st["sess"][:60])
            posted = db.all_text()
            check("DB 요청에 payHidePassHash 포함", PASS_HOLDER["h"] in posted, posted[:120])
            check("DB 요청 본문에 평문 비번 없음", PASS_A not in posted, "plaintext in POST")
            await pg.screenshot(path=f"{OUT}/06-unlocked-worker.png", full_page=True)

            # ══ C. 다시 잠금(비번 없이 즉시) ════════════════════════════
            print("[C] 🔓 상태에서 다시 클릭 → 즉시 잠금")
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(500)
            c1 = await pg.evaluate(STATE)
            c2 = await pg.evaluate(PP)
            check("다시 클릭하면 모달 없이 즉시 잠금", c2["open"] is False and c1["lockText"] == "🔒 숨김", (c2["open"], c1["lockText"]))
            check("재잠금 시 총액 다시 가림", c1["calcTotal"] == "***원", c1["calcTotal"])
            check("재잠금 시 실제 금액 없음", not leaked(c1["workerText"]), leaked(c1["workerText"]))
            await pg.screenshot(path=f"{OUT}/07-relocked.png")

            # ══ D. 비번 입력 → 오입력 차단 → 해제 ═══════════════════════
            print("[D] 비번 설정 상태 + 🔒 → 입력 모달")
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(500)
            d0 = await pg.evaluate(PP)
            print("   D", json.dumps({k: d0[k] for k in ("open", "title", "unlockBox", "newBox", "save")}, ensure_ascii=False))
            check("해제 모달 열림", d0["open"] is True, d0["open"])
            check("해제 모달 제목", d0["title"] == "🔒 금액 보기", d0["title"])
            check("해제 모달은 비번 한 칸", d0["unlockBox"] == "block" and d0["newBox"] == "none", (d0["unlockBox"], d0["newBox"]))
            check("해제 모달 버튼 = 열기", d0["save"] == "열기", d0["save"])
            await pg.screenshot(path=f"{OUT}/08-unlock-modal.png")

            await pg.fill("#ppPass", "1111")
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(400)
            d1 = await pg.evaluate(PP)
            d1s = await pg.evaluate(STATE)
            check("오입력 안내(남은 시도)", d1["err"] == "비밀번호가 맞지 않아요. 금액은 계속 가려져 있어요. (남은 시도 4번)", d1["err"])
            check("오입력 시 입력칸 비움", d1["passValue"] == "", d1["passValue"])
            check("오입력 시 금액 계속 가림", d1s["calcTotal"] == "***원" and d1["open"] is True, (d1s["calcTotal"], d1["open"]))
            await pg.screenshot(path=f"{OUT}/09-wrong-pass.png")

            await pg.fill("#ppPass", PASS_A)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(600)
            d2 = await pg.evaluate(STATE)
            check("맞는 비번 → 해제", d2["lockText"] == "🔓 표시" and d2["calcTotal"] == "330,000원", (d2["lockText"], d2["calcTotal"]))

            # ══ E. 열린 인증서도 즉시 마스킹 ════════════════════════════
            print("[E] 인증서 모달 — 잠그면 즉시 가림")
            await pg.evaluate("() => openCert99()")
            await pg.wait_for_timeout(300)
            e1 = await pg.evaluate(STATE)
            await pg.evaluate("() => togglePayHide()")
            await pg.wait_for_timeout(400)
            e2 = await pg.evaluate(STATE)
            check("해제 상태 인증서 금액 표시", "누적 330,000원" in (e1["cert"] or ""), e1["cert"])
            check("잠그면 열린 인증서도 즉시 가림", "누적 ***원" in (e2["cert"] or "") and not leaked(e2["cert"]), e2["cert"])
            await pg.evaluate("() => { document.getElementById('certModal').classList.remove('open'); togglePayHide(); }")
            await pg.wait_for_timeout(500)

            # ══ F. 새로고침 → 기본 잠금 복귀 ═════════════════════════════
            print("[F] 새로고침 후 기본 잠금")
            await pg.reload()
            await pg.wait_for_timeout(1800)
            f1 = await pg.evaluate(STATE)
            check("새로고침 후 다시 🔒 숨김", f1["lockText"] == "🔒 숨김", f1["lockText"])
            check("새로고침 후 금액 가림", f1["homeEarned"] == "누적 ***원 · 1단계", f1["homeEarned"])
            check("새로고침 후 실제 금액 없음", not leaked(f1["homeText"]), leaked(f1["homeText"]))
            await pg.screenshot(path=f"{OUT}/10-after-reload.png")

            # ══ G. 설정 화면 — 카드·변경(기존 확인) ══════════════════════
            print("[G] ⚙ 설정 — 금액 숨기기 비밀번호 카드")
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(600)
            g0 = await pg.evaluate("""() => ({
              card: !![...document.querySelectorAll('#screenSettings .card-head h2')].map(h=>h.textContent.trim()).find(x=>x.includes('금액 숨기기 비밀번호')),
              state: (document.getElementById('payPassState')||{}).textContent.trim(),
              btn: (document.getElementById('payPassBtn')||{}).textContent.trim(),
              help: !!document.querySelector('#screenSettings .card-head span[data-help="set.paypass"]'),
              lockBtn: document.getElementById('payLockBtn').style.display,
              foot: (document.querySelector('.settings-foot')||{}).textContent.trim().split('\\n')[0]
            })""")
            print("   G", json.dumps(g0, ensure_ascii=False))
            check("설정에 💰 금액 숨기기 비밀번호 카드", g0["card"] is True, g0["card"])
            check("설정됨 상태 문구", g0["state"] == "✅ 설정됨 · 금액을 볼 때 입력해요", g0["state"])
            check("설정 후 버튼 = 변경하기", g0["btn"] == "변경하기", g0["btn"])
            check("설정 항목 ? 도움말 존재", g0["help"] is True, g0["help"])
            check("설정 화면에서는 상단 금액 버튼 숨김", g0["lockBtn"] == "none", g0["lockBtn"])
            check("설정 하단 버전 v1.3.24", "v1.3.24" in (g0["foot"] or ""), g0["foot"])
            await pg.screenshot(path=f"{OUT}/11-settings-paypass.png", full_page=True)

            await pg.click("#payPassBtn")
            await pg.wait_for_timeout(500)
            g1 = await pg.evaluate(PP)
            check("변경 모달 열림", g1["open"] is True and g1["title"] == "🔒 금액 숨기기 비밀번호 변경", (g1["open"], g1["title"]))
            check("변경 모달에 지금 비번 칸", g1["curBox"] == "block", g1["curBox"])
            check("변경 모달에 새 비번·확인", g1["newBox"] == "block" and g1["unlockBox"] == "none", (g1["newBox"], g1["unlockBox"]))
            await pg.screenshot(path=f"{OUT}/12-change-modal.png")

            # 지금 비번 오입력 → 저장 거부
            await pg.fill("#ppCur", "1111")
            await pg.fill("#ppNew", PASS_B)
            await pg.fill("#ppConfirm", PASS_B)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(500)
            g2 = await pg.evaluate(PP)
            g2h = await pg.evaluate("() => (JSON.parse(localStorage.getItem('king_user')||'{}')).payHidePassHash || ''")
            print("   G-HASH", g2h[:16], PASS_HOLDER["h"][:16])
            check("지금 비번 오입력 → 저장 안 함", g2["err"] == "지금 비밀번호가 맞지 않아요. 새 비밀번호도 저장하지 않았어요.", g2["err"])
            check("오입력 시 해시 그대로", g2h == PASS_HOLDER["h"], g2h[:12])

            # 지금 비번 맞게 → 변경
            await pg.fill("#ppCur", PASS_A)
            await pg.fill("#ppNew", PASS_B)
            await pg.fill("#ppConfirm", PASS_B)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(800)
            g3 = await pg.evaluate(PP)
            g3h = await pg.evaluate("() => (JSON.parse(localStorage.getItem('king_user')||'{}')).payHidePassHash || ''")
            check("변경 저장 후 모달 닫힘", g3["open"] is False, g3["open"])
            check("변경 후 해시 교체", bool(g3h) and g3h != PASS_HOLDER["h"], g3h[:12])
            check("변경 후 평문 없음", PASS_B not in (await pg.evaluate("() => JSON.stringify(localStorage)")), "plaintext")
            PASS_HOLDER["h"] = g3h

            # 이전 비번 거부 / 새 비번 통과
            await pg.evaluate("() => closeSettings()")
            await pg.wait_for_timeout(600)
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(400)
            await pg.fill("#ppPass", PASS_A)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(400)
            g4 = await pg.evaluate(PP)
            check("변경 전 비번은 거부", g4["open"] is True and "맞지 않아요" in (g4["err"] or ""), g4["err"])
            await pg.fill("#ppPass", PASS_B)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(500)
            g5 = await pg.evaluate(STATE)
            check("새 비번으로 해제", g5["lockText"] == "🔓 표시", g5["lockText"])
            await pg.evaluate("() => togglePayHide()")
            await pg.wait_for_timeout(300)

            # ══ H. 비번을 잊었을 때 — 지금 칸 비우고 재설정 ══════════════
            print("[H] 설정 — 지금 비번을 모를 때 재설정")
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(500)
            await pg.click("#payPassBtn")
            await pg.wait_for_timeout(400)
            await pg.fill("#ppNew", PASS_C)
            await pg.fill("#ppConfirm", PASS_C)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(800)
            h1 = await pg.evaluate(PP)
            h1h = await pg.evaluate("() => (JSON.parse(localStorage.getItem('king_user')||'{}')).payHidePassHash || ''")
            check("지금 비번 비워도 재설정 저장", h1["open"] is False and bool(h1h) and h1h != PASS_HOLDER["h"], (h1["open"], h1h[:12]))
            PASS_HOLDER["h"] = h1h
            await pg.evaluate("() => closeSettings()")
            await pg.wait_for_timeout(600)
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(400)
            await pg.fill("#ppPass", PASS_C)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(500)
            h2 = await pg.evaluate(STATE)
            check("재설정한 비번으로 해제", h2["lockText"] == "🔓 표시", h2["lockText"])

            # ══ I. 닫기(취소·Esc·배경) — 가림 유지 ══════════════════════
            print("[I] 취소·Esc·배경 클릭 → 잠금 유지")
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(700)
            await pg.evaluate("() => togglePayHide()")
            await pg.wait_for_timeout(400)
            i0 = await pg.evaluate(STATE)
            check("I 시작 상태: 잠금·금액 가림", i0["lockText"] == "🔒 숨김" and i0["calcTotal"] == "***원", (i0["lockText"], i0["calcTotal"]))
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(400)
            await pg.click("#ppCancel")
            await pg.wait_for_timeout(300)
            i1 = await pg.evaluate(PP)
            i1s = await pg.evaluate(STATE)
            check("취소 → 닫히고 잠금 유지", i1["open"] is False and i1s["calcTotal"] == "***원", (i1["open"], i1s["calcTotal"]))
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(400)
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(300)
            i2 = await pg.evaluate(PP)
            i2s = await pg.evaluate(STATE)
            check("Esc → 닫히고 잠금 유지", i2["open"] is False and i2s["calcTotal"] == "***원", (i2["open"], i2s["calcTotal"]))
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(400)
            await pg.mouse.click(10, 10)
            await pg.wait_for_timeout(300)
            i3 = await pg.evaluate(PP)
            i3s = await pg.evaluate(STATE)
            check("배경 클릭 → 닫히고 잠금 유지", i3["open"] is False and i3s["calcTotal"] == "***원", (i3["open"], i3s["calcTotal"]))
            check("A~I 콘솔 에러 0", not errs, errs[:3])
            await b.close()

            # ══ J. 관리자 화면에서는 버튼 숨김 ═══════════════════════════
            print("[J] 관리자 화면 — 상단 버튼 숨김 · 마스터 누적 1억 가림")
            dbm = FakeDB(user=MASTER)
            b, pg, errs_j = await boot(p, dbm, user=MASTER)
            j0 = await pg.evaluate(STATE)
            check("마스터 홈에서도 기본 잠금", j0["homeEarned"] == "누적 ***원 · 15단계", j0["homeEarned"])
            check("마스터 1억 금액 노출 없음", "100,000,000" not in j0["homeText"], j0["homeText"][:60])
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(1200)
            j1 = await pg.evaluate(STATE)
            check("관리자 화면에서는 상단 버튼 숨김", j1["lockShown"] is False, j1["lockShown"])
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(500)
            j2 = await pg.evaluate("() => document.getElementById('payLockBtn').style.display")
            check("설정 화면에서도 숨김", j2 == "none", j2)
            await pg.evaluate("() => closeSettings()")
            await pg.wait_for_timeout(600)
            j3 = await pg.evaluate(STATE)
            check("홈으로 돌아오면 다시 표시", j3["lockShown"] is True, j3["lockShown"])
            check("J 콘솔 에러 0", not errs_j, errs_j[:3])
            await b.close()

            # ══ K. 다른 기기 복원 — king_users.profile.payHidePassHash ═══
            print("[K] 다른 기기 복원 경로")
            dbk = FakeDB(user=WORKER, with_pass=True, pwhash=PASS_HOLDER["h"])
            b, pg, errs_k = await boot(p, dbk, user=WORKER)
            rk = await pg.evaluate("""async () => {
              const prev = await dbLoadUser('kakao:7000001');
              const fromDb = prev ? (prev.payHidePassHash || '') : '';
              if (prev) localStorage.setItem('king_user', JSON.stringify(prev));
              return { fromDb, has: hasPayPass(), mergeKey: verifyLogin.toString().includes('payHidePassHash') };
            }""")
            print("   K", json.dumps({k: (v[:12] if k == "fromDb" else v) for k, v in rk.items()}, ensure_ascii=False))
            check("DB 프로필에 payHidePassHash 보관", bool(re.fullmatch(r"[0-9a-f]{64}", rk["fromDb"] or "")), rk["fromDb"][:12])
            check("복원된 계정 hasPayPass() = true", rk["has"] is True, rk["has"])
            check("로그인 복원 키 목록에 payHidePassHash 포함", rk["mergeKey"] is True, rk["mergeKey"])
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(500)
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(400)
            k1 = await pg.evaluate(PP)
            check("복원 계정 → 해제 모달(설정 안내 아님)", k1["open"] is True and k1["unlockBox"] == "block", (k1["open"], k1["unlockBox"]))
            await pg.fill("#ppPass", PASS_C)
            await pg.click("#ppSaveBtn")
            await pg.wait_for_timeout(500)
            k2 = await pg.evaluate(STATE)
            check("복원 계정에서 그 비번으로 해제", k2["lockText"] == "🔓 표시" and k2["calcTotal"] == "330,000원", (k2["lockText"], k2["calcTotal"]))
            check("K 콘솔 에러 0", not errs_k, errs_k[:3])
            await b.close()

            # ══ L. 10개 언어 ═════════════════════════════════════════════
            print("[L] 10개 언어 · 360px 한 줄")
            dbl = FakeDB(user=WORKER, with_pass=True, pwhash=PASS_HOLDER["h"])
            b, pg, errs_l = await boot(p, dbl, user=dict(WORKER, payHidePassHash=PASS_HOLDER["h"]))
            rows = await pg.evaluate("() => I18N_ROWS")
            bad = [(k, len(rows.get(k) or [])) for k in PP_KEYS
                   if len(rows.get(k) or []) != 10 or any(not str(v).strip() for v in rows[k])]
            check("10개 언어 키 31종 모두 채워짐", not bad, bad)
            same = [k for k in PP_KEYS if all(str(v).strip() == str(rows[k][0]).strip() for v in rows[k][1:])]
            check("언어별 문구가 한국어와 다름(번역됨)", not same, same)
            langlog = {}
            for i, code in enumerate(LANGS):
                await pg.evaluate("(c) => setLang(c)", code)
                await pg.wait_for_timeout(320)
                ls = await pg.evaluate(STATE)
                exp_hide = rows["pay.hide"][i].strip()
                ok_row = (ls["lockText"] == exp_hide)
                ok_fit = (ls["docW"] <= 360 and ls["titleBox"]["right"] <= ls["lockBox"]["x"] + 0.5
                          and ls["lockBox"]["right"] <= ls["saveBox"]["x"] + 0.5
                          and abs(ls["lockBox"]["cy"] - ls["saveBox"]["cy"]) <= 1.5)
                exp_mask = "***원" if code == "ko" else "*** KRW"
                ok_mask = exp_mask in (ls["homeEarned"] or "")
                langlog[code] = {"btn": ls["lockText"], "earned": ls["homeEarned"], "docW": ls["docW"], "fit": ok_fit}
                check(f"  {code}: 버튼 라벨 번역", ok_row, (ls["lockText"], exp_hide))
                check(f"  {code}: 금액 가림 문구", ok_mask, ls["homeEarned"])
                check(f"  {code}: 360px 한 줄 유지", ok_fit, (ls["docW"], ls["titleBox"], ls["lockBox"]))
                if code == "en":
                    await pg.screenshot(path=f"{OUT}/13-lang-en-locked.png")
                if code == "uz":
                    await pg.screenshot(path=f"{OUT}/14-lang-uz-locked.png")
                # 해제 라벨도 확인
                await pg.evaluate("() => { PAY_UNLOCKED = true; paintPayLockBtn(); }")
                await pg.wait_for_timeout(120)
                shown = await pg.evaluate("() => document.getElementById('payLockBtn').textContent.trim()")
                check(f"  {code}: 해제 라벨 번역", shown == rows["pay.show"][i].strip(), (shown, rows["pay.show"][i]))
                await pg.evaluate("() => { PAY_UNLOCKED = false; paintPayLockBtn(); }")
            print("   L", json.dumps(langlog, ensure_ascii=False))

            # 해제 모달 문구 — 언어별
            await pg.evaluate("(c) => setLang(c)", "en")
            await pg.wait_for_timeout(300)
            await pg.click("#payLockBtn")
            await pg.wait_for_timeout(400)
            l2 = await pg.evaluate(PP)
            check("en 해제 모달 제목", l2["title"] == "🔒 " + rows["pp.unlock_title"][1], l2["title"])
            check("en 해제 모달 버튼", l2["save"] == rows["pp.open"][1], l2["save"])
            check("en 해제 모달 360px", l2["docW"] <= 362 and l2["cardW"] <= 340, (l2["docW"], l2["cardW"]))
            await pg.screenshot(path=f"{OUT}/15-lang-en-unlock.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(300)
            await pg.evaluate("(c) => setLang(c)", "ko")
            await pg.wait_for_timeout(300)
            check("L 콘솔 에러 0", not errs_l, errs_l[:3])
            await b.close()

            # ══ M. 320px 좁은 폭 ═════════════════════════════════════════
            print("[M] 320px 폭")
            dbn = FakeDB(user=WORKER, with_pass=True, pwhash=PASS_HOLDER["h"])
            b, pg, errs_m = await boot(p, dbn, user=dict(WORKER, payHidePassHash=PASS_HOLDER["h"]), width=320)
            m = await pg.evaluate(STATE)
            check("320px 문서 넘침 없음", m["docW"] <= 320, m["docW"])
            check("320px 제목-버튼 겹침 없음", m["titleBox"]["right"] <= m["lockBox"]["x"] + 0.5, (m["titleBox"], m["lockBox"]))
            check("320px 버튼 같은 줄", abs(m["lockBox"]["cy"] - m["saveBox"]["cy"]) <= 1.5, (m["lockBox"], m["saveBox"]))
            await pg.screenshot(path=f"{OUT}/16-320-locked.png")
            check("M 콘솔 에러 0", not errs_m, errs_m[:3])
            await b.close()

            # ══ N. 운영 DB 보호 확인 ═════════════════════════════════════
            print("[N] 운영 Supabase 보호")
            hosts = set(re.sub(r"^https?://([^/]+).*$", r"\1", u) for u in db.urls + dbl.urls)
            check("모든 DB 요청은 가짜 Supabase(sojlcsdrmgqxykokocoj)로만", hosts == {"sojlcsdrmgqxykokocoj.supabase.co"}, hosts)
            check("운영 DB 실쓰기 0 — 쓰기는 가짜 서버가 기록", len(db.posts) > 0, len(db.posts))
            print(f"   requests={len(db.urls)+len(dbl.urls)} posts={len(db.posts)}")
    finally:
        srv.terminate()

    print()
    if fails:
        print("FAILED:", len(fails))
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


asyncio.run(main())

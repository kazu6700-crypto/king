"""v1.3.21 — 회원가입 '근무 이력 + 주 업무 1·2·3' 검증 (로컬/라이브 공용).

샌드박스 자원 제약 때문에 브라우저·컨텍스트를 하나만 열고,
단계마다 localStorage 만 갈아 끼워 같은 페이지를 다시 쓴다.

환경변수
  V1321_ROOT  검사할 저장소 (기본 work/attendance/king-1321-dev)
  V1321_PORT  로컬 http 포트
  V1321_OUT   스크린샷 폴더
  V1321_VER   기대 버전 (기본 v1.3.21, auto 면 검사 생략)
"""
import asyncio, hashlib, json, os, re, socket, subprocess, sys
from urllib.parse import unquote
from playwright.async_api import async_playwright

ROOT = os.environ.get("V1321_ROOT", "/workspace/work/attendance/king-1321-dev")
PORT = int(os.environ.get("V1321_PORT", "8822"))
OUT = os.environ.get("V1321_OUT", "/workspace/tmp/v1321dev")
VER = os.environ.get("V1321_VER", "v1.3.21")
os.makedirs(OUT, exist_ok=True)
BASE = f"http://127.0.0.1:{PORT}/index.html"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
KEYS = ["auth.career", "auth.career_ph", "auth.skills", "auth.skills_note", "auth.skill_etc_ph",
        "skill.label_n", "skill.none", "skill.none_now", "skill.dup",
        "skill.load", "skill.pick", "skill.pack", "skill.sort", "skill.stock",
        "skill.fork_reach", "skill.fork_counter", "skill.etc",
        "set.skill", "set.skill_note", "help.set.skill"]

MASTER_KEY, WORKER2_KEY = "kakao:5228290276", "kakao:8000044"
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True, "nationality": "KR"}
WORKER2 = {"name": "박피킹", "phone": "01077778888", "role": "worker", "kakaoId": "8000044",
           "workerType": "일반직", "nationality": "KR",
           "career": "물류센터 3년, 식품센터 피킹", "skill1": "피킹", "skill2": "지게차(리치)", "skill3": "재고관리"}
NOVALUE = {"name": "무값근무", "phone": "01099990000", "role": "worker", "kakaoId": "8000055", "nationality": "KR"}

USERS = [
    {"user_key": MASTER_KEY, "name": "유용호", "phone": "01067001331", "role": "admin",
     "biz_no": "010-670-01331", "biz_name": "유용호", "is_master": True, "profile": MASTER},
    {"user_key": WORKER2_KEY, "name": "박피킹", "phone": "01077778888", "role": "worker", "profile": WORKER2},
    {"user_key": "01099990000", "name": "무값근무", "phone": "01099990000", "role": "worker", "profile": NOVALUE},
]
WS = [{"id": "W1", "owner_key": MASTER_KEY, "name": "쉐프스", "work_date": "2026-12-10",
       "lat": None, "lng": None, "gps_radius": 150, "pay_rates": {"일반직": 150000}}]
ATT = [{"id": "A2", "ws_id": "W1", "ws_name": "쉐프스", "worker_key": WORKER2_KEY,
        "worker_phone": "01077778888", "worker_name": "박피킹", "job_type": "일반직",
        "work_date": "2026-12-10", "status": "checked_in", "check_in_time": "08:05"}]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:260]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    """Supabase REST 흉내 — 시드는 갈아 끼울 수 있고, 쓰기는 기록만 남긴다(운영 DB 보호)."""

    def __init__(self):
        self.users = json.loads(json.dumps(USERS, ensure_ascii=False))
        self.ws = json.loads(json.dumps(WS, ensure_ascii=False))
        self.att = json.loads(json.dumps(ATT, ensure_ascii=False))
        self.writes = []
        self.urls = []

    def reset(self):
        self.users = json.loads(json.dumps(USERS, ensure_ascii=False))
        self.ws = json.loads(json.dumps(WS, ensure_ascii=False))
        self.att = json.loads(json.dumps(ATT, ensure_ascii=False))
        self.writes = []

    def _proj(self, rows, select):
        if not select or select.strip() == "*":
            return rows
        out = []
        for r in rows:
            o = {}
            for part in select.split(","):
                part = part.strip()
                if ":profile->>" in part:
                    alias, expr = part.split(":", 1)
                    o[alias] = (r.get("profile") or {}).get(expr.split("->>", 1)[1])
                elif "profile->>" in part:
                    o[part.split("->>", 1)[1]] = (r.get("profile") or {}).get(part.split("->>", 1)[1])
                else:
                    o[part] = r.get(part)
            out.append(o)
        return out

    async def handle(self, route):
        req = route.request
        url = req.url
        table = url.split("/rest/v1/", 1)[1].split("?", 1)[0] if "/rest/v1/" in url else ""
        if req.method != "GET":
            self.writes.append({"m": req.method, "table": table, "body": req.post_data or ""})
            return await route.fulfill(status=201 if req.method == "POST" else 204,
                                       content_type="application/json", body="[]")
        q = unquote(url.split("?", 1)[1]) if "?" in url else ""
        self.urls.append(req.method + " " + table + "?" + q[:80])
        rows = json.loads(json.dumps({"king_users": self.users, "king_workspaces": self.ws,
                                      "king_attendance": self.att}.get(table, []), ensure_ascii=False))
        for col in ("user_key", "worker_key", "ws_id", "id", "owner_key"):
            m = re.search(r"(?:^|&)" + col + r"=eq\.([^&]*)", q)
            if m:
                rows = [r for r in rows if str(r.get(col)) == m.group(1)]
            m = re.search(r"(?:^|&)" + col + r"=in\.\(([^&]*)\)", q)
            if m:
                want = set(unquote(m.group(1)).split(","))
                rows = [r for r in rows if str(r.get(col)) in want]
        m = re.search(r"(?:^|&)select=([^&]*)", q)
        if m and m.group(1).strip() != "*":
            rows = self._proj(rows, m.group(1))
        return await route.fulfill(status=200, content_type="application/json",
                                   body=json.dumps(rows, ensure_ascii=False))


SIGNUP_STATE = """() => {
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), right:+r.right.toFixed(1), w:+r.width.toFixed(1)}; };
  const grid = document.getElementById('authSkillGrid');
  const sel = [1,2,3].map(n => document.getElementById('authSkill'+n));
  const noteEl = grid ? grid.parentElement.querySelector('.skill-note') : null;
  return {
    auth: (document.getElementById('screenAuth')||{}).style.display,
    hasCareer: !!document.getElementById('authCareer'),
    careerPh: (document.getElementById('authCareer')||{}).placeholder || '',
    careerLabel: (document.querySelector('label[for="authCareer"]')||{}).textContent || '',
    label: grid ? grid.previousElementSibling.textContent : '',
    nSel: sel.filter(Boolean).length,
    optCount: sel[0] ? sel[0].options.length : 0,
    optTexts: sel[0] ? [...sel[0].options].map(o => o.textContent) : [],
    rowLabels: grid ? [...grid.querySelectorAll('.skill-row > span')].map(s => s.textContent) : [],
    selBoxes: sel.map(s => box(s)),
    docW: document.documentElement.scrollWidth,
    overflow: sel.map(s => s ? (s.scrollWidth > s.clientWidth + 1) : null),
    note: noteEl ? noteEl.textContent : ''
  };
}"""


async def main():
    log = open("/tmp/v1321_srv.log", "wb")
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=log, stderr=log)
    for _ in range(60):
        try:
            c = socket.create_connection(("127.0.0.1", PORT), timeout=0.5)
            c.close()
            break
        except Exception:
            if srv.poll() is not None:
                print("SERVER FAILED\n", open("/tmp/v1321_srv.log").read()[-600:])
                sys.exit(1)
            await asyncio.sleep(0.25)
    try:
        async with async_playwright() as p:
            kw = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
            browser = await p.chromium.launch(**kw, args=[
                "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--no-zygote",
                "--renderer-process-limit=1", "--js-flags=--max-old-space-size=256",
                "--disable-features=site-per-process,Translate,BackForwardCache"])
            db = FakeDB()
            ctx = await browser.new_context(viewport={"width": 360, "height": 800},
                                            locale="ko-KR", device_scale_factor=2)
            await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

            async def empty_js(route):
                await route.fulfill(status=200, content_type="application/javascript", body="")
            for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
                await ctx.route(u, empty_js)
            await ctx.route("**://api.odcloud.kr/**", lambda route: route.fulfill(
                status=200, content_type="application/json",
                body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01", "b_stt": "계속사업자"}}]})))
            pg = await ctx.new_page()
            pg.set_default_timeout(8000)
            errs = []
            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            await pg.add_init_script("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}")

            # localStorage 를 만질 수 있게 먼저 같은 출처로 이동 (샌드박스 접속이 가끔 끊겨 재시도)
            for _try in range(6):
                try:
                    await pg.goto(BASE, timeout=20000, wait_until="domcontentloaded")
                    break
                except Exception as e:
                    print("   goto retry:", str(e)[:80])
                    await pg.wait_for_timeout(700)
            await pg.wait_for_timeout(1500)

            async def use(user=None, lang="ko"):
                # 화면을 새로 띄우지 않고 앱 상태만 갈아 끼운다(샌드박스에서 재접속이 불안정)
                await pg.evaluate("""([u, l]) => {
                    try { localStorage.clear(); } catch (e) {}
                    localStorage.setItem('king_lang', l);
                    if (u) localStorage.setItem('king_user', JSON.stringify(u));
                    try { sessionStorage.setItem('king_intro_seen', '1'); } catch (e) {}
                    if (typeof applyLang === 'function') applyLang();
                    if (typeof initScreen === 'function') initScreen();
                }""", [user, lang])
                await pg.wait_for_timeout(700)

            # ══ A. 정적 ═══════════════════════════════════════════════════
            print("[A] 정적 — 파일 동기화 · 버전 · 금지어 · 번역 키")
            h1 = hashlib.md5(open(f"{ROOT}/index.html", "rb").read()).hexdigest()
            h2 = hashlib.md5(open(f"{ROOT}/www/index.html", "rb").read()).hexdigest()
            check("index.html = www/index.html (MD5)", h1 == h2, f"{h1} / {h2}")
            src = open(f"{ROOT}/index.html", encoding="utf-8").read()
            if VER != "auto":
                check(f"버전 {VER} 표기", f"출퇴근 관리 v{VER.lstrip('v')}" in src or f"{VER}" in src, VER)
            nb = src[src.index("v1.3.21 — 근무 이력"):src.index("function tJob(")]
            check("새 문구에 '관리자' 없음", "관리자" not in nb, nb.count("관리자"))
            check("'지망' 금지어 없음", "지망" not in src, src.count("지망"))
            check("'주특기' 금지어 없음", "주특기" not in src, src.count("주특기"))
            check("SKILL_CODES 8종", 'const SKILL_CODES = ["상하차", "피킹", "패킹", "분류", "재고관리", "지게차(리치)", "지게차(카운터)", "기타"]' in src)
            check("가입 화면 authCareer·authSkillGrid", 'id="authCareer"' in src and 'id="authSkillGrid"' in src)
            check("설정 카드 setSkillCard", 'id="setSkillCard"' in src)

            # ══ B. 가입 화면 (ko) ═════════════════════════════════════════
            print("[B] 가입 화면 (ko, 360px) — 이력 칸 · 주 업무 3칸")
            db.reset()
            await use(None, "ko")
            rows_ = await pg.evaluate("""(keys) => {
              const out = {}; keys.forEach(k => { out[k] = (typeof I18N_ROWS !== 'undefined' && I18N_ROWS[k]) ? I18N_ROWS[k].map(v => String(v||'')) : null; });
              out.__cols = I18N_COLS; return out; }""", KEYS)
            check("I18N_COLS 10개 언어", rows_.get("__cols") == LANGS, rows_.get("__cols"))
            for k in KEYS:
                arr = rows_.get(k)
                check(f"키 {k} — 10개 언어 채움",
                      isinstance(arr, list) and len(arr) == 10 and all(str(x).strip() for x in arr),
                      (len(arr) if isinstance(arr, list) else arr))
            s = await pg.evaluate(SIGNUP_STATE)
            check("가입 화면 표시", s["auth"] == "block", s["auth"])
            check("근무 이력 칸 있음", s["hasCareer"], s["careerPh"])
            check("라벨 '근무 이력 (선택)'", s["careerLabel"].strip() == "근무 이력 (선택)", s["careerLabel"])
            check("라벨 '주 업무 (최대 3개, 선택)'", "주 업무" in s["label"], s["label"])
            check("주 업무 셀렉트 3개", s["nSel"] == 3, s["nSel"])
            check("셀렉트 항목 9개(선택 안 함 + 8)", s["optCount"] == 9, s["optCount"])
            check("항목 목록 일치",
                  s["optTexts"][1:] == ["상하차", "피킹", "패킹", "분류", "재고관리", "지게차(리치)", "지게차(카운터)", "기타"], s["optTexts"])
            check("세 칸 라벨 = 주 업무 1/2/3", s["rowLabels"] == ["주 업무 1", "주 업무 2", "주 업무 3"], s["rowLabels"])
            check("360px 가로 넘침 없음", s["docW"] <= 360, s["docW"])
            check("360px 셀렉트 잘림 없음", all(o is False for o in s["overflow"]), s["overflow"])
            check("셀렉트가 화면 안", all((x or {}).get("right", 0) <= 361 for x in s["selBoxes"]), s["selBoxes"])
            check("안내문 있음", "주로 하는 일" in s["note"], s["note"])
            await pg.evaluate("() => document.getElementById('authCareer').closest('.field').scrollIntoView({block:'center'})")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"{OUT}/signup_skills_ko_360.png")
            await pg.screenshot(path=f"{OUT}/signup_full_ko_360.png", full_page=True)

            # ══ C. 중복 · 기타 ════════════════════════════════════════════
            print("[C] 같은 항목 두 번 못 고르기 · 기타 직접 입력")
            await pg.select_option("#authSkill1", "피킹")
            await pg.select_option("#authSkill2", "피킹")
            await pg.wait_for_timeout(400)
            dup = await pg.evaluate("""() => ({v1:(document.getElementById('authSkill1')||{}).value,
                                             v2:(document.getElementById('authSkill2')||{}).value,
                                             toast:(document.getElementById('toastBox')||{}).textContent||''})""")
            check("중복이면 먼저 고른 칸이 비워짐(방금 고른 쪽 유지)", dup["v1"] == "" and dup["v2"] == "피킹", dup)
            check("중복 안내 토스트", "이미 고른" in dup["toast"], dup["toast"])
            await pg.select_option("#authSkill3", "기타")
            await pg.wait_for_timeout(300)
            vis = await pg.evaluate("() => (document.getElementById('authSkillEtc')||{}).style.display")
            check("기타 고르면 직접 입력 칸 표시", vis == "block", vis)
            await pg.fill("#authSkillEtc", "크레인")
            await pg.select_option("#authSkill3", "패킹")
            await pg.wait_for_timeout(250)
            vis2 = await pg.evaluate("() => (document.getElementById('authSkillEtc')||{}).style.display")
            check("기타 해제하면 직접 입력 칸 숨김", vis2 == "none", vis2)

            # ══ D. 가입 저장 ══════════════════════════════════════════════
            print("[D] 가입 저장 — career·skill1·skill2·skill3")
            await pg.fill("#authCareer", "물류센터 3년, 식품센터 피킹")
            await pg.select_option("#authSkill1", "피킹")
            await pg.select_option("#authSkill2", "지게차(리치)")
            await pg.select_option("#authSkill3", "재고관리")
            await pg.fill("#authName", "김신규")
            await pg.fill("#authPhone", "01088889999")
            db.writes.clear()
            await pg.click("#authSubmitBtn")
            await pg.wait_for_timeout(1600)
            saved = await pg.evaluate("() => { try { return JSON.parse(localStorage.getItem('king_user')||'{}'); } catch(e){ return {}; } }")
            check("저장된 career", saved.get("career") == "물류센터 3년, 식품센터 피킹", saved.get("career"))
            check("저장된 skill1/2/3", (saved.get("skill1"), saved.get("skill2"), saved.get("skill3")) == ("피킹", "지게차(리치)", "재고관리"),
                  (saved.get("skill1"), saved.get("skill2"), saved.get("skill3")))
            posts = [w for w in db.writes if w["table"] == "king_users" and w["m"] == "POST"]
            body = posts[-1]["body"] if posts else ""
            check("DB 저장 body 에 career·skill", "물류센터 3년" in body and "지게차(리치)" in body, body[:160])
            check("profile(jsonb) 안에 저장 — 스키마 변경 없음", '"profile"' in body, body[:80])

            # ══ E. 10개 언어 ══════════════════════════════════════════════
            print("[E] 10개 언어 — 라벨 번역 · 360px")
            for lang in LANGS:
                await pg.evaluate("(l) => setLang(l)", lang)
                await pg.wait_for_timeout(500)
                st = await pg.evaluate(SIGNUP_STATE)
                ok = (st["nSel"] == 3 and all(x.strip() for x in st["rowLabels"])
                      and "auth." not in st["label"] and "skill." not in " ".join(st["optTexts"]))
                okw = st["docW"] <= 360 and all(o is False for o in st["overflow"])
                check(f"{lang}: 라벨·항목 번역 · 넘침 없음", ok and okw,
                      {"labels": st["rowLabels"], "opts": st["optTexts"][:3], "docW": st["docW"]})
                if lang in ("en", "vi"):
                    await pg.evaluate("() => document.getElementById('authSkillGrid').scrollIntoView({block:'center'})")
                    await pg.wait_for_timeout(200)
                    await pg.screenshot(path=f"{OUT}/signup_skills_{lang}_360.png")

            # ══ F. 설정 — 내 이력·주 업무 (근무자) ════════════════════════
            print("[F] 설정 — 내 이력·주 업무 (근무자)")
            db.reset()
            await use(WORKER2, "ko")
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(700)
            setst = await pg.evaluate("""() => {
              const card = document.getElementById('setSkillCard');
              return {disp: card ? card.style.display : null,
                      career: (document.getElementById('setCareer')||{}).value||'',
                      s1: (document.getElementById('setSkill1')||{}).value||'',
                      s2: (document.getElementById('setSkill2')||{}).value||'',
                      s3: (document.getElementById('setSkill3')||{}).value||'',
                      now: (document.getElementById('setSkillNow')||{}).textContent||'',
                      title: card ? card.querySelector('h2').textContent : '',
                      role: (getUser()||{}).role,
                      docW: document.documentElement.scrollWidth};
            }""")
            check("설정 카드 보임(근무자)", setst["disp"] == "block" and setst["role"] == "worker", setst)
            check("카드 제목 '🧰 내 이력·주 업무'", "내 이력·주 업무" in setst["title"], setst["title"])
            check("저장된 값으로 채워짐",
                  (setst["career"], setst["s1"], setst["s2"], setst["s3"]) ==
                  ("물류센터 3년, 식품센터 피킹", "피킹", "지게차(리치)", "재고관리"), setst)
            check("현재 값 요약 '주 업무 1 피킹 · ...'", setst["now"].startswith("주 업무 1 피킹"), setst["now"])
            check("360px 넘침 없음(설정)", setst["docW"] <= 360, setst["docW"])
            await pg.evaluate("(e) => openHelp(e, 'set.skill')", None)
            await pg.wait_for_timeout(400)
            hp = await pg.evaluate("""() => ({open: document.getElementById('helpModal').classList.contains('open'),
                                            body: (document.getElementById('helpBody')||{}).innerText||'',
                                            title: (document.getElementById('helpTitle')||{}).textContent||''})""")
            check("? 도움말 열림 · 문구 있음", hp["open"] and "주 업무" in hp["body"] and "help." not in hp["body"], hp)
            await pg.evaluate("() => closeHelp()")
            await pg.wait_for_timeout(200)
            await pg.evaluate("() => document.getElementById('setSkillCard').scrollIntoView({block:'center'})")
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=f"{OUT}/settings_skills_360.png")

            await pg.fill("#setCareer", "물류센터 4년")
            await pg.select_option("#setSkill1", "상하차")
            db.writes.clear()
            await pg.evaluate("() => saveCurrentInfo()")
            await pg.wait_for_timeout(1400)
            saved2 = await pg.evaluate("() => JSON.parse(localStorage.getItem('king_user')||'{}')")
            check("설정에서 이력 수정 저장", saved2.get("career") == "물류센터 4년", saved2.get("career"))
            check("설정에서 주 업무 수정 저장", saved2.get("skill1") == "상하차", saved2.get("skill1"))
            check("다른 칸은 그대로", saved2.get("skill2") == "지게차(리치)", saved2.get("skill2"))
            posts2 = [w for w in db.writes if w["table"] == "king_users" and w["m"] == "POST"]
            check("설정 저장 → DB 반영", bool(posts2) and "물류센터 4년" in posts2[-1]["body"],
                  posts2[-1]["body"][:120] if posts2 else None)

            # ══ G. 사업자 화면 ════════════════════════════════════════════
            print("[G] 사업자 화면 — 출근 현황에 '주 업무 1 피킹'")
            db.reset()
            await use(MASTER, "ko")
            db.urls.clear()
            await pg.evaluate("() => openRole('admin')")
            await pg.wait_for_timeout(600)
            await pg.evaluate("async () => { try { await syncAll('test'); } catch (e) {} }")
            await pg.wait_for_timeout(1200)
            await pg.evaluate("() => switchAdminTab('daily')")
            await pg.wait_for_timeout(1200)
            dbgG = await pg.evaluate("""() => ({ws: (typeof getWorkspaces==='function'?getWorkspaces().length:-1),
                 logs: (typeof getLogs==='function'?getLogs().length:-1),
                 pre: (typeof getPreRegs==='function'?getPreRegs().length:-1),
                 date: (typeof dailyDateValue==='function'?dailyDateValue():''),
                 cache: Object.keys((()=>{try{return JSON.parse(localStorage.getItem('king_worker_skills')||'{}')}catch(e){return {}}})()),
                 tab: (document.getElementById('screenAdmin')||{}).style.display,
                 list: (document.getElementById('dailyListBox')||{}).innerText.slice(0,120)})""")
            print("   G-DBG", dbgG)
            print("   G-URLS", db.urls[-8:])
            daily = await pg.evaluate("""() => {
              const tags = [...document.querySelectorAll('#dailyListBox .dr-skill')].map(e => e.innerText.trim());
              return {tags: tags, txt: (document.getElementById('dailyListBox')||{}).innerText||'',
                      docW: document.documentElement.scrollWidth};
            }""")
            check("출근 현황에 주 업무 1 표시", any("주 업무 1 피킹" in x for x in daily["tags"]), daily["tags"] or daily["txt"][:160])
            check("주 업무 2 까지 표시", any("주 업무 2 지게차(리치)" in x for x in daily["tags"]), daily["tags"])
            check("360px 넘침 없음(출근 현황)", daily["docW"] <= 360, daily["docW"])
            await pg.evaluate("() => { const e=document.querySelector('#dailyListBox .dr-skill'); if(e) e.scrollIntoView({block:'center'}); }")
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=f"{OUT}/admin_daily_skills_360.png")

            # ══ H. 값 없는 기존 회원 ══════════════════════════════════════
            print("[H] 값이 없던 기존 회원도 안전")
            await use(NOVALUE, "ko")
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(700)
            st5 = await pg.evaluate("""() => ({disp:(document.getElementById('setSkillCard')||{}).style.display,
                                             now:(document.getElementById('setSkillNow')||{}).textContent||'',
                                             s1:(document.getElementById('setSkill1')||{}).value||''})""")
            check("카드 보이고 빈 값", st5["disp"] == "block" and st5["s1"] == "", st5)
            check("'아직 정하지 않았어요'", "아직 정하지" in st5["now"], st5["now"])

            print("[I] 사업자(admin)에게는 카드 숨김")
            await use(MASTER, "ko")
            await pg.click("#settingsBtn")
            await pg.wait_for_timeout(700)
            disp = await pg.evaluate("() => (document.getElementById('setSkillCard')||{}).style.display")
            check("사업자 설정에는 카드 숨김", disp == "none", disp)

            print("[J] 콘솔 에러")
            allerrs = [e for e in errs if "Failed to load resource" not in e]
            check("마지막 화면 콘솔·페이지 에러 0", not allerrs, allerrs[:3])
            await ctx.close()
            await browser.close()
    finally:
        srv.terminate()

    print()
    if fails:
        print("FAILED %d:" % len(fails))
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS — 스크린샷:", OUT)


asyncio.run(main())

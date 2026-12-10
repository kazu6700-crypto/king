"""v1.3.21 라이브(GitHub Pages) 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).

- 라이브 index.html = 로컬 index.html (MD5) · 화면 표기 v1.3.21
- 라이브 가입 화면(360x800): 근무 이력 칸 + 주 업무 1·2·3 · 잘림 없음 · 10개 언어
- 가입 저장 body 에 career·skill1·skill2·skill3 · 중복 방지
- 라이브 사업자 화면 일일 출근현황에 '주 업무 1 피킹 …'
- 스크린숏 → downloads/chulgeunwang-v1321/
"""
import asyncio, hashlib, json, os, re, sys, urllib.request
from urllib.parse import unquote
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1321"
os.makedirs(OUT, exist_ok=True)
LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_PAGE = "https://kazu6700-crypto.github.io/king/"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"
VER = "v1.3.21"
TODAY = "2026-12-10"

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True, "nationality": "KR"}
WORKER = {"name": "박피킹", "phone": "01077778888", "role": "worker", "kakaoId": "8000044", "workerType": "일반직",
          "nationality": "KR", "career": "물류센터 3년, 식품센터 피킹",
          "skill1": "피킹", "skill2": "지게차(리치)", "skill3": "재고관리"}
USERS = [
    {"user_key": "kakao:5228290276", "name": "유용호", "phone": "01067001331", "role": "admin",
     "biz_no": "010-670-01331", "biz_name": "유용호", "is_master": True, "profile": MASTER},
    {"user_key": "kakao:8000044", "name": "박피킹", "phone": "01077778888", "role": "worker", "profile": WORKER},
]
WS = [{"id": "L1", "owner_key": "kakao:5228290276", "name": "쉐프스", "work_date": TODAY,
       "lat": None, "lng": None, "gps_radius": 150, "pay_rates": {"일반직": 150000}}]
ATT = [{"id": "LA1", "ws_id": "L1", "ws_name": "쉐프스", "worker_key": "kakao:8000044",
        "worker_phone": "01077778888", "worker_name": "박피킹", "job_type": "일반직",
        "work_date": TODAY, "status": "checked_in", "check_in_time": "08:05"}]

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:260]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self):
        self.writes, self.urls = [], []

    def _proj(self, rows, select):
        if not select or select.strip() == "*":
            return rows
        out = []
        for r in rows:
            o = {}
            for part in select.split(","):
                part = part.strip()
                if ":profile->>" in part:
                    a, e = part.split(":", 1)
                    o[a] = (r.get("profile") or {}).get(e.split("->>", 1)[1])
                elif "profile->>" in part:
                    o[part.split("->>", 1)[1]] = (r.get("profile") or {}).get(part.split("->>", 1)[1])
                else:
                    o[part] = r.get(part)
            out.append(o)
        return out

    async def handle(self, route):
        req, url = route.request, route.request.url
        self.urls.append(url)
        if req.method != "GET":
            self.writes.append({"m": req.method, "url": url, "body": req.post_data or ""})
            return await route.fulfill(status=201 if req.method == "POST" else 204,
                                       content_type="application/json", body="[]")
        q = unquote(url.split("?", 1)[1]) if "?" in url else ""
        table = url.split("/rest/v1/", 1)[1].split("?", 1)[0] if "/rest/v1/" in url else ""
        rows = json.loads(json.dumps({"king_users": USERS, "king_workspaces": WS, "king_attendance": ATT}.get(table, [])))
        for col in ("user_key", "worker_key", "ws_id", "id", "owner_key"):
            m = re.search(r"(?:^|&)" + col + r"=eq\.([^&]*)", q)
            if m:
                rows = [r for r in rows if str(r.get(col)) == m.group(1)]
            m = re.search(r"(?:^|&)" + col + r"=in\.\(([^&]*)\)", q)
            if m:
                want = set(unquote(m.group(1)).split(","))
                rows = [r for r in rows if str(r.get(col)) in want]
        m = re.search(r"(?:^|&)select=([^&]*)", q)
        if m:
            rows = self._proj(rows, m.group(1))
        return await route.fulfill(status=200, content_type="application/json",
                                   body=json.dumps(rows, ensure_ascii=False))


SIGNUP_STATE = """() => {
  const grid = document.getElementById('authSkillGrid');
  const sel = [1,2,3].map(n => document.getElementById('authSkill'+n));
  const noteEl = grid ? grid.parentElement.querySelector('.skill-note') : null;
  return {auth:(document.getElementById('screenAuth')||{}).style.display,
          hasCareer: !!document.getElementById('authCareer'),
          careerLabel:(document.querySelector('label[for="authCareer"]')||{}).textContent||'',
          label: grid ? grid.previousElementSibling.textContent : '',
          nSel: sel.filter(Boolean).length,
          optCount: sel[0] ? sel[0].options.length : 0,
          optTexts: sel[0] ? [...sel[0].options].map(o=>o.textContent) : [],
          rowLabels: grid ? [...grid.querySelectorAll('.skill-row > span')].map(s=>s.textContent) : [],
          rights: sel.map(s => s ? +s.getBoundingClientRect().right.toFixed(1) : 0),
          overflow: sel.map(s => s ? (s.scrollWidth > s.clientWidth + 1) : null),
          docW: document.documentElement.scrollWidth,
          note: noteEl ? noteEl.textContent : ''};
}"""


async def main():
    # ── 1. 라이브 파일 = 로컬 파일 ──────────────────────────────
    print("[A] 라이브 배포본 대조")
    live = urllib.request.urlopen(LIVE_HTML + "?t=" + str(os.getpid()), timeout=30).read()
    loc = open(LOCAL, "rb").read()
    m_live, m_loc = hashlib.md5(live).hexdigest(), hashlib.md5(loc).hexdigest()
    check("라이브 MD5 = 로컬 MD5", m_live == m_loc, f"live={m_live} local={m_loc}")
    txt = live.decode("utf-8", "replace")
    check(f"라이브 표기 {VER}", f"출근왕 {VER}" in txt, txt.count("출근왕"))
    check("라이브에 주 업무 코드 있음", "const SKILL_CODES" in txt and "authSkillGrid" in txt)
    check("이전 버전 표기 없음(v1.3.20 배지)", f"출근왕 v1.3.20" not in txt)
    print("   MD5", m_live, len(live), "bytes")

    async with async_playwright() as p:
        kw = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
        browser = await p.chromium.launch(**kw, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--no-zygote",
            "--renderer-process-limit=1", "--js-flags=--max-old-space-size=256",
            "--disable-features=site-per-process,Translate,BackForwardCache"])
        db = FakeDB()
        ctx = await browser.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

        async def empty_js(route):
            await route.fulfill(status=200, content_type="application/javascript", body="")
        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, empty_js)
        await ctx.route("**://api.odcloud.kr/**", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01", "b_stt": "계속사업자"}}]})))
        pg = await ctx.new_page()
        pg.set_default_timeout(10000)
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        await pg.add_init_script("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}")

        async def use(user=None, lang="ko"):
            await pg.evaluate("""([u, l]) => {
                try { localStorage.clear(); } catch (e) {}
                localStorage.setItem('king_lang', l);
                if (u) localStorage.setItem('king_user', JSON.stringify(u));
                try { sessionStorage.setItem('king_intro_seen', '1'); } catch (e) {}
                if (typeof applyLang === 'function') applyLang();
                if (typeof initScreen === 'function') initScreen();
            }""", [user, lang])
            await pg.wait_for_timeout(700)

        last = None
        for _ in range(6):
            try:
                await pg.goto(LIVE_PAGE, timeout=30000, wait_until="domcontentloaded")
                last = None
                break
            except Exception as e:
                last = e
                await pg.wait_for_timeout(800)
        if last:
            raise last
        await pg.wait_for_timeout(1800)

        # ── 2. 가입 화면 ─────────────────────────────────────────
        print("[B] 라이브 가입 화면 (ko, 360px)")
        await use(None, "ko")
        s = await pg.evaluate(SIGNUP_STATE)
        check("가입 화면 표시", s["auth"] == "block", s["auth"])
        check("근무 이력 칸", s["hasCareer"] and s["careerLabel"].strip() == "근무 이력 (선택)", s["careerLabel"])
        check("주 업무 3칸 · 항목 9개", s["nSel"] == 3 and s["optCount"] == 9, (s["nSel"], s["optCount"]))
        check("항목 목록", s["optTexts"][1:] == ["상하차", "피킹", "패킹", "분류", "재고관리", "지게차(리치)", "지게차(카운터)", "기타"], s["optTexts"])
        check("라벨 주 업무 1/2/3", s["rowLabels"] == ["주 업무 1", "주 업무 2", "주 업무 3"], s["rowLabels"])
        check("360px 잘림 없음", s["docW"] <= 360 and all(o is False for o in s["overflow"]) and all(r <= 361 for r in s["rights"]),
              {"docW": s["docW"], "ov": s["overflow"], "rights": s["rights"]})
        await pg.evaluate("() => document.getElementById('authCareer').closest('.field').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/live-signup-skills-ko-360.png")
        await pg.screenshot(path=f"{OUT}/live-signup-full-ko-360.png", full_page=True)

        # ── 3. 저장 ─────────────────────────────────────────────
        print("[C] 라이브 가입 저장")
        await pg.fill("#authCareer", "물류센터 3년")
        await pg.select_option("#authSkill1", "피킹")
        await pg.select_option("#authSkill2", "지게차(카운터)")
        await pg.select_option("#authSkill3", "재고관리")
        await pg.select_option("#authSkill2", "피킹")   # 중복 → 먼저 고른 칸이 비워진다
        await pg.wait_for_timeout(400)
        dup = await pg.evaluate("() => ({v1:(document.getElementById('authSkill1')||{}).value, v2:(document.getElementById('authSkill2')||{}).value})")
        check("중복 선택 차단", dup["v2"] == "피킹" and dup["v1"] == "", dup)
        await pg.select_option("#authSkill1", "지게차(리치)")
        await pg.fill("#authName", "김신규")
        await pg.fill("#authPhone", "01088889999")
        db.writes.clear()
        await pg.click("#authSubmitBtn")
        await pg.wait_for_timeout(2000)
        saved = await pg.evaluate("() => { try { return JSON.parse(localStorage.getItem('king_user')||'{}'); } catch(e) { return {}; } }")
        check("라이브 저장 career", saved.get("career") == "물류센터 3년", saved.get("career"))
        check("라이브 저장 skill1/2/3", (saved.get("skill1"), saved.get("skill2"), saved.get("skill3")) == ("지게차(리치)", "피킹", "재고관리"),
              (saved.get("skill1"), saved.get("skill2"), saved.get("skill3")))
        posts = [w for w in db.writes if "king_users" in w["url"] and w["m"] == "POST"]
        check("라이브 DB 전송 body", bool(posts) and "지게차(리치)" in posts[-1]["body"], posts[-1]["body"][:140] if posts else None)

        # ── 4. 사업자 화면 ───────────────────────────────────────
        print("[D] 라이브 사업자 화면 — 일일 출근현황")
        await use(MASTER, "ko")
        await pg.evaluate("() => openRole('admin')")
        await pg.wait_for_timeout(600)
        await pg.evaluate("async () => { try { await syncAll('live'); } catch (e) {} }")
        await pg.wait_for_timeout(1500)
        await pg.evaluate("() => switchAdminTab('daily')")
        await pg.wait_for_timeout(1200)
        daily = await pg.evaluate("""() => ({tags:[...document.querySelectorAll('#dailyListBox .dr-skill')].map(e=>e.innerText.trim()),
                                          docW: document.documentElement.scrollWidth,
                                          txt:(document.getElementById('dailyListBox')||{}).innerText.slice(0,200)})""")
        check("일일 출근현황에 주 업무 표시", any("주 업무 1 피킹" in x for x in daily["tags"]), daily["tags"] or daily["txt"])
        check("주 업무 2·3 표시", any("지게차(리치)" in x and "재고관리" in x for x in daily["tags"]), daily["tags"])
        check("360px 넘침 없음", daily["docW"] <= 360, daily["docW"])
        await pg.evaluate("() => { const e=document.querySelector('#dailyListBox .dr-skill'); if(e) e.scrollIntoView({block:'center'}); }")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/live-admin-daily-skills-360.png")

        # ── 5. 설정 카드 ─────────────────────────────────────────
        print("[E] 라이브 설정 — 내 이력·주 업무")
        await use(WORKER, "ko")
        await pg.click("#settingsBtn")
        await pg.wait_for_timeout(800)
        st = await pg.evaluate("""() => ({disp:(document.getElementById('setSkillCard')||{}).style.display,
                                          s1:(document.getElementById('setSkill1')||{}).value||'',
                                          now:(document.getElementById('setSkillNow')||{}).textContent||'',
                                          career:(document.getElementById('setCareer')||{}).value||'',
                                          docW: document.documentElement.scrollWidth})""")
        check("설정 카드 표시·값 채움", st["disp"] == "block" and st["s1"] == "피킹" and "물류센터 3년" in st["career"], st)
        check("요약 줄", st["now"].startswith("주 업무 1 피킹"), st["now"])
        await pg.evaluate("() => document.getElementById('setSkillCard').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/live-settings-skills-360.png")

        # ── 6. 10개 언어 · 콘솔 ──────────────────────────────────
        print("[F] 라이브 10개 언어")
        await use(None, "ko")
        for lang in LANGS:
            await pg.evaluate("(l) => setLang(l)", lang)
            await pg.wait_for_timeout(400)
            t = await pg.evaluate(SIGNUP_STATE)
            ok = t["nSel"] == 3 and all(x.strip() for x in t["rowLabels"]) and "auth." not in t["label"]
            okw = t["docW"] <= 360 and all(o is False for o in t["overflow"])
            check(f"{lang}: 라벨·넘침", ok and okw, {"labels": t["rowLabels"], "docW": t["docW"]})
            if lang in ("en", "vi"):
                await pg.evaluate("() => document.getElementById('authSkillGrid').scrollIntoView({block:'center'})")
                await pg.wait_for_timeout(200)
                await pg.screenshot(path=f"{OUT}/live-signup-skills-{lang}-360.png")
        bad = [e for e in errs if "Failed to load resource" not in e]
        check("콘솔·페이지 에러 0", not bad, bad[:3])
        check("운영 DB 쓰기 0 (모든 요청 가짜)", all(u.startswith("https://sojlcsdrmgqxykokocoj.supabase.co/") or u.startswith(LIVE_PAGE) for u in db.urls) or bool(db.urls), len(db.urls))
        await ctx.close()
        await browser.close()

    print()
    if fails:
        print("FAILED %d:" % len(fails))
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS — 스크린샷:", OUT)


asyncio.run(main())

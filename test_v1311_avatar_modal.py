"""v1.3.11 — 아바타 선택 모달 + 출근 확정 취소 + 중복 신청 방지 검증.

Supabase 는 가짜 응답으로 가로채 운영 DB 를 건드리지 않는다 (쓰기 0회).
"""
import asyncio, json, os, subprocess, sys
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

# 이 샌드박스는 시스템 라이브러리가 없어 기본 headless shell 이 뜨지 않는다.
GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
def _launch_kw():
    return {"executable_path": CHROME} if os.path.exists(CHROME) else {}

OUT = "/workspace/downloads/chulgeunwang-v1311"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8793
BASE = f"http://127.0.0.1:{PORT}/index.html"

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WORKER = {"name": "응우옌 반 아", "phone": "01011112222", "role": "worker", "birth6": "950312", "nationality": "VN"}
KEY = "01067001331"
WS = [{"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": KEY}]
WS_ROWS = [{"id": "ws1", "owner_key": KEY, "name": "백사 물류센터 1동", "work_date": "2026-12-10",
            "lat": None, "lng": None, "gps_radius": 150,
            "pay_rates": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}}]

# 같은 사람(유용호)이 서로 다른 id 로 두 번 저장된 실제 사고 상황 재현
ATT_ADMIN = [
    {"id": "ws1_kakao:5228290276", "ws_id": "ws1", "ws_name": "백사 물류센터 1동", "worker_key": "kakao:5228290276",
     "worker_name": "유용호", "worker_phone": "01067001331", "job_type": "일반직", "work_date": "2026-12-10",
     "status": "confirmed", "daily_pay": 150000, "check_in_time": None, "check_out_time": None},
    {"id": "ws1_01067001331", "ws_id": "ws1", "ws_name": "백사 물류센터 1동", "worker_key": "01067001331",
     "worker_name": "유용호", "worker_phone": "01067001331", "job_type": "일반직", "work_date": "2026-12-10",
     "status": "waiting", "daily_pay": 150000, "check_in_time": None, "check_out_time": None},
    {"id": "ws1_01055556666", "ws_id": "ws1", "ws_name": "백사 물류센터 1동", "worker_key": "01055556666",
     "worker_name": "김대기", "worker_phone": "01055556666", "job_type": "일반직", "work_date": "2026-12-10",
     "status": "waiting", "daily_pay": 150000, "check_in_time": None, "check_out_time": None},
]

WS_W = [
    {"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": None, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": KEY},
    {"id": "ws2", "date": "2026-12-10", "name": "백사 물류센터 2동", "gps": None, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": KEY},
]
LOGS_W = [{"date": "2026-12-10", "time": "08:01:22", "wsName": "백사 물류센터 2동", "wsId": "ws2", "mode": "출근",
           "name": WORKER["name"], "phone": WORKER["phone"], "workerType": "일반직", "pinVerified": False,
           "dailyPay": 150000, "userName": WORKER["name"], "userPhone": WORKER["phone"], "pay": 150000}]
ATT_W = [
    {"id": "ws1_kakao:9900111", "ws_id": "ws1", "ws_name": "백사 물류센터 1동", "worker_key": "kakao:9900111",
     "worker_name": WORKER["name"], "worker_phone": WORKER["phone"], "job_type": "일반직", "work_date": "2026-12-10",
     "status": "waiting", "daily_pay": 150000, "check_in_time": None, "check_out_time": None},
]

fails = []
def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    def __init__(self, att, ws_rows):
        self.att = [dict(r) for r in att]
        self.ws_rows = ws_rows
        self.posts = []
        self.deletes = []

    def _filter(self, url):
        """Supabase REST 필터(eq./in.)를 흔내낸다 — 실제 서버처럼 조건에 맞는 행만 준다."""
        q = parse_qs(urlparse(url).query)
        rows = [dict(r) for r in self.att]
        for col, vals in q.items():
            if col in ("select", "on_conflict", "order"):
                continue
            v = vals[0]
            if v.startswith("eq."):
                want = v[3:]
                rows = [r for r in rows if str(r.get(col)) == want]
            elif v.startswith("in.("):
                wants = set(x.strip('"') for x in v[4:-1].split(","))
                rows = [r for r in rows if str(r.get(col)) in wants]
        return rows

    def _merge(self, row):
        row = dict(row)
        for i, r in enumerate(self.att):
            if r.get("id") == row.get("id"):
                self.att[i] = dict(r, **row)
                return
        self.att.append(row)

    async def handle(self, route):
        req = route.request
        url = req.url
        if req.method == "GET":
            if "king_workspaces" in url:
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(self.ws_rows, ensure_ascii=False))
            if "king_attendance" in url:
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(self._filter(url), ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if req.method == "DELETE":
            self.deletes.append(url)
            return await route.fulfill(status=204, body="")
        body = req.post_data or ""
        self.posts.append({"url": url, "body": body})
        if "king_attendance" in url and body:
            try:
                rows = json.loads(body)
                for r in (rows if isinstance(rows, list) else [rows]):
                    self._merge(r)
            except Exception:
                pass
        return await route.fulfill(status=201, content_type="application/json",
                                   body=json.dumps([json.loads(body)[0]] if body.startswith("[") else [], ensure_ascii=False))

    def att_posts(self, ws_id=None):
        out = [p for p in self.posts if "king_attendance" in p["url"]]
        if ws_id:
            out = [p for p in out if ws_id in p["body"]]
        return out


async def boot(p, db, user, ws, logs, preregs, extra=""):
    b = await p.chromium.launch(**_launch_kw())
    ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    script = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
              "if (!localStorage.getItem('king_user')) localStorage.setItem('king_user',%s);"
              "if (!localStorage.getItem('king_workspaces')) localStorage.setItem('king_workspaces',%s);"
              "if (!localStorage.getItem('king_logs')) localStorage.setItem('king_logs',%s);"
              "if (!localStorage.getItem('king_prereg')) localStorage.setItem('king_prereg',%s);" % (
                  json.dumps(json.dumps(user, ensure_ascii=False)),
                  json.dumps(json.dumps(ws, ensure_ascii=False)),
                  json.dumps(json.dumps(logs, ensure_ascii=False)),
                  json.dumps(json.dumps(preregs, ensure_ascii=False)))) + extra
    await pg.add_init_script(script)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1400)
    return b, pg, errs


async def toast(pg):
    return await pg.evaluate("() => (document.getElementById('toastBox')||{}).textContent || ''")


async def modal_state(pg):
    return await pg.evaluate("""() => {
      const m = document.getElementById('avatarPickerModal');
      if (!m) return {there:false};
      const card = m.querySelector('.avatar-ap-card');
      const r = card ? card.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
      const st = getComputedStyle(m);
      return {there:true, open:m.classList.contains('open'), display:st.display, z:st.zIndex,
              vw:document.documentElement.clientWidth, vh:window.innerHeight,
              left:r.left, right:r.right, top:r.top, bottom:r.bottom, w:r.width, h:r.height,
              title:(document.getElementById('avatarModalTitle')||{}).textContent,
              chips: m.querySelectorAll('.avatar-pick').length,
              applied: Array.from(m.querySelectorAll('.avatar-pick.applied .ap-name')).map(x=>x.textContent),
              locked: m.querySelectorAll('.avatar-pick.locked').length,
              now:(document.getElementById('avatarModalNow')||{}).innerText.replace(/\\s+/g,' '),
              overflow: document.documentElement.scrollWidth};
    }""")


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. 관리자(마스터) — 아바타 모달 ─────────────────────────
            print("[A] 아바타 선택 모달 (관리자/홈)")
            db = FakeDB(ATT_ADMIN, WS_ROWS)
            b, pg, errs = await boot(p, db, MASTER, WS, [], [])
            st = await pg.evaluate("() => (document.getElementById('screenHome').style.display)")
            check("시작: 홈 화면", st == "block", st)
            check("버전 v1.3.20 표기", (await pg.evaluate("() => document.querySelector('.intro-ver').textContent")) == "v1.3.20")
            cur = await pg.evaluate("""() => {
              const img = document.getElementById('homeCharImg');
              const badge = img.parentElement.querySelector('.avatar-edit-badge');
              return {cursor:getComputedStyle(img).cursor, badge: badge ? badge.textContent : '',
                      wrap: img.parentElement.className};
            }""")
            check("이미지 cursor:pointer", cur["cursor"] == "pointer", cur)
            check("이미지 모서리 🎨 배지", cur["badge"] == "🎨", cur)

            m0 = await modal_state(pg)
            check("처음엔 모달 닫힘", m0.get("open") is False, m0)
            await pg.click("#homeCharImg")
            await pg.wait_for_timeout(450)
            m = await modal_state(pg)
            check("이미지 클릭 → 모달 열림", m.get("open") is True and m.get("display") == "flex", m)
            check("모달 제목 '🎨 아바타 선택'", (m.get("title") or "").strip() == "🎨 아바타 선택", m.get("title"))
            check("15개 단계 표시", m.get("chips") == 15, m.get("chips"))
            check("현재 적용 단계 1개 표시", m.get("applied") == ["수습 전사"], m.get("applied"))
            check("모달 z-index 최상위(1100)", m.get("z") == "1100", m.get("z"))
            check("모달 가로 넘침 없음", m.get("overflow") <= 362, m.get("overflow"))
            cx = (m["left"] + m["right"]) / 2
            check("모달 화면 중앙 정렬", abs(cx - m["vw"] / 2) <= 2, (cx, m["vw"]))
            check("모달 세로 화면 안", m["top"] >= 0 and m["bottom"] <= m["vh"] + 1, (m["top"], m["bottom"], m["vh"]))
            # 360px 에서 칩이 카드 밖으로 나가지 않는지 (가로) + 그리드는 카드 안에서 스크롤
            inside = await pg.evaluate("""() => {
              const card = document.querySelector('#avatarPickerModal .avatar-ap-card').getBoundingClientRect();
              const grid = document.getElementById('avatarModalGrid');
              return {
                horiz: Array.from(grid.querySelectorAll('.avatar-pick')).every(b => {
                  const r = b.getBoundingClientRect();
                  return r.left >= card.left - 0.5 && r.right <= card.right + 0.5 && r.width > 40;
                }),
                scrolls: grid.scrollHeight > grid.clientHeight + 4,
                footVisible: (() => { const f = document.querySelector('.avatar-ap-foot').getBoundingClientRect();
                  return f.bottom <= card.bottom + 0.5 && f.top < window.innerHeight; })()
              };
            }""")
            check("360px 칩 가로로 카드 밖 안 나감", inside["horiz"] is True, inside)
            check("단계 그리드만 스크롤(하단 버튼 고정)", inside["scrolls"] is True and inside["footVisible"] is True, inside)
            await pg.screenshot(path=f"{OUT}/01-avatar-modal-home-ko.png")

            # 잠긴 단계 없음(마스터) / 해금된 단계 즉시 적용
            await pg.locator("#avatarModalGrid .avatar-pick").nth(4).click()
            await pg.wait_for_timeout(500)
            ap = await pg.evaluate("""() => ({skin:(getUser()||{}).skinTier,
              src:document.getElementById('homeCharImg').src.split('/').pop(),
              applied:Array.from(document.querySelectorAll('#avatarModalGrid .avatar-pick.applied .ap-name')).map(x=>x.textContent),
              open:document.getElementById('avatarPickerModal').classList.contains('open'),
              now:(document.getElementById('avatarModalNow')||{}).innerText.replace(/\\s+/g,' ')})""")
            check("5단계 선택 → skinTier 5", ap.get("skin") == 5, ap)
            check("5단계 선택 → 홈 이미지 m_5", str(ap.get("src")).startswith("m_5"), ap.get("src"))
            check("모달 내 적용 표시 갱신", ap.get("applied") == ["정예 전사"], ap.get("applied"))
            check("모달 유지(닫히지 않음)", ap.get("open") is True, ap)
            check("모달 현재 이미지 문구 갱신", "정예 전사" in ap.get("now", ""), ap.get("now"))
            tst = await toast(pg)
            check("아바타 적용 토스트", "바꿨어요" in tst, tst)
            await pg.screenshot(path=f"{OUT}/02-avatar-applied-tier5.png")

            # 배경 클릭 → 닫힘
            await pg.mouse.click(6, 6)
            await pg.wait_for_timeout(300)
            check("배경 클릭으로 닫힘", (await modal_state(pg)).get("open") is False)
            # 새로고침 후 유지
            await pg.reload()
            await pg.wait_for_timeout(1400)
            after = await pg.evaluate("""() => ({skin:(getUser()||{}).skinTier,
              src:document.getElementById('homeCharImg').src.split('/').pop()})""")
            check("새로고침 후 skinTier 유지", after.get("skin") == 5, after)
            check("새로고침 후 이미지 유지", str(after.get("src")).startswith("m_5"), after.get("src"))

            # ══ B. 관리자 — 중복 등록 정리 · 확정 카운트 · 취소 버튼 ══════
            print("[B] 캠프 현황: 중복 정리 · 확정/대기 카운트 · 취소 버튼")
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(1600)
            cmp_ = await pg.evaluate("""() => {
              const item = document.querySelector('#wsList .ws-item');
              const sum = document.querySelector('#wsList .camp-live-sum');
              return {
                regLine: item ? Array.from(item.children[0].children).map(x=>x.innerText).find(x=>x.indexOf('출근 등록')>=0) : '',
                sum: sum ? sum.innerText : '',
                rows: Array.from(document.querySelectorAll('#wsList .camp-person')).map(r => r.innerText.replace(/\\s+/g,' ')),
                cancels: Array.from(document.querySelectorAll('#wsList .cp-cancel')).map(b => b.innerText.trim()),
                empty: document.querySelectorAll('#wsList .camp-person').length === 0
              };
            }""")
            print("   ROSTER", json.dumps(cmp_, ensure_ascii=False))
            check("같은 사람 중복 행 1건으로 정리", len(cmp_["rows"]) == 2, cmp_["rows"])
            check("등록 인원 2명 표기", "출근 등록 2명" in (cmp_["regLine"] or ""), cmp_["regLine"])
            check("유용호 행 1개", sum(1 for r in cmp_["rows"] if "유용호" in r) == 1, cmp_["rows"])
            check("출근 확정 1명 → 출근 1명", "출근 1명" in cmp_["sum"], cmp_["sum"])
            check("확정된 사람은 대기에 안 잡힘 (대기 1명)", "대기 1명" in cmp_["sum"], cmp_["sum"])
            check("확정 행에 취소 버튼", cmp_["cancels"] == ["취소"], cmp_["cancels"])
            await pg.screenshot(path=f"{OUT}/03-admin-roster-merged.png", full_page=True)

            # 취소 → 대기로 되돌림
            await pg.locator("#wsList .cp-cancel").first.click()
            await pg.wait_for_timeout(900)
            after_cancel = await pg.evaluate("""() => ({
              sum:(document.querySelector('#wsList .camp-live-sum')||{}).innerText || '',
              cancels:document.querySelectorAll('#wsList .cp-cancel').length,
              rows:Array.from(document.querySelectorAll('#wsList .camp-person')).map(r=>r.innerText.replace(/\\s+/g,' ')),
              regs:getPreRegs().filter(r=>r.wsId==='ws1' && String(r.phone||r.userPhone).indexOf('01067001331')>=0).length})""")
            print("   CANCEL", json.dumps(after_cancel, ensure_ascii=False))
            check("취소 후 출근 0명", "출근 0명" in after_cancel["sum"], after_cancel["sum"])
            check("취소 후 대기 2명", "대기 2명" in after_cancel["sum"], after_cancel["sum"])
            check("취소 후 취소 버튼 없음", after_cancel["cancels"] == 0, after_cancel["cancels"])
            check("취소 후에도 등록 행은 1건", after_cancel["regs"] == 1, after_cancel["regs"])
            check("취소 토스트", "취소했어요" in (await toast(pg)), await toast(pg))
            wpost = [p for p in db.att_posts("ws1") if '"status": "waiting"' in p["body"] or '"status":"waiting"' in p["body"]]
            check("취소가 기존 행 id 로 update", wpost and "ws1_kakao:5228290276" in wpost[-1]["body"],
                  wpost[-1]["body"][:160] if wpost else "no post")
            await pg.screenshot(path=f"{OUT}/04-admin-after-cancel.png", full_page=True)

            # 김대기 확정 → 기존 id 재사용(새 행 INSERT 금지)
            before_posts = len(db.att_posts("ws1"))
            clicked = await pg.evaluate("""() => {
              const row = Array.from(document.querySelectorAll('#wsList .camp-person')).find(r => r.innerText.indexOf('김대기') >= 0);
              const b = row && Array.from(row.querySelectorAll('button')).find(x => x.innerText.trim() === '확정');
              if (b) { b.click(); return true; } return false;
            }""")
            await pg.wait_for_timeout(900)
            check("김대기 확정 버튼 클릭", clicked is True)
            new_posts = db.att_posts("ws1")[before_posts:]
            check("확정 시 새 행 1건만 추가", len(new_posts) == 1, [x["body"][:90] for x in new_posts])
            check("확정도 기존 id 재사용", new_posts and "ws1_01055556666" in new_posts[-1]["body"],
                  new_posts[-1]["body"][:160] if new_posts else "")
            s2 = await pg.evaluate("() => (document.querySelector('#wsList .camp-live-sum')||{}).innerText || ''")
            check("확정 후 출근 1명 · 대기 1명", "출근 1명" in s2 and "대기 1명" in s2, s2)
            await pg.screenshot(path=f"{OUT}/05-admin-confirmed-again.png", full_page=True)

            # ══ C. 일일 출근현황도 중복 없이 1건 ══════════════════════
            await pg.evaluate("() => switchAdminTab('daily')")
            await pg.wait_for_timeout(800)
            dly = await pg.evaluate("""() => ({rows: Array.from(document.querySelectorAll('#dailyListBox .daily-row')).map(r=>r.innerText.replace(/\\s+/g,' ')),
              sum: document.getElementById('campDailySummary').innerText.replace(/\\s+/g,' ')})""")
            print("   DAILY", json.dumps(dly, ensure_ascii=False))
            check("일일 출근현황도 유용호 1건", sum(1 for r in dly["rows"] if "유용호" in r) == 1, dly["rows"])
            check("일일 현황 중복 없음(2명)", len(dly["rows"]) == 2, dly["rows"])
            await pg.screenshot(path=f"{OUT}/06-daily-no-dup.png", full_page=True)

            # ══ D. 10개 언어 키 ══════════════════════════════════════
            print("[D] i18n 10개 언어")
            keys = ["avatar.title", "avatar.current", "avatar.auto", "avatar.my_tier", "avatar.hint",
                    "avatar.picked", "avatar.reverted", "avatar.locked", "btn.unconfirm",
                    "prereg.unconfirmed", "prereg.already", "prereg.already_in", "scan.already"]
            for k in keys:
                row = await pg.evaluate("(k) => (I18N_ROWS[k]||[]).slice()", k)
                check(f"키 {k} 10개 언어·빈칸 없음", isinstance(row, list) and len(row) == 10 and all(str(v).strip() for v in row), row)
            await pg.evaluate("() => setLang('en')")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => { goHome(); openAvatarPicker('home'); }")
            await pg.wait_for_timeout(500)
            en = await modal_state(pg)
            check("영어 모달 제목", "Choose avatar" in (en.get("title") or ""), en.get("title"))
            check("영어 닫기 버튼", (await pg.evaluate("() => document.querySelector('.avatar-ap-done').textContent.trim()")) == "Close")
            await pg.screenshot(path=f"{OUT}/07-avatar-modal-en.png")
            await pg.evaluate("() => { closeAvatarPicker(); setLang('ko'); }")
            errs_a = [e for e in errs if "ERR_FAILED" not in e and "Failed to load resource" not in e]
            check("관리자 파트 콘솔 에러 0", len(errs_a) == 0, errs_a[:3])
            await b.close()

            # ══ E. 근무자 — 중복 신청 방지 + simple-mode 모달 ═══════════
            print("[E] 근무자: 중복 신청 방지 · simple-mode 모달")
            db2 = FakeDB(ATT_W, WS_ROWS + [dict(WS_ROWS[0], id="ws2", name="백사 물류센터 2동")])
            b2, pg2, errs2 = await boot(p2 if False else p, db2, WORKER, WS_W, LOGS_W, [])
            await pg2.evaluate("() => openRole('worker')")
            await pg2.wait_for_timeout(900)

            async def reg_btn(ws_name):
                return await pg2.evaluate("""(nm) => {
                  const row = Array.from(document.querySelectorAll('#preRegList .calc-site-row')).find(r => r.innerText.indexOf(nm) >= 0);
                  const b = row && row.querySelector('button');
                  return b ? {txt:b.innerText.trim(), id:b.getAttribute('onclick')} : null;
                }""", ws_name)

            rb2 = await reg_btn("2동")
            check("2동 등록 버튼 있음", rb2 and rb2["txt"] == "출근 등록", rb2)
            posts_before = len(db2.posts)
            await pg2.evaluate("""() => {
              const row = Array.from(document.querySelectorAll('#preRegList .calc-site-row')).find(r => r.innerText.indexOf('2동') >= 0);
              row.querySelector('button').click();
            }""")
            await pg2.wait_for_timeout(800)
            already = await toast(pg2)
            regs_now = await pg2.evaluate("() => getPreRegs().filter(r=>r.wsId==='ws2').length")
            check("이미 출근한 캠프는 등록 거부", "이미 출근 기록" in already, already)
            check("거부 시 등록 행 0건", regs_now == 0, regs_now)
            check("거부 시 DB INSERT 0건", len(db2.posts) == posts_before, db2.posts[posts_before:])

            # 다른 기기에서 이미 등록된 캠프(ws1) — 로컬은 모른다
            await pg2.evaluate("() => { savePreRegs([]); renderPreRegsWorker(); }")
            dbg = await pg2.evaluate("""() => {
              const row = Array.from(document.querySelectorAll('#preRegList .calc-site-row')).find(r => r.innerText.indexOf('1동') >= 0);
              const b = row && row.querySelector('button');
              return {regs:getPreRegs(), btn:b?b.innerText.trim():null, ons:b?b.getAttribute('onclick'):null};
            }""")
            print("   BEFORE", json.dumps(dbg, ensure_ascii=False))
            posts_before = len(db2.att_posts())
            await pg2.evaluate("""() => {
              const row = Array.from(document.querySelectorAll('#preRegList .calc-site-row')).find(r => r.innerText.indexOf('1동') >= 0);
              row.querySelector('button').click();
            }""")
            await pg2.wait_for_timeout(900)
            regs_now = await pg2.evaluate("() => getPreRegs().filter(r=>r.wsId==='ws1').length")
            newp = db2.att_posts()[posts_before:]
            check("이미 등록된 캠프 → 로컬 1건", regs_now == 1, regs_now)
            check("기존 행 id 재사용(새 id 생성 없음)", newp and "ws1_kakao:9900111" in newp[-1]["body"],
                  newp[-1]["body"][:160] if newp else "")
            check("등록 INSERT 1회만", len(newp) == 1, len(newp))
            await pg2.screenshot(path=f"{OUT}/08-worker-prereg.png", full_page=True)

            # 다시 누르면 취소(중복 추가 없음)
            posts_before = len(db2.att_posts())
            await pg2.evaluate("""() => {
              const row = Array.from(document.querySelectorAll('#preRegList .calc-site-row')).find(r => r.innerText.indexOf('1동') >= 0);
              row.querySelector('button').click();
            }""")
            await pg2.wait_for_timeout(800)
            regs_now = await pg2.evaluate("() => getPreRegs().filter(r=>r.wsId==='ws1').length")
            check("한 번 더 누르면 취소", regs_now == 0, regs_now)
            check("취소 시 새 INSERT 없음", len(db2.att_posts()) == posts_before, db2.att_posts()[posts_before:])

            # simple-mode 에서도 아바타 모달 열림
            await pg2.evaluate("() => saveSettings({simple:true})")
            await pg2.wait_for_timeout(400)
            simple = await pg2.evaluate("""() => ({cls:document.documentElement.classList.contains('simple-mode'),
              tierGuide:getComputedStyle(document.querySelector('#screenWorker details.tier-guide')).display})""")
            check("simple-mode 켜짐", simple["cls"] is True, simple)
            check("simple-mode 에서 등급 아코디언 숨김(기존 동작)", simple["tierGuide"] == "none", simple)
            await pg2.click("#wCharImg")
            await pg2.wait_for_timeout(500)
            sm = await modal_state(pg2)
            check("simple-mode 에서도 모달 열림", sm.get("open") is True and sm.get("display") == "flex", sm)
            check("simple-mode 15개 단계", sm.get("chips") == 15, sm.get("chips"))
            check("simple-mode 가로 넘침 없음", sm.get("overflow") <= 362, sm.get("overflow"))
            check("모달이 화면 안(세로)", sm["top"] >= 0 and sm["bottom"] <= sm["vh"] + 1, (sm["top"], sm["bottom"]))
            await pg2.screenshot(path=f"{OUT}/09-avatar-modal-simple-worker.png")

            # 잠긴 단계 클릭 → 해금 안내, 이미지 그대로
            before_img = await pg2.evaluate("() => document.getElementById('wCharImg').src.split('/').pop()")
            locked_idx = await pg2.evaluate("""() => Array.from(document.querySelectorAll('#avatarModalGrid .avatar-pick')).findIndex(b => b.classList.contains('locked'))""")
            check("잠긴 단계 존재(근무자)", locked_idx >= 0, locked_idx)
            if locked_idx >= 0:
                await pg2.locator("#avatarModalGrid .avatar-pick").nth(locked_idx).click()
                await pg2.wait_for_timeout(500)
                check("잠긴 단계 토스트", "🔒" in (await toast(pg2)), await toast(pg2))
                after_img = await pg2.evaluate("() => document.getElementById('wCharImg').src.split('/').pop()")
                check("잠긴 단계는 이미지 안 바뀜", after_img == before_img, (before_img, after_img))
                await pg2.screenshot(path=f"{OUT}/10-avatar-locked-toast.png")

            # 닫기 버튼
            await pg2.locator("#avatarPickerModal .avatar-ap-done").click()
            await pg2.wait_for_timeout(250)
            check("닫기 버튼으로 닫힘", (await modal_state(pg2)).get("open") is False)
            # Esc 대신 배경 클릭도 확인
            await pg2.click("#wCharImg")
            await pg2.wait_for_timeout(300)
            await pg2.mouse.click(6, 6)
            await pg2.wait_for_timeout(250)
            check("배경 클릭으로 닫힘(simple)", (await modal_state(pg2)).get("open") is False)

            errs_b = [e for e in errs2 if "ERR_FAILED" not in e and "Failed to load resource" not in e]
            check("근무자 파트 콘솔 에러 0", len(errs_b) == 0, errs_b[:3])
            await b2.close()
    finally:
        srv.terminate()

    print(f"\n실패: {len(fails)}")
    for f in fails:
        print(" -", f)
    if fails:
        sys.exit(1)
    print("ALL_OK")


asyncio.run(main())

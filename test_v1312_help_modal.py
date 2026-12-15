"""v1.3.13 — 메뉴 이름 옆 동그란 `?` 도움말 버튼 + 도움말 팝업 검증.

- 각 메뉴 `?` 존재·원형 스타일·클릭 시 화면 이동 없이 모달만 열림
- 도움말 제목·본문·닫기 10개 언어
- 360px 넘침·겹침·2줄 깨짐 없음
- Supabase 는 가짜 응답으로 가로채 운영 DB 쓰기 0회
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

OUT = "/workspace/downloads/chulgeunwang-v1312"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8794
BASE = f"http://127.0.0.1:{PORT}/index.html"

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WORKER = {"name": "응우옌 반 아", "phone": "01011112222", "role": "worker", "birth6": "950312", "nationality": "VN"}
KEY = "01067001331"
WS = [{"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": KEY}]

HELP_KEYS = ["help.home.admin", "help.home.worker", "help.home.tier",
             "help.admin.camps", "help.admin.daily", "help.admin.stats", "help.admin.pay", "help.admin.create",
             "help.worker.scan", "help.worker.prereg", "help.worker.calc", "help.worker.logs",
             "help.set.lang", "help.set.theme", "help.set.nat", "help.set.simple",
             "help.set.haptic", "help.set.reminder"]   # v1.9.23 — help.set.danger 는 '위험 구역' 카드와 함께 없앴다

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    """Supabase REST 를 흉내만 낸다 — GET 은 빈 배열, 쓰기는 기록만."""

    def __init__(self):
        self.posts = []
        self.deletes = []
        self.patches = []

    async def handle(self, route):
        req = route.request
        if req.method == "GET":
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if req.method == "DELETE":
            self.deletes.append(req.url)
            return await route.fulfill(status=204, body="")
        if req.method in ("POST", "PATCH"):
            self.posts.append({"m": req.method, "url": req.url, "body": req.post_data or ""})
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        return await route.fulfill(status=200, content_type="application/json", body="[]")

    def att_posts(self):
        return [p for p in self.posts if "king_attendance" in p["url"]]

    def other_posts(self):
        return [p for p in self.posts if "king_users" not in p["url"]]


async def boot(p, db, user, ws):
    b = await p.chromium.launch(**_launch_kw())
    ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    await pg.add_init_script(
        "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
        "localStorage.setItem('king_user',%s);"
        "localStorage.setItem('king_workspaces',%s);"
        "localStorage.setItem('king_logs','[]');"
        "localStorage.setItem('king_prereg','[]');" % (
            json.dumps(json.dumps(user, ensure_ascii=False)),
            json.dumps(json.dumps(ws, ensure_ascii=False))))
    await pg.goto(BASE)
    await pg.wait_for_timeout(1500)
    return b, pg, errs


async def mstate(pg):
    return await pg.evaluate("""() => {
      const m = document.getElementById('helpModal');
      if (!m) return {there:false};
      const card = m.querySelector('.help-card');
      const r = card.getBoundingClientRect();
      return {there:true, open:m.classList.contains('open'), display:getComputedStyle(m).display,
              z:getComputedStyle(m).zIndex,
              vw:document.documentElement.clientWidth, vh:window.innerHeight,
              left:r.left, right:r.right, top:r.top, bottom:r.bottom,
              title:(document.getElementById('helpTitle')||{}).textContent,
              kicker:(document.getElementById('helpKicker')||{}).textContent,
              ok:(document.getElementById('helpOkBtn')||{}).textContent,
              lines:Array.from(m.querySelectorAll('.help-line')).map(x => x.innerText.replace(/\\s+/g,' ').trim()),
              nums:Array.from(m.querySelectorAll('.help-line .hl-no')).map(x => x.textContent.trim()),
              bodyScrolls:(()=>{const b=document.getElementById('helpBody'); return b.scrollHeight > b.clientHeight + 2;})(),
              overflow:document.documentElement.scrollWidth};
    }""")


async def circle(pg, sel):
    return await pg.evaluate("""(s) => {
      const el = document.querySelector(s);
      if (!el) return null;
      const r = el.getBoundingClientRect();
      const st = getComputedStyle(el);
      return {w:r.width, h:r.height, br:st.borderTopLeftRadius, display:st.display,
              role:el.getAttribute('role') || el.tagName.toLowerCase(), txt:el.textContent.trim(),
              dataHelp:el.getAttribute('data-help')};
    }""", sel)


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            db = FakeDB()
            b, pg, errs = await boot(p, db, MASTER, WS)

            # ══ A. 홈 — 역할 버튼 `?` : 팝업만 열리고 화면 이동 없음 ══════
            print("[A] 홈 화면 역할 버튼")
            check("버전 v1.3.24 표기", (await pg.evaluate("() => document.querySelector('.intro-ver').textContent")) == "v1.3.24")
            check("시작: 홈 화면", (await pg.evaluate("() => document.getElementById('screenHome').style.display")) == "block")
            q_all = await pg.evaluate("() => document.querySelectorAll('.help-q').length")
            check("홈에서 ? 버튼 3개 이상", q_all >= 3, q_all)
            c = await circle(pg, ".role-admin .help-q")
            check("사업자용 ? 존재", c is not None, c)
            check("? 원형(border-radius 50%)", c and c["br"] == "50%", c and c["br"])
            check("? 크기 18~22px", c and 18 <= c["w"] <= 22 and 18 <= c["h"] <= 22, c and (c["w"], c["h"]))
            check("? 글자 '?'", c and c["txt"] == "?", c and c["txt"])
            check("? role=button", c and c["role"] == "button", c and c["role"])

            m0 = await mstate(pg)
            check("처음엔 도움말 닫힘", m0.get("open") is False, m0)
            await pg.click(".role-admin .help-q")
            await pg.wait_for_timeout(400)
            m = await mstate(pg)
            check("사업자용 ? 클릭 → 팝업 열림", m.get("open") is True and m.get("display") == "flex", m)
            check("팝업 z-index 최상위(1150)", m.get("z") == "1150", m.get("z"))
            check("제목 = 사업자용 (v1.3.20 라벨 개편)", (m.get("title") or "").strip() == "사업자용", m.get("title"))
            check("상단 라벨 ❓ 도움말", "도움말" in (m.get("kicker") or ""), m.get("kicker"))
            check("본문: 기능 안내 1줄 + 2단계 + ※", len(m.get("lines") or []) == 4, m.get("lines"))
            check("번호 1·2 매김(기능 안내 줄은 번호 없음)", (m.get("nums") or [])[:3] == ["1", "2", "※"], m.get("nums"))
            check("본문에 기능 나열(캠프 관리 · QR 및 GPS 설정) — 카드에서 도움말로 이동", "캠프 관리 · QR 및 GPS 설정" in " ".join(m.get("lines") or []) and "현장" in " ".join(m.get("lines") or []), m.get("lines"))
            check("닫기 버튼 '확인'", (m.get("ok") or "").strip() == "확인", m.get("ok"))
            check("팝업 화면 안(가로)", m["left"] >= 0 and m["right"] <= m["vw"] + 0.5, (m["left"], m["right"], m["vw"]))
            check("팝업 화면 안(세로)", m["top"] >= 0 and m["bottom"] <= m["vh"] + 1, (m["top"], m["bottom"], m["vh"]))
            check("가로 넘침 없음", m.get("overflow") <= 362, m.get("overflow"))
            after = await pg.evaluate("""() => ({home:document.getElementById('screenHome').style.display,
              admin:document.getElementById('screenAdmin').style.display,
              biz:document.getElementById('bizUpgradeModal').classList.contains('open')})""")
            check("? 클릭해도 화면 이동 없음", after["home"] == "block" and after["admin"] == "none" and after["biz"] is False, after)
            await pg.screenshot(path=f"{OUT}/01-help-home-admin-ko.png")

            # 닫기: 확인 버튼
            await pg.locator("#helpOkBtn").click()
            await pg.wait_for_timeout(250)
            check("확인 버튼으로 닫힘", (await mstate(pg)).get("open") is False)

            # 근무자용 ? → 팝업만, 화면 이동 없음
            await pg.click(".role-worker .help-q")
            await pg.wait_for_timeout(400)
            mw = await mstate(pg)
            check("근무자용 ? 클릭 → 팝업 열림", mw.get("open") is True, mw)
            check("제목 = 근무자용", (mw.get("title") or "").strip() == "근무자용", mw.get("title"))
            nav = await pg.evaluate("""() => ({worker:document.getElementById('screenWorker').style.display,
              home:document.getElementById('screenHome').style.display})""")
            check("? 클릭해도 근무자 화면 이동 없음", nav["worker"] == "none" and nav["home"] == "block", nav)
            await pg.screenshot(path=f"{OUT}/02-help-home-worker-ko.png")

            # 배경 클릭 → 닫힘
            await pg.mouse.click(6, 6)
            await pg.wait_for_timeout(250)
            check("배경 클릭으로 닫힘", (await mstate(pg)).get("open") is False)
            # Esc → 닫힘
            await pg.click(".role-admin .help-q")
            await pg.wait_for_timeout(300)
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(250)
            check("Esc 로 닫힘", (await mstate(pg)).get("open") is False)

            # 등급 안내 아코디언(summary) 안 ? → 아코디언 안 열리고 팝업만
            det0 = await pg.evaluate("() => document.querySelector('#screenHome details.tier-guide').open")
            await pg.click("#screenHome .tier-guide summary .help-q")
            await pg.wait_for_timeout(400)
            mt = await mstate(pg)
            det1 = await pg.evaluate("() => document.querySelector('#screenHome details.tier-guide').open")
            check("등급 안내 ? 클릭 → 팝업 열림", mt.get("open") is True, mt)
            check("제목에 '등급 안내'", "등급 안내" in (mt.get("title") or ""), mt.get("title"))
            check("아코디언이 함께 열리지 않음", det0 is False and det1 is False, (det0, det1))
            await pg.screenshot(path=f"{OUT}/03-help-tier-guide.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)

            # 키보드 Enter 로도 열림
            await pg.evaluate("() => document.querySelector('.role-admin .help-q').focus()")
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(350)
            check("키보드 Enter 로 팝업 열림", (await mstate(pg)).get("open") is True)
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)

            # ══ B. 관리자 — 탭·배너 `?` : 탭 전환 없이 팝업 ════════════
            print("[B] 관리자 화면 탭·새 캠프 생성")
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(1300)
            tabs = await pg.evaluate("""() => [...document.querySelectorAll('.admin-tabs .seg-btn')].map(b => {
              const r = b.getBoundingClientRect(); const q = b.querySelector('.help-q');
              const qr = q ? q.getBoundingClientRect() : null;
              const lb = b.querySelector('span[data-i18n]');
              const lr = lb ? lb.getBoundingClientRect() : null;
              return {txt:b.textContent.trim(), q:!!q, qw:qr?Math.round(qr.width):null,
                      qInside:qr?(qr.left>=r.left-0.5 && qr.right<=r.right+0.5 && qr.top>=r.top-0.5 && qr.bottom<=r.bottom+0.5):null,
                      w:Math.round(r.width), h:Math.round(r.height),
                      labelLines:lr?Math.round(lr.height/parseFloat(getComputedStyle(lb).lineHeight||15)):null,
                      labelH:lr?Math.round(lr.height):null};
            })""")
            print("   TABS", json.dumps(tabs, ensure_ascii=False))
            check("관리자 탭 4개 모두 ? 있음", len(tabs) == 4 and all(t["q"] for t in tabs), tabs)
            check("? 가 탭 사각형 안에 있음", all(t["qInside"] for t in tabs), tabs)
            check("탭 글자 한 줄(2줄 안 깨짐)", all((t["labelH"] or 0) <= 20 for t in tabs), tabs)
            check("탭끼리 겹치지 않음",
                  await pg.evaluate("""() => {const rs=[...document.querySelectorAll('.admin-tabs .seg-btn')]
                    .map(b=>b.getBoundingClientRect());
                    return rs.every((r,i)=>rs.every((s,j)=>i===j || r.right<=s.left+0.5 || s.right<=r.left+0.5 || r.bottom<=s.top+0.5 || s.bottom<=r.top+0.5));}"""))
            twrap = await pg.evaluate("""() => {const w=document.querySelector('.admin-tabs');
              return {scroll:w.scrollWidth, client:w.clientWidth, doc:document.documentElement.scrollWidth};}""")
            check("탭 줄 가로 스크롤 없음", twrap["scroll"] <= twrap["client"] + 1, twrap)
            check("문서 가로 넘침 없음(360)", twrap["doc"] <= 362, twrap)

            # 캠프 현황 탭이 활성인 상태에서 '일일 출근현황 ?' 클릭 → 탭이 바뀌면 안 됨
            before = await pg.evaluate("""() => ({list:document.getElementById('adminPanelList').style.display,
              daily:document.getElementById('adminPanelDaily').style.display,
              active:(document.querySelector('.admin-tabs .seg-btn.active-admin')||{}).id})""")
            await pg.click("#adminMenuDaily .help-q")
            await pg.wait_for_timeout(400)
            md = await mstate(pg)
            after = await pg.evaluate("""() => ({list:document.getElementById('adminPanelList').style.display,
              daily:document.getElementById('adminPanelDaily').style.display,
              active:(document.querySelector('.admin-tabs .seg-btn.active-admin')||{}).id})""")
            check("일일 출근현황 ? → 팝업 열림", md.get("open") is True, md)
            check("팝업 제목 = 일일 출근현황", "일일 출근현황" in (md.get("title") or ""), md.get("title"))
            check("? 클릭 시 탭 전환 안 됨", before == after, (before, after))
            await pg.screenshot(path=f"{OUT}/04-help-admin-tab-daily.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)

            # 새 캠프 생성 배너 ?
            await pg.evaluate("() => switchAdminTab('list')")
            await pg.wait_for_timeout(400)
            await pg.click(".new-camp-banner .help-q")
            await pg.wait_for_timeout(400)
            mb = await mstate(pg)
            creat = await pg.evaluate("() => document.getElementById('adminPanelCreate').style.display")
            check("새 캠프 생성 ? → 팝업 열림", mb.get("open") is True, mb)
            check("제목 = 새 캠프 생성", "새 캠프 생성" in (mb.get("title") or ""), mb.get("title"))
            check("? 클릭 시 캠프 생성 화면으로 안 감", creat == "none", creat)
            check("새 캠프 본문 4줄(3단계+※)", len(mb.get("lines") or []) == 4, mb.get("lines"))
            await pg.screenshot(path=f"{OUT}/05-help-new-camp.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)

            # 나머지 탭 ? 도 각각 확인
            for tid, needle in [("#adminMenuList", "캠프 현황"), ("#adminMenuStats", "데이터 누적"), ("#adminMenuPay", "일당 정산")]:
                await pg.click(f"{tid} .help-q")
                await pg.wait_for_timeout(300)
                mm = await mstate(pg)
                check(f"{needle} ? 팝업 열림·제목 일치", mm.get("open") is True and needle in (mm.get("title") or ""),
                      (mm.get("open"), mm.get("title")))
                await pg.keyboard.press("Escape")
                await pg.wait_for_timeout(150)
            await pg.screenshot(path=f"{OUT}/06-admin-camp-list.png", full_page=True)

            # ══ C. 근무자 — 카드 제목 `?` : 카메라 안 켜지고 팝업만 ═══════
            print("[C] 근무자 화면 카드")
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(800)
            heads = await pg.evaluate("""() => [...document.querySelectorAll('#screenWorker .card-head')].map(h => {
              const hd=h.querySelector('h2'); const q=h.querySelector('.help-q');
              const hr=hd.getBoundingClientRect(); const qr=q?q.getBoundingClientRect():null;
              return {t:hd.textContent.trim(), q:!!q,
                      sameRow: qr ? Math.abs((qr.top+qr.height/2)-(hr.top+hr.height/2)) <= 6 : null,
                      overflow: h.scrollWidth > h.clientWidth + 1};})""")
            print("   HEAD", json.dumps(heads, ensure_ascii=False))
            check("근무자 카드 5개 모두 ? 있음", len(heads) == 5 and all(h["q"] for h in heads), heads)
            check("? 가 제목과 같은 줄", all(h["sameRow"] for h in heads), heads)
            check("제목 줄 넘침 없음", all(not h["overflow"] for h in heads), heads)

            await pg.click("#screenWorker .card-head .help-q")  # 첫 카드 = 캐릭터 성장 → 등급 안내 도움말
            await pg.wait_for_timeout(350)
            check("캐릭터 카드 ? → 팝업 열림", (await mstate(pg)).get("open") is True)
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)

            await pg.click("xpath=//h2[@data-i18n='worker.scan_title']/parent::div/span[contains(@class,'help-q')]")
            await pg.wait_for_timeout(400)
            ms = await mstate(pg)
            cam = await pg.evaluate("() => document.getElementById('camWrap').style.display")
            check("QR 카메라 ? → 팝업 열림", ms.get("open") is True, ms)
            check("제목 = QR 카메라 출퇴근", "QR 카메라" in (ms.get("title") or ""), ms.get("title"))
            check("? 클릭 시 카메라 안 켜짐", cam == "none", cam)
            check("QR 본문 3단계", len(ms.get("lines") or []) == 3, ms.get("lines"))
            await pg.screenshot(path=f"{OUT}/07-help-worker-scan.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)

            # 급여 계산기
            await pg.click("xpath=//h2[@data-i18n='worker.calc']/parent::div/span[contains(@class,'help-q')]")
            await pg.wait_for_timeout(350)
            mc = await mstate(pg)
            check("급여 계산기 ? → 팝업 열림", mc.get("open") is True and "급여" in (mc.get("title") or ""), (mc.get("open"), mc.get("title")))
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)

            # ══ D. 설정 — 섹션 제목 `?` ═════════════════════════════════
            print("[D] 설정 화면")
            await pg.evaluate("() => goHome(); openSettings()")
            await pg.wait_for_timeout(600)
            sh = await pg.evaluate("""() => [...document.querySelectorAll('#screenSettings .card-head')].map(h => ({
              t:h.querySelector('h2').textContent.trim(), q:!!h.querySelector('.help-q')}))""")
            print("   SET", json.dumps(sh, ensure_ascii=False))
            # v1.3.17 '👑 사업자 승인 관리' + v1.3.18 '📊 운영 현황' 카드가 master 에게 더 보인다(총 11개)
            check("설정 섹션 11개(master) 모두 ? 있음", len(sh) == 11 and all(x["q"] for x in sh), sh)
            simple0 = await pg.evaluate("() => document.documentElement.classList.contains('simple-mode')")
            await pg.click("xpath=//h2[@data-i18n='set.simple']/parent::div/span[contains(@class,'help-q')]")
            await pg.wait_for_timeout(400)
            msim = await mstate(pg)
            simple1 = await pg.evaluate("() => document.documentElement.classList.contains('simple-mode')")
            check("간단 모드 ? → 팝업 열림", msim.get("open") is True and "간단 모드" in (msim.get("title") or ""), (msim.get("open"), msim.get("title")))
            check("? 클릭 시 간단 모드 토글 안 됨", simple0 == simple1, (simple0, simple1))
            check("설정 화면 유지", (await pg.evaluate("() => document.getElementById('screenSettings').style.display")) == "block")
            await pg.screenshot(path=f"{OUT}/08-help-settings-simple.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(200)
            await pg.screenshot(path=f"{OUT}/09-settings-with-help.png", full_page=True)

            # ══ E. 10개 언어 — 키·제목·본문·닫기 버튼 ══════════════════
            print("[E] i18n 10개 언어")
            for k in HELP_KEYS:
                row = await pg.evaluate("(k) => (I18N_ROWS[k]||[]).slice()", k)
                ok = isinstance(row, list) and len(row) == 10 and all(str(v).strip() for v in row)
                check(f"키 {k} 10개 언어·빈칸 없음", ok, row)
            for k in ["help.kicker", "help.ok"]:
                row = await pg.evaluate("(k) => (I18N_ROWS[k]||[]).slice()", k)
                check(f"키 {k} 10개 언어", isinstance(row, list) and len(row) == 10 and all(str(v).strip() for v in row), row)

            seen = {}
            for code in ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]:
                await pg.evaluate("(c) => setLang(c)", code)
                await pg.wait_for_timeout(200)
                await pg.evaluate("() => { closeSettings(); goHome(); openHelp(null,'home.admin'); }")
                await pg.wait_for_timeout(350)
                mm = await mstate(pg)
                lines = mm.get("lines") or []
                seen[code] = {"title": mm.get("title"), "ok": mm.get("ok"), "kicker": mm.get("kicker"),
                              "lines": len(lines), "first": (lines[0] if lines else ""),
                              "overflow": mm.get("overflow")}
                print(f"   {code}", json.dumps(seen[code], ensure_ascii=False))
                check(f"{code}: 제목·본문·닫기 모두 번역됨",
                      bool((mm.get("title") or "").strip()) and len(lines) >= 3 and bool((mm.get("ok") or "").strip()),
                      seen[code])
                check(f"{code}: 가로 넘침 없음", mm.get("overflow") <= 362, mm.get("overflow"))
                if code in ("en", "vi", "km"):
                    await pg.screenshot(path=f"{OUT}/10-help-home-admin-{code}.png")
                await pg.evaluate("() => closeHelp()")
                await pg.wait_for_timeout(120)
            check("한국어와 영어 제목이 다름", seen["ko"]["title"] != seen["en"]["title"], (seen["ko"]["title"], seen["en"]["title"]))
            check("영어 닫기 버튼 = OK", seen["en"]["ok"].strip() == "OK", seen["en"]["ok"])
            check("언어별 본문이 서로 다름(ko·vi·km)",
                  len({seen[c]["first"] for c in ("ko", "vi", "km")}) == 3,
                  [seen[c]["first"] for c in ("ko", "vi", "km")])

            # 언어 바꾼 뒤에도 팝업 제목이 번역 키를 따라간다
            await pg.evaluate("() => setLang('ko')")
            await pg.wait_for_timeout(200)
            await pg.evaluate("() => { goHome(); openHelp(null,'home.admin'); }")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => setLang('en')")
            await pg.wait_for_timeout(300)
            re_t = await pg.evaluate("() => document.getElementById('helpTitle').textContent")
            check("팝업 열린 채 언어 바꾸면 제목도 바뀜", re_t.strip() == "For business", re_t)
            await pg.evaluate("() => { closeHelp(); setLang('ko'); }")
            await pg.wait_for_timeout(200)

            # ══ F. 콘솔 에러·DB 쓰기 ══════════════════════════════════
            errs_a = [e for e in errs if "ERR_FAILED" not in e and "Failed to load resource" not in e]
            check("콘솔/페이지 에러 0", len(errs_a) == 0, errs_a[:3])
            check("도움말만 써서 출근/캠프 DB 쓰기 0회", len(db.att_posts()) == 0 and len(db.other_posts()) == 0 and len(db.deletes) == 0,
                  ([p["url"] for p in db.att_posts()], [p["url"] for p in db.other_posts()], db.deletes[:1]))
            check("가입자 정보 자동저장 외 쓰기 없음",
                  all("king_users" in x["url"] for x in db.posts), [x["url"] for x in db.posts][:3])
            await b.close()

            # ══ G. 근무자 계정에서도 같은 동작 ══════════════════════════
            print("[G] 근무자 계정")
            db2 = FakeDB()
            b2, pg2, errs2 = await boot(p, db2, WORKER, WS)
            check("근무자 계정 홈", (await pg2.evaluate("() => document.getElementById('screenHome').style.display")) == "block")
            await pg2.click(".role-worker .help-q")
            await pg2.wait_for_timeout(400)
            mw2 = await mstate(pg2)
            check("근무자 계정 ? → 팝업만", mw2.get("open") is True and
                  (await pg2.evaluate("() => document.getElementById('screenWorker').style.display")) == "none")
            await pg2.keyboard.press("Escape")
            await pg2.wait_for_timeout(200)
            await pg2.evaluate("() => openRole('worker')")
            await pg2.wait_for_timeout(700)
            await pg2.click("xpath=//h2[@data-i18n='worker.prereg']/parent::div/span[contains(@class,'help-q')]")
            await pg2.wait_for_timeout(350)
            mp = await mstate(pg2)
            check("근무자 현장 출근 등록 ? 팝업", mp.get("open") is True and "출근 등록" in (mp.get("title") or ""), (mp.get("open"), mp.get("title")))
            await pg2.screenshot(path=f"{OUT}/11-worker-prereg-help.png")
            errs_b = [e for e in errs2 if "ERR_FAILED" not in e and "Failed to load resource" not in e]
            check("근무자 콘솔 에러 0", len(errs_b) == 0, errs_b[:3])
            check("근무자 출근/캠프 DB 쓰기 0회", len(db2.att_posts()) == 0 and len(db2.other_posts()) == 0 and len(db2.deletes) == 0,
                  ([p["url"] for p in db2.att_posts()], db2.deletes[:1]))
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

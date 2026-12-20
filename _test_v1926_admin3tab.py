"""v1.9.26 검증 — 사업자(관리자) 모드 3탭 단순화

  1) 하단 3탭 today(오늘·기본) · camps(캠프) · pay(정산), home 탭/패널 제거, switchAdminTab('home') → today 호환
  2) 상단 바 ← 뒤로 · 🏠 역할 선택 · ↻ 3버튼, ⏮ 처음으로 제거
  3) openExport() 버튼은 정산 탭 대표 1개만
  4) 오늘 캠프 0곳일 때만 ➕ 새 캠프 만들기 CTA 노출 · 1곳 이상이면 숨김
  5) 일반 사업자: 마스터 도구/승인 대기 배지 없음 · 마스터(대기 1건+)만 배지 노출 + ⚙ 설정 → 👑 마스터 도구(운영 현황·승인 관리)
  6) 10개 언어 라벨 · 390×844 스크린샷 · JS 콘솔 오류 0

로컬 저장소 파일을 Playwright 라우터로 물리고 운영 Supabase 요청은 전부 가로채 모의 응답만 준다(외부 네트워크·운영 DB 쓰기 0회).

    python3 _test_v1926_admin3tab.py
"""
import asyncio, json, mimetypes, os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "http://local.test"
OUT = "/workspace/downloads/chulgeunon-v1926"
os.makedirs(OUT, exist_ok=True)

NOW = datetime.now(ZoneInfo("Asia/Seoul"))
TODAY = NOW.strftime("%Y-%m-%d")
YDAY = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")

BIZ = {"name": "김사장", "phone": "01055556666", "role": "admin", "adminApproved": True,
       "userKey": "01055556666", "bizNo": "1234567890", "bizName": "김물류", "gender": "M",
       "birth6": "800101", "nationality": "KR"}
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin",
          "userKey": "01067001331", "bizNo": "01067001331", "gender": "M",
          "birth6": "830918", "nationality": "KR"}

PAYS = {"일반직": 110000, "특수보직1": 120000, "특수보직2": 130000}
USERS = {"rows": []}          # 승인 관리 목록 모의 (fetchApproveUsers 응답)

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  OK   " if ok else "  FAIL ") + name + ((" · " + str(detail)) if detail else ""), flush=True)


def mime_for(path):
    mt, _ = mimetypes.guess_type(path)
    if not mt:
        mt = "application/javascript" if path.endswith((".js", ".mjs")) else "application/octet-stream"
    if mt.startswith("text/") or mt in ("application/javascript", "application/json"):
        mt += "; charset=utf-8"
    return mt


def pending_row(i, name="승인대기"):
    return {"user_key": "0109999000%d" % i, "name": "%s%d" % (name, i), "phone": "0109999000%d" % i,
            "role": "admin", "biz_no": "999-99-0000%d" % i, "biz_name": "대기상사%d" % i,
            "is_master": False, "profile": {"adminRequested": True, "adminRequestedAt": "2026-12-20T01:00:00Z"}}


async def install(ctx):
    async def handler(route):
        req = route.request
        url = req.url
        if "sojlcsdrmgqxykokocoj.supabase.co" in url:      # 운영 DB는 절대 건드리지 않는다
            if req.method != "GET":
                return await route.fulfill(status=201, content_type="application/json", body="[]")
            body = "[]"
            if "rest/v1/king_users" in url and "select=user_key" in url:
                body = json.dumps(USERS["rows"], ensure_ascii=False)   # 승인 관리 목록
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if url.startswith(ORIGIN):
            path = url[len(ORIGIN):].split("?")[0].split("#")[0]
            if path.startswith("/king"):
                path = path[len("/king"):] or "/"
            if path in ("", "/"):
                path = "/index.html"
            fp = os.path.join(ROOT, path.lstrip("/"))
            if os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return await route.fulfill(status=200, content_type=mime_for(fp), body=f.read())
            return await route.fulfill(status=404, body="not found")
        return await route.fulfill(status=200, content_type="application/javascript", body="")
    await ctx.route("**/*", handler)


async def boot(pg, user):
    await pg.evaluate("()=>{localStorage.clear();}")
    await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", user)
    await pg.reload()
    await pg.wait_for_timeout(1700)
    try:
        if await pg.is_visible(".role-pick-admin"):
            await pg.click(".role-pick-admin")
            await pg.wait_for_timeout(1500)
    except Exception:
        pass
    # 처음 자동 동기화가 끝난 뒤에는 동기화를 비워 둔다 (모의 빈 DB가 시드 기록을 지우지 않게)
    try:
        await pg.evaluate("()=>{window.syncAll = async () => {};}")
    except Exception:
        pass


def ws(wid, name, date):
    return {"id": wid, "date": date, "name": name, "gps": {"lat": 37.272, "lng": 127.443},
            "gpsRadius": 150, "pays": dict(PAYS)}


def seed(today, wss, logs):
    return "()=>{%s}" % (
        "localStorage.setItem('king_workspaces',JSON.stringify(%s));"
        "localStorage.setItem('king_logs',JSON.stringify(%s));"
        "localStorage.setItem('king_prereg','[]');"
        % (json.dumps(wss, ensure_ascii=False), json.dumps(logs, ensure_ascii=False)))


STATE = """() => {
  const vis = el => !!(el && el.getClientRects().length && getComputedStyle(el).display !== 'none');
  const d = id => document.getElementById(id);
  const tabs = [...document.querySelectorAll('#adminTabBar .ad-tab')].map(b => [b.getAttribute('data-tab'), b.innerText.trim(), b.getAttribute('aria-selected'), b.classList.contains('on')]);
  const nav = [...document.querySelectorAll('#adminNavDuo button')].map(b => [b.id, b.innerText.trim(), b.getAttribute('aria-label') || b.getAttribute('title') || '']);
  const panel = id => (d(id) ? getComputedStyle(d(id)).display : null);
  return {
    tabs, nav,
    navText: (document.getElementById('adminNavDuo') || {}).innerText || '',
    homeEl: !!d('adTabHome'),
    homeTab: !!document.querySelector('#adminTabBar [data-tab=home]'),
    panels: { today: panel('adTabToday'), camps: panel('adTabCamps'), pay: panel('adTabPay') },
    on: (document.querySelector('#adminTabBar .ad-tab.on') || {}).getAttribute ? document.querySelector('#adminTabBar .ad-tab.on').getAttribute('data-tab') : null,
    qrInToday: !!(d('adTabToday') && d('adTabToday').querySelector('#adHomeQrBtn')),
    todayExportInToday: !!(d('adTabToday') && d('adTabToday').querySelector('#tdExportBtn')),
    newCampBtn: d('todayNewCampBtn') ? getComputedStyle(d('todayNewCampBtn')).display : null,
    newCampBtnVis: vis(d('todayNewCampBtn')),
    hint: (d('adHomeQrHint') || {}).textContent || '',
    count: (d('tdCount') || {}).textContent || '',
    working: (d('tdWorking') || {}).textContent || '',
    done: (d('tdDone') || {}).textContent || '',
    wait: (d('tdWait') || {}).textContent || '',
    waitPillVis: vis(d('tdWaitPill')),
    tdRows: document.querySelectorAll('#tdList .td-row').length,
    masterRow: !!d('adminMasterRow'),
    masterTools: d('masterToolsCard') ? getComputedStyle(d('masterToolsCard')).display : null,
    masterToolsVis: vis(d('masterToolsCard')),
    masterToolsText: (d('masterToolsCard') || {}).innerText || '',
    badgeVis: vis(d('tdApproveBadge')),
    badgeText: (d('tdApproveBadge') || {}).innerText || '',
    exportClicks: [...document.querySelectorAll('[onclick*="openExport"]')].map(e => ({ id: e.id, inPay: !!(e.closest('#adTabPay')), inStats: !!e.closest('#adminPanelStats'), inDaily: !!e.closest('#adminPanelDaily'), text: e.innerText.trim() })),
    payInPay: !!(d('adTabPay') && d('adTabPay').querySelector('#payExportBtn')),
    payHead: !!(d('adTabPay') && d('adTabPay').querySelector('#adPayHeadCard')),
    monthPay: (d('adHomePay') || {}).textContent || '',
    dailyInPay: !!(d('adTabPay') && d('adTabPay').querySelector('#adminPanelDaily')),
    dailyDisp: panel('adminPanelDaily'),
    createDisp: panel('adminPanelCreate'),
    listDisp: panel('adminPanelList'),
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    hero: (d('heroTitle') || {}).textContent || ''
  };
}"""


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        # ══ 1) 일반 사업자 (승인됨 · 마스터 아님) ════════════════════
        USERS["rows"] = [pending_row(1), pending_row(2)]
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)
        await install(ctx)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        await pg.goto(ORIGIN + "/king/?t=26a")
        await boot(pg, BIZ)
        s = await pg.evaluate(STATE)
        print("tabs:", s["tabs"])
        print("nav :", s["nav"])
        check("하단 탭 3개 = today·camps·pay", [t[0] for t in s["tabs"]] == ["today", "camps", "pay"], [t[0] for t in s["tabs"]])
        check("탭 라벨 = 오늘 · 캠프 · 정산", [t[1] for t in s["tabs"]] == ["오늘", "캠프", "정산"], [t[1] for t in s["tabs"]])
        check("home 탭 버튼 제거 · adTabHome 패널 제거", (not s["homeTab"]) and (not s["homeEl"]), (s["homeTab"], s["homeEl"]))
        check("기본 진입은 today 탭", s["on"] == "today" and s["panels"]["today"] == "block" and s["panels"]["camps"] == "none" and s["panels"]["pay"] == "none" and s["tabs"][0][2] == "true", (s["on"], s["panels"]))
        check("상단 바 3버튼 = ← 뒤로 · 🏠 역할 선택 · ↻", [n[1] for n in s["nav"]] == ["← 뒤로", "🏠 역할 선택", "↻"], s["nav"])
        check("상단 바에 '처음으로'·adminIntroBtn 없음", "처음으로" not in s["navText"] and "⏮" not in s["navText"], s["navText"])
        check("↻ 버튼에 새로고침 라벨(title/aria)", "새로고침" in (s["nav"][2][2] if len(s["nav"]) > 2 else ""), s["nav"][2] if len(s["nav"]) > 2 else None)
        check("오늘 탭 최상단에 오늘 캠프 QR 버튼", s["qrInToday"])
        check("오늘 탭에 엑셀 내보내기 버튼", s["todayExportInToday"])
        check("일반 사업자: 마스터 도구 숨김 · adminMasterRow 없음", (s["masterTools"] == "none") and (not s["masterRow"]), (s["masterTools"], s["masterRow"]))
        check("일반 사업자: 승인 대기 배지 숨김", not s["badgeVis"], s["badgeText"])
        check("openExport() 버튼은 정산 탭 1곳뿐", len(s["exportClicks"]) == 1 and s["exportClicks"][0]["inPay"] and s["exportClicks"][0]["inStats"] is False,
              s["exportClicks"])
        check("정산 탭 상단에 이번 달 누적 인건비 + 월 정산서 대표 버튼", s["payHead"] and s["payInPay"])
        check("일일 출근현황(adminPanelDaily)은 정산 탭 안으로 이동", s["dailyInPay"])
        await pg.evaluate("()=>switchAdminTab('pay')")
        await pg.wait_for_timeout(300)
        sp = await pg.evaluate(STATE)
        check("정산 탭에서 일일 출근현황 패널 표시", sp["dailyInPay"] and sp["dailyDisp"] == "block", sp["dailyDisp"])
        await pg.evaluate("()=>switchAdminTab('today')")
        await pg.wait_for_timeout(300)
        check("390px 가로 넘침 없음(오늘 탭)", s["overflowX"] <= 0, s["overflowX"])

        # 오늘 캠프 1곳 + 출근 기록 → 숫자 3칸·명단·CTA 숨김
        logs = [
            {"date": TODAY, "wsId": "ws01", "wsName": "셰프푸드 1동", "userName": "김봉식", "name": "김봉식",
             "phone": "01011110001", "userPhone": "01011110001", "workerType": "일반직",
             "nationality": "KR", "birth6": "830415", "dailyPay": 110000, "pay": 110000, "mode": "출근", "time": "07:52:10"},
            {"date": TODAY, "wsId": "ws01", "wsName": "셰프푸드 1동", "userName": "김봉식", "name": "김봉식",
             "phone": "01011110001", "userPhone": "01011110001", "workerType": "일반직",
             "nationality": "KR", "birth6": "830415", "dailyPay": 110000, "pay": 110000, "mode": "퇴근", "time": "17:05:33"},
            {"date": TODAY, "wsId": "ws01", "wsName": "셰프푸드 1동", "userName": "쏨차이", "name": "쏨차이",
             "phone": "01011110002", "userPhone": "01011110002", "workerType": "일반직",
             "nationality": "TH", "birth6": "920711", "dailyPay": 110000, "pay": 110000, "mode": "출근", "time": "08:03:41"},
        ]
        await pg.evaluate(seed(TODAY, [ws("ws01", "셰프푸드 1동", TODAY)], logs))
        await pg.evaluate("()=>switchAdminTab('today')")
        await pg.wait_for_timeout(400)
        s = await pg.evaluate(STATE)
        print("today(1camp):", {k: s[k] for k in ("hint", "count", "working", "done", "wait", "waitPillVis", "tdRows", "newCampBtnVis", "monthPay")})
        check("오늘 캠프 1곳: QR 힌트 '1곳'", "1곳" in s["hint"], s["hint"])
        check("오늘 캠프 1곳+: 새 캠프 CTA 숨김", not s["newCampBtnVis"] and s["newCampBtn"] == "none", s["newCampBtn"])
        check("숫자 3칸: 출근 중 1 · 퇴근 완료 1 · 대기 0 (대기 칸 노출)", (s["working"], s["done"], s["wait"], s["waitPillVis"]) == ("1", "1", "0", True),
              (s["working"], s["done"], s["wait"], s["waitPillVis"]))
        check("당일 출근자 명단 2명", s["tdRows"] == 2 and s["count"] == "2", (s["tdRows"], s["count"]))
        check("이번 달 누적 인건비 표시(정산 탭 값)", "220,000" in s["monthPay"], s["monthPay"])
        await pg.screenshot(path=f"{OUT}/today-tab.png")

        # 오늘 캠프 0곳(어제 캠프만 있음) → CTA 노출
        await pg.evaluate(seed(TODAY, [ws("ws00", "어제 캠프", YDAY)], logs[:1]))
        await pg.evaluate("()=>switchAdminTab('today')")
        await pg.wait_for_timeout(400)
        s = await pg.evaluate(STATE)
        print("today(0camp):", {k: s[k] for k in ("hint", "newCampBtnVis", "newCampBtn")})
        check("오늘 캠프 0곳: QR 힌트 '오늘 캠프 없음'", "오늘 캠프 없음" in s["hint"], s["hint"])
        check("오늘 캠프 0곳: ➕ 새 캠프 만들기 CTA 노출", s["newCampBtnVis"] and "새 캠프 만들기" in (await pg.inner_text("#todayNewCampBtn")),
              await pg.inner_text("#todayNewCampBtn"))
        cta_fit = await pg.evaluate("""()=>{const b=document.getElementById('todayNewCampBtn');const r=b.getBoundingClientRect();return {sw:b.scrollWidth,cw:b.clientWidth,w:Math.round(r.width),vw:document.documentElement.clientWidth,pad:getComputedStyle(b).paddingLeft};}""")
        check("CTA 한 줄·잘림 없음(버튼 폭 안)", cta_fit["sw"] <= cta_fit["cw"] + 1 and cta_fit["w"] <= cta_fit["vw"] and cta_fit["pad"] != "0px", cta_fit)
        await pg.screenshot(path=f"{OUT}/today-tab-0camp.png")
        await pg.click("#todayNewCampBtn")
        await pg.wait_for_timeout(400)
        s = await pg.evaluate(STATE)
        check("CTA 누르면 캠프 탭 새 캠프 폼으로", s["on"] == "camps" and s["panels"]["camps"] == "block" and s["createDisp"] == "block" and s["listDisp"] == "none",
              (s["on"], s["panels"], s["createDisp"], s["listDisp"]))

        # 탭 전환 · 호환 매핑
        await pg.evaluate("()=>switchAdminTab('home')")
        await pg.wait_for_timeout(300)
        s = await pg.evaluate(STATE)
        check("switchAdminTab('home') → today 매핑(하위 호환)", s["on"] == "today" and s["panels"]["today"] == "block" and s["panels"]["camps"] == "none" and s["panels"]["pay"] == "none",
              (s["on"], s["panels"]))
        await pg.evaluate(seed(TODAY, [ws("ws01", "셰프푸드 1동", TODAY), ws("ws02", "백사 물류 2동", TODAY)], logs))
        await pg.evaluate("()=>switchAdminTab('camps')")
        await pg.wait_for_timeout(500)
        s = await pg.evaluate(STATE)
        check("캠프 탭: 목록 카드 + 새 캠프 배너", s["on"] == "camps" and s["panels"]["camps"] == "block" and s["listDisp"] == "block" and s["createDisp"] == "none", (s["panels"], s["listDisp"], s["createDisp"]))
        camps_txt = await pg.inner_text("#adTabCamps")
        check("캠프 탭에 '새 캠프 생성' 토글과 캠프 이름", ("새 캠프 생성" in camps_txt) and ("셰프푸드 1동" in camps_txt), camps_txt[:80])
        await pg.screenshot(path=f"{OUT}/camps-tab.png")

        await pg.evaluate("()=>switchAdminTab('list')")
        await pg.wait_for_timeout(200)
        s = await pg.evaluate(STATE)
        check("옛 'list' → 캠프 목록", s["on"] == "camps" and s["listDisp"] == "block", s["on"])
        await pg.evaluate("()=>switchAdminTab('create')")
        await pg.wait_for_timeout(200)
        s = await pg.evaluate(STATE)
        check("옛 'create' → 캠프 생성 폼", s["on"] == "camps" and s["createDisp"] == "block", s["on"])

        await pg.evaluate("()=>switchAdminTab('pay')")
        await pg.wait_for_timeout(600)
        s = await pg.evaluate(STATE)
        print("pay:", {k: s[k] for k in ("on", "panels", "dailyDisp", "monthPay")})
        check("정산 탭: 정산표·통계·일일출근현황 모두 표시", s["on"] == "pay" and s["panels"]["pay"] == "block" and s["dailyDisp"] == "block" and s["panels"]["today"] == "none",
              (s["on"], s["panels"], s["dailyDisp"]))
        pay_txt = await pg.inner_text("#adTabPay")
        check("정산 탭: 월 정산서 내보내기 버튼 1개(대표)", pay_txt.count("월 정산서 내보내기") == 1, pay_txt.count("월 정산서 내보내기"))
        check("정산 탭: 보직별 일당 정산표·데이터 누적 카드 존재",
              await pg.evaluate("()=>!!(document.querySelector('#adTabPay #adminPanelPay') && document.querySelector('#adTabPay #adminPanelPay #adminPaySummary') && document.querySelector('#adTabPay #adminPanelStats'))"))
        await pg.screenshot(path=f"{OUT}/pay-tab.png")

        # 월 정산서 버튼 동작
        await pg.click("#payExportBtn")
        await pg.wait_for_timeout(400)
        exp = await pg.evaluate("()=>({open:document.getElementById('exportModal').classList.contains('open')})")
        check("📤 월 정산서 내보내기 → 정산서 모달 열림", exp["open"], exp)
        await pg.evaluate("()=>closeExport()")
        await pg.wait_for_timeout(200)

        # 옛 'stats'/'daily' 매핑
        await pg.evaluate("()=>switchAdminTab('stats')")
        await pg.wait_for_timeout(300)
        s = await pg.evaluate(STATE)
        check("옛 'stats' → 정산 탭", s["on"] == "pay" and s["panels"]["pay"] == "block", s["on"])
        await pg.evaluate("()=>switchAdminTab('daily')")
        await pg.wait_for_timeout(300)
        s = await pg.evaluate(STATE)
        check("옛 'daily' → 정산 탭(일일 출근현황)", s["on"] == "pay" and s["dailyDisp"] == "block" and "일일 출근현황" in s["hero"], (s["on"], s["hero"]))

        # 상단 바 ↻ 동작 (syncAll 은 비어 있음)
        await pg.click("#adminRefreshBtn")
        await pg.wait_for_timeout(500)
        toast = await pg.evaluate("()=>{const t=document.getElementById('toastBox');return t&&t.style.display!=='none'?t.textContent:'';}")
        check("상단 바 ↻ 누르면 갱신 토스트", "갱신" in toast, toast)

        # 일반 사업자 설정 화면 — 마스터 도구 숨김
        await pg.evaluate("()=>openSettings()")
        await pg.wait_for_timeout(600)
        st = await pg.evaluate("""()=>{const c=document.getElementById('masterToolsCard');return {exists:!!c, disp:c?getComputedStyle(c).display:null, vis:!!(c&&c.getClientRects().length), bodyTxt:document.body.innerText||''};}""")
        check("일반 사업자 ⚙ 설정: 마스터 도구 카드 없음(display:none)", st["exists"] and st["disp"] == "none" and not st["vis"], st["disp"])
        check("일반 사업자 화면 글자에 '마스터 도구'·'운영 현황'·'승인 관리' 없음", "마스터 도구" not in st["bodyTxt"] and "운영 현황" not in st["bodyTxt"] and "승인 관리" not in st["bodyTxt"], st["bodyTxt"][:80])
        await pg.screenshot(path=f"{OUT}/settings-biz.png")

        # 다국어 키 전수
        keys = ["atab.today", "atab.camps", "atab.pay", "btn.role_select", "camps.new_camp_cta",
                "stats.export_btn", "master.tools_title", "master.tools_note", "master.pending_badge"]
        miss = await pg.evaluate("""(keys)=>{
          const out = [];
          keys.forEach(k => {
            const row = I18N_ROWS[k];
            if (!row) { out.push(k + ':MISSING'); return; }
            if (row.length !== 10) out.push(k + ':len' + row.length);
            row.forEach((v,i) => { if (!v || !String(v).trim()) out.push(k + ':' + i); });
          });
          return out;
        }""", keys)
        check("새/변경 i18n 키 9개 × 10언어 전부 채워짐", not miss, miss)
        await pg.evaluate("()=>setLang('en')")
        await pg.wait_for_timeout(500)
        en = await pg.evaluate("""()=>({
            tabs:[...document.querySelectorAll('#adminTabBar .ad-tab')].map(b=>b.innerText.trim()),
            role: document.getElementById('adminHomeBtn').innerText.trim(),
            head:(document.getElementById('adHomePay') ? document.getElementById('adHomePay').textContent : '')
        })""")
        check("EN: 탭 = Today · Camps · Pay", en["tabs"] == ["Today", "Camps", "Pay"], en["tabs"])
        check("EN: 역할 선택 버튼 = 🏠 Choose role", en["role"] == "🏠 Choose role", en["role"])
        await pg.evaluate("()=>setLang('ko')")
        await pg.wait_for_timeout(400)
        check("일반 사업자 화면 JS/콘솔 오류 0", not errs, errs[:3])

        # 360px 좁은 화면 넘침 확인
        await pg.evaluate("()=>{hideAllScreens();document.getElementById('screenAdmin').style.display='block';switchAdminTab('today');}")
        await pg.set_viewport_size({"width": 360, "height": 780})
        await pg.wait_for_timeout(500)
        w360 = await pg.evaluate(STATE)
        check("360px 오늘 탭 가로 넘침 없음", w360["overflowX"] <= 0, w360["overflowX"])
        await pg.set_viewport_size({"width": 390, "height": 844})
        await ctx.close()

        # ══ 2) 마스터 + 승인 대기 1건 ════════════════════════════
        USERS["rows"] = [pending_row(1)]
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)
        await install(ctx)
        pg = await ctx.new_page()
        errs2 = []
        pg.on("pageerror", lambda e: errs2.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs2.append("console:" + m.text) if m.type == "error" else None)
        await pg.goto(ORIGIN + "/king/?t=26b")
        await boot(pg, MASTER)
        # 승인 목록 로드(비동기) 기다림
        try:
            await pg.wait_for_function("()=>{const b=document.getElementById('tdApproveBadge');return b && getComputedStyle(b).display!=='none';}", timeout=6000)
        except Exception:
            pass
        s = await pg.evaluate(STATE)
        print("master badge:", {k: s[k] for k in ("badgeVis", "badgeText", "masterTools", "on")})
        check("마스터 + 대기 1건: 오늘 탭 상단 승인 대기 배지 노출", s["badgeVis"] and "승인 대기 1건" in s["badgeText"], s["badgeText"])
        await pg.screenshot(path=f"{OUT}/today-tab-master-badge.png")
        await pg.click("#tdApproveBadge")
        await pg.wait_for_timeout(700)
        ap = await pg.evaluate("()=>{const m=document.getElementById('approveModal');return {open:!!(m&&m.classList.contains('open'))};}")
        check("승인 대기 배지 → 승인 관리 모달 열림", ap["open"], ap)
        await pg.evaluate("()=>closeApprove()")
        await pg.wait_for_timeout(300)

        # ⚙ 설정 → 👑 마스터 도구 (운영 현황 · 승인 관리)
        await pg.evaluate("()=>openSettings()")
        await pg.wait_for_timeout(600)
        mt = await pg.evaluate("""()=>{
          const c = document.getElementById('masterToolsCard');
          const btns = c ? [...c.querySelectorAll('button')].map(b => [b.innerText.trim(), b.getAttribute('onclick')]) : [];
          return {exists:!!c, disp:c?getComputedStyle(c).display:null, vis:!!(c&&c.getClientRects().length), txt:(c||{}).innerText||'', btns,
                  oldOps:!!document.getElementById('masterOpsSetCard'), oldSet:!!document.getElementById('masterSetCard')};
        }""")
        print("master tools:", mt)
        check("마스터 ⚙ 설정: 👑 마스터 도구 카드 노출", mt["exists"] and mt["disp"] != "none" and mt["vis"] and "마스터 도구" in mt["txt"])
        check("마스터 도구 안에 운영 현황(openOps)·승인 관리(openApprove)", ("운영 현황" in mt["txt"]) and ("승인 관리" in mt["txt"]) and
              any("openOps" in (b[1] or "") for b in mt["btns"]) and any("openApprove" in (b[1] or "") for b in mt["btns"]), mt["btns"])
        check("옛 masterOpsSetCard·masterSetCard 카드 중복 제거", (not mt["oldOps"]) and (not mt["oldSet"]), (mt["oldOps"], mt["oldSet"]))
        await pg.evaluate("()=>{const c=document.getElementById('masterToolsCard'); if(c&&c.scrollIntoView){c.scrollIntoView({block:'center'});}}")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/settings-master.png")
        # 버튼 동작 확인(운영 현황 · 승인 관리)
        await pg.evaluate("()=>openOps()")
        await pg.wait_for_timeout(900)
        ops = await pg.evaluate("()=>{const m=document.getElementById('opsStatsModal');return {open:!!(m&&m.classList.contains('open'))};}")
        check("마스터 도구 → 운영 현황 모달 열림", ops["open"], ops)
        await pg.evaluate("()=>closeOps()")
        await pg.wait_for_timeout(300)
        check("마스터 화면 JS/콘솔 오류 0", not errs2, errs2[:3])
        await ctx.close()

        # ══ 3) 마스터 + 승인 대기 0건 → 배지 숨김 ═════════════════
        USERS["rows"] = []
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2, is_mobile=True, has_touch=True)
        await install(ctx)
        pg = await ctx.new_page()
        errs3 = []
        pg.on("pageerror", lambda e: errs3.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs3.append("console:" + m.text) if m.type == "error" else None)
        await pg.goto(ORIGIN + "/king/?t=26c")
        await boot(pg, MASTER)
        await pg.wait_for_timeout(2500)
        s = await pg.evaluate(STATE)
        check("마스터 + 대기 0건: 승인 대기 배지 숨김", not s["badgeVis"], s["badgeText"])
        check("마스터(0건)도 설정 마스터 도구 카드는 노출", s["masterTools"] != "none", s["masterTools"])
        await pg.evaluate("()=>openSettings()")
        await pg.wait_for_timeout(500)
        st3 = await pg.evaluate("""()=>{const c=document.getElementById('masterToolsCard');return {disp:c?getComputedStyle(c).display:null, txt:(c||{}).innerText||''};}""")
        check("마스터 설정: 승인 대기 0명 표시", "승인 대기 0명" in st3["txt"], st3["txt"][:120])
        check("마스터(0건) 화면 JS/콘솔 오류 0", not errs3, errs3[:3])
        await ctx.close()

        await br.close()

    print("\n%d 통과 · %d 실패" % (len(PASS), len(FAIL)))
    if FAIL:
        print("실패:", FAIL)
        sys.exit(1)


asyncio.run(main())

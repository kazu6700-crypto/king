"""v1.3.16 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 차단해 운영 DB 를 건드리지 않는다.

- 배포본 버전 v1.3.16 (인트로 · DB 배지)
- 상단 헤더 [화면명][🔒 숨김][💾 저장][⚙ 설정] 360px 한 줄 · 저장 버튼 왼쪽
- 기본 잠금: 홈 카드 `누적 ***원 · N단계` / `다음 레벨까지 ***원`, 근무자 화면 계산기·사업장별·출근 등록 일당 모두 `***원`
- 🔒 클릭 → 비번 설정 모달 → 저장하면 바로 해제(🔓 표시) · 다시 클릭하면 즉시 재잠금
- 새로고침하면 다시 기본 잠금
- 360x800 스크린샷 저장
"""
import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1316"
os.makedirs(OUT, exist_ok=True)
LIVE = "https://kazu6700-crypto.github.io/king/?cb=" + str(int(asyncio.get_event_loop().time() * 1000)) + "&v=1316"

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR"}
LOGS = [
    {"wsId": "ws1", "wsName": "1번 현장", "date": "2026-12-03", "time": "08:12:03", "mode": "출근", "name": "김근무",
     "phone": "01022223333", "userPhone": "01022223333", "workerType": "일반직", "dailyPay": 150000, "pay": 150000},
    {"wsId": "ws1", "wsName": "1번 현장", "date": "2026-12-03", "time": "17:03:41", "mode": "퇴근", "name": "김근무",
     "phone": "01022223333", "userPhone": "01022223333", "workerType": "일반직", "dailyPay": 150000, "pay": 150000},
    {"wsId": "ws2", "wsName": "2번 현장", "date": "2026-12-04", "time": "08:20:19", "mode": "출근", "name": "김근무",
     "phone": "01022223333", "userPhone": "01022223333", "workerType": "일반직", "dailyPay": 180000, "pay": 180000},
]
WS = [{"id": "ws1", "date": "2026-12-03", "name": "1번", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "kakao:5228290276"},
      {"id": "ws2", "date": "2026-12-04", "name": "2번", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "kakao:5228290276"}]

BLOCKED = []

STATE = """() => {
  const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x: +r.x.toFixed(1), right: +r.right.toFixed(1), cy: +(r.y + r.height / 2).toFixed(1)}; };
  const btn = document.getElementById('payLockBtn');
  return {
    lockText: btn ? btn.textContent.trim() : null,
    lockShown: btn ? getComputedStyle(btn).display !== 'none' : false,
    lockBox: box(btn), saveBox: box(document.getElementById('saveInfoBtn')),
    titleBox: box(document.getElementById('heroTitle')),
    homeEarned: txt('homeCharEarned'), homeNext: txt('homeCharNext'),
    calcTotal: txt('calcTotalPay'), calcNet: txt('calcNetPay'),
    site: txt('workerSiteCalc'), pre: txt('preRegList'),
    docW: document.documentElement.scrollWidth,
    homeText: (document.getElementById('screenHome') || {}).innerText || '',
    workerText: (document.getElementById('screenWorker') || {}).innerText || ''
  };
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()

        async def block(route):
            BLOCKED.append(route.request.url)
            await route.abort()

        ctx = await b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", block)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        await pg.add_init_script(
            "localStorage.clear(); sessionStorage.clear(); localStorage.setItem('king_lang','ko');"
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);"
            "localStorage.setItem('king_workspaces',%s);"
            "localStorage.setItem('king_logs',%s);" % (
                json.dumps(json.dumps(WORKER, ensure_ascii=False)),
                json.dumps(json.dumps(WS, ensure_ascii=False)),
                json.dumps(json.dumps(LOGS, ensure_ascii=False))))
        await pg.goto(LIVE)
        await pg.wait_for_timeout(2800)

        ver = await pg.evaluate("() => ({intro: (document.querySelector('.intro-ver')||{}).textContent, bad: (document.getElementById('dbBadge')||{}).textContent})")
        print("LIVE_VER", json.dumps(ver, ensure_ascii=False))
        assert ver["intro"].strip() == "v1.3.16", ver
        assert "v1.3.16" in (ver["bad"] or ""), ver

        s0 = await pg.evaluate(STATE)
        print("LIVE_HOME", json.dumps({k: s0[k] for k in ("lockText", "lockShown", "homeEarned", "homeNext", "docW")}, ensure_ascii=False))
        assert s0["lockShown"] and s0["lockText"] == "🔒 숨김", s0
        assert s0["homeEarned"] == "누적 ***원 · 1단계" and s0["homeNext"] == "다음 레벨까지 ***원", s0
        assert "330,000" not in s0["homeText"] and "150,000" not in s0["homeText"], s0["homeText"]
        assert s0["docW"] <= 360, s0["docW"]
        assert s0["titleBox"]["right"] <= s0["lockBox"]["x"] + 0.5 and s0["lockBox"]["right"] <= s0["saveBox"]["x"] + 0.5, s0
        assert abs(s0["lockBox"]["cy"] - s0["saveBox"]["cy"]) <= 1.5, s0
        await pg.screenshot(path=f"{OUT}/live-17-home-locked-360x800.png")

        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(1500)
        w0 = await pg.evaluate(STATE)
        print("LIVE_WORKER", json.dumps({k: w0[k] for k in ("calcTotal", "calcNet", "lockText")}, ensure_ascii=False))
        assert w0["calcTotal"] == "***원", w0
        assert "***원" in (w0["calcNet"] or ""), w0["calcNet"]
        assert "***원" in (w0["pre"] or "") and "150,000" not in (w0["workerText"] or ""), w0["pre"]
        await pg.screenshot(path=f"{OUT}/live-18-worker-locked-360x800.png", full_page=True)

        await pg.click("#payLockBtn")
        await pg.wait_for_timeout(600)
        m0 = await pg.evaluate("""() => ({
          open: document.getElementById('payPassModal').classList.contains('open'),
          title: (document.getElementById('ppTitle')||{}).textContent.trim(),
          newBox: getComputedStyle(document.getElementById('ppNewBox')).display,
          docW: document.documentElement.scrollWidth })""")
        print("LIVE_MODAL", json.dumps(m0, ensure_ascii=False))
        assert m0["open"] and m0["title"] == "🔒 금액 숨기기 비밀번호 설정" and m0["newBox"] == "block", m0
        assert m0["docW"] <= 362, m0
        await pg.screenshot(path=f"{OUT}/live-19-setup-modal-360x800.png")

        await pg.fill("#ppNew", "2468")
        await pg.fill("#ppConfirm", "2468")
        await pg.click("#ppSaveBtn")
        await pg.wait_for_timeout(3600)   # 토스트가 사라진 뒤 헤더(🔓 표시)까지 보이게
        u0 = await pg.evaluate(STATE)
        print("LIVE_UNLOCKED", json.dumps({k: u0[k] for k in ("lockText", "calcTotal", "calcNet")}, ensure_ascii=False))
        assert u0["lockText"] == "🔓 표시" and u0["calcTotal"] == "330,000원", u0
        await pg.screenshot(path=f"{OUT}/live-20-worker-unlocked-360x800.png", full_page=True)

        await pg.click("#payLockBtn")
        await pg.wait_for_timeout(700)
        r0 = await pg.evaluate(STATE)
        assert r0["lockText"] == "🔒 숨김" and r0["calcTotal"] == "***원", r0

        await pg.reload()
        await pg.wait_for_timeout(2800)
        f0 = await pg.evaluate(STATE)
        print("LIVE_RELOAD", json.dumps({k: f0[k] for k in ("lockText", "homeEarned")}, ensure_ascii=False))
        assert f0["lockText"] == "🔒 숨김" and f0["homeEarned"] == "누적 ***원 · 1단계", f0
        await pg.screenshot(path=f"{OUT}/live-21-after-reload-360x800.png")

        noise = ("Access is denied", "ERR_FAILED", "Failed to load resource", "net::ERR")
        errs = [e for e in errs if not any(x in e for x in noise)]
        print("PAGEERRORS", errs)
        print("BLOCKED", len(BLOCKED), "all_supabase", all("sojlcsdrmgqxykokocoj" in u for u in BLOCKED))
        assert not errs, errs
        assert BLOCKED and all("sojlcsdrmgqxykokocoj" in u for u in BLOCKED), BLOCKED
        await b.close()
        print("LIVE_OK")


asyncio.run(main())

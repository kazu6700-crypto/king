"""v1.3.15 라이브(GitHub Pages) 읽기 전용 확인 — Supabase 요청은 전부 차단해 운영 DB 를 건드리지 않는다.

- 배포본 버전 v1.3.15 (인트로 · DB 배지 · 설정 하단)
- ⚙ 설정에 `🔐 삭제 비밀번호` 항목(미설정 안내 · 설정하기 버튼 · ? 도움말)
- 캠프 카드 `삭제` → `#deleteWsModal` 안전 확인 모달(이름·날짜·주소·출근 인원·경고)
- 삭제 비밀번호 미설정 → `지금 설정하기` 안내, 영구 삭제 실행 불가
- 10개 언어 모달 문구 · 360px 넘침 없음
"""
import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1315"
os.makedirs(OUT, exist_ok=True)
LIVE = "https://kazu6700-crypto.github.io/king/?cb=" + str(int(asyncio.get_event_loop().time() * 1000)) + "&v=1315"
DATE = "2026-12-10"
MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
OWNER = "kakao:5228290276"
WS = [{"id": "lws1", "date": DATE, "name": "1번", "gps": {"lat": 37.3055, "lng": 127.4660}, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000},
       "shortAddress": "이천시 백사면 모전리", "ownerKey": OWNER}]

BLOCKED = []
LANGS = ["en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]

MODAL = """() => {
  const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const del = document.getElementById('dwsDelBtn');
  return {
    open: document.getElementById('deleteWsModal').classList.contains('open'),
    name: txt('dwsName'), date: txt('dwsDate'), addr: txt('dwsAddr'), inNow: txt('dwsIn'), warn: txt('dwsWarn'),
    need: getComputedStyle(document.getElementById('dwsNeedPass')).display,
    box: getComputedStyle(document.getElementById('dwsPassBox')).display,
    setNow: txt('dwsSetNowBtn'), delText: del.textContent.trim(), delDisabled: del.disabled,
    title: txt('dwsTitle'), hint: txt('dwsHint'),
    docW: document.documentElement.scrollWidth,
    cardW: Math.round(document.querySelector('#deleteWsModal .modal-card').getBoundingClientRect().width)
  };
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()

        async def block(route):
            BLOCKED.append(route.request.url)
            await route.abort()

        ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", block)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        await pg.add_init_script(
            "localStorage.clear(); sessionStorage.clear(); localStorage.setItem('king_lang','ko');"
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);"
            "localStorage.setItem('king_workspaces',%s);" % (
                json.dumps(json.dumps(MASTER, ensure_ascii=False)), json.dumps(json.dumps(WS, ensure_ascii=False))))
        await pg.goto(LIVE)
        await pg.wait_for_timeout(2600)

        ver = await pg.evaluate("() => ({intro: (document.querySelector('.intro-ver')||{}).textContent, mysql: (document.getElementById('dbBadge')||{}).textContent})")
        print("LIVE_VER", json.dumps(ver, ensure_ascii=False))
        assert ver["intro"].strip() == "v1.3.15", ver
        assert "v1.3.15" in (ver["mysql"] or ""), ver

        # 설정 — 삭제 비밀번호 항목
        await pg.evaluate("() => { enterAdmin(); openSettings(); }")
        await pg.wait_for_timeout(1200)
        st = await pg.evaluate("""() => ({
          title: (document.querySelector('#delPassState') ? 'ok' : null),
          state: (document.getElementById('delPassState')||{}).textContent.trim(),
          btn: (document.getElementById('delPassBtn')||{}).textContent.trim(),
          help: !!document.querySelector('#screenSettings .card-head span[data-help="set.delpass"]'),
          foot: (document.querySelector('.settings-foot')||{}).textContent.trim().split('\\n')[0]
        })""")
        print("LIVE_SET", json.dumps(st, ensure_ascii=False))
        assert st["title"] == "ok", st
        assert st["state"] == "아직 설정 안 함 · 캠프를 지울 수 없어요", st
        assert st["btn"] == "설정하기", st
        assert st["help"] is True, st
        assert "v1.3.15" in (st["foot"] or ""), st
        await pg.screenshot(path=f"{OUT}/live-06-settings-delpass.png")

        # 설정 모달 열기/닫기
        await pg.click("#delPassBtn")
        await pg.wait_for_timeout(500)
        dp = await pg.evaluate("""() => ({
          open: document.getElementById('delPassModal').classList.contains('open'),
          title: (document.getElementById('dpTitle')||{}).textContent.trim(),
          desc: (document.getElementById('dpDesc')||{}).textContent.trim(),
          docW: document.documentElement.scrollWidth })""")
        print("LIVE_DP", json.dumps(dp, ensure_ascii=False))
        assert dp["open"] and dp["title"] == "🔐 삭제 비밀번호" and dp["desc"], dp
        assert dp["docW"] <= 362, dp
        await pg.screenshot(path=f"{OUT}/live-07-delpass-setup.png")
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(300)

        # 캠프 카드 → 삭제 모달 (운영 DB 차단 상태, 기기 캐시 캠프만)
        await pg.evaluate("() => { closeSettings(); enterAdmin(); switchAdminTab('list'); }")
        await pg.wait_for_timeout(1400)
        n = await pg.evaluate("() => document.querySelectorAll('#wsList .ws-item').length")
        print("LIVE_CARDS", n)
        assert n == 1, n
        await pg.click("#wsList .ws-item:nth-child(1) .ws-actions button:last-child")
        await pg.wait_for_timeout(600)
        m = await pg.evaluate(MODAL)
        print("LIVE_MODAL", json.dumps(m, ensure_ascii=False))
        assert m["open"] is True, m
        assert m["name"] == "베이스캠프명 : 1번", m
        assert m["date"] == DATE and m["addr"] == "이천시 백사면 모전리", m
        assert "되돌릴 수 없습니다" in (m["warn"] or ""), m
        assert m["need"] == "block" and m["box"] == "none", m
        assert m["setNow"] == "지금 설정하기" and m["delText"] == "영구 삭제", m
        assert m["docW"] <= 362 and m["cardW"] <= 340, m
        await pg.screenshot(path=f"{OUT}/live-08-delete-modal-ko.png")
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(300)

        # 10개 언어
        rows = await pg.evaluate("() => I18N_ROWS")
        for k in ("delws.title", "delws.warn", "delws.no_pass", "btn.delete_forever", "set.delpass",
                  "dp.title", "dp.err_len", "delws.wrong"):
            row = rows.get(k) or []
            assert len(row) == 10 and all(str(v).strip() for v in row), (k, row)
        lang = {}
        for code in LANGS:
            await pg.evaluate("(c) => setLang(c)", code)
            await pg.wait_for_timeout(300)
            await pg.click("#wsList .ws-item:nth-child(1) .ws-actions button:last-child")
            await pg.wait_for_timeout(400)
            s = await pg.evaluate(MODAL)
            lang[code] = {"title": s["title"], "warn": s["warn"][:40], "w": s["docW"]}
            assert s["open"] and s["title"] and s["title"] != "🗑️ 베이스캠프 삭제", (code, s)
            assert "되돌릴 수 없습니다" not in s["warn"], (code, s["warn"])
            assert s["docW"] <= 362 and s["cardW"] <= 340, (code, s["docW"], s["cardW"])
            if code == "en":
                await pg.screenshot(path=f"{OUT}/live-09-delete-modal-en.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(250)
        print("LIVE_LANGS", json.dumps(lang, ensure_ascii=False))

        noise = ("Access is denied", "ERR_FAILED", "Failed to load resource", "net::ERR")
        errs = [e for e in errs if not any(x in e for x in noise)]
        print("PAGEERRORS", errs)
        print("BLOCKED", len(BLOCKED), "all_supabase", all("sojlcsdrmgqxykokocoj" in u for u in BLOCKED))
        assert not errs, errs
        assert BLOCKED and all("sojlcsdrmgqxykokocoj" in u for u in BLOCKED), BLOCKED
        await b.close()
        print("LIVE_OK")


asyncio.run(main())

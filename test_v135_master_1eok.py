import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v136"
os.makedirs(OUT, exist_ok=True)

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918"}
NORMAL = {"name": "김테스트", "phone": "01012345678", "role": "worker", "birth6": "830918", "workerType": "일반직"}
WS = [
    {"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": None, "gpsRadius": 150,
     "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"},
]
LOGS = [
    {"date": "2026-12-10", "time": "08:01:00", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "출근",
     "name": "유용호", "phone": "01067001331", "userName": "유용호", "userPhone": "01067001331",
     "workerType": "특수보직1", "dailyPay": 180000, "pay": 180000},
    {"date": "2026-12-10", "time": "08:20:00", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "출근",
     "name": "김테스트", "phone": "01012345678", "userName": "김테스트", "userPhone": "01012345678",
     "workerType": "일반직", "dailyPay": 180000, "pay": 180000},
]


async def load(pg, user):
    await pg.goto("about:blank")
    await pg.add_init_script(
        "sessionStorage.setItem('king_intro_seen','1');"
        "localStorage.setItem('king_user',%s);"
        "localStorage.setItem('king_workspaces',%s);"
        "localStorage.setItem('king_logs',%s);"
        % (json.dumps(json.dumps(user, ensure_ascii=False)),
           json.dumps(json.dumps(WS, ensure_ascii=False)),
           json.dumps(json.dumps(LOGS, ensure_ascii=False)))
    )
    await pg.goto("file:///workspace/work/attendance/king-repo/index.html")
    await pg.wait_for_timeout(1200)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 400, "height": 1000}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", lambda r: asyncio.ensure_future(r.abort()))
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        # ── 1) 마스터 계정 상태값
        await load(pg, MASTER)
        st = await pg.evaluate("""() => {
          const s = getCharState(getLogs().filter(l => dg(l.phone) === dg(getUser().phone)));
          return {total: s.totalEarned, lv: s.lv, tier: s.tier.tier, name: s.tier.name,
                  maxed: s.maxed, pct: s.pct, rem: s.rem, isMaster: s.isMaster};
        }""")
        print("MASTER_STATE", json.dumps(st, ensure_ascii=False))
        assert st["total"] == 100000000, st
        assert st["lv"] == 150 and st["tier"] == 15 and st["name"] == "출근왕", st
        assert st["maxed"] is True and st["pct"] == 100 and st["rem"] == 0, st

        # ── 2) 홈 성장 카드 문구
        # v1.3.16 — 금액 숨기기 기본 잠금: 마스터 카드도 처음엔 가려진다. 카드 문구 검증을 위해 이 화면만 해제
        masked0 = await pg.evaluate("() => (document.getElementById('homeCharEarned')||{}).textContent")
        assert masked0 == "누적 ***원 · 15단계", masked0
        await pg.evaluate("() => { PAY_UNLOCKED = true; renderHomeCharacter(); }")
        await pg.wait_for_timeout(250)
        home = await pg.evaluate("""() => ({
          visible: !!document.getElementById('screenHome') && document.getElementById('screenHome').style.display !== 'none',
          lv: (document.getElementById('homeCharLv')||{}).textContent,
          earned: (document.getElementById('homeCharEarned')||{}).textContent,
          next: (document.getElementById('homeCharNext')||{}).textContent,
          img: document.getElementById('homeCharImg').getAttribute('src'),
          fill: document.getElementById('homeCharFill').style.width,
          unlocked: document.querySelectorAll('#homeTierGrid .tier-chip:not(.locked)').length,
          locked: document.querySelectorAll('#homeTierGrid .tier-chip.locked').length
        })""")
        print("HOME_CARD", json.dumps(home, ensure_ascii=False))
        assert home["lv"] == "Lv.MAX", home
        assert "100,000,000" in home["earned"] and "15단계" in home["earned"], home
        assert "MAX" in home["next"], home
        assert home["unlocked"] == 15 and home["locked"] == 0, home
        assert home["img"].startswith("chars/m_15.jpg"), home

        # 대표님 확인용 ①: 홈 성장 카드
        await pg.locator(".home-hero").first.scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await pg.locator(".home-hero").first.screenshot(path=f"{OUT}/master-home-card-1eok.png")
        print("CARD_SHOT ok")

        # ── 3) 등급 안내(details) 펼쳐 15단계 전부 해금 확인
        await pg.evaluate("() => { const d = document.querySelector('details.tier-guide'); d.open = true; d.scrollIntoView(); }")
        await pg.wait_for_timeout(500)
        chips = await pg.evaluate("""() => Array.from(document.querySelectorAll('#homeTierGrid .tier-chip')).map(c => ({
          locked: c.classList.contains('locked'), applied: c.classList.contains('applied'),
          name: c.querySelector('b').textContent, state: c.querySelector('.tier-state').textContent }))""")
        print("TIER_CHIPS", json.dumps(chips, ensure_ascii=False))
        assert len(chips) == 15 and all(not c["locked"] for c in chips), chips
        assert all("적용" in c["state"] for c in chips), chips
        await pg.locator("details.tier-guide").first.screenshot(path=f"{OUT}/master-tier-guide-15-unlocked.png")
        print("TIER_SHOT ok")

        # 신계 마지막 등급(출근왕) 스킨 적용 → 등급·레벨 그대로, 이미지만
        await pg.evaluate("pickSkin(15)")
        await pg.wait_for_timeout(400)
        skin15 = await pg.evaluate("""() => {
          const u = getUser(); const s = getCharState([]);
          return {skinTier: u.skinTier, shown: (s.shownTier||s.tier).tier, tier: s.tier.tier, lv: s.lv,
                  img: document.getElementById('homeCharImg').getAttribute('src'),
                  applied: Array.from(document.querySelectorAll('#homeTierGrid .tier-chip.applied')).map(c=>c.querySelector('b').textContent)};
        }""")
        print("SKIN_15", json.dumps(skin15, ensure_ascii=False))
        # 현재 등급(15)을 누르면 자동(현재 등급)으로 되돌아가는 동작 — 이미지·등급은 그대로
        assert skin15["shown"] == 15 and skin15["img"].startswith("chars/m_15.jpg"), skin15
        assert skin15["applied"] == ["출근왕"], skin15

        # 하위 등급(신도) 스킨도 전부 눌린다 — 등급·레벨은 15단계·Lv.MAX 유지
        await pg.evaluate("pickSkin(11)")
        await pg.wait_for_timeout(400)
        skin11 = await pg.evaluate("""() => { const u = getUser(); const s = getCharState([]);
          return {skinTier: u.skinTier, shown: (s.shownTier||s.tier).tier, tier: s.tier.tier, lv: s.lv,
                  img: document.getElementById('homeCharImg').getAttribute('src'),
                  applied: Array.from(document.querySelectorAll('#homeTierGrid .tier-chip.applied')).map(c=>c.querySelector('b').textContent)}; }""")
        print("SKIN_11", json.dumps(skin11, ensure_ascii=False))
        assert skin11["skinTier"] == 11 and skin11["shown"] == 11 and skin11["tier"] == 15, skin11
        assert skin11["img"].startswith("chars/m_11.jpg"), skin11
        assert skin11["applied"] == ["신도"], skin11

        # 1단계 스킨으로 내려도 등급(15단계·Lv.MAX)은 유지되고 클릭이 전부 먹힌다
        await pg.evaluate("pickSkin(1)")
        await pg.wait_for_timeout(400)
        skin1 = await pg.evaluate("""() => ({skinTier: getUser().skinTier,
          img: document.getElementById('homeCharImg').getAttribute('src'),
          lv: document.getElementById('homeCharLv').textContent,
          earned: document.getElementById('homeCharEarned').textContent})""")
        print("SKIN_1", json.dumps(skin1, ensure_ascii=False))
        assert skin1["skinTier"] == 1 and skin1["img"].startswith("chars/m_1.jpg"), skin1
        assert skin1["lv"] == "Lv.MAX" and "15단계" in skin1["earned"], skin1
        await pg.evaluate("pickSkin(15)")
        await pg.wait_for_timeout(300)

        # ── 4) 일반 근무자는 기존 계산대로 (마스터 바이패스 영향 없음)
        await load(pg, NORMAL)
        norm = await pg.evaluate("""() => {
          const s = getCharState(getLogs().filter(l => dg(l.phone) === dg(getUser().phone)));
          return {total: s.totalEarned, lv: s.lv, tier: s.tier.tier, maxed: s.maxed, isMaster: s.isMaster};
        }""")
        print("NORMAL_STATE", json.dumps(norm, ensure_ascii=False))
        assert norm["isMaster"] is False and norm["total"] == 180000 and norm["lv"] == 1, norm

        print("ERRORS", errs)
        errs = [e for e in errs if "Access is denied" not in e]  # about:blank init script artifact
        assert not errs, errs
        await b.close()
        print("ALL_OK")

asyncio.run(main())

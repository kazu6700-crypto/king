import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v137"
os.makedirs(OUT, exist_ok=True)

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR"}
WS = [{"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": None, "gpsRadius": 150,
       "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"}]
LOGS = [
    {"date": "2026-12-10", "time": "08:01:22", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "출근",
     "name": "응우옌 반 아", "phone": "01011112222", "userName": "응우옌 반 아", "userPhone": "01011112222",
     "workerType": "특수보직1", "pinVerified": True, "birth6": "950312", "nationality": "VN",
     "dailyPay": 180000, "pay": 180000},
    {"date": "2026-12-10", "time": "08:31:00", "wsName": "백사 물류센터 1동", "wsId": "ws1", "mode": "출근",
     "name": "몽골 투야", "phone": "01033334444", "userName": "몽골 투야", "userPhone": "01033334444",
     "workerType": "일반직", "birth6": "990701", "nationality": "MN", "dailyPay": 150000, "pay": 150000},
]
PRE = [{"wsId": "ws1", "wsName": "백사 물류센터 1동", "date": "2026-12-10", "name": "김대기", "phone": "01055556666",
        "userName": "김대기", "userPhone": "01055556666", "workerType": "일반직", "wsDate": "2026-12-10", "nationality": "KH"}]

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", lambda r: asyncio.ensure_future(r.abort()))
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script(
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);"
            "localStorage.setItem('king_workspaces',%s);"
            "localStorage.setItem('king_logs',%s);"
            "localStorage.setItem('king_prereg',%s);"
            % (json.dumps(json.dumps(MASTER, ensure_ascii=False)), json.dumps(json.dumps(WS, ensure_ascii=False)),
               json.dumps(json.dumps(LOGS, ensure_ascii=False)), json.dumps(json.dumps(PRE, ensure_ascii=False)))
        )
        await pg.goto("file:///workspace/work/attendance/king-repo/index.html")
        await pg.wait_for_timeout(1200)

        seen = {}
        for code in LANGS:
            await pg.evaluate("(c) => setLang(c)", code)
            await pg.wait_for_timeout(250)
            info = await pg.evaluate("""() => ({
              lang: document.documentElement.lang,
              saved: localStorage.getItem('king_lang'),
              settingsBtn: document.getElementById('settingsBtn').textContent.trim(),
              adminTitle: document.querySelector('[data-i18n="home.admin_title"]').textContent.trim(),
              workerDesc: document.querySelector('[data-i18n="home.worker_desc"]').textContent.trim(),
              earned: document.getElementById('homeCharEarned').textContent,
              next: document.getElementById('homeCharNext').textContent,
              overflow: document.documentElement.scrollWidth,
              jobNorm: t('job.normal'), tabCamps: t('tab.camps')
            })""")
            seen[code] = info
            print(code, json.dumps(info, ensure_ascii=False))
            assert info["lang"] == code and info["saved"] == code, info
            assert info["overflow"] <= 362, (code, info["overflow"])

        # 번역이 서로 다른지(실제 반영) — 한국어/영어/베트남어/크메르
        for k in ["settingsBtn", "adminTitle", "workerDesc", "earned", "next"]:
            vals = [seen[c][k] for c in ["ko", "en", "vi", "km"]]
            assert len(set(vals)) >= 3, (k, vals)
        assert "설정" in seen["ko"]["settingsBtn"], seen["ko"]
        assert "Settings" in seen["en"]["settingsBtn"], seen["en"]
        assert "Cài đặt" in seen["vi"]["settingsBtn"], seen["vi"]

        # 관리자 화면 번역(탭·일일 출근현황·로스터)
        for code, fileName in [("en", "admin-en"), ("vi", "admin-vi"), ("km", "admin-km")]:
            await pg.evaluate("(c) => setLang(c)", code)
            await pg.evaluate("enterAdmin()")
            await pg.wait_for_timeout(600)
            admin = await pg.evaluate("""() => ({
              tabs: Array.from(document.querySelectorAll('#screenAdmin .admin-tabs .seg-btn')).map(b => b.textContent.trim()),
              roster: document.getElementById('wsList').innerText,
              banner: (document.querySelector('.new-camp-banner')||{}).innerText || '',
              overflow: document.documentElement.scrollWidth
            })""")
            print(code, "TABS", json.dumps(admin["tabs"], ensure_ascii=False))
            assert admin["overflow"] <= 362, (code, admin["overflow"])
            assert "캠프 현황" not in admin["tabs"][0], (code, admin["tabs"])
            assert "새 캠프 생성" not in admin["banner"], (code, admin["banner"])
            await pg.evaluate("window.scrollTo(0,0)")
            await pg.screenshot(path=f"{OUT}/{fileName}-camp-list.png", full_page=True)
            # 📋 일일 출근현황 탭 번역
            await pg.evaluate("switchAdminTab('daily')")
            await pg.wait_for_timeout(500)
            dly = await pg.evaluate("""() => ({
              heads: Array.from(document.querySelectorAll('#dailyListBox .daily-list-head span')).map(th => th.textContent.trim()),
              rows: Array.from(document.querySelectorAll('#dailyListBox .daily-row')).map(tr => tr.innerText.replace(/[\\r\\n]+/g, ' / ')),
              overflow: document.documentElement.scrollWidth})""")
            dly["summary"] = await pg.evaluate("() => document.getElementById('campDailySummary').innerText")
            print(code, "DAILY_HEADS", json.dumps(dly["heads"], ensure_ascii=False))
            print(code, "DAILY_ROWS", json.dumps(dly["rows"], ensure_ascii=False))
            dly["summary"] = " | ".join(dly["summary"].splitlines())
            print(code, "DAILY", json.dumps(dly["summary"], ensure_ascii=False))
            assert "성함" not in dly["heads"] and "국적" not in dly["heads"], (code, dly["heads"])
            assert "일일 출근현황" not in dly["summary"], (code, dly["summary"])
            assert dly["overflow"] <= 362, (code, dly["overflow"])
            await pg.screenshot(path=f"{OUT}/{fileName}-daily.png", full_page=True)
            await pg.evaluate("goHome()")
            await pg.wait_for_timeout(300)

        # 근무자 화면 번역
        await pg.evaluate("setLang('en')")
        await pg.evaluate("openRole('worker')")
        await pg.wait_for_timeout(600)
        worker = await pg.evaluate("""() => ({
          h: Array.from(document.querySelectorAll('#screenWorker h2')).map(x => x.textContent.trim()),
          overflow: document.documentElement.scrollWidth})""")
        print("WORKER_EN", json.dumps(worker, ensure_ascii=False))
        assert "📷 QR check-in" in worker["h"] and "📋 My records" in worker["h"], worker
        await pg.screenshot(path=f"{OUT}/worker-en.png", full_page=True)

        # 설정 화면 언어 카드
        await pg.evaluate("goHome(); openSettings()")
        await pg.wait_for_timeout(500)
        st = await pg.evaluate("""() => ({
          chips: Array.from(document.querySelectorAll('#langGrid .lang-chip')).map(c => c.textContent.trim()),
          on: (document.querySelector('#langGrid .lang-chip.on')||{}).textContent,
          langH: document.querySelector('[data-i18n="set.lang"]').textContent.trim()})""")
        print("SETTINGS_LANG", json.dumps(st, ensure_ascii=False))
        assert len(st["chips"]) == 10 and st["on"] == "🇺🇸 English", st
        await pg.screenshot(path=f"{OUT}/settings-language-en.png", full_page=True)

        # 언어 추가 전환: 설정에서 베트남어 선택 → 즉시 반영
        await pg.evaluate("setLang('vi')")
        await pg.wait_for_timeout(300)
        vn = await pg.evaluate("""() => ({h: document.querySelector('[data-i18n="set.lang"]').textContent.trim(),
          on: (document.querySelector('#langGrid .lang-chip.on')||{}).textContent})""")
        print("SETTINGS_VI", json.dumps(vn, ensure_ascii=False))
        assert "Ngôn ngữ" in vn["h"] and vn["on"] == "🇻🇳 Tiếng Việt", vn
        await pg.screenshot(path=f"{OUT}/settings-language-vi.png", full_page=True)

        # 한국어로 복귀 확인
        await pg.evaluate("setLang('ko')")
        await pg.wait_for_timeout(300)
        back = await pg.evaluate("""() => ({b: document.getElementById('settingsBtn').textContent.trim(),
          tab: t('tab.camps')})""")
        print("BACK_KO", json.dumps(back, ensure_ascii=False))
        assert back["b"] == "⚙ 설정" and back["tab"] == "📁 캠프 현황", back

        errs = [e for e in errs if "Access is denied" not in e]
        print("ERRORS", errs)
        assert not errs, errs
        await b.close()
        print("ALL_OK")

asyncio.run(main())

import asyncio, json, os
from playwright.async_api import async_playwright

REPO = "/workspace/work/attendance/king-repo/index.html"
OUT = "/workspace/downloads/chulgeunwang-v134"
os.makedirs(OUT, exist_ok=True)

USER = {
    "name": "유용호", "phone": "01067001331", "role": "admin",
    "bizNo": "010-67-00133 1", "bizVerified": True, "gender": "M",
    "nationality": "내국인", "workerType": "일반직", "authProvider": "test",
}
WS = [{"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": {"lat": 37.2, "lng": 127.4},
       "gpsRadius": 150, "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}, "ownerKey": "01067001331"}]

THEMES = ["blue-light", "green-light", "blue-dark", "green-dark"]

async def ctx_with(p, theme, logged=True, simple=False, w=360):
    b = await p.chromium.launch()
    ctx = await b.new_context(viewport={"width": w, "height": 900}, locale="ko-KR")
    page = await ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    settings = json.dumps({"theme": theme, "simple": simple, "haptic": True, "reminder": False, "reminderTime": "07:00"}, ensure_ascii=False)
    await page.add_init_script(
        "sessionStorage.setItem('king_intro_seen','1');"
        "localStorage.setItem('king_settings', %s);"
        "localStorage.setItem('king_logs','[]');" % json.dumps(settings)
        + ("localStorage.setItem('king_user', %s);" % json.dumps(json.dumps(USER, ensure_ascii=False)) if logged else "")
        + ("localStorage.setItem('king_workspaces', %s);" % json.dumps(json.dumps(WS, ensure_ascii=False)) if logged else "")
    )
    await page.goto("file://" + REPO)
    await page.wait_for_timeout(1800)
    return b, page, errs

async def main():
    async with async_playwright() as p:
        report = {}
        for theme in THEMES:
            b, page, errs = await ctx_with(p, theme)
            await page.screenshot(path=f"{OUT}/home-{theme}.png", full_page=True)
            await page.evaluate("openSettings()")
            await page.wait_for_timeout(400)
            await page.screenshot(path=f"{OUT}/settings-{theme}.png", full_page=True)
            data = await page.evaluate("""() => ({
              theme: document.documentElement.dataset.theme,
              chips: [...document.querySelectorAll('#themeGrid .theme-chip')].map(c => c.textContent.trim()),
              onChip: (document.querySelector('#themeGrid .theme-chip.on')||{}).textContent,
              switches: ['swSimple','swHaptic','swReminder'].map(id => ({id, on: document.getElementById(id).classList.contains('on'), pressed: document.getElementById(id).getAttribute('aria-pressed')})),
              note: document.getElementById('reminderNote').textContent.trim(),
              bodyBg: getComputedStyle(document.body).backgroundColor,
              bodyColor: getComputedStyle(document.body).color,
            })""")
            report[theme] = {"settings": data, "errors": errs}
            await b.close()

        # 테마 즉시 적용 + 유지 + 설정 토글
        b, page, errs = await ctx_with(p, "blue-light")
        await page.evaluate("openSettings()")
        await page.locator(".theme-chip").nth(3).click()
        await page.wait_for_timeout(400)
        t1 = await page.evaluate("({theme: document.documentElement.dataset.theme, saved: JSON.parse(localStorage.getItem('king_settings')).theme, bg: getComputedStyle(document.body).backgroundColor})")
        await page.screenshot(path=f"{OUT}/settings-switch-green-dark.png", full_page=True)
        await page.evaluate("toggleSetting('simple')")
        await page.wait_for_timeout(400)
        simple = await page.evaluate("""() => ({cls: document.documentElement.classList.contains('simple-mode'), zoom: getComputedStyle(document.body).zoom, tierGuide: [...document.querySelectorAll('.tier-guide')].map(e => getComputedStyle(e).display), badge: getComputedStyle(document.getElementById('dbBadge')).display})""")
        await page.screenshot(path=f"{OUT}/settings-simple-green-dark.png", full_page=True)
        await page.evaluate("toggleSetting('simple'); pickTheme('blue-light')")
        await page.wait_for_timeout(300)
        # 리마인더 토글 (권한 없음 환경)
        await page.evaluate("toggleSetting('reminder')")
        await page.wait_for_timeout(300)
        reminder = await page.evaluate("({on: document.getElementById('swReminder').classList.contains('on'), note: document.getElementById('reminderNote').textContent.trim()})")
        await page.evaluate("toggleSetting('reminder')")
        report["behavior"] = {"pickTheme": t1, "simpleMode": simple, "reminder": reminder, "errors": errs}

        # 회원 탈퇴 모달: 잘못된 입력/올바른 입력
        await page.evaluate("openWithdraw()")
        await page.wait_for_timeout(400)
        await page.screenshot(path=f"{OUT}/withdraw-modal-empty.png", full_page=True)
        await page.fill("#withdrawConfirm", "홍길동")
        wrong = await page.evaluate("document.getElementById('withdrawDo').disabled")
        await page.fill("#withdrawConfirm", "유용호")
        right = await page.evaluate("document.getElementById('withdrawDo').disabled")
        await page.screenshot(path=f"{OUT}/withdraw-modal-confirmed.png", full_page=True)
        # 실제 삭제 호출은 하지 않는다 (대표님 계정 보호)
        scope = await page.evaluate("document.getElementById('withdrawScope').innerText")
        report["withdraw"] = {"disabledOnWrong": wrong, "disabledOnRight": right, "scope": scope}
        await page.evaluate("closeWithdraw()")
        await b.close()

        # 다크 테마 전 화면 점검 (로그인 전/QR/등급안내/인증서)
        b, page, errs = await ctx_with(p, "blue-dark")
        await page.screenshot(path=f"{OUT}/dark-home-full.png", full_page=True)
        await page.evaluate("openRole('admin')")
        await page.wait_for_timeout(900)
        await page.screenshot(path=f"{OUT}/dark-admin.png", full_page=True)
        await page.evaluate("switchAdminTab && switchAdminTab('stats')")
        await page.wait_for_timeout(600)
        await page.screenshot(path=f"{OUT}/dark-admin-stats.png", full_page=True)
        await page.evaluate("showQr('ws1')")
        await page.wait_for_timeout(900)
        await page.screenshot(path=f"{OUT}/dark-qr-modal.png")
        await page.evaluate("document.getElementById('qrModal').classList.remove('open'); openRole('worker')")
        await page.wait_for_timeout(700)
        await page.evaluate("document.querySelector('#screenWorker details').open = true")
        await page.wait_for_timeout(600)
        await page.screenshot(path=f"{OUT}/dark-worker-tiers.png", full_page=True)
        await page.evaluate("document.getElementById('certModal').classList.add('open')")
        await page.wait_for_timeout(500)
        await page.screenshot(path=f"{OUT}/dark-cert.png")
        await page.evaluate("document.getElementById('certModal').classList.remove('open')")
        # 어두운 화면에서 밝은 배경 덩어리 찾기
        light = await page.evaluate("""() => {
          const out = [];
          document.querySelectorAll('*').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width * r.height < 6000) return;
            const cs = getComputedStyle(el);
            const bg = cs.backgroundColor;
            const m = bg.match(/rgba?\\((\\d+), (\\d+), (\\d+)(?:, ([\\d.]+))?\\)/);
            if (!m) return;
            const a = m[4] === undefined ? 1 : parseFloat(m[4]);
            if (a < 0.6) return;
            const lum = (0.299*+m[1] + 0.587*+m[2] + 0.114*+m[3]);
            if (lum > 190) out.push({tag: el.tagName, id: el.id, cls: el.className.toString().slice(0,40), bg, txt: (el.innerText||'').trim().slice(0,30)});
          });
          return out.slice(0, 20);
        }""")
        dark_home = await page.evaluate("({errs: 0})")
        report["darkBlue"] = {"lightBlocks": light, "errors": errs}
        await page.evaluate("logout && localStorage.removeItem('king_user'); initScreen()")
        await page.wait_for_timeout(600)
        await page.screenshot(path=f"{OUT}/dark-auth.png", full_page=True)
        await b.close()

        # 초록 다크도 화면 확인
        b, page, errs = await ctx_with(p, "green-dark")
        await page.screenshot(path=f"{OUT}/dark-green-home.png", full_page=True)
        await page.evaluate("openSettings()")
        await page.wait_for_timeout(400)
        await page.screenshot(path=f"{OUT}/dark-green-settings.png", full_page=True)
        report["greenDarkErrors"] = errs
        await b.close()

        print(json.dumps(report, ensure_ascii=False, indent=1))

asyncio.run(main())

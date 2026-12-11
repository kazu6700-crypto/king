import asyncio, json, os
from playwright.async_api import async_playwright

REPO = "/workspace/work/attendance/king-repo/index.html"
OUT = "/workspace/downloads/chulgeunwang-v134"
os.makedirs(OUT, exist_ok=True)

USER = {"name": "유용호", "phone": "01067001331", "role": "admin", "bizNo": "010-67-00133 1",
        "gender": "M", "birth6": "830918", "birthDate": ""}
WS = [{"id": "ws1", "date": "2026-12-10", "name": "백사 물류센터 1동", "gps": {"lat": 37.2, "lng": 127.4},
       "gpsRadius": 150, "pays": {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000},
       "ownerKey": "01067001331"}]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", lambda r: asyncio.ensure_future(r.abort()))
        # 샌드박스에서 바깥 CDN 요청이 매달리지 않게 빈 응답으로 대체 (테스트 환경 고정)
        for host in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(host, lambda r: asyncio.ensure_future(
                r.fulfill(status=200, content_type="application/javascript", body="")))
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script(
            "sessionStorage.setItem('king_intro_seen','1');"
            "localStorage.setItem('king_settings',JSON.stringify({theme:'blue-light'}));"
            "localStorage.setItem('king_logs','[]');"
            "localStorage.setItem('king_workspaces',%s);" % json.dumps(json.dumps(WS, ensure_ascii=False))
        )
        await pg.goto("file://" + REPO)
        await pg.wait_for_timeout(700)

        await pg.screenshot(path=f"{OUT}/signup-empty.png", full_page=True)
        signup = await pg.evaluate("""() => ({
          rrn13: !!document.getElementById('authRrn'),
          visa: !!document.getElementById('authVisa'),
          nation: !!document.getElementById('natLocalBtn'),
          jobSelect: !!document.getElementById('wtNormalBtn'),
          birthLabel: (document.querySelector('label[for=authBirth]')||{}).textContent,
          juminText: document.body.innerText.includes('주민등록번호'),
          foreignText: document.body.innerText.includes('외국인 가입'),
        })""")
        print("SIGNUP", json.dumps(signup, ensure_ascii=False))
        await pg.fill("#authBirth", "830918")
        await pg.fill("#authName", "김테스트")
        await pg.fill("#authPhone", "010-1234-5678")
        await pg.screenshot(path=f"{OUT}/signup-filled.png", full_page=True)

        # 로그인 상태로 전환
        await pg.evaluate("localStorage.setItem('king_user',%s)" % json.dumps(json.dumps(USER, ensure_ascii=False)))
        await pg.reload(); await pg.wait_for_timeout(700)

        pin_hash = await pg.evaluate("pinHashOf('ws1','4821')")
        await pg.evaluate("""(h) => {
          window.__parsed = {wsId:'ws1', date:'2026-12-10', name:'백사 물류센터 1동', gps:null, spPinHash:h,
            pays:{'일반직':150000,'특수보직1':180000,'특수보직2':220000}};
          window.__pinRun = function(requested, pin) {
            window.__pinResult = undefined;
            (async () => {
              const reqP = askJobType(window.__parsed);
              setTimeout(() => {
                const btns = [...document.querySelectorAll('#askChoices .ask-choice')];
                const t = btns.find(b => b.textContent.includes(requested));
                if (t) t.click();
              }, 120);
              const req = await reqP;
              if (!req) { window.__pinResult = {req:null}; return; }
              setTimeout(() => {
                const i = document.getElementById('askInput');
                if (i && i.style.display !== 'none') { i.value = pin; }
                document.getElementById('askOk').click();
              }, 260);
              const r = await resolveJobType(window.__parsed, req);
              window.__pinResult = {req, r};
            })();
          };
        }""", pin_hash)

        async def wait_result():
            for _ in range(60):
                r = await pg.evaluate("window.__pinResult")
                if r is not None:
                    return r
                await pg.wait_for_timeout(100)
            return {"timeout": True}

        await pg.evaluate("window.__pinRun('특수보직1','4821')")
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=f"{OUT}/pin-prompt.png")
        good = await wait_result()
        print("PIN_GOOD", json.dumps(good, ensure_ascii=False))

        await pg.evaluate("window.__pinRun('특수보직1','1111')")
        bad = await wait_result()
        print("PIN_BAD", json.dumps(bad, ensure_ascii=False))

        await pg.evaluate("window.__parsed.spPinHash=''; window.__pinRun('특수보직2','0000')")
        await pg.wait_for_timeout(400)
        nopin = await wait_result()
        print("PIN_NONE", json.dumps(nopin, ensure_ascii=False))

        # 관리자 연령대·PIN 인증 표시
        await pg.evaluate("""() => localStorage.setItem('king_logs', JSON.stringify([
            {date:'2026-12-10', time:'08:00:00', wsName:'백사 물류센터 1동', wsId:'ws1', mode:'출근', name:'김테스트',
             phone:'01012345678', workerType:'특수보직1', pinVerified:true, birth6:'830918', dailyPay:180000, pay:180000}
          ]))""")
        await pg.evaluate("openRole('admin'); switchAdminTab('stats')")
        await pg.wait_for_timeout(600)
        txt = await pg.evaluate("document.getElementById('screenAdmin').innerText")
        day = await pg.evaluate("(document.getElementById('adminStatsDayDetail')||{}).innerText || ''")
        print("DAYDETAIL40", "40대" in day, "PINBADGE", "PIN 인증" in day, "|", day.replace(chr(10)," / ")[:160])
        await pg.screenshot(path=f"{OUT}/admin-age-band.png", full_page=True)

        # 워크스페이스 PIN 설정
        await pg.wait_for_timeout(400)
        await pg.evaluate("switchAdminTab('list')"); await pg.wait_for_timeout(400)
        await pg.screenshot(path=f"{OUT}/admin-ws-list.png", full_page=True)
        await pg.evaluate("editWsPin('ws1')"); await pg.wait_for_timeout(400)
        await pg.screenshot(path=f"{OUT}/admin-pin-edit.png")
        await pg.fill("#askInput", "4821")
        await pg.click("#askOk"); await pg.wait_for_timeout(600)
        print("WS_PIN_SAVED", await pg.evaluate("!!(getWorkspaces().find(w=>w.id==='ws1')||{}).spPinHash"))
        await pg.screenshot(path=f"{OUT}/admin-ws-list-pin.png", full_page=True)

        # 설정 화면 4테마 + 탈퇴 모달
        for theme in ["blue-light", "green-light", "blue-dark", "green-dark"]:
            await pg.evaluate("pickTheme('%s'); openSettings()" % theme)
            await pg.wait_for_timeout(350)
            await pg.screenshot(path=f"{OUT}/settings-{theme}.png", full_page=True)
        await pg.evaluate("openWithdraw()"); await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/withdraw-modal-green-dark.png")
        await pg.fill("#withdrawConfirm", "유용호")
        print("WITHDRAW_ENABLED", not await pg.evaluate("document.getElementById('withdrawDo').disabled"))
        await pg.screenshot(path=f"{OUT}/withdraw-modal-confirmed.png")
        print("ERRORS", errs)
        await b.close()

asyncio.run(main())

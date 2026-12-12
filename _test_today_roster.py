"""v1.8.7 사업자 '오늘 출근' 화면 검증 — ① 탭 전환 ② 오늘 출근자만 ③ 나이·국적이 실제로 찍히는지.

카메라·GPS 없이 index.html 을 로컬로 띄우고, 기기 저장소(localStorage)에 모의 근무자 기록만 넣어
사업자 화면의 새 탭을 그대로 눌러 본다. 운영 Supabase 에는 아무것도 쓰지 않는다(요청은 전부 가로채 빈 응답).
"""
import asyncio, functools, http.server, os, socketserver, threading
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
SITE = "/workspace/work/attendance/king-repo"
PORT = int(os.environ.get("PORT", 9057))
OUT = "/workspace/downloads/chulgeunon-v187"


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=SITE))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()

ADMIN = {"name": "김사장", "phone": "01055556666", "role": "admin", "adminApproved": True,
         "bizNo": "1234567890", "company": "린트물류"}

# 오늘 출근 명단에 보여야 하는 사람들 (모의 데이터)
PEOPLE = [
    # 이름, 전화, 국적, 생년월일6, 직종, 출근, 퇴근, 현장
    ("김봉식", "01011110001", "KR", "830415", "일반직",   "07:52:10", "17:05:33", "ws01"),
    ("쏨차이", "01011110002", "TH", "920711", "일반직",   "08:03:41", "16:58:02", "ws01"),
    ("응우옌", "01011110003", "VN", "960220", "특수보직1", "08:11:07", "17:12:44", "ws01"),
    ("바트툴가", "01011110004", "MN", "880903", "특수보직2", "08:20:55", "",         "ws02"),
    ("라마", "01011110005", "NP", "071122", "일반직",   "08:31:12", "",         "ws02"),
    ("수리야", "01011110006", "KH", "010512", "일반직",   "08:44:30", "",         "ws02"),
]


def seed_js(today):
    ws = [
        {"id": "ws01", "date": today, "name": "셰프푸드 1동", "gps": {"lat": 37.272, "lng": 127.443},
         "gpsRadius": 150, "pays": {"일반직": 110000, "특수보직1": 120000, "특수보직2": 130000}},
        {"id": "ws02", "date": today, "name": "백사 물류 2동", "gps": {"lat": 37.275, "lng": 127.446},
         "gpsRadius": 150, "pays": {"일반직": 110000, "특수보직1": 120000, "특수보직2": 130000}},
    ]
    camp = {"ws01": "셰프푸드 1동", "ws02": "백사 물류 2동"}
    logs = []
    for name, phone, nat, b6, job, tin, tout, wid in PEOPLE:
        base = {"date": today, "wsId": wid, "wsName": camp[wid], "userName": name, "name": name,
                "phone": phone, "userPhone": phone, "workerType": job, "nationality": nat,
                "birth6": b6, "dailyPay": 110000, "pay": 110000}
        if tin:
            logs.append(dict(base, mode="출근", time=tin))
        if tout:
            logs.append(dict(base, mode="퇴근", time=tout))
    prereg = [
        # 출근 확정된 사전 등록 — 명단에 '출근 확정'으로 들어가야 한다
        {"wsId": "ws02", "wsName": "백사 물류 2동", "wsDate": today, "userName": "테리", "name": "테리",
         "phone": "01011110007", "userPhone": "01011110007", "workerType": "일반직",
         "nationality": "UZ", "birth6": "940606", "confirmed": True},
        # 아직 확정 전 — 명단은 아니고 '대기 1'로만 세야 한다
        {"wsId": "ws01", "wsName": "셰프푸드 1동", "wsDate": today, "userName": "몽투", "name": "몽투",
         "phone": "01011110008", "userPhone": "01011110008", "workerType": "일반직",
         "nationality": "MM", "birth6": "000101", "confirmed": False},
    ]
    return "()=>{%s}" % (
        "localStorage.setItem('king_workspaces',JSON.stringify(%s));"
        "localStorage.setItem('king_logs',JSON.stringify(%s));"
        "localStorage.setItem('king_prereg',JSON.stringify(%s));"
        % (json_dumps(ws), json_dumps(logs), json_dumps(prereg))
    )


def json_dumps(o):
    import json
    return json.dumps(o, ensure_ascii=False)


async def main():
    os.makedirs(OUT, exist_ok=True)
    ok = True

    def check(label, cond, extra=""):
        nonlocal ok
        print(("PASS  " if cond else "FAIL  ") + label + (("  → " + str(extra)) if extra else ""))
        if not cond:
            ok = False

    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME,
                                     args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR",
                                   device_scale_factor=2)
        seen = []

        async def fake(route):
            seen.append(route.request.url)
            if route.request.method == "DELETE":
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=200, content_type="application/json", body="[]")

        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        await pg.goto(f"http://127.0.0.1:{PORT}/index.html")
        await pg.evaluate("(u)=>localStorage.setItem('king_user',JSON.stringify(u))", ADMIN)
        await pg.reload()
        await pg.wait_for_timeout(2600)
        await pg.wait_for_function("()=>typeof openRole==='function'")
        print("build:", await pg.evaluate("()=>window.APP_BUILD"))

        await pg.evaluate("()=>openRole('admin')")
        await pg.wait_for_timeout(1600)          # 자동 동기화(모의 빈 응답)가 끝난 뒤에 모의 기록을 넣는다
        today = await pg.evaluate("()=>todayStr()")
        await pg.evaluate(seed_js(today))
        await pg.wait_for_timeout(200)

        # ① 탭이 4개가 되고 '오늘 출근' 탭이 있는가
        tabs = await pg.evaluate("()=>[...document.querySelectorAll('#adminTabBar .ad-tab')].map(b=>[b.getAttribute('data-tab'),b.textContent.trim()])")
        print("tabs:", tabs)
        check("탭 4개 (홈·오늘 출근·캠프·정산)",
              [t[0] for t in tabs] == ["home", "today", "camps", "pay"], tabs)

        # ① 탭 전환 — 오늘 출근 탭을 실제로 누른다
        await pg.click("#adminTabBar .ad-tab[data-tab='today']")
        await pg.wait_for_timeout(500)
        shown = await pg.evaluate("""()=>({today:getComputedStyle(document.getElementById('adTabToday')).display,
                                             home:getComputedStyle(document.getElementById('adTabHome')).display,
                                             camps:getComputedStyle(document.getElementById('adTabCamps')).display,
                                             pay:getComputedStyle(document.getElementById('adTabPay')).display,
                                             on:(document.querySelector('#adminTabBar .ad-tab.on')||{}).getAttribute&&document.querySelector('#adminTabBar .ad-tab.on').getAttribute('data-tab'),
                                             hero:(document.getElementById('heroTitle')||{}).textContent})""")
        print("panels:", shown)
        check("오늘 출근 탭 → 전용 판넬만 보임",
              shown["today"] == "block" and shown["home"] == "none" and shown["camps"] == "none" and shown["pay"] == "none",
              shown)
        check("오늘 출근 탭이 선택 표시(.on) · 헤더 제목은 홈과 같게 '사업자'(중복 방지)",
              shown["on"] == "today" and shown["hero"].strip() == "사업자", shown)

        # ② 오늘 출근자만 — 기록 6명 + 확정 등록 1명 = 7명, 미확정 1명은 명단에서 빠짐
        nums = await pg.evaluate("""()=>({count:document.getElementById('tdCount').textContent,
                                            working:document.getElementById('tdWorking').textContent,
                                            done:document.getElementById('tdDone').textContent,
                                            wait:document.getElementById('tdWait').textContent,
                                            waitShown:getComputedStyle(document.getElementById('tdWaitPill')).display,
                                            rows:[...document.querySelectorAll('#tdList .td-row')].length,
                                            names:[...document.querySelectorAll('#tdList .td-name')].map(e=>e.textContent)})""")
        print("summary:", nums)
        check("큰 숫자 7명 (출근 기록 6 + 확정 등록 1)", nums["count"] == "7", nums["count"])
        check("명단 행 7개", nums["rows"] == 7, nums["rows"])
        check("출근 중 4 · 퇴근 완료 3", (nums["working"], nums["done"]) == ("4", "3"), (nums["working"], nums["done"]))
        check("대기 1은 수만 (명단엔 없음)", nums["wait"] == "1" and "몽투" not in nums["names"], nums["wait"])
        check("미확정 사전등록(몽투)은 명단에서 빠짐", "몽투" not in nums["names"])
        check("확정 등록(테리)은 명단에 있음", "테리" in nums["names"], nums["names"])

        # ③ 이름·국적·나이·직종·시간이 실제로 찍히는가
        body = await pg.inner_text("#tdList")
        print("---- 화면 글자 ----")
        print(body)
        print("-------------------")
        for want in ["김봉식", "쏨차이", "응우옌", "바트툴가", "라마", "수리야", "테리",
                     "🇰🇷", "🇹🇭", "🇻🇳", "🇲🇳", "🇳🇵", "🇰🇭", "🇺🇿",
                     "태국", "베트남", "몽골", "네팔", "캄보디아", "우즈베키스탄",
                     "30대", "20대", "40대", "10대",
                     "특수보직1", "특수보직2", "출근 07:52", "퇴근 17:05", "출근 중", "퇴근 완료"]:
            check(f"명단에 '{want}'", want in body)

        # 360px 가로 잘림 없음
        over = await pg.evaluate("""()=>({doc:document.scrollingElement.scrollWidth,
                                          rows:[...document.querySelectorAll('#tdList .td-row')].map(r=>[r.scrollWidth,r.clientWidth]),
                                          hero:[document.querySelector('.td-hero').scrollWidth, document.querySelector('.td-hero').clientWidth]})""")
        print("width:", over)
        check("360px 가로 넘침 없음 (문서/행/요약 카드)",
              over["doc"] <= 360 and all(a <= b + 1 for a, b in over["rows"]) and over["hero"][0] <= over["hero"][1] + 1, over)

        # 360 스크린샷
        await pg.locator("#adTabToday").screenshot(path=f"{OUT}/today-roster-full-360.png")
        await pg.screenshot(path=f"{OUT}/today-roster-360.png")
        # 명단 아래쪽(마지막 사람들)도 한 장
        await pg.evaluate("()=>{const l=document.querySelectorAll('#tdList .td-row');l[l.length-1].scrollIntoView({block:'center'});}")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=f"{OUT}/today-roster-bottom-360.png")
        await pg.evaluate("()=>window.scrollTo(0,0)")
        await pg.wait_for_timeout(200)

        # 간단 모드(글자 크게 · zoom 1.07)에서도 넘치지 않는지
        await pg.evaluate("()=>document.documentElement.classList.add('simple-mode')")
        await pg.wait_for_timeout(300)
        simple = await pg.evaluate("""()=>({doc:document.scrollingElement.scrollWidth,
                                            rows:[...document.querySelectorAll('#tdList .td-row')].map(r=>[r.scrollWidth,r.clientWidth])})""")
        print("simple-mode width:", simple)
        check("간단 모드에서도 가로 넘침 없음", all(a <= b + 1 for a, b in simple["rows"]), simple)
        await pg.screenshot(path=f"{OUT}/today-roster-simple-360.png")
        await pg.evaluate("()=>document.documentElement.classList.remove('simple-mode')")
        await pg.wait_for_timeout(150)

        # 새로고침 버튼 — 동기화를 모의(no-op)로 바꿔 눌러 본다 (모의 빈 DB가 기록을 지우지 않게)
        await pg.evaluate("()=>{window.syncAll = async () => {};}")
        await pg.click("#tdSync")
        await pg.wait_for_timeout(500)
        after = await pg.evaluate("()=>({count:document.getElementById('tdCount').textContent, toast:(document.querySelector('.toast')||{}).textContent})")
        print("after refresh:", after)
        check("새로고침 버튼이 명단을 다시 그린다", after["count"] == "7", after)

        # 빈 상태
        await pg.evaluate("()=>{localStorage.setItem('king_logs','[]');localStorage.setItem('king_prereg','[]');renderTodayRoster();}")
        await pg.wait_for_timeout(300)
        empty = await pg.evaluate("""()=>({count:document.getElementById('tdCount').textContent,
                                           rows:[...document.querySelectorAll('#tdList .td-row')].length,
                                           txt:(document.querySelector('#tdList .td-empty')||{}).innerText||''})""")
        print("empty:", empty)
        check("빈 상태 — 0명 · 명단 없음 · 안내 문구", empty["count"] == "0" and empty["rows"] == 0 and "출근한 사람이 없어요" in empty["txt"], empty)
        await pg.locator("#adTabToday").screenshot(path=f"{OUT}/today-empty-360.png")
        await pg.screenshot(path=f"{OUT}/today-empty-view-360.png")

        # 기존 딥링크가 깨지지 않았는지
        legacy = {}
        for t in ["daily", "list", "create", "stats", "pay", "home"]:
            await pg.evaluate("(t)=>switchAdminTab(t)", t)
            await pg.wait_for_timeout(150)
            legacy[t] = await pg.evaluate("""()=>({home:getComputedStyle(document.getElementById('adTabHome')).display,
                                                   camps:getComputedStyle(document.getElementById('adTabCamps')).display,
                                                   pay:getComputedStyle(document.getElementById('adTabPay')).display,
                                                   today:getComputedStyle(document.getElementById('adTabToday')).display,
                                                   on:(document.querySelector('#adminTabBar .ad-tab.on')||{}).getAttribute&&document.querySelector('#adminTabBar .ad-tab.on').getAttribute('data-tab'),
                                                   create:getComputedStyle(document.getElementById('adminPanelCreate')).display,
                                                   list:getComputedStyle(document.getElementById('adminPanelList')).display})""")
        print("legacy:", legacy)
        check("기존 딥링크 daily → 홈 탭", legacy["daily"]["home"] == "block" and legacy["daily"]["on"] == "home", legacy["daily"])
        check("기존 딥링크 list → 캠프 목록", legacy["list"]["camps"] == "block" and legacy["list"]["list"] == "block" and legacy["list"]["on"] == "camps", legacy["list"])
        check("기존 딥링크 create → 새 캠프 폼", legacy["create"]["camps"] == "block" and legacy["create"]["create"] == "block", legacy["create"])
        check("기존 딥링크 stats/pay → 정산 탭", legacy["stats"]["pay"] == "block" and legacy["pay"]["pay"] == "block" and legacy["pay"]["on"] == "pay", legacy["pay"])
        check("오늘 출근 탭에서 다른 탭으로 되돌아감", legacy["home"]["today"] == "none" and legacy["home"]["home"] == "block", legacy["home"])

        # 영어로 바꿔도 탭·라벨이 깨지지 않는지 (간단)
        await pg.evaluate("()=>{try{setLang('en')}catch(e){}}")
        await pg.wait_for_timeout(300)
        await pg.evaluate("()=>switchAdminTab('today')")
        await pg.wait_for_timeout(250)
        en = await pg.evaluate("()=>({tab:(document.querySelector('#adminTabBar .ad-tab[data-tab=today]')||{}).textContent, unit:(document.querySelector('#adTabToday .td-big span')||{}).textContent})")
        print("en:", en)
        check("영어 전환 시 탭 'Today'", (en["tab"] or "").strip() == "Today", en)
        await pg.evaluate("()=>{try{setLang('ko')}catch(e){}}")

        print("page errors:", errs[:6])
        check("자바스크립트 오류 없음", not errs, errs[:3])
        await br.close()

    print("\nRESULT:", "ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

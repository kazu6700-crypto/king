"""v1.4.7 라이브(GitHub Pages) 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).

- 라이브 index.html = 이 커밋(MD5) · 새 탭바 마크업(#adminTabBar) 실제 배포 확인
- 라이브 사업자 화면: 홈·캠프·정산 3탭, 홈 요약 숫자, 탭 이동, 캠프 생성 → QR, 정산·누적
- 360px 넘침 없음 · 콘솔 에러 0 · 스크린숏 → downloads/chulgeunwang-v147-live/
사용: python3 live_check_v147.py
"""
import asyncio, hashlib, json, os, time
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE = "https://kazu6700-crypto.github.io/king/"
OUT = "/workspace/downloads/chulgeunwang-v147-live"
TODAY = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 9 * 3600))
MYKEY = "kakao:7000002"
ADMIN = {"name": "박사장", "phone": "01055557777", "role": "admin", "adminApproved": True,
         "kakaoId": "7000002", "bizName": "린트물류", "workerType": "일반직"}
WS = [{"id": "ws1", "owner_key": MYKEY, "name": "백사 물류센터 1동", "work_date": TODAY,
       "lat": 37.2705, "lng": 127.4420, "gps_radius": 150,
       "pay_rates": {"일반직": 110000, "특수보직1": 120000, "특수보직2": 130000,
                     "shortAddress": "경기 이천시 백사면 이여로 204"}}]


def att(name, phone, cin, cout, pay, status=None, job="일반직"):
    return {"id": "ws1_" + phone, "ws_id": "ws1", "ws_name": "백사 물류센터 1동", "worker_key": phone,
            "worker_name": name, "worker_phone": phone, "job_type": job, "work_date": TODAY,
            "status": status or ("checked_out" if cout else "checked_in"), "daily_pay": pay,
            "check_in_time": cin, "check_out_time": cout, "dist_text": "반경 20m"}


ATT = [att("김근무", "01022223333", "08:01:00", "17:03:00", 110000),
       att("레방흥", "01033334444", "08:12:00", None, 110000),
       att("쑤엔", "01044445555", "08:20:00", None, 110000),
       att("박철수", "01088889999", None, None, 120000, status="waiting", job="특수보직1")]
fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:240]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)

        async def fake_db(route):
            req, url = route.request, route.request.url
            if req.method == "GET":
                if "king_workspaces" in url:
                    body = json.dumps(WS, ensure_ascii=False)
                elif "king_attendance" in url:
                    body = json.dumps(ATT, ensure_ascii=False)
                elif "king_users" in url:
                    body = json.dumps([{"user_key": MYKEY, "name": ADMIN["name"], "phone": ADMIN["phone"],
                                        "role": "admin", "is_master": False, "profile": ADMIN}], ensure_ascii=False)
                else:
                    body = "[]"
                return await route.fulfill(status=200, content_type="application/json", body=body)
            if req.method == "DELETE":
                return await route.fulfill(status=204, body="")
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake_db)

        async def empty_js(route):
            await route.fulfill(status=200, content_type="application/javascript", body="")
        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, empty_js)

        # 1) 라이브 HTML이 이 커밋과 같은지 (캐시 무력화)
        pg = await ctx.new_page()
        r = await pg.goto(LIVE + "index.html?z=" + str(int(time.time() * 1000)), wait_until="domcontentloaded")
        html = await pg.content()
        check("라이브 index.html 응답 200", r is not None and r.status == 200, r and r.status)
        check("라이브에 새 탭바 마크업", 'id="adminTabBar"' in html and 'data-tab="camps"' in html
              and 'data-tab="pay"' in html)
        check("라이브에 renderAdminHome", "function renderAdminHome" in html)
        # 브라우저가 그린 DOM이 아니라 서버가 준 원본 바이트로 비교한다
        import urllib.request
        raw = urllib.request.urlopen(LIVE + "index.html?z=" + str(int(time.time() * 1000)), timeout=25).read()
        local_md5 = hashlib.md5(open(LOCAL, "rb").read()).hexdigest()
        live_md5 = hashlib.md5(raw).hexdigest()
        print("    local md5", local_md5, "· 라이브 원본 md5", live_md5, "·", len(raw), "bytes")
        check("라이브 index.html = 이 커밋 파일", local_md5 == live_md5)
        await pg.close()

        # 2) 라이브 사업자 화면 동작
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        bad = []
        pg.on("response", lambda resp: bad.append(str(resp.status) + " " + resp.url[-60:]) if resp.status >= 400 else None)
        init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
                "localStorage.setItem('king_lang','ko');"
                "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(ADMIN, ensure_ascii=False)))
        await pg.add_init_script(init)
        await pg.goto(LIVE + "?z=" + str(int(time.time() * 1000)), wait_until="domcontentloaded")
        await pg.wait_for_timeout(1800)
        await pg.evaluate("() => openRole('admin')")
        await pg.wait_for_timeout(1000)
        s = await pg.evaluate("""() => {
          const t = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
          const vis = id => { const e = document.getElementById(id); return !!(e && getComputedStyle(e).display !== 'none'); };
          const b = document.getElementById('adminTabBar');
          const r = b ? b.getBoundingClientRect() : null;
          return {tabs: [...document.querySelectorAll('#adminTabBar .ad-tab')].map(x => x.getAttribute('data-tab')),
                  on: (document.querySelector('#adminTabBar .ad-tab.on') || {}).textContent,
                  bar: r ? [Math.round(r.y), Math.round(r.width)] : null,
                  barPos: b ? getComputedStyle(b).position : null,
                  title: t('heroTitle'), hero: [t('adHomeIn'), t('adHomeWorking'), t('adHomeWait'), t('adHomePay')],
                  home: vis('adTabHome'), docW: document.documentElement.scrollWidth,
                  ad: document.body.classList.contains('ad-mode'),
                  foot: (function(){const f=document.getElementById('footLogout'); return f ? getComputedStyle(f).display : null;})()};
        }""")
        print("   ", json.dumps(s, ensure_ascii=False))
        check("라이브 3탭(홈·캠프·정산)", s["tabs"] == ["home", "camps", "pay"], s["tabs"])
        check("라이브 탭바 하단 고정", s["barPos"] == "fixed" and s["bar"] and s["bar"][0] > 600, s["bar"])
        check("라이브 진입 = 홈 탭", s["home"] and "홈" in (s["on"] or ""), s["on"])
        check("라이브 요약 숫자(3·2·1명)", s["hero"][0] == "3" and s["hero"][1] == "2" and s["hero"][2] == "1명", s["hero"])
        check("라이브 ad-mode·로그아웃 보임", s["ad"] and s["foot"] not in (None, "none"), (s["ad"], s["foot"]))
        check("라이브 360px 넘침 없음", s["docW"] == 360, s["docW"])
        await pg.screenshot(path=os.path.join(OUT, "live-home.png"), full_page=True)
        await pg.click("#adminTabBar .ad-tab[data-tab='camps']")
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=os.path.join(OUT, "live-camps.png"), full_page=True)
        await pg.click(".new-camp-banner")
        await pg.wait_for_timeout(400)
        ok_create = await pg.is_visible("#adminPanelCreate")
        await pg.fill("#wsName", "라이브 테스트 현장")
        await pg.click("#wsUseGps")
        await pg.click("#adminPanelCreate button[onclick='createWorkspace()']")
        await pg.wait_for_timeout(1300)
        qr = await pg.evaluate("() => document.getElementById('qrModal').classList.contains('open')")
        check("라이브 새 캠프 폼 열림", ok_create)
        check("라이브 캠프 생성 → QR", qr)
        await pg.evaluate("() => document.getElementById('qrModal').classList.remove('open')")
        await pg.wait_for_timeout(300)
        await pg.click("#adminTabBar .ad-tab[data-tab='pay']")
        await pg.wait_for_timeout(700)
        pay = await pg.evaluate("""() => ({rows: document.querySelectorAll('#adminPaySummary .calc-site-row').length,
            stats: getComputedStyle(document.getElementById('adminPanelStats')).display,
            cal: document.querySelectorAll('#adminStatsCalGrid > *').length})""")
        check("라이브 정산·데이터 누적", pay["rows"] >= 3 and pay["stats"] == "block" and pay["cal"] >= 28, pay)
        await pg.screenshot(path=os.path.join(OUT, "live-pay.png"), full_page=True)
        check("라이브 콘솔 에러 0", errs == [], errs[:4])
        bad = [b for b in bad if "/favicon" not in b]
        check("라이브 4xx/5xx 요청 없음", bad == [], bad[:4])
        await br.close()

    print("\n결과:", "전부 통과" if not fails else ("실패 %d개 — %s" % (len(fails), ", ".join(fails))))
    return 1 if fails else 0


import sys
sys.exit(asyncio.run(main()))

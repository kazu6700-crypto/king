"""v1.9.0 — 10단계 축소 · 마스코트 달리기 배너 검증 (360x780, DSF 3)."""

import asyncio, json, os, functools, http.server, socketserver, threading
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = "/workspace/work/attendance/king-repo"
OUT = "/workspace/downloads/chulgeunon-v190"
PORT = 8811
URL = "http://127.0.0.1:%d/index.html" % PORT
NOW = datetime.now(ZoneInfo("Asia/Seoul"))
TODAY = NOW.strftime("%Y-%m-%d")

USER = {"name": "김근무", "phone": "01022223333", "role": "worker", "gender": "M",
        "workerType": "일반직", "nationality": "KR", "nationalityName": "한국",
        "birth6": "830918", "birthDate": "1983-09-18"}
WS_ID, WS_NAME = "ws01", "셰프스푸드"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def log(mode, time="08:00:00", pay=110000, date=None):
    return {"date": date or TODAY, "time": time, "wsName": WS_NAME, "wsId": WS_ID, "mode": mode,
            "name": USER["name"], "phone": USER["phone"], "userName": USER["name"],
            "userPhone": USER["phone"], "workerType": "일반직", "dailyPay": pay, "pay": pay}


def seed(gender, logs):
    u = dict(USER)
    u["gender"] = gender
    return ("()=>{localStorage.setItem('king_user',JSON.stringify(%s));"
            "localStorage.setItem('king_logs',JSON.stringify(%s));"
            "localStorage.setItem('king_workspaces',JSON.stringify([]));"
            "localStorage.setItem('king_lang','ko');"
            "sessionStorage.setItem('king_intro_seen','1');}"
            % (json.dumps(u, ensure_ascii=False), json.dumps(logs, ensure_ascii=False)))


async def quiet_net(ctx):
    async def fake(route):
        if route.request.method == "DELETE":
            return await route.fulfill(status=204, body="")
        return await route.fulfill(status=200, content_type="application/json", body="[]")

    async def empty(route):
        return await route.fulfill(status=200, content_type="application/javascript", body="")

    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)
    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty)


async def new_page(br):
    ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3)
    await quiet_net(ctx)
    errs = []
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    await pg.goto(URL, wait_until="load")
    await pg.wait_for_timeout(1500)
    await pg.wait_for_function("()=>typeof openRole==='function'")
    await pg.evaluate(
        "()=>{ window.syncAll = async function(){}; window.syncSince = async function(){};"
        " window.dbSaveUser = async function(){ return true; }; window.dbLoadUser = async function(){ return null; };"
        " window.getCurrentGps = async ()=>({lat:37.1,lng:127.1}); }"
    )
    return ctx, pg, errs


async def boot(pg, gender, logs):
    await pg.evaluate(seed(gender, logs))
    await pg.evaluate("()=>{ try{ initScreen(); }catch(e){} try{ openRole('worker'); }catch(e){} }")
    await pg.wait_for_timeout(900)
    await pg.wait_for_function("()=>window.Battle && typeof window.Battle.play==='function'", timeout=6000)
    await pg.evaluate("()=>{ try{ Battle.refresh(); }catch(e){} }")
    await pg.wait_for_timeout(700)


PROBE = """()=>{
  const banner = document.getElementById('battleBanner');
  const stage = document.getElementById('btStage');
  const v = document.getElementById('btVideo');
  const still = document.getElementById('btStill');
  const poster = document.getElementById('btPoster');
  const br = banner.getBoundingClientRect(), sr = stage.getBoundingClientRect();
  const vr = v.getBoundingClientRect();
  return {
    tiers: CHAR_TIERS.length,
    tierNames: CHAR_TIERS.map(t => t.tier + ':' + t.name + ':' + t.from + '-' + t.to + ':' + t.min),
    maxLv: MAX_LV, maxEarned: MAX_EARNED, divineStart: DIVINE_START, assetVer: CHAR_ASSET_VER,
    lv: { t0: lvFromTotal(0), t199999: lvFromTotal(199999), t200000: lvFromTotal(200000),
          t13800000: lvFromTotal(13800000), t13999999: lvFromTotal(13999999), t14000000: lvFromTotal(14000000),
          t43000000: lvFromTotal(43000000), t99000000: lvFromTotal(99000000) },
    rng70: lvRange(70), rng71: lvRange(71), rng100: lvRange(100),
    tierOf71: getTierInfo(71).name, tierOf100: getTierInfo(100).name,
    mode: Battle.state.mode,
    dataMode: stage.getAttribute('data-mode'),
    dataAct: banner.getAttribute('data-act'),
    playingCls: stage.classList.contains('playing'),
    chip: (document.getElementById('btChip') || {}).textContent,
    note: (document.getElementById('btNote') || {}).textContent,
    noteOn: (document.getElementById('btNote') || {}).className,
    bannerH: Math.round(br.height), bannerW: Math.round(br.width),
    stageH: Math.round(sr.height), videoH: Math.round(vr.height), videoW: Math.round(vr.width),
    video: { paused: v.paused, t: Math.round(v.currentTime * 100) / 100, rs: v.readyState,
             vw: v.videoWidth, vh: v.videoHeight, src: (v.currentSrc || '').split('/').pop() },
    stillLoaded: !!still.naturalWidth, stillSrc: (still.currentSrc || '').split('/').pop(),
    posterLoaded: !!poster.naturalWidth, posterSrc: (poster.currentSrc || '').split('/').pop(),
    avatarSrc: (document.getElementById('wCharImg') || {}).getAttribute ? document.getElementById('wCharImg').getAttribute('src') : '',
    overflowX: document.documentElement.scrollWidth,
    heroH: Math.round(document.querySelector('.home2-hero').getBoundingClientRect().height)
  };
}"""


async def main():
    os.makedirs(OUT, exist_ok=True)
    serve()
    res = {}
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                       "--autoplay-policy=no-user-gesture-required"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        # ── A. 쉬는 중 (남) ───────────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "M", [])
        await pg.wait_for_timeout(600)
        res["rest_M"] = await pg.evaluate(PROBE)
        await pg.locator("#battleBanner").screenshot(path=OUT + "/01-banner-rest-M.png")
        await pg.screenshot(path=OUT + "/02-home-rest-M-360.png")

        # 자원 200 확인 (10단계 20장 + 배너 그림·영상)
        urls = ["chars/%s_%d.jpg?v=190" % (g, i) for g in ("m", "f") for i in range(1, 11)]
        urls += ["brand/run/run-m.mp4?v=190", "brand/run/run-f.mp4?v=190",
                 "brand/run/rest-m.png?v=190", "brand/run/rest-f.png?v=190",
                 "brand/run/run-m.png?v=190", "brand/run/run-f.png?v=190"]
        res["http"] = await pg.evaluate(
            """async (list)=>{const out={};for(const u of list){const r=await fetch(u,{cache:'no-store'});out[u]=r.status;}
               return out;}""", urls)

        # 아바타 모달 — 10단계
        await pg.evaluate("()=>{ try{ openAvatarPicker('w'); }catch(e){} }")
        await pg.wait_for_timeout(900)
        res["avatar"] = await pg.evaluate(
            """()=>{const g=document.getElementById('avatarModalGrid');
               return {count:g.querySelectorAll('.avatar-pick').length,
                       names:[...g.querySelectorAll('.ap-name')].map(e=>e.textContent),
                       subs:[...g.querySelectorAll('.ap-sub')].map(e=>e.textContent),
                       realms:[...g.querySelectorAll('.tier-realm')].map(e=>e.textContent),
                       thumbsLoaded:[...g.querySelectorAll('.ap-thumb')].map(e=>!!e.naturalWidth)};}""")
        await pg.screenshot(path=OUT + "/03-avatar-modal-top-360.png")
        await pg.evaluate("()=>{const g=document.getElementById('avatarModalGrid');g.scrollTop=g.scrollHeight;}")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=OUT + "/04-avatar-modal-bottom-360.png")
        await pg.evaluate("()=>{ try{ closeAvatarPicker(); }catch(e){ document.getElementById('avatarPickerModal').classList.remove('open'); } }")
        await pg.wait_for_timeout(400)
        await pg.evaluate("()=>window.scrollTo(0,0)")
        await pg.wait_for_timeout(200)
        await pg.screenshot(path=OUT + "/05-home-rest-M-top-360.png")
        res["errs_rest"] = errs[:5]
        await ctx.close()

        # ── B. 근무 중 (남) — 영상 재생 ───────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "M", [log("출근", "08:00:00")])
        await pg.wait_for_timeout(1600)
        res["work_M"] = await pg.evaluate(PROBE)
        await pg.locator("#battleBanner").screenshot(path=OUT + "/06-banner-work-M.png")
        await pg.screenshot(path=OUT + "/07-home-work-M-360.png")
        await pg.wait_for_timeout(1200)
        res["work_M_later"] = await pg.evaluate(
            "()=>{const v=document.getElementById('btVideo');return {t:Math.round(v.currentTime*100)/100,paused:v.paused,chip:document.getElementById('btChip').textContent};}")
        # 퇴근 직후 축하
        await pg.evaluate(
            "()=>{ const k=JSON.parse(localStorage.getItem('king_logs')||'[]');"
            " k.push(%s); localStorage.setItem('king_logs', JSON.stringify(k));"
            " try{ Battle.play({}, '퇴근', '퇴근 완료 · 16:58'); }catch(e){ window.__btErr=String(e); } }"
            % json.dumps(log("퇴근", "16:58:03"), ensure_ascii=False))
        await pg.wait_for_timeout(700)
        res["done"] = await pg.evaluate(PROBE)
        await pg.locator("#battleBanner").screenshot(path=OUT + "/08-banner-done-M.png")
        await pg.wait_for_timeout(2600)
        res["after_done"] = await pg.evaluate(PROBE)
        await pg.locator("#battleBanner").screenshot(path=OUT + "/09-banner-after-done-M.png")
        res["errs_work"] = errs[:5]
        await ctx.close()

        # ── C. 근무 중 (여) ─────────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "F", [log("출근", "07:40:00")])
        await pg.wait_for_timeout(1600)
        res["work_F"] = await pg.evaluate(PROBE)
        await pg.locator("#battleBanner").screenshot(path=OUT + "/10-banner-work-F.png")
        await pg.screenshot(path=OUT + "/11-home-work-F-360.png")
        res["avatar_F"] = await pg.evaluate("()=>document.getElementById('wCharImg').getAttribute('src')")
        # 성별 전환 → 배너 그림이 그 자리에서 갈아끼워지는지
        await pg.evaluate("()=>{ try{ setGender('M'); }catch(e){ try{ saveGender('M'); }catch(e2){ window.__gErr=String(e2); } } }")
        await pg.wait_for_timeout(1200)
        res["after_gender_switch"] = await pg.evaluate(PROBE)
        res["errs_F"] = errs[:5]
        await ctx.close()

        # ── D. 다크 테마 ────────────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "M", [log("출근", "08:00:00")])
        await pg.evaluate("()=>{ try{ applyTheme('blue-dark'); }catch(e){ document.documentElement.dataset.theme='blue-dark'; } }")
        await pg.wait_for_timeout(1200)
        await pg.screenshot(path=OUT + "/12-home-work-dark-360.png")
        await pg.locator("#battleBanner").screenshot(path=OUT + "/13-banner-work-dark.png")
        await ctx.close()
        await br.close()

    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main())

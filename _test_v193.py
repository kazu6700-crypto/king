"""v1.9.3 — Animated WebP(<img>) 배너 검증 (360x780, DSF 3).

확인 항목
  · 첫 진입에서 터치 없이 rest-*.webp 가 바로 보이고 '스스로 움직이는지'(두 시점 픽셀 차이)
  · 근무 중 run-*.webp 전환 · 퇴근 → done → idle 복귀 · 성별 M↔F 전환
  · prefers-reduced-motion 에서 정지 그림 폴백
  · <video> 태그 0개 · *.mp4 요청 0건 · 콘솔 에러 0건
"""

import asyncio, json, os, functools, http.server, socketserver, threading
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = "/workspace/work/attendance/king-repo"
OUT = "/workspace/downloads/chulgeunon-v193"
PORT = 8815
URL = "http://127.0.0.1:%d/index.html" % PORT
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")

USER = {"name": "김근무", "phone": "01022223333", "role": "worker", "gender": "M",
        "workerType": "일반직", "nationality": "KR", "nationalityName": "한국",
        "birth6": "830918", "birthDate": "1983-09-18"}
WS_ID, WS_NAME = "ws01", "셰프스푸드"
MP4_HITS = []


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


def log(mode, time="08:00:00", pay=110000):
    return {"date": TODAY, "time": time, "wsName": WS_NAME, "wsId": WS_ID, "mode": mode,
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


async def new_page(br, reduced=False):
    ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3,
                               reduced_motion="reduce" if reduced else "no-preference")
    await quiet_net(ctx)
    errs = []
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    pg.on("request", lambda r: MP4_HITS.append(r.url) if ".mp4" in r.url else None)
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
    await pg.wait_for_timeout(1200)


PROBE = """()=>{
  const banner = document.getElementById('battleBanner');
  const stage = document.getElementById('btStage');
  const rest = document.getElementById('btRest');
  const run = document.getElementById('btRun');
  const still = document.getElementById('btStill');
  const st = Battle.state;
  const vids = document.querySelectorAll('#battleBanner video').length;
  const info = el => el ? ({ src: (el.currentSrc||'').split('/').pop(), display: getComputedStyle(el).display,
                             loaded: !!el.naturalWidth, w: el.naturalWidth, h: el.naturalHeight }) : null;
  const sr = stage.getBoundingClientRect();
  return {
    mode: st.mode, dataMode: stage.getAttribute('data-mode'), dataAct: banner.getAttribute('data-act'),
    chip: (document.getElementById('btChip')||{}).textContent,
    videos: vids,
    rest: info(rest), run: info(run), still: info(still),
    stageH: Math.round(sr.height), stageW: Math.round(sr.width),
    dpr: window.devicePixelRatio, cssW: Math.round(rest ? rest.getBoundingClientRect().width : 0),
    cssH: Math.round(rest ? rest.getBoundingClientRect().height : 0),
    overflowX: document.documentElement.scrollWidth,
    ver: window.Battle.artVer, assets: window.Battle.assets,
    anim: document.getAnimations ? document.getAnimations().length : -1
  };
}"""


async def shot(pg, name):
    await pg.locator("#battleBanner").screenshot(path=OUT + "/" + name)


async def zoom_banner(pg, name):
    """배너를 폰 해상도(3x) 그대로 찍어 1:1 픽셀 크롭을 남긴다 — 선명도 확인용."""
    p = OUT + "/" + name
    await pg.locator("#battleBanner").screenshot(path=p)
    from PIL import Image
    im = Image.open(p)
    w, h = im.size
    im.crop((int(w * 0.30), 0, int(w * 0.72), h)).save(OUT + "/" + name.replace(".png", "-crop.png"))


async def moving(pg):
    """두 시점 스크린샷의 픽셀 차이 — 애니메이션이 스스로 돌고 있는지."""
    a = await pg.locator("#battleBanner").screenshot()
    await pg.wait_for_timeout(320)
    b = await pg.locator("#battleBanner").screenshot()
    return a != b, len(a), len(b)


async def main():
    os.makedirs(OUT, exist_ok=True)
    serve()
    res = {}
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        # ── A. 쉬는 중 (남) ──────────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "M", [])
        res["idle_M"] = await pg.evaluate(PROBE)
        res["idle_M_moving"] = await moving(pg)
        await shot(pg, "01-banner-rest-M.png")
        await zoom_banner(pg, "01b-banner-rest-M-hidpi.png")
        await pg.screenshot(path=OUT + "/02-home-rest-M-360.png")
        await pg.evaluate("()=>window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=OUT + "/03-home-idle-M-top-360.png")
        urls = ["brand/run/rest-m.webp?v=193", "brand/run/rest-f.webp?v=193",
                "brand/run/run-m.webp?v=193", "brand/run/run-f.webp?v=193",
                "brand/run/rest-m.png?v=193", "brand/run/run-m.png?v=193",
                "battle.js?v=193", "battle.css?v=193", "version.json"]
        res["http"] = await pg.evaluate(
            """async (list)=>{const out={};for(const u of list){const r=await fetch(u,{cache:'no-store'});
               out[u]=r.status+'/'+(r.headers.get('content-length')||'?');} return out;}""", urls)
        res["errs_idle"] = errs[:6]
        await ctx.close()

        # ── B. 쉬는 중 (여) ─────────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "F", [])
        res["idle_F"] = await pg.evaluate(PROBE)
        res["idle_F_moving"] = await moving(pg)
        await shot(pg, "04-banner-rest-F.png")
        await zoom_banner(pg, "04b-banner-rest-F-hidpi.png")
        await pg.screenshot(path=OUT + "/05-home-idle-F-360.png")
        res["errs_idle_F"] = errs[:6]
        await ctx.close()

        # ── C. 근무 중 (남) → 퇴근 → idle 복귀 ────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "M", [log("출근", "08:00:00")])
        await pg.wait_for_timeout(800)
        res["work_M"] = await pg.evaluate(PROBE)
        res["work_M_moving"] = await moving(pg)
        await shot(pg, "06-banner-work-M.png")
        await zoom_banner(pg, "06b-banner-work-M-hidpi.png")
        await pg.screenshot(path=OUT + "/07-home-work-M-360.png")
        await pg.evaluate(
            "()=>{ const k=JSON.parse(localStorage.getItem('king_logs')||'[]');"
            " k.push(%s); localStorage.setItem('king_logs', JSON.stringify(k));"
            " try{ Battle.play({}, '퇴근', '퇴근 완료 · 16:58'); }catch(e){ window.__btErr=String(e); } }"
            % json.dumps(log("퇴근", "16:58:03"), ensure_ascii=False))
        await pg.wait_for_timeout(700)
        res["done_M"] = await pg.evaluate(PROBE)
        await shot(pg, "08-banner-done-M.png")
        await pg.wait_for_timeout(2600)
        res["after_done_M"] = await pg.evaluate(PROBE)
        await shot(pg, "09-banner-after-done-M.png")
        res["errs_work"] = errs[:6]
        await ctx.close()

        # ── D. 근무 중 (여) → 남자로 전환 ────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "F", [log("출근", "07:40:00")])
        await pg.wait_for_timeout(800)
        res["work_F"] = await pg.evaluate(PROBE)
        await shot(pg, "10-banner-work-F.png")
        await pg.evaluate("()=>{ try{ setGender('M'); }catch(e){ window.__gErr=String(e); } }")
        await pg.wait_for_timeout(1400)
        res["after_gender_switch_work"] = await pg.evaluate(PROBE)
        await shot(pg, "11-banner-work-gender-switched-M.png")
        res["errs_gender"] = errs[:6]
        await ctx.close()

        # ── E. 쉬는 중 성별 전환 (idle 유지) ─────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "F", [])
        await pg.evaluate("()=>{ try{ setGender('M'); }catch(e){ window.__gErr=String(e); } }")
        await pg.wait_for_timeout(1400)
        res["after_gender_switch_idle"] = await pg.evaluate(PROBE)
        await shot(pg, "12-banner-rest-gender-switched-M.png")
        await ctx.close()

        # ── F. 움직임 줄이기 — 정지 그림 폴백 ────────────────────────
        ctx, pg, errs = await new_page(br, reduced=True)
        await boot(pg, "M", [])
        res["reduced_idle"] = await pg.evaluate(PROBE)
        res["reduced_moving"] = await moving(pg)
        await shot(pg, "13-banner-reduced-rest-M.png")
        res["errs_reduced"] = errs[:6]
        await ctx.close()

        # ── G. 다크 테마 ────────────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "M", [])
        await pg.evaluate("()=>{ try{ document.documentElement.setAttribute('data-theme','mint-dark'); }catch(e){} }")
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=OUT + "/14-home-dark-360.png")
        res["errs_dark"] = errs[:6]
        await ctx.close()

        # ── H. 근무 중 (여) idle→work 즉시 전환 확인 ─────────────────
        ctx, pg, errs = await new_page(br)
        await boot(pg, "M", [])
        res["switch_before"] = await pg.evaluate(PROBE)
        await pg.evaluate("()=>{ try{ Battle.work(); }catch(e){} }")
        await pg.wait_for_timeout(250)
        res["switch_after"] = await pg.evaluate(PROBE)
        await shot(pg, "15-banner-instant-work.png")
        await ctx.close()

        await br.close()

    res["mp4_requests"] = MP4_HITS[:10]
    with open(OUT + "/report.json", "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False, indent=2)[:6000])


asyncio.run(main())

"""v1.9.11 눈으로 보기 — 흰 배경 전투씬 · 몬스터 오른쪽 · 납작한 전투창.

  사용: python3 _shot_v1911.py [local|URL] [out_dir]
"""
import asyncio, functools, http.server, json, os, socketserver, sys, threading
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

ARG = sys.argv[1] if len(sys.argv) > 1 else "local"
if ARG == "local":
    PORT = 8911
    class _Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    _httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(_Q, directory="/workspace"))
    _httpd.daemon_threads = True
    threading.Thread(target=_httpd.serve_forever, daemon=True).start()
    BASE = "http://127.0.0.1:%d/work/attendance/king-repo/" % PORT
else:
    BASE = ARG.rstrip("/") + "/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v1911/_shot"

USER = {"name": "김근무", "phone": "01028467391", "role": "worker", "gender": "M",
        "workerType": "일반직", "nationality": "KR", "birthDate": "1990-01-15", "birth6": "900115"}

SEED = ("()=>{localStorage.setItem('king_user',JSON.stringify(%s));"
        "localStorage.setItem('king_lang','ko');"
        "sessionStorage.setItem('king_intro_seen','1');}" % json.dumps(USER, ensure_ascii=False))

GEO = """() => {
  const q = s => document.querySelector(s);
  const r = el => { if (!el) return null; const b = el.getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),right:Math.round(b.right),bottom:Math.round(b.bottom)}; };
  const st = q('#btStage'), foe = q('#btFoe'), ally = q('#btAlly'), dlg = q('.bt-dlg');
  const sr = st ? st.getBoundingClientRect() : null;
  return {
    stage: r(st), foe: r(foe), ally: r(ally), dlg: r(dlg),
    foeCenterPct: (foe && sr) ? Math.round((r(foe).x + r(foe).w/2 - sr.x) / sr.width * 1000)/10 : null,
    allyRightPct: (ally && sr) ? Math.round((r(ally).right - sr.x) / sr.width * 1000)/10 : null,
    foeLeftPct: (foe && sr) ? Math.round((r(foe).x - sr.x) / sr.width * 1000)/10 : null,
    sceneBg: getComputedStyle(q('#btScene')).backgroundColor,
    stageBg: getComputedStyle(st).backgroundColor,
    bannerBg: getComputedStyle(q('#battleBanner')).backgroundColor,
    dlgText: (q('#btDlgText')||{}).textContent, dlgName: (q('#btDlgName')||{}).textContent,
    era: q('#battleBanner') ? q('#battleBanner').getAttribute('data-era') : null,
    mode: st ? st.getAttribute('data-mode') : null,
    ver: (q('.intro-ver')||{}).textContent, build: window.APP_BUILD
  };
}"""


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**",
                        lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
        pg = await ctx.new_page()
        await pg.goto(BASE + "index.html?t=1911shot", wait_until="load")
        await pg.wait_for_timeout(1500)
        await pg.evaluate(SEED)
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(1800)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)

        out = {}
        for era in ("medieval", "future"):
            await pg.evaluate("(e) => { try { pickEra(e); } catch (err) {} }", era)
            await pg.wait_for_timeout(600)
            # 시대를 바꾸면 뜨는 안내 토스트가 배너 위에 그림자를 드리우므로 검사 전에 감춘다
            await pg.evaluate("() => { var tb=document.getElementById('toastBox'); if(tb){ tb.style.display='none'; tb.innerHTML=''; } }")
            await pg.wait_for_timeout(60)
            for mode in ("idle", "work", "done"):
                await pg.evaluate("(m) => { try { Battle.seek(null, m); } catch (e) {} }", mode)
                await pg.wait_for_timeout(700 if mode != "done" else 420)
                g = await pg.evaluate(GEO)
                out[era + "_" + mode] = g
                path = os.path.join(OUT, "%s_%s.png" % (era, mode))
                await pg.locator("#battleBanner").screenshot(path=path)
                await pg.screenshot(path=os.path.join(OUT, "full_%s_%s.png" % (era, mode)))
                print(era, mode, json.dumps(g, ensure_ascii=False), flush=True)
        with open(os.path.join(OUT, "geo.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        await br.close()


asyncio.run(main())

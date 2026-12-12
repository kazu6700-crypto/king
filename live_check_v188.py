"""v1.8.8 배포 확인 — 실제 GitHub Pages에서 카카오 계정에 나이·국적이 없으면 완성 화면이 뜨는지."""
import asyncio, json, os
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
URL = "https://kazu6700-crypto.github.io/king/index.html"
OUT = "/workspace/downloads/chulgeunon-v188"
USER = {"name": "김카카오", "phone": "01022223333", "role": "worker", "kakaoId": "7000001"}

async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 820}, locale="ko-KR", device_scale_factor=2)

        async def empty(route):
            await route.fulfill(status=200, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", empty)

        pg = await ctx.new_page()
        await pg.add_init_script("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang','ko');localStorage.setItem('king_user',%s);"
                                 % json.dumps(json.dumps(USER, ensure_ascii=False)))
        await pg.goto(URL + "?t=" + str(int(asyncio.get_event_loop().time())), wait_until="domcontentloaded")
        await pg.wait_for_timeout(2500)
        s = await pg.evaluate("""() => {
          const g = document.getElementById('profileGateModal');
          const b = document.getElementById('authBirth');
          return {build: window.APP_BUILD, gate: !!(g && g.classList.contains('open')),
                  title: (document.getElementById('pgTitle')||{}).textContent,
                  home: (document.getElementById('screenHome')||{}).style.display,
                  w: document.documentElement.scrollWidth};
        }""")
        print(json.dumps(s, ensure_ascii=False))
        await pg.screenshot(path=f"{OUT}/05-live-pages-gate-360.png")
        ok = s["gate"] and "프로필 완성" in (s["title"] or "") and s["w"] <= 360 and str(s["build"]).startswith("1.8.8")
        await ctx.close(); await br.close()
        print("LIVE OK" if ok else "LIVE FAIL")
        raise SystemExit(0 if ok else 1)

asyncio.run(main())

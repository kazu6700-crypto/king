import asyncio, json, os
from playwright.async_api import async_playwright

REPO = "/workspace/work/attendance/king-repo/index.html"
OUT = "/workspace/downloads/chulgeunwang-v133"
os.makedirs(OUT, exist_ok=True)

USER = {
    "name": "유용호", "phone": "01067001331", "role": "admin",
    "bizNo": "010-67-00133 1", "bizVerified": True, "gender": "M",
    "nationality": "내국인", "workerType": "일반직", "authProvider": "test",
}

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 900}, locale="ko-KR")
        page = await ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        await page.add_init_script(
            "localStorage.setItem('king_user', %s);"
            "sessionStorage.setItem('king_intro_seen','1');"
            "localStorage.setItem('king_logs','[]');"
            "localStorage.setItem('king_workspaces','[]');" % json.dumps(json.dumps(USER, ensure_ascii=False))
        )
        await page.goto("file://" + REPO)
        await page.wait_for_timeout(2500)
        await page.evaluate("showDbBadgeIfAny=()=>{};")  # noop

        home = await page.evaluate("""() => {
          const t = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
          return {
            title: t('homeCharTitle'), lv: t('homeCharLv'), earned: t('homeCharEarned'),
            next: t('homeCharNext'), summary: document.querySelector('#screenHome details summary').textContent.trim(),
            genderChip: !!document.getElementById('homeCharGender'),
            skinTag: !!document.getElementById('homeCharSkin'),
            cardText: document.querySelector('#screenHome .home-hero').innerText,
            img: document.getElementById('homeCharImg').getAttribute('src'),
            imgLoaded: document.getElementById('homeCharImg').naturalWidth,
          };
        }""")
        print("HOME", json.dumps(home, ensure_ascii=False, indent=1))
        await page.screenshot(path=OUT + "/v133-home.png", full_page=True)

        # 근무자 화면 카드
        await page.evaluate("openRole('worker')")
        await page.wait_for_timeout(1200)
        worker = await page.evaluate("""() => {
          const t = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
          return {
            title: t('wCharTitle'), lv: t('wCharLv'), earned: t('wCharEarned'), next: t('wCharNext'),
            summary: document.querySelector('#screenWorker details summary').textContent.trim(),
            skinTag: !!document.getElementById('wCharSkin'),
            cardText: document.querySelector('#screenWorker .home-hero').innerText,
          };
        }""")
        print("WORKER", json.dumps(worker, ensure_ascii=False, indent=1))
        await page.screenshot(path=OUT + "/v133-worker.png", full_page=True)

        # 등급 안내 펼침 (신계 이미지 11~15 확인)
        await page.evaluate("document.querySelector('#screenWorker details').open = true")
        await page.wait_for_timeout(1500)
        await page.screenshot(path=OUT + "/v133-tier-guide.png", full_page=True)

        imgs = await page.evaluate("""async () => {
          const out = [];
          for (const g of ['m','f']) for (let i=11;i<=15;i++) {
            const url = `chars/${g}_${i}.jpg?v=133`;
            const r = await new Promise(res => {
              const im = new Image();
              im.onload = () => res({url, w: im.naturalWidth, h: im.naturalHeight});
              im.onerror = () => res({url, w: 0, err: true});
              im.src = url;
            });
            out.push(r);
          }
          const thumbs = [...document.querySelectorAll('#wTierGrid img')].map(i => ({src: i.getAttribute('src'), w: i.naturalWidth}));
          return {divine: out, thumbs};
        }""")
        print("DIVINE", json.dumps(imgs, ensure_ascii=False, indent=1))
        print("PAGEERRORS", errs)
        await b.close()

asyncio.run(main())

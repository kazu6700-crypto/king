import asyncio, json, os, time
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
LIVE = "https://kazu6700-crypto.github.io/king/"

SEED = """
() => {
  const logs = [];
  const d = new Date(2025, 0, 1);
  for (let i = 0; i < 210; i++) {
    const ds = d.getFullYear() + '-' + ('0'+(d.getMonth()+1)).slice(-2) + '-' + ('0'+d.getDate()).slice(-2);
    logs.push({date: ds, time: '08:00:00', wsName: 'A', mode: '출근', phone: '01022223333',
               userPhone: '01022223333', dailyPay: 110000, pay: 110000});
    d.setDate(d.getDate() + 1);
  }
  saveLogs(logs);
  const u = getUser();
  u.room = {wall:'wall_basic', floor:'floor_wood', head:'', body:'', chest:'', props:[]};
  persistUser(u);
  return logs.length;
}
"""

STATE = """
() => ({
  days: window.Room.days(),
  save: document.getElementById('roomSave').disabled,
  revert: document.getElementById('roomRevert').disabled,
  savedFloor: (getUser().room||{}).floor,
  savedWall: (getUser().room||{}).wall,
  tileOn: (()=>{const b=document.querySelector('[data-item=\"floor_tile\"]'); return b?b.classList.contains('on'):null;})(),
  brickOn: (()=>{const b=document.querySelector('[data-item=\"wall_brick\"]'); return b?b.classList.contains('on'):null;})(),
  scene: window.Room3D ? window.Room3D.stats() : null,
  toast: (document.getElementById('toastBox')||{}).innerText || ''
})
"""


async def main():
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--use-gl=angle"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)

        async def empty(route):
            await route.fulfill(status=200, content_type="application/javascript", body="")
        for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
            await ctx.route(u, empty)

        async def db(route):
            if route.request.method in ("GET", "HEAD"):
                return await route.fulfill(status=200, content_type="application/json", body="[]")
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db)

        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script(
            "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang','ko');"
            "localStorage.setItem('king_user', JSON.stringify({name:'김근무',phone:'01022223333',role:'worker',"
            "kakaoId:'7000001',workerType:'일반직',gender:'F'}));"
            "localStorage.setItem('king_settings', JSON.stringify({theme:'blue-light'}));")
        await pg.goto(LIVE + "?v=%d" % int(time.time()), wait_until="domcontentloaded")
        await pg.wait_for_timeout(2200)
        await pg.evaluate("() => openRole('worker')")
        await pg.wait_for_timeout(400)
        n = await pg.evaluate(SEED)
        await pg.evaluate("() => roomOpen()")
        await pg.wait_for_timeout(1800)
        print("seeded logs:", n)
        print("A open   :", json.dumps(await pg.evaluate(STATE), ensure_ascii=False))

        await pg.evaluate("() => document.querySelector('[data-cat=\"floor\"]').click()")
        await pg.wait_for_timeout(300)
        print("floor tab:", json.dumps(await pg.evaluate(
            "() => [...document.querySelectorAll('#roomGrid [data-item]')].map(b => b.getAttribute('data-item'))"), ensure_ascii=False))
        await pg.evaluate("() => document.querySelector('[data-item=\"floor_tile\"]').click()")
        await pg.wait_for_timeout(700)
        print("B picked :", json.dumps(await pg.evaluate(STATE), ensure_ascii=False))
        await pg.locator("#roomScene").screenshot(path="/workspace/downloads/chulgeunwang-room3d/40-draft-tile.png")

        await pg.click("#roomSave")
        await pg.wait_for_timeout(600)
        print("C saved  :", json.dumps(await pg.evaluate(STATE), ensure_ascii=False))

        await pg.evaluate("() => document.querySelector('[data-cat=\"wall\"]').click()")
        await pg.wait_for_timeout(250)
        await pg.evaluate("() => document.querySelector('[data-item=\"wall_brick\"]').click()")
        await pg.wait_for_timeout(500)
        print("D dirty  :", json.dumps(await pg.evaluate(STATE), ensure_ascii=False))
        await pg.click("#roomRevert")
        await pg.wait_for_timeout(700)
        print("E revert :", json.dumps(await pg.evaluate(STATE), ensure_ascii=False))
        print("errs:", errs[:3])
        await br.close()

asyncio.run(main())

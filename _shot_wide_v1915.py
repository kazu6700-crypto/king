import asyncio, functools, http.server, json, os, socketserver, threading
from playwright.async_api import async_playwright
GLIBS="/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS): os.environ["LD_LIBRARY_PATH"]=GLIBS
CHROME=os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
PORT=8947
class _Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
socketserver.ThreadingTCPServer.allow_reuse_address=True
h=socketserver.ThreadingTCPServer(("127.0.0.1",PORT),functools.partial(_Q,directory="/workspace"))
h.daemon_threads=True; threading.Thread(target=h.serve_forever,daemon=True).start()
BASE="http://127.0.0.1:%d/work/attendance/king-repo/"%PORT
OUT="/workspace/downloads/chulgeunon-v1915/_wide"
os.makedirs(OUT,exist_ok=True)
USER={"name":"유용호","phone":"01067001331","role":"worker","gender":"M","workerType":"일반직","nationality":"KR","birthDate":"1983-09-18","birth6":"830918"}
async def main():
    async with async_playwright() as p:
        kw={"args":["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"]}
        if os.path.exists(CHROME): kw["executable_path"]=CHROME
        br=await p.chromium.launch(**kw)
        for w,tag in [(412,"412"),(480,"480"),(768,"768")]:
            ctx=await br.new_context(viewport={"width":w,"height":900},locale="ko-KR",device_scale_factor=2)
            await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", lambda r: asyncio.ensure_future(r.fulfill(status=200,content_type="application/json",body="[]")))
            pg=await ctx.new_page()
            await pg.goto(BASE+"index.html?t=1915",wait_until="load"); await pg.wait_for_timeout(1000)
            await pg.evaluate("u=>{localStorage.setItem('king_user',JSON.stringify(u));localStorage.setItem('king_lang','ko');sessionStorage.setItem('king_intro_seen','1');}",USER)
            await pg.reload(wait_until="load"); await pg.wait_for_timeout(1600)
            await pg.evaluate("()=>{try{pickEra('medieval')}catch(e){Battle.setEra('medieval')}}"); await pg.wait_for_timeout(1000)
            await pg.evaluate("()=>{try{openRole('worker')}catch(e){}}"); await pg.wait_for_timeout(1200)
            await pg.locator("#battleBanner").screenshot(path=os.path.join(OUT,"banner_%s.png"%tag))
            print(tag, await pg.evaluate("()=>({ov:document.documentElement.scrollWidth, box:(()=>{const r=document.querySelector('#btStage').getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]})()})"))
            await ctx.close()
        await br.close()
asyncio.run(main())

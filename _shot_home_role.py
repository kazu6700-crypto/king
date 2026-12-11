import asyncio, os, sys
from playwright.async_api import async_playwright
GLIBS="/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS): os.environ["LD_LIBRARY_PATH"]=GLIBS+((":"+os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME=os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
OUT=sys.argv[1] if len(sys.argv)>1 else "/workspace/downloads/home-role-check"
async def main():
    os.makedirs(OUT,exist_ok=True)
    async with async_playwright() as p:
        kw={"args":["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"]}
        if os.path.exists(CHROME): kw["executable_path"]=CHROME
        br=await p.chromium.launch(**kw)
        for w,h in ((360,780),(360,640)):
            ctx=await br.new_context(viewport={"width":w,"height":h},locale="ko-KR",device_scale_factor=3)
            async def fake(route):
                if route.request.method=="DELETE": return await route.fulfill(status=204,body="")
                return await route.fulfill(status=200,content_type="application/json",body="[]")
            await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**",fake)
            async def empty(route): await route.fulfill(status=200,content_type="application/javascript",body="")
            for u in ("**://nominatim.openstreetmap.org/**","**://cdn.sheetjs.com/**","**://t1.kakaocdn.net/**"):
                await ctx.route(u,empty)
            await ctx.add_init_script("""try{localStorage.setItem('king_user',JSON.stringify({name:'박사장',phone:'01055557777',role:'admin',adminApproved:true,kakaoId:'7000002',bizName:'린트물류',workerType:'일반직'}));}catch(e){}""")
            pg=await ctx.new_page()
            await pg.goto("file:///workspace/work/attendance/king-repo/index.html",wait_until="load")
            await pg.wait_for_timeout(600)
            await pg.evaluate("""()=>{try{localStorage.setItem('king_user',JSON.stringify({name:'박사장',phone:'01055557777',role:'admin',adminApproved:true,kakaoId:'7000002',bizzyName:'린트'}));}catch(e){}}""")
            await pg.wait_for_timeout(200)
            await pg.evaluate("()=>{ if(typeof refreshHome==='function') refreshHome(); }")
            await pg.wait_for_timeout(500)
            await pg.screenshot(path=f"{OUT}/role-{w}x{h}.png",full_page=True)
            print("shot",w,h)
        await br.close()
asyncio.run(main())

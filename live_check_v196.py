"""라이브 Pages(v1.9.6) 확인 — 실제 배포 주소에서 얼굴 엔진·모델·UI가 뜨는지"""
import asyncio, base64, json, os
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
URL = "https://kazu6700-crypto.github.io/king/"
IMG = base64.b64encode(open("/workspace/tmp/testfaces/face_a_small.jpg", "rb").read()).decode()

PROBE = ("async (b64)=>{\n"
"  try {\n"
"    await FaceID.ready();\n"
"    const img = new Image(); img.src = 'data:image/jpeg;base64,' + b64; await img.decode();\n"
"    const r = await faceapi.detectAllFaces(img, new faceapi.TinyFaceDetectorOptions({inputSize:320, scoreThreshold:0.4}))\n"
"      .withFaceLandmarks(true).withFaceDescriptors();\n"
"    if (!r[0]) return { ok:false, reason:'no face detected' };\n"
"    const d = Array.from(r[0].descriptor);\n"
"    return { ok:true, dim:d.length, selfDist:faceapi.euclideanDistance(d,d), backend:faceapi.tf.getBackend() };\n"
"  } catch (e) { return { ok:false, reason:String(e) }; }\n"
"}")

async def fake(route):
    return await route.fulfill(status=200, content_type="application/json", body="[]")

async def main():
    res = {}
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=3)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", fake)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text[:160]) if m.type == "error" else None)
        await pg.goto(URL, wait_until="domcontentloaded")
        await pg.wait_for_timeout(2500)
        res["version"] = await pg.evaluate("()=>window.APP_BUILD")
        res["faceid_loaded"] = await pg.evaluate("()=>!!window.FaceID")
        res["engine"] = await pg.evaluate(PROBE, IMG)
        res["ui"] = await pg.evaluate("()=>[!!document.getElementById('authFaceField'), !!document.getElementById('mypFaceWrap'), !!document.getElementById('mypQ_face')]")
        # 로그인 상태 → 마이페이지 얼굴 배지
        await pg.evaluate("""(d)=>{ localStorage.setItem('king_user', JSON.stringify({name:'김근무',phone:'01022223333',role:'worker',gender:'M',nationality:'KR',birth6:'830918',faceDescriptor:d}));
          sessionStorage.setItem('king_intro_seen','1'); }""", [0.0] * 128)
        await pg.reload()
        await pg.wait_for_timeout(2200)
        await pg.evaluate("()=>openMypage('info')")
        await pg.wait_for_timeout(700)
        res["mypage_badge"] = await pg.evaluate("""()=>({ badge: document.getElementById('mypFaceBadge').textContent,
          btn: document.getElementById('mypFaceBtn').textContent.trim() })""")
        await pg.locator("#mypFaceWrap").scroll_into_view_if_needed()
        await pg.screenshot(path="/workspace/downloads/chulgeunon-v196/22-live-mypage-face-360.png")
        res["errs"] = errs[:6]
        await br.close()
    print(json.dumps(res, ensure_ascii=False, indent=1))

asyncio.run(main())

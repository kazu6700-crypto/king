"""v1.9.6 검증 — 가입 얼굴 등록 · QR 안면인식 본인 확인 (360x780 · DSF 3)

  준비물: /tmp/testfaces/face_a.jpg(김테스트·본인), face_b.jpg(다른 사람·재등록), face_f.jpg(확실히 다른 사람)
          — 모두 AI 로 만든 가상 인물 사진이다 (실제 사람 아님). 카메라는 _mockcam.js 가 캔버스로 흉내 낸다.

  1) 얼굴 특징값 단위 검증: 128차원, 같은 사람 거리 < 0.5, 다른 사람 거리 > 0.5
  2) 가입: 근무자 얼굴 미등록이면 가입 차단 → 등록하면 가입 성공 + king_users.profile.faceDescriptor(128)
  3) QR: 등록한 얼굴이면 출근 기록 / 다른 얼굴이면 차단(기록 없음) / 얼굴 없으면 마이페이지 안내
  4) 마이페이지: 얼굴 등록·재등록이 localStorage + king_users.profile 에 바로 저장
  5) 얼굴 가이드: 어두운 마스크 + 타원 점선(미검출) → 초록(#22c55e) 테두리(검출)
  6) 사업자 가입은 얼굴 선택 (없어도 가입)
"""
import asyncio, functools, http.server, json, os, socketserver, threading
from datetime import datetime
from urllib.parse import urlparse, parse_qs
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
ROOT = "/workspace"
APP = "/work/attendance/king-repo"
PORT = 9096
OUT = "/workspace/downloads/chulgeunon-v196"
MOCK = open("/workspace" + APP + "/_mockcam.js").read()
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")
RES = {}
DB = {"king_users": {}, "king_attendance": {}, "king_workspaces": {}}


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=ROOT))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()


async def supa(route):
    req = route.request
    u = urlparse(req.url)
    qs = parse_qs(u.query)
    table = u.path.split("/rest/v1/")[-1].split("/")[0]
    meth = req.method
    if meth == "OPTIONS":
        return await route.fulfill(status=204, body="")
    if meth in ("POST", "PATCH"):
        try:
            body = json.loads(req.post_data or "[]")
        except Exception:
            body = []
        rows = body if isinstance(body, list) else [body]
        for row in rows:
            if table == "king_users":
                DB["king_users"][row.get("user_key")] = dict(row)
            elif table == "king_attendance":
                DB["king_attendance"][row.get("id")] = dict(row)
            elif table == "king_workspaces":
                DB["king_workspaces"][row.get("id")] = dict(row)
        return await route.fulfill(status=201, content_type="application/json", body="[]")
    if meth == "DELETE":
        if table == "king_attendance" and "id" in qs:
            DB["king_attendance"].pop(qs["id"][0].replace("eq.", ""), None)
        return await route.fulfill(status=204, body="")
    rows = list(DB[table].values()) if isinstance(DB.get(table), dict) else []
    if "user_key" in qs:
        v = qs["user_key"][0]
        if v.startswith("eq."):
            rows = [r for r in rows if r.get("user_key") == v[3:]]
        elif v.startswith("in.("):
            keys = {k.strip().strip('"') for k in v[4:-1].split(",")}
            rows = [r for r in rows if r.get("user_key") in keys]
    if "id" in qs and qs["id"][0].startswith("eq."):
        rows = [r for r in rows if r.get("id") == qs["id"][0][3:]]
    return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))


async def nts(route):
    await route.fulfill(status=200, content_type="application/json",
                        body=json.dumps({"data": [{"valid": "01", "status": {"b_stt_cd": "01", "b_stt": "계속사업자"}}]}))


async def new_page(br):
    ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR",
                               device_scale_factor=3, permissions=["camera", "geolocation"])
    await ctx.add_init_script(MOCK)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/rest/v1/**", supa)
    await ctx.route("**://api.odcloud.kr/**", nts)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text[:200]) if m.type == "error" else None)
    await pg.goto(f"http://127.0.0.1:{PORT}{APP}/index.html")
    await pg.wait_for_timeout(1600)
    return ctx, pg, errs


async def clear_and_auth(pg):
    await pg.evaluate("""()=>{ localStorage.clear(); sessionStorage.clear();
      sessionStorage.setItem('king_intro_seen','1'); }""")
    await pg.reload()
    await pg.wait_for_timeout(1500)


def descriptor_of(pg, src):
    return pg.evaluate("""async (src)=>{
      await FaceID.ready();
      const img = new Image(); img.src = src; await img.decode();
      const r = await faceapi.detectAllFaces(img, new faceapi.TinyFaceDetectorOptions({inputSize:320, scoreThreshold:0.4}))
        .withFaceLandmarks(true).withFaceDescriptors();
      return r[0] ? Array.from(r[0].descriptor) : null; }""", src)


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
            "--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required"])

        ctx, pg, errs = await new_page(br)
        await clear_and_auth(pg)

        # ── T1) 얼굴 특징값 단위 검증 ────────────────────────────────
        RES["unit"] = await pg.evaluate("""async ()=>{
          await FaceID.ready();
          const load = async src => { const i = new Image(); i.src = src; await i.decode(); return i; };
          const opts = new faceapi.TinyFaceDetectorOptions({inputSize:320, scoreThreshold:0.4});
          const A = await load('/tmp/testfaces/face_a.jpg');
          const F = await load('/tmp/testfaces/face_f.jpg');
          const ra = await faceapi.detectAllFaces(A, opts).withFaceLandmarks(true).withFaceDescriptors();
          const rf = await faceapi.detectAllFaces(F, opts).withFaceLandmarks(true).withFaceDescriptors();
          const da = Array.from(ra[0].descriptor), df = Array.from(rf[0].descriptor);
          const cv = document.createElement('canvas'); cv.width = 320; cv.height = Math.round(320*A.height/A.width);
          cv.getContext('2d').drawImage(A, 0, 0, cv.width, cv.height);   // 같은 사람, 다른 화질
          const rs = await faceapi.detectAllFaces(cv, opts).withFaceLandmarks(true).withFaceDescriptors();
          return { dimA: da.length, dimF: df.length,
                   self: faceapi.euclideanDistance(da, da),
                   selfScaled: rs[0] ? faceapi.euclideanDistance(da, Array.from(rs[0].descriptor)) : null,
                   other: faceapi.euclideanDistance(da, df),
                   threshold: FaceID.THRESHOLD,
                   matchLogic: FaceID.distance(da, da) <= FaceID.THRESHOLD,
                   mismatchLogic: FaceID.distance(da, df) > FaceID.THRESHOLD }; }""")

        A = await descriptor_of(pg, "/tmp/testfaces/face_a.jpg")
        B = await descriptor_of(pg, "/tmp/testfaces/face_b.jpg")
        F = await descriptor_of(pg, "/tmp/testfaces/face_f.jpg")
        RES["dim"] = {"a": len(A), "b": len(B), "f": len(F)}

        # ── T2) 가입: 얼굴 없으면 차단 ───────────────────────────────
        await pg.evaluate("""()=>{ googleSession = {googleId:'gtest196', email:'v196@test.com', name:'김테스트'};
          initScreen(); openSignupDetail(); pickSignupRole('worker'); }""")
        await pg.wait_for_timeout(500)
        await pg.fill("#authName", "김테스트")
        await pg.fill("#authPhone", "010-2244-8899")
        await pg.fill("#authBirth", "900305")
        await pg.select_option("#authNat", "KR")
        await pg.check("#agreePrivacy")
        await pg.check("#agreeExpose")
        await pg.wait_for_timeout(200)
        RES["signup_face_ui"] = await pg.evaluate("""()=>({
          field: getComputedStyle(document.getElementById('authFaceField')).display,
          badge: document.getElementById('authFaceBadge').textContent,
          btn: document.getElementById('authFaceBtn').textContent.trim() })""")
        await pg.locator("#authFaceBtn").scroll_into_view_if_needed()
        await pg.screenshot(path=OUT + "/01-signup-face-field-360.png")

        await pg.locator("#authSubmitBtn").click()
        await pg.wait_for_timeout(900)
        RES["signup_blocked"] = await pg.evaluate("""()=>({
          toast: document.getElementById('toastBox').textContent.trim(),
          user: localStorage.getItem('king_user'),
          pending: pendingFaceDescriptor })""")
        await pg.screenshot(path=OUT + "/02-signup-blocked-no-face-360.png")

        # 얼굴 가이드 — 얼굴이 없을 때 (점선 타원)
        await pg.evaluate("()=>{ window.__FACE_SRC=''; }")
        await pg.locator("#authFaceBtn").click()
        await pg.wait_for_selector("#fidModal.open", timeout=10000)
        await pg.wait_for_timeout(3200)
        RES["guide_empty"] = await pg.evaluate("""()=>{ const o=document.getElementById('fidOval'); const s=getComputedStyle(o);
          const st=getComputedStyle(document.getElementById('fidStage'));
          return { hint: document.getElementById('fidHint').innerText.trim(),
                   status: document.getElementById('fidStatusTx').textContent.trim(),
                   borderStyle: s.borderTopStyle, borderColor: s.borderTopColor,
                   stage: document.getElementById('fidStage').className,
                   stageSize: [document.getElementById('fidStage').clientWidth, document.getElementById('fidStage').clientHeight],
                   ovalRect: [Math.round(o.getBoundingClientRect().width), Math.round(o.getBoundingClientRect().height)] }; }""")
        await pg.screenshot(path=OUT + "/03-face-guide-no-face-360.png")

        # 얼굴 등록 — 맞추면 초록 테두리
        await pg.evaluate("()=>{ window.__FACE_SRC='/tmp/testfaces/face_a.jpg'; }")
        await pg.wait_for_selector(".fid-stage.ok", timeout=60000)
        await pg.wait_for_timeout(260)
        RES["guide_detected"] = await pg.evaluate("""()=>{ const o=document.getElementById('fidOval'); const s=getComputedStyle(o);
          return { hint: document.getElementById('fidHint').innerText.trim(),
                   borderStyle: s.borderTopStyle, borderColor: s.borderTopColor,
                   stage: document.getElementById('fidStage').className }; }""")
        await pg.screenshot(path=OUT + "/04-face-guide-detected-green-360.png")
        await pg.wait_for_function("()=>!document.getElementById('fidModal').classList.contains('open')", timeout=60000)
        await pg.wait_for_timeout(300)
        RES["signup_face_registered"] = await pg.evaluate("""()=>({
          badge: document.getElementById('authFaceBadge').textContent,
          btn: document.getElementById('authFaceBtn').textContent.trim(),
          hint: document.getElementById('authFaceHint').textContent.trim(),
          pending: pendingFaceDescriptor ? pendingFaceDescriptor.length : null,
          modal: document.getElementById('fidModal').classList.contains('open') })""")
        await pg.screenshot(path=OUT + "/05-signup-face-registered-360.png")

        # 가입 완료 → DB 저장 확인
        await pg.locator("#authSubmitBtn").click()
        await pg.wait_for_timeout(2600)
        RES["signup_done"] = await pg.evaluate("""()=>{ const u=JSON.parse(localStorage.getItem('king_user')||'null');
          return { has: !!u, name: u&&u.name, role: u&&u.role,
                   faceLen: u && u.faceDescriptor ? u.faceDescriptor.length : null,
                   faceAt: (u&&u.faceRegisteredAt)||'' }; }""")
        gkey = "google:gtest196"
        row = DB["king_users"].get(gkey) or {}
        prof = row.get("profile") or {}
        RES["db_signup"] = {"key": gkey, "name": row.get("name"), "role": row.get("role"),
                            "faceLen": len(prof.get("faceDescriptor") or []),
                            "faceAt": prof.get("faceRegisteredAt", ""),
                            "hasPhotoKey": any(k.lower().find("photo") >= 0 or k.lower().find("image") >= 0 or k.lower().find("thumb") >= 0 for k in prof.keys())}
        await pg.evaluate("()=>{ try{ goHome(); }catch(e){} }")
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=OUT + "/06-signup-done-home-360.png")
        RES["errs_signup"] = errs[:6]
        await ctx.close()

        # ── T3) 마이페이지 얼굴 등록 / 재등록 ────────────────────────
        ctx, pg, errs = await new_page(br)
        await clear_and_auth(pg)
        seed = {"userKey": "01022223333", "name": "김근무", "phone": "01022223333", "role": "worker",
                "gender": "M", "nationality": "KR", "birth6": "830918"}
        await pg.evaluate("""(u)=>{ localStorage.setItem('king_user', JSON.stringify(u));
          localStorage.setItem('king_logs','[]'); localStorage.setItem('king_lang','ko'); }""", seed)
        DB["king_users"]["01022223333"] = {"user_key": "01022223333", "name": "김근무", "phone": "01022223333",
                                           "role": "worker", "profile": dict(seed)}
        await pg.reload()
        await pg.wait_for_timeout(1800)
        await pg.locator("#mypageBtn").click()
        await pg.wait_for_timeout(700)
        RES["mypage_no_face"] = await pg.evaluate("""()=>({
          badge: document.getElementById('mypFaceBadge').textContent,
          btn: document.getElementById('mypFaceBtn').textContent.trim(),
          hint: document.getElementById('mypFaceHint').textContent.trim() })""")
        await pg.locator("#mypFaceWrap").scroll_into_view_if_needed()
        await pg.screenshot(path=OUT + "/07-mypage-face-none-360.png")

        # 등록 (얼굴 B)
        await pg.evaluate("()=>{ window.__FACE_SRC='/tmp/testfaces/face_b.jpg'; }")
        await pg.locator("#mypFaceBtn").click()
        await pg.wait_for_selector("#fidModal.open", timeout=10000)
        await pg.wait_for_selector(".fid-stage.ok", timeout=60000)
        await pg.screenshot(path=OUT + "/08-mypage-face-modal-360.png")
        await pg.wait_for_function("()=>!document.getElementById('fidModal').classList.contains('open')", timeout=60000)
        await pg.wait_for_timeout(400)
        RES["mypage_registered"] = await pg.evaluate("""()=>{ const u=JSON.parse(localStorage.getItem('king_user')||'{}');
          return { badge: document.getElementById('mypFaceBadge').textContent,
                   btn: document.getElementById('mypFaceBtn').textContent.trim(),
                   toast: document.getElementById('toastBox').textContent.trim(),
                   len: u.faceDescriptor ? u.faceDescriptor.length : null,
                   at: u.faceRegisteredAt || '' }; }""")
        RES["db_mypage_face"] = {"len": len((DB["king_users"].get("01022223333", {}).get("profile") or {}).get("faceDescriptor") or [])}
        await pg.screenshot(path=OUT + "/09-mypage-face-registered-360.png")

        # 재등록 (얼굴 A) — 값이 바뀌는지
        first = await pg.evaluate("()=>JSON.parse(localStorage.getItem('king_user')).faceDescriptor")
        await pg.evaluate("()=>{ window.__FACE_SRC='/tmp/testfaces/face_a.jpg'; }")
        await pg.locator("#mypFaceBtn").click()
        await pg.wait_for_selector("#fidModal.open", timeout=10000)
        await pg.wait_for_selector(".fid-stage.ok", timeout=60000)
        await pg.wait_for_function("()=>!document.getElementById('fidModal').classList.contains('open')", timeout=60000)
        await pg.wait_for_timeout(400)
        second = await pg.evaluate("()=>JSON.parse(localStorage.getItem('king_user')).faceDescriptor")
        RES["mypage_reregister"] = {"len1": len(first or []), "len2": len(second or []),
                                    "changed": bool(first and second and first != second),
                                    "dist": await pg.evaluate("""(p)=>FaceID.distance(p[0], p[1])""", [first, second]),
                                    "distFromA": await pg.evaluate("""(p)=>FaceID.distance(p[0], p[1])""", [second, A]),
                                    "toast": await pg.evaluate("()=>document.getElementById('toastBox').textContent.trim()")}
        await pg.screenshot(path=OUT + "/10-mypage-face-reregistered-360.png")
        RES["errs_mypage"] = errs[:6]

        # ── T4) QR — 등록한 얼굴이면 출근 기록 ─────────────────────
        await pg.evaluate("""(a)=>{ const u=JSON.parse(localStorage.getItem('king_user'));
          u.faceDescriptor = a; u.faceRegisteredAt = new Date().toISOString();
          localStorage.setItem('king_user', JSON.stringify(u));
          localStorage.setItem('king_logs','[]');
          const ws=[{id:'ws01',date:'%s',name:'셰프스푸드',gpsRadius:150,
                     pays:{'일반직':110000,'특수보직1':120000,'특수보직2':130000}}];
          localStorage.setItem('king_workspaces', JSON.stringify(ws));
          try{ goHome(); }catch(e){}
          try{ openRole('worker'); }catch(e){} }""" % TODAY, A)
        await pg.wait_for_timeout(900)
        await pg.evaluate("()=>{ window.__FACE_SRC='/tmp/testfaces/face_a.jpg'; }")
        raw = "KING|ws01|%s|%s||110000,120000,130000|" % (TODAY, "셰프스푸드")
        task = asyncio.ensure_future(pg.evaluate("(raw)=>handleQrScanned(raw)", raw))
        await pg.wait_for_selector("#fidModal.open", timeout=15000)
        await pg.wait_for_function("""()=>{ const s=document.getElementById('fidStatusTx');
          return s && /일치율|본인 확인 완료/.test(s.textContent); }""", timeout=30000)
        RES["qr_verify_modal"] = await pg.evaluate("""()=>({
          title: document.getElementById('fidTitle').textContent.trim(),
          status: document.getElementById('fidStatusTx').textContent.trim(),
          hint: document.getElementById('fidHint').innerText.trim(),
          stage: document.getElementById('fidStage').className,
          bar: document.getElementById('fidBar').style.width })""")
        await pg.screenshot(path=OUT + "/11-qr-face-verify-360.png")
        try:
            await pg.wait_for_selector("#askChoices .ask-choice", timeout=25000)
            await pg.evaluate("()=>document.querySelector('#askChoices .ask-choice').click()")
        except Exception as e:
            RES["ask_dialog"] = "skip " + repr(e)[:120]
        try:
            RES["qr_match_result"] = await asyncio.wait_for(task, timeout=25)
        except Exception as e:
            RES["qr_match_result"] = "EXC " + str(e)[:200]
        await pg.wait_for_timeout(1200)
        RES["qr_match_state"] = await pg.evaluate("""()=>({
          logs: getLogs().map(l=>[l.date,l.mode,l.wsName]),
          toast: document.getElementById('toastBox').textContent.trim() })""")
        RES["db_attendance_match"] = [{"id": k, "status": v.get("status"), "in": v.get("check_in_time")}
                                      for k, v in DB["king_attendance"].items()]
        await pg.screenshot(path=OUT + "/12-qr-attendance-done-360.png")

        # ── T5) QR — 다른 얼굴이면 차단 ─────────────────────────────
        await pg.evaluate("()=>{ localStorage.setItem('king_logs','[]'); }")
        DB["king_attendance"] = {}
        await pg.evaluate("()=>{ window.__FACE_SRC='/tmp/testfaces/face_f.jpg'; }")
        task2 = asyncio.ensure_future(pg.evaluate("(raw)=>handleQrScanned(raw)", raw))
        await pg.wait_for_selector("#fidModal.open", timeout=15000)
        await pg.wait_for_function("""()=>{ const s=document.getElementById('fidStatusTx');
          return s && /일치율/.test(s.textContent); }""", timeout=30000)
        RES["qr_mismatch_mid"] = await pg.evaluate("""()=>({
          status: document.getElementById('fidStatusTx').textContent.trim(),
          hint: document.getElementById('fidHint').innerText.trim(),
          bar: document.getElementById('fidBar').style.width })""")
        await pg.screenshot(path=OUT + "/13-qr-face-mismatch-360.png")
        try:
            RES["qr_mismatch_result"] = await asyncio.wait_for(task2, timeout=30)
        except Exception as e:
            RES["qr_mismatch_result"] = "EXC " + str(e)[:200]
        await pg.wait_for_timeout(900)
        RES["qr_mismatch_state"] = await pg.evaluate("""()=>({
          logs: getLogs().map(l=>[l.date,l.mode]),
          toast: document.getElementById('toastBox').textContent.trim(),
          modal: document.getElementById('fidModal').classList.contains('open') })""")
        RES["db_attendance_mismatch"] = list(DB["king_attendance"].keys())
        await pg.screenshot(path=OUT + "/14-qr-mismatch-blocked-360.png")

        # ── T6) QR — 얼굴 미등록이면 마이페이지 안내 ─────────────────
        await pg.evaluate("""()=>{ const u=JSON.parse(localStorage.getItem('king_user'));
          delete u.faceDescriptor; delete u.faceRegisteredAt;
          localStorage.setItem('king_user', JSON.stringify(u)); localStorage.setItem('king_logs','[]'); }""")
        task3 = asyncio.ensure_future(pg.evaluate("(raw)=>handleQrScanned(raw)", raw))
        await pg.wait_for_selector("#fidModal.open", timeout=10000)
        await pg.wait_for_timeout(500)
        RES["qr_noface"] = await pg.evaluate("""()=>({
          title: document.getElementById('fidTitle').textContent.trim(),
          message: document.getElementById('fidSub').textContent.trim(),
          toast: document.getElementById('toastBox').textContent.trim(),
          logs: getLogs().length,
          okBtn: (document.getElementById('fidOkBtn')||{}).textContent })""")
        await pg.screenshot(path=OUT + "/15-qr-no-face-alert-360.png")
        await pg.locator("#fidOkBtn").click()
        await pg.wait_for_timeout(900)
        try:
            RES["qr_noface_result"] = await asyncio.wait_for(task3, timeout=10)
        except Exception as e:
            RES["qr_noface_result"] = "EXC " + str(e)[:120]
        RES["qr_noface_mypage"] = await pg.evaluate("""()=>({
          myp: getComputedStyle(document.getElementById('screenMypage')).display,
          hero: document.getElementById('heroTitle').textContent.trim(),
          badge: document.getElementById('mypFaceBadge').textContent })""")
        await pg.screenshot(path=OUT + "/16-qr-no-face-mypage-360.png")
        RES["errs_qr"] = errs[:8]
        await ctx.close()

        # ── T7) 사업자 가입은 얼굴 선택 (없어도 가입) ─────────────────
        ctx, pg, errs = await new_page(br)
        await clear_and_auth(pg)
        await pg.evaluate("""()=>{ googleSession = {googleId:'gtest196admin', email:'admin196@test.com', name:'박사장'};
          initScreen(); openSignupDetail(); pickSignupRole('admin'); }""")
        await pg.wait_for_timeout(400)
        await pg.fill("#authBizNo", "152-60-18159")
        await pg.fill("#authBizStart", "20200101")
        await pg.fill("#authName", "박사장")
        await pg.fill("#authPhone", "010-3355-7788")
        await pg.select_option("#authNat", "KR")
        await pg.check("#agreePrivacy")
        await pg.check("#agreeExpose")
        RES["admin_face_optional"] = await pg.evaluate("""()=>({
          badge: document.getElementById('authFaceBadge').textContent,
          hint: document.getElementById('authFaceHint').textContent.trim() })""")
        await pg.locator("#authSubmitBtn").scroll_into_view_if_needed()
        await pg.screenshot(path=OUT + "/17-signup-admin-face-optional-360.png")
        await pg.locator("#authSubmitBtn").click()
        await pg.wait_for_timeout(2600)
        RES["admin_signup"] = await pg.evaluate("""()=>{ const u=JSON.parse(localStorage.getItem('king_user')||'null');
          return { has: !!u, role: u&&u.role, name: u&&u.name,
                   faceLen: u && u.faceDescriptor ? u.faceDescriptor.length : null,
                   toast: document.getElementById('toastBox').textContent.trim() }; }""")
        RES["errs_admin"] = errs[:6]
        await ctx.close()

        # ── T8) 실제 카메라 경로: 후면 QR 스캔 → 전면 얼굴 확인 → 출근 ──
        ctx, pg, errs = await new_page(br)
        await clear_and_auth(pg)
        seed2 = {"userKey": "01022223333", "name": "김근무", "phone": "01022223333", "role": "worker",
                 "gender": "M", "nationality": "KR", "birth6": "830918", "workerType": "일반직"}
        await pg.evaluate("""(a)=>{ const u = %s; u.faceDescriptor = a; u.faceRegisteredAt = new Date().toISOString();
          localStorage.setItem('king_user', JSON.stringify(u)); localStorage.setItem('king_logs','[]');
          const ws=[{id:'ws01',date:'%s',name:'셰프스푸드',gpsRadius:150,
                     pays:{'일반직':110000,'특수보직1':120000,'특수보직2':130000}}];
          localStorage.setItem('king_workspaces', JSON.stringify(ws)); }""" % (json.dumps(seed2), TODAY), A)
        await pg.reload()
        await pg.wait_for_timeout(1900)
        await pg.evaluate("()=>{ try{ openRole('worker'); }catch(e){} }")
        await pg.wait_for_timeout(700)
        raw2 = "KING|ws01|%s|%s||110000,120000,130000|" % (TODAY, "%EC%85%B0%ED%94%84%EC%8A%A4%ED%91%B8%EB%93%9C")
        RES["qr_src"] = await pg.evaluate("""(raw)=>{ const qr = qrcode(0, 'M'); qr.addData(raw); qr.make();
          window.__QR_SRC = qr.createDataURL(10, 8); window.__FACE_SRC = '/tmp/testfaces/face_a.jpg';
          return window.__QR_SRC.slice(0, 30); }""", raw2)
        await pg.evaluate("()=>openQrCheck('출근')")
        await pg.wait_for_selector("#camWrap", state="visible", timeout=15000)
        await pg.screenshot(path=OUT + "/19-qr-camera-scanning-360.png")
        await pg.wait_for_selector("#fidModal.open", timeout=30000)
        RES["qr_cam_handoff"] = await pg.evaluate("""()=>({
          cam: document.getElementById('camWrap').style.display,
          stream: !!videoStream,
          timer: !!scanTimer,
          title: document.getElementById('fidTitle').textContent.trim(),
          stage: document.getElementById('fidStage').className })""")
        await pg.wait_for_function("""()=>{ const s=document.getElementById('fidStatusTx');
          return s && /일치율|본인 확인 완료/.test(s.textContent); }""", timeout=30000)
        await pg.screenshot(path=OUT + "/20-qr-camera-face-360.png")
        try:
            await pg.wait_for_selector("#askChoices .ask-choice", timeout=25000)
            await pg.evaluate("()=>document.querySelector('#askChoices .ask-choice').click()")
        except Exception as e:
            RES["qr_cam_ask"] = "skip " + repr(e)[:100]
        await pg.wait_for_timeout(1600)
        RES["qr_cam_done"] = await pg.evaluate("""()=>({
          logs: getLogs().map(l=>[l.date,l.mode,l.wsName]),
          toast: document.getElementById('toastBox').textContent.trim(),
          face: document.getElementById('fidModal').classList.contains('open') })""")
        RES["db_attendance_cam"] = [{"id": k, "status": v.get("status")} for k, v in DB["king_attendance"].items()]
        await pg.screenshot(path=OUT + "/21-qr-camera-attendance-done-360.png")
        RES["errs_cam"] = errs[:6]
        await ctx.close()
        await br.close()

    with open(OUT + "/result.json", "w", encoding="utf-8") as f:
        json.dump(RES, f, ensure_ascii=False, indent=1)
    print(json.dumps(RES, ensure_ascii=False, indent=1))


asyncio.run(main())

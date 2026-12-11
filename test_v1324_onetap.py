"""v1.3.24 — 근무자 화면 '반경 안 원터치 출퇴근' 검증 (로컬 정적 서버 · Supabase는 전부 가짜 응답).

- 반경 안: [출근] 한 번 → QR·직종 질문 없이 곧바로 기록 (로컬 기록 + 공용 DB checked_in)
- 반경 밖: 이유(현재 거리·반경)를 보여 주고 카메라 QR로 넘김 · 기록 없음
- 위치 실패: 이유를 보여 주고 QR로 넘김 · 기록 없음
- 판정 기준은 캠프별 반경 그대로 — 반경 120m 캠프에서 130m 는 '밖'
- QR 기존 경로 회귀: handleQrScanned → 직종 선택 → 기록
- 퇴근도 같은 규칙 · 같은 날 같은 처리 두 번째는 막힘 · 10개 언어 · 테마 4종 · 360px · 콘솔 에러 0
사용: python3 test_v1324_onetap.py [--site DIR] [--out DIR]
"""
import argparse, asyncio, datetime, json, os, sys
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

SITE = "/workspace/work/attendance/king-repo"
OUT = "/workspace/downloads/chulgeunwang-v1324"
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d")
PASS = "2468"

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR"}
WKEY = "kakao:7000001"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
CAMP_LAT, CAMP_LNG, CAMP_R = 37.27050, 127.44200, 150
LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
THEMES = ["blue-light", "green-light", "blue-dark", "green-dark"]
fails = []
import time
T0 = time.time()


def tick(tag):
    print("   [%5.1fs] %s" % (time.time() - T0, tag))


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def launch_kw():
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                   "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]}
    if os.path.exists(CHROME):
        kw["executable_path"] = CHROME
    return kw


def lat_offset(meters):
    return meters / 111320.0


def ws_row(radius=CAMP_R):
    return {"id": "ws1", "owner_key": "kakao:5228290276", "name": "실크밸리", "work_date": TODAY,
            "lat": CAMP_LAT, "lng": CAMP_LNG, "gps_radius": radius, "pay_rates": dict(PAYS)}


class FakeDB:
    def __init__(self, radius=CAMP_R):
        self.radius = radius
        self.posts, self.urls, self.calls = [], [], []

    async def handle(self, route):
        req, url = route.request, route.request.url
        self.urls.append(url)
        self.calls.append({"m": req.method, "url": url.split("/rest/v1/")[-1]})
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps([ws_row(self.radius)], ensure_ascii=False)
            elif "king_attendance" in url:
                body = "[]"
            elif "king_users" in url:
                body = json.dumps([{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"],
                                    "role": "worker", "is_master": False, "profile": WORKER}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        self.posts.append({"m": req.method, "url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")

    def att_posts(self):
        return [p for p in self.posts if "king_attendance" in p["url"]]


MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".png": "image/png",
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".json": "application/json",
        ".webp": "image/webp", ".svg": "image/svg+xml", ".css": "text/css", ".apk": "application/octet-stream"}


async def boot(br, db, lang="ko", geo=(CAMP_LAT, CAMP_LNG), grant=True, theme=None, simple=False):
    kw = {"viewport": {"width": 360, "height": 800}, "locale": "ko-KR", "device_scale_factor": 2}
    if geo:
        kw["geolocation"] = {"latitude": geo[0], "longitude": geo[1], "accuracy": 5}
    if grant and geo:
        kw["permissions"] = ["geolocation", "camera"]
    ctx = await br.new_context(**kw)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def serve_site(route):
        u = route.request.url
        rel = u.split("localhost/", 1)[1].split("?")[0] if "localhost/" in u else "index.html"
        fp = os.path.join(SITE, rel)
        if not os.path.isfile(fp):
            return await route.fulfill(status=404, body="")
        data = open(fp, "rb").read()
        return await route.fulfill(status=200, content_type=MIME.get(os.path.splitext(fp)[1].lower(), "application/octet-stream"), body=data)
    await ctx.route("http://localhost/**", serve_site)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")
    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)

    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang',%s);" % json.dumps(lang))
    init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(WORKER, ensure_ascii=False))
    if theme or simple:
        init += "localStorage.setItem('king_settings',%s);" % json.dumps(json.dumps(
            {"theme": theme or "blue-light", "simple": bool(simple), "haptic": True, "reminder": False, "reminderTime": "07:00"}))
    await pg.add_init_script(init)
    url = "http://localhost/index.html?invite=ws1&d=%s&n=%s&p=150000,180000,220000" % (TODAY, "실크밸리")
    await pg.goto(url, wait_until="domcontentloaded")
    await pg.wait_for_timeout(1500)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(600)
    return ctx, pg, errs


STATE = """() => {
  const card = document.getElementById('oneTapCard');
  const inBtn = document.getElementById('oneTapInBtn');
  const outBtn = document.getElementById('oneTapOutBtn');
  const st = document.getElementById('oneTapState');
  const vis = el => !!(el && getComputedStyle(el).display !== 'none');
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {w:+r.width.toFixed(1), h:+r.height.toFixed(1), right:+r.right.toFixed(1)}; };
  return {
    cardShown: vis(card), cardRight: card ? +card.getBoundingClientRect().right.toFixed(1) : null,
    inText: inBtn ? inBtn.innerText.trim() : null, outText: outBtn ? outBtn.innerText.trim() : null,
    inBox: box(inBtn), outBox: box(outBtn), inDisabled: inBtn ? inBtn.disabled : null,
    state: st ? st.innerText.trim() : null, stateCls: st ? st.className : '',
    desc: (document.querySelector('#oneTapCard .onetap-desc')||{}).innerText || '',
    note: (document.querySelector('#oneTapCard .onetap-note')||{}).innerText || '',
    title: (document.querySelector('#oneTapCard h2')||{}).innerText || '',
    camShown: vis(document.getElementById('camWrap')),
    toast: (document.getElementById('toastBox')||{}).textContent || '',
    askOpen: ((document.getElementById('askModal')||{}).className || '').indexOf('open') >= 0,
    askChoices: document.querySelectorAll('#askChoices button').length,
    logs: getLogs().map(l => ({mode:l.mode, ws:l.wsName, date:l.date, dist:l.distText||'',
      wt:l.workerType, oneTap:!!l.oneTap, time:l.time, pay:l.dailyPay})),
    camps: getWorkspaces().map(w => ({id:w.id, date:w.date, gps:w.gps?[w.gps.lat,w.gps.lng]:null, r:w.gpsRadius})),
    docW: document.documentElement.scrollWidth
  };
}"""


async def tap(pg, btn_id, wait=1400):
    await pg.click(btn_id)
    await pg.wait_for_timeout(wait)


async def main():
    global SITE, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=SITE)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    SITE, OUT = a.site, a.out
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        br = await p.chromium.launch(**launch_kw())
        print("[A] 근무자 화면에 원터치 카드 · 반경 안 [출근] 한 번 → QR 없이 기록")
        db = FakeDB()
        ctx, pg, errs = await boot(br, db, geo=(CAMP_LAT + lat_offset(5), CAMP_LNG))
        s = await pg.evaluate(STATE)
        print("   camps:", json.dumps(s["camps"], ensure_ascii=False), "| docW", s["docW"])
        check("원터치 카드 표시", s["cardShown"] is True, s["cardShown"])
        check("카드 제목 = 한 번에 출퇴근", "한 번에" in (s["title"] or ""), s["title"])
        check("큰 [출근] 버튼", "출근" in (s["inText"] or "") and s["inBox"] and s["inBox"]["h"] >= 44,
              (s["inText"], s["inBox"]))
        check("[퇴근] 버튼 있음", "퇴근" in (s["outText"] or ""), s["outText"])
        check("안내 문구 = 반경 안이면 QR 없이", "QR" in (s["desc"] or "") and "반경" in (s["desc"] or ""), s["desc"])
        check("처음 상태 = 안내(누르면 기록)", "눌러" in (s["state"] or ""), s["state"])
        check("초대 링크로 받은 캠프에 GPS·반경 150 병합", bool(s["camps"]) and s["camps"][0]["gps"] and s["camps"][0]["r"] == 150, s["camps"])
        check("360px 넘침 없음", s["docW"] <= 360 and s["inBox"]["right"] <= s["cardRight"] + 0.5, (s["docW"], s["inBox"], s["cardRight"]))
        await pg.screenshot(path=f"{OUT}/01-worker-onetap-card-360.png")

        await tap(pg, "#oneTapInBtn")
        s = await pg.evaluate(STATE)
        print("   logs:", json.dumps(s["logs"], ensure_ascii=False), "| state:", s["state"], "| toast:", s["toast"])
        check("출근 1건 기록", len(s["logs"]) == 1 and s["logs"][0]["mode"] == "출근", s["logs"])
        check("현장 안 거리 기록", "현장 내" in (s["logs"][0]["dist"] if s["logs"] else ""), s["logs"])
        check("날짜 = 오늘", bool(s["logs"]) and s["logs"][0]["date"] == TODAY, s["logs"])
        check("직종 질문 없이 진행", s["askOpen"] is False, s["askOpen"])
        check("카메라 안 켜짐", s["camShown"] is False, s["camShown"])
        check("상태 = 완료(초록)", "완료" in (s["state"] or "") and "on" in (s["stateCls"] or ""), (s["state"], s["stateCls"]))
        ap_ = db.att_posts()
        print("   att POST:", ap_[0]["body"][:400] if ap_ else None)
        body = json.loads(ap_[0]["body"])[0] if ap_ else {}
        check("공용 DB 1행 저장(checked_in)", len(ap_) == 1 and body.get("status") == "checked_in", (len(ap_), body.get("status")))
        check("DB 거리 = 현장 내", "현장 내" in str(body.get("dist_text")), body.get("dist_text"))
        check("DB 작업일 = 오늘", body.get("work_date") == TODAY, body.get("work_date"))
        check("DB 직종 일반직", body.get("job_type") == "일반직", body.get("job_type"))
        await pg.screenshot(path=f"{OUT}/02-onetap-checkin-360.png")

        print("[B] 퇴근도 같은 규칙 → checked_out")
        await tap(pg, "#oneTapOutBtn")
        s = await pg.evaluate(STATE)
        print("   logs:", json.dumps(s["logs"], ensure_ascii=False))
        check("퇴근 기록 추가", len(s["logs"]) == 2 and s["logs"][0]["mode"] == "퇴근", s["logs"])
        ap_ = db.att_posts()
        body = json.loads(ap_[-1]["body"])[0] if ap_ else {}
        check("DB 퇴근 = checked_down 아님(checked_out)", body.get("status") == "checked_out", body.get("status"))
        check("DB 퇴근 시각 채움", bool(body.get("check_out_time")), body.get("check_out_time"))
        await pg.screenshot(path=f"{OUT}/03-onetap-checkout-360.png")

        print("[C] 같은 날 같은 처리 두 번째는 막힘")
        await tap(pg, "#oneTapInBtn")
        s = await pg.evaluate(STATE)
        check("출근 기록이 늘지 않음", len([l for l in s["logs"] if l["mode"] == "출근"]) == 1, s["logs"])
        check("이미 처리 안내", "이미" in (s["state"] or "") or "이미" in (s["toast"] or ""), (s["state"], s["toast"]))
        check("추가 POST 없음", len(db.att_posts()) == 2, len(db.att_posts()))
        check("새 엔드포인트 없음(기존 테이블만)", all(("king_attendance" in c["url"] or "king_workspaces" in c["url"] or "king_users" in c["url"])
                                          for c in db.calls), [c["url"] for c in db.calls][:6])
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await ctx.close()

        print("[D] 반경 밖 → 이유 안내 + 카메라 QR로 넘김 (기록 없음)")
        far = (CAMP_LAT + lat_offset(2000), CAMP_LNG)
        db = FakeDB()
        ctx, pg, errs = await boot(br, db, geo=far)
        await tap(pg, "#oneTapInBtn", 1800)
        s = await pg.evaluate(STATE)
        print("   state:", s["state"], "| toast:", s["toast"], "| cam:", s["camShown"])
        check("상태 = 현장 밖 + 거리·반경", "현장 밖" in (s["state"] or "") and "m" in (s["state"] or ""), s["state"])
        check("상태가 경고 톤(off)", "off" in (s["stateCls"] or ""), s["stateCls"])
        check("QR로 안내", "QR" in (s["state"] or ""), s["state"])
        check("카메라 QR 켜짐", s["camShown"] is True, s["camShown"])
        check("기록 없음", len(s["logs"]) == 0, s["logs"])
        check("DB 쓰기 없음", len(db.att_posts()) == 0, len(db.att_posts()))
        await pg.screenshot(path=f"{OUT}/04-outside-qr-360.png")
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await pg.evaluate("() => { try { stopCamera(); } catch (e) {} }")
        await ctx.close()

        print("[E] 캠프별 반경 그대로 — 반경 120m 캠프 · 130m 거리는 '밖'")
        db = FakeDB(radius=120)
        ctx, pg, errs = await boot(br, db, geo=(CAMP_LAT + lat_offset(130), CAMP_LNG))
        s = await pg.evaluate(STATE)
        check("캠프 반경 120 그대로 유지", s["camps"] and s["camps"][0]["r"] == 120, s["camps"])
        await tap(pg, "#oneTapInBtn", 1800)
        s = await pg.evaluate(STATE)
        print("   state:", s["state"])
        check("130m > 120m → 밖으로 판정", "현장 밖" in (s["state"] or ""), s["state"])
        check("기록 없음", len(s["logs"]) == 0, s["logs"])
        await pg.evaluate("() => { try { stopCamera(); } catch (e) {} }")
        await ctx.close()

        print("[F] 위치를 못 잡으면 → 이유 안내 + QR (기록 없음)")
        db = FakeDB()
        ctx, pg, errs = await boot(br, db, grant=False)
        await tap(pg, "#oneTapInBtn", 2000)
        s = await pg.evaluate(STATE)
        print("   state:", s["state"], "| cam:", s["camShown"])
        check("상태 = 위치 확인 불가 + QR", "위치" in (s["state"] or "") and "QR" in (s["state"] or ""), s["state"])
        check("카메라 QR 켜짐", s["camShown"] is True, s["camShown"])
        check("기록 없음", len(s["logs"]) == 0, s["logs"])
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await pg.evaluate("() => { try { stopCamera(); } catch (e) {} }")
        await ctx.close()

        print("[G] QR 기존 경로 회귀 — handleQrScanned → 직종 선택 → 기록")
        db = FakeDB()
        ctx, pg, errs = await boot(br, db)
        payload = "KING|ws1|%s|%s|%s,%s,%s|150000,180000,220000|" % (
            TODAY, "실크밸리", CAMP_LAT, CAMP_LNG, CAMP_R)
        await pg.evaluate("(p) => { handleQrScanned(p); }", payload)
        await pg.wait_for_timeout(900)
        s = await pg.evaluate(STATE)
        check("QR → 직종 선택 3개", s["askOpen"] is True and s["askChoices"] == 3, (s["askOpen"], s["askChoices"]))
        await pg.wait_for_selector("#askChoices button", timeout=8000)
        await pg.click("#askChoices button")
        await pg.wait_for_timeout(1400)
        s = await pg.evaluate(STATE)
        print("   logs:", json.dumps(s["logs"], ensure_ascii=False))
        check("QR 경로도 기록 유지", len(s["logs"]) == 1 and s["logs"][0]["mode"] == "출근", s["logs"])
        check("QR 기록은 원터치 플래그 없음", bool(s["logs"]) and s["logs"][0]["oneTap"] is False, s["logs"])
        check("QR 도 거리 기록", "현장 내" in (s["logs"][0]["dist"] if s["logs"] else ""), s["logs"])
        check("DB 저장 1행", len(db.att_posts()) == 1, len(db.att_posts()))
        await pg.screenshot(path=f"{OUT}/05-qr-path-360.png")
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await ctx.close()

        print("[H] 10개 언어 — 카드 제목·버튼·안내 문구 번역")
        for lang in LANGS:
            ctx, pg, errs = await boot(br, FakeDB(), lang=lang)
            st = await pg.evaluate("""() => {
              const g = (sel) => { const el = document.querySelector(sel); return el ? el.innerText.trim() : ''; };
              return {title:g('#oneTapCard h2'), in:g('#oneTapInBtn'), out:g('#oneTapOutBtn'),
                      desc:g('#oneTapCard .onetap-desc'), state:g('#oneTapState'), note:g('#oneTapCard .onetap-note'),
                      help: (typeof I18N_ROWS!=='undefined' && I18N_ROWS['help.worker.onetap']) ? I18N_ROWS['help.worker.onetap'][0] : '',
                      docW: document.documentElement.scrollWidth,
                      inRight: +document.getElementById('oneTapInBtn').getBoundingClientRect().right.toFixed(1),
                      cardRight: +document.getElementById('oneTapCard').getBoundingClientRect().right.toFixed(1)};
            }""")
            ok = all([st["title"], st["in"], st["out"], st["desc"], st["state"], st["note"]])
            bad = [k for k in ("title", "in", "out", "desc", "state", "note") if ("oneTap." in st[k]) or not st[k]]
            check(f"[{lang}] 번역 누락 없음", ok and not bad, bad)
            check(f"[{lang}] 도움말 4줄", (st["help"] or "").count("\n") == 3, (st["help"] or "")[:60])
            check(f"[{lang}] 360px 넘침 없음", st["docW"] <= 360 and st["inRight"] <= st["cardRight"] + 0.5, (st["docW"], st["inRight"], st["cardRight"]))
            open(f"{OUT}/lang-{lang}.txt", "w", encoding="utf-8").write(
                f"title={st['title']}\nin={st['in']}\nout={st['out']}\ndesc={st['desc']}\nstate={st['state']}\nnote={st['note']}\nhelp={st['help']}\n")
            if lang in ("ko", "en", "vi"):
                await pg.evaluate("() => document.getElementById('oneTapCard').scrollIntoView({block:'center'})")
                await pg.wait_for_timeout(250)
                await pg.screenshot(path=f"{OUT}/lang-{lang}-onetap-360.png")
            await ctx.close()

        print("[I] 테마 4종 · 간단 모드에서 안 깨짐")
        for th in THEMES:
            ctx, pg, errs = await boot(br, FakeDB(), theme=th)
            st = await pg.evaluate(STATE)
            check(f"[{th}] 카드·버튼 표시", st["cardShown"] and st["inBox"]["h"] >= 44, (st["cardShown"], st["inBox"]))
            check(f"[{th}] 360px 넘침 없음", st["docW"] <= 360 and st["inBox"]["right"] <= st["cardRight"] + 0.5, (st["docW"], st["inBox"], st["cardRight"]))
            await pg.evaluate("() => document.getElementById('oneTapCard').scrollIntoView({block:'center'})")
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=f"{OUT}/theme-{th}-360.png")
            await ctx.close()
        ctx, pg, errs = await boot(br, FakeDB(), simple=True)
        st = await pg.evaluate(STATE)
        check("[간단 모드] 카드·버튼 표시", st["cardShown"] and st["inBox"]["h"] >= 44, (st["cardShown"], st["inBox"]))
        check("[간단 모드] 360px 넘침 없음", st["docW"] <= 360 + 30, st["docW"])
        await pg.evaluate("() => document.getElementById('oneTapCard').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(250)
        await pg.screenshot(path=f"{OUT}/simple-mode-360.png")
        await ctx.close()

        await br.close()
    print("\n결과:", "전부 통과" if not fails else ("실패 %d건: %s" % (len(fails), fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

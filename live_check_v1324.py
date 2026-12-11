"""v1.3.24 라이브(GitHub Pages) 확인 — Supabase 요청은 전부 가짜 응답(운영 DB 무접촉).

- 라이브 index.html = 로컬 index.html (MD5) · 표기 v1.3.24 · 이전 표기(v1.3.23 배지) 없음
- 라이브 근무자 화면에 큰 [출근] 버튼 · 반경 안에서 한 번 누르면 QR 없이 기록(로컬 + 가짜 DB 1행)
- 반경 밖이면 이유를 보여 주고 카메라 QR로 넘김 · 기록 없음
- 360px 넘침 없음 · 콘솔 에러 0
- 스크린숏 → downloads/chulgeunwang-v1324-live/
사용: python3 live_check_v1324.py
"""
import asyncio, datetime, hashlib, json, os, sys, urllib.request
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

LOCAL = "/workspace/work/attendance/king-repo/index.html"
LIVE_PAGE = "https://kazu6700-crypto.github.io/king/"
LIVE_HTML = "https://kazu6700-crypto.github.io/king/index.html"
OUT = "/workspace/downloads/chulgeunwang-v1324-live"
VER = "v1.3.24"
PREV = "v1.3.23"
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d")
CAMP_LAT, CAMP_LNG, CAMP_R = 37.27050, 127.44200, 150

WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "M", "nationality": "KR"}
WKEY = "kakao:7000001"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
fails = []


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


class FakeDB:
    def __init__(self):
        self.posts = []

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                rows = [{"id": "ws1", "owner_key": "kakao:5228290276", "name": "실크밸리", "work_date": TODAY,
                         "lat": CAMP_LAT, "lng": CAMP_LNG, "gps_radius": CAMP_R, "pay_rates": dict(PAYS)}]
            elif "king_attendance" in url:
                rows = []
            elif "king_users" in url:
                rows = [{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"], "role": "worker",
                         "is_master": False, "profile": WORKER}]
            else:
                rows = []
            return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows, ensure_ascii=False))
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        self.posts.append({"url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")

    def att_posts(self):
        return [p for p in self.posts if "king_attendance" in p["url"]]


async def open_worker(br, db, geo):
    kw = {"viewport": {"width": 360, "height": 800}, "locale": "ko-KR", "device_scale_factor": 2}
    if geo:
        kw["geolocation"] = {"latitude": geo[0], "longitude": geo[1], "accuracy": 5}
        kw["permissions"] = ["geolocation", "camera"]
    ctx = await br.new_context(**kw)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")
    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang','ko');"
            "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(WORKER, ensure_ascii=False)))
    await pg.add_init_script(init)
    await pg.goto(LIVE_PAGE + "?invite=ws1&d=%s&n=%s&p=150000,180000,220000" % (TODAY, "실크밸리"),
                  wait_until="domcontentloaded", timeout=45000)
    await pg.wait_for_timeout(2200)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(800)
    return ctx, pg, errs


STATE = """() => {
  const card = document.getElementById('oneTapCard');
  const inBtn = document.getElementById('oneTapInBtn');
  const st = document.getElementById('oneTapState');
  const vis = el => !!(el && getComputedStyle(el).display !== 'none');
  const rb = inBtn ? inBtn.getBoundingClientRect() : null;
  return {
    cardShown: vis(card), inText: inBtn ? inBtn.innerText.trim() : null,
    inH: rb ? +rb.height.toFixed(1) : null, inRight: rb ? +rb.right.toFixed(1) : null,
    cardRight: card ? +card.getBoundingClientRect().right.toFixed(1) : null,
    state: st ? st.innerText.trim() : null, stateCls: st ? st.className : '',
    camShown: vis(document.getElementById('camWrap')),
    toast: (document.getElementById('toastBox')||{}).textContent || '',
    logs: getLogs().map(l => ({mode:l.mode, ws:l.wsName, date:l.date, dist:l.distText||'', oneTap:!!l.oneTap})),
    docW: document.documentElement.scrollWidth
  };
}"""


async def main():
    os.makedirs(OUT, exist_ok=True)
    print("[A] 라이브 배포본 대조")
    live = urllib.request.urlopen(LIVE_HTML + "?t=" + str(os.getpid()), timeout=40).read()
    loc = open(LOCAL, "rb").read()
    m_live, m_loc = hashlib.md5(live).hexdigest(), hashlib.md5(loc).hexdigest()
    check("라이브 MD5 = 로컬 MD5", m_live == m_loc, f"live={m_live} local={m_loc}")
    txt = live.decode("utf-8", "replace")
    check(f"라이브 표기 {VER}", f"출근왕 {VER}" in txt, txt.count("출근왕"))
    check(f"이전 표기({PREV}) 배지 없음", f"출근왕 {PREV}" not in txt and f'">{PREV} ·' not in txt)
    check("라이브에 원터치 카드 마크업", 'id="oneTapInBtn"' in txt and "oneTouchCheck" in txt and "commitAttendance" in txt)
    print("   MD5", m_live, len(live), "bytes")

    async with async_playwright() as p:
        br = await p.chromium.launch(**launch_kw())

        print("[B] 라이브 — 반경 안 원터치 출근 (QR 없이 · 가짜 DB 1행)")
        db = FakeDB()
        ctx, pg, errs = await open_worker(br, FakeDB(), (CAMP_LAT + lat_offset(6), CAMP_LNG))
        s = await pg.evaluate(STATE)
        print("   ", json.dumps({k: s[k] for k in ("cardShown", "inText", "inH", "state", "docW")}, ensure_ascii=False))
        check("라이브 원터치 카드 표시", s["cardShown"] is True, s["cardShown"])
        check("큰 [출근] 버튼(높이 44px 이상)", "출근" in (s["inText"] or "") and (s["inH"] or 0) >= 44, (s["inText"], s["inH"]))
        check("360px 넘침 없음", s["docW"] <= 360 and s["inRight"] <= s["cardRight"] + 0.5, (s["docW"], s["inRight"], s["cardRight"]))
        await pg.screenshot(path=f"{OUT}/01-live-onetap-card-360.png")
        await pg.click("#oneTapInBtn")
        await pg.wait_for_timeout(1600)
        s = await pg.evaluate(STATE)
        print("   logs:", json.dumps(s["logs"], ensure_ascii=False), "| state:", s["state"])
        check("출근 1건 기록", len(s["logs"]) == 1 and s["logs"][0]["mode"] == "출근", s["logs"])
        check("현장 안 거리", "현장 내" in (s["logs"][0]["dist"] if s["logs"] else ""), s["logs"])
        check("카메라 안 켜짐", s["camShown"] is False, s["camShown"])
        check("상태 = 완료(초록)", "완료" in (s["state"] or "") and "on" in (s["stateCls"] or ""), (s["state"], s["stateCls"]))
        await pg.screenshot(path=f"{OUT}/02-live-onetap-checkin-360.png")
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await ctx.close()

        print("[C] 라이브 — 반경 밖이면 이유 안내 + QR (기록 없음)")
        db2 = FakeDB()
        ctx, pg, errs = await open_worker(br, db2, (CAMP_LAT + lat_offset(1800), CAMP_LNG))
        await pg.click("#oneTapInBtn")
        await pg.wait_for_timeout(1900)
        s = await pg.evaluate(STATE)
        print("   state:", s["state"], "| cam:", s["camShown"])
        check("상태 = 현장 밖 + 거리·반경", "현장 밖" in (s["state"] or "") and "m" in (s["state"] or ""), s["state"])
        check("QR로 안내", "QR" in (s["state"] or ""), s["state"])
        check("카메라 QR 켜짐", s["camShown"] is True, s["camShown"])
        check("기록 없음", len(s["logs"]) == 0, s["logs"])
        check("DB 쓰기 없음", len(db2.att_posts()) == 0, len(db2.att_posts()))
        await pg.screenshot(path=f"{OUT}/03-live-outside-qr-360.png")
        check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
        await pg.evaluate("() => { try { stopCamera(); } catch (e) {} }")
        await ctx.close()
        await br.close()

    print("\n결과:", "전부 통과" if not fails else ("실패 %d건: %s" % (len(fails), fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

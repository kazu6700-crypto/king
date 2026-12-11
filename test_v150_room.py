"""v1.5.0 — 내 방 꾸미기(출근 일수 아이템) 검증.

- 홈 우상단 아바타 아래 '내 방' 버튼 → 방 화면 진입 (3탭 구조·아바타 선택은 그대로)
- 누적 출근 일수로만 해금 (0·1·3·5·7·10·14·20·25·30·40·50·60·75·90·100·150·200일)
- 잠긴 아이템은 D-N일 표시, 누르면 남은 일수 안내만 (적용 안 됨)
- 해금된 아이템은 눌러서 적용, 방 그림에 바로 반영, 기기에 저장(localStorage) → 새로고침 후에도 유지
- 계정 저장 경로(king_users.profile jsonb)로 DB에도 실린다 (다른 기기에서도 유지)
- 새로 열린 아이템 배지 → 방을 열면 사라진다
- 10개 언어 중 영어 전환 시 문구 유지, 360px 넘침 없음, 콘솔 에러 0
사용: python3 test_v150_room.py [--site DIR] [--out DIR]
"""
import argparse, asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ.get("LD_LIBRARY_PATH")) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

SITE = "/workspace/work/king-repo"
OUT = "/workspace/downloads/chulgeunwang-v150"
PORT = 8915

WKEY = "kakao:7000001"
WORKER = {"name": "김근무", "phone": "01022223333", "role": "worker", "kakaoId": "7000001",
          "workerType": "일반직", "gender": "F", "nationality": "KR", "nationalityName": "한국"}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def day(n):
    m, d = (12, n) if n <= 31 else (1, n - 31)
    return "2026-%02d-%02d" % (m, d)


def mk_logs(n):
    out = []
    for i in range(1, n + 1):
        for mode, tm, pay in (("출근", "08:00:00", 110000), ("퇴근", "17:00:00", 0)):
            out.append({"date": day(i), "time": tm, "wsName": "셰프스푸드", "wsId": "ws%02d" % i,
                        "mode": mode, "name": WORKER["name"], "phone": WORKER["phone"],
                        "userName": WORKER["name"], "userPhone": WORKER["phone"], "workerType": "일반직",
                        "dailyPay": pay, "pay": 0, "wsDate": day(i)})
    return out


def mk_att(days):
    rows = []
    for i in range(1, days + 1):
        rows.append({"id": "ws%02d_%s" % (i, WKEY), "ws_id": "ws%02d" % i, "ws_name": "셰프스푸드",
                     "worker_key": WKEY, "worker_name": WORKER["name"], "worker_phone": WORKER["phone"],
                     "job_type": "일반직", "work_date": day(i), "status": "checked_out",
                     "daily_pay": 110000, "check_in_time": "08:00:00", "check_out_time": "17:00:00",
                     "dist_text": None})
    return rows


class FakeDB:
    def __init__(self, days=12):
        self.posts = []
        self.att = mk_att(days)

    async def handle(self, route):
        req, url = route.request, route.request.url
        if req.method == "GET":
            if "king_workspaces" in url:
                body = json.dumps([{"id": "ws01", "owner_key": "kakao:5228290276", "name": "셰프스푸드",
                                    "work_date": day(1), "lat": 37.27, "lng": 127.44, "gps_radius": 150,
                                    "pay_rates": {"일반직": 110000}}], ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(self.att, ensure_ascii=False)
            elif "king_users" in url:
                body = json.dumps([{"user_key": WKEY, "name": WORKER["name"], "phone": WORKER["phone"],
                                    "role": "worker", "is_master": False, "profile": WORKER}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            return await route.fulfill(status=204, body="")
        self.posts.append({"url": url, "body": req.post_data or ""})
        return await route.fulfill(status=201, content_type="application/json", body="[]")


async def boot(br, db, days, lang="ko", theme="blue-light"):
    ctx = await br.new_context(viewport={"width": 360, "height": 820}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def serve(route):
        u = route.request.url
        rel = u.split("localhost/", 1)[1].split("?")[0] if "localhost/" in u else "index.html"
        fp = os.path.join(SITE, rel)
        if not os.path.isfile(fp):
            return await route.fulfill(status=404, body="")
        ext = os.path.splitext(fp)[1].lower()
        mime = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".png": "image/png",
                ".jpg": "image/jpeg", ".json": "application/json", ".css": "text/css"}.get(ext, "application/octet-stream")
        return await route.fulfill(status=200, content_type=mime, body=open(fp, "rb").read())
    await ctx.route("http://localhost/**", serve)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")
    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)

    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    logs = mk_logs(days)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang',%s);" % json.dumps(lang))
    # 새로고침 뒤에는 기기에 저장된 값을 덮어쓰지 않는다 (유지 여부를 그대로 검사하기 위해)
    init += "if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(WORKER, ensure_ascii=False))
    init += "if(!localStorage.getItem('king_logs'))localStorage.setItem('king_logs',%s);" % json.dumps(json.dumps(logs, ensure_ascii=False))
    init += "localStorage.setItem('king_settings',%s);" % json.dumps(json.dumps({"theme": theme}))
    await pg.add_init_script(init)
    await pg.goto("http://localhost/index.html", wait_until="domcontentloaded")
    await pg.wait_for_timeout(1500)
    await pg.evaluate("() => openRole('worker')")
    await pg.wait_for_timeout(500)
    await pg.evaluate("(logs) => { saveLogs(logs); }", logs)
    await pg.evaluate("() => { paintWorkerHome(); }")
    await pg.wait_for_timeout(300)
    return ctx, pg, errs


async def main():
    global SITE, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=SITE)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    SITE, OUT = a.site, a.out
    os.makedirs(OUT, exist_ok=True)

    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=SITE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists(CHROME):
                kw["executable_path"] = CHROME
            br = await p.chromium.launch(**kw)

            print("[A] 홈 — 아바타 아래 '내 방' 버튼 (3탭 구조 유지)")
            db = FakeDB(12)
            ctx, pg, errs = await boot(br, db, 12)
            s = await pg.evaluate("""() => ({
              tabs: [...document.querySelectorAll('#wTabBar .wt-tab')].map(b => b.innerText.trim()),
              pill: (document.getElementById('roomPill') || {}).innerText,
              pillInHead: !!(document.querySelector('#wtabHome .wt-head #roomPill')),
              avatarBtn: !!(document.querySelector('#wtabHome .wt-avatar')),
              dot: (() => { const d = document.querySelector('#roomPill .rp-dot'); return d ? getComputedStyle(d).display : null; })(),
              docW: document.documentElement.scrollWidth })""")
            print("   ", json.dumps(s, ensure_ascii=False))
            check("하단 탭 3개 = 홈·달력·통계", s["tabs"] == ["홈", "달력", "통계"], s["tabs"])
            check("아바타 버튼 그대로", s["avatarBtn"] is True)
            check("'내 방' 버튼이 홈 우상단(아바타 아래)에 있음", s["pillInHead"] is True and "내 방" in (s["pill"] or ""), s["pill"])
            check("새 아이템 배지 표시", s["dot"] != "none", s["dot"])
            check("360px 넘침 없음(홈)", s["docW"] <= 360, s["docW"])
            check("콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
            await pg.screenshot(path=f"{OUT}/01-home-360.png")

            print("[A2] 아바타 선택 팝업에서도 '내 방 꾸미기' 진입")
            await pg.evaluate("() => openAvatarPicker('w')")
            await pg.wait_for_timeout(400)
            av = await pg.evaluate("""() => ({
              open: document.getElementById('avatarPickerModal').classList.contains('open'),
              btn: (document.getElementById('roomFromAvatar') || {}).innerText,
              tiers: document.querySelectorAll('#avatarModalGrid .avatar-pick').length })""")
            check("아바타 팝업에 '내 방 꾸미기' 버튼", av["open"] is True and "내 방" in (av["btn"] or ""), av)
            check("아바타 등급 15개 그대로", av["tiers"] == 15, av["tiers"])
            await pg.screenshot(path=f"{OUT}/01b-avatar-360.png")
            await pg.evaluate("() => { closeAvatarPicker(); }")
            await pg.wait_for_timeout(250)

            print("[B] 방 화면 — 제목·출근 일수·다음 아이템")
            await pg.click("#roomPill")
            await pg.wait_for_timeout(1200)
            r = await pg.evaluate("""() => ({
              open: document.getElementById('roomModal').classList.contains('open'),
              title: (document.getElementById('roomTitle') || {}).textContent,
              days: (document.getElementById('roomDayChip') || {}).innerText,
              cats: [...document.querySelectorAll('#roomCats .room-cat')].map(b => b.innerText.replace(/\\n/g,' ')),
              prog: (document.getElementById('roomProg') || {}).innerText,
              scene: !!(document.querySelector('#roomScene svg') || document.querySelector('#roomScene canvas')),
              char: !!(document.querySelector('#roomScene .rs-char') || document.querySelector('#roomScene canvas')),
              name: (document.getElementById('roomName') || {}).innerText,
              docW: document.documentElement.scrollWidth })""")
            print("   ", json.dumps(r, ensure_ascii=False))
            check("방 화면 열림", r["open"] is True)
            check("제목 = 내 방", r["title"] == "내 방", r["title"])
            check("출근 12일 표시", "12" in (r["days"] or ""), r["days"])
            check("카테고리 5종(세트·바닥·벽지·조명·벽장식)",
                  r["cats"] == ["세트", "바닥", "벽지", "조명", "벽장식"], r["cats"])
            check("다음 아이템 안내(D-2일 · 포근한 러그)", "D-2" in (r["prog"] or "") and "러그" in (r["prog"] or ""), r["prog"])
            check("방 그림(SVG)·캐릭터 렌더", r["scene"] is True and r["char"] is True, (r["scene"], r["char"]))
            check("캐릭터 등급 표시", "Lv." in (r["name"] or ""), r["name"])
            check("360px 넘침 없음(방)", r["docW"] <= 360, r["docW"])
            first = await pg.evaluate("""() => ({
              props: (window.Room3D && window._room3d) ? window.Room3D.stats().props : document.querySelectorAll('#roomScene .ri').length,
              wear: (window.Room3D && window._room3d) ? window.Room3D.stats().wear : document.querySelectorAll('#roomWearSlot .ri').length,
              foot: [...document.querySelectorAll('#roomFoot .room-btn')].map(b => b.innerText.trim()) })""")
            check("처음 여는 방은 열린 아이템으로 채워짐(12일 → 소품 4 + 앞치마)",
                  first["props"] >= 4 and first["wear"] >= 1, first)
            check("아래에 '변경 취소 · 저장' 두 버튼", first["foot"] == ["변경 취소", "저장"], first["foot"])
            await pg.screenshot(path=f"{OUT}/02-room-360.png")

            print("[C] 해금 규칙 — 12일 기준 잠금/해금")
            g = await pg.evaluate("""() => {
              const items = [...document.querySelectorAll('#roomGrid .room-item')];
              return { n: items.length,
                       locked: items.filter(b => b.classList.contains('locked')).length,
                       states: items.map(b => b.querySelector('.ri-state').textContent) };
            }""")
            check("세트 탭 아이템 9개(가구 5 + 착용 4)", g["n"] == 9, g["n"])
            check("12일 → 앞치마·커피·화분·책상 해금(4), 나머지 잠김(5)",
                  g["locked"] == 5 and g["states"].count("사용 중") == 4, g["states"])

            await pg.evaluate("() => document.querySelector('[data-cat=\"wall\"]').click()")
            await pg.wait_for_timeout(250)
            pg_props = await pg.evaluate("""() => {
              const items = [...document.querySelectorAll('#roomGrid .room-item')];
              return { n: items.length, locked: items.filter(b => b.classList.contains('locked')).length,
                       states: items.map(b => b.querySelector('.ri-state').textContent),
                       txt: items.map(b => b.querySelector('.ri-name').textContent) };
            }""")
            check("벽지 4종", pg_props["n"] == 4, pg_props["n"])
            check("12일 → 기본 벽만 해금(나머지 D-N일)",
                  pg_props["locked"] == 3 and "D-13" in " ".join(pg_props["states"]), pg_props["states"])
            await pg.screenshot(path=f"{OUT}/03-props-360.png")

            print("[D] 잠긴 아이템 클릭 → 적용 안 됨 + 남은 일수 안내")
            await pg.evaluate("() => document.querySelector('[data-cat=\"set\"]').click()")
            await pg.wait_for_timeout(200)
            before = await pg.evaluate("() => JSON.stringify((getUser() || {}).room || {})")
            await pg.evaluate("() => document.querySelector('[data-item=\"prop_shelf\"]').click()")
            await pg.wait_for_timeout(400)
            after = await pg.evaluate("() => JSON.stringify((getUser() || {}).room || {})")
            toast = await pg.evaluate("() => (document.querySelector('.toast') || {}).innerText || ''")
            check("잠긴 아이템은 저장값 변화 없음", before == after, (before, after))
            check("남은 일수 안내 표시(75-12=63일)", "63" in (toast or ""), toast)

            print("[E] 해금 아이템 적용 → 방 그림·저장 반영")
            db.posts.clear()
            # 처음 방은 열린 아이템으로 채워져 있다 → 빈 상태에서 시작해 '추가'를 검사한다
            await pg.evaluate("""() => { const u = getUser();
              u.room = { wall: "wall_basic", floor: "floor_wood", head: "", body: "", chest: "", props: [] };
              localStorage.setItem('king_user', JSON.stringify(u)); roomOpen(); }""")
            await pg.wait_for_timeout(700)
            await pg.evaluate("() => document.querySelector('[data-cat=\"set\"]').click()")
            await pg.wait_for_timeout(200)
            await pg.evaluate("() => document.querySelector('[data-item=\"prop_desk\"]').click()")
            await pg.wait_for_timeout(400)
            preSave = await pg.evaluate("() => JSON.stringify((getUser() || {}).room || {})")
            check("고른 것만으로는 저장 안 됨(저장 버튼 대기)", "prop_desk" not in preSave, preSave)
            await pg.click("#roomSave")
            await pg.wait_for_timeout(500)
            e = await pg.evaluate("""() => ({
              room: (getUser() || {}).room,
              onTile: document.querySelector('[data-item=\"prop_desk\"]').classList.contains('on'),
              inScene: !!(document.querySelector('#roomScene canvas') || document.querySelector('#roomScene .ri svg')),
              docW: document.documentElement.scrollWidth })""")
            print("   ", json.dumps(e, ensure_ascii=False))
            check("책상 적용 → user.room.props 에 저장", "prop_desk" in (e["room"] or {}).get("props", []), e["room"])
            check("아이템 타일 '사용 중' 표시", e["onTile"] is True)
            check("방 그림에 소품 그려짐", e["inScene"] is True)
            check("계정 저장(DB profile) 전송", any("king_users" in x["url"] and "prop_desk" in x["body"] for x in db.posts),
                  [x["url"] for x in db.posts][:3])
            await pg.screenshot(path=f"{OUT}/04-applied-360.png")

            print("[F] 새로고침 후에도 유지 (기기 저장)")
            room_before = await pg.evaluate("() => JSON.stringify((getUser() || {}).room)")
            await pg.reload(wait_until="domcontentloaded")
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(400)
            await pg.evaluate("() => roomOpen()")
            await pg.wait_for_timeout(900)
            room_after = await pg.evaluate("() => JSON.stringify((getUser() || {}).room)")
            check("새로고침 후 선택 유지", room_before == room_after, (room_before, room_after))

            print("[G] 새 아이템 배지 → 방을 열면 사라짐")
            seen = await pg.evaluate("() => (getUser() || {}).roomSeenDays")
            dot = await pg.evaluate("() => { const d = document.querySelector('#roomPill .rp-dot'); return d ? getComputedStyle(d).display : null; }")
            check("방을 열면 확인 기록(roomSeenDays=12)", seen == 12, seen)
            check("배지 사라짐", dot == "none", dot)

            print("[H] 착용 아이템(안전모·앞치마) 자리 규칙")
            await pg.evaluate("""() => {
              const u = getUser();
              u.room = { wall: "wall_basic", floor: "floor_wood", head: "", body: "", chest: "", props: [] };
              localStorage.setItem("king_user", JSON.stringify(u));
              Room.items.forEach(i => { i.day = 0; });
              roomOpen();
            }""")
            await pg.wait_for_timeout(700)
            await pg.evaluate("() => document.querySelector('[data-cat=\"set\"]').click()")
            await pg.wait_for_timeout(200)
            await pg.evaluate("() => document.querySelector('[data-item=\"wear_helmet\"]').click()")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => document.querySelector('[data-item=\"wear_crown\"]').click()")
            await pg.wait_for_timeout(250)
            await pg.click("#roomSave")
            await pg.wait_for_timeout(400)
            h = await pg.evaluate("""() => ({ room: (getUser() || {}).room,
              wearCount: (window.Room3D && window._room3d) ? window.Room3D.stats().wear
                        : document.querySelectorAll('#roomWearSlot .ri').length })""")
            check("같은 자리(머리)는 하나만 — 왕관이 안전모를 대신함",
                  h["room"]["head"] == "wear_crown", h["room"])
            await pg.evaluate("() => document.querySelector('[data-item=\"wear_apron\"]').click()")
            await pg.wait_for_timeout(250)
            await pg.click("#roomSave")
            await pg.wait_for_timeout(400)
            h2 = await pg.evaluate("""() => ({ room: (getUser() || {}).room,
              wearCount: (window.Room3D && window._room3d) ? window.Room3D.stats().wear
                        : document.querySelectorAll('#roomWearSlot .ri').length })""")
            check("몸(앞치마)은 머리와 함께 착용", h2["room"]["body"] == "wear_apron" and h2["wearCount"] == 2, h2)
            await pg.screenshot(path=f"{OUT}/05-wear-360.png")

            print("[I] 닫기 · 다른 화면 영향 없음")
            await pg.evaluate("() => roomClose()")
            await pg.wait_for_timeout(300)
            closed = await pg.evaluate("""() => ({
              open: document.getElementById('roomModal').classList.contains('open'),
              worker: (document.getElementById('screenWorker') || {}).style.display,
              tabs: [...document.querySelectorAll('#wTabBar .wt-tab')].map(b => b.innerText.trim()) })""")
            check("방 화면 닫힘", closed["open"] is False)
            check("근무자 화면 그대로", closed["worker"] == "block" and closed["tabs"] == ["홈", "달력", "통계"], closed)
            await pg.click("#wTabBar .wt-tab[data-tab='cal']")
            await pg.wait_for_timeout(400)
            cal = await pg.evaluate("() => document.querySelectorAll('#wCalGrid .wt-cell').length")
            check("달력 탭 정상(칸 7의 배수)", cal % 7 == 0 and cal >= 28, cal)
            await ctx.close()

            print("[J] 영어 전환 · 다크 테마")
            db2 = FakeDB(30)
            ctx2, pg2, errs2 = await boot(br, db2, 30, lang="en", theme="green-dark")
            await pg2.evaluate("() => roomOpen()")
            await pg2.wait_for_timeout(900)
            en = await pg2.evaluate("""() => ({
              title: (document.getElementById('roomTitle') || {}).textContent,
              cats: [...document.querySelectorAll('#roomCats .room-cat')].map(b => b.innerText.replace(/\\n/g,' ')),
              prog: (document.getElementById('roomProg') || {}).innerText,
              names: [...document.querySelectorAll('#roomGrid .ri-name')].map(b => b.textContent),
              docW: document.documentElement.scrollWidth })""")
            print("   ", json.dumps(en, ensure_ascii=False))
            check("영어 문구(My room·Set·Floor·Wall·Light·Wall art)",
                  en["title"] == "My room" and en["cats"] == ["Set", "Floor", "Wall", "Light", "Wall art"], en["cats"])
            check("영어 아이템 이름", en["names"] and en["names"][0] == "Morning coffee", en["names"][:2])
            check("360px 넘침 없음(영어)", en["docW"] <= 360, en["docW"])
            check("콘솔·페이지 에러 0 (영어)", len(errs2) == 0, errs2[:3])
            await pg2.screenshot(path=f"{OUT}/06-en-dark-360.png")

            print("[K] 0일(첫 사용자) — 기본 아이템만, 화면이 비지 않음")
            db3 = FakeDB(0)
            ctx3, pg3, errs3 = await boot(br, db3, 0)
            await pg3.evaluate("() => roomOpen()")
            await pg3.wait_for_timeout(900)
            z = await pg3.evaluate("""() => ({
              days: (document.getElementById('roomDayChip') || {}).innerText,
              char: !!(document.querySelector('#roomScene .rs-char') || document.querySelector('#roomScene canvas')),
              wall: !!(document.querySelector('#roomScene .rs-layer') || document.querySelector('#roomScene canvas')),
              prog: (document.getElementById('roomProg') || {}).innerText })""")
            check("0일 표시", "0" in (z["days"] or ""), z["days"])
            check("0일에도 캐릭터·방 그림 보임", z["char"] is True and z["wall"] is True, z)
            check("다음 아이템 = 아침 커피 D-1", "커피" in (z["prog"] or "") and "D-1" in (z["prog"] or ""), z["prog"])
            await pg3.screenshot(path=f"{OUT}/07-day0-360.png")
            check("콘솔·페이지 에러 0 (0일)", len(errs3) == 0, errs3[:3])
            await ctx3.close()
            await ctx2.close()
            await br.close()
    finally:
        srv.terminate()

    print("\n결과:", "모두 통과" if not fails else ("실패 %d건: %s" % (len(fails), fails)))
    return 1 if fails else 0


sys.exit(asyncio.run(main()))

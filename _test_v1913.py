"""v1.9.13 검증 — '출근 테스트 2~3초 뒤 쉬는 중으로 바뀜' 수정.

  대표님 제보 (2026-12-14 01:51)
    "출근테스트하면 2~3초후에 쉬는중으로 바뀜"  (chulgeunon-v32.apk = v1.9.12)

  원인
    ① syncAll() 이 앱 진입 직후 백그라운드로 돌고, 서버 응답이 2~3초 늦게 오면 그 사이 찍은
       출근 기록을 applyAttendanceRows() → saveLogs(freshLogs) 가 서버 스냅샷으로 통째로 덮어썼다.
    ② 마스터 ⚡ 테스트 출근 재시험에서 commitAttendance 가 "dup" 을 돌려주면 로컬 기록에는
       '퇴근 > 출근'(01:49:41 출근 / 01:49:45 퇴근) 이 그대로 남아 workingNow() 가 false 였다.

  검사
    A. syncAll 이 2.5초 지연 응답 중일 때 ⚡ 테스트 출근 → 4초 뒤에도 근무 중
    B. 오늘 이미 출근+퇴근이 있는 현장에서 ⚡ 테스트 출근 → 4초 뒤에도 근무 중 (서버 행도 출근만)
    C. MASTER-TEST 가상 현장 → syncAll 뒤에도 근무 중, ⚡ 테스트 퇴근 뒤 쉬는 중 유지
    D. 일반 사용자 중복 출근 차단(dup)·대리 출석 차단(proxy) 회귀 없음
    E. 일반 사용자에게 마스터 경로가 열리지 않음

  사용:  python3 _test_v1913.py [base_url] [out_dir]
    예)  python3 _test_v1913.py local /workspace/downloads/chulgeunon-v1913/_local
"""
import asyncio, datetime, functools, http.server, json, os, socketserver, sys, threading
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

ARG = sys.argv[1] if len(sys.argv) > 1 else "local"
if ARG == "local":
    PORT = 8930
    class _Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    _httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(_Q, directory="/workspace"))
    _httpd.daemon_threads = True
    threading.Thread(target=_httpd.serve_forever, daemon=True).start()
    BASE = "http://127.0.0.1:%d/work/attendance/king-repo/" % PORT
else:
    BASE = ARG.rstrip("/") + "/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v1913"

RESULT = {"base": BASE, "checks": {}, "shots": [], "posts": []}
STORE = {"king_users": {}, "king_workspaces": {}, "king_attendance": {}}
DELAY = {"att": 0.0}          # syncAll 의 출퇴근 조회만 늦춘다

WORKER = {"name": "김근무", "phone": "01028467391", "role": "worker", "gender": "M",
          "workerType": "일반직", "nationality": "KR", "birthDate": "1990-01-15", "birth6": "900115"}
OTHER = {"name": "박다른", "phone": "01099998888", "role": "worker", "gender": "M",
         "workerType": "일반직", "nationality": "KR", "birthDate": "1992-03-02", "birth6": "920302"}
MASTER = {"name": "유용호", "phone": "01067001331", "role": "worker", "gender": "M",
          "workerType": "일반직", "nationality": "KR", "birthDate": "1983-09-18", "birth6": "830918"}


def chk(name, ok, detail=None):
    RESULT["checks"][name] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name + ((" · " + str(detail)) if detail is not None else ""), flush=True)


async def shot(pg, name, full=False):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    await pg.screenshot(path=path, full_page=full)
    RESULT["shots"].append(path)
    return path


async def shot_el(pg, sel, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    try:
        await pg.locator(sel).screenshot(path=path)
        RESULT["shots"].append(path)
    except Exception as e:
        print("shot_el fail", sel, e, flush=True)
    return path


def seed_js(user, workspaces=None, logs=None):
    parts = ["localStorage.setItem('king_user',JSON.stringify(%s));" % json.dumps(user, ensure_ascii=False),
             "localStorage.setItem('king_lang','ko');",
             "sessionStorage.setItem('king_intro_seen','1');"]
    if workspaces is not None:
        parts.append("localStorage.setItem('king_workspaces',JSON.stringify(%s));" % json.dumps(workspaces, ensure_ascii=False))
    if logs is not None:
        parts.append("localStorage.setItem('king_logs',JSON.stringify(%s));" % json.dumps(logs, ensure_ascii=False))
    return "()=>{" + "".join(parts) + "}"


STATE_JS = """() => {
    const q = s => document.querySelector(s);
    const txt = s => (q(s) || {}).textContent || '';
    const stage = q('#btStage');
    const vis = el => !!el && !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
    let logs = [];
    try { logs = JSON.parse(localStorage.getItem('king_logs') || '[]'); } catch (e) {}
    const mq = q('#masterQuick');
    return {
        ver: txt('.intro-ver').trim(),
        build: window.APP_BUILD,
        logs: logs.map(l => ({ date: l.date, mode: l.mode, time: l.time, wsId: l.wsId || '', wsName: l.wsName || '',
                               checkedInAt: l.checkedInAt || '', checkedOutAt: l.checkedOutAt || '',
                               phone: l.phone || '', userPhone: l.userPhone || '' })),
        working: (window.Battle && Battle.working) ? Battle.working() : null,
        mode: (window.Battle && Battle.state) ? Battle.state.mode : null,
        stageMode: stage ? stage.getAttribute('data-mode') : null,
        chip: txt('#btChip'),
        oneTap: txt('#oneTapState'),
        mqVisible: vis(mq),
        mqDisplay: mq ? getComputedStyle(mq).display : null,
        overflowX: document.documentElement.scrollWidth,
        toast: txt('#toastBox'),
        today: (typeof todayStr === 'function') ? todayStr() : ''
    };
}"""


async def state(pg):
    return await pg.evaluate(STATE_JS)


def table_of(url):
    p = urlparse(url).path
    for tb in ("king_attendance", "king_workspaces", "king_users"):
        if "/" + tb in p:
            return tb
    return None


def match_row(row, url):
    qs = parse_qs(urlparse(url).query)
    for k, v in qs.items():
        if k in ("select", "on_conflict", "order", "limit"):
            continue
        if not v:
            continue
        cond = v[0]
        if cond.startswith("eq."):
            if str(row.get(k)) != cond[3:]:
                return False
        elif cond.startswith("in.("):
            items = cond[4:].rstrip(")").split(",")
            if str(row.get(k)) not in items:
                return False
    return True


def is_sync_query(url):
    """syncAll 이 명단을 받아 오는 큰 조회만 늦춘다 (중복 확인용 한 행 조회는 즉시)."""
    q = urlparse(url).query
    return ("worker_key=eq." in q) or ("ws_id=in.(" in q)


async def hide_toast(pg):
    await pg.evaluate("() => { var tb = document.getElementById('toastBox'); if (tb) { tb.style.display = 'none'; tb.innerHTML = ''; } }")


def iso(dt):
    return dt.isoformat()


async def main():
    os.makedirs(OUT, exist_ok=True)
    now = datetime.datetime.now().astimezone()
    TODAY = now.strftime("%Y-%m-%d")
    old_in = now - datetime.timedelta(minutes=10)
    old_out = now - datetime.timedelta(minutes=9, seconds=56)
    old_in_s = old_in.strftime("%H:%M:%S")
    old_out_s = old_out.strftime("%H:%M:%S")
    RESULT["dates"] = {"today": TODAY, "now": iso(now), "old_in": iso(old_in), "old_out": iso(old_out)}

    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)

        async def supabase(route):
            req = route.request
            url = req.url
            tb = table_of(url)
            if req.method in ("POST", "PATCH"):
                body = req.post_data
                RESULT["posts"].append({"url": url, "body": body, "method": req.method})
                payload = []
                try:
                    data = json.loads(body)
                    items = data if isinstance(data, list) else [data]
                    for r in items:
                        if tb and isinstance(r, dict) and r.get("id"):
                            STORE[tb][r["id"]] = r
                            payload.append(r)
                except Exception:
                    pass
                return await route.fulfill(status=201, content_type="application/json",
                                           body=json.dumps(payload, ensure_ascii=False))
            if req.method == "DELETE":
                return await route.fulfill(status=204, body="")
            if tb:
                rows = [dict(r) for r in STORE[tb].values() if match_row(r, url)]   # 요청 시점 스냅샷
                body = json.dumps(rows, ensure_ascii=False)
                if DELAY["att"] and tb == "king_attendance" and is_sync_query(url):
                    await asyncio.sleep(DELAY["att"])      # 응답이 늦게 도착하는 상황
                return await route.fulfill(status=200, content_type="application/json", body=body)
            return await route.fulfill(status=200, content_type="application/json", body="[]")

        def ctx_new():
            return br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2,
                                  geolocation={"latitude": 37.2, "longitude": 127.1}, permissions=["geolocation"])

        async def boot(ctx, seed, tag, errs, tap_worker=True, wait=1800):
            pg_ = await ctx.new_page()
            pg_.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            pg_.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
            await pg_.goto(BASE + "index.html?t=1913-" + tag, wait_until="load")
            await pg_.wait_for_timeout(1500)
            if seed:
                await pg_.evaluate(seed)
                await pg_.reload(wait_until="load")
                await pg_.wait_for_timeout(wait)
            await pg_.wait_for_function("() => !!window.Battle && typeof pickEra === 'function'")
            if tap_worker:
                await pg_.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
                await pg_.wait_for_timeout(1200)
            return pg_

        today_logs = lambda st, **kw: [l for l in st["logs"] if all(l.get(k) == v for k, v in kw.items())]

        # ═══════════════════════════════════════════════════════════
        #  A. syncAll 지연 응답 중에 ⚡ 테스트 출근 (제보 그 자체)
        # ═══════════════════════════════════════════════════════════
        STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
        ctxA = await ctx_new()
        await ctxA.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsA = []
        campsA = [{"id": "ws-a1", "name": "A현장", "date": TODAY, "dailyPay": 120000,
                   "gps": {"lat": 37.2, "lng": 127.1}, "gpsRadius": 150}]
        pg = await boot(ctxA, seed_js(MASTER, campsA), "a", errsA)
        st = await state(pg)
        chk("버전 v1.9.13 / build 1.9.13-…", st["ver"] == "v1.9.13" and str(st["build"]).startswith("1.9.13"),
            (st["ver"], st["build"]))
        chk("[A] 마스터 원클릭 버튼 보임", st["mqVisible"] is True, (st["mqDisplay"], st["mqVisible"]))
        chk("[A] 처음엔 쉬는 중", st["working"] is False and st["stageMode"] == "idle", (st["working"], st["stageMode"]))

        # 2.5초 늦게 응답하는 동기화를 띄워 두고 그 사이에 테스트 출근을 누른다
        DELAY["att"] = 2.5
        await pg.evaluate("() => { window.__raceDone = false; syncAll('race-1913').then(() => { window.__raceDone = true; }); }")
        await pg.wait_for_timeout(300)
        await pg.click("#masterQuickIn")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("[A] 누른 직후 근무 중 · 달리기", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"]))
        await pg.wait_for_function("() => window.__raceDone === true", timeout=8000)
        await pg.wait_for_timeout(2200)      # 동기화가 끝난 뒤 2~3초 — 제보된 '쉬는 중으로 바뀌는' 시점
        st = await state(pg)
        chk("[A] 지연 동기화가 끝난 뒤에도 workingNow=true (쉬는 중으로 안 풀림)", st["working"] is True, st["working"])
        chk("[A] 지연 동기화가 끝난 뒤에도 배너 data-mode=work", st["stageMode"] == "work", (st["stageMode"], st["mode"]))
        chk("[A] 배지 '근무 중'", "근무 중" in st["chip"], st["chip"])
        chk("[A] 기기 기록에 출근이 남아 있음 (덮어쓰이지 않음)",
            len(today_logs(st, mode="출근", wsId="ws-a1", date=TODAY)) == 1, st["logs"][:3])
        await shot_el(pg, "#battleBanner", "a1_race_work")

        # 한 번 더: 임의 syncAll 을 두 번 겹쳐 돌려도 유지
        DELAY["att"] = 0
        await pg.evaluate("() => syncAll('after-a')")
        await pg.wait_for_timeout(2500)
        st = await state(pg)
        chk("[A] syncAll 반복 뒤에도 workingNow=true", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"]))
        chk("[A] 서버 행도 출근으로 저장됨",
            bool(STORE["king_attendance"].get("ws-a1_01067001331", {}).get("check_in_time")),
            list(STORE["king_attendance"].keys()))
        chk("[A] pageerror 0", len([e for e in errsA if e.startswith("pageerror")]) == 0,
            [e for e in errsA if e.startswith("pageerror")][:3])
        await ctxA.close()

        # ════════════════════════════════════════════════════════
        #  A-2. 같은 경합을 일반 근무자(QR·원터치 경로)에서도
        # ════════════════════════════════════════════════════════
        STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
        DELAY["att"] = 0
        ctxA2 = await ctx_new()
        await ctxA2.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsA2 = []
        campsA2 = [{"id": "ws-a2", "name": "A2현장", "date": TODAY, "dailyPay": 120000,
                    "gps": {"lat": 37.2, "lng": 127.1}, "gpsRadius": 150}]
        pg2 = await boot(ctxA2, seed_js(WORKER, campsA2), "a2", errsA2)
        DELAY["att"] = 2.5
        await pg2.evaluate("() => { window.__raceDone = false; syncAll('race-worker').then(() => { window.__raceDone = true; }); }")
        await pg2.wait_for_timeout(300)
        codeW = await pg2.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '출근', { dist: 8, jobType: '일반직' });
            if (c === 'ok') battleAfterSave(parsed, '출근');
            return c;
        }""", {"wsId": "ws-a2", "name": "A2현장", "date": TODAY, "dailyPay": 120000,
               "gps": {"lat": 37.2, "lng": 127.1, "radius": 150}})
        chk("[A-2] 일반 근무자 출근 ok", codeW == "ok", codeW)
        await pg2.wait_for_function("() => window.__raceDone === true", timeout=8000)
        await pg2.wait_for_timeout(2200)
        st = await state(pg2)
        chk("[A-2] 지연 동기화 뒤에도 일반 근무자 workingNow=true", st["working"] is True, st["working"])
        chk("[A-2] 지연 동기화 뒤에도 배너 data-mode=work", st["stageMode"] == "work", (st["stageMode"], st["mode"]))
        chk("[A-2] 기기 기록에 출근이 남아 있음",
            len(today_logs(st, mode="출근", wsId="ws-a2", date=TODAY)) == 1, st["logs"][:2])
        DELAY["att"] = 0
        chk("[A-2] pageerror 0", len([e for e in errsA2 if e.startswith("pageerror")]) == 0,
            [e for e in errsA2 if e.startswith("pageerror")][:3])
        await ctxA2.close()

        # ═══════════════════════════════════════════════════════════
        #  B. 오늘 이미 출근+퇴근이 있는 현장에서 ⚡ 테스트 출근
        # ═══════════════════════════════════════════════════════════
        DELAY["att"] = 0
        STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
        STORE["king_attendance"]["ws-b1_01067001331"] = {
            "id": "ws-b1_01067001331", "ws_id": "ws-b1", "ws_name": "B현장",
            "worker_key": "01067001331", "worker_name": "유용호", "worker_phone": "01067001331",
            "job_type": "일반직", "work_date": TODAY, "status": "checked_out", "daily_pay": 120000,
            "checked_in_at": iso(old_in), "checked_out_at": iso(old_out),
            "check_in_time": old_in_s, "check_out_time": old_out_s, "dist_text": None
        }
        ctxB = await ctx_new()
        await ctxB.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsB = []
        campsB = [{"id": "ws-b1", "name": "B현장", "date": TODAY, "dailyPay": 120000,
                   "gps": {"lat": 37.2, "lng": 127.1}, "gpsRadius": 150}]
        pgB = await boot(ctxB, seed_js(MASTER, campsB), "b", errsB)
        st = await state(pgB)
        chk("[B] 서버의 오늘 출근+퇴근을 받아 처음엔 쉬는 중",
            st["working"] is False and len(today_logs(st, date=TODAY, wsId="ws-b1")) >= 1,
            (st["working"], st["logs"][:3]))

        await pgB.click("#masterQuickIn")
        await pgB.wait_for_timeout(1200)
        st = await state(pgB)
        chk("[B] ⚡ 테스트 출근 직후 근무 중", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"], st["oneTap"]))
        await pgB.wait_for_timeout(3200)     # 3~4초 — 예전엔 여기서 '쉬는 중'으로 떨어졌다
        st = await state(pgB)
        chk("[B] 4초 뒤에도 workingNow=true (쉬는 중으로 안 풀림)", st["working"] is True, st["working"])
        chk("[B] 4초 뒤에도 배너 data-mode=work", st["stageMode"] == "work", (st["stageMode"], st["mode"]))
        chk("[B] 출근 기록이 중복되지 않음 (한 현장·하루 1건)",
            len(today_logs(st, mode="출근", wsId="ws-b1", date=TODAY)) == 1,
            today_logs(st, mode="출근", wsId="ws-b1", date=TODAY))
        await shot_el(pgB, "#battleBanner", "b1_recheck_work")

        rowB = STORE["king_attendance"].get("ws-b1_01067001331", {})
        chk("[B] 서버 행: 새 출근 시각으로 갱신", bool(rowB.get("checked_in_at")) and rowB.get("checked_in_at") != iso(old_in),
            rowB.get("checked_in_at"))
        chk("[B] 서버 행: 옛 퇴근은 무효(checked_out_at=null)", rowB.get("checked_out_at") in (None, ""),
            rowB.get("checked_out_at"))
        await pgB.evaluate("() => syncAll('after-b')")
        await pgB.wait_for_timeout(2200)
        st = await state(pgB)
        chk("[B] 다시 동기화해도 근무 중 유지", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"]))
        # 이 현장에서 테스트 퇴근 → 쉬는 중
        await pgB.click("#masterQuickOut")
        await pgB.wait_for_timeout(900)
        st = await state(pgB)
        chk("[B] ⚡ 테스트 퇴근 → 축하 연출(done)", st["stageMode"] == "done", st["stageMode"])
        await pgB.wait_for_timeout(3400)
        st = await state(pgB)
        chk("[B] 축하 뒤 쉬는 중으로 정상 복귀", st["working"] is False and st["stageMode"] == "idle",
            (st["working"], st["stageMode"], st["chip"]))
        chk("[B] pageerror 0", len([e for e in errsB if e.startswith("pageerror")]) == 0,
            [e for e in errsB if e.startswith("pageerror")][:3])
        await ctxB.close()

        # ═══════════════════════════════════════════════════════════
        #  C. MASTER-TEST 가상 현장 — syncAll 이 돌아도 유지
        # ═══════════════════════════════════════════════════════════
        STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
        ctxC = await ctx_new()
        await ctxC.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsC = []
        pgC = await boot(ctxC, seed_js(MASTER, []), "c", errsC)
        await pgC.click("#masterQuickIn")
        await pgC.wait_for_timeout(1400)
        st = await state(pgC)
        mt = today_logs(st, mode="출근", wsId="MASTER-TEST-" + TODAY.replace("-", ""))
        chk("[C] 오늘 현장 없음 → MASTER-TEST 현장으로 출근", len(mt) == 1, st["logs"][:2])
        chk("[C] 테스트 출근 직후 근무 중", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"]))
        await pgC.evaluate("() => syncAll('after-c1')")
        await pgC.wait_for_timeout(2600)
        st = await state(pgC)
        chk("[C] syncAll 뒤에도 근무 중 (테스트 현장 기록 보존)", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"], st["logs"][:2]))
        chk("[C] 테스트 현장 기록은 공용 DB에 올라가지 않음",
            not any(p.get("body") and "MASTER-TEST-" in str(p.get("body")) for p in RESULT["posts"]),
            [p["url"] for p in RESULT["posts"]][:4])
        await shot_el(pgC, "#battleBanner", "c1_testcamp_work")
        await pgC.click("#masterQuickOut")
        await pgC.wait_for_timeout(900)
        st = await state(pgC)
        chk("[C] 테스트 퇴근 → 축하 연출", st["stageMode"] == "done", st["stageMode"])
        await pgC.wait_for_timeout(3400)
        st = await state(pgC)
        chk("[C] 축하 뒤 쉬는 중", st["working"] is False and st["stageMode"] == "idle",
            (st["working"], st["stageMode"]))
        await pgC.evaluate("() => syncAll('after-c2')")
        await pgC.wait_for_timeout(2600)
        st = await state(pgC)
        chk("[C] 퇴근 뒤 syncAll 에도 쉬는 중 유지", st["working"] is False and st["stageMode"] == "idle",
            (st["working"], st["stageMode"]))
        chk("[C] pageerror 0", len([e for e in errsC if e.startswith("pageerror")]) == 0,
            [e for e in errsC if e.startswith("pageerror")][:3])
        await ctxC.close()

        # ═══════════════════════════════════════════════════════════
        #  D. 일반 사용자 — 중복 출근 차단 · 대리 출석 차단 (회귀 없음)
        # ═══════════════════════════════════════════════════════════
        STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
        ctxD = await ctx_new()
        await ctxD.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsD = []
        campsD = [{"id": "ws-d1", "name": "D현장", "date": TODAY, "dailyPay": 120000,
                   "gps": {"lat": 37.2, "lng": 127.1}, "gpsRadius": 150},
                  {"id": "ws-d2", "name": "D현장2", "date": TODAY, "dailyPay": 120000,
                   "gps": {"lat": 37.2, "lng": 127.1}, "gpsRadius": 150}]
        pgD = await boot(ctxD, seed_js(WORKER, campsD), "d", errsD)
        st = await state(pgD)
        chk("[D] 일반 근무자에게 마스터 버튼 숨김", st["mqVisible"] is False and st["mqDisplay"] in ("none", None),
            (st["mqDisplay"], st["mqVisible"]))

        parsedD1 = {"wsId": "ws-d1", "name": "D현장", "date": TODAY, "dailyPay": 120000,
                    "gps": {"lat": 37.2, "lng": 127.1, "radius": 150}}
        code1 = await pgD.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '출근', { dist: 5, jobType: '일반직' });
            if (c === 'ok') battleAfterSave(parsed, '출근');
            return c;
        }""", parsedD1)
        await pgD.wait_for_timeout(900)
        chk("[D] 일반 사용자 출근 ok", code1 == "ok", code1)
        code2 = await pgD.evaluate("""async (parsed) => await commitAttendance(parsed, '출근', { dist: 5, jobType: '일반직' })""", parsedD1)
        await pgD.wait_for_timeout(500)
        st = await state(pgD)
        chk("[D] 같은 날 같은 현장 두 번째 출근 → dup 차단", code2 == "dup", code2)
        chk("[D] 중복 안내 문구가 토스트에", "이미" in st["toast"] or "출근" in st["toast"], st["toast"])
        chk("[D] 차단 뒤에도 기록은 1건", len(today_logs(st, mode="출근", wsId="ws-d1", date=TODAY)) == 1, st["logs"][:3])

        # 같은 폰에서 다른 계정으로 출근 → proxy 차단
        await pgD.evaluate("() => { localStorage.removeItem('king_user'); }")
        await pgD.evaluate(seed_js(OTHER, campsD))
        await pgD.reload(wait_until="load")
        await pgD.wait_for_timeout(2200)
        await pgD.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pgD.wait_for_timeout(1000)
        code3 = await pgD.evaluate("""async (parsed) => await commitAttendance(parsed, '출근', { dist: 5, jobType: '일반직' })""",
                                   {"wsId": "ws-d2", "name": "D현장2", "date": TODAY, "dailyPay": 120000,
                                    "gps": {"lat": 37.2, "lng": 127.1, "radius": 150}})
        await pgD.wait_for_timeout(600)
        st = await state(pgD)
        chk("[D] 같은 폰 다른 계정 출근 → proxy 차단", code3 == "proxy", code3)
        chk("[D] 차단 문구 그대로",
            "이 기기에서는 오늘 다른 계정으로 이미 출근해 대리 출석이 차단됩니다." in st["toast"], st["toast"])
        denied = await pgD.evaluate("async () => await masterQuickCheck('출근')")
        await pgD.wait_for_timeout(400)
        st = await state(pgD)
        chk("[D] masterQuickCheck 직접 호출 → denied", denied == "denied", denied)
        chk("[D] 가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        chk("[D] pageerror 0", len([e for e in errsD if e.startswith("pageerror")]) == 0,
            [e for e in errsD if e.startswith("pageerror")][:3])
        await shot(pgD, "d1_normal_worker_full")
        await ctxD.close()

        await br.close()

    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    RESULT["summary"] = {"total": len(RESULT["checks"]), "failed": fails}
    with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    print("\n=== SUMMARY:", len(RESULT["checks"]), "checks /", len(fails), "failed ===", flush=True)
    for k in fails:
        print("  FAILED:", k, RESULT["checks"][k]["detail"], flush=True)


asyncio.run(main())

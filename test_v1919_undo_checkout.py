"""v1.9.19 검증 — 퇴근 5분 내 [출근] QR: 퇴근 취소 · 출근 복구

  대표님 지시 (2026-12-14)
    "5분안에 QR을 출근으로찍으면 복구되게 만들어줘"

  기대
    · 퇴근을 찍은 지 5분 안에 [출근]으로 QR을 다시 찍으면, 그 퇴근만 취소되고
      최초 출근 기록(시각·일당·직종)은 그대로 살아 '출근 중'으로 복구된다.
    · 5분이 지나면 지금처럼 "이 현장은 오늘 출근·퇴근을 모두 마쳤어요"로 막힌다.
    · 홈 화면은 5분 안일 때 [출근] 버튼을 다시 열고 남은 시간을 1초씩 보여 준다.

  검사
    A. 퇴근 1분 전(창 안) — 홈 안내·[출근] 활성 → QR [출근] → 퇴근 기록 삭제·출근 복구
       · 로컬: 출근 1건만, 최초 출근 시각 보존 · DB: status=checked_in, 퇴근 시각 null, 일당·직종 유지
       · 배너 '근무 중' · syncAll 뒤에도 복구 유지
    B. 퇴근 6분 전(창 밖) — 안내 없음·[출근] 잠김 → QR [출근] → 기존처럼 차단(기록·DB 변화 없음)
    B2. 퇴근 4분 58초 전 — 4초 뒤 안내가 사라지고 [출근]이 다시 잠긴다 (1초 갱신·만료)
    C. 앱으로 출근→퇴근→5분 안 [출근] (시드 없이 실제 흐름) — 복구되고 최초 출근 시각 유지
    D. 퇴근 로그에 checkedOutAt 이 없고 date+time 만 있어도 4분 전이면 복구된다
    E. 라이브 Pages 에서도 A 와 같은 복구가 된다 (version v1.9.19)

  사용:  python3 test_v1919_undo_checkout.py [local|live|both] [out_dir]
"""
import asyncio
import datetime
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
from urllib.parse import urlparse, parse_qs

from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

MODE = sys.argv[1] if len(sys.argv) > 1 else "local"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v1919"
LIVE = "https://kazu6700-crypto.github.io/king/"
PORT = 8961

if MODE in ("local", "both"):
    class _Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    _httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(_Q, directory="/workspace"))
    _httpd.daemon_threads = True
    threading.Thread(target=_httpd.serve_forever, daemon=True).start()
    LOCAL = "http://127.0.0.1:%d/work/attendance/king-repo/www/index.html" % PORT
else:
    LOCAL = LIVE

RESULT = {"checks": {}, "shots": [], "posts": []}
STORE = {"king_users": {}, "king_workspaces": {}, "king_attendance": {}}

WORKER = {"name": "김근무", "phone": "01028467391", "role": "worker", "gender": "M",
          "workerType": "일반직", "nationality": "KR", "birthDate": "1990-01-15", "birth6": "900115"}
LAT, LNG = 37.2, 127.1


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
    let logs = [];
    try { logs = JSON.parse(localStorage.getItem('king_logs') || '[]'); } catch (e) {}
    const stage = q('#btStage');
    const inB = q('#oneTapInBtn'), outB = q('#oneTapOutBtn');
    const st = q('#oneTapState');
    return {
        ver: txt('.intro-ver').trim(),
        build: window.APP_BUILD,
        logs: logs.map(l => ({ date: l.date, mode: l.mode, time: l.time, wsId: l.wsId || '', wsName: l.wsName || '',
                               checkedInAt: l.checkedInAt || '', checkedOutAt: l.checkedOutAt || '',
                               dailyPay: l.dailyPay || 0, workerType: l.workerType || '' })),
        working: (window.Battle && Battle.working) ? Battle.working() : null,
        stageMode: stage ? stage.getAttribute('data-mode') : null,
        chip: txt('#btChip'),
        oneTap: (st ? st.textContent : '').trim(),
        oneTapCls: st ? st.className : '',
        inDisabled: inB ? !!inB.disabled : null,
        outDisabled: outB ? !!outB.disabled : null,
        toast: txt('#toastBox').trim(),
        cdTitle: txt('#cdBg .cd-title').trim(),
        cdMsg: txt('#cdBg .cd-pill').trim(),
        overflowX: document.documentElement.scrollWidth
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


def att_row(phone="01028467391", ws_id=None):
    for r in STORE["king_attendance"].values():
        if r.get("worker_phone") != phone:
            continue
        if ws_id and r.get("ws_id") != ws_id:
            continue
        return r
    return {}


def hms(dt):
    return dt.strftime("%H:%M:%S")


def iso(dt):
    return dt.isoformat()


async def hide_toast(pg):
    await pg.evaluate("() => { var tb = document.getElementById('toastBox'); if (tb) { tb.style.display = 'none'; tb.innerHTML = ''; } }")


def make_log(now, ws_id, name, date, mode, at, with_iso=True):
    lg = {"date": date, "time": hms(at), "wsName": name, "wsId": ws_id, "mode": mode,
          "name": WORKER["name"], "phone": WORKER["phone"], "userPhone": WORKER["phone"],
          "userName": WORKER["name"], "workerType": "일반직", "dailyPay": 110000,
          "birthDate": WORKER["birthDate"], "birth6": WORKER["birth6"], "nationality": "KR",
          "checkedInAt": iso(at) if (with_iso and mode == "출근") else "",
          "checkedOutAt": iso(at) if (with_iso and mode == "퇴근") else ""}
    return lg


async def main():
    os.makedirs(OUT, exist_ok=True)
    now = datetime.datetime.now().astimezone()
    TODAY = now.strftime("%Y-%m-%d")
    RESULT["dates"] = {"today": TODAY, "now": iso(now)}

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
                RESULT["posts"].append({"url": url, "method": req.method, "body": body})
                payload = []
                try:
                    data = json.loads(body)
                    items = data if isinstance(data, list) else [data]
                    for r in items:
                        if tb and isinstance(r, dict) and r.get("id"):
                            STORE[tb][r["id"]] = dict(r)
                            payload.append(r)
                except Exception:
                    pass
                return await route.fulfill(status=201, content_type="application/json",
                                           body=json.dumps(payload, ensure_ascii=False))
            if req.method == "DELETE":
                return await route.fulfill(status=204, body="")
            if tb:
                rows = [dict(r) for r in STORE[tb].values() if match_row(r, url)]
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(rows, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")

        def ctx_new():
            return br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2,
                                  geolocation={"latitude": LAT, "longitude": LNG}, permissions=["geolocation"])

        async def boot(ctx, base, seed, tag, errs, wait=2200):
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
            await pg.goto(base + ("?t=1919-" + tag if "?" not in base else "&t=1919-" + tag), wait_until="load")
            await pg.wait_for_timeout(1600)
            if seed:
                await pg.evaluate(seed)
                await pg.reload(wait_until="load")
                await pg.wait_for_timeout(wait)
            await pg.wait_for_function("() => typeof openRole === 'function'")
            await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
            await pg.wait_for_timeout(1200)
            # 카메라·얼굴 게이트는 이 하네스에서 대신한다 (실기기에서만 진짜 카메라)
            mock = open("/workspace/work/attendance/king-repo/_mockcam.js", encoding="utf-8").read()
            await pg.add_script_tag(content=mock)
            await pg.evaluate("() => { window.__FACE_SRC=''; window.__QR_SRC=''; window.faceGateBeforeRecord = async () => ({ ok: true }); }")
            return pg

        async def qr_in(pg, ws_id, name, date):
            """[출근] 버튼과 같은 길: scanMode='출근' 으로 카메라를 열고 현장 QR을 찍은 것과 같이 처리"""
            await pg.evaluate("() => { try { openQrCheck('출근'); } catch (e) {} }")
            await pg.wait_for_timeout(250)
            raw = "KING|%s|%s|%s|%s,%s,150|110000,120000,130000|" % (
                ws_id, date, name.replace(" ", "%20"), LAT, LNG)
            code = await pg.evaluate("(raw) => handleQrScanned(raw)", raw)
            await pg.wait_for_timeout(1600)
            return code

        # ════════════════════════════════════════════════════════════
        #  A. 퇴근 1분 전 (창 안) — 홈 안내 → [출근] QR → 복구
        # ════════════════════════════════════════════════════════════
        for label, base in ([("local", LOCAL)] + ([("live", LIVE)] if MODE == "both" else [])):
            if label == "live" and MODE == "both":
                pass
            STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
            nowA = datetime.datetime.now().astimezone()
            TODAY_A = nowA.strftime("%Y-%m-%d")
            inA = nowA - datetime.timedelta(minutes=31)
            outA = nowA - datetime.timedelta(minutes=1, seconds=5)
            wsA = [{"id": "ws-a1", "name": "A현장", "date": TODAY_A, "dailyPay": 110000,
                    "gps": {"lat": LAT, "lng": LNG}, "gpsRadius": 150}]
            logsA = [make_log(nowA, "ws-a1", "A현장", TODAY_A, "출근", inA),
                     make_log(nowA, "ws-a1", "A현장", TODAY_A, "퇴근", outA)]
            STORE["king_attendance"]["ws-a1_01028467391"] = {
                "id": "ws-a1_01028467391", "ws_id": "ws-a1", "ws_name": "A현장",
                "worker_key": "01028467391", "worker_name": "김근무", "worker_phone": "01028467391",
                "job_type": "일반직", "work_date": TODAY_A, "status": "checked_out", "daily_pay": 110000,
                "checked_in_at": iso(inA), "checked_out_at": iso(outA),
                "check_in_time": hms(inA), "check_out_time": hms(outA), "dist_text": " · 📍현장 내 (6m)"}

            ctxA = await ctx_new()
            await ctxA.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
            errsA = []
            pg = await boot(ctxA, base, seed_js(WORKER, wsA, logsA), "a-" + label, errsA)
            st = await state(pg)
            tag = "[" + label + "-A] "
            chk(tag + "버전 v1.9.19", st["ver"] == "v1.9.19" and str(st["build"]).startswith("1.9.19"),
                (st["ver"], st["build"]))
            chk(tag + "처음엔 쉬는 중 (퇴근 완료)", st["working"] is False, (st["working"], st["stageMode"]))
            chk(tag + "홈 안내에 5분 복구 안내 + 남은 시간", ("5분" in st["oneTap"] and "남은" in st["oneTap"] and ":" in st["oneTap"]),
                st["oneTap"])
            chk(tag + "[출근] 버튼 다시 활성", st["inDisabled"] is False, st["inDisabled"])
            chk(tag + "[퇴근] 버튼은 잠김", st["outDisabled"] is True, st["outDisabled"])
            chk(tag + "안내 줄이 undo 색으로 표시", "undo" in (st["oneTapCls"] or ""), st["oneTapCls"])
            await shot(pg, label + "_a1_home_undo_hint")
            await shot_el(pg, "#oneTapCard", label + "_a1_home_undo_card")

            await hide_toast(pg)
            code = await qr_in(pg, "ws-a1", "A현장", TODAY_A)
            st = await state(pg)
            chk(tag + "QR [출근] → ok", code == "ok", code)
            chk(tag + "토스트: 퇴근 취소·출근 복구 문구", "퇴근을 취소하고 출근 중으로 복구" in st["toast"], st["toast"])
            chk(tag + "완료 알림이 '출근 복구'로 뜸 ('출근 완료' 아님)", st["cdTitle"] == "출근 복구" and "퇴근을 취소" in st["cdMsg"],
                (st["cdTitle"], st["cdMsg"]))
            chk(tag + "배너 근무 중 (달리기)", st["working"] is True and st["stageMode"] == "work",
                (st["working"], st["stageMode"]))
            chk(tag + "홈 안내가 '출근 중'으로 바뀜", "근무 중" in st["oneTap"] and "5분" not in st["oneTap"], st["oneTap"])
            logs_a = [l for l in st["logs"] if l["wsId"] == "ws-a1"]
            chk(tag + "로컬: 출근 1건만, 퇴근 기록 삭제", len([l for l in logs_a if l["mode"] == "출근"]) == 1 and
                len([l for l in logs_a if l["mode"] == "퇴근"]) == 0, logs_a)
            in_log = [l for l in logs_a if l["mode"] == "출근"][0] if any(l["mode"] == "출근" for l in logs_a) else {}
            chk(tag + "로컬: 최초 출근 시각 그대로", in_log.get("time") == hms(inA) and in_log.get("checkedInAt") == iso(inA),
                (in_log.get("time"), hms(inA)))
            chk(tag + "로컬: 일당·직종 유지", int(in_log.get("dailyPay") or 0) == 110000 and in_log.get("workerType") == "일반직",
                (in_log.get("dailyPay"), in_log.get("workerType")))
            row = att_row("01028467391", "ws-a1")
            chk(tag + "DB: status=checked_in", row.get("status") == "checked_in", row.get("status"))
            chk(tag + "DB: 퇴근 시각 비움", row.get("checked_out_at") in (None, "") and row.get("check_out_time") in (None, ""),
                (row.get("checked_out_at"), row.get("check_out_time")))
            chk(tag + "DB: 최초 출근 시각·일당·직종 유지",
                row.get("checked_in_at") == iso(inA) and row.get("check_in_time") == hms(inA) and
                int(row.get("daily_pay") or 0) == 110000 and row.get("job_type") == "일반직",
                (row.get("checked_in_at"), row.get("check_in_time"), row.get("daily_pay"), row.get("job_type")))
            await shot(pg, label + "_a2_restored_home")
            await pg.wait_for_timeout(2800)      # 보라 체크 알림이 사라진 뒤 달리는 배너
            st = await state(pg)
            await shot(pg, label + "_a3_after_overlay")
            await shot_el(pg, "#battleBanner", label + "_a3_restored_banner")
            chk(tag + "알림 뒤 홈이 '근무 중'으로 유지", st["working"] is True and "근무 중" in st["oneTap"],
                (st["working"], st["oneTap"]))
            # 서버 스냅샷이 돌아와도 복구 유지
            await pg.evaluate("() => syncAll('after-undo')")
            await pg.wait_for_timeout(2600)
            st = await state(pg)
            chk(tag + "syncAll 뒤에도 근무 중 유지", st["working"] is True and st["stageMode"] == "work",
                (st["working"], st["stageMode"], st["logs"]))
            chk(tag + "pageerror 0", len([e for e in errsA if e.startswith("pageerror")]) == 0,
                [e for e in errsA if e.startswith("pageerror")][:3])
            await ctxA.close()

        if MODE == "local":
            # ════════════════════════════════════════════════════════
            #  B. 퇴근 6분 전 (창 밖) — 기존처럼 차단
            # ════════════════════════════════════════════════════════
            STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
            nowB = datetime.datetime.now().astimezone()
            TODAY_B = nowB.strftime("%Y-%m-%d")
            inB_t = nowB - datetime.timedelta(minutes=70)
            outB_t = nowB - datetime.timedelta(minutes=6, seconds=10)
            wsB = [{"id": "ws-b1", "name": "B현장", "date": TODAY_B, "dailyPay": 120000,
                    "gps": {"lat": LAT, "lng": LNG}, "gpsRadius": 150}]
            logsB = [make_log(nowB, "ws-b1", "B현장", TODAY_B, "출근", inB_t),
                     make_log(nowB, "ws-b1", "B현장", TODAY_B, "퇴근", outB_t)]
            STORE["king_attendance"]["ws-b1_01028467391"] = {
                "id": "ws-b1_01028467391", "ws_id": "ws-b1", "ws_name": "B현장",
                "worker_key": "01028467391", "worker_name": "김근무", "worker_phone": "01028467391",
                "job_type": "일반직", "work_date": TODAY_B, "status": "checked_out", "daily_pay": 120000,
                "checked_in_at": iso(inB_t), "checked_out_at": iso(outB_t),
                "check_in_time": hms(inB_t), "check_out_time": hms(outB_t), "dist_text": None}
            ctxB = await ctx_new()
            await ctxB.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
            errsB = []
            pgB = await boot(ctxB, LOCAL, seed_js(WORKER, wsB, logsB), "b", errsB)
            st = await state(pgB)
            chk("[B] 퇴근 6분 전 — 5분 안내 없음", "5분" not in st["oneTap"], st["oneTap"])
            chk("[B] [출근] 버튼 잠김", st["inDisabled"] is True, st["inDisabled"])
            chk("[B] 홈 안내는 출퇴근 시각", "~" in st["oneTap"] or "–" in st["oneTap"], st["oneTap"])
            await shot(pgB, "b1_home_expired")
            await hide_toast(pgB)
            code = await qr_in(pgB, "ws-b1", "B현장", TODAY_B)
            st = await state(pgB)
            chk("[B] QR [출근] → 차단(dup)", code == "dup", code)
            chk("[B] 기존 차단 문구 그대로", "모두 마쳤어요" in st["toast"], st["toast"])
            chk("[B] 기록 그대로 (출근1·퇴근1)", len(st["logs"]) == 2, st["logs"])
            rowB = att_row("01028467391", "ws-b1")
            chk("[B] DB 그대로 checked_out", rowB.get("status") == "checked_out" and
                rowB.get("check_out_time") == hms(outB_t), (rowB.get("status"), rowB.get("check_out_time")))
            await shot(pgB, "b2_blocked")
            chk("[B] pageerror 0", len([e for e in errsB if e.startswith("pageerror")]) == 0,
                [e for e in errsB if e.startswith("pageerror")][:3])
            await ctxB.close()

            # ════════════════════════════════════════════════════════
            #  B2. 퇴근 4분 55초 전 — 5초 뒤 자동 만료
            # ════════════════════════════════════════════════════════
            STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
            nowB2 = datetime.datetime.now().astimezone()
            TODAY_B2 = nowB2.strftime("%Y-%m-%d")
            inB2 = nowB2 - datetime.timedelta(minutes=50)
            outB2 = nowB2 - datetime.timedelta(minutes=1)
            wsB2 = [{"id": "ws-b2", "name": "B2현장", "date": TODAY_B2, "dailyPay": 120000,
                     "gps": {"lat": LAT, "lng": LNG}, "gpsRadius": 150}]
            logsB2 = [make_log(nowB2, "ws-b2", "B2현장", TODAY_B2, "출근", inB2),
                      make_log(nowB2, "ws-b2", "B2현장", TODAY_B2, "퇴근", outB2)]
            STORE["king_attendance"]["ws-b2_01028467391"] = {
                "id": "ws-b2_01028467391", "ws_id": "ws-b2", "ws_name": "B2현장",
                "worker_key": "01028467391", "worker_name": "김근무", "worker_phone": "01028467391",
                "job_type": "일반직", "work_date": TODAY_B2, "status": "checked_out", "daily_pay": 120000,
                "checked_in_at": iso(inB2), "checked_out_at": iso(outB2),
                "check_in_time": hms(inB2), "check_out_time": hms(outB2), "dist_text": None}
            ctxB2 = await ctx_new()
            await ctxB2.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
            errsB2 = []
            pgB2 = await boot(ctxB2, LOCAL, seed_js(WORKER, wsB2, logsB2), "b2", errsB2)
            # 카메라·화면 준비 시간에 창이 닫히지 않게, 준비가 끝난 뒤 '4분 58초 전'으로 다시 맞춘다
            await pgB2.evaluate("""() => {
                const logs = JSON.parse(localStorage.getItem('king_logs') || '[]');
                const t = new Date(Date.now() - (4 * 60 + 55) * 1000);
                logs.forEach(l => { if (l.mode === '퇴근') { l.checkedOutAt = t.toISOString(); l.time = t.toTimeString().slice(0, 8); } });
                localStorage.setItem('king_logs', JSON.stringify(logs));
                paintWorkerHome();
            }""")
            await pgB2.wait_for_timeout(400)
            st = await state(pgB2)
            chk("[B2] 4:55 전 — 5분 안내 보임", "5분 안에" in st["oneTap"], st["oneTap"])
            chk("[B2] [출근] 활성", st["inDisabled"] is False, st["inDisabled"])
            await shot(pgB2, "b2_before_expire")
            await pgB2.wait_for_timeout(9000)
            st = await state(pgB2)
            chk("[B2] 9초 뒤 안내 사라짐(만료)", "5분 안에" not in st["oneTap"], st["oneTap"])
            chk("[B2] 만료 뒤 [출근] 다시 잠김", st["inDisabled"] is True, st["inDisabled"])
            await shot(pgB2, "b2_expired_tick")
            chk("[B2] pageerror 0", len([e for e in errsB2 if e.startswith("pageerror")]) == 0,
                [e for e in errsB2 if e.startswith("pageerror")][:3])
            await ctxB2.close()

            # ════════════════════════════════════════════════════════
            #  C. 앱으로 출근→퇴근→5분 안 [출근] (시드 없이)
            # ════════════════════════════════════════════════════════
            STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
            nowC = datetime.datetime.now().astimezone()
            TODAY_C = nowC.strftime("%Y-%m-%d")
            wsC = [{"id": "ws-c1", "name": "C현장", "date": TODAY_C, "dailyPay": 130000,
                    "gps": {"lat": LAT, "lng": LNG}, "gpsRadius": 150}]
            ctxC = await ctx_new()
            await ctxC.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
            errsC = []
            pgC = await boot(ctxC, LOCAL, seed_js(WORKER, wsC, []), "c", errsC)
            parsed_C = {"wsId": "ws-c1", "name": "C현장", "date": TODAY_C, "dailyPay": 130000,
                        "gps": {"lat": LAT, "lng": LNG, "radius": 150}}
            c1 = await pgC.evaluate("""async (p) => await commitAttendance(p, '출근', { dist: 6, jobType: '일반직' })""", parsed_C)
            await pgC.wait_for_timeout(600)
            c2 = await pgC.evaluate("""async (p) => await commitAttendance(p, '퇴근', { dist: 6, jobType: '일반직' })""", parsed_C)
            await pgC.wait_for_timeout(1000)
            st = await state(pgC)
            chk("[C] 실제 흐름 출근·퇴근 ok", c1 == "ok" and c2 == "ok", (c1, c2))
            chk("[C] 퇴근 직후 쉬는 중", st["working"] is False, (st["working"], st["stageMode"]))
            chk("[C] 퇴근 직후 5분 안내 + [출근] 활성", "5분" in st["oneTap"] and st["inDisabled"] is False,
                (st["oneTap"], st["inDisabled"]))
            in_time = [l for l in st["logs"] if l["mode"] == "출근"][0]["time"]
            in_iso = [l for l in st["logs"] if l["mode"] == "출근"][0]["checkedInAt"]
            await hide_toast(pgC)
            code = await qr_in(pgC, "ws-c1", "C현장", TODAY_C)
            st = await state(pgC)
            chk("[C] QR [출근] → ok", code == "ok", code)
            chk("[C] 근무 중 복구", st["working"] is True and st["stageMode"] == "work", (st["working"], st["stageMode"]))
            logs_c = [l for l in st["logs"] if l["wsId"] == "ws-c1"]
            chk("[C] 출근 1건·퇴근 0건", len([l for l in logs_c if l["mode"] == "출근"]) == 1 and
                len([l for l in logs_c if l["mode"] == "퇴근"]) == 0, logs_c)
            chk("[C] 최초 출근 시각 유지", logs_c and [l for l in logs_c if l["mode"] == "출근"][0]["time"] == in_time and
                [l for l in logs_c if l["mode"] == "출근"][0]["checkedInAt"] == in_iso, (in_time, logs_c))
            chk("[C] 페이지 에러 0", len([e for e in errsC if e.startswith("pageerror")]) == 0,
                [e for e in errsC if e.startswith("pageerror")][:3])
            await ctxC.close()

            # ════════════════════════════════════════════════════════
            #  D. checkedOutAt 없이 date+time 만 (4분 전) → 복구
            # ════════════════════════════════════════════════════════
            STORE["king_attendance"].clear(); STORE["king_workspaces"].clear()
            nowD = datetime.datetime.now().astimezone()
            TODAY_D = nowD.strftime("%Y-%m-%d")
            inD = nowD - datetime.timedelta(minutes=40)
            outD = nowD - datetime.timedelta(minutes=4)
            wsD = [{"id": "ws-d1", "name": "D현장", "date": TODAY_D, "dailyPay": 110000,
                    "gps": {"lat": LAT, "lng": LNG}, "gpsRadius": 150}]
            logsD = [make_log(nowD, "ws-d1", "D현장", TODAY_D, "출근", inD, with_iso=False),
                     make_log(nowD, "ws-d1", "D현장", TODAY_D, "퇴근", outD, with_iso=False)]
            # 퇴근 시각이 ISO 가 아니라 time 문자열만 있는 행 (옛 기록·다른 기기)
            STORE["king_attendance"]["ws-d1_01028467391"] = {
                "id": "ws-d1_01028467391", "ws_id": "ws-d1", "ws_name": "D현장",
                "worker_key": "01028467391", "worker_name": "김근무", "worker_phone": "01028467391",
                "job_type": "일반직", "work_date": TODAY_D, "status": "checked_out", "daily_pay": 110000,
                "checked_in_at": None, "checked_out_at": None,
                "check_in_time": hms(inD), "check_out_time": hms(outD), "dist_text": None}
            ctxD = await ctx_new()
            await ctxD.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
            errsD = []
            pgD = await boot(ctxD, LOCAL, seed_js(WORKER, wsD, logsD), "d", errsD)
            st = await state(pgD)
            chk("[D] checkedOutAt 없이도 5분 안내", "5분" in st["oneTap"], st["oneTap"])
            await hide_toast(pgD)
            code = await qr_in(pgD, "ws-d1", "D현장", TODAY_D)
            st = await state(pgD)
            chk("[D] 복구 ok", code == "ok" and st["working"] is True, (code, st["working"]))
            logs_d = [l for l in st["logs"] if l["wsId"] == "ws-d1"]
            chk("[D] 퇴근 삭제·출근 유지", len([l for l in logs_d if l["mode"] == "퇴근"]) == 0 and
                len([l for l in logs_d if l["mode"] == "출근"]) == 1, logs_d)
            rowD = att_row("01028467391", "ws-d1")
            chk("[D] DB checked_in", rowD.get("status") == "checked_in", rowD.get("status"))
            chk("[D] pageerror 0", len([e for e in errsD if e.startswith("pageerror")]) == 0,
                [e for e in errsD if e.startswith("pageerror")][:3])
            await ctxD.close()

        await br.close()

    ok = all(v["ok"] for v in RESULT["checks"].values())
    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    print("\n" + ("ALL PASS" if ok else "FAILED: " + ", ".join(fails)), flush=True)
    with open(os.path.join(OUT, "result-v1919.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    return 0 if ok else 1


sys.exit(asyncio.run(main()))

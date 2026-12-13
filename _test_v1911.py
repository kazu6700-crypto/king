"""v1.9.11 검증 — 흰 배경 전투씬 · 몬스터 오른쪽 · 납작한 전투창 (+ v1.9.10 출근 유지 회귀).

  대표님 지시
    · "전투배경은 하얀게 날것같아 너무 오바야"
    · "전투장면 몬스터를 가운데가 아닌 오른쪽에 배치해줘 배경은 하얗고"
    · "아직도 출근찍으면 달리는거 안된다 / 애니메이션이 적용이안되"
      → 움직임 줄이기(prefers-reduced-motion) 블록 제거 · ART_VER·ERA_VER 1911

  사용:  python3 _test_v1911.py [base_url] [out_dir]
    예)  python3 _test_v1911.py local /workspace/downloads/chulgeunon-v1911/_local
         python3 _test_v1911.py https://kazu6700-crypto.github.io/king/ /workspace/downloads/chulgeunon-v1911
"""
import asyncio, functools, http.server, json, os, socketserver, sys, threading
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

ARG = sys.argv[1] if len(sys.argv) > 1 else "https://kazu6700-crypto.github.io/king/"
if ARG == "local":
    PORT = 8910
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
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v1911"

RESULT = {"base": BASE, "checks": {}, "shots": [], "posts": []}
# 로컬 DB 대역 — POST 로 들어온 행을 기억했다가 GET 에서 그대로 돌려준다 (진짜 왕복)
STORE = {"king_users": {}, "king_workspaces": {}, "king_attendance": {}}

USER = {"name": "김근무", "phone": "01028467391", "role": "worker", "gender": "M",
        "workerType": "일반직", "nationality": "KR", "birthDate": "1990-01-15", "birth6": "900115"}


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


SEED = ("()=>{localStorage.setItem('king_user',JSON.stringify(%s));"
        "localStorage.setItem('king_lang','ko');"
        "sessionStorage.setItem('king_intro_seen','1');}" % json.dumps(USER, ensure_ascii=False))


STATE_JS = """() => {
    const q = s => document.querySelector(s);
    const txt = s => (q(s) || {}).textContent || '';
    const stage = q('#btStage');
    const run = q('#btRun');
    const scene = q('#btScene');
    const vis = el => !!el && !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
    let logs = [];
    try { logs = JSON.parse(localStorage.getItem('king_logs') || '[]'); } catch (e) {}
    const u = (() => { try { return JSON.parse(localStorage.getItem('king_user') || 'null'); } catch (e) { return null; } })();
    return {
        ver: txt('.intro-ver').trim(),
        build: window.APP_BUILD,
        logs: logs.map(l => ({ date: l.date, mode: l.mode, time: l.time,
                               checkedInAt: l.checkedInAt || '', checkedOutAt: l.checkedOutAt || '',
                               phone: l.phone || '', userPhone: l.userPhone || '', wsId: l.wsId || '' })),
        working: (window.Battle && Battle.working) ? Battle.working() : null,
        mode: (window.Battle && Battle.state) ? Battle.state.mode : null,
        stageMode: stage ? stage.getAttribute('data-mode') : null,
        bannerEra: (q('#battleBanner') || { getAttribute: () => null }).getAttribute ? q('#battleBanner').getAttribute('data-era') : null,
        sceneDisplay: scene ? getComputedStyle(scene).display : null,
        runSrc: run ? (run.getAttribute('src') || '') : '',
        runVisible: run ? getComputedStyle(run).opacity !== '0' && getComputedStyle(run).display !== 'none' : null,
        restVisible: (() => { const r = q('#btRest'); return r ? (getComputedStyle(r).opacity !== '0' && getComputedStyle(r).display !== 'none') : null; })(),
        chip: txt('#btChip'), dlgName: txt('#btDlgName'), dlgText: txt('#btDlgText'),
        userPhone: u && u.phone, era: u && u.eraMode,
        overflowX: document.documentElement.scrollWidth,
        bannerVisible: vis(q('#battleBanner'))
    };
}"""


GEO_JS = """() => {
    const q = s => document.querySelector(s);
    const box = el => { if (!el) return null; const b = el.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom}; };
    const st = q('#btStage'), sr = st ? st.getBoundingClientRect() : null;
    const f = box(q('#btFoe')), a = box(q('#btAlly')), d = box(q('.bt-dlg'));
    const pct = v => sr ? Math.round((v - sr.x) / sr.width * 1000) / 10 : null;
    return {
        stage: box(st), foe: f, ally: a, dlg: d,
        foeCenterPct: f ? pct(f.x + f.w / 2) : null,
        foeLeftPct: f ? pct(f.x) : null,
        allyLeftPct: a ? pct(a.x) : null,
        allyRightPct: a ? pct(a.right) : null,
        sceneBg: getComputedStyle(q('#btScene')).backgroundColor,
        stageBg: getComputedStyle(st).backgroundColor,
        bannerBg: getComputedStyle(q('#battleBanner')).backgroundColor,
        dlgName: (q('#btDlgName') || {}).textContent, dlgText: (q('#btDlgText') || {}).textContent,
        era: q('#battleBanner').getAttribute('data-era'),
        mode: st.getAttribute('data-mode'),
        foeAnim: getComputedStyle(q('#btFoe')).animationName,
        slashAnim: getComputedStyle(q('.bt-slash')).animationName,
        stillDisplay: getComputedStyle(q('#btStill')).display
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
    """GET 쿼리의 eq. 필터만 흉내 낸다 (테스트에 필요한 만큼)"""
    qs = parse_qs(urlparse(url).query)
    for k, v in qs.items():
        if k in ("select", "on_conflict", "order", "limit"):
            continue
        if not v:
            continue
        cond = v[0]
        if cond.startswith("eq."):
            want = cond[3:]
            if str(row.get(k)) != want:
                return False
        elif cond.startswith("in.("):
            items = cond[4:].rstrip(")").split(",")
            if str(row.get(k)) not in items:
                return False
    return True


def rows_out():
    return json.dumps(list(STORE["king_attendance"].values()), ensure_ascii=False)


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
        if os.path.exists(CHROME):
            kw["executable_path"] = CHROME
        br = await p.chromium.launch(**kw)
        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2,
                                   geolocation={"latitude": 37.2, "longitude": 127.1}, permissions=["geolocation"])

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
                rows = [r for r in STORE[tb].values() if match_row(r, url)]
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(rows, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")

        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errs = []
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)

        async def boot(seed=None, reload=False):
            if reload:
                await pg.reload(wait_until="load")
            else:
                await pg.goto(BASE + "index.html?t=1911", wait_until="load")
            await pg.wait_for_timeout(1600)
            await pg.wait_for_function("() => typeof pickEra === 'function' && !!window.Battle")
            if seed:
                await pg.evaluate(seed)
                await pg.reload(wait_until="load")
                await pg.wait_for_timeout(1800)
                await pg.wait_for_function("() => !!window.Battle && typeof openRole === 'function'")
            await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
            await pg.wait_for_timeout(1200)

        await boot(SEED)

        st = await state(pg)
        chk("버전 v1.9.11 / build", st["ver"] == "v1.9.11" and str(st["build"]).startswith("1.9.11"),
            f"{st['ver']} / {st['build']}")
        chk("ART_VER·ERA_VER = 1911 (캐시 무효화)",
            await pg.evaluate("() => window.Battle && Battle.artVer === 1911 && Battle.eraArtVer === 1911"),
            await pg.evaluate("() => window.Battle && [Battle.artVer, Battle.eraArtVer]"))
        _css = os.path.join(os.path.dirname(os.path.abspath(__file__)), "battle.css")
        if os.path.exists(_css) and ARG == "local":
            _csstxt = open(_css, encoding="utf-8").read()
            chk("battle.css 에 prefers-reduced-motion 블록 없음", "prefers-reduced-motion: reduce) {" not in _csstxt,
                _csstxt.count("prefers-reduced-motion"))
        chk("검사 함수 노출(commitAttendance·battleAfterSave·syncAll)",
            await pg.evaluate("() => [typeof commitAttendance, typeof battleAfterSave, typeof syncAll].every(x => x === 'function')"))

        # ── 기준값: 오늘 / 어제 날짜 ───────────────────────────────
        dates = await pg.evaluate("""() => {
            const d = new Date(); const t = todayStr();
            const y = new Date(d.getTime() - 86400000);
            const y2 = y.getFullYear() + '-' + String(y.getMonth() + 1).padStart(2, '0') + '-' + String(y.getDate()).padStart(2, '0');
            return { today: t, yesterday: y2, nowIso: new Date().toISOString() };
        }""")
        TODAY, YDAY = dates["today"], dates["yesterday"]
        RESULT["dates"] = dates

        # ══ 1. 어제 캠프 QR 로 출근 → 근무 중(달리기) ═════════════════
        parsed = {"wsId": "ws-1910", "name": "테스트현장", "date": YDAY, "dailyPay": 120000}
        code = await pg.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '출근', { jobType: '일반직' });
            if (c === 'ok') battleAfterSave(parsed, '출근');
            return c;
        }""", parsed)
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("출근 저장 ok", code == "ok", code)
        chk("기기 기록에 checkedInAt 남음", bool(st["logs"]) and bool(st["logs"][0].get("checkedInAt")), st["logs"][:1])
        chk("캠프 날짜(어제)여도 workingNow=true", st["working"] is True, st["working"])
        chk("배너 data-mode=work (달리기)", st["stageMode"] == "work", st["stageMode"])
        chk("배지 '근무 중'", "근무 중" in st["chip"], st["chip"])
        chk("달리기 그림(run-m.webp) 보임", "run-m.webp" in st["runSrc"] and st["runVisible"] is True,
            (st["runSrc"], st["runVisible"]))
        await shot_el(pg, "#battleBanner", "01_checkin_present_work")
        chk("DB에 checked_in_at 저장", any("checked_in_at" in (post["body"] or "") and "king_attendance" in post["url"]
                                          for post in RESULT["posts"]), len(RESULT["posts"]))

        # ══ 2. 나갔다 들어옴 — 새로고침 후 서버 동기화 ═══════════════
        await boot(reload=True)
        await pg.wait_for_timeout(2500)   # syncAll(boot) 완료 대기
        st = await state(pg)
        chk("[나갔다 들어옴] 서버 행에 checked_in_at 있음",
            any(r.get("checked_in_at") for r in STORE["king_attendance"].values()),
            [r.get("checked_in_at") for r in STORE["king_attendance"].values()])
        chk("[나갔다 들어옴] 동기화 후에도 기기 기록 checkedInAt 살아 있음",
            bool(st["logs"]) and bool(st["logs"][0].get("checkedInAt")), st["logs"][:1])
        chk("[나갔다 들어옴] workingNow=true (쉬는 중으로 안 풀림)", st["working"] is True, st["working"])
        chk("[나갔다 들어옴] data-mode=work", st["stageMode"] == "work", (st["stageMode"], st["mode"]))
        chk("[나갔다 들어옴] 배지 '근무 중'", "근무 중" in st["chip"], st["chip"])
        await shot_el(pg, "#battleBanner", "02_reload_present_work")

        # 명시적 syncAll 뒤에도 유지되는지 (steering 2)
        await pg.evaluate("async () => { await syncAll('test'); }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("[syncAll] 호출 후에도 workingNow=true", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"]))
        same = all(str(l.get("phone")).replace("-", "") == str(st["userPhone"]).replace("-", "")
                   or str(l.get("userPhone")).replace("-", "") == str(st["userPhone"]).replace("-", "")
                   for l in st["logs"]) if st["logs"] else False
        chk("[syncAll] 기록의 전화번호 == 내 계정 번호", same, st["logs"][:2])

        # ══ 3. 근무 중 시대 전환 (현재 → 중세 → 미래 → 현재) ═════════
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        await pg.click("#setEraMedieval")
        await pg.wait_for_timeout(800)
        st = await state(pg)
        chk("[시대·중세] 설정에서 바꾼 직후에도 mode=work (idle 로 안 덮임)", st["mode"] == "work",
            (st["mode"], st["stageMode"]))
        chk("[시대·중세] user.eraMode=medieval", st["era"] == "medieval", st["era"])

        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1400)
        st = await state(pg)
        chk("[시대·중세] 배너 data-era", st["bannerEra"] == "medieval", st["bannerEra"])
        chk("[시대·중세] 전투씬 보임", st["sceneDisplay"] == "block", st["sceneDisplay"])
        chk("[시대·중세] workingNow=true", st["working"] is True, st["working"])
        chk("[시대·중세] data-mode=work (교전)", st["stageMode"] == "work", st["stageMode"])
        chk("[시대·중세] 교전 문구", "교전 중" in st["dlgText"] and "Lv." in st["dlgName"],
            st["dlgName"] + " | " + st["dlgText"])
        await shot_el(pg, "#battleBanner", "03_medieval_work")
        await shot(pg, "03_medieval_work_full")

        await pg.evaluate("() => { try { pickEra('future'); } catch (e) {} }")
        await pg.wait_for_timeout(1100)
        st = await state(pg)
        chk("[시대·미래] workingNow=true · data-mode=work",
            st["working"] is True and st["stageMode"] == "work", (st["working"], st["stageMode"]))
        chk("[시대·미래] 타깃 교전 문구", "타깃 교전 중" in st["dlgText"], st["dlgText"])
        await shot_el(pg, "#battleBanner", "04_future_work")

        await pg.evaluate("() => { try { pickEra('present'); } catch (e) {} }")
        await pg.wait_for_timeout(1100)
        st = await state(pg)
        chk("[시대·현재] workingNow=true · data-mode=work",
            st["working"] is True and st["stageMode"] == "work", (st["working"], st["stageMode"]))
        chk("[시대·현재] 달리기 그림 다시 보임", "run-m.webp" in st["runSrc"] and st["runVisible"] is True,
            (st["runSrc"], st["runVisible"]))
        # 실제로 움직이는지 — 같은 배너를 0.45초 간격으로 두 번 찍어 픽셀이 바뀌는지 본다
        a = await pg.locator("#battleBanner").screenshot(path=os.path.join(OUT, "05a_run_frame1.png"))
        await pg.wait_for_timeout(450)
        b = await pg.locator("#battleBanner").screenshot(path=os.path.join(OUT, "05b_run_frame2.png"))
        RESULT["shots"] += [os.path.join(OUT, "05a_run_frame1.png"), os.path.join(OUT, "05b_run_frame2.png")]
        chk("[시대·현재] 달리기 애니메이션이 실제로 움직임", a != b, (len(a), len(b)))
        await shot_el(pg, "#battleBanner", "05_present_work_again")

        # ══ 4. 중세로 둔 채 나갔다 들어옴 → 전투 중 유지 ═════════════
        await pg.evaluate("() => { try { pickEra('medieval'); } catch (e) {} }")
        await pg.wait_for_timeout(800)
        await boot(reload=True)
        await pg.wait_for_timeout(2500)
        st = await state(pg)
        chk("[중세+새로고침] workingNow=true", st["working"] is True, st["working"])
        chk("[중세+새로고침] data-mode=work", st["stageMode"] == "work", st["stageMode"])
        chk("[중세+새로고침] 전투씬 + 교전 문구",
            st["sceneDisplay"] == "block" and "교전 중" in st["dlgText"], (st["sceneDisplay"], st["dlgText"]))
        await shot_el(pg, "#battleBanner", "06_medieval_reload_work")

        # ══ 5. 예전 퇴근 시각이 남은 행(테스트 QR 재사용) → 새 출근이 이긴다 ══
        await pg.evaluate("""(v) => {
            const now = v.nowIso, y = v.yesterday, ph = v.phone;
            const base = { wsId: 'ws-1910', wsName: '테스트현장', name: '김근무', phone: ph, userPhone: ph,
                           workerType: '일반직', dailyPay: 120000, userName: '김근무', pay: 120000 };
            localStorage.setItem('king_logs', JSON.stringify([
                Object.assign({}, base, { date: y, mode: '출근', time: '09:00:00', checkedInAt: now, checkedOutAt: '' }),
                Object.assign({}, base, { date: y, mode: '퇴근', time: '18:00:00', checkedInAt: now, checkedOutAt: v.yIso })
            ]));
            Battle.refresh();
        }""", {"nowIso": dates["nowIso"], "yesterday": YDAY, "yIso": YDAY + "T09:00:00.000Z", "phone": USER["phone"]})
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("[재사용 행] 옛 퇴근 시각이 있어도 workingNow=true", st["working"] is True, (st["working"], st["logs"][:2]))
        chk("[재사용 행] data-mode=work", st["stageMode"] == "work", st["stageMode"])

        # ══ 6. 전화번호 표기가 달라도 같은 사람 (국가번호) ═════════════
        await pg.evaluate("""(v) => {
            const u = JSON.parse(localStorage.getItem('king_user') || '{}');
            u.phone = '+82 10-2846-7391';
            localStorage.setItem('king_user', JSON.stringify(u));
            const base = { wsId: 'ws-1910', wsName: '테스트현장', name: '김근무', phone: '01028467391',
                           userPhone: '01028467391', workerType: '일반직', dailyPay: 120000 };
            localStorage.setItem('king_logs', JSON.stringify([
                Object.assign({}, base, { date: v.yesterday, mode: '출근', time: '09:00:00', checkedInAt: v.nowIso })
            ]));
            Battle.refresh();
        }""", {"nowIso": dates["nowIso"], "yesterday": YDAY})
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("[번호 표기] '+82…' 와 '010…' 을 같은 사람으로 판정", st["working"] is True, (st["working"], st["userPhone"]))
        # 원래 번호로 되돌린다
        await pg.evaluate("""() => {
            const u = JSON.parse(localStorage.getItem('king_user') || '{}');
            u.phone = '01028467391';
            localStorage.setItem('king_user', JSON.stringify(u));
            Battle.refresh();
        }""")
        await pg.wait_for_timeout(500)
        # 퇴근 회귀는 마스코트(현재) 모드에서 본다 — 중세·미래는 배지 대신 전투창 문구를 쓴다
        await pg.evaluate("() => { try { pickEra('present'); } catch (e) {} }")
        await pg.wait_for_timeout(700)

        # ══ 7. 퇴근 → 쉬는 중으로 돌아간다 (기존 동작 회귀) ═════════
        await pg.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '퇴근', { jobType: '일반직' });
            if (c === 'ok') battleAfterSave(parsed, '퇴근');
            return c;
        }""", parsed)
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("퇴근 축하 연출(data-mode=done)", st["stageMode"] == "done", st["stageMode"])
        await shot_el(pg, "#battleBanner", "07_checkout_done")
        await pg.wait_for_timeout(3200)
        st = await state(pg)
        chk("퇴근 후 workingNow=false", st["working"] is False, st["working"])
        chk("퇴근 후 data-mode=idle", st["stageMode"] == "idle", st["stageMode"])
        chk("퇴근 후 배지 '쉬는 중'", "쉬는 중" in st["chip"], st["chip"])
        await shot_el(pg, "#battleBanner", "08_checkout_idle")

        await boot(reload=True)
        await pg.wait_for_timeout(2500)
        st = await state(pg)
        chk("[퇴근 후 새로고침] workingNow=false · data-mode=idle",
            st["working"] is False and st["stageMode"] == "idle", (st["working"], st["stageMode"]))
        await shot_el(pg, "#battleBanner", "09_after_checkout_reload_idle")


        # ══ 7-b. v1.9.11 — 순백 배경 · 몬스터 오른쪽 · 납작한 전투창 ═════════
        from PIL import Image as _Img

        async def hide_toast():
            await pg.evaluate("() => { var tb = document.getElementById('toastBox'); if (tb) { tb.style.display = 'none'; tb.innerHTML = ''; } }")

        def white_at(path, rx, ry):
            im = _Img.open(path).convert("RGB")
            w, h = im.size
            return im.getpixel((int(w * rx), int(h * ry)))

        for era, tag in (("medieval", "중세"), ("future", "미래")):
            await pg.evaluate("(e) => { try { pickEra(e); } catch (err) {} }", era)
            await pg.wait_for_timeout(700)
            await hide_toast()
            gs = {}
            for mode, mtag in (("idle", "idle"), ("work", "work"), ("done", "done")):
                await pg.evaluate("(m) => { try { Battle.seek(null, m); } catch (e) {} }", mode)
                await pg.wait_for_timeout(650 if mode != "done" else 380)
                gs[mode] = await pg.evaluate(GEO_JS)
                await shot_el(pg, "#battleBanner", "1%s_%s_%s" % ("0" if era == "medieval" else "3", era, mode))
            g = gs["work"]
            chk("[%s] 무대·배경·카드 모두 순백(#ffffff)" % tag,
                g["sceneBg"] == "rgb(255, 255, 255)" and g["stageBg"] == "rgb(255, 255, 255)" and g["bannerBg"] == "rgb(255, 255, 255)",
                (g["sceneBg"], g["stageBg"], g["bannerBg"]))
            shot_work = os.path.join(OUT, "1%s_%s_work.png" % ("0" if era == "medieval" else "3", era))
            px = white_at(shot_work, 0.94, 0.06)
            chk("[%s] 캐릭터 없는 자리 픽셀이 흰색" % tag, min(px) >= 248, px)
            chk("[%s] 몬스터가 오른쪽(중심 62~92%%)" % tag, 62 <= g["foeCenterPct"] <= 92, g["foeCenterPct"])
            chk("[%s] 몬스터 왼쪽 끝이 화면 오른쪽 절반보다 오른쪽" % tag, g["foeLeftPct"] >= 58, g["foeLeftPct"])
            chk("[%s] 아군이 왼쪽(왼쪽 끝 < 15%%)" % tag, g["allyLeftPct"] < 15, g["allyLeftPct"])
            chk("[%s] 아군과 몬스터가 겹치지 않음" % tag, g["allyRightPct"] + 4 < g["foeLeftPct"], (g["allyRightPct"], g["foeLeftPct"]))
            chk("[%s] 전투창이 납작함(높이 ≤ 38px)" % tag, g["dlg"]["h"] <= 38, g["dlg"]["h"])
            chk("[%s] 전투창이 캐릭터 발만 살짝 덮음(깊이 ≤ 10px)" % tag,
                g["dlg"]["y"] >= g["foe"]["bottom"] - 10 and g["dlg"]["y"] >= g["ally"]["bottom"] - 10,
                (g["dlg"]["y"], g["foe"]["bottom"], g["ally"]["bottom"]))
            chk("[%s] 출근 전 문구 '…이 나타났다/감지되었다'" % tag,
                "이(가)" not in gs["idle"]["dlgText"] and gs["idle"]["dlgText"].startswith("슬라임이 나타났다" if era == "medieval" else "경비 드론이 감지되었다"),
                gs["idle"]["dlgText"])
            chk("[%s] 교전·격파 연출 애니메이션 이름" % tag,
                g["foeAnim"] == "btFoeHit" and g["slashAnim"] == "btSlash" and gs["done"]["foeAnim"] == "btFoeDown",
                (g["foeAnim"], g["slashAnim"], gs["done"]["foeAnim"]))
            chk("[%s] 정지 그림(.bt-still)은 늘 숨김" % tag, g["stillDisplay"] == "none", g["stillDisplay"])

        # ══ 8. 움직임 줄이기(reduce)에서도 달리기·전투가 돈다 — 실기기 제보 ══
        ctx2 = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2,
                                    reduced_motion="reduce")
        await ctx2.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        pg2 = await ctx2.new_page()
        errs2 = []
        pg2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        await pg2.goto(BASE + "index.html?t=1911rm", wait_until="load")
        await pg2.wait_for_timeout(1500)
        await pg2.evaluate(SEED)
        await pg2.reload(wait_until="load")
        await pg2.wait_for_timeout(1800)
        await pg2.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg2.wait_for_timeout(1000)
        chk("[reduce] 브라우저가 감축 모드로 인식", await pg2.evaluate("() => matchMedia('(prefers-reduced-motion: reduce)').matches"))
        await pg2.evaluate("() => { try { Battle.seek(null, 'work'); } catch (e) {} }")
        await pg2.wait_for_timeout(600)
        ri = await pg2.evaluate("""() => { const r = document.querySelector('#btRun'); const s = getComputedStyle(r);
            return { vis: s.visibility, op: s.opacity, disp: s.display, src: r.getAttribute('src') || '' }; }""")
        chk("[reduce] 달리기 WebP 가 감춰지지 않음", ri["vis"] == "visible" and float(ri["op"]) > 0.5 and "run-m.webp" in ri["src"], ri)
        p1 = await pg2.locator("#battleBanner").screenshot(path=os.path.join(OUT, "16_reduce_run1.png"))
        await pg2.wait_for_timeout(430)
        p2 = await pg2.locator("#battleBanner").screenshot(path=os.path.join(OUT, "16_reduce_run2.png"))
        RESULT["shots"] += [os.path.join(OUT, "16_reduce_run1.png"), os.path.join(OUT, "16_reduce_run2.png")]
        chk("[reduce] 달리기 애니메이션이 실제로 움직임", p1 != p2, (len(p1), len(p2)))
        await pg2.evaluate("() => { try { pickEra('medieval'); } catch (e) {} }")
        await pg2.wait_for_timeout(900)
        await pg2.evaluate("() => { var tb = document.getElementById('toastBox'); if (tb) { tb.style.display = 'none'; tb.innerHTML = ''; } }")
        await pg2.evaluate("() => { try { Battle.seek(null, 'idle'); } catch (e) {} }")
        await pg2.wait_for_timeout(300)
        t1 = await pg2.evaluate("() => getComputedStyle(document.querySelector('#btFoe')).transform")
        await pg2.wait_for_timeout(700)
        t2 = await pg2.evaluate("() => getComputedStyle(document.querySelector('#btFoe')).transform")
        chk("[reduce] 전투 몬스터 숨쉬기 애니메이션 동작", t1 != t2 and t1 not in ("none", ""), (t1, t2))
        await shot_el(pg2, "#battleBanner", "17_reduce_medieval_idle")
        chk("[reduce] pageerror 0", len(errs2) == 0, errs2[:3])
        await ctx2.close()

        # ══ 9. 화면·오류 ═══════════════════════════════════════════
        st = await state(pg)
        chk("가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        RESULT["pageerrors"] = errs[:12]
        print("pageerrors:", errs[:5], flush=True)
        chk("pageerror 0", len([e for e in errs if e.startswith("pageerror")]) == 0,
            [e for e in errs if e.startswith("pageerror")][:3])
        await br.close()

    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    RESULT["summary"] = {"total": len(RESULT["checks"]), "failed": fails}
    with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    print("\n=== SUMMARY:", len(RESULT["checks"]), "checks /", len(fails), "failed ===", flush=True)
    for k in fails:
        print("  FAILED:", k, RESULT["checks"][k]["detail"], flush=True)


asyncio.run(main())

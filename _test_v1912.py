"""v1.9.12 검증 — 하단 전투창(#btDlg) 제거 · 같은 폰 다른 아이디 대리 출석 차단 · 마스터 원클릭 테스트.

  대표님 지시
    · "밑에 교전중 빼줘"
      → 중세·미래 전투씬의 검은 전투창(#btDlg)을 화면에서 완전히 제거, 순백 무대에 왼쪽 아군·오른쪽 몬스터만
    · "같은 폰 다른 아이디로 출근하는 대리 출석 차단 (일반 사용자)"
      → 기기 식별(localStorage + IndexedDB)과 날짜별 출근 계정 기록으로 오늘 다른 계정 출근을 막는다
    · "대표님(마스터)은 QR·안면인식·GPS 없이 버튼 한 번으로 테스트"
      → 근무자 화면에 마스터 전용 ⚡ 테스트 출근 / ⚡ 테스트 퇴근 (일반 사용자에게는 노출·우회 불가)

  사용:  python3 _test_v1912.py [base_url] [out_dir]
    예)  python3 _test_v1912.py local /workspace/downloads/chulgeunon-v1912/_local
         python3 _test_v1912.py https://kazu6700-crypto.github.io/king/ /workspace/downloads/chulgeunon-v1912
"""
import asyncio, functools, http.server, json, os, socketserver, sys, threading
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

ARG = sys.argv[1] if len(sys.argv) > 1 else "local"
if ARG == "local":
    PORT = 8920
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
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v1912"

RESULT = {"base": BASE, "checks": {}, "shots": [], "posts": []}
STORE = {"king_users": {}, "king_workspaces": {}, "king_attendance": {}}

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
    """localStorage 씨앗 — 로그인 상태와 오늘의 현장을 한 번에 넣는다"""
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
    const run = q('#btRun');
    const scene = q('#btScene');
    const vis = el => !!el && !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
    let logs = [];
    try { logs = JSON.parse(localStorage.getItem('king_logs') || '[]'); } catch (e) {}
    const u = (() => { try { return JSON.parse(localStorage.getItem('king_user') || 'null'); } catch (e) { return null; } })();
    const mq = q('#masterQuick');
    return {
        ver: txt('.intro-ver').trim(),
        build: window.APP_BUILD,
        logs: logs.map(l => ({ date: l.date, mode: l.mode, time: l.time, wsId: l.wsId || '', wsName: l.wsName || '',
                               checkedInAt: l.checkedInAt || '', checkedOutAt: l.checkedOutAt || '',
                               phone: l.phone || '', userPhone: l.userPhone || '', distText: l.distText || '', oneTap: !!l.oneTap })),
        working: (window.Battle && Battle.working) ? Battle.working() : null,
        mode: (window.Battle && Battle.state) ? Battle.state.mode : null,
        stageMode: stage ? stage.getAttribute('data-mode') : null,
        bannerEra: (q('#battleBanner') || {}).getAttribute ? q('#battleBanner').getAttribute('data-era') : null,
        sceneDisplay: scene ? getComputedStyle(scene).display : null,
        runSrc: run ? (run.getAttribute('src') || '') : '',
        runVisible: run ? getComputedStyle(run).opacity !== '0' && getComputedStyle(run).display !== 'none' : null,
        chip: txt('#btChip'),
        dlgCount: document.querySelectorAll('#btDlg, .bt-dlg, #btDlgName, #btDlgText').length,
        mqDisplay: mq ? getComputedStyle(mq).display : null,
        mqVisible: vis(mq),
        userPhone: u && u.phone,
        userName: u && u.name,
        era: u && u.eraMode,
        overflowX: document.documentElement.scrollWidth,
        bannerVisible: vis(q('#battleBanner')),
        toast: txt('#toastBox')
    };
}"""


GEO_JS = """() => {
    const q = s => document.querySelector(s);
    const st = q('#btStage'), sr = st.getBoundingClientRect();
    const rel = el => { if (!el) return null; const b = el.getBoundingClientRect();
        return {x: b.x - sr.x, y: b.y - sr.y, w: b.width, h: b.height, right: b.right - sr.x,
                bottomGap: sr.bottom - b.bottom}; };
    const pct = v => Math.round(v / sr.width * 1000) / 10;
    const a = rel(q('#btAlly')), f = rel(q('#btFoe'));
    const chip = q('#btChip');
    // 무대 안에 검정 바탕(전투창) 요소가 남아 있는지 — 배경색까지 훑는다
    let blackish = 0;
    q('#btScene').querySelectorAll('*').forEach(el => {
        if (el.tagName === 'IMG') return;
        const bg = getComputedStyle(el).backgroundColor || '';
        const m = bg.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?/);
        if (!m) return;
        const alpha = m[4] === undefined ? 1 : +m[4];
        if (alpha > 0.4 && +m[1] < 40 && +m[2] < 40 && +m[3] < 40) blackish++;
    });
    return {
        stage: rel(st), ally: a, foe: f,
        foeCenterPct: f ? pct(f.x + f.w / 2) : null,
        foeLeftPct: f ? pct(f.x) : null,
        allyLeftPct: a ? pct(a.x) : null,
        allyRightPct: a ? pct(a.right) : null,
        sceneBg: getComputedStyle(q('#btScene')).backgroundColor,
        stageBg: getComputedStyle(st).backgroundColor,
        bannerBg: getComputedStyle(q('#battleBanner')).backgroundColor,
        chip: (chip || {}).textContent || '',
        chipVisible: !!chip && getComputedStyle(chip).display !== 'none' && getComputedStyle(chip).opacity !== '0'
                     && !!(chip.offsetWidth || chip.offsetHeight),
        chipTop: chip ? Math.round(chip.getBoundingClientRect().top - sr.top) : null,
        chipFontSize: chip ? getComputedStyle(chip).fontSize : null,
        dlgCount: q('#btScene').querySelectorAll('#btDlg, .bt-dlg').length,
        blackishChildren: blackish,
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


async def hide_toast(pg):
    await pg.evaluate("() => { var tb = document.getElementById('toastBox'); if (tb) { tb.style.display = 'none'; tb.innerHTML = ''; } }")


async def main():
    from PIL import Image as _Img

    os.makedirs(OUT, exist_ok=True)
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
                rows = [r for r in STORE[tb].values() if match_row(r, url)]
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(rows, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")

        def ctx_new(**kw2):
            return br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2,
                                  geolocation={"latitude": 37.2, "longitude": 127.1}, permissions=["geolocation"], **kw2)

        async def boot(ctx, seed, tag, errs, tap_worker=True):
            pg_ = await ctx.new_page()
            pg_.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            pg_.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
            await pg_.goto(BASE + "index.html?t=1912-" + tag, wait_until="load")
            await pg_.wait_for_timeout(1500)
            if seed:
                await pg_.evaluate(seed)
                await pg_.reload(wait_until="load")
                await pg_.wait_for_timeout(1800)
            await pg_.wait_for_function("() => !!window.Battle && typeof pickEra === 'function'")
            if tap_worker:
                await pg_.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
                await pg_.wait_for_timeout(1200)
            return pg_

        # ═══════════════════════════════════════════════════════════
        #  A. 버전 · 전투창 제거 확인 (일반 근무자)
        # ═══════════════════════════════════════════════════════════
        ctxA = await ctx_new()
        await ctxA.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsA = []
        pg = await boot(ctxA, seed_js(WORKER), "a", errsA)

        st = await state(pg)
        chk("버전 v1.9.12 / build 1.9.12-…", st["ver"] == "v1.9.12" and str(st["build"]).startswith("1.9.12"),
            f"{st['ver']} / {st['build']}")
        chk("ART_VER·ERA_VER = 1912 (캐시 무효화)",
            await pg.evaluate("() => window.Battle.artVer === 1912 && window.Battle.eraArtVer === 1912"),
            await pg.evaluate("() => [Battle.artVer, Battle.eraArtVer]"))
        if ARG == "local":
            _css = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "battle.css"), encoding="utf-8").read()
            _js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "battle.js"), encoding="utf-8").read()
            chk("battle.css 에 .bt-dlg 규칙이 없다", ".bt-dlg {" not in _css and ".bt-dlg-in" not in _css,
                _css.count(".bt-dlg"))
            chk("battle.js 마크업에 전투창이 없다", "bt-dlg" not in _js and "btDlgName" not in _js)
            chk("battle.css 에서 전투창 숨김용 .bt-chip display:none 규칙 제거",
                '.bt-banner[data-era="medieval"] .bt-chip' not in _css)
        chk("검사 함수 노출(commitAttendance·battleAfterSave·masterQuickCheck·devInfo)",
            await pg.evaluate("() => [typeof commitAttendance, typeof battleAfterSave, typeof masterQuickCheck, typeof devInfo].every(x => x === 'function')"))
        dev0 = await pg.evaluate("async () => await devInfo()")
        chk("기기 식별자 생성(localStorage+IndexedDB)", str(dev0["id"]).startswith("dev-"), dev0["id"])
        chk("처음엔 오늘 출근 기록 없음 · 차단 아님", dev0["marks"] == [] and dev0["blocked"] is False, dev0)

        # ── 기준 날짜 ────────────────────────────────────────────
        dates = await pg.evaluate("""() => {
            const d = new Date(); const t = todayStr();
            const y = new Date(d.getTime() - 86400000);
            const y2 = y.getFullYear() + '-' + String(y.getMonth() + 1).padStart(2, '0') + '-' + String(y.getDate()).padStart(2, '0');
            return { today: t, yesterday: y2, nowIso: new Date().toISOString() };
        }""")
        TODAY, YDAY = dates["today"], dates["yesterday"]
        RESULT["dates"] = dates

        # ═══════════════════════════════════════════════════════════
        #  B. 출근 유지·퇴근 회귀 (v1.9.10 / v1.9.11)
        # ═══════════════════════════════════════════════════════════
        parsed = {"wsId": "ws-1912", "name": "테스트현장", "date": YDAY, "dailyPay": 120000}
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
        chk("출근 성공 뒤 기기 기록에 오늘 계정 남음",
            any(m.get("d") == TODAY and str(m.get("k")) == "01028467391" for m in (await pg.evaluate("async () => (await devInfo())['marks']"))),
            await pg.evaluate("async () => (await devInfo())['marks']"))

        # 나갔다 들어옴
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("[나갔다 들어옴] workingNow=true (쉬는 중으로 안 풀림)", st["working"] is True, st["working"])
        chk("[나갔다 들어옴] data-mode=work", st["stageMode"] == "work", (st["stageMode"], st["mode"]))
        await pg.evaluate("async () => { await syncAll('test'); }")
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("[syncAll] 호출 후에도 workingNow=true", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"]))

        # 시대 전환 — 근무 중 유지
        await pg.evaluate("() => { try { openSettings(); } catch (e) {} }")
        await pg.wait_for_timeout(700)
        await pg.click("#setEraMedieval")
        await pg.wait_for_timeout(800)
        st = await state(pg)
        chk("[시대·중세] 설정에서 바꾼 직후에도 mode=work", st["mode"] == "work", (st["mode"], st["stageMode"]))
        chk("[시대·중세] user.eraMode=medieval", st["era"] == "medieval", st["era"])
        await pg.evaluate("() => { try { closeSettings(); } catch (e) {} try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1400)
        st = await state(pg)
        chk("[시대·중세] 배너 data-era · 전투씬 보임", st["bannerEra"] == "medieval" and st["sceneDisplay"] == "block",
            (st["bannerEra"], st["sceneDisplay"]))
        chk("[시대·중세] workingNow=true · data-mode=work", st["working"] is True and st["stageMode"] == "work",
            (st["working"], st["stageMode"]))
        chk("[시대·중세] 전투창 없음 · 위쪽 배지 '근무 중 · Lv.'", st["dlgCount"] == 0 and "근무 중" in st["chip"] and "Lv." in st["chip"],
            (st["dlgCount"], st["chip"]))
        await shot_el(pg, "#battleBanner", "02_medieval_work")
        await shot(pg, "02_medieval_work_full")

        await pg.evaluate("() => { try { pickEra('future'); } catch (e) {} }")
        await pg.wait_for_timeout(1100)
        st = await state(pg)
        chk("[시대·미래] workingNow=true · data-mode=work · 전투창 없음",
            st["working"] is True and st["stageMode"] == "work" and st["dlgCount"] == 0,
            (st["working"], st["stageMode"], st["dlgCount"]))
        chk("[시대·미래] 배지 '근무 중 · Lv.'", "근무 중" in st["chip"] and "Lv." in st["chip"], st["chip"])
        await shot_el(pg, "#battleBanner", "03_future_work")

        await pg.evaluate("() => { try { pickEra('present'); } catch (e) {} }")
        await pg.wait_for_timeout(1100)
        st = await state(pg)
        chk("[시대·현재] workingNow=true · 달리기 그림", st["working"] is True and "run-m.webp" in st["runSrc"],
            (st["working"], st["runSrc"]))
        a = await pg.locator("#battleBanner").screenshot(path=os.path.join(OUT, "04a_run_frame1.png"))
        await pg.wait_for_timeout(450)
        b = await pg.locator("#battleBanner").screenshot(path=os.path.join(OUT, "04b_run_frame2.png"))
        RESULT["shots"] += [os.path.join(OUT, "04a_run_frame1.png"), os.path.join(OUT, "04b_run_frame2.png")]
        chk("[시대·현재] 달리기 애니메이션이 실제로 움직임", a != b, (len(a), len(b)))

        # 중세로 둔 채 새로고침
        await pg.evaluate("() => { try { pickEra('medieval'); } catch (e) {} }")
        await pg.wait_for_timeout(800)
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        st = await state(pg)
        chk("[중세+새로고침] workingNow=true · data-mode=work · 전투창 없음",
            st["working"] is True and st["stageMode"] == "work" and st["dlgCount"] == 0,
            (st["working"], st["stageMode"], st["dlgCount"]))
        await shot_el(pg, "#battleBanner", "05_medieval_reload_work")

        # 전화번호 표기 차이
        await pg.evaluate("""(v) => {
            const u = JSON.parse(localStorage.getItem('king_user') || '{}');
            u.phone = '+82 10-2846-7391';
            localStorage.setItem('king_user', JSON.stringify(u));
            const base = { wsId: 'ws-1912', wsName: '테스트현장', name: '김근무', phone: '01028467391',
                           userPhone: '01028467391', workerType: '일반직', dailyPay: 120000 };
            localStorage.setItem('king_logs', JSON.stringify([
                Object.assign({}, base, { date: v.yesterday, mode: '출근', time: '09:00:00', checkedInAt: v.nowIso })
            ]));
            Battle.refresh();
        }""", {"nowIso": dates["nowIso"], "yesterday": YDAY})
        await pg.wait_for_timeout(900)
        st = await state(pg)
        chk("[번호 표기] '+82…' 와 '010…' 을 같은 사람으로 판정", st["working"] is True, (st["working"], st["userPhone"]))
        await pg.evaluate("""() => {
            const u = JSON.parse(localStorage.getItem('king_user') || '{}');
            u.phone = '01028467391';
            localStorage.setItem('king_user', JSON.stringify(u));
            Battle.refresh();
        }""")
        await pg.wait_for_timeout(500)
        await pg.evaluate("() => { try { pickEra('present'); } catch (e) {} }")
        await pg.wait_for_timeout(700)

        # 퇴근 → 쉬는 중 복귀
        await pg.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '퇴근', { jobType: '일반직' });
            if (c === 'ok') battleAfterSave(parsed, '퇴근');
            return c;
        }""", parsed)
        await pg.wait_for_timeout(700)
        st = await state(pg)
        chk("퇴근 축하 연출(data-mode=done)", st["stageMode"] == "done", st["stageMode"])
        await shot_el(pg, "#battleBanner", "06_checkout_done")
        await pg.wait_for_timeout(3200)
        st = await state(pg)
        chk("퇴근 후 workingNow=false · idle · '쉬는 중'",
            st["working"] is False and st["stageMode"] == "idle" and "쉬는 중" in st["chip"],
            (st["working"], st["stageMode"], st["chip"]))
        await shot_el(pg, "#battleBanner", "07_checkout_idle")

        # ═══════════════════════════════════════════════════════════
        #  C. 전투씬 — 전투창 없는 순백 무대 (중세·미래 × idle/work/done)
        # ═══════════════════════════════════════════════════════════
        def dark_band(path):
            """아래 30% 안에서 한 줄이라도 폭의 70% 이상이 어두운 행이 있는지 (전투창이 남아 있으면 True)"""
            im = _Img.open(path).convert("RGB")
            w, h = im.size
            px = im.load()
            worst = 0.0
            for y in range(int(h * 0.70), h):
                dark = 0
                for x in range(0, w, 2):
                    r, g, b = px[x, y]
                    if (r + g + b) / 3 < 90:
                        dark += 1
                worst = max(worst, dark / (w / 2))
            return worst

        for era, tag in (("medieval", "중세"), ("future", "미래")):
            await pg.evaluate("(e) => { try { pickEra(e); } catch (err) {} }", era)
            await pg.wait_for_timeout(700)
            await hide_toast(pg)
            gs = {}
            for mode in ("idle", "work", "done"):
                await pg.evaluate("(m) => { try { Battle.seek(null, m); } catch (e) {} }", mode)
                await pg.wait_for_timeout(650 if mode != "done" else 380)
                gs[mode] = await pg.evaluate(GEO_JS)
                await shot_el(pg, "#battleBanner", "1%s_%s_%s" % ("0" if era == "medieval" else "3", era, mode))
            g = gs["work"]
            shot_path = os.path.join(OUT, "1%s_%s_work.png" % ("0" if era == "medieval" else "3", era))
            chk("[%s] DOM·무대에 전투창 없음" % tag, g["dlgCount"] == 0 and st["dlgCount"] == 0, g["dlgCount"])
            chk("[%s] 무대 안에 검정 바탕 요소 없음" % tag, g["blackishChildren"] == 0, g["blackishChildren"])
            chk("[%s] 아래쪽에 전투창 같은 검은 띠가 없음" % tag, dark_band(shot_path) < 0.70, round(dark_band(shot_path), 3))
            chk("[%s] 무대·배경·카드 모두 순백(#ffffff)" % tag,
                g["sceneBg"] == "rgb(255, 255, 255)" and g["stageBg"] == "rgb(255, 255, 255)" and g["bannerBg"] == "rgb(255, 255, 255)",
                (g["sceneBg"], g["stageBg"], g["bannerBg"]))
            chk("[%s] 위쪽 상태 배지 보임" % tag, g["chipVisible"] is True and g["chipTop"] <= 12, (g["chipVisible"], g["chipTop"]))
            chk("[%s] 배지 문구 — work '근무 중 · Lv.1'" % tag, "근무 중" in g["chip"] and "Lv.1" in g["chip"], g["chip"])
            chk("[%s] 배지 문구 — idle '쉬는 중'" % tag, "쉬는 중" in gs["idle"]["chip"], gs["idle"]["chip"])
            chk("[%s] 배지 문구 — done '퇴근 완료'" % tag, "퇴근 완료" in gs["done"]["chip"], gs["done"]["chip"])
            chk("[%s] 몬스터 오른쪽(중심 62~92%%)" % tag, 62 <= g["foeCenterPct"] <= 92, g["foeCenterPct"])
            chk("[%s] 아군 왼쪽 · 몬스터와 겹치지 않음" % tag,
                g["allyLeftPct"] < 15 and g["allyRightPct"] + 4 < g["foeLeftPct"], (g["allyLeftPct"], g["allyRightPct"], g["foeLeftPct"]))
            chk("[%s] 두 캐릭터가 바닥에 닿음(붕 뜨지 않음, 여백 ≤ 14px)" % tag,
                0 <= g["ally"]["bottomGap"] <= 14 and 0 <= g["foe"]["bottomGap"] <= 14,
                (round(g["ally"]["bottomGap"], 1), round(g["foe"]["bottomGap"], 1)))
            chk("[%s] 교전·격파 연출 애니메이션 이름" % tag,
                g["foeAnim"] == "btFoeHit" and g["slashAnim"] == "btSlash" and gs["done"]["foeAnim"] == "btFoeDown",
                (g["foeAnim"], g["slashAnim"], gs["done"]["foeAnim"]))
            chk("[%s] 정지 그림(.bt-still)은 늘 숨김" % tag, g["stillDisplay"] == "none", g["stillDisplay"])

        # ═══════════════════════════════════════════════════════════
        #  D. 같은 폰 다른 아이디 대리 출석 차단
        # ═══════════════════════════════════════════════════════════
        ctxD = await ctx_new()
        await ctxD.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsD = []
        campsD = [
            {"id": "ws-d1", "name": "D현장", "date": TODAY, "dailyPay": 120000,
             "gps": {"lat": 37.2, "lng": 127.1}, "gpsRadius": 150},
            {"id": "ws-d2", "name": "D현장2", "date": TODAY, "dailyPay": 120000,
             "gps": {"lat": 37.2, "lng": 127.1}, "gpsRadius": 150},
        ]
        pgD = await boot(ctxD, seed_js(WORKER, campsD), "d", errsD)

        # A 계정 출근 (QR 경로와 같은 공통 저장 함수)
        parsedD1 = {"wsId": "ws-d1", "date": TODAY, "name": "D현장", "gps": {"lat": 37.2, "lng": 127.1, "radius": 150}, "dailyPay": 120000}
        code = await pgD.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '출근', { dist: 5, jobType: '일반직' });
            if (c === 'ok') battleAfterSave(parsed, '출근');
            return c;
        }""", parsedD1)
        await pgD.wait_for_timeout(1000)
        chk("[대리출석] A(김근무) 출근 ok", code == "ok", code)
        chk("[대리출석] 기기 기록에 A 오늘 출근 남음",
            any(m.get("d") == TODAY and str(m.get("k")) == "01028467391" for m in (await pgD.evaluate("async () => (await devInfo())['marks']"))),
            await pgD.evaluate("async () => (await devInfo())['marks']"))
        await shot_el(pgD, "#battleBanner", "20_proxy_a_work")

        # 로그아웃 → B 계정 로그인 (같은 브라우저 = 같은 기기)
        await pgD.evaluate("() => { localStorage.removeItem('king_user'); }")
        await pgD.evaluate(seed_js(OTHER))
        await pgD.reload(wait_until="load")
        await pgD.wait_for_timeout(2200)
        await pgD.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pgD.wait_for_timeout(1000)
        st = await state(pgD)
        chk("[대리출석] 기기 기록은 로그아웃 뒤에도 남아 있음",
            any(m.get("d") == TODAY and str(m.get("k")) == "01028467391" for m in (await pgD.evaluate("async () => (await devInfo())['marks']"))),
            await pgD.evaluate("async () => (await devInfo())['marks']"))
        chk("[대리출석] B 계정으로 바뀜", st["userName"] == "박다른", st["userName"])

        before = len(st["logs"])
        parsedD2 = {"wsId": "ws-d2", "date": TODAY, "name": "D현장2", "gps": {"lat": 37.2, "lng": 127.1, "radius": 150}, "dailyPay": 120000}
        code2 = await pgD.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '출근', { dist: 5, jobType: '일반직' });
            return c;
        }""", parsedD2)
        await pgD.wait_for_timeout(700)
        st = await state(pgD)
        chk("[대리출석] B 출근 시도 → proxy 차단", code2 == "proxy", code2)
        chk("[대리출석] 차단 문구가 토스트에 그대로", "이 기기에서는 오늘 다른 계정으로 이미 출근해 대리 출석이 차단됩니다." in st["toast"], st["toast"])
        chk("[대리출석] 차단되면 B의 출근 기록이 생기지 않음",
            len(st["logs"]) == before and not any(l.get("userPhone") == "01099998888" or l.get("phone") == "01099998888" for l in st["logs"]),
            (before, len(st["logs"])))
        await shot(pgD, "21_proxy_b_blocked_full")

        # 원터치(반경 안 GPS) 경로로도 막히는지 — 같은 공통 저장 함수를 지난다
        await hide_toast(pgD)
        ot = await pgD.evaluate("async () => { try { await oneTouchCheck('출근'); return (document.getElementById('oneTapState')||{}).textContent || ''; } catch (e) { return 'ERR:' + e; } }")
        await pgD.wait_for_timeout(900)
        st = await state(pgD)
        chk("[대리출석] 원터치 출근도 차단 문구", "대리 출석이 차단됩니다" in ot, ot)

        # localStorage 기록만 지워도 IndexedDB 사본으로 계속 막는지 (브라우저 데이터 일부 삭제 상황)
        await pgD.evaluate("() => { localStorage.removeItem('chulgeunon_device_marks_v1'); localStorage.removeItem('chulgeunon_device_id'); }")
        keep = await pgD.evaluate("async () => await devInfo()")
        chk("[대리출석] localStorage 기록을 지워도 IndexedDB 사본으로 유지",
            len(keep["marks"]) >= 1 and any(m.get("d") == TODAY and str(m.get("k")) == "01028467391" for m in keep["marks"]) and keep["id"].startswith("dev-"),
            keep)
        code2b = await pgD.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '출근', { dist: 5, jobType: '일반직' });
            return c;
        }""", {"wsId": "ws-d2b", "date": TODAY, "name": "D현장2b", "dailyPay": 120000})
        chk("[대리출석] localStorage 를 지운 뒤에도 B 출근 차단", code2b == "proxy", code2b)

        # 마스터 계정은 같은 기기·같은 날이어도 예외
        await pgD.evaluate("() => { localStorage.removeItem('king_user'); }")
        await pgD.evaluate(seed_js(MASTER))
        await pgD.reload(wait_until="load")
        await pgD.wait_for_timeout(2200)
        await pgD.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pgD.wait_for_timeout(1000)
        codeM = await pgD.evaluate("""async (parsed) => {
            const c = await commitAttendance(parsed, '출근', { dist: 5, jobType: '일반직' });
            return c;
        }""", {"wsId": "ws-d3", "date": TODAY, "name": "D현장3", "dailyPay": 120000})
        await pgD.wait_for_timeout(700)
        chk("[대리출석] 마스터 계정은 기기 중복 제한 예외(출근 ok)", codeM == "ok", codeM)
        chk("[대리출석] 마스터 출근은 기기 기록을 덮지 않음 (오늘 기록은 여전히 A)",
            any(m.get("d") == TODAY and str(m.get("k")) == "01028467391" for m in (await pgD.evaluate("async () => (await devInfo())['marks']"))),
            await pgD.evaluate("async () => (await devInfo())['marks']"))
        chk("[대리출석] pageerror 0", len([e for e in errsD if e.startswith("pageerror")]) == 0,
            [e for e in errsD if e.startswith("pageerror")][:3])
        await ctxD.close()

        # ═══════════════════════════════════════════════════════════
        #  E. 마스터 원클릭 테스트 — QR·얼굴·GPS 없이 버튼 한 번
        # ═══════════════════════════════════════════════════════════
        STORE["king_attendance"].clear()   # 앞 컨텍스트의 마스터 DB 행이 syncAll 로 넘어오지 않게
        ctxE = await ctx_new()
        await ctxE.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsE = []
        campsE = [{"id": "ws-e1", "name": "부산먼현장", "date": TODAY, "dailyPay": 120000,
                   "gps": {"lat": 35.0, "lng": 129.0}, "gpsRadius": 50}]
        pgE = await boot(ctxE, seed_js(MASTER, campsE), "e", errsE)
        st = await state(pgE)
        chk("[마스터] 근무자 화면에 원클릭 테스트 버튼이 보임", st["mqVisible"] is True and st["mqDisplay"] == "block",
            (st["mqDisplay"], st["mqVisible"]))
        await shot(pgE, "30_master_quick_buttons_full")

        # 먼 현장(부산, 50m 반경) — 일반 경로라면 반경 밖. 마스터는 GPS 없이 바로 기록
        await pgE.click("#masterQuickIn")
        await pgE.wait_for_timeout(1500)
        st = await state(pgE)
        today_in = [l for l in st["logs"] if l["mode"] == "출근" and l["date"] == TODAY and l["wsId"] == "ws-e1"]
        chk("[마스터] ⚡ 테스트 출근 한 번 → 오늘 현장에 출근 기록", len(today_in) == 1, st["logs"][:2])
        chk("[마스터] GPS 반경 밖인데도 저장(반경 검사 건너뜀)", bool(today_in) and today_in[0]["distText"] == "",
            today_in[:1])
        chk("[마스터] 출근 직후 달리기(data-mode=work)", st["stageMode"] == "work" and st["working"] is True,
            (st["stageMode"], st["working"]))
        chk("[마스터] 안내문에 '마스터 테스트 출근 완료'", "마스터 테스트" in await pgE.evaluate("() => (document.getElementById('oneTapState')||{}).textContent || ''"),
            await pgE.evaluate("() => (document.getElementById('oneTapState')||{}).textContent"))
        await shot_el(pgE, "#battleBanner", "31_master_quick_work")

        # 전투씬(중세)에서도 그대로
        await pgE.evaluate("() => { try { pickEra('medieval'); } catch (e) {} }")
        await pgE.wait_for_timeout(900)
        await hide_toast(pgE)
        st = await state(pgE)
        chk("[마스터] 중세 전투씬에서도 근무 중 유지·전투창 없음",
            st["working"] is True and st["dlgCount"] == 0 and "근무 중" in st["chip"], (st["working"], st["dlgCount"], st["chip"]))
        await shot_el(pgE, "#battleBanner", "32_master_medieval_work")

        # ⚡ 테스트 퇴근 → 축하 연출 → 쉬는 중
        await pgE.click("#masterQuickOut")
        await pgE.wait_for_timeout(900)
        st = await state(pgE)
        chk("[마스터] ⚡ 테스트 퇴근 → 퇴근 기록", any(l["mode"] == "퇴근" and l["date"] == TODAY and l["wsId"] == "ws-e1" for l in st["logs"]),
            st["logs"][:2])
        chk("[마스터] 퇴근 축하 연출(data-mode=done)", st["stageMode"] == "done", st["stageMode"])
        await shot_el(pgE, "#battleBanner", "33_master_quick_done")
        await pgE.wait_for_timeout(3300)
        st = await state(pgE)
        chk("[마스터] 축하 뒤 쉬는 중으로 복귀", st["working"] is False and st["stageMode"] == "idle",
            (st["working"], st["stageMode"]))

        # 오늘 현장이 하나도 없으면 마스터 전용 테스트 현장으로
        await pgE.evaluate("() => { localStorage.setItem('king_workspaces', '[]'); }")
        await pgE.reload(wait_until="load")
        await pgE.wait_for_timeout(2200)
        await pgE.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pgE.wait_for_timeout(1000)
        await pgE.click("#masterQuickIn")
        await pgE.wait_for_timeout(1400)
        st = await state(pgE)
        mt = [l for l in st["logs"] if l["mode"] == "출근" and str(l.get("wsId", "")).startswith("MASTER-TEST-")]
        chk("[마스터] 오늘 현장 없음 → MASTER-TEST-YYYYMMDD 현장으로 출근",
            len(mt) == 1 and mt[0]["wsId"] == "MASTER-TEST-" + TODAY.replace("-", ""), st["logs"][:2])
        chk("[마스터] 테스트 현장 출근도 달리기 연출", st["stageMode"] == "work", st["stageMode"])
        await shot_el(pgE, "#battleBanner", "34_master_testcamp_work")

        # 같은 버튼을 또 눌러도 기록이 늘지 않고 연출만 다시 (반복 테스트)
        n_before = len(st["logs"])
        await pgE.click("#masterQuickIn")
        await pgE.wait_for_timeout(1200)
        st = await state(pgE)
        chk("[마스터] 같은 테스트 출근 반복 → 기록은 그대로, 연출만 재생", len(st["logs"]) == n_before and st["stageMode"] == "work",
            (n_before, len(st["logs"]), st["stageMode"]))

        chk("[마스터] pageerror 0", len([e for e in errsE if e.startswith("pageerror")]) == 0,
            [e for e in errsE if e.startswith("pageerror")][:3])

        # ═══════════════════════════════════════════════════════════
        #  F. 일반 사용자에게는 마스터 경로가 열리지 않는다
        # ═══════════════════════════════════════════════════════════
        ctxF = await ctx_new()
        await ctxF.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errsF = []
        pgF = await boot(ctxF, seed_js(OTHER, campsE), "f", errsF)
        st = await state(pgF)
        chk("[일반] 마스터 테스트 버튼 숨김", st["mqVisible"] is False and (st["mqDisplay"] in ("none", None)),
            (st["mqDisplay"], st["mqVisible"]))
        n0 = len(st["logs"])
        denied = await pgF.evaluate("async () => await masterQuickCheck('출근')")
        await pgF.wait_for_timeout(600)
        st = await state(pgF)
        chk("[일반] masterQuickCheck 직접 호출 → denied", denied == "denied", denied)
        chk("[일반] 마스터 경로로 기록이 생기지 않음", len(st["logs"]) == n0, (n0, len(st["logs"])))
        chk("[일반] '대표님(마스터) 계정에서만' 안내", "마스터" in st["toast"], st["toast"])
        chk("[일반] 마스터 버튼을 강제로 보여도 눌러도 기록 없음",
            await pgF.evaluate("""async () => {
                const el = document.getElementById('masterQuick');
                if (el) el.style.display = 'block';
                const b = document.getElementById('masterQuickIn');
                if (b) b.click();
                await new Promise(r => setTimeout(r, 700));
                return JSON.parse(localStorage.getItem('king_logs') || '[]').length;
            }""") == n0)
        await shot(pgF, "40_normal_no_master_full")

        # 화면 · 오류
        st = await state(pgF)
        chk("가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        chk("[일반] pageerror 0", len([e for e in errsF if e.startswith("pageerror")]) == 0,
            [e for e in errsF if e.startswith("pageerror")][:3])
        await ctxF.close()

        RESULT["pageerrors"] = errsA[:12]
        chk("pageerror 0 (메인 컨텍스트)", len([e for e in errsA if e.startswith("pageerror")]) == 0,
            [e for e in errsA if e.startswith("pageerror")][:3])
        await ctxA.close()
        await br.close()

    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    RESULT["summary"] = {"total": len(RESULT["checks"]), "failed": fails}
    with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    print("\n=== SUMMARY:", len(RESULT["checks"]), "checks /", len(fails), "failed ===", flush=True)
    for k in fails:
        print("  FAILED:", k, RESULT["checks"][k]["detail"], flush=True)


asyncio.run(main())

"""v1.9.14 검증 — 중세 몬스터 4종(기존 슬라임 + 날개 슬라임·선인장·버섯) 전투씬.

  대표님 지시 (2026-12-14 02:0x)
    "중세 몬스터 3종 추가" — 보낸 시안 3장의 오른쪽 몬스터만 투명 PNG로 오려
    중세 모드 몬스터 풀에 기존 슬라임과 함께 넣고 v1.9.14 로 배포.

  검사
    A. 버전 v1.9.14 / build 1.9.14-…
    B. 중세 몬스터 풀 4종 · 그림 4장 모두 로드(naturalWidth>0) · 404 없음
    C. 중세 무대에 선 몬스터가 4종 중 하나이고, 가만히 있는 동안(3초) 바뀌지 않는다
    D. ⚡ 테스트 출근 → 근무 중 배지 유지 + 몬스터가 다음 마리로 바뀐다
    E. 미래 모드는 그대로(회귀 없음)
    F. 네 마리 각각의 배너 스크린샷 (360px)

  사용:  python3 _test_v1914.py [base_url] [out_dir]
    예)  python3 _test_v1914.py local /workspace/downloads/chulgeunon-v1914/_local
         python3 _test_v1914.py https://kazu6700-crypto.github.io/king/ /workspace/downloads/chulgeunon-v1914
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
    PORT = 8934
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
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v1914"

RESULT = {"base": BASE, "checks": {}, "shots": [], "http": [], "foes": []}
STORE = {"king_users": {}, "king_workspaces": {}, "king_attendance": {}}

MASTER = {"name": "유용호", "phone": "01067001331", "role": "worker", "gender": "M",
          "workerType": "일반직", "nationality": "KR", "birthDate": "1983-09-18", "birth6": "830918"}
FOES = ["foe-medieval.png", "foe-medieval-bat.png", "foe-medieval-cactus.png", "foe-medieval-mushroom.png"]


def chk(name, ok, detail=None):
    RESULT["checks"][name] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name + ((" · " + str(detail)) if detail is not None else ""), flush=True)


async def shot_el(pg, sel, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    try:
        await pg.locator(sel).screenshot(path=path)
        RESULT["shots"].append(path)
    except Exception as e:
        print("shot_el fail", sel, e, flush=True)
    return path


async def shot(pg, name, full=False):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    await pg.screenshot(path=path, full_page=full)
    RESULT["shots"].append(path)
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
    const foe = q('#btFoe');
    const ally = q('#btAlly');
    const stage = q('#btStage');
    const box = el => { if (!el) return null; const r = el.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; };
    return {
        ver: txt('.intro-ver').trim(),
        build: window.APP_BUILD,
        era: (window.Battle && Battle.state) ? Battle.state.era : null,
        foes: (window.Battle && Battle.foes) ? Battle.foes('medieval') : null,
        foeNow: (window.Battle && Battle.foeNow) ? Battle.foeNow() : null,
        foeSrc: foe ? (foe.getAttribute('src') || '') : '',
        foeData: foe ? (foe.getAttribute('data-foe') || '') : '',
        foeW: foe ? foe.naturalWidth : 0,
        foeH: foe ? foe.naturalHeight : 0,
        foeBox: box(foe),
        allySrc: ally ? (ally.getAttribute('src') || '') : '',
        allyW: ally ? ally.naturalWidth : 0,
        allyBox: box(ally),
        sceneBox: box(q('#btScene')),
        stageMode: stage ? stage.getAttribute('data-mode') : null,
        chip: txt('#btChip'),
        eraArtVer: (window.Battle && Battle.eraArtVer) || null,
        overflowX: document.documentElement.scrollWidth
    };
}"""


def table_of(url):
    p = urlparse(url).path
    for tb in ("king_attendance", "king_workspaces", "king_users"):
        if "/" + tb in p:
            return tb
    return None


def match_row(row, url):
    qs = parse_qs(urlparse(url).query)
    for k, v in qs.items():
        if k in ("select", "on_conflict", "order", "limit") or not v:
            continue
        cond = v[0]
        if cond.startswith("eq.") and str(row.get(k)) != cond[3:]:
            return False
        if cond.startswith("in.(") and str(row.get(k)) not in cond[4:].rstrip(")").split(","):
            return False
    return True


async def main():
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
                payload = []
                try:
                    data = json.loads(body)
                    for r in (data if isinstance(data, list) else [data]):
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
                rows = [dict(r) for r in STORE[tb].values() if match_row(r, url)]
                return await route.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(rows, ensure_ascii=False))
            return await route.fulfill(status=200, content_type="application/json", body="[]")

        ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR", device_scale_factor=2)
        await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", supabase)
        errs, http = [], []
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)

        def on_resp(r):
            if "/brand/" in r.url:
                http.append((r.status, r.url.split("/king-repo/")[-1] if "/king-repo/" in r.url else r.url))
        pg.on("response", on_resp)

        await pg.goto(BASE + "index.html?t=1914", wait_until="load")
        await pg.wait_for_timeout(1200)
        await pg.evaluate(seed_js(MASTER, [], []))
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(1800)
        await pg.wait_for_function("() => !!window.Battle && !!document.getElementById('btFoe')")

        st = await pg.evaluate(STATE_JS)
        chk("A. 버전 v1.9.14 / build 1.9.14-…",
            st["ver"] == "v1.9.14" and str(st["build"]).startswith("1.9.14"), (st["ver"], st["build"]))
        chk("B. 중세 몬스터 풀 4종", st["foes"] == FOES, st["foes"])
        chk("B. 시대 그림 캐시 키 eraArtVer=1914", st["eraArtVer"] == 1914, st["eraArtVer"])

        # ── 중세 모드로 ─────────────────────────────────────────────
        await pg.evaluate("() => { try { pickEra('medieval'); } catch (e) { document.documentElement.setAttribute('data-era','medieval'); Battle.setEra('medieval'); } }")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1200)
        st = await pg.evaluate(STATE_JS)
        chk("C. 중세 무대: era=medieval", st["era"] == "medieval", st["era"])
        chk("C. 몬스터가 4종 중 하나", st["foeNow"] in FOES, st["foeNow"])
        chk("C. 몬스터 그림 로드(naturalWidth>0)", st["foeW"] > 0 and st["foeH"] > 0, (st["foeW"], st["foeH"]))
        chk("C. 몬스터 주소에 v=1914", "v=1914" in st["foeSrc"], st["foeSrc"])
        chk("C. 배지 '쉬는 중'", "쉬는 중" in st["chip"], st["chip"])
        first = st["foeNow"]

        # 3초 동안 그대로인지 (1초마다 갈아끼우면 몬스터가 떨려 보인다)
        seq = []
        for _ in range(6):
            await pg.wait_for_timeout(500)
            s2 = await pg.evaluate(STATE_JS)
            seq.append(s2["foeNow"])
        chk("C. 가만히 있는 동안 몬스터 고정(3초)", len(set(seq)) == 1 and seq[0] == first, seq)

        # 4장 모두 실제로 받아지는지 (미리 받기 + 직접 확인)
        loads = await pg.evaluate("""(list) => Promise.all(list.map(f => new Promise(res => {
            const im = new Image();
            im.onload = () => res({ f, w: im.naturalWidth, h: im.naturalHeight });
            im.onerror = () => res({ f, w: 0, h: 0 });
            im.src = Battle.eraArtBase + f + '?v=' + Battle.eraArtVer;
        })))""", FOES)
        chk("B. 4장 모두 로드", all(x["w"] > 0 for x in loads), loads)
        RESULT["foes"] = loads
        bad = [h for h in http if h[0] >= 400]
        chk("B. brand/ 404 없음", not bad, bad[:6])
        got = {h[1].split("?")[0] for h in http if "brand/battle/" in h[1]}
        for f in FOES:
            chk("B. 받은 파일 " + f, any(f in g for g in got), sorted(got))

        # 네 마리 각각 배너 스크린샷 (쉬는 중)
        for f in FOES:
            tag = f.replace("foe-medieval", "").replace(".png", "").strip("-") or "slime"
            await pg.evaluate("(f) => { Battle.setFoe(f); Battle.seek('idle'); }", f)
            await pg.wait_for_timeout(700)
            s3 = await pg.evaluate(STATE_JS)
            chk("F. %s 표시" % tag, s3["foeNow"] == f and s3["foeW"] > 0,
                (s3["foeNow"], s3["foeW"], s3["foeBox"]))
            await shot_el(pg, "#battleBanner", "14_banner_idle_" + tag)

        # ── D. 출근 → 근무 중 · 몬스터 교체 ───────────────────────────
        await pg.evaluate("() => Battle.setFoe(%s)" % json.dumps(first))
        await pg.wait_for_timeout(300)
        await pg.evaluate("() => Battle.seek('idle')")
        await pg.wait_for_timeout(300)
        await pg.click("#masterQuickIn")
        await pg.wait_for_timeout(1300)
        st = await pg.evaluate(STATE_JS)
        chk("D. ⚡ 테스트 출근 → 근무 중", st["stageMode"] == "work" and "근무 중" in st["chip"],
            (st["stageMode"], st["chip"]))
        after = st["foeNow"]
        chk("D. 출근하면 몬스터가 다음 마리로 (같은 마리 아님)", after != first and after in FOES, (first, after))
        chk("D. 새 몬스터 그림 로드", st["foeW"] > 0, (st["foeW"], st["foeH"]))
        await shot_el(pg, "#battleBanner", "14_banner_work_" + after.replace("foe-medieval", "").replace(".png", "").strip("-"))
        await pg.wait_for_timeout(2600)
        st = await pg.evaluate(STATE_JS)
        chk("D. 4초 뒤에도 근무 중 · 같은 몬스터", st["stageMode"] == "work" and st["foeNow"] == after,
            (st["stageMode"], st["foeNow"]))

        # 무대 배치: 아군·몬스터가 서로 겹치지 않고 무대 안에 있다
        sb, ab, fb = st["sceneBox"], st["allyBox"], st["foeBox"]
        chk("F. 몬스터가 무대 오른쪽 절반", fb and sb and fb[0] > sb[0] + sb[2] * 0.4, (fb, sb))
        chk("F. 아군·몬스터 가로로 겹치지 않음", ab and fb and ab[0] + ab[2] <= fb[0] + 2, (ab, fb))
        chk("F. 몬스터 오른쪽이 무대 밖으로 안 나감", fb and sb and fb[0] + fb[2] <= sb[0] + sb[2] + 1, (fb, sb))
        chk("F. 가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        await shot(pg, "14_home_medieval_work", full=True)

        # ── E. 미래 모드 회귀 ────────────────────────────────────────
        await pg.click("#masterQuickOut")
        await pg.wait_for_timeout(3400)
        await pg.evaluate("() => { try { pickEra('future'); } catch (e) { Battle.setEra('future'); } }")
        await pg.wait_for_timeout(1500)
        st = await pg.evaluate(STATE_JS)
        chk("E. 미래: era=future", st["era"] == "future", st["era"])
        chk("E. 미래: 몬스터 foe-future.png 로드", "foe-future.png" in st["foeSrc"] and st["foeW"] > 0,
            (st["foeSrc"], st["foeW"]))
        chk("E. 미래: 배지 '쉬는 중'", "쉬는 중" in st["chip"], st["chip"])
        await shot_el(pg, "#battleBanner", "14_banner_future_idle")
        # 중세로 되돌아오면 다시 4종 중 하나
        await pg.evaluate("() => { try { pickEra('medieval'); } catch (e) { Battle.setEra('medieval'); } }")
        await pg.wait_for_timeout(1400)
        st = await pg.evaluate(STATE_JS)
        chk("E. 미래→중세 복귀: 4종 중 하나 · 로드", st["foeNow"] in FOES and st["foeW"] > 0,
            (st["foeNow"], st["foeW"]))

        chk("Z. pageerror 0", len([e for e in errs if e.startswith("pageerror")]) == 0,
            [e for e in errs if e.startswith("pageerror")][:3])

        await ctx.close()
        await br.close()

    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    RESULT["summary"] = {"total": len(RESULT["checks"]), "failed": fails}
    with open(os.path.join(OUT, "result-v1914.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    print("\n=== SUMMARY:", len(RESULT["checks"]), "checks /", len(fails), "failed ===", flush=True)
    for k in fails:
        print("  FAILED:", k, RESULT["checks"][k]["detail"], flush=True)


asyncio.run(main())

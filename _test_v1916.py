"""v1.9.16 검증 — 미래 모드 '쉬는 중' 일러스트(남/여) + 메카 보스 3종(총 4종).

  대표님 지시 (2026-12-14 02:4x)
    "미래 모드도 쉬는 중에는 일상복 쉬는 모습(남/여) 보여 주고,
     근무 중에는 메카 보스 3종을 순백 무대에 세워 줘 (순백이 낫지)"
    → v1.9.16.

  검사
    A. 버전 v1.9.16 / build 1.9.16-… · 시대 그림 캐시 키 1916 · 미래 보스 4종 목록
    B. 미래 + 쉬는 중(남): 메카·아군 숨김 · rest-future-m.jpg 로드·무대 가득 · 배지 '쉬는 중'
    C. 3.5초 뒤에도 그대로 (메카가 다시 튀어나오지 않는다)
    D. 미래 + 쉬는 중(여): rest-future-f.jpg 로드 · 성별 바꾸면 그 자리에서 교체
    E. 미래 + 출근 → 쉬는 일러스트 사라지고 순백 무대 + 아군 + 메카 4종 중 1종
    F. 다시 출근할 때마다 다음 보스로 교체 (4종 전부 로드 확인)
    G. 미래 + 퇴근 → 3.4초 뒤 다시 쉬는 일러스트
    H. 중세 회귀 없음 (rest-medieval-* 그대로 · 몬스터 4종)
    I. 360px 가로 스크롤 없음 · brand/ 404 없음 · pageerror 0
    P. '현재' 모드 회귀 없음 (마스코트 rest-*.webp 그대로)

  사용:  python3 _test_v1916.py [base_url] [out_dir]
    예)  python3 _test_v1916.py local /workspace/downloads/chulgeunon-v1916/_local
         python3 _test_v1916.py https://kazu6700-crypto.github.io/king/ /workspace/downloads/chulgeunon-v1916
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
    PORT = 8947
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
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/chulgeunon-v1916"

RESULT = {"base": BASE, "checks": {}, "shots": [], "http": []}
STORE = {"king_users": {}, "king_workspaces": {}, "king_attendance": {}}

MASTER = {"name": "유용호", "phone": "01067001331", "role": "worker", "gender": "M",
          "workerType": "일반직", "nationality": "KR", "birthDate": "1983-09-18", "birth6": "830918"}
FOES_F = ["foe-future.png", "foe-future-mecha1.png", "foe-future-mecha2.png", "foe-future-mecha3.png"]
FOES_M = ["foe-medieval.png", "foe-medieval-bat.png", "foe-medieval-cactus.png", "foe-medieval-mushroom.png"]
REST_F = {"M": "rest-future-m.jpg", "F": "rest-future-f.jpg"}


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
    const vis = el => { if (!el) return false; const cs = getComputedStyle(el); return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05; };
    const box = el => { if (!el) return null; const r = el.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; };
    const foe = q('#btFoe'), ally = q('#btAlly'), rest = q('#btRestArt'), stage = q('#btStage');
    return {
        ver: txt('.intro-ver').trim(),
        build: window.APP_BUILD,
        era: (window.Battle && Battle.state) ? Battle.state.era : null,
        eraArtVer: (window.Battle && Battle.eraArtVer) || null,
        foesF: (window.Battle && Battle.foes) ? Battle.foes('future') : null,
        foesM: (window.Battle && Battle.foes) ? Battle.foes('medieval') : null,
        foeNow: (window.Battle && Battle.foeNow) ? Battle.foeNow() : null,
        foeSrc: foe ? (foe.getAttribute('src') || '') : '',
        restNow: (window.Battle && Battle.restNow) ? Battle.restNow() : null,
        genderNow: (window.Battle && Battle.genderNow) ? Battle.genderNow() : null,
        restSrc: rest ? (rest.getAttribute('src') || '') : '',
        restW: rest ? rest.naturalWidth : 0,
        restH: rest ? rest.naturalHeight : 0,
        restVis: vis(rest), restBox: box(rest),
        foeVis: vis(foe), foeBox: box(foe), foeW: foe ? foe.naturalWidth : 0,
        allyVis: vis(ally), allyBox: box(ally), allyW: ally ? ally.naturalWidth : 0,
        allySrc: ally ? (ally.getAttribute('src') || '') : '',
        stageBox: box(stage), stageMode: stage ? stage.getAttribute('data-mode') : null,
        bannerEra: q('#battleBanner') ? q('#battleBanner').getAttribute('data-era') : null,
        chip: txt('#btChip'),
        chipBox: box(q('#btChip')),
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
                payload = []
                try:
                    data = json.loads(req.post_data)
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

        await pg.goto(BASE + "index.html?t=1916", wait_until="load")
        await pg.wait_for_timeout(1200)
        await pg.evaluate(seed_js(MASTER, [], []))
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(1800)
        await pg.wait_for_function("() => !!window.Battle && !!document.getElementById('btRestArt')")

        st = await pg.evaluate(STATE_JS)
        chk("A. 버전 v1.9.16 / build 1.9.16-…",
            st["ver"] == "v1.9.16" and str(st["build"]).startswith("1.9.16"), (st["ver"], st["build"]))
        chk("A. 시대 그림 캐시 키 eraArtVer=1916", st["eraArtVer"] == 1916, st["eraArtVer"])
        chk("A. 미래 보스 4종 목록", st["foesF"] == FOES_F, st["foesF"])
        chk("A. 중세 몬스터 4종 그대로", st["foesM"] == FOES_M, st["foesM"])

        # ── 미래 모드로 ─────────────────────────────────────────────
        await pg.evaluate("() => { try { pickEra('future'); } catch (e) { document.documentElement.setAttribute('data-era','future'); Battle.setEra('future'); } }")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1400)
        st = await pg.evaluate(STATE_JS)
        chk("B. 미래 + 쉬는 중: era=future", st["era"] == "future" and st["bannerEra"] == "future", (st["era"], st["bannerEra"]))
        chk("B. 쉬는 중 모드", st["stageMode"] == "idle", st["stageMode"])
        chk("B. 남자 성별", st["genderNow"] == "M", st["genderNow"])
        chk("B. 남자 쉬는 일러스트 등록(restNow)", st["restNow"] == REST_F["M"], st["restNow"])
        chk("B. 쉬는 일러스트 표시", st["restVis"], (st["restVis"], st["restSrc"]))
        chk("B. 쉬는 일러스트 로드", st["restW"] > 0 and st["restH"] > 0, (st["restW"], st["restH"]))
        chk("B. 쉬는 일러스트 주소 v=1916", "v=1916" in st["restSrc"], st["restSrc"])
        chk("B. 메카 보스 숨김", not st["foeVis"], (st["foeVis"], st["foeBox"]))
        chk("B. 어깨 너머 아군 숨김", not st["allyVis"], (st["allyVis"], st["allyBox"]))
        chk("B. 배지 '쉬는 중'", "쉬는 중" in st["chip"], st["chip"])
        sb, rb = st["stageBox"], st["restBox"]
        chk("B. 일러스트가 무대를 가득 채움", rb and sb and rb[0] <= sb[0] + 1 and rb[1] <= sb[1] + 1
            and rb[0] + rb[2] >= sb[0] + sb[2] - 1 and rb[1] + rb[3] >= sb[1] + sb[3] - 1, (rb, sb))
        chk("B. 배지가 일러스트 위(가독)",
            st["chipBox"] and rb and st["chipBox"][1] >= rb[1] and st["chipBox"][1] < rb[1] + rb[3] * 0.4,
            (st["chipBox"], rb))
        await shot_el(pg, "#battleBanner", "16_banner_idle_future_m")
        await shot(pg, "16_home_future_idle_m", full=True)

        # ── C. 3.5초 뒤에도 그대로 ───────────────────────────────────
        seq = []
        for _ in range(7):
            await pg.wait_for_timeout(500)
            s2 = await pg.evaluate(STATE_JS)
            seq.append((s2["stageMode"], s2["restVis"], s2["foeVis"], s2["allyVis"]))
        chk("C. 3.5초 뒤에도 쉬는 일러스트 · 메카 없음",
            all(x == ("idle", True, False, False) for x in seq), seq)

        # ── D. 여자 쉬는 일러스트 ────────────────────────────────────
        await pg.evaluate("() => { const u = JSON.parse(localStorage.getItem('king_user')); u.gender='F'; localStorage.setItem('king_user', JSON.stringify(u)); Battle.refresh(); }")
        await pg.wait_for_timeout(900)
        st = await pg.evaluate(STATE_JS)
        chk("D. 성별 F 로 바꾸면 그 자리에서 여자 일러스트",
            st["restNow"] == REST_F["F"] and REST_F["F"] in st["restSrc"], (st["restNow"], st["restSrc"]))
        chk("D. 여자 일러스트 로드", st["restW"] > 0, (st["restW"], st["restH"]))
        chk("D. 여자도 메카 숨김", not st["foeVis"] and not st["allyVis"], (st["foeVis"], st["allyVis"]))
        await shot_el(pg, "#battleBanner", "16_banner_idle_future_f")
        await shot(pg, "16_home_future_idle_f", full=True)

        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(1800)
        await pg.evaluate("() => { try { openRole('worker'); } catch (e) {} }")
        await pg.wait_for_timeout(1000)
        st = await pg.evaluate(STATE_JS)
        chk("D. 새로고침 후 여자 일러스트 유지", st["restNow"] == REST_F["F"] and st["restVis"] and st["restW"] > 0,
            (st["restNow"], st["restVis"], st["restW"]))
        chk("D. 새로고침 후 메카 숨김", not st["foeVis"] and not st["allyVis"], (st["foeVis"], st["allyVis"]))

        # ── E. 출근 → 메카 전투씬 ──────────────────────────────────
        before = st["foeNow"]
        await pg.click("#masterQuickIn")
        await pg.wait_for_timeout(1300)
        st = await pg.evaluate(STATE_JS)
        chk("E. 출근 → 근무 중", st["stageMode"] == "work" and "근무 중" in st["chip"], (st["stageMode"], st["chip"]))
        chk("E. 쉬는 일러스트 사라짐", not st["restVis"], (st["restVis"], st["restBox"]))
        chk("E. 메카 보스 보임 · 4종 중 하나", st["foeVis"] and st["foeNow"] in FOES_F and st["foeW"] > 0,
            (st["foeVis"], st["foeNow"], st["foeW"]))
        chk("E. 메카 그림 주소 v=1916", "v=1916" in st["foeSrc"], st["foeSrc"])
        chk("E. 어깨 너머 아군 보임(여자 벌)", st["allyVis"] and "ally-future-f" in st["allySrc"], st["allySrc"])
        sb, fb, ab = st["stageBox"], st["foeBox"], st["allyBox"]
        chk("E. 메카 무대 오른쪽", fb and sb and fb[0] > sb[0] + sb[2] * 0.4, (fb, sb))
        chk("E. 아군·메카 안 겹침", ab and fb and ab[0] + ab[2] <= fb[0] + 2, (ab, fb))
        await shot_el(pg, "#battleBanner", "16_banner_work_future_f_during_popup")
        # 완료 알림(2.5초)이 사라지고 연출이 시작된 뒤의 깨끗한 화면
        await pg.wait_for_function("() => !document.getElementById('cdBg')", timeout=6000)
        await pg.wait_for_timeout(900)
        st = await pg.evaluate(STATE_JS)
        chk("E. 알림이 사라진 뒤에도 근무 중 · 메카 보임",
            st["stageMode"] == "work" and st["foeVis"] and not st["restVis"],
            (st["stageMode"], st["foeVis"], st["restVis"]))
        await shot_el(pg, "#battleBanner", "16_banner_work_future_f")
        await shot(pg, "16_home_future_work_f", full=True)
        await pg.wait_for_timeout(2600)
        st = await pg.evaluate(STATE_JS)
        chk("E. 4초 뒤에도 근무 중 · 메카 유지", st["stageMode"] == "work" and not st["restVis"] and st["foeVis"],
            (st["stageMode"], st["restVis"], st["foeVis"]))
        foe1 = st["foeNow"]

        # ── F. 출근할 때마다 다음 보스 ──────────────────────────────
        await pg.click("#masterQuickOut")
        await pg.wait_for_timeout(3420)
        st = await pg.evaluate(STATE_JS)
        chk("F/G. 퇴근 3.4초 뒤 쉬는 일러스트 복귀", st["stageMode"] == "idle" and st["restVis"] and not st["foeVis"],
            (st["stageMode"], st["restVis"], st["foeVis"]))
        chk("F/G. 복귀한 일러스트도 여자 벌", st["restNow"] == REST_F["F"] and st["restW"] > 0, (st["restNow"], st["restW"]))
        await shot_el(pg, "#battleBanner", "16_banner_idle_future_f_after_out")

        await pg.click("#masterQuickIn")
        await pg.wait_for_timeout(1300)
        st = await pg.evaluate(STATE_JS)
        foe2 = st["foeNow"]
        chk("F. 다시 출근하면 다음 보스로 교체", foe2 != foe1 and foe2 in FOES_F, (foe1, foe2))
        await pg.wait_for_function("() => !document.getElementById('cdBg')", timeout=6000)
        await pg.wait_for_timeout(900)
        await shot_el(pg, "#battleBanner", "16_banner_work_future_f_next")
        await pg.click("#masterQuickOut")
        await pg.wait_for_function("() => !document.getElementById('cdBg')", timeout=6000)
        await pg.wait_for_timeout(3400)

        # 4종 모두 실제로 받아지는지 (setFoe 로 하나씩)
        loaded = {}
        for f in FOES_F:
            await pg.evaluate("(f) => { Battle.setFoe(f); }", f)
            await pg.wait_for_timeout(450)
            s3 = await pg.evaluate(STATE_JS)
            loaded[f] = (s3["foeVis"], s3["foeW"], s3["foeSrc"])
        chk("F. 메카 4종 모두 로드(naturalWidth>0)",
            all(v[1] > 0 and f in v[2] for f, v in loaded.items()), loaded)

        # 순백 무대 확인 — 배너 배경이 흰색인지
        bg = await pg.evaluate("() => { const s = document.querySelector('#btScene'); return s ? getComputedStyle(s).backgroundColor : ''; }")
        chk("F. 메카 무대 배경 순백", bg.replace(" ", "") in ("rgb(255,255,255)", "rgba(0,0,0,0)"), bg)

        # ── H. 중세 회귀 없음 ──────────────────────────────────────
        await pg.evaluate("() => { try { pickEra('medieval'); } catch (e) { Battle.setEra('medieval'); } }")
        await pg.wait_for_timeout(1400)
        st = await pg.evaluate(STATE_JS)
        chk("H. 중세 복귀: 다시 중세 쉬는 일러스트", st["era"] == "medieval" and st["restVis"] and not st["foeVis"]
            and "rest-medieval-f.jpg" == st["restNow"], (st["era"], st["restNow"], st["restVis"]))
        chk("H. 중세 몬스터 4종 그대로", st["foesM"] == FOES_M, st["foesM"])
        chk("H. 가로 스크롤 없음(360px)", st["overflowX"] <= 360, st["overflowX"])
        await shot_el(pg, "#battleBanner", "16_banner_idle_medieval_f")

        # 남자로 되돌려 미래 남자 화면 한 장 더
        await pg.evaluate("() => { const u = JSON.parse(localStorage.getItem('king_user')); u.gender='M'; localStorage.setItem('king_user', JSON.stringify(u)); Battle.refresh(); }")
        await pg.wait_for_timeout(700)
        await pg.evaluate("() => { try { pickEra('future'); } catch (e) { Battle.setEra('future'); } }")
        await pg.wait_for_timeout(1200)
        st = await pg.evaluate(STATE_JS)
        chk("H. 미래 남자 쉬는 일러스트 재확인", st["restNow"] == REST_F["M"] and st["restVis"], (st["restNow"], st["restVis"]))
        await shot_el(pg, "#battleBanner", "16_banner_idle_future_m_again")

        # ── P. '현재' 모드 회귀 ─────────────────────────────────────
        await pg.evaluate("() => { try { pickEra('present'); } catch (e) { Battle.setEra('present'); } }")
        await pg.wait_for_timeout(1400)
        pp = await pg.evaluate("""() => {
            const rest = document.querySelector('#btRest'), run = document.querySelector('#btRun'), art = document.querySelector('#btRestArt');
            const vis = el => { if (!el) return false; const cs = getComputedStyle(el); return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05; };
            return { era: Battle.state.era, mode: document.querySelector('#btStage').getAttribute('data-mode'),
                     mascotVis: vis(rest), mascotW: rest ? rest.naturalWidth : 0,
                     mascotSrc: rest ? (rest.getAttribute('src') || '') : '',
                     runVis: vis(run), artVis: vis(art) };
        }""")
        chk("P. 현재 모드: era=present · 쉬는 중", pp["era"] == "present" and pp["mode"] == "idle", (pp["era"], pp["mode"]))
        chk("P. 현재 모드: 마스코트 rest-m.webp 보임 · 로드",
            pp["mascotVis"] and "rest-m.webp" in pp["mascotSrc"] and pp["mascotW"] > 0,
            (pp["mascotVis"], pp["mascotSrc"], pp["mascotW"]))
        chk("P. 현재 모드: 쉬는 일러스트 숨김", not pp["artVis"], pp["artVis"])
        await shot_el(pg, "#battleBanner", "16_banner_present_idle")

        # 412px·480px 가로 스크롤 (미래 쉬는 중)
        for w in (412, 480):
            await pg.set_viewport_size({"width": w, "height": 860})
            await pg.evaluate("() => { try { pickEra('future'); } catch (e) { Battle.setEra('future'); } }")
            await pg.wait_for_timeout(900)
            s4 = await pg.evaluate(STATE_JS)
            chk("I. %dpx 가로 스크롤 없음 · 일러스트 표시" % w,
                s4["overflowX"] <= w and s4["restVis"], (s4["overflowX"], s4["restVis"]))
            await shot_el(pg, "#battleBanner", "16_banner_idle_future_%dpx" % w)
        await pg.set_viewport_size({"width": 360, "height": 780})

        bad = [h for h in http if h[0] >= 400]
        chk("I. brand/ 404 없음", not bad, bad[:6])
        got = {h[1].split("?")[0] for h in http if "brand/battle/" in h[1]}
        for f in [REST_F["M"], REST_F["F"]] + FOES_F:
            chk("I. 받은 파일 " + f, any(f in g for g in got), sorted(got)[:10])
        chk("I. pageerror 0", len([e for e in errs if e.startswith("pageerror")]) == 0,
            [e for e in errs if e.startswith("pageerror")][:3])

        await ctx.close()
        await br.close()

    fails = [k for k, v in RESULT["checks"].items() if not v["ok"]]
    RESULT["summary"] = {"total": len(RESULT["checks"]), "failed": fails}
    with open(os.path.join(OUT, "result-v1916.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=2)
    print("\n=== SUMMARY:", len(RESULT["checks"]), "checks /", len(fails), "failed ===", flush=True)
    for k in fails:
        print("  FAILED:", k, RESULT["checks"][k]["detail"], flush=True)


asyncio.run(main())

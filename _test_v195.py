"""v1.9.5 검증 — 👤 마이페이지 (360x780 · DSF 3)
  1) 로그인 후 홈 헤더에 [👤 마이페이지] 가 보이고, 비로그인에는 숨는다
  2) 내 정보 수정: 이름/휴대폰/생년월일/국적/이력/주업무 저장 → localStorage + king_users(profile) 반영
  3) 휴대폰·이름 검사(가짜 번호 4연속·2자리 반복·아무 이름) 가 마이페이지에서도 막힌다
  4) 서비스 Q&A 아코디언이 열린다
  5) 문의·건의 접수 → user.inquiries + DB profile->inquiries 저장, 내 문의 목록 표시
  6) 마스터 메뉴 → 📩 문의·건의 에서 전 회원 문의를 최신순으로 본다
"""
import asyncio, functools, http.server, json, os, re, socketserver, threading
from datetime import datetime, timedelta
from urllib.parse import urlparse, parse_qs
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright

os.environ["LD_LIBRARY_PATH"] = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
SITE = "/workspace/work/attendance/king-repo"
PORT = 9091
OUT = "/workspace/downloads/chulgeunon-v195"
NOW_ISO = datetime.now(ZoneInfo("Asia/Seoul")).isoformat(timespec="seconds")
YDAY_ISO = (datetime.now(ZoneInfo("Asia/Seoul")) - timedelta(days=1)).isoformat(timespec="seconds")
RES = {}
DB = {"king_users": {}, "king_attendance": [], "king_workspaces": []}


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=SITE))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()


def seed_db():
    DB["king_users"] = {
        "01022223333": {
            "user_key": "01022223333", "name": "김근무", "phone": "01022223333", "role": "worker",
            "profile": {"userKey": "01022223333", "name": "김근무", "phone": "01022223333",
                        "role": "worker", "gender": "M", "nationality": "KR", "birth6": "830918"},
        },
        "01055556666": {
            "user_key": "01055556666", "name": "박이주", "phone": "01055556666", "role": "worker",
            "profile": {"userKey": "01055556666", "name": "박이주", "phone": "01055556666",
                        "role": "worker", "gender": "F", "nationality": "VN",
                        "nationalityName": "", "nameKo": "박이주",
                        "inquiries": [{"id": "inq_seed1", "category": "버그 제보",
                                       "title": "QR이 자꾸 인식 실패해요",
                                       "body": "캠프 앞에서 세 번 시도했는데 두 번 실패했어요.",
                                       "createdAt": YDAY_ISO, "status": "접수"}]},
        },
    }


async def supa(route):
    """아주 작은 Supabase REST 흉내 — POST 는 merge, GET 은 전체/키 조회."""
    req = route.request
    u = urlparse(req.url)
    qs = parse_qs(u.query)
    table = u.path.split("/rest/v1/")[-1].split("?")[0]
    meth = req.method
    if meth == "OPTIONS":
        return await route.fulfill(status=204, body="")
    if meth == "POST":
        try:
            body = json.loads(req.post_data or "[]")
        except Exception:
            body = []
        for row in (body if isinstance(body, list) else [body]):
            k = row.get("user_key") or row.get("id")
            if table == "king_users":
                DB["king_users"][k] = dict(row)
        return await route.fulfill(status=201, content_type="application/json", body="[]")
    if meth in ("DELETE", "PATCH"):
        return await route.fulfill(status=204, body="")
    rows = list(DB.get(table, {}).values()) if isinstance(DB.get(table), dict) else []
    if "user_key" in qs:
        v = qs["user_key"][0]
        if v.startswith("eq."):
            key = v[3:]
            rows = [r for r in rows if r.get("user_key") == key]
        elif v.startswith("in.("):
            keys = {k.strip().strip('"') for k in v[4:-1].split(",")}
            rows = [r for r in rows if r.get("user_key") in keys]
    return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))


async def new_page(br):
    ctx = await br.new_context(viewport={"width": 360, "height": 780}, locale="ko-KR",
                               device_scale_factor=3,
                               permissions=["geolocation", "camera"])
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/rest/v1/**", supa)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text[:200]) if m.type == "error" else None)
    await pg.goto(f"http://127.0.0.1:{PORT}/index.html")
    await pg.wait_for_timeout(1800)
    return ctx, pg, errs


def seed_user(pg, extra=None):
    u = {"name": "김근무", "phone": "01022223333", "role": "worker", "gender": "M",
         "nationality": "KR", "birth6": "830918", "career": "물류센터 3년",
         "skill1": "피킹", "skill2": "포장"}
    if extra:
        u.update(extra)
    return pg.evaluate("""(u)=>{ localStorage.setItem('king_user', JSON.stringify(u));
      localStorage.setItem('king_logs','[]');
      localStorage.setItem('king_lang','ko');
      localStorage.setItem('king_worker_nats','{}');
      sessionStorage.setItem('king_intro_seen','1');
      sessionStorage.removeItem('kingBuildReloaded'); }""", u)


PROBE_INFO = """()=>{ const g=id=>document.getElementById(id); const u=JSON.parse(localStorage.getItem('king_user')||'{}');
  return { screen: g('screenMypage') && g('screenMypage').style.display,
    btn: g('mypageBtn') && getComputedStyle(g('mypageBtn')).display,
    hero: g('heroTitle').textContent,
    name: g('mypName').value, phone: g('mypPhone').value, birth: g('mypBirth').value,
    age: g('mypAgeLine').textContent, nat: g('mypNat').value,
    career: g('mypCareer').value, s1: (g('mypSkill1')||{}).value,
    me: g('mypMeName').textContent, sub: g('mypMeSub').textContent,
    badge: g('mypAuthBadge').textContent, badgeOn: g('mypAuthBadge').className,
    saved: { name:u.name, phone:u.phone, birthDate:u.birthDate||'', birth6:u.birth6||'',
             nat:u.nationality, career:u.career, s1:u.skill1, key:u.userKey||'',
             inq:(u.inquiries||[]).length },
    toast: g('toastBox').textContent.trim() }; }"""


async def main():
    os.makedirs(OUT, exist_ok=True)
    seed_db()
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=CHROME, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])

        # ── A) 근무자 — 헤더 버튼 · 내 정보 수정 ───────────────────────
        ctx, pg, errs = await new_page(br)
        await seed_user(pg)
        await pg.reload()
        await pg.wait_for_timeout(2000)
        RES["btn_on_home"] = await pg.evaluate("()=>getComputedStyle(document.getElementById('mypageBtn')).display")
        await pg.screenshot(path=OUT + "/01-header-mypage-btn-360.png")
        await pg.locator("#mypageBtn").click()
        await pg.wait_for_timeout(700)
        RES["info_open"] = await pg.evaluate(PROBE_INFO)
        await pg.screenshot(path=OUT + "/02-mypage-info-360.png")

        # 이름·휴대폰 검사 (마이페이지에서도 동일)
        RES["bad_checks"] = []
        for name, phone in [("김수정", "01012340000"), ("김수정", "0104646-4646"),
                            ("김수정", "01077777777"), ("ㅋㅋㅋ", "01098765432")]:
            out = await pg.evaluate("""async (a)=>{ document.getElementById('mypName').value=a.n;
              document.getElementById('mypPhone').value=a.p;
              await saveMypageInfo(); await new Promise(r=>setTimeout(r,260));
              const u=JSON.parse(localStorage.getItem('king_user')||'{}');
              return { toast: document.getElementById('toastBox').textContent.trim(), name:u.name, phone:u.phone }; }""",
                                   {"n": name, "p": phone})
            RES["bad_checks"].append({"name": name, "phone": phone, **out})
            await pg.wait_for_timeout(120)

        # 정상 저장
        await pg.evaluate("""()=>{ document.getElementById('mypName').value='김수정';
          document.getElementById('mypPhone').value='010-9871-2345';
          document.getElementById('mypBirth').value='1990-03-05';
          document.getElementById('mypAgeLine').textContent = mypAgeText();
          document.getElementById('mypCareer').value='물류센터 5년, 재고관리';
          const s=document.getElementById('mypSkill1'); s.value='재고관리';
          document.getElementById('mypNameKo').value=''; }""")
        await pg.wait_for_timeout(200)
        RES["age_preview"] = await pg.evaluate("()=>document.getElementById('mypAgeLine').textContent")
        await pg.evaluate("()=>saveMypageInfo()")
        await pg.wait_for_timeout(1400)
        RES["after_save"] = await pg.evaluate(PROBE_INFO)
        RES["db_row_after_save"] = await pg.evaluate("()=>null") or DB["king_users"].get("01022223333", {}).get("name")
        RES["db_profile_after_save"] = {
            k: v for k, v in (DB["king_users"].get("01022223333", {}).get("profile") or {}).items()
            if k in ("name", "phone", "birthDate", "birth6", "nationality", "career", "skill1", "userKey")
        }
        RES["db_row_key_after_save"] = sorted(DB["king_users"].keys())
        RES["caches"] = await pg.evaluate("""()=>({ nats: JSON.parse(localStorage.getItem('king_worker_nats')||'{}'),
          ages: JSON.parse(localStorage.getItem('king_worker_ages')||'{}') })""")
        await pg.evaluate("()=>window.scrollTo(0,0)")
        await pg.screenshot(path=OUT + "/03-mypage-info-saved-360.png")

        # ── B) 서비스 Q&A 아코디언 ─────────────────────────────────────
        await pg.locator("#mypTabBtnQna").click()
        await pg.wait_for_timeout(400)
        await pg.locator("#mypQ_qr").click()
        await pg.wait_for_timeout(300)
        RES["qna"] = await pg.evaluate("""()=>{ const a=document.getElementById('mypA_qr');
          return { panel: getComputedStyle(document.getElementById('mypPanelQna')).display,
                   open: getComputedStyle(a).display, len: a.textContent.trim().length,
                   tabOn: document.getElementById('mypTabBtnQna').className }; }""")
        await pg.screenshot(path=OUT + "/04-mypage-qna-360.png")

        # ── C) 문의·건의 접수 ──────────────────────────────────────────
        await pg.locator("#mypTabBtnAsk").click()
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=OUT + "/05-mypage-ask-empty-360.png")
        await pg.select_option("#mypAskCat", "버그 제보")
        await pg.fill("#mypAskTitle", "QR이 인식되지 않아요")
        await pg.fill("#mypAskBody", "출근 시간에 캠프 QR을 비추면 '인식 실패'만 떠요. 다른 사람 폰에서는 됩니다.")
        await pg.locator("#mypAskBtn").click()
        await pg.wait_for_timeout(1400)
        RES["inquiry"] = await pg.evaluate("""()=>{ const u=JSON.parse(localStorage.getItem('king_user')||'{}');
          const list=document.querySelectorAll('#mypAskList .myp-item');
          return { count: list.length, first: list[0] ? list[0].innerText : '',
                   inq: (u.inquiries||[]).map(q=>[q.category,q.title,q.status,!!q.createdAt]),
                   toast: document.getElementById('toastBox').textContent.trim(),
                   title_val: document.getElementById('mypAskTitle').value }; }""")
        RES["db_inquiries"] = DB["king_users"].get("01022223333", {}).get("profile", {}).get("inquiries", [])
        await pg.locator("#mypAskList").scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=OUT + "/06-mypage-ask-list-360.png")

        # 짧은 내용은 거부되는지
        await pg.fill("#mypAskTitle", "a")
        await pg.fill("#mypAskBody", "짧음")
        await pg.locator("#mypAskBtn").click()
        await pg.wait_for_timeout(500)
        RES["inquiry_reject"] = await pg.evaluate("""()=>({ toast: document.getElementById('toastBox').textContent.trim(),
          count: (JSON.parse(localStorage.getItem('king_user')||'{}').inquiries||[]).length })""")
        RES["errs_worker"] = errs[:8]
        await ctx.close()

        # ── D) 마스터 — 문의 접수함 ────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await seed_user(pg, {"name": "유용호", "phone": "01067001331", "role": "admin"})
        await pg.reload()
        await pg.wait_for_timeout(2200)
        await pg.evaluate("()=>openMasterMenu()")
        await pg.wait_for_timeout(500)
        RES["master_menu"] = await pg.evaluate("""()=>{ const m=document.getElementById('masterMenuModal');
          return { open: m.classList.contains('open'),
                   rows: [...m.querySelectorAll('.mm-row')].map(r=>r.innerText.split('\\n')[0]) }; }""")
        await pg.screenshot(path=OUT + "/07-master-menu-inquiry-row-360.png")
        await pg.locator("#masterMenuModal .mm-row", has_text="문의·건의").click()
        await pg.wait_for_timeout(1800)
        RES["inbox"] = await pg.evaluate("""()=>{ const m=document.getElementById('qnaInboxModal');
          return { open: m.classList.contains('open'),
                   summary: document.getElementById('qnaInboxSummary').textContent.trim(),
                   items: [...document.querySelectorAll('#qnaInboxList .myp-item')].map(e=>e.innerText.replace(/\\n/g,' | ')) }; }""")
        await pg.screenshot(path=OUT + "/08-master-inbox-360.png")
        await pg.evaluate("()=>closeQnaInbox()")
        RES["errs_master"] = errs[:8]
        await ctx.close()

        # ── E) 비로그인 — 버튼 숨김 ────────────────────────────────────
        ctx, pg, errs = await new_page(br)
        await pg.evaluate("()=>{ localStorage.clear(); sessionStorage.clear(); }")
        await pg.reload()
        await pg.wait_for_timeout(1800)
        RES["logged_out"] = await pg.evaluate("""()=>({ app: getComputedStyle(document.getElementById('appShell')).display,
          btn: (document.getElementById('mypageBtn')||{}).style.display,
          auth: getComputedStyle(document.getElementById('screenAuth')).display })""")
        RES["errs_out"] = errs[:5]
        await ctx.close()

        # ── F) 헤더 한 줄에 들어가는지 (360px) ─────────────────────────
        ctx, pg, errs = await new_page(br)
        await seed_user(pg)
        await pg.reload()
        await pg.wait_for_timeout(1900)
        RES["header_fit"] = await pg.evaluate("""()=>{ const h=document.querySelector('.hero-top');
          const bs=[...document.querySelectorAll('.hero-btns > button')].filter(b=>getComputedStyle(b).display!=='none');
          const rows=new Set(bs.map(b=>Math.round(b.getBoundingClientRect().top)));
          return { rows: rows.size, btns: bs.map(b=>[b.id, Math.round(b.getBoundingClientRect().width)]),
                   heroH: Math.round(h.getBoundingClientRect().height),
                   overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth }; }""")
        await pg.screenshot(path=OUT + "/09-header-fit-360.png")
        # 설정 화면(저장 버튼까지 4개)에서도 헤더가 넘치지 않는지
        await pg.evaluate("()=>openSettings()")
        await pg.wait_for_timeout(600)
        RES["header_fit_settings"] = await pg.evaluate("""()=>{ const bs=[...document.querySelectorAll('.hero-btns > button')].filter(b=>getComputedStyle(b).display!=='none');
          const rows=new Set(bs.map(b=>Math.round(b.getBoundingClientRect().top)));
          return { rows: rows.size, btns: bs.map(b=>[b.id, Math.round(b.getBoundingClientRect().width)]),
                   overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth }; }""")
        await pg.screenshot(path=OUT + "/10-header-fit-settings-360.png")
        # 사업자 계정 마이페이지 — 근무 이력·주 업무는 숨김
        await pg.evaluate("""()=>{ const u=JSON.parse(localStorage.getItem('king_user')); u.role='admin';
          localStorage.setItem('king_user', JSON.stringify(u)); openMypage(); }""")
        await pg.wait_for_timeout(700)
        RES["admin_mypage"] = await pg.evaluate("""()=>({ career: getComputedStyle(document.getElementById('mypCareerWrap')).display,
          skill: getComputedStyle(document.getElementById('mypSkillWrap')).display,
          me: document.getElementById('mypMeSub').textContent })""")
        await pg.screenshot(path=OUT + "/11-mypage-admin-360.png")
        RES["errs_fit"] = errs[:5]
        # 홈으로 돌아오면 역할 카드가 다시 보이는지 (important 를 뗀 뒤)
        await pg.evaluate("()=>goHome()")
        await pg.wait_for_timeout(700)
        RES["back_home"] = await pg.evaluate("""()=>({ home: getComputedStyle(document.getElementById('screenHome')).display,
          myp: getComputedStyle(document.getElementById('screenMypage')).display,
          roleCards: document.querySelectorAll('#screenHome .role-pick').length,
          hero: document.getElementById('heroTitle').textContent })""")
        await pg.screenshot(path=OUT + "/12-back-home-360.png")
        # 안드로이드 뒤로가기 — 마이페이지에서 한 번 누르면 홈으로
        await pg.evaluate("()=>openMypage()")
        await pg.wait_for_timeout(500)
        RES["back_from_mypage"] = await pg.evaluate("""()=>{ const r = window.KingBack.action(); return { r,
          now: window.KingBack.screen(), home: getComputedStyle(document.getElementById('screenHome')).display,
          myp: getComputedStyle(document.getElementById('screenMypage')).display }; }""")
        await pg.wait_for_timeout(500)
        RES["back_from_mypage_final"] = await pg.evaluate("()=>({ screen: window.KingBack.screen(), home: getComputedStyle(document.getElementById('screenHome')).display })")
        RES["errs_fit"] = errs[:5]
        await ctx.close()
        await br.close()

    RES["version"] = json.load(open(os.path.join(SITE, "version.json")))
    with open(OUT + "/result.json", "w", encoding="utf-8") as f:
        json.dump(RES, f, ensure_ascii=False, indent=1)
    print(json.dumps(RES, ensure_ascii=False, indent=1))


asyncio.run(main())

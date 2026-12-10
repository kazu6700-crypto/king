"""v1.3.15 — 삭제 비밀번호(계정 단위) + 베이스캠프 2단계 안전 삭제 검증.

- ⚙ 설정 → 🔐 삭제 비밀번호: 설정하기/변경하기 → 4~8자리 숫자 두 번 입력, 해시만 저장(평문 0)
- king_users.profile jsonb 에 delPassHash 로 저장(스키마 변경 없음) · 다른 기기 복원 경로 포함
- 캠프 카드 `삭제` → #deleteWsModal: 베이스캠프명 · 날짜 · 주소 · 출근 인원 · "되돌릴 수 없습니다"
- 삭제 비밀번호가 맞아야만 `영구 삭제` 실행, 미입력/오입력 시 캠프 유지
- 취소 · ✕ · 배경 클릭 · Esc → 닫히고 캠프 유지
- 미설정 상태: 안내 + `지금 설정하기` → 설정 후 그대로 삭제 확인으로 이어짐
- 10개 언어 · 360px 넘침/겹침 없음 · 콘솔 에러 0 · 운영 Supabase 쓰기 0(모든 요청 가짜 응답)
"""
import asyncio, json, os, re, subprocess, sys
from playwright.async_api import async_playwright

# 이 샌드박스는 시스템 라이브러리가 없어 기본 headless shell 이 뜨지 않는다.
GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
def _launch_kw():
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists(CHROME):
        kw["executable_path"] = CHROME
    return kw

OUT = "/workspace/downloads/chulgeunwang-v1315"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8797
BASE = f"http://127.0.0.1:{PORT}/index.html"
DATE = "2026-12-10"

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
OWNER = "kakao:5228290276"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
ADDR = "이천시 백사면 모전리"
WS = [
    {"id": "ws1", "date": DATE, "name": "1번", "gps": {"lat": 37.3055, "lng": 127.4660}, "gpsRadius": 150,
     "pays": PAYS, "shortAddress": ADDR, "ownerKey": OWNER},
    {"id": "ws2", "date": DATE, "name": "2번", "gps": None, "gpsRadius": 150,
     "pays": PAYS, "ownerKey": OWNER},
    {"id": "ws3", "date": DATE, "name": "3번", "gps": {"lat": 37.3163, "lng": 127.4631}, "gpsRadius": 150,
     "pays": PAYS, "shortAddress": ADDR, "ownerKey": OWNER},
]

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
DP_KEYS = ["set.delpass", "set.delpass_note", "set.delpass_on", "set.delpass_off", "btn.dp_set", "btn.dp_change",
           "dp.title", "dp.desc", "dp.new", "dp.confirm", "dp.save", "dp.err_len", "dp.err_match", "dp.saved",
           "dp.err_save", "delws.title", "delws.warn", "delws.in_now", "delws.people", "delws.no_pass",
           "btn.dp_setup_now", "delws.pass_label", "delws.pass_ph", "btn.delete_forever", "delws.wrong",
           "delws.wrong_many", "delws.empty", "delws.done", "delws.pass_hint"]

PASS_A = "2468"
PASS_B = "8642"
PASS_C = "9753"

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def ws_rows():
    rows = []
    for w in WS:
        rates = dict(w["pays"])
        if w.get("shortAddress"):
            rates["shortAddress"] = w["shortAddress"]
        rows.append({"id": w["id"], "owner_key": w["ownerKey"], "name": w["name"], "work_date": w["date"],
                     "lat": w["gps"]["lat"] if w["gps"] else None,
                     "lng": w["gps"]["lng"] if w["gps"] else None,
                     "gps_radius": w["gpsRadius"], "pay_rates": rates})
    return rows


def att_rows():
    base = lambda pid, name, phone, job, pay: {
        "id": "ws1_" + phone, "ws_id": "ws1", "ws_name": "1번", "worker_key": phone, "worker_name": name,
        "worker_phone": phone, "job_type": job, "work_date": DATE, "daily_pay": pay, "dist_text": "32m"}
    kim = base("a", "김철수", "01022223333", "일반직", 150000)
    kim.update({"status": "checked_out", "check_in_time": "08:12:03", "check_out_time": "17:03:41"})
    ng = base("b", "응우옌 반 아", "01011112222", "특수보직1", 180000)
    ng.update({"status": "checked_in", "check_in_time": "08:40:19", "check_out_time": None})
    park = base("c", "박영희", "01033334444", "일반직", 0)
    park.update({"status": "confirmed", "check_in_time": None, "check_out_time": None})
    return [kim, ng, park]


class FakeDB:
    """Supabase REST 흉내 — 시드한 행을 GET 으로 돌려주고, 쓰기는 기록만 한다(운영 DB 보호)."""

    def __init__(self, with_pass=False):
        self.ws = ws_rows()
        self.att = att_rows()
        self.posts, self.deletes, self.gets = [], [], []
        self.with_pass = with_pass

    async def handle(self, route):
        req = route.request
        url = req.url
        if req.method == "GET":
            self.gets.append(url)
            if "king_workspaces" in url:
                body = json.dumps(self.ws, ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(self.att, ensure_ascii=False)
            elif "king_users" in url:
                u = dict(MASTER)
                if self.with_pass:
                    u["delPassHash"] = PASS_HASH_HOLDER.get("h", "")
                body = json.dumps([{"user_key": OWNER, "name": u["name"], "phone": u["phone"], "role": "admin",
                                    "is_master": True, "profile": u}], ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            self.deletes.append({"url": url})
            m = re.search(r"id=eq\.([^&]+)", url)
            if m:
                self.ws = [x for x in self.ws if x["id"] != m.group(1)]
            return await route.fulfill(status=204, body="")
        if req.method in ("POST", "PATCH"):
            self.posts.append({"m": req.method, "url": url, "body": req.post_data or ""})
            try:
                rows = json.loads(req.post_data or "[]")
            except Exception:
                rows = []
            if "king_workspaces" in url:
                for r in rows:
                    self.ws = [x for x in self.ws if x["id"] != r["id"]] + [r]
            if "king_attendance" in url:
                for r in rows:
                    self.att = [x for x in self.att if x["id"] != r["id"]] + [r]
            return await route.fulfill(status=201, content_type="application/json", body="[]")
        return await route.fulfill(status=200, content_type="application/json", body="[]")

    def all_text(self):
        return "\n".join(p["body"] for p in self.posts)


PASS_HASH_HOLDER = {}


async def boot(p, db, lang="ko", height=900, user=None):
    b = await p.chromium.launch(**_launch_kw())
    ctx = await b.new_context(viewport={"width": 360, "height": height}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
    async def empty_js(route):
        # 바깥 CDN 은 빈 스크립트로 응답해 콘솔 에러 없이 오프라인 결정적으로 돌린다
        await route.fulfill(status=200, content_type="application/javascript", body="")

    await ctx.route("**://nominatim.openstreetmap.org/**", empty_js)
    await ctx.route("**://cdn.sheetjs.com/**", empty_js)
    await ctx.route("**://t1.kakaocdn.net/**", empty_js)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_lang',%s);" % json.dumps(lang))
    if user is not None:
        init += "localStorage.setItem('king_user',%s);" % json.dumps(json.dumps(user, ensure_ascii=False))
    await pg.add_init_script(init)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1700)
    return b, pg, errs


async def open_admin(pg):
    await pg.evaluate("() => enterAdmin()")
    await pg.wait_for_timeout(1600)
    await pg.evaluate("() => switchAdminTab('list')")
    await pg.wait_for_timeout(700)


def ws_dels(db):
    """캠프 1건 삭제 = king_attendance + king_workspaces DELETE 2건"""
    return [d for d in db.deletes if "king_workspaces" in d["url"]]


async def card_names(pg):
    return await pg.evaluate("() => [...document.querySelectorAll('#wsList .ws-item .ws-name')].map(e => e.textContent.trim())")


async def click_delete_of(pgn, name):
    idx = await pgn.evaluate("""(nm) => [...document.querySelectorAll('#wsList .ws-item')]
        .findIndex(c => ((c.querySelector('.ws-name')||{}).textContent||'').includes(nm))""", name)
    if idx < 0:
        return False
    await pgn.click(f"#wsList .ws-item:nth-child({idx + 1}) .ws-actions button:last-child")
    await pgn.wait_for_timeout(500)
    return True


async def modal_state(pg):
    return await pg.evaluate("""() => {
      const m = document.getElementById('deleteWsModal');
      const dp = document.getElementById('delPassModal');
      const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
      const del = document.getElementById('dwsDelBtn');
      const inp = document.getElementById('dwsPass');
      return {
        open: !!(m && m.classList.contains('open')),
        dpOpen: !!(dp && dp.classList.contains('open')),
        name: txt('dwsName'), date: txt('dwsDate'), addr: txt('dwsAddr'), inNow: txt('dwsIn'),
        warn: txt('dwsWarn'), err: txt('dwsErr'), hint: txt('dwsHint'),
        delText: del ? del.textContent.trim() : null,
        delDisabled: del ? del.disabled : null,
        passBox: getComputedStyle(document.getElementById('dwsPassBox')).display,
        needBox: getComputedStyle(document.getElementById('dwsNeedPass')).display,
        needText: txt('dwsNeedPassText'),
        setNow: txt('dwsSetNowBtn'),
        passValue: inp ? inp.value : null,
        passType: inp ? inp.type : null,
        cardW: Math.round((m.querySelector('.modal-card') || {getBoundingClientRect: () => ({width: 0})}).getBoundingClientRect().width),
        docW: document.documentElement.scrollWidth,
        title: txt('dwsTitle'),
        cancel: txt('dwsCancel'),
        passLabel: txt('dwsPassLabel')
      };
    }""")


async def dp_state(pg):
    return await pg.evaluate("""() => {
      const m = document.getElementById('delPassModal');
      const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
      return {
        open: !!(m && m.classList.contains('open')),
        title: txt('dpTitle'), desc: txt('dpDesc'), newL: txt('dpNewLabel'), confirmL: txt('dpConfirmLabel'),
        save: txt('dpSaveBtn'), cancel: txt('dpCancel'), err: txt('dpErr'),
        docW: document.documentElement.scrollWidth,
        cardW: Math.round((m.querySelector('.modal-card') || {getBoundingClientRect: () => ({width: 0})}).getBoundingClientRect().width)
      };
    }""")


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. 설정: 삭제 비밀번호 항목 · 유효성 · 저장 ═════════════════
            print("[A] 설정 — 삭제 비밀번호 설정")
            db = FakeDB()
            b, pg, errs = await boot(p, db, user=MASTER)
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(600)
            s0 = await pg.evaluate("""() => ({
              state: (document.getElementById('delPassState')||{}).textContent.trim(),
              btn: (document.getElementById('delPassBtn')||{}).textContent.trim(),
              title: ([...document.querySelectorAll('#screenSettings .card-head h2')].map(h=>h.textContent.trim())
                       .filter(x=>x.includes('삭제 비밀번호'))[0]) || null
            })""")
            print("   SET", json.dumps(s0, ensure_ascii=False))
            check("설정 화면에 🔐 삭제 비밀번호 항목", s0["title"] is not None and "삭제 비밀번호" in s0["title"], s0["title"])
            check("미설정 상태 문구", s0["state"] == "아직 설정 안 함 · 캠프를 지울 수 없어요", s0["state"])
            check("미설정 버튼 = 설정하기", s0["btn"] == "설정하기", s0["btn"])

            await pg.click("#delPassBtn")
            await pg.wait_for_timeout(400)
            d0 = await dp_state(pg)
            check("설정 모달 열림", d0["open"] is True, d0["open"])
            check("설정 모달 제목", d0["title"] == "🔐 삭제 비밀번호", d0["title"])
            check("새 비밀번호/확인 입력칸 라벨", d0["newL"] == "새 비밀번호" and d0["confirmL"] == "한 번 더 입력", (d0["newL"], d0["confirmL"]))
            await pg.screenshot(path=f"{OUT}/01-settings-delpass-empty.png")

            # 3자리 → 길이 오류
            await pg.fill("#dpNew", "123")
            await pg.fill("#dpConfirm", "123")
            await pg.click("#dpSaveBtn")
            await pg.wait_for_timeout(300)
            d1 = await dp_state(pg)
            no_hash = await pg.evaluate("() => { const u = JSON.parse(localStorage.getItem('king_user')||'{}'); return !u.delPassHash; }")
            check("3자리 저장 거부 + 오류 안내", d1["open"] and d1["err"] == "비밀번호는 4~8자리 숫자로 정해 주세요.", d1["err"])
            check("길이 오류 시 해시 저장 안 됨", no_hash is True, no_hash)

            # 불일치
            await pg.fill("#dpNew", PASS_A)
            await pg.fill("#dpConfirm", "1357")
            await pg.click("#dpSaveBtn")
            await pg.wait_for_timeout(300)
            d2 = await dp_state(pg)
            check("두 번 입력 불일치 오류", d2["err"] == "두 번 입력한 비밀번호가 서로 달라요.", d2["err"])

            # 정상 저장
            await pg.fill("#dpConfirm", PASS_A)
            await pg.click("#dpSaveBtn")
            await pg.wait_for_timeout(600)
            d3 = await dp_state(pg)
            s1 = await pg.evaluate("""() => ({
              state: (document.getElementById('delPassState')||{}).textContent.trim(),
              btn: (document.getElementById('delPassBtn')||{}).textContent.trim(),
              hash: (JSON.parse(localStorage.getItem('king_user')||'{}')).delPassHash || '',
              map: localStorage.getItem('king_del_pass') || '',
              dump: JSON.stringify(localStorage)
            })""")
            PASS_HASH_HOLDER["h"] = s1["hash"]
            check("저장 후 모달 닫힘", d3["open"] is False, d3["open"])
            check("설정됨 상태 문구", s1["state"] == "✅ 설정됨 · 캠프를 지울 때 입력해요", s1["state"])
            check("설정 후 버튼 = 변경하기", s1["btn"] == "변경하기", s1["btn"])
            check("해시는 SHA-256 64자리", bool(re.fullmatch(r"[0-9a-f]{64}", s1["hash"])), s1["hash"][:20])
            check("기기 저장소에 해시 보관(king_del_pass)", PASS_HASH_HOLDER["h"] in s1["map"], s1["map"][:40])
            check("평문 비밀번호는 localStorage 어디에도 없음", PASS_A not in s1["dump"], "plaintext found")
            posted = db.all_text()
            check("피드백: king_users 저장 요청에 delPassHash 포함", PASS_HASH_HOLDER["h"] in posted, posted[:120])
            check("피드백: 요청 본문에 평문 비밀번호 없음", PASS_A not in posted, "plaintext in POST")
            await pg.screenshot(path=f"{OUT}/02-settings-delpass-set.png")

            # ══ B. 캠프 삭제 — 모달 · 오입력 · 정상 삭제 ════════════════════
            print("[B] 캠프 삭제 — 안전 확인 모달")
            await open_admin(pg)
            names = await card_names(pg)
            print("   CARDS", names)
            check("캠프 카드 3개", len(names) == 3, names)
            base_dels = len(ws_dels(db))
            ok = await click_delete_of(pg, "1번")
            check("삭제 버튼 클릭됨", ok is True, "card not found")
            m0 = await modal_state(pg)
            # 카드의 `출근 n명`(실시간 출근 인원)과 같은 수여야 한다
            exp_in = await pg.evaluate("""() => {
              const card = [...document.querySelectorAll('#wsList .ws-item')]
                .find(c => ((c.querySelector('.ws-name')||{}).textContent||'').includes('1번'));
              const sum = (card.querySelector('.camp-live-sum')||{}).textContent || '';
              const m = sum.match(/출근 (\\d+)명/);
              return m ? t('delws.people', { n: m[1] }) : null;
            }""")
            print("   MODAL", json.dumps(m0, ensure_ascii=False))
            check("모달 열림", m0["open"] is True, m0["open"])
            check("클릭만으로 삭제되지 않음(캠프 3개 유지)", len(await card_names(pg)) == 3, await card_names(pg))
            check("클릭만으로 DB 삭제 요청 없음", len(ws_dels(db)) == base_dels, (base_dels, len(ws_dels(db))))
            check("베이스캠프명 표시", m0["name"] == "베이스캠프명 : 1번", m0["name"])
            check("날짜 표시", m0["date"] == DATE, m0["date"])
            check("주소 표시", m0["addr"] == ADDR, m0["addr"])
            check("출근 인원 표시", m0["inNow"] == exp_in and "명" in (m0["inNow"] or ""), (m0["inNow"], exp_in))
            check("경고 “되돌릴 수 없습니다”", "되돌릴 수 없습니다" in (m0["warn"] or ""), m0["warn"])
            check("영구 삭제 버튼 비활성(체크/PIN 전)", m0["delDisabled"] is True, m0["delDisabled"])
            check("삭제 비밀번호 입력칸은 password 타입", m0["passType"] == "password", m0["passType"])
            check("설정된 계정 → 입력칸 표시 · 설정 안내 숨김", m0["passBox"] == "block" and m0["needBox"] == "none", (m0["passBox"], m0["needBox"]))
            await pg.screenshot(path=f"{OUT}/03-delete-modal-ko.png")

            # 4자리 미만 → 버튼 비활성 유지
            await pg.fill("#dwsPass", "12")
            await pg.wait_for_timeout(200)
            m1 = await modal_state(pg)
            check("4자리 미만은 영구 삭제 비활성", m1["delDisabled"] is True, m1["delDisabled"])

            # 오입력
            await pg.fill("#dwsPass", "1111")
            await pg.wait_for_timeout(200)
            m2 = await modal_state(pg)
            check("4자리 입력 시 영구 삭제 활성", m2["delDisabled"] is False, m2["delDisabled"])
            await pg.click("#dwsDelBtn")
            await pg.wait_for_timeout(500)
            m3 = await modal_state(pg)
            check("오입력 → 캠프 삭제 안 됨(모달 유지)", m3["open"] is True, m3["open"])
            check("오입력 → 카드 3개 유지", len(await card_names(pg)) == 3, await card_names(pg))
            check("오입력 → DB 삭제 요청 0", len(ws_dels(db)) == base_dels, len(ws_dels(db)))
            check("오입력 → 오류 안내", "맞지 않아요" in (m3["err"] or ""), m3["err"])
            check("오입력 → 입력칸 비워짐", m3["passValue"] == "", m3["passValue"])
            check("오입력 → 버튼 다시 비활성", m3["delDisabled"] is True, m3["delDisabled"])
            await pg.screenshot(path=f"{OUT}/04-delete-wrong-pass.png")

            # 여러 번 틀려도 삭제 안 됨
            for i in range(5):
                await pg.fill("#dwsPass", "2222")
                await pg.click("#dwsDelBtn")
                await pg.wait_for_timeout(220)
            m4 = await modal_state(pg)
            check("5회 연속 오입력 → 캠프 유지", len(await card_names(pg)) == 3, await card_names(pg))
            check("5회 연속 오입력 → 안내 문구", (m4["err"] or "") != "", m4["err"])

            # 정상 삭제
            await pg.fill("#dwsPass", PASS_A)
            await pg.click("#dwsDelBtn")
            await pg.wait_for_timeout(900)
            m5 = await modal_state(pg)
            names_after = await card_names(pg)
            toast = await pg.evaluate("() => { const e = document.getElementById('toastBox'); return {txt: e.textContent.trim(), disp: e.style.display}; }")
            print("   AFTER", names_after, toast, len(db.deletes))
            check("올바른 비밀번호 → 모달 닫힘", m5["open"] is False, m5["open"])
            check("올바른 비밀번호 → 캠프 삭제(2개)", len(names_after) == 2 and not any("1번" in n for n in names_after), names_after)
            check("올바른 비밀번호 → DB 삭제 요청 1건", len(ws_dels(db)) == base_dels + 1, [d["url"] for d in ws_dels(db)])
            check("삭제 완료 안내문", toast["txt"] == "베이스캠프를 삭제했어요." and toast["disp"] == "block", toast)
            await pg.screenshot(path=f"{OUT}/05-after-delete.png")

            # ══ C. 취소 · Esc · 배경 클릭 — 캠프 유지 ══════════════════════
            print("[C] 취소 · Esc · 배경 클릭")
            ok = await click_delete_of(pg, "2번")
            await pg.click("#dwsCancel")
            await pg.wait_for_timeout(400)
            c1 = await modal_state(pg)
            check("취소 → 모달 닫힘 · 캠프 유지", c1["open"] is False and len(await card_names(pg)) == 2, (c1["open"], await card_names(pg)))

            await click_delete_of(pg, "2번")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(400)
            c2 = await modal_state(pg)
            check("Esc → 모달 닫힘 · 캠프 유지", c2["open"] is False and len(await card_names(pg)) == 2, (c2["open"], await card_names(pg)))

            await click_delete_of(pg, "2번")
            await pg.mouse.click(8, 8)
            await pg.wait_for_timeout(400)
            c3 = await modal_state(pg)
            check("배경 클릭 → 모달 닫힘 · 캠프 유지", c3["open"] is False and len(await card_names(pg)) == 2, (c3["open"], await card_names(pg)))

            await click_delete_of(pg, "2번")
            await pg.click("#dwsClose")
            await pg.wait_for_timeout(400)
            c4 = await modal_state(pg)
            check("✕ → 모달 닫힘 · 캠프 유지", c4["open"] is False and len(await card_names(pg)) == 2, (c4["open"], await card_names(pg)))
            check("C단계 DB 삭제 요청 0", len(ws_dels(db)) == base_dels + 1, [d["url"] for d in ws_dels(db)])

            # ══ D. 변경하기 — 이전 비밀번호 무효 · 새 비밀번호로 삭제 ═══════
            print("[D] 비밀번호 변경")
            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(500)
            await pg.click("#delPassBtn")
            await pg.wait_for_timeout(400)
            await pg.fill("#dpNew", PASS_B)
            await pg.fill("#dpConfirm", PASS_B)
            await pg.click("#dpSaveBtn")
            await pg.wait_for_timeout(700)
            await pg.evaluate("() => initScreen()")
            await pg.wait_for_timeout(400)
            await open_admin(pg)
            await click_delete_of(pg, "2번")
            await pg.fill("#dwsPass", PASS_A)
            await pg.click("#dwsDelBtn")
            await pg.wait_for_timeout(500)
            d1s = await modal_state(pg)
            check("변경 후 이전 비밀번호로 삭제 불가", d1s["open"] is True and len(await card_names(pg)) == 2, (d1s["open"], await card_names(pg)))
            await pg.fill("#dwsPass", PASS_B)
            await pg.click("#dwsDelBtn")
            await pg.wait_for_timeout(900)
            d2s = await modal_state(pg)
            check("변경한 새 비밀번호로 삭제 완료", d2s["open"] is False and len(await card_names(pg)) == 1, (d2s["open"], await card_names(pg)))
            check("D단계 콘솔 에러 0", not errs, errs[:3])
            await b.close()

            # ══ E. 미설정 상태 → 지금 설정하기 → 이어서 삭제 ════════════════
            print("[E] 미설정 경로")
            db2 = FakeDB()
            b, pg, errs2 = await boot(p, db2, user=MASTER)
            await open_admin(pg)
            names = await card_names(pg)
            check("E: 카드 3개", len(names) == 3, names)
            await click_delete_of(pg, "3번")
            e0 = await modal_state(pg)
            print("   NEED", json.dumps(e0, ensure_ascii=False))
            check("미설정 → 모달 열림", e0["open"] is True, e0["open"])
            check("미설정 → 설정 안내 표시", e0["needBox"] == "block" and "삭제 비밀번호를 먼저 정해 주세요" in (e0["needText"] or ""), (e0["needBox"], e0["needText"]))
            check("미설정 → 입력칸 숨김", e0["passBox"] == "none", e0["passBox"])
            check("미설정 → 지금 설정하기 버튼", e0["setNow"] == "지금 설정하기", e0["setNow"])
            await pg.screenshot(path=f"{OUT}/06-delete-need-pass.png")

            await pg.click("#dwsSetNowBtn")
            await pg.wait_for_timeout(400)
            e1 = await dp_state(pg)
            check("지금 설정하기 → 설정 모달 열림", e1["open"] is True, e1["open"])
            await pg.fill("#dpNew", PASS_C)
            await pg.fill("#dpConfirm", PASS_C)
            await pg.click("#dpSaveBtn")
            await pg.wait_for_timeout(700)
            e2 = await modal_state(pg)
            hash2 = await pg.evaluate("() => (JSON.parse(localStorage.getItem('king_user')||'{}')).delPassHash || ''")
            PASS_HASH_HOLDER.setdefault("c", hash2)
            print("   CHAIN", json.dumps({k: e2[k] for k in ("open", "dpOpen", "needBox", "passBox", "delDisabled")}, ensure_ascii=False))
            check("설정 저장 후 삭제 모달 유지", e2["open"] is True and e2["dpOpen"] is False, (e2["open"], e2["dpOpen"]))
            check("설정 저장 후 입력칸으로 전환", e2["needBox"] == "none" and e2["passBox"] == "block", (e2["needBox"], e2["passBox"]))
            check("설정 저장 후 영구 삭제는 아직 비활성", e2["delDisabled"] is True, e2["delDisabled"])
            await pg.screenshot(path=f"{OUT}/07-after-set-chain.png")
            await pg.fill("#dwsPass", PASS_C)
            await pg.click("#dwsDelBtn")
            await pg.wait_for_timeout(900)
            e3 = await modal_state(pg)
            check("이어서 삭제 완료(2개 남음)", e3["open"] is False and len(await card_names(pg)) == 2, (e3["open"], await card_names(pg)))
            check("E단계 콘솔 에러 0", not errs2, errs2[:3])
            await b.close()

            # ══ F. 다른 기기 복원 — king_users.profile.delPassHash ══════════
            print("[F] 다른 기기 복원 경로")
            PASS_HASH_HOLDER["h"] = PASS_HASH_HOLDER.get("c", "")
            db3 = FakeDB(with_pass=True)
            b, pg, errs3 = await boot(p, db3, user=MASTER)
            await open_admin(pg)
            rs = await pg.evaluate("""async () => {
              const prev = await dbLoadUser('kakao:5228290276');
              const fromDb = prev ? (prev.delPassHash || '') : '';
              // 로그인 복원과 같은 방식으로 계정 정보를 되살렸을 때
              if (prev) localStorage.setItem('king_user', JSON.stringify(prev));
              return { fromDb, has: hasDelPass(), mergeKey: verifyLogin.toString().includes('delPassHash') };
            }""")
            print("   RESTORE", rs)
            check("DB 프로필(king_users.profile)에 delPassHash 보관", bool(re.fullmatch(r"[0-9a-f]{64}", rs["fromDb"] or "")), rs["fromDb"][:16])
            check("계정 복원 시 hasDelPass() = true", rs["has"] is True, rs["has"])
            check("로그인 복원 키 목록에 delPassHash 포함", rs["mergeKey"] is True, rs["mergeKey"])
            await click_delete_of(pg, "1번")
            f0 = await modal_state(pg)
            check("복원된 계정 → 입력칸 표시(설정 안내 아님)", f0["passBox"] == "block" and f0["needBox"] == "none", (f0["passBox"], f0["needBox"]))
            check("F단계 콘솔 에러 0", not errs3, errs3[:3])
            await b.close()

            # ══ G. 10개 언어 ═══════════════════════════════════════════════
            print("[G] 10개 언어")
            PASS_HASH_HOLDER["h"] = PASS_HASH_HOLDER.get("c", "")
            db4 = FakeDB(with_pass=True)
            b, pg, errs4 = await boot(p, db4, user=dict(MASTER, delPassHash=PASS_HASH_HOLDER["h"]))
            rows = await pg.evaluate("() => I18N_ROWS")
            bad = []
            for k in DP_KEYS:
                row = rows.get(k) or []
                if len(row) != 10 or any(not str(v).strip() for v in row):
                    bad.append((k, len(row)))
            check("10개 언어 키 29종 모두 채워짐", not bad, bad)
            same = [k for k in DP_KEYS if all(str(v).strip() == str(rows[k][0]).strip() for v in rows[k][1:])]
            check("언어별 문구가 한국어와 다름(번역됨)", not same, same)
            await open_admin(pg)
            await click_delete_of(pg, "1번")
            for i, code in enumerate(LANGS):
                await pg.evaluate("(c) => setLang(c)", code)
                await pg.wait_for_timeout(320)
                g = await modal_state(pg)
                exp = {k: rows[k][i].strip() for k in DP_KEYS}
                ok_name = (g["name"] or "").endswith("1번")
                ok_title = (g["title"] or "") == "🗑️ " + exp["delws.title"]
                ok_warn = (g["warn"] or "") == "⚠️ " + exp["delws.warn"]
                ok_btn = (g["delText"] or "") == exp["btn.delete_forever"]
                ok_in = (g["inNow"] or "").startswith(exp["delws.people"].split("{n}")[0])
                ok_hint = (g["hint"] or "") == exp["delws.pass_hint"]
                ok_label = (g["passLabel"] or "") == exp["delws.pass_label"]
                check(f"[{code}] 삭제 모달 문구 = i18n 값",
                      ok_name and ok_title and ok_warn and ok_btn and ok_in and ok_hint and ok_label,
                      (g["name"], g["title"], g["warn"], g["delText"], g["inNow"], g["hint"]))
                check(f"[{code}] 360px 가로 넘침 없음", g["docW"] <= 362 and g["cardW"] <= 340, (g["docW"], g["cardW"]))
                # 설정 모달도 같은 언어로
                await pg.evaluate("() => openDelPassModal(false)")
                await pg.wait_for_timeout(260)
                ds = await dp_state(pg)
                check(f"[{code}] 설정 모달 문구 = i18n 값",
                      ds["open"] and ds["title"] == "🔐 " + exp["dp.title"] and ds["desc"] == exp["dp.desc"]
                      and ds["newL"] == exp["dp.new"] and ds["confirmL"] == exp["dp.confirm"] and ds["save"] == exp["dp.save"],
                      (ds["title"], ds["desc"], ds["newL"], ds["save"]))
                check(f"[{code}] 설정 모달 넘침 없음", ds["docW"] <= 362 and ds["cardW"] <= 340, (ds["docW"], ds["cardW"]))
                if code in ("en", "vi", "km"):
                    await pg.screenshot(path=f"{OUT}/08-delpass-{code}.png")
                    await pg.keyboard.press("Escape")
                    await pg.wait_for_timeout(200)
                    await pg.screenshot(path=f"{OUT}/09-delete-{code}.png")
                else:
                    await pg.keyboard.press("Escape")
                    await pg.wait_for_timeout(150)
            check("G단계 콘솔 에러 0", not errs4, errs4[:3])
            await b.close()

            # ══ H. 운영 Supabase 쓰기 0 ════════════════════════════════════
            print("[H] 운영 DB 보호")
            for name, d in (("A-D", db), ("E", db2), ("G", db4)):
                check(f"{name}: 모든 Supabase 요청이 가짜 응답으로 처리됨", (len(d.gets) + len(d.posts) + len(d.deletes)) > 0,
                      (len(d.gets), len(d.posts), len(d.deletes)))
                check(f"{name}: 평문 삭제 비밀번호 미전송", not any(x in d.all_text() for x in (PASS_A, PASS_B, PASS_C)), "plaintext")
            print("   DELETES", {"A-D": len(db.deletes), "E": len(db2.deletes), "G": len(db4.deletes)})
    finally:
        srv.terminate()

    print()
    if fails:
        print(f"FAILED {len(fails)}")
        for f in fails:
            print(" -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    asyncio.run(main())

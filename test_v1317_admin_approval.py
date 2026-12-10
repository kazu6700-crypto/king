"""v1.3.17 — master 전용 '사업자 승인 관리' + 사업자 권한 승인제(잠금) 검증.

- master(유용호 · 01067001331)에게만: 홈 상단 배너 · ⚙ 설정 카드 · 관리자 화면 상단 버튼
- 일반·미승인·근무자·비로그인 화면에서는 세 진입점 모두 숨김
- 미승인 사업자(role=admin · adminApproved≠true): 관리자 화면 진입·캠프 생성 차단 + 승인 대기 안내
- 사업자 가입신청(submitBizUpgrade): 진위확인 후에도 adminRequested=true · adminApproved=false 로만 저장
- master 승인 → 영속(PATCH king_users.profile) → 그 계정이 동기화하면 관리자 진입 성공
- 승인 해제 → 다시 차단
- 근무자 기능(출퇴근 QR · 내 급여 · 금액 숨기기)은 승인 여부와 무관하게 정상
- master 본인은 승인 해제 불가(행 보호)
- 10개 언어 i18n · 360px 레이아웃 · 콘솔 에러 0 · 운영 Supabase 쓰기 0(모든 요청 가짜 응답)
"""
import asyncio, json, os, re, subprocess, sys
from playwright.async_api import async_playwright

OUT = "/workspace/downloads/chulgeunwang-v1317"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8818
BASE = f"http://127.0.0.1:{PORT}/index.html"

# 이 샌드박스는 시스템 라이브러리가 없어 기본 headless shell 이 뜨지 않는다.
# full chrome + 추출한 라이브러리가 있으면 그걸 쓰고, 없으면 기본 런처로 돌린다.
GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    # Playwright 드라이버가 시작하기 전에 넣어야 브라우저 자식 프로세스까지 전달된다
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME_CANDIDATES = [
    os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome"),
]


def browser_launch_args():
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            kw["executable_path"] = c
            return kw
    return kw

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "kakaoId": "5228290276",
          "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True, "nationality": "KR"}
MASTER_KEY = "kakao:5228290276"

PENDING = {"name": "김사업", "phone": "01033334444", "role": "admin", "kakaoId": "8000001",
           "bizNo": "211-23-45678", "bizName": "김사업상사", "bizVerified": True,
           "adminRequested": True, "adminRequestedAt": "2026-12-10T09:12:00.000Z", "adminApproved": False,
           "nationality": "KR"}
PENDING_KEY = "kakao:8000001"

APPROVED = {"name": "박승인", "phone": "01077778888", "role": "admin", "kakaoId": "8000002",
            "bizNo": "123-45-67890", "bizName": "박승인물산", "bizVerified": True,
            "adminRequested": True, "adminRequestedAt": "2026-12-09T02:00:00.000Z", "adminApproved": True,
            "nationality": "KR"}
APPROVED_KEY = "kakao:8000002"

WORKER = {"name": "이근무", "phone": "01055556666", "role": "worker", "kakaoId": "8000003",
          "workerType": "일반직", "gender": "M", "nationality": "KR"}
WORKER_KEY = "kakao:8000003"

VALID_BIZ = "2112345678"   # 체크섬 통과(211234567 + 검증숫자 8)

LANGS = ["ko", "en", "vi", "zh", "th", "id", "km", "uz", "mn", "ne"]
AP_KEYS = ["master.title", "master.banner_desc", "master.set_card", "master.set_note", "master.open_btn",
           "master.pending_n", "admin.master_btn", "ap.desc", "ap.tab_pending", "ap.tab_approved", "ap.tab_all",
           "ap.search", "ap.approve", "ap.revoke", "ap.st_pending", "ap.st_approved", "ap.st_none", "ap.st_master",
           "ap.empty", "ap.loading", "ap.fail", "ap.approved_toast", "ap.revoked_toast", "ap.master_guard",
           "ap.save_fail", "ap.pending_at", "pending.title", "pending.body", "pending.body_none",
           "pending.apply", "help.master.set"]

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def row(user, key, is_master=False):
    return {
        "user_key": key,
        "kakao_id": user.get("kakaoId"),
        "name": user.get("name"),
        "phone": user.get("phone"),
        "role": user.get("role", "worker"),
        "biz_no": user.get("bizNo"),
        "biz_name": user.get("bizName"),
        "is_master": bool(is_master),
        "profile": dict(user),
        "created_at": "2026-12-09T00:00:00.000Z",
    }


class FakeDB:
    """Supabase REST 흉내 — 시드는 고정, 쓰기는 실제처럼 저장하되 밖으로 나가지 않는다(운영 DB 보호)."""

    def __init__(self, users=None):
        self.users = users if users is not None else [
            row(MASTER, MASTER_KEY, True),
            row(PENDING, PENDING_KEY),
            row(APPROVED, APPROVED_KEY),
            row(WORKER, WORKER_KEY),
        ]
        self.patches, self.posts, self.gets, self.urls = [], [], [], []

    def find(self, key):
        for r in self.users:
            if r["user_key"] == key:
                return r
        return None

    async def handle(self, route):
        req = route.request
        url = req.url
        self.urls.append(url)
        q = url.split("?", 1)[1] if "?" in url else ""
        if "king_users" in url:
            if req.method == "GET":
                self.gets.append(url)
                m = re.search(r"user_key=eq\.([^&]+)", q)
                if m:
                    key = urllib_unquote(m.group(1))
                    r = self.find(key)
                    body = json.dumps([r] if r else [], ensure_ascii=False)
                else:
                    body = json.dumps(self.users, ensure_ascii=False)
                return await route.fulfill(status=200, content_type="application/json", body=body)
            if req.method == "PATCH":
                m = re.search(r"user_key=eq\.([^&]+)", q)
                key = urllib_unquote(m.group(1)) if m else ""
                data = json.loads(req.post_data or "{}")
                self.patches.append({"key": key, "body": data})
                r = self.find(key)
                if r:
                    if isinstance(data.get("profile"), dict):
                        r["profile"] = data["profile"]
                    if data.get("role"):
                        r["role"] = data["role"]
                return await route.fulfill(status=204, body="")
            if req.method == "POST":
                data = json.loads(req.post_data or "[]")
                self.posts.append({"url": url, "body": data})
                for item in (data if isinstance(data, list) else [data]):
                    key = (item or {}).get("user_key")
                    r = self.find(key) if key else None
                    if r is None and key:
                        r = {"user_key": key}
                        self.users.append(r)
                    if r is not None:
                        r.update(item)
                        if isinstance(item.get("profile"), dict):
                            r["profile"] = item["profile"]
                return await route.fulfill(status=201, content_type="application/json", body="[]")
        if req.method == "GET":
            self.gets.append(url)
            return await route.fulfill(status=200, content_type="application/json", body="[]")
        if req.method in ("POST", "PATCH", "DELETE"):
            self.posts.append({"url": url, "body": req.post_data or ""})
            return await route.fulfill(status=201 if req.method == "POST" else 204, content_type="application/json", body="[]")
        return await route.fulfill(status=200, content_type="application/json", body="[]")

    def all_text(self):
        return json.dumps({"patches": self.patches, "posts": self.posts}, ensure_ascii=False)


from urllib.parse import unquote as urllib_unquote


async def boot(p, db, user=None, lang="ko", width=360, height=800):
    b = await p.chromium.launch(**browser_launch_args())
    ctx = await b.new_context(viewport={"width": width, "height": height}, locale="ko-KR", device_scale_factor=2)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)

    async def empty_js(route):
        await route.fulfill(status=200, content_type="application/javascript", body="")

    async def empty_json(route):
        await route.fulfill(status=200, content_type="application/json", body="[]")

    for u in ("**://nominatim.openstreetmap.org/**", "**://cdn.sheetjs.com/**", "**://t1.kakaocdn.net/**"):
        await ctx.route(u, empty_js)
    await ctx.route("**://api.odcloud.kr/**", lambda route: route.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"status_code": "OK", "data": [{"valid": "01", "status": {"b_stt_cd": "01", "b_stt": "계속사업자"}}]})))
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    init = "try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}localStorage.setItem('king_lang',%s);" % json.dumps(lang)
    if user is not None:
        init += ("if(!localStorage.getItem('king_user'))localStorage.setItem('king_user',%s);"
                 % json.dumps(json.dumps(user, ensure_ascii=False)))
    await pg.add_init_script(init)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1900)
    return b, pg, errs


STATE = """() => {
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return {x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), right: +r.right.toFixed(1), b: +r.bottom.toFixed(1)}; };
  const disp = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display : null; };
  const txt = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  const home = document.getElementById('screenHome');
  const admin = document.getElementById('screenAdmin');
  const worker = document.getElementById('screenWorker');
  const settings = document.getElementById('screenSettings');
  const u = JSON.parse(localStorage.getItem('king_user') || 'null');
  return {
    banner: disp('masterBanner'), setCard: disp('masterSetCard'), adminRow: disp('adminMasterRow'),
    bannerBox: box(document.getElementById('masterBanner')),
    bannerTitle: txt('masterBannerSub'), badge: txt('masterBannerBadge'),
    badgeShown: (document.getElementById('masterBannerBadge') || {}).style.display,
    setState: txt('masterSetState'),
    home: home ? home.style.display : null, admin: admin ? admin.style.display : null,
    worker: worker ? worker.style.display : null, settings: settings ? settings.style.display : null,
    pendOpen: !!(document.getElementById('pendingModal') || {}).classList?.contains('open'),
    pendBody: txt('pendBody'), pendTitle: txt('pendTitle'),
    pendApply: (document.getElementById('pendApplyBtn') || {}).style.display,
    apOpen: !!(document.getElementById('approveModal') || {}).classList?.contains('open'),
    apRows: [...document.querySelectorAll('#apList .ap-row')].map(r => r.innerText.replace(/\\n/g, ' | ')),
    apNames: [...document.querySelectorAll('#apList .ap-row .ap-name')].map(r => r.innerText.trim()),
    apBadges: [...document.querySelectorAll('#apList .ap-badge')].map(r => r.innerText.trim()),
    apBtns: [...document.querySelectorAll('#apList .ap-btn')].map(r => r.innerText.trim()),
    apGuards: [...document.querySelectorAll('#apList .ap-guard')].map(r => r.innerText.trim()),
    apCntPending: txt('apCntPending'), apCntApproved: txt('apCntApproved'), apCntAll: txt('apCntAll'),
    apEmpty: (document.querySelector('#apList .ap-empty') || {}).innerText || '',
    apDesc: txt('apDesc'), apPlaceholder: (document.getElementById('apSearch') || {}).placeholder,
    tabs: ['apTabPending','apTabApproved','apTabAll'].map(id => { const e = document.getElementById(id);
      return e ? (e.classList.contains('on') ? 'ON:' : '') + e.innerText.trim() : null; }),
    apCard: box(document.querySelector('#approveModal .modal-card')),
    pendCard: box(document.querySelector('#pendingModal .modal-card')),
    toast: ((document.getElementById('toastBox') || {}).innerText) || '',
    docW: document.documentElement.scrollWidth,
    homeText: home ? home.innerText : '',
    adminText: admin ? admin.innerText : '',
    bodyText: document.body.innerText,
    user: u
  };
}"""


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. master 홈: 전용 진입점 3곳 ═════════════════════════════
            print("[A] master 계정 — 홈 배너 · 설정 카드 · 관리자 버튼 노출")
            db = FakeDB()
            b, pg, errs = await boot(p, db, user=MASTER)
            s = await pg.evaluate(STATE)
            print("   A", json.dumps({k: s[k] for k in ("banner", "setCard", "badge", "badgeShown", "setState", "docW")}, ensure_ascii=False))
            check("master 홈 배너 표시", s["banner"] == "flex", s["banner"])
            check("master 홈 배너 문구", s["bannerTitle"] == "승인한 사업자만 관리자 기능을 쓸 수 있어요.", s["bannerTitle"])
            check("대기 인원 배지 = 1", s["badge"] == "1" and s["badgeShown"] == "flex", (s["badge"], s["badgeShown"]))
            check("배너 360px 안쪽", s["bannerBox"] and s["bannerBox"]["w"] <= 360 and s["bannerBox"]["right"] <= 360.5, s["bannerBox"])
            check("360px 문서 넘침 없음", s["docW"] <= 360, s["docW"])
            await pg.screenshot(path=f"{OUT}/01-master-home.png")

            await pg.evaluate("() => openSettings()")
            await pg.wait_for_timeout(400)
            s2 = await pg.evaluate(STATE)
            check("설정 화면에 승인 관리 카드", s2["setCard"] == "block", s2["setCard"])
            check("설정 카드에 대기 인원 표시", s2["setState"] == "승인 대기 1명", s2["setState"])
            await pg.screenshot(path=f"{OUT}/02-master-settings.png", full_page=True)

            await pg.evaluate("() => goHome(); openRole('admin')")
            await pg.wait_for_timeout(700)
            s3 = await pg.evaluate(STATE)
            check("master 관리자 화면 진입", s3["admin"] == "block", s3["admin"])
            check("관리자 화면 상단 승인 관리 버튼", s3["adminRow"] == "block", s3["adminRow"])
            await pg.screenshot(path=f"{OUT}/03-master-admin.png")

            # ══ B. master 승인 관리 목록 ═════════════════════════════════
            print("[B] 승인 관리 목록 — 대기 필터 · 상태 · master 보호 · 검색")
            await pg.evaluate("() => openApprove()")
            await pg.wait_for_timeout(900)
            m = await pg.evaluate(STATE)
            print("   B", json.dumps({k: m[k] for k in ("apRows", "apCntPending", "apCntApproved", "apCntAll", "tabs")}, ensure_ascii=False))
            check("모달 열림", m["apOpen"] is True, m["apOpen"])
            tabs_flat = " ".join((x or "").replace("\n", " ") for x in m["tabs"])
            check("기본 필터 = 승인 대기", "ON:승인 대기 1" in tabs_flat, m["tabs"])
            check("대기 1 · 승인 2(master+박승인) · 전체 4", (m["apCntPending"], m["apCntApproved"], m["apCntAll"]) == ("1", "2", "4"),
                  (m["apCntPending"], m["apCntApproved"], m["apCntAll"]))
            check("대기 탭에는 김사업만", len(m["apRows"]) == 1 and "김사업" in m["apRows"][0], m["apRows"])
            check("행에 연락처·사업자번호·신청일", all(x in m["apRows"][0] for x in ("01033334444", "211-23-45678", "2026-12-10")), m["apRows"])
            check("승인 버튼 표시", m["apBtns"] == ["승인"], m["apBtns"])
            check("모달 안내 문구", "승인" in (m["apDesc"] or "") and "해제" in (m["apDesc"] or ""), m["apDesc"])
            check("검색 placeholder", m["apPlaceholder"] == "이름·전화번호 검색", m["apPlaceholder"])
            check("모달 카드 360px 안", m["apCard"]["w"] <= 366 and m["docW"] <= 362, (m["apCard"], m["docW"]))
            await pg.screenshot(path=f"{OUT}/04-approve-pending.png")

            # 전체 탭 — master 행은 보호
            await pg.evaluate("() => setApproveFilter('all')")
            await pg.wait_for_timeout(400)
            al = await pg.evaluate(STATE)
            print("   B-ALL", json.dumps({"names": al["apNames"], "btns": al["apBtns"], "guards": al["apGuards"]}, ensure_ascii=False))
            check("전체 탭 4명", len(al["apRows"]) == 4, al["apRows"])
            check("master 행은 '마스터'로 보호", all("마스터" in g for g in al["apGuards"]) and len(al["apGuards"]) == 1, al["apGuards"])
            check("master 행에는 승인/해제 버튼 없음", len(al["apBtns"]) == 3, al["apBtns"])
            check("승인됨 행은 '승인 해제' 버튼", "승인 해제" in al["apBtns"], al["apBtns"])
            check("상태 배지 3종", any("승인 대기" in x for x in al["apBadges"]) and any(x == "승인됨" for x in al["apBadges"]) and any("신청 전" in x for x in al["apBadges"]), al["apBadges"])
            await pg.screenshot(path=f"{OUT}/05-approve-all.png")

            # 검색
            await pg.fill("#apSearch", "01077778888")
            await pg.wait_for_timeout(300)
            sr = await pg.evaluate(STATE)
            check("전화번호 검색", len(sr["apRows"]) == 1 and "박승인" in sr["apRows"][0], sr["apRows"])
            await pg.fill("#apSearch", "없는사람")
            await pg.wait_for_timeout(250)
            sr2 = await pg.evaluate(STATE)
            check("결과 없음 안내", sr2["apEmpty"] == "표시할 계정이 없어요.", sr2["apEmpty"])
            await pg.fill("#apSearch", "")
            await pg.wait_for_timeout(200)

            # ══ C. master 승인 → 영속(PATCH) ══════════════════════════════
            print("[C] 승인 버튼 — PATCH 영속 · 목록/배지 즉시 갱신")
            await pg.evaluate("() => setApproveFilter('pending')")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => approveUser('kakao:8000001', 1)")
            await pg.wait_for_timeout(900)
            c = await pg.evaluate(STATE)
            print("   C", json.dumps({"patches": db.patches, "cnt": (c["apCntPending"], c["apCntApproved"]), "toast": c["toast"]}, ensure_ascii=False))
            check("PATCH 1회", len(db.patches) == 1, db.patches)
            check("PATCH 대상 = 김사업 키", db.patches and db.patches[0]["key"] == PENDING_KEY, db.patches)
            prof = (db.patches[0]["body"] or {}).get("profile") or {}
            check("profile.adminApproved = true", prof.get("adminApproved") is True, prof.get("adminApproved"))
            check("profile.adminRequested = false(처리됨)", prof.get("adminRequested") is False, prof.get("adminRequested"))
            check("role = admin", (db.patches[0]["body"] or {}).get("role") == "admin", db.patches[0]["body"])
            check("승인 시각 기록", bool(prof.get("adminApprovedAt")), prof.get("adminApprovedAt"))
            check("대기 0 · 승인 3으로 갱신", (c["apCntPending"], c["apCntApproved"]) == ("0", "3"), (c["apCntPending"], c["apCntApproved"]))
            check("대기 목록 비워짐", c["apEmpty"] == "표시할 계정이 없어요.", c["apRows"])
            check("승인 토스트", "김사업" in (c["toast"] or "") and "승인" in (c["toast"] or ""), c["toast"])
            await pg.screenshot(path=f"{OUT}/06-approved.png")

            # ══ D. 승인 해제 ═════════════════════════════════════════════
            print("[D] 승인 해제 — 다시 잠금")
            await pg.evaluate("() => setApproveFilter('approved')")
            await pg.wait_for_timeout(400)
            ap = await pg.evaluate(STATE)
            check("승인됨 탭 3명(master 포함)", len(ap["apRows"]) == 3, ap["apNames"])
            await pg.evaluate("() => approveUser('kakao:8000002', 0)")
            await pg.wait_for_timeout(900)
            d = await pg.evaluate(STATE)
            check("해제 PATCH 발생", len(db.patches) == 2 and db.patches[1]["key"] == APPROVED_KEY, db.patches)
            prof2 = (db.patches[1]["body"] or {}).get("profile") or {}
            check("해제 → adminApproved false", prof2.get("adminApproved") is False, prof2.get("adminApproved"))
            check("해제 후 승인 2(master+김사업) · 대기 1", (d["apCntPending"], d["apCntApproved"]) == ("1", "2"), (d["apCntPending"], d["apCntApproved"]))
            check("해제 토스트", "박승인" in (d["toast"] or "") and "해제" in (d["toast"] or ""), d["toast"])
            await pg.screenshot(path=f"{OUT}/07-revoked.png")

            # master 보호 — 대기 탭에서 자기 자신은 애초에 승인 버튼이 없다
            await pg.evaluate("() => approveUser('kakao:5228290276', 0)")
            await pg.wait_for_timeout(400)
            g = await pg.evaluate(STATE)
            check("master 해제 시도 → PATCH 없음", len(db.patches) == 2, len(db.patches))
            check("master 해제 시도 → 경고 토스트", "마스터" in (g["toast"] or ""), g["toast"])
            await pg.evaluate("() => closeApprove()")
            check("A~D 콘솔 에러 0", not errs, errs[:3])
            await b.close()

            # ══ E. 미승인 사업자 — 차단 ══════════════════════════════════
            print("[E] 미승인 사업자(대기) — 관리자 진입·캠프 생성 차단")
            db2 = FakeDB()
            b, pg, errs = await boot(p, db2, user=PENDING)
            e0 = await pg.evaluate(STATE)
            check("미승인 계정엔 홈 배너 없음", e0["banner"] == "none", e0["banner"])
            check("미승인 계정엔 설정 카드 없음", e0["setCard"] == "none", e0["setCard"])
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(500)
            e1 = await pg.evaluate(STATE)
            print("   E", json.dumps({k: e1[k] for k in ("admin", "pendOpen", "pendBody", "pendApply")}, ensure_ascii=False))
            check("관리자 화면 안 열림", e1["admin"] != "block", e1["admin"])
            check("승인 대기 안내 모달", e1["pendOpen"] is True, e1["pendOpen"])
            check("안내 문구", e1["pendBody"].startswith("사업자 권한 승인 대기 중이에요. 관리자 승인 후 사용할 수 있어요."), e1["pendBody"])
            check("신청일 표시", "2026-12-10" in e1["pendBody"], e1["pendBody"])
            check("이미 신청했으므로 신청 버튼 숨김", e1["pendApply"] == "none", e1["pendApply"])
            check("모달 360px 안", e1["pendCard"]["w"] <= 366 and e1["docW"] <= 362, (e1["pendCard"], e1["docW"]))
            await pg.screenshot(path=f"{OUT}/08-pending-user.png")

            await pg.evaluate("() => closePending(); openRole('admin')")
            await pg.wait_for_timeout(500)
            e2 = await pg.evaluate(STATE)
            check("openRole('admin') 직접 호출도 차단", e2["admin"] != "block" and e2["pendOpen"] is True, (e2["admin"], e2["pendOpen"]))

            await pg.evaluate("() => closePending(); openRole('admin'); createWorkspace()")
            await pg.wait_for_timeout(700)
            e3 = await pg.evaluate(STATE)
            ws = await pg.evaluate("() => JSON.parse(localStorage.getItem('king_workspaces') || '[]').length")
            check("캠프 생성 차단(로컬 0건)", ws == 0, ws)
            check("캠프 생성 시에도 승인 안내", e3["pendOpen"] is True, e3["pendOpen"])

            # 근무자 기능은 그대로
            await pg.evaluate("() => closePending(); openRole('worker')")
            await pg.wait_for_timeout(600)
            e4 = await pg.evaluate(STATE)
            check("근무자 화면 정상 진입", e4["worker"] == "block", e4["worker"])
            check("근무자 화면에 승인 관리 버튼 없음", "승인 관리" not in (e4["bodyText"] or ""), "승인 관리 노출")
            await pg.screenshot(path=f"{OUT}/09-worker-ok.png", full_page=True)
            check("E 콘솔 에러 0", not errs, errs[:3])
            await b.close()

            # ══ F. master 승인 → 그 계정 관리자 진입 성공 ═════════════════
            print("[F] 승인 후 — 그 계정이 동기화하면 관리자 진입 성공")
            approved_later = dict(PENDING)
            approved_later["adminApproved"] = True
            db3 = FakeDB(users=[
                row(MASTER, MASTER_KEY, True),
                row(approved_later, PENDING_KEY),
                row(WORKER, WORKER_KEY),
            ])
            stale = dict(PENDING)          # 기기에는 예전 상태(미승인)가 남아 있다
            stale["adminApproved"] = False
            b, pg, errs = await boot(p, db3, user=stale)
            await pg.wait_for_timeout(900)
            f0 = await pg.evaluate(STATE)
            print("   F", json.dumps({"localApproved": (f0["user"] or {}).get("adminApproved")}, ensure_ascii=False))
            check("동기화로 기기 상태가 승인됨으로 갱신", (f0["user"] or {}).get("adminApproved") is True, (f0["user"] or {}).get("adminApproved"))
            saved = [x for x in db3.posts if "king_users" in x["url"]]
            print("   F-posts", json.dumps([x["body"] for x in saved][-1:], ensure_ascii=False)[:400])
            check("승인 상태를 덮어쓰지 않고 저장", bool(saved) and '"adminApproved": true' in json.dumps(saved[-1]["body"], ensure_ascii=False), saved[-1:])
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(800)
            f1 = await pg.evaluate(STATE)
            check("승인 계정은 관리자 화면 진입", f1["admin"] == "block", f1["admin"])
            check("승인 계정엔 master 배너 없음", f1["banner"] == "none", f1["banner"])
            check("승인 계정 관리자 화면에 승인 관리 버튼 없음", f1["adminRow"] == "none", f1["adminRow"])
            await pg.screenshot(path=f"{OUT}/10-approved-admin.png")
            check("F 콘솔 에러 0", not errs, errs[:3])
            await b.close()

            # ══ G. 사업자 가입신청 → 승인 대기 ═══════════════════════════
            print("[G] 근무자 → 사업자 가입신청: 진위확인 후에도 '승인 대기'로만 저장")
            db4 = FakeDB(users=[row(MASTER, MASTER_KEY, True), row(WORKER, WORKER_KEY)])
            b, pg, errs = await boot(p, db4, user=WORKER)
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(500)
            up = await pg.evaluate("() => document.getElementById('bizUpgradeModal').classList.contains('open')")
            check("사업자 가입신청 모달 열림", up is True, up)
            await pg.evaluate("""(v) => {
              document.getElementById('upgradeBizName').value = v.n;
              document.getElementById('upgradeBizNo').value = v.b;
              document.getElementById('upgradeBizStart').value = v.s;
            }""", {"n": "이근무", "b": VALID_BIZ, "s": "20200101"})
            await pg.evaluate("() => submitBizUpgrade()")
            await pg.wait_for_timeout(1800)
            g1 = await pg.evaluate(STATE)
            print("   G", json.dumps({"user": g1["user"], "pend": g1["pendOpen"], "admin": g1["admin"]}, ensure_ascii=False))
            u = g1["user"] or {}
            check("역할은 admin 으로 기록", u.get("role") == "admin", u.get("role"))
            check("adminRequested = true", u.get("adminRequested") is True, u.get("adminRequested"))
            check("adminApproved = false", u.get("adminApproved") is False, u.get("adminApproved"))
            check("신청 시각 기록", bool(u.get("adminRequestedAt")), u.get("adminRequestedAt"))
            check("진위확인 결과 저장", u.get("bizVerified") is True and u.get("bizNo") == "211-23-45678", (u.get("bizVerified"), u.get("bizNo")))
            check("관리자 화면은 열리지 않음", g1["admin"] != "block", g1["admin"])
            check("승인 대기 안내 표시", g1["pendOpen"] is True, g1["pendOpen"])
            check("신청 접수 토스트", "접수" in (g1["toast"] or ""), g1["toast"])
            body_txt = json.dumps([x["body"] for x in db4.posts], ensure_ascii=False)
            check("DB 저장에도 adminApproved false", '"adminApproved": false' in body_txt, body_txt[:160])
            await pg.screenshot(path=f"{OUT}/11-biz-request.png")
            check("G 콘솔 에러 0", not errs, errs[:3])
            await b.close()

            # ══ H. 비로그인 화면 — 어떤 진입점도 없다 ════════════════════
            print("[H] 비로그인 — master UI 전부 숨김")
            db5 = FakeDB()
            b, pg, errs = await boot(p, db5, user=None)
            h = await pg.evaluate(STATE)
            check("비로그인 홈 배너 숨김", h["banner"] == "none", h["banner"])
            check("비로그인 승인 관리 문구 없음", "사업자 승인 관리" not in (h["bodyText"] or ""), "노출")
            await pg.evaluate("() => openApprove()")
            await pg.wait_for_timeout(300)
            h2 = await pg.evaluate(STATE)
            check("비로그인 openApprove 차단", h2["apOpen"] is False, h2["apOpen"])
            check("H 콘솔 에러 0", not errs, errs[:3])
            await b.close()

            # ══ I. 10개 언어 ════════════════════════════════════════════
            print("[I] 10개 언어 — 새 키 누락/영어·한국어 폴백 없음")
            for lang in LANGS:
                dbl = FakeDB()
                b, pg, errs = await boot(p, dbl, user=MASTER, lang=lang)
                await pg.evaluate("() => openApprove()")
                await pg.wait_for_timeout(700)
                t = await pg.evaluate("""() => ({
                  banner: document.getElementById('masterBannerSub').textContent.trim(),
                  tabs: [...document.querySelectorAll('.ap-tab span')].map(e => e.textContent.trim()),
                  search: (document.getElementById('apSearch')||{}).placeholder,
                  approve: (document.querySelector('#apList .ap-btn')||{}).innerText,
                  keys: (() => { const bad = [];
                    %s.forEach(k => { const v = t(k, {name:'N', n:1, d:'D'});
                      if (!v || v === k || /^[a-z]+\\./i.test(v)) bad.push(k); });
                    return bad; })()
                })""" % json.dumps(AP_KEYS), )
                bad = t["keys"]
                print("   ", lang, json.dumps({"banner": t["banner"], "approve": t["approve"]}, ensure_ascii=False))
                check(f"[{lang}] 새 i18n 키 {len(AP_KEYS)}개 모두 번역", not bad, bad)
                if lang != "ko":
                    check(f"[{lang}] 배너가 한국어 그대로가 아님", t["banner"] != "승인한 사업자만 관리자 기능을 쓸 수 있어요.", t["banner"])
                    check(f"[{lang}] 승인 버튼 번역", t["approve"] != "승인", t["approve"])
                check(f"[{lang}] 콘솔 에러 0", not errs, errs[:2])
                if lang in ("en", "vi"):
                    await pg.screenshot(path=f"{OUT}/12-lang-{lang}.png")
                await b.close()

            # ══ J. 운영 DB 쓰기 0 · 정리 ═════════════════════════════════
            print("[J] 운영 Supabase 쓰기 0 (모든 요청은 가짜 응답으로 처리)")
            check("모든 요청이 가짜 호스트", all(u.startswith("https://sojlcsdrmgqxykokocoj.supabase.co/") for u in db.urls), db.urls[:2])

    finally:
        srv.terminate()

    print("\n" + ("✅ ALL PASS" if not fails else f"❌ {len(fails)} FAIL"))
    if fails:
        for f in fails:
            print("  -", f)
        sys.exit(1)


asyncio.run(main())

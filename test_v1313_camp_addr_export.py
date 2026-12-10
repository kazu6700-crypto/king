"""v1.3.13 — 베이스캠프명 표기 · 시/읍면리 간단 주소 · 일일 출근현황 엑셀 내보내기 검증.

- 캠프 현황 카드·일일 출근현황·근무자 현장 출근 등록의 캠프명이 `베이스캠프명 : {이름}`
- 캠프명 옆/아래에 `이천시 백사면 모전리` 형식 간단 주소(도 이름·번지 제외)
- 기존 캠프(좌표만 있음) 백그라운드 역지오코딩 1회 + 캐시로 중복 호출 없음
- 주소 없는 캠프(GPS 없음/실패)는 빈 문자열 — 깨진 문구 없음
- `📋 일일 출근현황`의 `📊 엑셀 내보내기` → .xlsx 공유/저장, 파일 내용(요약·상세), CSV 폴백
- 10개 언어 · 360px 넘침/겹침 없음 · 콘솔 에러 0 · 운영 Supabase 쓰기 0(가짜 응답)
"""
import asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright

# 이 샌드박스는 시스템 라이브러리가 없어 기본 headless shell 이 뜨지 않는다.
GLIBS = "/workspace/tmp/glibs/usr/lib/x86_64-linux-gnu"
if os.path.isdir(GLIBS):
    os.environ["LD_LIBRARY_PATH"] = GLIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
def _launch_kw():
    return {"executable_path": CHROME} if os.path.exists(CHROME) else {}

OUT = "/workspace/downloads/chulgeunwang-v1313"
os.makedirs(OUT, exist_ok=True)
ROOT = "/workspace/work/attendance/king-repo"
PORT = 8795
BASE = f"http://127.0.0.1:{PORT}/index.html"
DATE = "2026-12-10"

MASTER = {"name": "유용호", "phone": "01067001331", "role": "admin", "birth6": "830918", "nationality": "KR",
          "kakaoId": "5228290276", "skinTier": 3, "bizNo": "010-670-01331", "bizName": "유용호", "bizVerified": True}
WORKER = {"name": "응우옌 반 아", "phone": "01011112222", "role": "worker", "birth6": "950312", "nationality": "VN"}
OWNER = "kakao:5228290276"
PAYS = {"일반직": 150000, "특수보직1": 180000, "특수보직2": 220000}
ADDR = "이천시 백사면 모전리"
WS = [
    {"id": "ws1", "date": DATE, "name": "1번", "gps": {"lat": 37.3055, "lng": 127.4660}, "gpsRadius": 150,
     "pays": PAYS, "shortAddress": ADDR, "ownerKey": OWNER},
    {"id": "ws2", "date": DATE, "name": "2번", "gps": None, "gpsRadius": 150,
     "pays": PAYS, "ownerKey": OWNER},
    # 좌표는 있는데 주소가 비어 있는 기존 캠프 → 백그라운드 역지오코딩 대상
    {"id": "ws3", "date": DATE, "name": "3번", "gps": {"lat": 37.3163, "lng": 127.4631}, "gpsRadius": 150,
     "pays": PAYS, "ownerKey": OWNER},
]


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
    lee = base("d", "리 싸오린", "01044445555", "일반직", 0)
    lee.update({"status": "waiting", "check_in_time": None, "check_out_time": None})
    return [kim, ng, park, lee]


NOMINATIM = {"place_id": 1, "display_name": "이여로100번길, 모전리, 백사면, 이천시, 경기도, 17316, 대한민국",
             "address": {"road": "이여로100번길", "village": "모전리", "town": "백사면", "city": "이천시",
                         "province": "경기도", "postcode": "17316", "country": "대한민국", "country_code": "kr"}}

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name + ((" | " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


class FakeDB:
    """Supabase REST 흉내 — 시드한 행을 GET 으로 돌려주고, 쓰기는 저장 + 기록만 한다."""

    def __init__(self):
        self.ws = ws_rows()
        self.att = att_rows()
        self.posts = []
        self.deletes = []
        self.gets = []

    async def handle(self, route):
        req = route.request
        url = req.url
        if req.method == "GET":
            self.gets.append(url)
            if "king_workspaces" in url:
                body = json.dumps(self.ws, ensure_ascii=False)
            elif "king_attendance" in url:
                body = json.dumps(self.att, ensure_ascii=False)
            else:
                body = "[]"
            return await route.fulfill(status=200, content_type="application/json", body=body)
        if req.method == "DELETE":
            self.deletes.append(url)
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

    def att_posts(self):
        return [p for p in self.posts if "king_attendance" in p["url"]]

    def ws_posts(self):
        return [p for p in self.posts if "king_workspaces" in p["url"]]


class FakeGeo:
    def __init__(self):
        self.calls = []

    async def handle(self, route):
        self.calls.append(route.request.url)
        return await route.fulfill(status=200, content_type="application/json",
                                   headers={"access-control-allow-origin": "*"},
                                   body=json.dumps(NOMINATIM, ensure_ascii=False))


SHARE_STUB = """
try {
  window.__shared = [];
  Object.defineProperty(navigator, 'canShare', {configurable: true, value: (d) => !!(d && d.files && d.files.length)});
  Object.defineProperty(navigator, 'share', {configurable: true, value: async (d) => {
    window.__shared.push({title: d.title || '', text: d.text || '',
      files: (d.files || []).map(f => ({name: f.name, type: f.type, size: f.size}))});
  }});
} catch (e) { window.__shareErr = String(e); }
"""


async def boot(p, db, geo, user, ws, logs, prereg, share=False, block_xlsx=False):
    b = await p.chromium.launch(**_launch_kw())
    ctx = await b.new_context(viewport={"width": 360, "height": 900}, locale="ko-KR", device_scale_factor=2,
                              accept_downloads=True)
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", db.handle)
    await ctx.route("**://nominatim.openstreetmap.org/**", geo.handle)
    if block_xlsx:
        await ctx.route("**://cdn.sheetjs.com/**", lambda r: r.abort())
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    downloads = []
    pg.on("download", lambda d: downloads.append(d.suggested_filename))
    init = ("try{sessionStorage.setItem('king_intro_seen','1');}catch(e){}"
            "localStorage.setItem('king_user',%s);"
            "localStorage.setItem('king_workspaces',%s);"
            "localStorage.setItem('king_logs',%s);"
            "localStorage.setItem('king_prereg',%s);" % (
                json.dumps(json.dumps(user, ensure_ascii=False)),
                json.dumps(json.dumps(ws, ensure_ascii=False)),
                json.dumps(json.dumps(logs, ensure_ascii=False)),
                json.dumps(json.dumps(prereg, ensure_ascii=False))))
    if share:
        init += SHARE_STUB
    await pg.add_init_script(init)
    await pg.goto(BASE)
    await pg.wait_for_timeout(1600)
    return b, pg, errs, downloads


async def open_daily(pg):
    await pg.evaluate("() => enterAdmin()")
    await pg.wait_for_timeout(1500)
    await pg.evaluate("() => switchAdminTab('daily')")
    await pg.wait_for_timeout(700)
    await pg.evaluate(f"() => {{ const el=document.getElementById('dailyDate'); el.value='{DATE}'; onDailyDateChange(); }}")
    await pg.wait_for_timeout(900)


async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(1.0)
    try:
        async with async_playwright() as p:
            # ══ A. 버전 · 캠프 현황 카드 (베이스캠프명 : 1번 + 주소) ═══════
            print("[A] 버전 · 캠프 현황")
            db, geo = FakeDB(), FakeGeo()
            b, pg, errs, dls = await boot(p, db, geo, MASTER, WS, [], [], share=True)
            check("버전 v1.3.20(인트로)", (await pg.evaluate("() => document.querySelector('.intro-ver').textContent")).strip() == "v1.3.20")
            check("버전 v1.3.20(DB 배지)", "v1.3.20" in (await pg.evaluate("() => document.getElementById('dbBadge').textContent")))
            await pg.evaluate("() => enterAdmin()")
            await pg.wait_for_timeout(1800)

            cards = await pg.evaluate("""() => [...document.querySelectorAll('#wsList .ws-item')].map(c => ({
              name: (c.querySelector('.ws-name')||{}).textContent || '',
              addr: (c.querySelector('.ws-addr')||{}).textContent || '',
              hasAddrBox: !!c.querySelector('.ws-addr'),
              right: c.getBoundingClientRect().right,
              nameLines: (() => {const n=c.querySelector('.ws-name'); return n ? Math.round(n.getBoundingClientRect().height/parseFloat(getComputedStyle(n).lineHeight||20)) : 0;})()
            }))""")
            print("   CARDS", json.dumps(cards, ensure_ascii=False))
            check("카드 3개", len(cards) == 3, len(cards))
            by_name = {c["name"]: c for c in cards}
            check("1번 카드 = '베이스캠프명 : 1번'", "베이스캠프명 : 1번" in by_name, list(by_name))
            check("2번 카드 = '베이스캠프명 : 2번'", "베이스캠프명 : 2번" in by_name, list(by_name))
            c1 = by_name.get("베이스캠프명 : 1번", {})
            check("1번 카드 주소 = 📍 이천시 백사면 모전리", ADDR in c1.get("addr", ""), c1.get("addr"))
            check("주소에 도 이름·번지 없음", "경기도" not in c1.get("addr", "") and "17316" not in c1.get("addr", ""), c1.get("addr"))
            c2 = by_name.get("베이스캠프명 : 2번", {})
            check("GPS 없는 2번 카드 → 주소 상자 없음", c2.get("hasAddrBox") is False and c2.get("addr") == "", c2)
            check("카드가 360px 안에 있음", all(c["right"] <= 361 for c in cards), [c["right"] for c in cards])
            check("카드 제목 2줄 안", all(c["nameLines"] <= 2 for c in cards), [c["nameLines"] for c in cards])
            doc_w = await pg.evaluate("() => document.documentElement.scrollWidth")
            check("가로 넘침 없음(360)", doc_w <= 362, doc_w)
            await pg.screenshot(path=f"{OUT}/01-camps-basecamp-addr-ko.png", full_page=True)

            # 3번(주소 없던 기존 캠프) 백그라운드 채움
            await pg.wait_for_timeout(2500)
            ws_now = await pg.evaluate("() => JSON.parse(localStorage.getItem('king_workspaces')||'[]')")
            ws3 = [w for w in ws_now if w["id"] == "ws3"]
            check("기존 캠프(3번) 주소 백그라운드 채움", bool(ws3 and ws3[0].get("shortAddress") == ADDR),
                  ws3 and ws3[0].get("shortAddress"))
            check("역지오코딩은 주소 없는 캠프 1회만", len(geo.calls) == 1, geo.calls)
            cache = await pg.evaluate("() => JSON.parse(localStorage.getItem('king_addr_cache_v1')||'{}')")
            check("주소 캐시 저장", len(cache) >= 1, cache)
            n_before = len(geo.calls)
            same = await pg.evaluate("() => reverseShortAddress(37.3163, 127.4631)")
            await pg.wait_for_timeout(400)
            check("캐시가 있으면 같은 좌표는 재요청 없음", len(geo.calls) == n_before, (len(geo.calls), n_before))
            check("캐시 값으로 주소 반환", same == ADDR, same)
            check("좌표 없으면 빈 문자열", (await pg.evaluate("() => reverseShortAddress(NaN, null)")) == "")
            # 저장 형식: DB jsonb(pay_rates)에 shortAddress 로 실린다
            persist = await pg.evaluate("""() => {
              const w = getWorkspaces().find(x => x.id === 'ws1');
              const row = wsToRow(w, w.ownerKey);
              const back = rowToWs(row);
              return {rate: row.pay_rates.shortAddress || '', back: back.shortAddress || '',
                      pays: Object.keys(back.pays||{}), pinLeak: ('spPinHash' in (back.pays||{}))};
            }""")
            print("   PERSIST", json.dumps(persist, ensure_ascii=False))
            check("DB 저장에 shortAddress 포함", persist["rate"] == ADDR, persist)
            check("DB에서 읽어도 shortAddress 복원", persist["back"] == ADDR, persist)
            check("주소가 일당 표에 섞이지 않음", sorted(persist["pays"]) == ["일반직", "특수보직1", "특수보직2"], persist)

            # ══ B. 주소 포맷 단위 검사 (시/군 + 읍/면/리, 도 이름 제외) ══
            print("[B] 주소 포맷")
            fmt = await pg.evaluate("""() => ({
              icheon: shortAddressFromParts({road:'이여로100번길', village:'모전리', town:'백사면', city:'이천시', province:'경기도', postcode:'17316'}),
              seoul: shortAddressFromParts({road:'세종대로', quarter:'태평로1가', suburb:'명동', borough:'중구', city:'서울특별시'}),
              suwon: shortAddressFromParts({road:'효원로249번길', quarter:'인계동', city_district:'팔달구', city:'수원시', province:'경기도'}),
              onlyDo: shortAddressFromParts({province:'경기도'}),
              none: shortAddressFromParts(null)
            })""")
            print("   FMT", json.dumps(fmt, ensure_ascii=False))
            check("이천시 백사면 모전리", fmt["icheon"] == ADDR, fmt["icheon"])
            check("서울특별시 중구 명동", fmt["seoul"] == "서울특별시 중구 명동", fmt["seoul"])
            check("수원시 팔달구 인계동", fmt["suwon"] == "수원시 팔달구 인계동", fmt["suwon"])
            check("도 이름만이면 빈 문자열", fmt["onlyDo"] == "", fmt["onlyDo"])
            check("주소 없으면 빈 문자열", fmt["none"] == "", fmt["none"])

            # 새 캠프 만들 때 고른 좌표의 간단 주소 미리보기
            await pg.evaluate("() => switchAdminTab('create')")
            await pg.wait_for_timeout(500)
            await pg.evaluate("""() => { const la=document.getElementById('wsGpsLat'); const ln=document.getElementById('wsGpsLng');
              la.value='37.30550'; ln.value='127.46600'; onManualCoord(); }""")
            await pg.wait_for_timeout(2200)
            prev = await pg.evaluate("() => ({txt:(document.getElementById('wsAddrPreview')||{}).textContent||'', shown:(document.getElementById('wsAddrPreview')||{}).style.display})")
            print("   PREVIEW", json.dumps(prev, ensure_ascii=False))
            check("새 캠프 주소 미리보기 표시", prev["shown"] == "block" and ADDR in prev["txt"], prev)

            # ══ C. 일일 출근현황 — 캠프명 + 주소 표시, 엑셀 버튼 ═════════
            print("[C] 일일 출근현황")
            await open_daily(pg)
            daily = await pg.evaluate("""() => ({
              rows: [...document.querySelectorAll('#dailyListBox .daily-row')].map(r => ({
                camp: (r.querySelector('.dr-camp')||{}).textContent || '',
                sub: (r.querySelector('.dr-sub')||{}).textContent || '',
                name: (r.querySelector('.dr-top b')||{}).textContent || '',
                badge: (r.querySelector('.dr-badge')||{}).textContent || ''
              })),
              btn: (() => {const b=document.getElementById('dailyExportBtn'); if(!b) return null;
                const r=b.getBoundingClientRect(); const rb=document.getElementById('dailyRefreshBtn').getBoundingClientRect();
                return {txt:b.textContent.trim(), i18n:b.getAttribute('data-i18n'), left:r.left, right:r.right, top:r.top, bottom:r.bottom,
                        refreshLeft:rb.left, refreshTop:rb.top, h:r.height};})(),
              docw: document.documentElement.scrollWidth
            })""")
            print("   ROWS", json.dumps(daily["rows"], ensure_ascii=False))
            check("출근현황 4명 표시", len(daily["rows"]) == 4, len(daily["rows"]))
            check("행 캠프명 '베이스캠프명 : 1번'", all(r["camp"].startswith("베이스캠프명 : 1번") for r in daily["rows"]),
                  [r["camp"] for r in daily["rows"]])
            check("행에 간단 주소 표시", all(ADDR in r["camp"] for r in daily["rows"]),
                  [r["camp"] for r in daily["rows"]])
            check("퇴근완료/출근 중/출근 확정/대기 상태",
                  {"퇴근 완료", "출근 중", "출근 확정", "대기"}.issubset({r["badge"] for r in daily["rows"]}),
                  [r["badge"] for r in daily["rows"]])
            btn = daily["btn"]
            check("엑셀 내보내기 버튼 있음", btn is not None and "엑셀" in btn["txt"], btn)
            check("버튼 data-i18n=daily.export", btn and btn["i18n"] == "daily.export", btn and btn["i18n"])
            check("버튼 360px 안", btn and btn["left"] >= 0 and btn["right"] <= 361, btn)
            check("버튼 높이 28~42px", btn and 28 <= btn["h"] <= 42, btn and btn["h"])
            check("새로고침과 겹치지 않음",
                  btn and (btn["right"] <= btn["refreshLeft"] + 0.5 or btn["bottom"] <= btn["refreshTop"] + 0.5),
                  (btn and (btn["right"], btn["refreshLeft"])))
            check("일일 화면 가로 넘침 없음", daily["docw"] <= 362, daily["docw"])
            await pg.screenshot(path=f"{OUT}/02-daily-addr-export-ko.png", full_page=True)

            # 버튼 클릭 → 공유(파일) 시트 호출
            await pg.click("#dailyExportBtn")
            await pg.wait_for_timeout(1500)
            shared = await pg.evaluate("() => window.__shared || []")
            print("   SHARED", json.dumps(shared, ensure_ascii=False))
            check("공유 시트 호출 1회", len(shared) == 1, shared)
            sf = (shared[0]["files"] if shared else [{}])[0]
            check("파일 이름 출근왕_일일출근현황_2026-12-10.xlsx",
                  sf.get("name") == "출근왕_일일출근현황_2026-12-10.xlsx", sf.get("name"))
            check("xlsx MIME", "spreadsheetml" in (sf.get("type") or ""), sf.get("type"))
            check("파일 크기 > 2KB", (sf.get("size") or 0) > 2048, sf.get("size"))
            check("공유가 되면 따로 다운로드하지 않음", len(dls) == 0, dls)
            await pg.screenshot(path=f"{OUT}/03-daily-export-shared.png")

            # 출근 인원 없는 현장 → 안내만, 파일 없음
            await pg.evaluate("() => { document.getElementById('dailyCampFilter').value='2번'; onDailyCampChange(); }")
            await pg.wait_for_timeout(500)
            await pg.evaluate("() => { window.__shared = []; const t=document.getElementById('toastBox'); t.style.display='none'; t.textContent=''; }")
            await pg.click("#dailyExportBtn")
            await pg.wait_for_timeout(700)
            toast = await pg.evaluate("() => ({txt:document.getElementById('toastBox').textContent, shown:getComputedStyle(document.getElementById('toastBox')).display})")
            check("빈 현장은 내보내지 않고 안내",
                  (await pg.evaluate("() => (window.__shared||[]).length")) == 0 and "없어요" in toast["txt"] and len(dls) == 0,
                  toast)
            await pg.evaluate("() => { document.getElementById('dailyCampFilter').value='ALL'; onDailyCampChange(); }")
            await pg.wait_for_timeout(500)

            # ══ D. 저장(다운로드) 경로 — 실제 .xlsx 내용 검사 ═══════════
            print("[D] 엑셀 파일 내용")
            db2, geo2 = FakeDB(), FakeGeo()
            b2, pg2, errs2, dls2 = await boot(p, db2, geo2, MASTER, WS, [], [], share=False)
            await open_daily(pg2)
            async with pg2.expect_download(timeout=15000) as dl_info:
                await pg2.click("#dailyExportBtn")
            dl = await dl_info.value
            path = f"{OUT}/exported-daily.xlsx"
            await dl.save_as(path)
            check("다운로드 파일명", dl.suggested_filename == "출근왕_일일출근현황_2026-12-10.xlsx", dl.suggested_filename)
            check("파일 존재·크기", os.path.exists(path) and os.path.getsize(path) > 2048,
                  os.path.getsize(path) if os.path.exists(path) else "none")

            import openpyxl
            wb = openpyxl.load_workbook(path)
            check("시트 2개(요약·일일 출근현황)", wb.sheetnames[:2] == ["요약", "일일 출근현황"], wb.sheetnames)
            s1 = wb["요약"]
            s1_rows = [[c.value for c in r] for r in s1.iter_rows()]
            print("   SUMMARY", s1_rows)
            flat1 = " | ".join(" ".join(str(v) for v in row if v is not None) for row in s1_rows)
            check("요약에 날짜", DATE in flat1, flat1)
            check("요약에 베이스캠프명 1번", "베이스캠프명" in flat1 and "1번" in flat1, flat1)
            check("요약에 총 인원 4명", "4명" in flat1, flat1)
            check("요약에 일당 합계 330,000", "330000" in flat1.replace(",", ""), flat1)
            s2 = wb[wb.sheetnames[1]]
            rows2 = [[c.value for c in r] for r in s2.iter_rows()]
            head = rows2[0]
            print("   HEAD", head)
            check("헤더 11열(No·베이스캠프명·주소·성함·나이·국적·직종·상태·출근·퇴근·일당)",
                  head == ["No", "베이스캠프명", "주소", "성함", "나이", "국적", "특수직", "상태", "출근시각", "퇴근시각", "일당"], head)
            body = rows2[1:]
            check("데이터 4행", len(body) == 4, len(body))
            check("No 1~4", [r[0] for r in body] == [1, 2, 3, 4], [r[0] for r in body])
            check("주소 열이 이천시 백사면 모전리", all(r[2] == ADDR for r in body), [r[2] for r in body])
            check("캠프명 열은 이름만", all(r[1] == "1번" for r in body), [r[1] for r in body])
            names = {r[3] for r in body}
            check("성함 4명", {"김철수", "응우옌 반 아", "박영희", "리 싸오린"} == names, names)
            statuses = {r[7] for r in body}
            check("상태 값(퇴근 완료·출근 중·출근 확정·대기)", {"퇴근 완료", "출근 중", "출근 확정", "대기"} == statuses, statuses)
            kim = [r for r in body if r[3] == "김철수"][0]
            check("김철수 출근/퇴근 시각", kim[8] == "08:12:03" and kim[9] == "17:03:41", kim)
            check("김철수 일당 150000", kim[10] == 150000, kim[10])
            check("특수보직1 직종", any(r[6] == "특수보직1" for r in body), [r[6] for r in body])
            await pg2.screenshot(path=f"{OUT}/04-daily-export-downloaded.png")

            # ══ E. CSV 폴백 (SheetJS 로드 실패) ═══════════════════════
            print("[E] CSV 폴백")
            db3, geo3 = FakeDB(), FakeGeo()
            b3, pg3, errs3, dls3 = await boot(p, db3, geo3, MASTER, WS, [], [], share=False, block_xlsx=True)
            await open_daily(pg3)
            check("SheetJS 없음", (await pg3.evaluate("() => !!window.XLSX")) is False)
            async with pg3.expect_download(timeout=15000) as dl3_info:
                await pg3.click("#dailyExportBtn")
            dl3 = await dl3_info.value
            p3 = f"{OUT}/exported-daily-fallback.csv"
            await dl3.save_as(p3)
            check("CSV 파일명", dl3.suggested_filename == "출근왕_일일출근현황_2026-12-10.csv", dl3.suggested_filename)
            csv_txt = open(p3, encoding="utf-8-sig").read()
            check("CSV 머리글", '"No","베이스캠프명","주소","성함"' in csv_txt, csv_txt[:120])
            check("CSV에 이천시 백사면 모전리", ADDR in csv_txt)
            await b3.close()

            # ══ F. 10개 언어 ══════════════════════════════════════════
            print("[F] 10개 언어")
            langs = await pg.evaluate("() => LANG_LIST.map(l => l.code)")
            check("언어 10개", len(langs) == 10, langs)
            rows_len = await pg.evaluate("""() => ['basecamp.label','col.addr','col.in','col.out','daily.export','daily.sheet',
              'daily.summary','daily.total_pay','daily.export_empty','daily.export_saved','daily.export_csv']
              .map(k => [k, (I18N_ROWS[k]||[]).length])""")
            check("새 i18n 키 모두 10개 언어", all(n == 10 for _, n in rows_len), rows_len)
            seen = {}
            for code in langs:
                await pg.evaluate(f"() => setLang('{code}')")
                await pg.wait_for_timeout(300)
                seen[code] = await pg.evaluate("""() => ({
                  label: t('basecamp.label'), exportTxt: t('daily.export'),
                  btn: (document.getElementById('dailyExportBtn')||{}).textContent || '',
                  card: ((document.querySelector('#wsList .ws-name')||{}).textContent || ''),
                  daily: ((document.querySelector('#dailyListBox .dr-camp')||{}).textContent || '')
                })""")
            print("   LANGS", json.dumps(seen, ensure_ascii=False))
            check("모든 언어에서 키 이름이 그대로 노출되지 않음",
                  all(v["label"] not in ("basecamp.label", "") and v["exportTxt"] != "daily.export" for v in seen.values()),
                  {k: v["label"] for k, v in seen.items()})
            check("한국어 = 베이스캠프명", seen["ko"]["label"] == "베이스캠프명", seen["ko"]["label"])
            check("영어 = Base camp", seen["en"]["label"] == "Base camp", seen["en"]["label"])
            check("언어별 표기가 서로 다름(ko/en/vi/km)", len({seen[c]["label"] for c in ("ko", "en", "vi", "km")}) == 4,
                  {c: seen[c]["label"] for c in ("ko", "en", "vi", "km")})
            check("카드 제목도 언어 따라 바뀜", seen["en"]["card"].startswith("Base camp : 1번"), seen["en"]["card"])
            check("일일 목록도 언어 따라 바뀜", seen["en"]["daily"].startswith("Base camp : 1번"), seen["en"]["daily"])
            check("엑셀 버튼도 번역됨", seen["en"]["btn"].strip().startswith("📊 Export"), seen["en"]["btn"])
            await pg.evaluate("() => setLang('ko')")
            await pg.wait_for_timeout(400)

            # ══ G. 근무자 화면 — 현장 출근 등록도 베이스캠프명 + 주소 ═══
            print("[G] 근무자 화면")
            await pg.evaluate("() => openRole('worker')")
            await pg.wait_for_timeout(1400)
            wpre = await pg.evaluate("""() => [...document.querySelectorAll('#preRegList .calc-site-row')].map(r => ({
              title: (r.querySelector('strong')||{}).textContent || '',
              addr: (r.querySelector('.prereg-addr')||{}).textContent || ''
            }))""")
            print("   WPRE", json.dumps(wpre, ensure_ascii=False))
            check("근무자 등록 목록 캠프명", any(f"[{DATE}] 베이스캠프명 : 1번" in w["title"] for w in wpre), wpre)
            check("근무자 등록 목록 주소", any(ADDR in w["addr"] for w in wpre), wpre)
            wdoc = await pg.evaluate("() => document.documentElement.scrollWidth")
            check("근무자 화면 가로 넘침 없음", wdoc <= 362, wdoc)
            await pg.screenshot(path=f"{OUT}/05-worker-prereg-basecamp.png", full_page=True)

            # ══ H. 콘솔 에러 · DB 쓰기 ═════════════════════════════════
            print("[H] 콘솔·DB")
            errs_a = [e for e in errs if "ERR_FAILED" not in e and "Failed to load resource" not in e]
            check("콘솔/페이지 에러 0", len(errs_a) == 0, errs_a[:3])
            errs_b = [e for e in errs2 if "ERR_FAILED" not in e and "Failed to load resource" not in e]
            check("다운로드 세션 콘솔 에러 0", len(errs_b) == 0, errs_b[:3])
            check("출근 기록 DB 쓰기 0", len(db.att_posts()) == 0 and len(db2.att_posts()) == 0,
                  [p["url"] for p in db.att_posts()][:2])
            check("삭제 요청 0", len(db.deletes) == 0 and len(db2.deletes) == 0, db.deletes[:1])
            addr_posts = [p for p in db.ws_posts() if "shortAddress" in p["body"]]
            check("캠프 쓰기는 주소 백필뿐(shortAddress 포함)",
                  len(addr_posts) == len(db.ws_posts()) and len(addr_posts) <= 1,
                  (len(addr_posts), len(db.ws_posts()), [p["body"][:80] for p in db.ws_posts()]))
            check("호출은 모두 가짜 Supabase 로만", all("sojlcsdrmgqxykokocoj" in u for u in db.gets), db.gets[:2])
            await b.close()
            await b2.close()
    finally:
        srv.terminate()

    print(f"\n실패: {len(fails)}")
    for f in fails:
        print(" -", f)
    if fails:
        sys.exit(1)
    print("ALL_OK")


asyncio.run(main())

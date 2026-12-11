import asyncio, json, os
from playwright.async_api import async_playwright
OUT="/workspace/downloads/chulgeunwang-v135"; os.makedirs(OUT,exist_ok=True)
USER={"name":"유용호","phone":"01067001331","role":"admin","birth6":"830918"}
WS=[
 {"id":"ws1","date":"2026-12-10","name":"백사 물류센터 1동","gps":None,"gpsRadius":150,
  "pays":{"일반직":150000,"특수보직1":180000,"특수보직2":220000},"ownerKey":"01067001331",
  "closing":{"at":"2026-12-10T09:30:00.000Z","by":"01067001331","byName":"유용호"}},
 {"id":"ws2","date":"2026-12-11","name":"쉐프스 2동","gps":None,"gpsRadius":150,
  "pays":{"일반직":150000,"특수보직1":180000,"특수보직2":220000},"ownerKey":"01067001331"}
]
LOGS=[
 {"date":"2026-12-10","time":"08:01:00","wsName":"백사 물류센터 1동","wsId":"ws1","mode":"출근","name":"김테스트","phone":"01012345678","userName":"김테스트","userPhone":"01012345678","workerType":"특수보직1","pinVerified":True,"birth6":"830918","dailyPay":180000,"pay":180000},
 {"date":"2026-12-10","time":"17:05:00","wsName":"백사 물류센터 1동","wsId":"ws1","mode":"퇴근","name":"김테스트","phone":"01012345678","userName":"김테스트","userPhone":"01012345678","workerType":"특수보직1","dailyPay":180000,"pay":180000},
 {"date":"2026-12-10","time":"08:20:00","wsName":"백사 물류센터 1동","wsId":"ws1","mode":"출근","name":"박이철","phone":"01099998888","userName":"박이철","userPhone":"01099998888","workerType":"일반직","birth6":"750214","dailyPay":150000,"pay":150000},
 {"date":"2026-12-11","time":"08:30:00","wsName":"쉐프스 2동","wsId":"ws2","mode":"출근","name":"김테스트","phone":"01012345678","userName":"김테스트","userPhone":"01012345678","workerType":"일반직","dailyPay":150000,"pay":150000}
]
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); ctx=await b.new_context(viewport={"width":360,"height":900},locale="ko-KR")
    await ctx.route("**://sojlcsdrmgqxykokocoj.supabase.co/**", lambda r: asyncio.ensure_future(r.abort()))
    pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.add_init_script("sessionStorage.setItem('king_intro_seen','1');localStorage.setItem('king_user',%s);localStorage.setItem('king_workspaces',%s);localStorage.setItem('king_logs',%s);"
      % (json.dumps(json.dumps(USER,ensure_ascii=False)), json.dumps(json.dumps(WS,ensure_ascii=False)), json.dumps(json.dumps(LOGS,ensure_ascii=False))))
    await pg.goto("file:///workspace/work/attendance/king-repo/index.html"); await pg.wait_for_timeout(1200)
    print("XLSX loaded", await pg.evaluate("!!window.XLSX"))
    await pg.evaluate("openRole('admin'); switchAdminTab('list')"); await pg.wait_for_timeout(500)
    await pg.screenshot(path=f"{OUT}/admin-ws-closing.png", full_page=True)
    badge = await pg.evaluate("document.getElementById('wsList').innerText")
    print("BADGE_HAS_CLOSED", "마감" in badge, "|", badge.replace(chr(10)," / ")[:180])

    # 신규 마감 (ws2)
    await pg.evaluate("void toggleWsClose('ws2', true)"); await pg.wait_for_timeout(400)
    await pg.click("#askOk"); await pg.wait_for_timeout(600)
    print("WS2_CLOSED", await pg.evaluate("!!(getWorkspaces().find(w=>w.id==='ws2')||{}).closing"))

    # 마감 취소 (사유 입력)
    await pg.evaluate("void toggleWsClose('ws2', false)"); await pg.wait_for_timeout(400)
    await pg.fill("#askInput", "정산 전 확인")
    await pg.click("#askOk"); await pg.wait_for_timeout(600)
    print("WS2_CANCELED", await pg.evaluate("({c:!!(getWorkspaces().find(w=>w.id==='ws2')||{}).closing, h:((getWorkspaces().find(w=>w.id==='ws2')||{}).closeHistory||[]).length})"))
    # 다시 마감해서 시나리오 유지
    await pg.evaluate("void toggleWsClose('ws2', true)"); await pg.wait_for_timeout(300)
    await pg.click("#askOk"); await pg.wait_for_timeout(500)

    # 스캔 가드
    guard = await pg.evaluate("wsClosedFor('2026-12-10','백사 물류센터 1동')")
    print("SCAN_GUARD", guard)

    # 정산서 리포트 (마감만 / 미마감 포함)
    rep = await pg.evaluate("""() => {
      const onlyClosed = buildMonthReport('2026-12', false, true);
      const withAll = buildMonthReport('2026-12', true, false);
      return {onlyClosed:{rows:onlyClosed.rows.length, sum:onlyClosed.summary, unclosed:onlyClosed.unclosedCount},
              withAll:{rows:withAll.rows.length, sum:withAll.summary, contact:withAll.summary.map(s=>s.phone)}};
    }""")
    print("REPORT", json.dumps(rep, ensure_ascii=False))

    # XLSX 실제 생성 + 되읽어 컬럼 확인
    xlsx = await pg.evaluate("""async () => {
      const r = buildMonthReport('2026-12', false, false);
      const blob = await makeXlsxBlob(r);
      if (!blob) return {ok:false};
      const buf = await blob.arrayBuffer();
      const wb = XLSX.read(buf, {type:'array'});
      const s1 = XLSX.utils.sheet_to_json(wb.Sheets['요약'], {header:1});
      const s2 = XLSX.utils.sheet_to_json(wb.Sheets['상세'], {header:1});
      return {ok:true, size: blob.size, sheets: wb.SheetNames, s1head: s1[1], s1rows: s1.length, s2head: s2[0], s2rows: s2.length, sample: s2[1]};
    }""")
    print("XLSX", json.dumps(xlsx, ensure_ascii=False))

    csv = await pg.evaluate("""async () => {
      const r = buildMonthReport('2026-12', false, true);
      const b = makeCsvBlob(r); const t = await b.text();
      return {bom: t.charCodeAt(0) === 0xFEFF, head: t.split('\\r\\n').slice(0,3)};
    }""")
    print("CSV", json.dumps(csv, ensure_ascii=False))

    # 내보내기 모달 + 다운로드 동작
    await pg.evaluate("openExport()"); await pg.wait_for_timeout(400)
    await pg.screenshot(path=f"{OUT}/export-modal.png")
    async with pg.expect_download() as dl:
      await pg.click("#exportShareBtn")
    d = await dl.value
    print("DOWNLOAD", d.suggested_filename)
    await pg.wait_for_timeout(500)

    # 통계 탭 마감 표시
    await pg.evaluate("closeExport(); switchAdminTab('stats')"); await pg.wait_for_timeout(700)
    await pg.screenshot(path=f"{OUT}/admin-stats-closing.png", full_page=True)
    print("STATS_TXT", "마감" in await pg.evaluate("document.getElementById('adminStatsDayDetail').innerText"))
    print("ERRORS", errs)
    await b.close()
asyncio.run(main())

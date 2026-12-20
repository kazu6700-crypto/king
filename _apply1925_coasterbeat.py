#!/usr/bin/env python3
"""v1.9.25 — 코스터비트2 분리본(coasterbeat/index.html)에 출근온 호스트 규약을 붙인다.

v1.9.24 때 붙인 brinbeat:* postMessage 규약(하루 2판·점수 1/3 마일리지·3단 뒤로가기)을
새 게임 코드에 그대로 다시 적용한다. 새 코드에서 바뀐 부분(브릿지 없음)만 확인 후 끼운다.
"""
import os

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "coasterbeat", "index.html")

EDITS = [
    # 1) 결과 화면 보상 한 줄 CSS
    (
        "  #clearLine{font-size:13px;font-weight:800;color:var(--mint-deep);margin:3px 0 12px;min-height:18px}\n",
        "  #clearLine{font-size:13px;font-weight:800;color:var(--mint-deep);margin:3px 0 12px;min-height:18px}\n"
        "  /* v1.9.25 — 출근온 앱이 보내는 보상 한 줄(마일리지·남은 판) · 판 수를 다 썼을 때 */\n"
        "  #hostReward{display:inline-flex;flex-direction:column;gap:2px;margin:0 auto 10px;padding:7px 14px;\n"
        "    border-radius:14px;background:#EAF8F2;border:1.5px solid #9ADBC8;color:#0E9B85;font-weight:900;line-height:1.25}\n"
        "  #hostReward b{font-size:18px;color:#0B7E6B;font-variant-numeric:tabular-nums}\n"
        "  #hostReward small{font-size:11.5px;font-weight:800;color:#4C6B62}\n"
        "  #hostReward[hidden]{display:none}\n"
        "  .host-off{opacity:.55;filter:grayscale(.35)}\n"
        "  html.hosted .app-close{display:none}\n"
        "  /* v1.9.25 — 결과 화면 통계 5칸을 한 줄로 모아, 보상 한 줄이 떠도 ← 곡 선택으로까지 다 보이게 */\n"
        "  @media(max-width:430px){\n"
        "    #overScreen .result-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:4px}\n"
        "    #overScreen .result-grid>div{min-width:0;padding:4px 2px;border-radius:10px}\n"
        "    #overScreen .result-grid>div>div{min-width:0;padding:1px 0;border-radius:8px}\n"
        "    #overScreen .result-grid .rl{font-size:8px;letter-spacing:-.02em;white-space:nowrap}\n"
        "    #overScreen .result-grid .rv{font-size:16px}\n"
        "  }\n",
    ),
    # 2) 결과 화면 보상 한 줄 마크업
    (
        '        <div id="clearLine"></div>\n        <div class="dj-brownie bubble-right result-dj" aria-hidden="true">\n',
        '        <div id="clearLine"></div>\n'
        '        <div id="hostReward" hidden><b id="hostRewardMain"></b><small id="hostRewardSub"></small></div>\n'
        '        <div class="dj-brownie bubble-right result-dj" aria-hidden="true">\n',
    ),
    # 3) 오늘 판 수를 다 썼으면 시작하지 않는다
    (
        "  function start() {\n    if (starting) return;\n    ensureAudio();   // create/resume inside the tap handler\n",
        "  function start() {\n    if (starting) return;\n"
        "    if (hostLimit === 0) return;   /* v1.9.25 — 오늘 판 수를 다 썼으면 시작하지 않는다 */\n"
        "    hostHideReward();\n"
        "    ensureAudio();   // create/resume inside the tap handler\n",
    ),
    # 4) 결과 화면이 뜨면 brinbeat:result 를 한 번 보낸다
    (
        '    document.getElementById("overScreen").hidden = false;\n    updateHud();\n  }\n  document.getElementById("unlockBadge")',
        '    document.getElementById("overScreen").hidden = false;\n    updateHud();\n'
        '    /* v1.9.25 — 결과 화면에서는 상단 ← 곡 선택 버튼을 숨긴다(곡 이름 줄과 겹침 방지, 패널의 ← 곡 선택으로가 같은 역할) */\n'
        '    document.getElementById("logoBtn").hidden = true;\n'
        '    /* v1.9.25 — 출근온 앱: 결과를 부모에게 한 번 보낸다 (앱이 판 수 차감·마일리지 지급) */\n'
        '    hostPost({\n'
        '      type: "brinbeat:result", score: Math.max(0, Math.round(Number(score) || 0)),\n'
        '      grade: grade, failed: !!failed, acc: Math.round(acc * 100), gauge: Math.round(gauge),\n'
        '      maxCombo: maxCombo, track: track.title, difficulty: diff.label\n'
        '    });\n  }\n  document.getElementById("unlockBadge")',
    ),
    # 5) 호스트 규약 블록
    (
        "  var closingToHost = false;\n  function closeGame(fromPop) {\n",
        "  /* v1.9.25 — 출근온 앱(iframe)과의 postMessage 규약. 앱이 하루 판 수와\n"
        "     마일리지를 관리한다: ready 를 알리면 앱이 limit 을 보내고, 결과 화면이\n"
        "     뜨는 순간 brinbeat:result 를 한 번 보내면 앱이 1판 차감 + 점수 1/3\n"
        "     마일리지를 지급한 뒤 reward(표시 문구)를 돌려준다. */\n"
        "  var HOSTED = !!(window.parent && window.parent !== window);\n"
        "  if (HOSTED) document.documentElement.classList.add(\"hosted\");\n"
        "  var hostLimit = -1;          /* 남은 판 (-1 = 아직 모름) */\n"
        "  var hostDoneText = \"오늘은 다 마쳤습니다\";\n"
        "  function hostPost(msg) {\n"
        "    if (!HOSTED) return;\n"
        "    try { window.parent.postMessage(msg, \"*\"); } catch (e) {}\n"
        "  }\n"
        "  function hostHideReward() {\n"
        "    var box = document.getElementById(\"hostReward\");\n"
        "    if (box) box.hidden = true;\n"
        "  }\n"
        "  function applyHostLimit(msg) {\n"
        "    hostLimit = Math.max(0, Number(msg.remaining) || 0);\n"
        "    if (msg.doneText) hostDoneText = String(msg.doneText);\n"
        "    var noMore = hostLimit <= 0;\n"
        "    [[\"startBtn\", \"롤러코스터 출발\"], [\"retryBtn\", \"한 번 더 타기\"]].forEach(function (pair) {\n"
        "      var b = document.getElementById(pair[0]);\n"
        "      if (!b) return;\n"
        "      if (noMore) {\n"
        "        b.disabled = true;\n"
        "        b.classList.add(\"host-off\");\n"
        "        b.textContent = hostDoneText;\n"
        "      } else {\n"
        "        if (b.disabled) { b.disabled = false; b.textContent = pair[1]; }\n"
        "        b.classList.remove(\"host-off\");\n"
        "      }\n"
        "    });\n"
        "  }\n"
        "  function showHostReward(msg) {\n"
        "    var box = document.getElementById(\"hostReward\");\n"
        "    if (!box) return;\n"
        "    var main = String(msg.text || \"\"), sub = String(msg.sub || \"\");\n"
        "    if (!main) { box.hidden = true; return; }\n"
        "    document.getElementById(\"hostRewardMain\").textContent = main;\n"
        "    var subEl = document.getElementById(\"hostRewardSub\");\n"
        "    subEl.textContent = sub;\n"
        "    subEl.hidden = !sub;\n"
        "    box.hidden = false;\n"
        "  }\n"
        "  var closingToHost = false;\n  function closeGame(fromPop) {\n",
    ),
    # 6) iframe 안에서는 닫기를 부모에게 알린다
    (
        '    if (typeof window.BrinbeatClose === "function") { window.BrinbeatClose(); return; }\n',
        '    if (typeof window.BrinbeatClose === "function") { window.BrinbeatClose(); return; }\n'
        '    /* 앱이 iframe 으로 띄우면 부모에게 닫으라고 알린다 */\n'
        '    if (HOSTED) { hostPost({ type: "brinbeat:close" }); return; }\n',
    ),
    # 7) 검사용 손잡이
    (
        "  window.BrinbeatBack = handleAppBack;\n",
        "  window.BrinbeatBack = handleAppBack;\n"
        "  /* 검사용 손잡이: 플레이 중 점수를 넣고 결과 화면까지 실제 경로로 통과시킨다 */\n"
        "  window.BrinbeatTest = {\n"
        "    finish: function (pts) {\n"
        "      if (state !== \"playing\") return false;\n"
        "      if (pts !== undefined) score = Math.max(0, Math.round(Number(pts) || 0));\n"
        "      finish(false);\n"
        "      return true;\n"
        "    },\n"
        "    state: function () { return state; },\n"
        "    hostLimit: function () { return hostLimit; },\n"
        "    hosted: function () { return HOSTED; }\n"
        "  };\n",
    ),
    # 8) iframe 안에서는 history 트랩을 걸지 않는다 + 메시지 수신
    (
        "  function pushBackTrap() {\n    try { history.pushState({ brinbeat: true }, \"\"); } catch (e) {}\n  }\n  pushBackTrap();\n",
        "  /* 앱(iframe) 안에서는 history 트랩을 걸지 않는다. 부모 앱의 뒤로가기가\n"
        "     brinbeat:back 메시지로 들어오므로, iframe 의 pushState 가 부모의 세션\n"
        "     기록에 남아 뒤로가기가 한 번씩 더 필요해지는 일을 막는다. */\n"
        "  function pushBackTrap() {\n"
        "    if (HOSTED) return;\n"
        "    try { history.pushState({ brinbeat: true }, \"\"); } catch (e) {}\n"
        "  }\n"
        "  pushBackTrap();\n"
        "  window.addEventListener(\"message\", function (e) {\n"
        "    if (!HOSTED || e.source !== window.parent) return;\n"
        "    var d = e.data;\n"
        "    if (!d || typeof d !== \"object\") return;\n"
        "    if (d.type === \"brinbeat:limit\") applyHostLimit(d);\n"
        "    else if (d.type === \"brinbeat:back\") handleAppBack();\n"
        "    else if (d.type === \"brinbeat:reward\") showHostReward(d);\n"
        "  });\n"
        "  if (HOSTED) hostPost({ type: \"brinbeat:ready\" });   /* 앱이 남은 판을 알려 준다 */\n",
    ),
]


def main():
    s = open(P, encoding="utf-8").read()
    if "brinbeat:result" in s:
        raise SystemExit("already patched")
    for i, (old, new) in enumerate(EDITS, 1):
        n = s.count(old)
        if n != 1:
            raise SystemExit("edit %d anchor count = %d" % (i, n))
        s = s.replace(old, new)
    open(P, "w", encoding="utf-8").write(s)
    print("patched, bytes:", len(s.encode()))


if __name__ == "__main__":
    main()

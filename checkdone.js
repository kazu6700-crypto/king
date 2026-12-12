/* ══════════════════════════════════════════════════════════════════════════
   출근온 — 출퇴근 완료 알림 (v1.5.0)
   출근/퇴근이 실제로 저장된 직후에 화면 가운데에 보라색 원 + 체크가 잠깐 뜬다.
   · 저장이 끝난 뒤에만 뜬다 → 기록은 그대로 남고, 이 알림은 보기만 한다.
   · 2.5초 뒤 저절로 사라지고, 아무 데나 눌러도 닫힌다.
   · 기존 토스트(🎉 …)는 이 알림과 겹치지 않게 잠시 감춘다.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  if (typeof window.commitAttendance !== "function") return;

  /* ── 문구 (한국어·영어. 다른 언어는 영어로 폴백) ── */
  if (typeof I18N_ROWS === "object" && I18N_ROWS) {
    Object.assign(I18N_ROWS, {
      "done.in": ["출근 완료", "Checked in"],
      "done.out": ["퇴근 완료", "Checked out"],
      "done.in_msg": ["{t} 출근했습니다.", "Checked in at {t}."],
      "done.out_hm": ["{h}시간 {m}분 근무했습니다.", "Worked {h}h {m}m."],
      "done.out_m": ["{m}분 근무했습니다.", "Worked {m}m."],
      "done.out_only": ["오늘도 수고했어요.", "Good work today."]
    });
  }
  function T(key, vars) {
    try {
      if (typeof window.t === "function") return window.t(key, vars);
    } catch (e) {}
    var row = (typeof I18N_ROWS === "object" && I18N_ROWS[ key ]) || null;
    var out = row ? row[0] : key;
    if (vars) Object.keys(vars).forEach(function (k) { out = String(out).split("{" + k + "}").join(String(vars[k])); });
    return out;
  }

  var CSS = [
    ".cd-bg{position:fixed;inset:0;z-index:1400;display:flex;align-items:center;justify-content:center;",
    "background:rgba(15,23,42,0.58);opacity:0;transition:opacity .18s ease;padding:24px;",
    "-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px);}",
    ".cd-bg.on{opacity:1;}",
    ".cd-in{display:flex;flex-direction:column;align-items:center;gap:16px;max-width:320px;width:100%;",
    "transform:translateY(6px);transition:transform .22s cubic-bezier(.2,.9,.3,1.2);}",
    ".cd-bg.on .cd-in{transform:translateY(0);}",
    ".cd-circle{width:96px;height:96px;border-radius:50%;background:#7C6BE8;",
    "display:flex;align-items:center;justify-content:center;box-shadow:0 12px 30px rgba(76,58,180,.42);",
    "animation:cdPop .42s cubic-bezier(.18,1.5,.4,1) both;}",
    ".cd-circle svg{width:46px;height:46px;display:block;}",
    ".cd-title{font-size:23px;font-weight:800;letter-spacing:-0.02em;color:#fff;text-shadow:0 2px 10px rgba(20,16,60,.35);}",
    ".cd-pill{padding:11px 18px;border-radius:999px;background:rgba(255,255,255,0.97);color:#1F2430;",
    "font-size:13.5px;font-weight:800;letter-spacing:-0.01em;box-shadow:0 8px 22px rgba(20,16,60,.24);",
    "text-align:center;word-break:keep-all;line-height:1.35;}",
    "@keyframes cdPop{0%{transform:scale(.55);opacity:.2}60%{transform:scale(1.08);opacity:1}100%{transform:scale(1);opacity:1}}",
    "@media (prefers-reduced-motion: reduce){.cd-circle{animation:none}.cd-in,.cd-bg{transition:none}}"
  ].join("");

  function injectCSS() {
    if (document.getElementById("cdStyle")) return;
    var s = document.createElement("style");
    s.id = "cdStyle";
    s.textContent = CSS;
    document.head.appendChild(s);
  }

  var hideTimer = null, closer = null;

  function close() {
    var bg = document.getElementById("cdBg");
    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
    if (closer) {
      document.removeEventListener("click", closer, true);
      document.removeEventListener("touchstart", closer, true);
      closer = null;
    }
    if (!bg) return;
    bg.classList.remove("on");
    setTimeout(function () { if (bg.parentNode) bg.parentNode.removeChild(bg); }, 220);
  }

  function minutes(hms) {
    var p = String(hms || "").split(":");
    if (p.length < 2) return null;
    var h = Number(p[0]), m = Number(p[1]);
    if (!isFinite(h) || !isFinite(m)) return null;
    return h * 60 + m;
  }
  function hhmm(hms) {
    var p = String(hms || "").split(":");
    return (p.length >= 2) ? (String(p[0]).padStart(2, "0") + ":" + String(p[1]).padStart(2, "0")) : "";
  }

  // 완료 문구(몇 시 출근 / 몇 시간 근무) — 배너와 알림이 같은 문구를 쓴다
  function doneMsg(parsed, mode) {
    var isIn = mode !== "퇴근";
    var msg = "";
    try {
      var me = (typeof getUser === "function") ? getUser() : null;
      var today = parsed.date || (typeof todayStr === "function" ? todayStr() : "");
      var myPhone = me ? String(me.phone || "").replace(/[^0-9]/g, "") : "";
      var logs = (typeof getLogs === "function" ? getLogs() : []);
      var mine = logs.filter(function (l) {
        if (!l || l.date !== today) return false;
        if (parsed.name && l.wsName !== parsed.name) return false;
        var ph = String(l.userPhone || l.phone || "").replace(/[^0-9]/g, "");
        return myPhone ? ph === myPhone : true;
      });
      var inLog = mine.find(function (l) { return l.mode === "출근"; });
      var outLog = mine.find(function (l) { return l.mode === "퇴근"; });
      if (isIn) {
        msg = T("done.in_msg", { t: hhmm((inLog || {}).time) });
      } else {
        var a = minutes((inLog || {}).time), b = minutes((outLog || {}).time);
        if (a !== null && b !== null) {
          var net = b - a;
          if (net < 0) net += 24 * 60;
          var h = Math.floor(net / 60), m = net % 60;
          msg = h ? T("done.out_hm", { h: h, m: m }) : T("done.out_m", { m: m });
        } else {
          msg = T("done.out_only");
        }
      }
    } catch (e) { msg = isIn ? "" : T("done.out_only"); }
    return msg;
  }

  function showDone(parsed, mode) {
    var isIn = mode !== "퇴근";
    var msg = doneMsg(parsed, mode);

    injectCSS();
    var old = document.getElementById("cdBg");
    if (old && old.parentNode) old.parentNode.removeChild(old);

    var bg = document.createElement("div");
    bg.className = "cd-bg";
    bg.id = "cdBg";
    bg.setAttribute("role", "status");
    bg.setAttribute("aria-live", "polite");
    bg.innerHTML =
      '<div class="cd-in">' +
        '<div class="cd-circle">' +
          '<svg viewBox="0 0 24 24" aria-hidden="true">' +
            '<path d="M4.5 12.6 L9.4 17.4 L19.6 6.9" fill="none" stroke="#fff" stroke-width="2.6" ' +
            'stroke-linecap="round" stroke-linejoin="round"/>' +
          '</svg>' +
        '</div>' +
        '<div class="cd-title">' + (isIn ? T("done.in") : T("done.out")) + '</div>' +
        (msg ? '<div class="cd-pill">' + msg + '</div>' : '') +
      '</div>';
    document.body.appendChild(bg);
    requestAnimationFrame(function () { bg.classList.add("on"); });

    // 저장 직후의 기존 토스트는 이 알림과 겹치므로 잠시 감춘다
    try {
      var tb = document.getElementById("toastBox");
      if (tb) tb.style.display = "none";
    } catch (e) {}

    closer = function (e) {
      if (e && e.target && e.target.closest && e.target.closest(".cd-in")) {
        // 원 안을 눌러도 닫는다(별도 버튼 없음)
      }
      close();
    };
    setTimeout(function () {
      document.addEventListener("click", closer, true);
      document.addEventListener("touchstart", closer, true);
    }, 120);
    hideTimer = setTimeout(close, 2500);
  }

  var orig = window.commitAttendance;
  window.commitAttendance = function () {
    var args = arguments, self = this;
    return orig.apply(self, args).then(function (res) {
      if (res === "ok") {
        // v1.8.3 — 홈 배너가 있으면 그 안에서 연출한다(출근=전투 / 퇴근=도주).
        // 배너가 없거나 실패하면 기존 보라 원 알림으로 돌아간다.
        var parsed = args[0] || {}, mode = args[1] || "출근";
        try {
          if (window.Battle && typeof window.Battle.play === "function") {
            var msg = "";
            try { msg = doneMsg(parsed, mode); } catch (e0) { msg = ""; }
            if (window.Battle.play(parsed, mode, msg)) {
              hideToastForBanner();
              return res;
            }
          }
        } catch (e) { console.warn("battle", e); }
        try { showDone(parsed, mode); } catch (e) { console.warn("checkdone", e); }
      }
      return res;
    });
  };

  /* 배너 연출이 도는 동안 아래쪽 토스트는 잠깐 감춘다 (같은 말이 두 번 뜨지 않게) */
  function hideToastForBanner() {
    try {
      var tb = document.getElementById("toastBox");
      if (!tb) return;
      tb.style.display = "none";
      setTimeout(function () { tb.style.display = "none"; }, 3400);
    } catch (e) {}
  }

  window.CheckDone = { show: showDone, close: close, msg: doneMsg };
})();

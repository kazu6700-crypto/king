/* ══════════════════════════════════════════════════════════════════════════
   출근온 — 홈 마스코트 배너 (v1.9.3)
   흰 바탕 한 칸에서 우리 마스코트(남색 머리 + 주황 브릿지 + 민트 맨투맨)가
     · 출근 전(쉬는 중)  → 서서 편하게 쉬는 애니메이션(rest-*.webp) 반복 · 배지 😴 쉬는 중
     · 출근 직후/근무 중 → 오른쪽을 향해 달리는 애니메이션(run-*.webp) 반복 · 배지 🏃 근무 중 · Lv.X
     · 퇴근 직후        → 잠깐 더 달린 뒤 🎉 퇴근 완료! 배지를 띄우고 다시 쉬는 중으로 돌아간다
   · 그림은 성별에 따라 한 벌 — 남자(rest-m·run-m) / 여자(rest-f·run-f)
     (getUser().gender === "F" 면 여자 벌, 계정·성별이 바뀌면 그 자리에서 갈아끼운다)
   · v1.9.2 — <video> 를 걷어내고 Animated WebP(<img>)로 바꿨다.
     <img> 애니메이션은 모바일 WebView·크롬·APK 어디서나 터치 없이 바로 재생되고,
     4장을 미리 받아 두어 상태·성별이 바뀔 때 깜빡임 없이 그 자리에서 갈아끼워진다.
   · 움직임 줄이기(prefers-reduced-motion: reduce) 설정이면 정지 그림(rest-*.png / run-*.png)만 보인다.
   · 색·모양은 battle.css 가 맡는다. 여기서는 상태(mode)와 배지 문구만 바꾼다.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  if (typeof t !== "function" || typeof getCharState !== "function" || typeof I18N_ROWS !== "object") return;

  var ART_VER = 194;
  var ART_BASE = "brand/run/";
  function artUrl(file) { return ART_BASE + file + "?v=" + ART_VER; }

  /* ── 0. 문구 ─────────────────────────────────────────────────────────── */
  Object.assign(I18N_ROWS, {
    "bt.rest": ["쉬는 중", "Resting"],
    "bt.work": ["근무 중", "On the clock"],
    "bt.in": ["출근 완료", "Checked in"],
    "bt.out": ["퇴근 완료", "Checked out"],
    // v1.9.9 — 시대 모드(중세·미래) 전투창 문구
    "bt.era_foe_m": ["슬라임", "Slime"],
    "bt.era_foe_f": ["경비 드론", "Security drone"],
    "bt.era_appear": ["{n}이(가) 나타났다!", "{n} appeared!"],
    "bt.era_appear_f": ["{n}이(가) 감지되었다!", "{n} detected!"],
    "bt.era_wait": ["전투 대기 중", "Waiting for battle"],
    "bt.era_work_m": ["근무 중 · 몬스터와 교전 중!", "On the clock · fighting the monster!"],
    "bt.era_work_f": ["근무 중 · 타깃 교전 중!", "On the clock · engaging the target!"],
    "bt.era_done_m": ["몬스터를 물리쳤다! 🎉 퇴근 완료", "You defeated the monster! 🎉 Checked out"],
    "bt.era_done_f": ["시스템 제압 완료! 🎉 퇴근 완료", "System neutralized! 🎉 Checked out"]
  });

  /* ── 1. 그림 한 벌 (남/여) ────────────────────────────────────────────── */
  var ART = {
    M: { run: "run-m.webp", runStill: "run-m.png", rest: "rest-m.webp", restStill: "rest-m.png" },
    F: { run: "run-f.webp", runStill: "run-f.png", rest: "rest-f.webp", restStill: "rest-f.png" }
  };

  /* ── 1-b. v1.9.9 시대 모드 그림 — 배경 · 정면 몬스터 · 어빠 너머 아군(성별) ── */
  var ERA_VER = 199;
  var ERA_BASE = "brand/battle/";
  function eraUrl(file) { return ERA_BASE + file + "?v=" + ERA_VER; }
  var ERA_ART = {
    medieval: {
      bg: "bg-medieval.jpg", foe: "foe-medieval.png",
      ally: { M: "ally-medieval-m.png", F: "ally-medieval-f.png" }
    },
    future: {
      bg: "bg-future.jpg", foe: "foe-future.png",
      ally: { M: "ally-future-m.png", F: "ally-future-f.png" }
    }
  };

  /* ── 2. 상태 ─────────────────────────────────────────────────────────── */
  var st = {
    host: null, stage: null, elRest: null, elRun: null, still: null,
    chipEl: null, noteEl: null, fx: null,
    mode: "idle",            // idle(쉬는 중) | work(근무 중) | done(퇴근 축하)
    lv: 1, gender: "", userSig: "", sig: "",
    era: "", eraSig: "",     // v1.9.9 — "present" | "medieval" | "future"
    bgEl: null, foeEl: null, allyEl: null, dlgNameEl: null, dlgTextEl: null,
    preloaded: false,
    timers: [], pendPlay: null, pendTimer: 0
  };

  var DONE_MS = 2600;        // 퇴근 축하를 보여 주는 시간
  var NOTE_MS = 2400;        // 출근 완료 안내문이 머무는 시간

  function timer(fn, ms) {
    var id = setTimeout(fn, ms);
    st.timers.push(id);
    return id;
  }
  function clearTimers() {
    st.timers.forEach(clearTimeout);
    st.timers = [];
  }
  function reducedMotion() {
    try {
      return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    } catch (e) { return false; }
  }

  /* ── 3. 화면 뼈대 ─────────────────────────────────────────────────────── */
  function mount() {
    if (st.host) return true;
    var host = document.getElementById("battleBanner");
    if (!host) return false;
    host.innerHTML =
      '<div class="bt-stage" id="btStage" data-mode="idle">' +
        '<img class="bt-still" id="btStill" alt="" aria-hidden="true" decoding="async">' +
        '<img class="bt-anim bt-anim-rest" id="btRest" alt="" aria-hidden="true" decoding="async">' +
        '<img class="bt-anim bt-anim-run" id="btRun" alt="" aria-hidden="true" decoding="async">' +
        '<div class="bt-scene" id="btScene" aria-hidden="true">' +
          '<div class="bt-bg" id="btBg"></div>' +
          '<img class="bt-ally" id="btAlly" alt="" decoding="async">' +
          '<img class="bt-foe" id="btFoe" alt="" decoding="async">' +
          '<div class="bt-flash" aria-hidden="true"></div>' +
          '<div class="bt-slash" aria-hidden="true"></div>' +
          '<div class="bt-dlg"><div class="bt-dlg-in">' +
            '<span class="bt-dlg-name" id="btDlgName"></span>' +
            '<span class="bt-dlg-text" id="btDlgText"></span>' +
          '</div></div>' +
        '</div>' +
        '<div class="bt-fx" id="btFx" aria-hidden="true"></div>' +
        '<span class="bt-chip" id="btChip"></span>' +
        '<span class="bt-note" id="btNote"></span>' +
      '</div>';

    st.host = host;
    st.stage = host.querySelector("#btStage");
    st.elRest = host.querySelector("#btRest");
    st.elRun = host.querySelector("#btRun");
    st.still = host.querySelector("#btStill");
    st.fx = host.querySelector("#btFx");
    st.chipEl = host.querySelector("#btChip");
    st.noteEl = host.querySelector("#btNote");
    st.bgEl = host.querySelector("#btBg");
    st.foeEl = host.querySelector("#btFoe");
    st.allyEl = host.querySelector("#btAlly");
    st.dlgNameEl = host.querySelector("#btDlgName");
    st.dlgTextEl = host.querySelector("#btDlgText");

    setAssetSrc(genderOf(), true);
    setEra(eraNow());          // v1.9.9 — 설정의 시대 모드(중세·현재·미래)를 먼저 맞춘다
    preloadAll();
    applyMode("idle");
    syncState();

    // 근로자 홈이 다시 보일 때마다 상태를 맞춘다 (레벨·근무 여부가 바뀌었을 수 있다)
    try {
      var sw = document.getElementById("screenWorker");
      if (sw) new MutationObserver(function () { if (sw.style.display !== "none") syncState(); })
        .observe(sw, { attributes: true, attributeFilter: ["style"] });
    } catch (e) { /* 관찰이 안 되어도 배너는 그대로 돈다 */ }

    setInterval(function () {
      if (document.visibilityState === "visible" && st.mode !== "done") syncState();
    }, 6000);

    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState !== "visible") return;
      if (st.mode !== "done") syncState();
    });
    return true;
  }

  /* 네 장(남·여 × 쉬는 중·달리기)을 미리 받아 둔다 — 상태·성별이 바뀔 때 바로 뜬다 */
  function preloadAll() {
    if (st.preloaded) return;
    st.preloaded = true;
    ["rest-m.webp", "run-m.webp", "rest-f.webp", "run-f.webp"].forEach(function (f) {
      try { var im = new Image(); im.src = artUrl(f); } catch (e) {}
    });
  }

  /* ── 4. 그림 갈아끼우기 (성별) ────────────────────────────────────────── */
  function genderOf() {
    try {
      var u = (typeof getUser === "function") ? getUser() : null;
      return (u && String(u.gender || "").toUpperCase().charAt(0) === "F") ? "F" : "M";
    } catch (e) { return "M"; }
  }

  function stillOf(mode, a) {
    return (mode === "idle") ? a.restStill : a.runStill;
  }

  function setAssetSrc(g, force) {
    var a = ART[g] || ART.M;
    if (!force && st.gender === g) return;
    st.gender = g;
    if (st.elRest) st.elRest.src = artUrl(a.rest);
    if (st.elRun) st.elRun.src = artUrl(a.run);
    if (st.still) st.still.src = artUrl(stillOf(st.mode, a));
    if (st.era && st.era !== "present") setEra(st.era, true);   // v1.9.9 — 어빠 너머 아군도 성별 벌으로 갈아끼운다
  }

  /* ── 4-b. v1.9.9 — 시대 모드 (중세 · 현재 · 미래) ─────────────────────
     · 설정에서 고른 값은 index.html 이 html[data-era] 로 먼저 적어 둔다 (user.eraMode 저장)
     · '중세' · '미래' 는 드래곤퀘스트식 1.5인칭 전투씬 — 배경 · 정면 몬스터 · 어빠 너머 아군
     · Battle.refresh() 한 번으로 그 자리에서 갈아끼워진다 */
  function eraNow() {
    try {
      var d = String(document.documentElement.getAttribute("data-era") || "").toLowerCase();
      if (d === "medieval" || d === "future" || d === "present") return d;
      var u = (typeof getUser === "function") ? getUser() : null;
      var v = String((u && u.eraMode) || "").toLowerCase();
      return (v === "medieval" || v === "future") ? v : "present";
    } catch (e) { return "present"; }
  }

  function setEra(era, force) {
    var v = (era === "medieval" || era === "future") ? era : "present";
    if (!force && st.era === v) return v;
    st.era = v;
    if (st.host) st.host.setAttribute("data-era", v);
    var art = ERA_ART[v];
    if (!art) return v;
    if (st.bgEl && st.bgEl.getAttribute("data-bg") !== art.bg) {
      st.bgEl.setAttribute("data-bg", art.bg);
      st.bgEl.style.backgroundImage = "url('" + eraUrl(art.bg) + "')";
    }
    if (st.foeEl && st.foeEl.getAttribute("data-foe") !== art.foe) {
      st.foeEl.setAttribute("data-foe", art.foe);
      st.foeEl.src = eraUrl(art.foe);
    }
    var g = st.gender === "F" ? "F" : "M";
    var ally = (art.ally && (art.ally[g] || art.ally.M)) || "";
    if (st.allyEl && ally && st.allyEl.getAttribute("data-ally") !== ally) {
      st.allyEl.setAttribute("data-ally", ally);
      st.allyEl.src = eraUrl(ally);
    }
    // 모드가 바뀐 그 자리에서 전투창 문구도 맞춘다 (퇴근 축하 중에 바꿔도 묻히지 않게)
    if (v !== "present") { try { paintEra(st.mode); } catch (e) {} }
    return v;
  }

  /* 전투창 문구 — 상태에 맞춰 2줄(몬스터 이름 · 안내)을 바꿔 쓴다 */
  function paintEra(mode) {
    var fut = st.era === "future";
    var foeName = t(fut ? "bt.era_foe_f" : "bt.era_foe_m");
    if (st.dlgNameEl) st.dlgNameEl.textContent = foeName + " · Lv." + st.lv;
    var msg;
    if (mode === "work") msg = t(fut ? "bt.era_work_f" : "bt.era_work_m", { lv: st.lv });
    else if (mode === "done") msg = t(fut ? "bt.era_done_f" : "bt.era_done_m");
    else msg = t(fut ? "bt.era_appear_f" : "bt.era_appear", { n: foeName }) + " " + t("bt.era_wait", { lv: st.lv });
    if (st.dlgTextEl) st.dlgTextEl.textContent = msg;
  }

  /* ── 5. 배지·안내문 ──────────────────────────────────────────────────── */
  function chip(txt) { if (st.chipEl) st.chipEl.textContent = txt; }

  function note(txt, keepMs) {
    if (!st.noteEl) return;
    if (!txt) { st.noteEl.classList.remove("on"); return; }
    st.noteEl.textContent = txt;
    st.noteEl.classList.add("on");
    if (keepMs) timer(function () { if (st.noteEl) st.noteEl.classList.remove("on"); }, keepMs);
  }

  /* ── 6. 근무 중 판정 ────────────────────────────────────────────────────
     오늘 내 기록에 '출근'이 있고 아직 '퇴근'이 없는 현장(캠프)이 하나라도 있으면 근무 중.
     현장이 여럿이면 캠프별로 본다 (A 현장 퇴근 · B 현장 근무 중이면 근무 중). */
  /* v1.9.10 — 전화번호 비교용 키: "+82 10-6700-1331" · "010-6700-1331" · "01067001331" 을 같은 사람으로 본다.
     (서버에서 온 기록과 내 계정의 번호 표기가 달라 '남의 기록'으로 걸러지면 배너가 쉬는 중으로 떨어졌다) */
  function phoneKey(s) {
    var d = String(s || "").replace(/[^0-9]/g, "");
    if (d.length > 10 && d.indexOf("82") === 0) d = "0" + d.slice(2);
    if (d.length === 10 && d.charAt(0) !== "0") d = "0" + d;
    return d;
  }

  /* 기록 한 줄에서 '그 처리를 찍은 시각'(ms) — checkedInAt/checkedOutAt 이 있으면 그것,
     없으면(구버전 기록) 캠프 날짜 + 표시 시각으로 대신한다 */
  function stampOf(l, key) {
    try {
      var v = l && l[key];
      if (v) { var d = new Date(v); if (!isNaN(d.getTime())) return d.getTime(); }
      var d2 = new Date(String((l && l.date) || "") + "T" + String((l && l.time) || "00:00:00"));
      return isNaN(d2.getTime()) ? 0 : d2.getTime();
    } catch (e) { return 0; }
  }

  function workingNow() {
    try {
      var u = (typeof getUser === "function") ? getUser() : null;
      if (!u) return false;
      var ph = phoneKey(u.phone);
      var today = (typeof todayStr === "function") ? todayStr() : new Date().toISOString().slice(0, 10);
      var logs = (typeof getLogs === "function") ? getLogs() : [];
      var camps = {};
      logs.forEach(function (l) {
        if (!l) return;
        // v1.9.4 — 현장 QR에 찍힌 캠프 날짜(l.date)가 오늘과 달라도,
        //   출근을 찍은 시각(checkedInAt)이 오늘이면 오늘 근무로 본다.
        //   (예전 QR·캠프 날짜로 찍어도 달리기가 6초 뒤 쉬는 중으로 돌아가던 문제)
        if (l.date !== today && dayOf(l.checkedInAt) !== today && dayOf(l.checkedOutAt) !== today) return;
        var lph = phoneKey(l.userPhone || l.phone);
        if (ph && lph && lph !== ph) return;
        var k = String(l.wsId || l.wsName || "ws");
        if (!camps[k]) camps[k] = { inMs: 0, outMs: 0 };
        // v1.9.10 — 현장마다 '가장 마지막에 찍은 것이 출근인지'로 판정한다.
        //   같은 현장 행에 예전 퇴근 시각이 남아 있어도(테스트 QR 재사용) 새 출근이 이긴다.
        if (l.mode === "출근") { var a = stampOf(l, "checkedInAt"); if (a > camps[k].inMs) camps[k].inMs = a; }
        else if (l.mode === "퇴근") { var b = stampOf(l, "checkedOutAt"); if (b > camps[k].outMs) camps[k].outMs = b; }
      });
      return Object.keys(camps).some(function (k) { return camps[k].inMs > 0 && camps[k].inMs > camps[k].outMs; });
    } catch (e) { return false; }
  }

  /* 날짜 문자열(YYYY-MM-DD)로 맞춘다 — 기기 시간대 기준 */
  function dayOf(iso) {
    if (!iso) return "";
    try {
      var d = new Date(iso);
      if (isNaN(d.getTime())) return "";
      return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
    } catch (e) { return ""; }
  }

  function lvNow() {
    try {
      var u = (typeof getUser === "function") ? getUser() : null;
      if (!u) return st.lv;
      var logs = (typeof getLogs === "function" ? getLogs() : []).filter(function (l) {
        return phoneKey(l.userPhone || l.phone) === phoneKey(u.phone);
      });
      return getCharState(logs, u).lv;
    } catch (e) { return st.lv; }
  }

  /* ── 7. 상태 → 화면 ──────────────────────────────────────────────────── */
  /* 달리기·쉬는 그림을 그 자리에서 다시 물린다.
     모바일 WebView 는 display:none 이었던 Animated WebP 를 켜면 첫 프레임에 굳는 일이 있어,
     상태가 바뀌는 순간 같은 주소를 한 번 다시 물려 재생을 새로 시작하게 한다. */
  function restartAnims() {
    // v1.9.10 — 같은 주소를 그대로 다시 넣으면 WebView 가 '바뀐 게 없다'며 무시해 첫 프레임에 굳는다.
    //   주소를 한 번 떼었다가 다음 프레임에 다시 물려 재생을 확실히 새로 시작한다.
    var raf = window.requestAnimationFrame || function (f) { return setTimeout(f, 16); };
    [st.elRun, st.elRest].forEach(function (el) {
      if (!el) return;
      try {
        var s = el.getAttribute("src");
        if (!s) return;
        el.removeAttribute("src");
        raf(function () {
          try { if (!el.getAttribute("src")) el.src = s; } catch (e) {}   // 그새 새 그림이 물렸으면 그대로 둔다
        });
      } catch (e) {}
    });
  }

  function applyMode(mode) {
    if (!st.stage) return;
    var prev = st.mode;
    var a = ART[st.gender] || ART.M;
    st.mode = mode;
    st.stage.setAttribute("data-mode", mode);
    if (st.still) st.still.src = artUrl(stillOf(mode, a));
    if (prev !== mode) restartAnims();

    // v1.9.9 — 중세·미래 모드면 마스코트 대신 전투씬을 굴린다
    var era = eraNow();
    if (era !== st.era) setEra(era, true);
    if (st.era !== "present") {
      st.host.setAttribute("data-act", mode === "work" ? "work" : (mode === "done" ? "done" : "rest"));
      chip("");
      paintEra(mode);
      return;
    }

    if (mode === "work") {
      st.host.setAttribute("data-act", "work");
      chip("🏃 " + t("bt.work") + " · Lv." + st.lv);
    } else if (mode === "done") {
      st.host.setAttribute("data-act", "done");
      chip("🎉 " + t("bt.out"));
    } else {
      st.host.setAttribute("data-act", "rest");
      chip("😴 " + t("bt.rest"));
    }
  }

  function idleState() {
    clearTimers();
    applyMode("idle");
  }

  function syncState() {
    if (!mount()) return;
    var u = (typeof getUser === "function") ? getUser() : null;
    if (!u) return;
    var g = genderOf();
    var uSig = (typeof dg === "function" ? dg(u.phone) : String(u.phone || "")) + "|" + g;
    if (uSig !== st.userSig) {
      st.userSig = uSig;
      setAssetSrc(g, true);
    }
    st.lv = lvNow();
    var working = workingNow();
    var era = eraNow();
    if (era !== st.era) setEra(era, true);      // v1.9.9 — 설정에서 모드를 바꾸면 여기서 바로 갈아끼워진다
    var sig = st.lv + "|" + working + "|" + g + "|" + era;
    if (st.mode === "done") { st.sig = sig; return; }   // 축하 연출 중에는 덮지 않는다
    if (sig === st.sig) {
      // 같은 상태라도 배지 숫자(Lv)는 최신으로
      if (working) chip("🏃 " + t("bt.work") + " · Lv." + st.lv);
      if (st.era !== "present") { try { paintEra(st.mode); } catch (e) {} }
      return;
    }
    st.sig = sig;
    applyMode(working ? "work" : "idle");
  }

  /* ── 8. 축하 효과 (가볍게 — 몇 개만) ─────────────────────────────────── */
  function burst(n, x, y) {
    if (!st.fx || reducedMotion()) return;
    var colors = ["#5eead4", "#34d399", "#fb923c", "#fbbf24", "#1e293b"];
    for (var i = 0; i < (n || 8); i++) {
      var el = document.createElement("i");
      el.className = "bt-pop";
      var ang = -Math.PI / 2 + (Math.random() - 0.5) * 1.9;
      var d = 26 + Math.random() * 34;
      el.style.left = x + "px";
      el.style.top = y + "px";
      el.style.background = colors[i % colors.length];
      el.style.setProperty("--dx", (Math.cos(ang) * d).toFixed(1) + "px");
      el.style.setProperty("--dy", (Math.sin(ang) * d).toFixed(1) + "px");
      el.style.setProperty("--rot", (Math.random() * 180 - 90).toFixed(0) + "deg");
      st.fx.appendChild(el);
      (function (node) { setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, 980); })(el);
    }
  }
  function burstAtFeet(n) {
    if (!st.stage) return;
    var r = st.stage.getBoundingClientRect();
    burst(n || 9, r.width / 2, r.height * 0.78);
  }

  /* ── 9. 상태 연출 진입점 (index.html 이 부르는 두 함수) ────────────────── */
  // 완료 알림(가운데 보라 체크 #cdBg)이 떠 있으면 사라진 뒤에 시작한다 — 알림과 연출이 겹치지 않게
  function queuePlay(parsed, mode, msg) {
    st.pendPlay = { parsed: parsed, mode: mode, msg: msg };
    if (st.pendTimer) return true;
    var t0 = Date.now();
    st.pendTimer = setInterval(function () {
      if (document.getElementById("cdBg") && Date.now() - t0 < 600) return;
      clearInterval(st.pendTimer); st.pendTimer = 0;
      var p = st.pendPlay; st.pendPlay = null;
      if (p) playNow(p.parsed, p.mode, p.msg);
    }, 140);
    return true;
  }

  function play(parsed, mode, msg, opts) {
    if (!mount()) return false;
    if (!(opts && opts.now) && document.getElementById("cdBg")) return queuePlay(parsed, mode, msg);
    return playNow(parsed, mode, msg);
  }

  function playNow(parsed, mode, msg) {
    if (!mount()) return false;
    clearTimers();
    note("");
    st.lv = lvNow();
    if (mode === "퇴근") {
      // 1) 잠깐 더 달린다 — 2) 🎉 퇴근 완료! 3) 쉬는 중(rest-*.webp)으로 복귀
      applyMode("work");                                  // 달리기 애니메이션이 그대로 이어진다
      st.mode = "done";
      st.stage.setAttribute("data-mode", "done");
      st.host.setAttribute("data-act", "done");
      if (st.era !== "present") { chip(""); paintEra("done"); }   // v1.9.9 — 전투씬: 쓰러짐 + 승리 문구
      else chip("🎉 " + t("bt.out"));
      if (msg) note(msg, DONE_MS - 200);
      burstAtFeet(10);
      timer(function () {
        st.mode = "idle";   // 축하 잠금을 풀고 지금 상태(다른 현장 근무 중인지)로 다시 맞춘다
        st.sig = "";
        syncState();
        if (st.mode === "idle") applyMode("idle");
      }, DONE_MS);
      return true;
    }
    // 출근 — 달리기 시작
    applyMode("work");
    restartAnims();                                     // 켜진 김에 한 번 더 — 첫 프레임에 굳지 않게
    // v1.9.10 — 서명에 시대(era)를 넣어 syncState() 의 서명과 어긋나지 않게 한다
    //   (어긋나면 출근 직후 첫 동기화에서 그 자리에서 상태를 다시 그려 '쉬는 중'으로 떨어질 수 있었다)
    st.sig = st.lv + "|true|" + st.gender + "|" + st.era;
    chip("🏃 " + t("bt.work") + " · Lv." + st.lv);
    if (msg) note(msg, NOTE_MS);
    burstAtFeet(7);
    return true;
  }

  function boot() {
    if (!mount()) return;
    syncState();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  // 확인용: 원하는 상태를 바로 그린다 (검사·스크린샷용)
  function seek(t2, mode) {
    if (!mount()) return false;
    var m = (mode === "근무" || mode === "work") ? "work" : ((mode === "퇴근" || mode === "done") ? "done" : "idle");
    st.lv = lvNow();
    applyMode(m);
    st.mode = m;
    st.stage.setAttribute("data-mode", m);
    if (st.era !== "present") { paintEra(m); return true; }
    if (m === "work") chip("🏃 " + t("bt.work") + " · Lv." + st.lv);
    else if (m === "done") chip("🎉 " + t("bt.out"));
    else chip("😴 " + t("bt.rest"));
    return true;
  }

  window.Battle = {
    play: play,
    refresh: syncState,
    seek: seek,
    state: st,
    idle: idleState,
    work: function () { st.lv = lvNow(); applyMode("work"); return true; },
    working: workingNow,
    genderNow: genderOf,
    eraNow: eraNow,
    setEra: function (e) { var v = setEra(e, true); return v; },
    assets: ART,
    artBase: ART_BASE,
    artVer: ART_VER,
    eraArtBase: ERA_BASE,
    eraArtVer: ERA_VER,
    reduced: reducedMotion
  };
})();

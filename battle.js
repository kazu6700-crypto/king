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
   · v1.9.11 — 움직임 줄이기(prefers-reduced-motion) 설정이어도 늘 애니메이션으로 돈다(실기기 제보).
   · v1.9.12 — 중세·미래 전투씬의 하단 검은 전투창(#btDlg)을 걷어냈다. 순백 무대에 왼쪽 아군·오른쪽 몬스터만.
   · v1.9.15 — 중세 모드의 '쉬는 중'에는 몬스터·어깨 너머 아군을 걷어내고, 대표님이 보낸
     해질녘 폐허에 앉아 쉬는 기사 일러스트(남/여)를 무대 가득 채운다(rest-medieval-*).
     근무 중·퇴근 직후에는 전과 같이 순백 무대 + 아군 + 몬스터 전투씬.
   · v1.9.16 — 같은 방식을 미래 모드에도. '쉬는 중'에는 소파에서 쉬는 일상복 일러스트(남/여,
     rest-future-*)만 남기고, 근무 중·퇴근 직후에는 순백 무대 + 아군 + 메카 보스 4종
     (기존 foe-future + 대표님이 보낸 메카 3종) 전투씬. 출근할 때마다 다음 보스로 교체.
   · 색·모양은 battle.css 가 맡는다. 여기서는 상태(mode)와 배지 문구만 바꾼다.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  if (typeof t !== "function" || typeof getCharState !== "function" || typeof I18N_ROWS !== "object") return;

  var ART_VER = 1912;
  var ART_BASE = "brand/run/";
  function artUrl(file) { return ART_BASE + file + "?v=" + ART_VER; }

  /* ── 0. 문구 ─────────────────────────────────────────────────────────── */
  Object.assign(I18N_ROWS, {
    "bt.rest": ["쉬는 중", "Resting"],
    "bt.work": ["근무 중", "On the clock"],
    "bt.in": ["출근 완료", "Checked in"],
    "bt.out": ["퇴근 완료", "Checked out"],
    // v1.9.12 — 하단 전투창을 걷어내면서 몬스터 이름·교전 문구(bt.era_*)는 쓰지 않는다.
    //   중세·미래도 위쪽 상태 배지(bt.rest·bt.work·bt.out) 하나로 상태를 보여 준다.
  });

  /* ── 1. 그림 한 벌 (남/여) ────────────────────────────────────────────── */
  var ART = {
    M: { run: "run-m.webp", runStill: "run-m.png", rest: "rest-m.webp", restStill: "rest-m.png" },
    F: { run: "run-f.webp", runStill: "run-f.png", rest: "rest-f.webp", restStill: "rest-f.png" }
  };

  /* ── 1-b. v1.9.9 시대 모드 그림 — 오른쪽 몬스터 · 왼쪽 어깨 너머 아군(성별) ──
     v1.9.11 — 배경 그림(성벽·우주정거장)은 대표님 지시로 걷어냈다. 무대는 순백(#ffffff). */
  var ERA_VER = 1916;   // v1.9.16 — 미래 '쉬는 중' 일러스트(남/여) · 메카 보스 3종 추가(미래도 4종)
  var ERA_BASE = "brand/battle/";
  function eraUrl(file) { return ERA_BASE + file + "?v=" + ERA_VER; }
  var ERA_ART = {
    medieval: {
      // v1.9.14 — 대표님이 보낸 시안 3종(보라 날개 슬라임·초록 선인장·빨간 버섯)을 기존 슬라임과 함께 4종 풀로 쓴다.
      //   foe 는 foes 가 없을 때를 위한 단일 값(구버전 호환)이다.
      foes: ["foe-medieval.png", "foe-medieval-bat.png", "foe-medieval-cactus.png", "foe-medieval-mushroom.png"],
      foe: "foe-medieval.png",
      ally: { M: "ally-medieval-m.png", F: "ally-medieval-f.png" },
      // v1.9.15 — '쉬는 중'(idle)일 때만 무대 가득 채우는 일러스트 (남/여 한 벌)
      rest: { M: "rest-medieval-m.jpg", F: "rest-medieval-f.jpg" }
    },
    future: {
      // v1.9.16 — 대표님이 보낸 메카 보스 3종(보라·빨강 코어 / 거미형 / 다족 보행)을 기존과 함께 4종 풀로.
      foes: ["foe-future.png", "foe-future-mecha1.png", "foe-future-mecha2.png", "foe-future-mecha3.png"],
      foe: "foe-future.png",
      ally: { M: "ally-future-m.png", F: "ally-future-f.png" },
      // v1.9.16 — '쉬는 중'(idle)일 때만 무대 가득 채우는 일러스트 (남/여 한 벌 · 일상복)
      rest: { M: "rest-future-m.jpg", F: "rest-future-f.jpg" }
    }
  };

  /* ── 2. 상태 ─────────────────────────────────────────────────────────── */
  var st = {
    host: null, stage: null, elRest: null, elRun: null, still: null,
    chipEl: null, noteEl: null, fx: null,
    mode: "idle",            // idle(쉬는 중) | work(근무 중) | done(퇴근 축하)
    lv: 1, gender: "", userSig: "", sig: "",
    era: "", eraSig: "",     // v1.9.9 — "present" | "medieval" | "future"
    foeEl: null, allyEl: null, foe: "",   // v1.9.14 — 지금 무대에 세운 몬스터 파일명(상태가 이어지는 동안 고정)
    restEl: null,                          // v1.9.15 — 중세 '쉬는 중' 일러스트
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
          '<img class="bt-rest" id="btRestArt" alt="" decoding="async">' +
          '<img class="bt-ally" id="btAlly" alt="" decoding="async">' +
          '<img class="bt-foe" id="btFoe" alt="" decoding="async">' +
          '<div class="bt-flash" aria-hidden="true"></div>' +
          '<div class="bt-slash" aria-hidden="true"></div>' +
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
    st.foeEl = host.querySelector("#btFoe");
    st.allyEl = host.querySelector("#btAlly");
    st.restEl = host.querySelector("#btRestArt");

    setAssetSrc(genderOf(), true);
    setEra(eraNow());          // v1.9.9 — 설정의 시대 모드(중세·현재·미래)를 먼저 맞춘다
    preloadAll();
    preloadEra();              // v1.9.14 — 몬스터 4종·어깨 너머 아군을 미리 받아 둔다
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

  /* v1.9.14 — 시대 모드 그림(중세 몬스터 4종 · 미래 몬스터)과 어깨 너머 아군을 미리 받아 둔다.
     뽑기가 바뀌는 순간(출근)에 빈 칸이 잠깐 보이지 않게. */
  function preloadEra() {
    ["medieval", "future"].forEach(function (e) {
      foeListOf(e).forEach(function (f) {
        try { var im = new Image(); im.src = eraUrl(f); } catch (err) {}
      });
      var a = ERA_ART[e] && ERA_ART[e].ally;
      var r = ERA_ART[e] && ERA_ART[e].rest;   // v1.9.15 — 중세 '쉬는 중' 일러스트도 미리 받아 둔다
      ["M", "F"].forEach(function (g) {
        if (a && a[g]) { try { var im2 = new Image(); im2.src = eraUrl(a[g]); } catch (err) {} }
        if (r && r[g]) { try { var im3 = new Image(); im3.src = eraUrl(r[g]); } catch (err2) {} }
      });
    });
  }

  /* v1.9.14 — 중세·미래 몬스터(중세 4종 · 미래 4종)를 번갈아 세운다
     · 중세 모드로 들어올 때(새로고침·모드 전환) 한 마리를 뽑고, 그 상태가 이어지는 동안에는 고정한다
       (1초마다 갈아끼우면 몬스터가 덜덜 떨리는 것처럼 보인다)
     · 출근을 찍으면 다음 마리로 바뀐다 — 한 마리와 싸우고 다음 판으로 넘어가는 느낌 */
  function foeListOf(era) {
    var a = ERA_ART[era];
    if (!a) return [];
    if (a.foes && a.foes.length) return a.foes;
    return a.foe ? [a.foe] : [];
  }

  function pickFoe(era, avoid) {
    var list = foeListOf(era);
    if (!list.length) return "";
    if (list.length === 1) return list[0];
    var i = Math.floor(Math.random() * list.length);
    if (avoid && list[i] === avoid) i = (i + 1 + Math.floor(Math.random() * (list.length - 1))) % list.length;
    return list[i];
  }

  function setFoe(file) {
    if (!file) return;
    st.foe = file;
    if (!st.foeEl) return;
    if (st.foeEl.getAttribute("data-foe") === file) return;
    st.foeEl.setAttribute("data-foe", file);
    st.foeEl.src = eraUrl(file);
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
    var prev = st.era;
    st.era = v;
    if (st.host) st.host.setAttribute("data-era", v);
    var art = ERA_ART[v];
    if (!art) return v;
    // v1.9.16 — 중세·미래 모두 4종 풀에서 한 마리를 세운다.
    //   이 무대에 이미 서 있는 몬스터가 있으면 그대로 둔다 (성별만 바뀐 경우 등)
    var list = foeListOf(v);
    var keep = (prev === v) && st.foe && list.indexOf(st.foe) >= 0;
    setFoe(keep ? st.foe : pickFoe(v, ""));
    var g = st.gender === "F" ? "F" : "M";
    var ally = (art.ally && (art.ally[g] || art.ally.M)) || "";
    if (st.allyEl && ally && st.allyEl.getAttribute("data-ally") !== ally) {
      st.allyEl.setAttribute("data-ally", ally);
      st.allyEl.src = eraUrl(ally);
    }
    // v1.9.15 — 중세 '쉬는 중' 일러스트도 성별 벌로 갈아끼운다
    var rest = (art.rest && (art.rest[g] || art.rest.M)) || "";
    if (st.restEl && rest && st.restEl.getAttribute("data-rest") !== rest) {
      st.restEl.setAttribute("data-rest", rest);
      st.restEl.src = eraUrl(rest);
    }
    // v1.9.12 — 전투창이 없어졌으므로 시대를 바꿔도 상태 배지만 그대로다
    return v;
  }

  /* v1.9.12 — 위쪽 상태 배지 하나 (현재·중세·미래 공통)
     하단 검은 전투창(#btDlg)은 걷어냈다. 무대는 순백에 왼쪽 아군·오른쪽 몬스터만. */
  function paintChip(mode) {
    if (mode === "work") chip("🏃 " + t("bt.work") + " · Lv." + st.lv);
    else if (mode === "done") chip("🎉 " + t("bt.out"));
    else chip("😴 " + t("bt.rest"));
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
    // v1.9.12 — 전투창을 걷어냈으므로 중세·미래도 위쪽 상태 배지 하나만 남긴다
    var era = eraNow();
    if (era !== st.era) setEra(era, true);
    if (st.era !== "present") {
      st.host.setAttribute("data-act", mode === "work" ? "work" : (mode === "done" ? "done" : "rest"));
    } else if (mode === "work") {
      st.host.setAttribute("data-act", "work");
    } else if (mode === "done") {
      st.host.setAttribute("data-act", "done");
    } else {
      st.host.setAttribute("data-act", "rest");
    }
    paintChip(mode);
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
      if (working) paintChip("work");
      return;
    }
    st.sig = sig;
    applyMode(working ? "work" : "idle");
  }

  /* ── 8. 축하 효과 (가볍게 — 몇 개만) ─────────────────────────────────── */
  function burst(n, x, y) {
    if (!st.fx) return;   // v1.9.11 — 움직임 줄이기 설정과 무관하게 늘 터뜨린다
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
      paintChip("done");                                  // v1.9.12 — 중세·미래도 같은 '🎉 퇴근 완료' 배지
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
    // v1.9.14 — 출근을 찍으면 몬스터를 다음 마리로 갈아 세운다 (v1.9.16 — 미래 메카도 같다)
    if (st.era !== "present") setFoe(pickFoe(st.era, st.foe));
    // v1.9.10 — 서명에 시대(era)를 넣어 syncState() 의 서명과 어긋나지 않게 한다
    //   (어긋나면 출근 직후 첫 동기화에서 그 자리에서 상태를 다시 그려 '쉬는 중'으로 떨어질 수 있었다)
    st.sig = st.lv + "|true|" + st.gender + "|" + st.era;
    paintChip("work");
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
    paintChip(m);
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
    foes: foeListOf,                                  // v1.9.14 — 시대별 몬스터 목록
    foeNow: function () { return st.foe; },
    setFoe: function (f) { setFoe(f); return st.foe; },
    restNow: function () { return st.restEl ? (st.restEl.getAttribute("data-rest") || "") : ""; },   // v1.9.15
    reduced: reducedMotion
  };
})();

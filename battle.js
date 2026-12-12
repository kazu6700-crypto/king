/* ══════════════════════════════════════════════════════════════════════════
   출근온 — 홈 마스코트 배너 (v1.9.1)
   흰 바탕 한 칸에서 우리 마스코트(남색 머리 + 주황 브릿지 + 민트 맨투맨)가
     · 출근 전(쉬는 중)  → 서서 편하게 쉬는 애니메이션(rest-*.mp4) 반복 · 배지 😴 쉬는 중
     · 출근 직후/근무 중 → 오른쪽을 향해 달리는 영상(run-*.mp4) 반복 · 배지 🏃 근무 중 · Lv.X
     · 퇴근 직후        → 잠깐 더 달린 뒤 🎉 퇴근 완료! 배지를 띄우고 다시 쉬는 중으로 돌아간다
   · 그림은 성별에 따라 한 벌 — 남자(rest-m·run-m) / 여자(rest-f·run-f)
     (getUser().gender === "F" 면 여자 벌, 계정·성별이 바뀌면 그 자리에서 갈아끼운다)
   · 영상 두 개(쉬는 중·달리기)를 미리 물려 두고 상태에 맞는 것만 재생한다
     → 출근·퇴근 순간에 다시 받아 오지 않아 끊김 없이 바로 바뀐다.
   · 영상은 모두 흰 바탕(#ffffff)에 민트 바닥 톤을 구워 넣은 그림이라 배너 바탕과 이음매가 없다.
   · 영상은 muted · loop · playsinline 으로만 재생한다(소리 없음). 자동재생이 막히면
     그 상태의 정지 그림(rest-*.png / run-*.png)을 그대로 보여 준다 — 빈칸이 생기지 않는다.
   · 화면에 보이지 않을 때는 재생하지 않고, 다시 보이면 이어서 튼다(배터리·데이터 아낌).
   · 색·모양은 battle.css 가 맡는다. 여기서는 상태(mode)와 배지 문구만 바꾼다.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  if (typeof t !== "function" || typeof getCharState !== "function" || typeof I18N_ROWS !== "object") return;

  var ART_VER = 191;
  var ART_BASE = "brand/run/";
  function artUrl(file) { return ART_BASE + file + "?v=" + ART_VER; }

  /* ── 0. 문구 ─────────────────────────────────────────────────────────── */
  Object.assign(I18N_ROWS, {
    "bt.rest": ["쉬는 중", "Resting"],
    "bt.work": ["근무 중", "On the clock"],
    "bt.in": ["출근 완료", "Checked in"],
    "bt.out": ["퇴근 완료", "Checked out"]
  });

  /* ── 1. 그림 한 벌 (남/여) ────────────────────────────────────────────── */
  var ART = {
    M: { run: "run-m.mp4", runPoster: "run-m.png", rest: "rest-m.mp4", restPoster: "rest-m.png" },
    F: { run: "run-f.mp4", runPoster: "run-f.png", rest: "rest-f.mp4", restPoster: "rest-f.png" }
  };

  /* ── 2. 상태 ─────────────────────────────────────────────────────────── */
  var st = {
    host: null, stage: null, vRest: null, vRun: null, still: null,
    chipEl: null, noteEl: null, fx: null,
    mode: "idle",            // idle(쉬는 중) | work(근무 중) | done(퇴근 축하)
    lv: 1, gender: "", userSig: "", sig: "",
    active: "",              // 지금 재생 중인 영상 ("rest" | "run")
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
        '<video class="bt-video bt-vid-rest" id="btVRest" muted loop playsinline preload="auto" aria-hidden="true" disablepictureinpicture webkit-playsinline></video>' +
        '<video class="bt-video bt-vid-run" id="btVRun" muted loop playsinline preload="auto" aria-hidden="true" disablepictureinpicture webkit-playsinline></video>' +
        '<div class="bt-fx" id="btFx" aria-hidden="true"></div>' +
        '<span class="bt-chip" id="btChip"></span>' +
        '<span class="bt-note" id="btNote"></span>' +
      '</div>';

    st.host = host;
    st.stage = host.querySelector("#btStage");
    st.vRest = host.querySelector("#btVRest");
    st.vRun = host.querySelector("#btVRun");
    st.still = host.querySelector("#btStill");
    st.fx = host.querySelector("#btFx");
    st.chipEl = host.querySelector("#btChip");
    st.noteEl = host.querySelector("#btNote");

    bindVideo(st.vRest, "rest");
    bindVideo(st.vRun, "run");

    // 자동재생이 막힌 기기: 배너를 한 번 누르면 지금 상태의 영상을 이어서 튼다
    st.stage.addEventListener("click", function () {
      var v = activeVideo();
      if (v && v.paused) playActive(true);
    });

    setAssetSrc(genderOf(), true);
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
      var v = activeVideo();
      if (v && v.paused) playActive();      // 쉬는 중이든 근무 중이든 멈춰 있으면 다시 튼다
    });
    return true;
  }

  function bindVideo(v, key) {
    if (!v) return;
    v.addEventListener("playing", function () {
      st.active = key;
      if (st.stage) st.stage.classList.add("playing");
    });
    v.addEventListener("pause", function () {
      if (st.active === key && st.stage) st.stage.classList.remove("playing");
    });
    v.addEventListener("error", function () {
      // 영상이 없거나 못 읽으면 그 상태의 정지 그림을 그대로 보여 준다
      if (st.active === key && st.stage) st.stage.classList.remove("playing");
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
    return (mode === "idle") ? a.restPoster : a.runPoster;
  }

  function setAssetSrc(g, force) {
    var a = ART[g] || ART.M;
    if (!force && st.gender === g) return;
    st.gender = g;

    [["rest", st.vRest, a.rest, a.restPoster], ["run", st.vRun, a.run, a.runPoster]].forEach(function (it) {
      var key = it[0], v = it[1], file = it[2], poster = it[3];
      if (!v) return;
      v.setAttribute("data-file", file);
      v.poster = artUrl(poster);
      try {
        v.src = artUrl(file);
        v.load();
      } catch (e) { console.warn("bt", e); }
    });
    if (st.still) st.still.src = artUrl(stillOf(st.mode, a));

    // 지금 상태에 맞는 영상을 그 자리에서 새로 튼다 (쉬는 중이면 쉬는 영상)
    st.active = "";
    pauseInactive();
    playActive();
  }

  function activeVideo() {
    if (!st.stage) return null;
    var m = st.stage.getAttribute("data-mode");
    return (m === "idle") ? st.vRest : st.vRun;
  }

  function pauseInactive() {
    var keep = activeVideo();
    if (st.vRest && st.vRest !== keep) { try { st.vRest.pause(); } catch (e) {} }
    if (st.vRun && st.vRun !== keep) { try { st.vRun.pause(); } catch (e) {} }
  }

  /* ── 5. 재생 ─────────────────────────────────────────────────────────── */
  function playActive(userTap) {
    var v = activeVideo();
    if (!v) return;
    if (reducedMotion() && !userTap) return;      // 움직임 줄이기 설정이면 정지 그림 유지
    pauseInactive();
    if (!v.paused) return;
    var p = v.play();
    if (p && typeof p.catch === "function") {
      p.catch(function () {
        // 자동재생 차단 — 그 상태의 정지 그림이 이미 깔려 있으므로 빈칸이 생기지 않는다
        if (st.stage) st.stage.classList.remove("playing");
      });
    }
  }

  /* ── 6. 배지·안내문 ──────────────────────────────────────────────────── */
  function chip(txt) { if (st.chipEl) st.chipEl.textContent = txt; }

  function note(txt, keepMs) {
    if (!st.noteEl) return;
    if (!txt) { st.noteEl.classList.remove("on"); return; }
    st.noteEl.textContent = txt;
    st.noteEl.classList.add("on");
    if (keepMs) timer(function () { if (st.noteEl) st.noteEl.classList.remove("on"); }, keepMs);
  }

  /* ── 7. 근무 중 판정 ────────────────────────────────────────────────────
     오늘 내 기록에 '출근'이 있고 아직 '퇴근'이 없는 현장(캠프)이 하나라도 있으면 근무 중.
     현장이 여럿이면 캠프별로 본다 (A 현장 퇴근 · B 현장 근무 중이면 근무 중). */
  function workingNow() {
    try {
      var u = (typeof getUser === "function") ? getUser() : null;
      if (!u) return false;
      var ph = (typeof dg === "function") ? dg(u.phone) : String(u.phone || "").replace(/[^0-9]/g, "");
      var today = (typeof todayStr === "function") ? todayStr() : new Date().toISOString().slice(0, 10);
      var logs = (typeof getLogs === "function") ? getLogs() : [];
      var camps = {};
      logs.forEach(function (l) {
        if (!l || l.date !== today) return;
        var lph = (typeof dg === "function") ? dg(l.userPhone || l.phone) : String(l.userPhone || l.phone || "").replace(/[^0-9]/g, "");
        if (ph && lph !== ph) return;
        var k = String(l.wsId || l.wsName || "ws");
        if (!camps[k]) camps[k] = { in: false, out: false };
        if (l.mode === "출근") camps[k].in = true;
        if (l.mode === "퇴근") camps[k].out = true;
      });
      return Object.keys(camps).some(function (k) { return camps[k].in && !camps[k].out; });
    } catch (e) { return false; }
  }

  function lvNow() {
    try {
      var u = (typeof getUser === "function") ? getUser() : null;
      if (!u) return st.lv;
      var logs = (typeof getLogs === "function" ? getLogs() : []).filter(function (l) {
        return (typeof dg === "function" ? dg(l.phone) : l.phone) === dg(u.phone);
      });
      return getCharState(logs, u).lv;
    } catch (e) { return st.lv; }
  }

  /* ── 8. 상태 → 화면 ──────────────────────────────────────────────────── */
  function applyMode(mode) {
    if (!st.stage) return;
    var a = ART[st.gender] || ART.M;
    st.mode = mode;
    st.stage.setAttribute("data-mode", mode);
    if (st.still) st.still.src = artUrl(stillOf(mode, a));

    if (mode === "work") {
      st.host.setAttribute("data-act", "work");
      chip("🏃 " + t("bt.work") + " · Lv." + st.lv);
      pauseInactive();
      playActive();
    } else if (mode === "done") {
      st.host.setAttribute("data-act", "done");
      chip("🎉 " + t("bt.out"));
      pauseInactive();     // 달리기 영상이 그대로 이어진다
      playActive();
    } else {
      st.host.setAttribute("data-act", "rest");
      chip("😴 " + t("bt.rest"));
      pauseInactive();
      playActive();        // 쉬는 중도 애니메이션으로 움직인다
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
    var sig = st.lv + "|" + working + "|" + g;
    if (st.mode === "done") { st.sig = sig; return; }   // 축하 연출 중에는 덮지 않는다
    if (sig === st.sig) {
      // 같은 상태라도 배지 숫자(Lv)는 최신으로, 영상이 멈춰 있으면 다시 튼다
      if (working) chip("🏃 " + t("bt.work") + " · Lv." + st.lv);
      var v = activeVideo();
      if (v && v.paused) playActive();
      return;
    }
    st.sig = sig;
    applyMode(working ? "work" : "idle");
  }

  /* ── 9. 축하 효과 (가볍게 — 몇 개만) ─────────────────────────────────── */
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

  /* ── 10. 재생 진입점 (index.html 이 부르는 두 함수) ──────────────────── */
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
      // 1) 잠깐 더 달린다 — 2) 🎉 퇴근 완료! 3) 쉬는 중(rest-*.mp4)으로 복귀
      applyMode("work");                                  // 달리기 영상이 이어서 돈다
      st.mode = "done";
      st.stage.setAttribute("data-mode", "done");
      st.host.setAttribute("data-act", "done");
      chip("🎉 " + t("bt.out"));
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
    st.sig = st.lv + "|true|" + st.gender;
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
    assets: ART,
    artBase: ART_BASE,
    artVer: ART_VER
  };
})();

/* ══════════════════════════════════════════════════════════════════════════
   출근온 — 홈 전투 배너 (v1.8.10)
   흰 바탕 한 칸에서 SD 황금 기사가 쉬고 있다가,
     · 출근(QR 체크) 성공 → 일어나 마물에게 돌진해 벤다 → 근무 중에는 계속 대치·베기를 돈다
     · 퇴근 성공         → 깜짝 놀라 땀을 튀기며 왼쪽으로 달아난다 → 마물이 사라지고 다시 쉰다
   · 용사는 성별에 따라 한 장 — hero.png(남) / hero-f.png(여) · 검을 이미 들고 있다
     (getUser().gender === "F" 면 hero-f.png, 계정·성별이 바뀌면 그 자리에서 다시 마운트,
      그림이 없거나 로드에 실패하면 hero.png 로 폴백)
   · 마물 9종은 brand/battle/mob-*.png 이미지 (같은 SD 톤 · 배경 투명)
   · 쉬는 중 · 퇴근 완료에는 마물이 아예 없다(숨김). 전투·도주·근무가 시작될 때만 나타난다.
   · v1.8.10 — '근무 중'(오늘 출근만 있고 아직 퇴근이 없는 상태)에는 마물과 계속 대치하며
     3.4초마다 한 번 가볍게 전진 베기(슬래시 + 피격)를 돈다. 그 사이에는 CSS 호흡만 돈다.
   · 전투·도주 때만 짧게 rAF. 대기·근무의 쉬는 구간은 CSS 애니메이션만 (스크립트 부담 최소).
   · 배경 그림 없음 — 흰 바탕에 발밑 옅은 그림자만.
   · 완료 알림(가운데 보라 체크)이 떠 있으면 0.6초까지만 기다리고 시작한다 — 오래 비우지 않는다.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  if (typeof t !== "function" || typeof getCharState !== "function" || typeof I18N_ROWS !== "object") return;

  var ART_VER = 189;
  var ART_BASE = "brand/battle/";
  function artUrl(file) { return ART_BASE + file + "?v=" + ART_VER; }

  /* ── 0. 문구 ─────────────────────────────────────────────────────────── */
  Object.assign(I18N_ROWS, {
    "bt.rest": ["쉬는 중", "Resting"],
    "bt.work": ["근무 중", "On the clock"],
    "bt.win": ["승리!", "Victory!"],
    "bt.flee": ["도망 중!", "Running away!"],
    "bt.in": ["출근 완료", "Checked in"],
    "bt.out": ["퇴근 완료", "Checked out"],
    "bt.mob.slime": ["슬라임", "Slime"],
    "bt.mob.mushroom": ["버섯몹", "Mushroom"],
    "bt.mob.wolf": ["늑대", "Wolf"],
    "bt.mob.boar": ["멧돼지", "Boar"],
    "bt.mob.orc": ["오크", "Orc"],
    "bt.mob.minotaur": ["미노타우로스", "Minotaur"],
    "bt.mob.cyclops": ["사이클롭스", "Cyclops"],
    "bt.mob.baphomet": ["바포메트", "Baphomet"],
    "bt.mob.dragon": ["드래곤", "Dragon"]
  });

  /* ── 1. 레벨 구간 → 마물 (숫자만 바꾸면 구간이 바뀐다) ────────────────── */
  const MOB_BANDS = [
    { from: 1,   to: 30,   pool: ["slime", "mushroom"] },
    { from: 31,  to: 60,   pool: ["wolf", "boar"] },
    { from: 61,  to: 100,  pool: ["orc", "minotaur", "cyclops"] },
    { from: 101, to: 130,  pool: ["baphomet"] },                      // 염소 뿔 악마
    { from: 131, to: 150,  pool: ["dragon"] }                         // 최종 보스
  ];

  function bandFor(lv) {
    const l = Math.max(1, Math.round(Number(lv) || 1));
    return MOB_BANDS.find(b => l >= b.from && l <= b.to) || MOB_BANDS[MOB_BANDS.length - 1];
  }
  function mobFor(lv) {
    const b = bandFor(lv);
    const l = Math.max(1, Math.round(Number(lv) || 1));
    const key = b.pool[(l - b.from) % b.pool.length] || b.pool[0];
    // 드래곤은 레벨이 오를수록 조금 더 크고 진하게
    const power = key === "dragon" ? Math.min(1, Math.max(0, (l - 131) / 19)) : 0;
    return { key: key, band: b, power: power };
  }

  /* ── 2. 그림 (용사 1장 · 마물 9장 · 모두 투명 PNG) ──────────────────────
     h = 배너 높이에 대한 캐릭터 높이(%), x = 가로 위치(%)                        */
  const HERO_M = { file: "hero.png",   h: 68, x: 30 };
  const HERO_F = { file: "hero-f.png", h: 68, x: 30 };
  const HERO = HERO_M;                                    // 남성 기본 (옛 이름 그대로 둔다)
  const MOBS = {
    slime:    { file: "mob-slime.png",    h: 42, x: 70 },
    mushroom: { file: "mob-mushroom.png", h: 52, x: 70 },
    wolf:     { file: "mob-wolf.png",     h: 44, x: 68 },
    boar:     { file: "mob-boar.png",     h: 42, x: 68 },
    orc:      { file: "mob-orc.png",      h: 54, x: 70 },
    minotaur: { file: "mob-minotaur.png", h: 54, x: 70 },
    cyclops:  { file: "mob-cyclops.png",  h: 54, x: 70 },
    baphomet: { file: "mob-baphomet.png", h: 58, x: 70 },
    dragon:   { file: "mob-dragon.png",   h: 71, x: 64 }
  };

  /* ── 3. 공통 동작 프레임 (코드로 보간 · x·y=이동px, rot=기울기, sc=크기,
        flip=좌우, op=투명도) ────────────────────────────────────────────── */
  const HERO_FRAMES = {
    rest:    { x: 0,   y: 1,   rot: 3,   sc: .97,  flip: 1,  op: 1 },
    stand:   { x: 0,   y: -3,  rot: 0,   sc: 1,    flip: 1,  op: 1 },
    guard:   { x: 6,   y: -5,  rot: -5,  sc: 1.02, flip: 1,  op: 1 },
    wind:    { x: -8,  y: -8,  rot: -14, sc: 1.02, flip: 1,  op: 1 },
    strike:  { x: 54,  y: -2,  rot: 20,  sc: 1.04, flip: 1,  op: 1 },
    vict:    { x: 2,   y: -11, rot: -3,  sc: 1.05, flip: 1,  op: 1 },
    startle: { x: -4,  y: -9,  rot: -15, sc: 1.03, flip: 1,  op: 1 },
    flee:    { x: -44, y: -7,  rot: 15,  sc: .99,  flip: -1, op: 1 },
    fleeFar: { x: -118,y: -4,  rot: 20,  sc: .98,  flip: -1, op: 1 },
    gone:    { x: -198,y: -2,  rot: 17,  sc: .96,  flip: -1, op: 0 },
    walkIn:  { x: -74, y: -2,  rot: 6,   sc: .99,  flip: 1,  op: 1 }
  };
  const MOB_FRAMES = {
    idle:  { x: 0,   y: 0,  rot: 0,   sc: 1,   op: 1 },
    roar:  { x: -14, y: -7, rot: -5,  sc: 1.13,op: 1 },
    hit:   { x: 17,  y: 5,  rot: 12,  sc: .92, op: 1 },
    hit2:  { x: 28,  y: 8,  rot: -16, sc: .84, op: 1 },
    die:   { x: 34,  y: 22, rot: -78, sc: .78, op: 0 },
    gone:  { x: 34,  y: 24, rot: -84, sc: .76, op: 0 }
  };

  const NUM = ["x", "y", "rot", "sc", "flip", "op"];
  const NUM_MOB = ["x", "y", "rot", "sc", "op"];

  const clamp01 = v => (v < 0 ? 0 : (v > 1 ? 1 : v));
  const easeIO = k => (k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2);
  const easeOut = k => 1 - Math.pow(1 - k, 3);
  const easeIn = k => k * k * k;
  const EASE = { io: easeIO, out: easeOut, in: easeIn };
  const seg = (v, a, b) => clamp01((v - a) / Math.max(1, b - a));

  function mixFrames(fa, fb, k, keys) {
    const o = {};
    for (let i = 0; i < keys.length; i++) {
      const key = keys[i];
      const a = fa[key] === undefined ? 0 : fa[key];
      const b = fb[key] === undefined ? 0 : fb[key];
      o[key] = a + (b - a) * k;
    }
    return o;
  }

  // 트랙: [[시각(ms), 프레임이름, 이징], ...] — 프레임 사이를 이징으로 이어 붙인다
  function trackAt(track, t, base) {
    const get = name => (name === "rest" ? base() : Object.assign({}, HERO_FRAMES[name]));
    if (t <= track[0][0]) return get(track[0][1]);
    const last = track[track.length - 1];
    if (t >= last[0]) return get(last[1]);
    for (let i = 0; i < track.length - 1; i++) {
      const A = track[i], B = track[i + 1];
      if (t >= A[0] && t < B[0]) {
        const k = (EASE[B[2]] || easeIO)(seg(t, A[0], B[0]));
        return mixFrames(get(A[1]), get(B[1]), k, NUM);
      }
    }
    return get(last[1]);
  }
  function trackAtMob(track, t) {
    const get = name => Object.assign({}, MOB_FRAMES[name]);
    if (t <= track[0][0]) return get(track[0][1]);
    const last = track[track.length - 1];
    if (t >= last[0]) return get(last[1]);
    for (let i = 0; i < track.length - 1; i++) {
      const A = track[i], B = track[i + 1];
      if (t >= A[0] && t < B[0]) {
        const k = (EASE[B[2]] || easeIO)(seg(t, A[0], B[0]));
        return mixFrames(get(A[1]), get(B[1]), k, NUM_MOB);
      }
    }
    return get(last[1]);
  }

  /* ── 출근 전투 타임라인 (약 2.7초) ───────────────────────────────────── */
  const FIGHT_MS = 2700;
  const FIGHT_HERO = [
    [0,    "rest",   "io"],
    [170,  "stand",  "out"],
    [470,  "guard",  "io"],
    [820,  "wind",   "in"],
    [1000, "strike", "out"],
    [1160, "guard",  "out"],
    [1270, "wind",   "in"],
    [1400, "strike", "out"],
    [1610, "stand",  "io"],
    [1770, "vict",   "out"],
    [2120, "vict",   "io"],
    [2300, "stand",  "io"],
    [2560, "rest",   "io"]
  ];
  const FIGHT_MOB = [
    [0, "idle"], [470, "idle"], [720, "roar", "out"], [1000, "hit", "out"],
    [1180, "roar", "io"], [1400, "hit2", "out"], [1620, "die", "io"], [2010, "gone"]
  ];

  /* ── 퇴근 도주 타임라인 (약 1.9초) ──────────────────────────────────── */
  const FLEE_MS = 1900;
  const FLEE_HERO = [
    [0,    "rest",   "io"],
    [120,  "startle","out"],
    [330,  "startle","io"],
    [430,  "flee",   "in"],
    [700,  "fleeFar","out"],
    [960,  "gone",   "io"],
    [1090, "gone",   "io"],
    [1200, "walkIn", "out"],
    [1600, "rest",   "io"]
  ];
  const FLEE_MOB = [
    [0, "idle"], [520, "idle"], [720, "roar", "out"], [980, "idle", "io"]
  ];

  /* ── 근무 중 전투 루프 (v1.8.10) ───────────────────────────────────────
     한 번 베기 ≈ 1.1초, 3.4초마다 반복. 베기 사이에는 CSS 호흡·흔들림만 돈다. */
  const SWING_MS = 1080;
  const WORK_CYCLE_MS = 3400;
  const WORK_HERO = [
    [0,         "guard", "io"],
    [150,       "wind",  "in"],
    [330,       "strike","out"],
    [520,       "guard", "out"],
    [820,       "stand", "io"],
    [SWING_MS,  "stand", "io"]
  ];
  const WORK_MOB = [
    [0, "idle"], [300, "hit", "out"], [520, "idle", "io"], [SWING_MS, "idle", "io"]
  ];

  /* ── 4. 상태 ─────────────────────────────────────────────────────────── */
  const st = {
    host: null, stage: null, hero: null, heroImg: null, mobEl: null, mobImg: null,
    fx: null, chip: null, note: null, hit: null,
    sig: "", lv: 1, mobKey: "", power: 0,
    heroFile: "", userSig: "", heroFail: {},
    mode: "idle",                 // idle | work | fight | flee | starting
    t0: 0, raf: 0, last: 0, msg: "",
    workTimer: 0, swingRaf: 0,
    timers: []
  };

  /* ── 5. 화면 뼈대 (배경 그림 없음 — 흰 바탕) ─────────────────────────── */
  function mount() {
    if (st.host) return true;
    const host = document.getElementById("battleBanner");
    if (!host) return false;
    host.innerHTML = `
      <div class="bt-stage" id="btStage">
        <div class="bt-actor bt-hero bt-resting" id="btHero">
          <img class="bt-hero-img" id="btHeroImg" alt="">
          <span class="bt-zzz" id="btZzz" aria-hidden="true"><i>z</i><i>z</i><i>z</i></span>
          <span class="bt-alert" id="btAlert" aria-hidden="true">!</span>
        </div>

        <div class="bt-actor bt-mob" id="btMob"><img class="bt-mob-img" id="btMobImg" alt=""></div>

        <div class="bt-fx" id="btFx"></div>
        <div class="bt-hit" id="btHit"></div>
        <span class="bt-chip" id="btChip"></span>
        <span class="bt-note" id="btNote"></span>
      </div>`;

    st.host = host;
    st.stage = host.querySelector("#btStage");
    st.hero = host.querySelector("#btHero");
    st.heroImg = host.querySelector("#btHeroImg");
    st.mobEl = host.querySelector("#btMob");
    st.mobImg = host.querySelector("#btMobImg");
    st.fx = host.querySelector("#btFx");
    st.chip = host.querySelector("#btChip");
    st.note = host.querySelector("#btNote");
    st.hit = host.querySelector("#btHit");

    st.heroImg.onerror = function () {
      const failed = st.heroFile || HERO_M.file;
      st.heroFail[failed] = 1;
      if (failed !== HERO_M.file) {
        st.heroFile = HERO_M.file;
        st.heroImg.src = artUrl(HERO_M.file);
      }
    };
    syncHero(true);   // 성별에 맞는 용사 (여성이면 hero-f.png)

    applyRest();
    syncState();

    // 근로자 화면이 보일 때마다(레벨이 바뀌었을 수 있다) 다시 맞춘다
    try {
      const sw = document.getElementById("screenWorker");
      if (sw) new MutationObserver(() => { if (sw.style.display !== "none") syncState(); })
        .observe(sw, { attributes: true, attributeFilter: ["style"] });
    } catch (e) { /* 관찰 실패해도 배너는 그대로 돈다 */ }
    setInterval(() => {
      if (document.visibilityState === "visible" && (st.mode === "idle" || st.mode === "work")) syncState();
    }, 6000);
    return true;
  }

  /* ── 6. 그리기 ───────────────────────────────────────────────────────── */
  // 성별 → 용사 그림 (여성이면 hero-f.png · 그 밖엔 hero.png)
  function genderOf() {
    try {
      const u = (typeof getUser === "function") ? getUser() : null;
      return (u && String(u.gender || "").toUpperCase().charAt(0) === "F") ? "F" : "M";
    } catch (e) { return "M"; }
  }
  function heroDef() {
    if (genderOf() === "F" && !st.heroFail[HERO_F.file]) return HERO_F;
    return HERO_M;
  }
  function syncHero(force) {
    if (!st.heroImg) return;
    const def = heroDef();
    if (!force && st.heroFile === def.file) return;
    st.heroFile = def.file;
    st.hero.style.left = def.x + "%";
    st.hero.style.height = def.h + "%";
    st.heroImg.src = artUrl(def.file);
  }

  function myState() {
    const u = (typeof getUser === "function") ? getUser() : null;
    if (!u) return null;
    const logs = (typeof getLogs === "function" ? getLogs() : []).filter(l => dg(l.phone) === dg(u.phone));
    return { u: u, s: getCharState(logs, u) };
  }

  function paintMob(key, power) {
    const def = MOBS[key] || MOBS.slime;
    st.mobKey = MOBS[key] ? key : "slime";
    st.power = power || 0;
    st.mobEl.style.height = def.h + "%";
    st.mobEl.style.left = def.x + "%";
    if (st.mobImg.getAttribute("data-key") !== st.mobKey) {
      st.mobImg.setAttribute("data-key", st.mobKey);
      st.mobImg.setAttribute("data-file", def.file);
      st.mobImg.src = artUrl(def.file);
      st.mobImg.alt = "";
    }
    // 드래곤은 레벨이 오를수록 조금 더 크고 진하게
    st.mobImg.style.filter = st.mobKey === "dragon"
      ? "saturate(" + (1 + st.power * .45).toFixed(2) + ") brightness(" + (1 - st.power * .1).toFixed(2) + ")"
      : "";
  }

  function chip(txt) {
    if (st.chip) st.chip.textContent = txt;
  }
  function note(txt, keepMs) {
    if (!st.note) return;
    if (!txt) { st.note.classList.remove("on"); return; }
    st.note.textContent = txt;
    st.note.classList.add("on");
    if (keepMs) timer(() => { if (st.note) st.note.classList.remove("on"); }, keepMs);
  }
  function timer(fn, ms) {
    const id = setTimeout(fn, ms);
    st.timers.push(id);
    return id;
  }
  function clearTimers() {
    st.timers.forEach(clearTimeout);
    st.timers = [];
  }

  // ── 근무 중 판정 (v1.8.10) ─────────────────────────────────────────────
  //  오늘 내 기록에 '출근'이 있고 아직 '퇴근'이 없는 현장(캠프)이 하나라도 있으면 근무 중.
  //  현장이 여럿이면 캠프별로 본다 (A 현장 퇴근·B 현장 근무 중이면 근무 중).
  function workingNow() {
    try {
      const u = (typeof getUser === "function") ? getUser() : null;
      if (!u) return false;
      const ph = (typeof dg === "function") ? dg(u.phone) : String(u.phone || "").replace(/[^0-9]/g, "");
      const today = (typeof todayStr === "function") ? todayStr() : new Date().toISOString().slice(0, 10);
      const logs = (typeof getLogs === "function") ? getLogs() : [];
      const camps = {};
      logs.forEach(l => {
        if (!l || l.date !== today) return;
        const lph = (typeof dg === "function") ? dg(l.userPhone || l.phone) : String(l.userPhone || l.phone || "").replace(/[^0-9]/g, "");
        if (ph && lph !== ph) return;
        const k = String(l.wsId || l.wsName || "ws");
        if (!camps[k]) camps[k] = { in: false, out: false };
        if (l.mode === "출근") camps[k].in = true;
        if (l.mode === "퇴근") camps[k].out = true;
      });
      return Object.keys(camps).some(k => camps[k].in && !camps[k].out);
    } catch (e) { return false; }
  }

  function syncState() {
    if (!mount()) return;
    const me = myState();
    if (!me) return;
    // 계정·성별이 바뀌면 용사 그림을 그 자리에서 바꿔 다시 마운트한다
    const uSig = (typeof dg === "function" ? dg(me.u.phone) : String(me.u.phone || "")) + "|" + genderOf();
    if (uSig !== st.userSig) {
      st.userSig = uSig;
      syncHero(true);
    }
    const mob = mobFor(me.s.lv);
    const working = workingNow();
    const want = working ? "work" : "idle";
    const sig = me.s.lv + "|" + mob.key + "|" + want;
    if (sig === st.sig) return;
    st.sig = sig;
    st.lv = me.s.lv;
    paintMob(mob.key, mob.power);
    // 연출(전투·도주) 중에는 건드리지 않는다 — 끝날 때 상태로 다시 판단한다
    if (st.mode === "idle" || st.mode === "work") {
      if (working) beginWork({ quiet: true });
      else idleState();
    }
  }

  /* ── 7. 배치 ─────────────────────────────────────────────────────────── */
  function applyHero(p) {
    const flip = p.flip < 0 ? -1 : 1;
    st.hero.style.transform =
      "translate(-50%, 0) translate(" + p.x.toFixed(2) + "px, " + p.y.toFixed(2) + "px)" +
      " rotate(" + p.rot.toFixed(2) + "deg) scale(" + (p.sc * flip).toFixed(3) + ", " + p.sc.toFixed(3) + ")";
    st.hero.style.opacity = String(clamp01(p.op));
  }
  function applyMob(p) {
    st.mobEl.style.transform =
      "translate(-50%, 0) translate(" + p.x.toFixed(2) + "px, " + p.y.toFixed(2) + "px)" +
      " rotate(" + p.rot.toFixed(2) + "deg) scale(" + p.sc.toFixed(3) + ")";
    st.mobEl.style.opacity = String(clamp01(p.op));
  }
  function hideMob() {
    st.mobEl.style.opacity = "0";
    st.mobEl.style.visibility = "hidden";
    st.mobEl.style.transform = "translate(-50%, 0)";
    st.mobImg.style.visibility = "hidden";
  }
  function showMob() {
    st.mobEl.style.visibility = "visible";
    st.mobImg.style.visibility = "";
  }
  function applyRest() {
    st.hero.classList.add("bt-resting");
    st.hero.style.opacity = "1";
    st.hero.style.transform = "translate(-50%, 0)";
    hideMob();                     // 쉬는 중에는 마물이 없다
  }
  function idleState() {
    st.mode = "idle";
    stopWorkLoop();
    if (st.host) st.host.removeAttribute("data-act");
    if (st.hero) { st.hero.classList.remove("bt-working"); st.hero.style.transform = ""; }
    if (st.mobEl) { st.mobEl.style.transform = ""; st.mobEl.style.opacity = "0"; }
    applyRest();
    chip("😴 " + t("bt.rest"));
  }

  /* ── 근무 중(work) — 마물과 계속 대치하며 주기적으로 벤다 (v1.8.10) ────── */
  function beginWork(opts) {
    if (!mount()) return false;
    const me = myState();
    const lv = me ? me.s.lv : st.lv;
    const mob = mobFor(lv);
    st.mode = "work";
    st.lv = lv;
    st.sig = lv + "|" + mob.key + "|work";
    paintMob(mob.key, mob.power);
    if (st.host) st.host.setAttribute("data-act", "work");
    st.hero.classList.remove("bt-resting");
    st.hero.classList.add("bt-working");
    st.hero.style.opacity = "1";
    st.hero.style.transform = "";
    showMob();
    // 마물은 짧게 다시 나타난다 (전투 뒤 사라졌다가 다시 대치)
    st.mobEl.style.transition = "opacity .32s ease";
    st.mobEl.style.opacity = "0";
    void st.mobEl.offsetWidth;
    st.mobEl.style.opacity = "1";
    st.mobEl.style.transform = "";
    timer(function () { if (st.mobEl) st.mobEl.style.transition = ""; }, 460);
    chip(battleChip());
    if (opts && opts.from === "fight") note(t("bt.work"), 2600);
    startWorkLoop();
    return true;
  }

  function stopWorkLoop() {
    if (st.workTimer) { clearInterval(st.workTimer); st.workTimer = 0; }
    if (st.swingRaf) { cancelAnimationFrame(st.swingRaf); st.swingRaf = 0; }
    if (st.mobEl) { st.mobEl.style.transition = ""; st.mobEl.style.animation = ""; }
    if (st.hero) st.hero.classList.remove("bt-working");
  }

  function startWorkLoop() {
    if (st.workTimer) clearInterval(st.workTimer);
    st.workTimer = setInterval(swingOnce, WORK_CYCLE_MS);   // 3.4초마다 한 번 베기
  }

  // 한 번 베기 — 짧게 rAF로 그리고, 끝나면 CSS 호흡 자세로 돌아간다
  function swingOnce() {
    if (st.mode !== "work") { if (st.workTimer) { clearInterval(st.workTimer); st.workTimer = 0; } return; }
    if (document.visibilityState !== "visible") return;   // 화면이 꺼져 있으면 베지 않는다
    if (st.swingRaf) return;
    st.hero.classList.remove("bt-working");
    st.hero.style.transform = "";
    st.mobEl.style.animation = "none";   // 피격 흔들림이 CSS 대기 애니메이션에 가리지 않게
    let t0 = 0, hit = 0;
    function step(now) {
      st.swingRaf = 0;
      if (st.mode !== "work") return;
      if (!t0) t0 = now;
      const e = now - t0;
      applyHero(trackAt(WORK_HERO, e, restFrame));
      applyMob(trackAtMob(WORK_MOB, e));
      if (e > 300 && !hit) {
        hit = 1;
        const s1 = mobPoint(-16, -6);
        slash(s1.x - 2, s1.y);
        const s2 = mobPoint(-2, 0);
        sparks(s2.x, s2.y, 5);
      }
      if (e < SWING_MS) { st.swingRaf = requestAnimationFrame(step); return; }
      if (st.mode !== "work") return;
      // 베기 끝 → 다시 CSS 호흡 자세
      st.hero.style.transform = "";
      st.hero.classList.add("bt-working");
      st.mobEl.style.transform = "";
      st.mobEl.style.opacity = "1";
      st.mobEl.style.animation = "";
    }
    st.swingRaf = requestAnimationFrame(step);
  }

  /* ── 8. 효과 ─────────────────────────────────────────────────────────── */
  function heroPoint(dx, dy) {
    const r = st.hero.getBoundingClientRect(), s = st.stage.getBoundingClientRect();
    return { x: r.left - s.left + r.width / 2 + (dx || 0), y: r.top - s.top + r.height * .55 + (dy || 0) };
  }
  function mobPoint(dx, dy) {
    const r = st.mobEl.getBoundingClientRect(), s = st.stage.getBoundingClientRect();
    return { x: r.left - s.left + r.width / 2 + (dx || 0), y: r.top - s.top + r.height * .5 + (dy || 0) };
  }
  function addFx(el, x, y, life) {
    el.style.left = x + "px";
    el.style.top = y + "px";
    st.fx.appendChild(el);
    setTimeout(() => { if (el.parentNode) el.parentNode.removeChild(el); }, life);
  }
  function slash(x, y) {
    const el = document.createElement("div");
    el.className = "bt-slash";
    addFx(el, x, y, 460);
  }
  function sparks(x, y, n) {
    for (let i = 0; i < (n || 6); i++) {
      const el = document.createElement("div");
      el.className = "bt-spark";
      const ang = (-Math.PI / 2) + (i - (n || 6) / 2) * .34 + (Math.random() - .5) * .2;
      const d = 12 + Math.random() * 12;
      el.style.setProperty("--dx", (Math.cos(ang) * d).toFixed(1) + "px");
      el.style.setProperty("--dy", (Math.sin(ang) * d + 6).toFixed(1) + "px");
      addFx(el, x, y, 500);
    }
  }
  function dmg(x, y, txt) {
    const el = document.createElement("div");
    el.className = "bt-dmg";
    el.textContent = txt;
    addFx(el, x, y, 640);
  }
  function dust(x, y) {
    const el = document.createElement("div");
    el.className = "bt-dust";
    addFx(el, x, y, 580);
  }
  function sweat(x, y) {
    const el = document.createElement("div");
    el.className = "bt-sweat";
    addFx(el, x, y, 720);
  }
  function excl(x, y) {
    const el = document.createElement("div");
    el.className = "bt-excl";
    el.textContent = "!";
    addFx(el, x, y, 620);
  }
  function stars(x, y, n) {
    for (let i = 0; i < (n || 5); i++) {
      const el = document.createElement("div");
      el.className = "bt-star";
      el.textContent = "✦";
      el.style.setProperty("--dy", (-16 - Math.random() * 16).toFixed(0) + "px");
      el.style.left = (x + (Math.random() - .5) * 40).toFixed(0) + "px";
      el.style.top = (y + (Math.random() - .5) * 18).toFixed(0) + "px";
      st.fx.appendChild(el);
      setTimeout(() => { if (el.parentNode) el.parentNode.removeChild(el); }, 950);
    }
  }
  function flash() {
    st.hit.classList.remove("on");
    void st.hit.offsetWidth;
    st.hit.classList.add("on");
  }
  function shake() {
    st.stage.classList.remove("bt-shake");
    void st.stage.offsetWidth;
    st.stage.classList.add("bt-shake");
    setTimeout(() => st.stage.classList.remove("bt-shake"), 320);
  }
  function stageW() { return st.stage ? st.stage.getBoundingClientRect().width : 360; }

  /* ── 9. 재생 ─────────────────────────────────────────────────────────── */

  // 완료 알림(가운데 보라 체크 #cdBg)이 떠 있으면 사라진 뒤에 시작한다 — 알림과 연출이 겹치지 않게
  let pendPlay = null, pendTimer = 0;
  function queuePlay(parsed, mode, msg) {
    pendPlay = { parsed: parsed, mode: mode, msg: msg };
    if (pendTimer) return true;
    const t0 = Date.now();
    pendTimer = setInterval(function () {
      // v1.8.10 — 완료 알림(2.5초)을 끝까지 기다리지 않는다. 0.6초만 엇갈리면 바로 시작.
      if (document.getElementById("cdBg") && Date.now() - t0 < 600) return;
      clearInterval(pendTimer); pendTimer = 0;
      const p = pendPlay; pendPlay = null;
      if (p) playNow(p.parsed, p.mode, p.msg);
    }, 140);
    return true;
  }

  function play(parsed, mode, msg, opts) {
    if (!mount()) return false;
    if (!(opts && opts.now) && document.getElementById("cdBg")) return queuePlay(parsed, mode, msg);
    return playNow(parsed, mode, msg);
  }

  function battleChip() {
    return st.mode === "flee" ? ("🏃 " + t("bt.flee"))
      : ("⚔️ " + t("bt.mob." + st.mobKey) + " Lv." + st.lv);
  }

  function playNow(parsed, mode, msg) {
    if (!mount()) return false;
    st.mode = "starting";        // 동기화가 진행 중인 연출을 덮지 않게
    syncState();
    stopWorkLoop();
    clearTimers();
    done = {};
    st.msg = msg || "";
    st.mode = (mode === "퇴근") ? "flee" : "fight";
    st.t0 = 0;
    st.last = 0;
    st.host.setAttribute("data-act", "1");
    st.hero.classList.remove("bt-resting");
    st.hero.style.opacity = "1";
    showMob();
    st.mobEl.style.opacity = "0";      // 등장 연출이 0에서 올린다
    chip(battleChip());
    note("");
    start();
    return true;
  }

  function start() {
    if (st.raf) return;
    st.last = 0;
    st.raf = requestAnimationFrame(frame);
  }

  function frame(now) {
    st.raf = 0;
    if (st.mode === "idle") return;
    if (!st.last) st.last = now;
    const dt = Math.min(64, now - st.last);
    st.last = now;
    st.t0 += dt;
    const e = st.t0;

    if (st.mode === "fight") {
      applyHero(trackAt(FIGHT_HERO, e, restFrame));
      applyMob(mobAppear(e, trackAtMob(FIGHT_MOB, e)));
      fightCues(e);
      if (e >= FIGHT_MS) { finishFight(); return; }
    } else {
      applyHero(trackAt(FLEE_HERO, e, restFrame));
      applyMob(mobAppear(e, trackAtMob(FLEE_MOB, e)));
      fleeCues(e);
      if (e >= FLEE_MS) { idleState(); return; }
    }
    st.raf = requestAnimationFrame(frame);
  }

  function restFrame() { return Object.assign({}, HERO_FRAMES.rest); }

  // 첫 타격이 끝난 뒤 — 근무 중이면 전투 루프로, 아니면 쉬는 중으로
  function finishFight() {
    if (workingNow()) beginWork({ from: "fight" });
    else idleState();
  }

  // 마물 등장 — 왼쪽에서 스압·살짝 올라오며 나타난다 (약 0.42초)
  const MOB_IN_MS = 420;
  function mobAppear(e, p) {
    if (e >= MOB_IN_MS) return p;
    const k = easeOut(seg(e, 0, MOB_IN_MS));
    return {
      x: p.x - 34 * (1 - k),
      y: p.y + 7 * (1 - k),
      rot: p.rot - 9 * (1 - k),
      sc: p.sc * (0.86 + 0.14 * k),
      op: p.op * clamp01(k * 1.15)
    };
  }

  let done = {};
  function once(flag, fn) { if (done[flag]) return; done[flag] = 1; fn(); }

  function fightCues(e) {
    if (e > 760) once("dash", () => {
      const h = heroPoint(0, 6);
      dust(h.x - 16, h.y + 14);
    });
    if (e > 930) once("slash1", () => {
      const m = mobPoint(-20, -10);
      slash(m.x - 6, m.y);
    });
    if (e > 1000) once("hit1", () => {
      const m = mobPoint(-6, -4);
      flash(); shake(); sparks(m.x, m.y, 6);
      dmg(m.x, m.y - 6, "12");
    });
    if (e > 1330) once("slash2", () => {
      const m = mobPoint(-22, -4);
      slash(m.x - 8, m.y + 4);
    });
    if (e > 1400) once("hit2", () => {
      const m = mobPoint(-4, 0);
      flash(); shake(); sparks(m.x, m.y, 9);
      dmg(m.x, m.y - 4, "27");
    });
    if (e > 1770) once("win", () => {
      const h = heroPoint(0, -20);
      stars(h.x, h.y, 6);
      chip("🎉 " + t("bt.win"));
      note(st.msg || t("bt.in"), 2400);
    });
  }

  function fleeCues(e) {
    if (e > 140) once("startle", () => {
      const h = heroPoint(18, -26);
      excl(h.x, h.y);
      sweat(h.x + 4, h.y - 6);
    });
    if (e > 440) once("run", () => {
      const h = heroPoint(0, 8);
      dust(h.x + 10, h.y + 14);
    });
    if (e > 700) once("run2", () => {
      const h = heroPoint(0, 8);
      dust(h.x + 26, h.y + 14);
    });
    if (e > 1020) once("out", () => { note(st.msg || t("bt.out"), 2200); });
    if (e > 1200) once("back", () => {
      chip("😴 " + t("bt.rest"));
      const h = heroPoint(-46, 8);
      dust(h.x, h.y + 14);
    });
  }

  function boot() {
    if (!mount()) return;
    done = {};
    syncState();      // 근무 중이면 쉬는 중 대신 근무 전투로 시작한다
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  // 확인용: 연출을 원하는 시각으로 바로 그린다 (검사·스크린샷용)
  // 확인용: 연출을 원하는 시각으로 바로 그린다 (검사·스크린샷용) — "근무"는 근무 중 베기
  function seek(t, mode, heroFile) {
    if (!mount()) return false;
    if (heroFile) { st.heroFail[heroFile] = 0; }
    const isWork = (mode === "근무" || mode === "work");
    st.mode = isWork ? "work" : ((mode === "퇴근") ? "flee" : "fight");
    st.host.setAttribute("data-act", isWork ? "work" : "1");
    st.hero.classList.remove("bt-resting");
    st.hero.classList.remove("bt-working");
    st.hero.style.opacity = "1";
    st.mobEl.style.opacity = "1";
    st.mobEl.style.transform = "";
    st.mobEl.style.animation = "none";   // 피격 프레임을 직접 그리므로 CSS 대기 애니메이션을 끈다
    showMob();
    chip(battleChip());
    if (isWork) {
      applyHero(trackAt(WORK_HERO, t, restFrame));
      applyMob(trackAtMob(WORK_MOB, t));
    } else if (st.mode === "fight") {
      applyHero(trackAt(FIGHT_HERO, t, restFrame));
      applyMob(mobAppear(t, trackAtMob(FIGHT_MOB, t)));
    } else {
      applyHero(trackAt(FLEE_HERO, t, restFrame));
      applyMob(mobAppear(t, trackAtMob(FLEE_MOB, t)));
    }
    return true;
  }

  window.Battle = {
    play: play,
    seek: seek,
    refresh: syncState,
    bands: MOB_BANDS,
    mobs: MOBS,
    hero: HERO,
    heroM: HERO_M,
    heroF: HERO_F,
    heroNow: heroDef,
    syncHero: syncHero,
    mobFor: mobFor,
    state: st,
    idle: idleState,
    work: beginWork,
    working: workingNow,
    swing: swingOnce,
    hideMob: hideMob,
    mobInMs: MOB_IN_MS
  };
})();

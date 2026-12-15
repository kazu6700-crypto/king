/* ═══════════════════════════════════════════════════════════════════════
   출근온 v1.9.6 — 📷 얼굴 인식 (face-api.js 로컬 번들 · 외부 CDN 없음)
   · vendor/face-api/face-api.js + model 3종(tiny_face_detector ·
     face_landmark_68_tiny · face_recognition)을 저장소 안에서만 읽는다.
   · 원본 사진은 어디에도 저장하지 않는다. 얼굴 특징값(128개 숫자)만 남긴다.
   · 화면: 전면 카메라 + 가운데 타원형 얼굴 가이드(마스크·점선 → 초록)
   · 앱(index.html)은 window.FaceID 의 register / verify / alert 만 쓴다.
   ═══════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  var FACE_API_SRC = "vendor/face-api/face-api.js?v=196";
  var MODEL_URI = "vendor/face-api/model";
  var THRESHOLD = 0.50;            // 이 값 이하이면 같은 사람으로 본다 (낮을수록 엄격)
  var VERIFY_TIMEOUT_MS = 15000;   // 본인 확인: 이 시간 동안 못 맞추면 실패
  var REGISTER_TIMEOUT_MS = 30000; // 얼굴 등록: 카메라 앞에 얼굴이 없으면 실패

  var _loading = null;
  var _modal = null;
  var _alertReset = null;
  var _active = null;   // 지금 돌고 있는 세션 (앱에서 강제로 닫을 때)

  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  /* ── 엔진·모델 로딩 (처음 한 번만, 이후 캐시) ───────────────────── */
  function ensureLoaded(onStep) {
    if (window.__fidReady) return Promise.resolve();
    if (_loading) return _loading;
    _loading = (async function () {
      if (onStep) onStep("얼굴 인식 엔진을 준비하는 중…");
      if (!window.faceapi) {
        await new Promise(function (resolve, reject) {
          var s = document.createElement("script");
          s.src = FACE_API_SRC;
          s.async = true;
          s.onload = function () { resolve(); };
          s.onerror = function () { reject(new Error("face-api 스크립트를 불러오지 못했습니다")); };
          document.head.appendChild(s);
        });
      }
      var fa = window.faceapi;
      if (!fa) throw new Error("face-api 없음");
      try {
        if (fa.tf && fa.tf.setBackend) {
          await fa.tf.setBackend("webgl");
          await fa.tf.ready();
        }
      } catch (e) {
        try { await fa.tf.setBackend("cpu"); await fa.tf.ready(); } catch (e2) { /* cpu 기본값에 맡긴다 */ }
      }
      if (onStep) onStep("얼굴 모델을 불러오는 중… (처음 한 번만)");
      await Promise.all([
        fa.nets.tinyFaceDetector.loadFromUri(MODEL_URI),
        fa.nets.faceLandmark68TinyNet.loadFromUri(MODEL_URI),
        fa.nets.faceRecognitionNet.loadFromUri(MODEL_URI)
      ]);
      window.__fidReady = true;
    })().catch(function (e) { _loading = null; throw e; });
    return _loading;
  }

  function detOptions() {
    return new window.faceapi.TinyFaceDetectorOptions({ inputSize: 320, scoreThreshold: 0.40 });
  }

  // 얼굴 여러 명 검출 + 68점 + 128차원 특징값까지 한 번에
  function detect(input) {
    var fa = window.faceapi;
    return fa.detectAllFaces(input, detOptions())
      .withFaceLandmarks(true)                 // tiny 랜드마크 모델 (경량)
      .withFaceDescriptors();
  }

  function distance(a, b) {
    var s = 0;
    for (var i = 0; i < 128; i++) { var d = a[i] - b[i]; s += d * d; }
    return Math.sqrt(s);
  }

  // profile(jsonb)·localStorage 어디서 왔든 128개 숫자 배열로 맞춘다
  function normalizeDescriptor(v) {
    if (!v) return null;
    var arr = null;
    if (Array.isArray(v)) arr = v;
    else if (typeof v === "string") { try { arr = JSON.parse(v); } catch (e) { return null; } }
    else if (typeof v === "object" && typeof v.length === "number") arr = Array.prototype.slice.call(v);
    if (!arr || arr.length !== 128) return null;
    var out = [];
    for (var i = 0; i < 128; i++) {
      var n = Number(arr[i]);
      if (!isFinite(n)) return null;
      out.push(Math.round(n * 1e6) / 1e6);
    }
    return out;
  }

  function hasFace(u) { return !!normalizeDescriptor(u && u.faceDescriptor); }

  function similarity(dist) {
    return Math.max(0, Math.min(100, Math.round((1 - dist) * 100)));
  }

  /* ── 화면 ──────────────────────────────────────────────────────── */
  var CSS = [
    ".fid-bg{display:none;position:fixed;inset:0;background:rgba(4,8,20,.80);z-index:1350;align-items:center;justify-content:center;padding:14px;}",
    ".fid-bg.open{display:flex;}",
    ".fid-card{width:100%;max-width:360px;background:#0b1224;color:#e8eeff;border-radius:22px;padding:16px 16px 14px;border:1px solid rgba(120,160,255,.24);box-shadow:0 26px 70px rgba(0,0,0,.55);}",
    ".fid-head{display:flex;align-items:flex-start;gap:8px;}",
    ".fid-title{flex:1 1 auto;min-width:0;font-size:16px;font-weight:900;letter-spacing:-.01em;line-height:1.3;}",
    ".fid-x{flex:none;width:30px;height:30px;border-radius:50%;border:1px solid rgba(148,163,184,.4);background:rgba(148,163,184,.14);color:#dbeafe;font-size:14px;font-weight:900;font-family:inherit;cursor:pointer;}",
    ".fid-sub{font-size:11.5px;color:#9fb0cf;margin-top:5px;line-height:1.55;font-weight:700;word-break:keep-all;}",
    ".fid-stage{position:relative;margin:12px 0 10px;border-radius:18px;overflow:hidden;background:#050a16;aspect-ratio:3/4;border:1px solid rgba(148,163,184,.18);}",
    ".fid-video{position:absolute;inset:0;width:100% !important;height:100% !important;max-height:none !important;max-width:none !important;object-fit:cover;display:block;}",
    ".fid-video.mirror{transform:scaleX(-1);}",
    ".fid-sil{position:absolute;inset:0;width:100%;height:100%;z-index:2;pointer-events:none;transition:opacity .2s;opacity:.75;}",
    ".fid-oval{position:absolute;left:50%;top:50%;width:64%;height:64%;transform:translate(-50%,-50%);border-radius:50%;border:2.5px dashed rgba(255,255,255,.92);box-shadow:0 0 0 9999px rgba(2,6,23,.62),0 0 0 6px rgba(59,130,246,.16) inset;z-index:3;transition:border-color .18s ease,box-shadow .18s ease,border-style .18s ease;}",
    ".fid-stage.ok .fid-oval{border-style:solid;border-color:#22c55e;box-shadow:0 0 0 9999px rgba(2,6,23,.50),0 0 26px 4px rgba(34,197,94,.75),0 0 0 8px rgba(34,197,94,.20) inset;}",
    ".fid-stage.ok .fid-sil{opacity:.14;}",
    ".fid-stage.warn .fid-oval{border-color:#fbbf24;}",
    ".fid-hint{position:absolute;left:10px;right:10px;bottom:16px;z-index:4;text-align:center;font-size:12px;font-weight:900;color:#fff;text-shadow:0 1px 6px rgba(0,0,0,.85);line-height:1.4;word-break:keep-all;}",
    ".fid-hint .fid-chip{display:inline-block;padding:5px 11px;border-radius:999px;background:rgba(8,15,32,.72);border:1px solid rgba(255,255,255,.22);}",
    ".fid-stage.ok .fid-hint .fid-chip{background:rgba(6,78,59,.82);border-color:rgba(34,197,94,.75);color:#dcfce7;}",
    ".fid-bar{position:absolute;left:0;right:0;bottom:0;height:4px;background:rgba(255,255,255,.16);z-index:5;}",
    ".fid-bar i{display:block;height:100%;width:0%;background:linear-gradient(90deg,#3b82f6,#22c55e);transition:width .18s linear;}",
    ".fid-status{display:flex;align-items:center;gap:8px;font-size:12.5px;font-weight:800;color:#c7d6f2;min-height:20px;line-height:1.4;}",
    ".fid-status b{color:#7dd3fc;}",
    ".fid-status.ok{color:#22c55e;}",
    ".fid-shot{width:34px;height:34px;border-radius:50%;object-fit:cover;border:2px solid #22c55e;flex:none;display:none;}",
    ".fid-foot{display:flex;gap:8px;margin-top:12px;}",
    ".fid-btn{flex:1 1 auto;padding:12px 10px;border-radius:12px;border:0;font-family:inherit;font-size:13.5px;font-weight:900;cursor:pointer;background:rgba(148,163,184,.18);color:#dbeafe;}",
    ".fid-btn.ghost{background:rgba(148,163,184,.14);}",
    ".fid-btn:disabled{opacity:.55;}",
    ".fid-note{font-size:10.5px;color:#7d8dab;margin-top:10px;line-height:1.5;font-weight:700;text-align:center;word-break:keep-all;}",
    ".face-badge{display:inline-block;margin-left:6px;padding:2px 8px;border-radius:999px;font-size:10.5px;font-weight:900;vertical-align:middle;}",
    ".face-badge.off{background:#fee2e2;color:#b91c1c;border:1px solid #fecaca;}",
    ".face-badge.on{background:#dcfce7;color:#15803d;border:1px solid #bbf7d0;}",
    ".face-btn{width:100%;padding:12px 12px;border-radius:12px;border:1.5px solid #2563eb;background:#eff6ff;color:#1d4ed8;font-family:inherit;font-size:13.5px;font-weight:900;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:6px;}",
    ".face-btn:active{transform:scale(.995);}",
    ".face-btn:disabled{opacity:.6;}",
    ".face-hint{font-size:11px;color:var(--muted,#64748b);margin-top:6px;line-height:1.55;word-break:keep-all;}"
  ].join("\n");

  // 배지·버튼 스타일은 가입·마이페이지 화면에도 쓰이므로 스크립트가 실릴 때 바로 넣는다
  function ensureStyle() {
    if (document.getElementById("fidStyle")) return;
    var st = document.createElement("style");
    st.id = "fidStyle";
    st.textContent = CSS;
    document.head.appendChild(st);
  }
  ensureStyle();

  function buildModal() {
    if (_modal) return _modal;
    ensureStyle();

    var bg = document.createElement("div");
    bg.className = "fid-bg";
    bg.id = "fidModal";
    bg.innerHTML = [
      '<div class="fid-card" role="dialog" aria-modal="true" aria-labelledby="fidTitle">',
      '  <div class="fid-head">',
      '    <div class="fid-title" id="fidTitle">📷 본인 얼굴 등록</div>',
      '    <button type="button" class="fid-x" id="fidX" aria-label="닫기">✕</button>',
      '  </div>',
      '  <div class="fid-sub" id="fidSub"></div>',
      '  <div class="fid-stage" id="fidStage">',
      '    <video class="fid-video mirror" id="fidVideo" playsinline autoplay muted></video>',
      '    <svg class="fid-sil" viewBox="0 0 300 400" preserveAspectRatio="xMidYMid meet" aria-hidden="true">',
      '      <g fill="none" stroke="rgba(255,255,255,.62)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">',
      '        <ellipse cx="150" cy="170" rx="62" ry="78"/>',
      '        <path d="M133 246 q-3 22 -17 31"/>',
      '        <path d="M167 246 q3 22 17 31"/>',
      '        <path d="M62 356 q14 -50 71 -60"/>',
      '        <path d="M238 356 q-14 -50 -71 -60"/>',
      '      </g>',
      '    </svg>',
      '    <div class="fid-oval" id="fidOval"></div>',
      '    <div class="fid-hint" id="fidHint"><span class="fid-chip">타원 안에 얼굴을 맞춰 주십시오</span></div>',
      '    <div class="fid-bar"><i id="fidBar"></i></div>',
      '  </div>',
      '  <div class="fid-status" id="fidStatus"><img class="fid-shot" id="fidShot" alt=""><span id="fidStatusTx">카메라를 여는 중…</span></div>',
      '  <div class="fid-foot">',
      '    <button type="button" class="fid-btn" id="fidCancel">취소</button>',
      '  </div>',
      '  <div class="fid-note">얼굴 사진은 저장하지 않습니다 · 특징값(128개 숫자)만 기기에·계정에 남습니다</div>',
      '</div>'
    ].join("");
    document.body.appendChild(bg);

    _modal = {
      bg: bg,
      title: bg.querySelector("#fidTitle"),
      sub: bg.querySelector("#fidSub"),
      stage: bg.querySelector("#fidStage"),
      video: bg.querySelector("#fidVideo"),
      hint: bg.querySelector("#fidHint"),
      bar: bg.querySelector("#fidBar"),
      status: bg.querySelector("#fidStatus"),
      statusTx: bg.querySelector("#fidStatusTx"),
      shot: bg.querySelector("#fidShot"),
      cancel: bg.querySelector("#fidCancel"),
      x: bg.querySelector("#fidX")
    };
    return _modal;
  }

  function setHint(text, kind) {
    _modal.hint.innerHTML = '<span class="fid-chip">' + text + "</span>";
    _modal.stage.classList.toggle("warn", kind === "warn");
    if (kind !== "warn") _modal.stage.classList.remove("warn");
  }

  function setStatus(text, oklike) {
    _modal.statusTx.textContent = text;
    _modal.status.classList.toggle("ok", !!oklike);
  }

  function grabThumb(video) {
    try {
      var size = 240;
      var cv = document.createElement("canvas");
      cv.width = size; cv.height = size;
      var ctx = cv.getContext("2d");
      var s = Math.min(video.videoWidth || size, video.videoHeight || size);
      ctx.translate(size, 0); ctx.scale(-1, 1);   // 거울처럼 보이던 그대로
      ctx.drawImage(video, ((video.videoWidth || s) - s) / 2, ((video.videoHeight || s) - s) / 2, s, s, 0, 0, size, size);
      return cv.toDataURL("image/jpeg", 0.82);
    } catch (e) { return ""; }
  }

  /* ── 한 세션 (등록 또는 확인) ───────────────────────────────────── */
  function runSession(opts) {
    var kind = opts.kind;                 // "register" | "verify"
    var stored = opts.stored ? normalizeDescriptor(opts.stored) : null;
    var m = buildModal();

    m.title.textContent = opts.title || (kind === "register" ? "📷 본인 얼굴 등록" : "🙂 본인 확인");
    m.sub.textContent = opts.sub || "";
    m.stage.classList.remove("ok", "warn");
    m.hint.innerHTML = '<span class="fid-chip">타원 안에 얼굴을 맞춰 주십시오</span>';
    m.status.classList.remove("ok");
    m.statusTx.textContent = "카메라를 여는 중…";
    m.bar.style.width = "0%";
    m.shot.style.display = "none";
    m.shot.removeAttribute("src");
    m.cancel.disabled = false;
    m.cancel.textContent = kind === "register" ? "취소" : "본인 확인 취소";
    m.bg.classList.add("open");

    if (_active) { try { _active.finish({ ok: false, reason: "replaced" }); } catch (e) {} }

    return new Promise(function (resolve) {
      var finished = false;
      var stream = null;
      var timer = null;
      var stable = 0;
      var miss = 0;
      var bestPct = 0;
      var sawMismatch = false;

      function cleanup() {
        if (timer) { clearTimeout(timer); timer = null; }
        if (stream) { try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {} }
        stream = null;
        try { m.video.pause(); } catch (e) {}
        try { m.video.srcObject = null; } catch (e) {}
        m.bg.classList.remove("open");
        m.stage.classList.remove("ok", "warn");
        if (_active && _active.finish === finish) _active = null;
      }

      function finish(res) {
        if (finished) return;
        finished = true;
        cleanup();
        resolve(res);
      }

      _active = { finish: finish };

      m.cancel.onclick = function () { finish({ ok: false, reason: "cancel" }); };
      m.x.onclick = function () { finish({ ok: false, reason: "cancel" }); };
      m.bg.onclick = function (ev) { if (ev.target === m.bg) finish({ ok: false, reason: "cancel" }); };
      function onKey(ev) { if (ev.key === "Escape") finish({ ok: false, reason: "cancel" }); }
      document.addEventListener("keydown", onKey);
      var origResolve = resolve;
      resolve = function (v) { document.removeEventListener("keydown", onKey); origResolve(v); };

      (async function boot() {
        try {
          await ensureLoaded(function (msg) { if (!finished) setStatus(msg); });
        } catch (e) {
          finish({ ok: false, reason: "engine" });
          return;
        }
        if (finished) return;
        try {
          if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error("no getUserMedia");
          stream = await navigator.mediaDevices.getUserMedia({
            audio: false,
            video: { facingMode: "user", width: { ideal: 720 }, height: { ideal: 960 } }
          });
          if (finished) { try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {} return; }
          m.video.srcObject = stream;
          m.video.classList.add("mirror");
          try { await m.video.play(); } catch (e) {}
          setStatus(kind === "register" ? "얼굴을 찾는 중…" : "얼굴을 확인하는 중…");
        } catch (e) {
          finish({ ok: false, reason: "camera" });
          return;
        }
        timer = setTimeout(function () {
          // 본인 확인 중에 '다른 얼굴'로 보이는 프레임이 있었다면 시간 초과가 아니라 불일치로 알린다
          finish({ ok: false, reason: (kind === "verify" && sawMismatch) ? "mismatch" : "timeout" });
        }, kind === "register" ? REGISTER_TIMEOUT_MS : VERIFY_TIMEOUT_MS);
        loop();
      })();

      async function loop() {
        if (finished) return;
        var v = m.video;
        if (!v.videoWidth) { await sleep(120); return loop(); }
        try {
          var faces = await detect(v);
          if (finished) return;
          applyFaces(faces);
        } catch (e) {
          // 한 프레임 실패는 무시하고 계속 (카메라 초기화 중일 수 있다)
        }
        await sleep(200);
        return loop();
      }

      function applyFaces(faces) {
        var n = faces.length;
        var v = m.video;
        if (!n) {
          miss += 1;
          // 한두 프레임 놓치는 건 흔하다 — 연속으로 놓칠 때만 처음부터 다시 센다
          if (miss >= 2) stable = 0;
          m.stage.classList.remove("ok");
          setHint("타원 안에 얼굴을 맞춰 주십시오");
          setStatus("얼굴이 보이지 않습니다 · 밝은 곳에서 다시 맞춰 주십시오");
          m.bar.style.width = "8%";
          return;
        }
        miss = 0;
        if (n > 1) {
          stable = 0;
          m.stage.classList.remove("ok");
          setHint("한 사람만 비춰 주십시오", "warn");
          setStatus("얼굴이 " + n + "명 보입니다 · 한 사람만 비춰 주십시오");
          return;
        }
        var f = faces[0];
        var box = f.detection.box;
        if (!isAligned(box, v)) {
          stable = 0;
          m.stage.classList.remove("ok");
          setHint("얼굴을 타원 안에 맞춰 주십시오", "warn");
          setStatus("얼굴은 찾았습니다 · 조금 더 가운데로");
          return;
        }
        // 타원 안에 한 사람이 또렷하게 맞았다
        m.stage.classList.add("ok");
        var desc = normalizeDescriptor(f.descriptor);
        if (!desc) {
          setHint("다시 한 번 맞춰 주십시오", "warn");
          return;
        }
        if (kind === "verify") {
          var d = distance(desc, stored);
          var pct = similarity(d);
          bestPct = Math.max(bestPct, pct);
          m.bar.style.width = Math.max(8, pct) + "%";
          if (d <= THRESHOLD) {
            setHint("✅ 본인 확인 완료");
            setStatus("본인 확인 완료 · 일치율 " + pct + "%", true);
            m.bar.style.width = "100%";
            setTimeout(function () { finish({ ok: true, distance: d, similarity: pct }); }, 700);
            return;
          }
          // 아직 닮지 않았을 뿐인지, 확실히 다른 사람인지로 안내를 나된다
          sawMismatch = sawMismatch || d > 0.65;
          if (d > 0.65) {
            setHint("등록한 얼굴과 다릅니다", "warn");
            setStatus("일치율 " + pct + "% · 등록한 얼굴과 다릅니다");
          } else {
            setHint("얼굴을 맞춰 주십시오");
            setStatus("일치율 " + pct + "% · 확인 중…");
          }
          return;
        }
        // 등록: 같은 얼굴이 두 번 연속 잡혀야 확정 (흔들리는 프레임 거르기)
        stable += 1;
        if (stable < 2) {
          setHint("✅ 얼굴 확인 · 조금만 그대로 있어 주십시오");
          setStatus("얼굴을 확인했습니다 · 잠깐만 그대로…");
          m.bar.style.width = "60%";
          return;
        }
        var thumb = grabThumb(v);
        if (thumb) { m.shot.src = thumb; m.shot.style.display = "block"; }
        setHint("✅ 얼굴 등록 완료");
        setStatus("얼굴 등록 완료 · 이제 QR 출근 때 얼굴로 확인합니다", true);
        m.bar.style.width = "100%";
        setTimeout(function () {
          finish({ ok: true, descriptor: desc, at: new Date().toISOString(), thumb: thumb });
        }, 800);
      }

      // 타원(가운데 64%×64%) 안에 얼굴 상자가 들어왔는지
      function isAligned(box, v) {
        var W = v.videoWidth || 1, H = v.videoHeight || 1;
        var cx = box.x + box.width / 2, cy = box.y + box.height / 2;
        var rx = W * 0.32, ry = H * 0.32;
        var nx = (cx - W / 2) / rx, ny = (cy - H / 2) / ry;
        var inside = (nx * nx + ny * ny) <= 1;
        var bigEnough = box.width >= W * 0.16;
        var notHuge = box.width <= W * 0.92;
        return inside && bigEnough && notHuge;
      }
    });
  }

  /* ── 앱에 내주는 API ───────────────────────────────────────────── */
  window.FaceID = {
    THRESHOLD: THRESHOLD,
    ready: function () { return ensureLoaded(); },
    normalizeDescriptor: normalizeDescriptor,
    hasFace: hasFace,
    distance: distance,
    similarity: similarity,

    register: function (opts) {
      opts = opts || {};
      return runSession({
        kind: "register",
        title: opts.title || "📷 본인 얼굴 등록",
        sub: opts.sub || "전면 카메라에 얼굴을 맞추면 128개 특징값만 저장합니다. 사진은 저장하지 않습니다."
      });
    },

    verify: function (stored, opts) {
      opts = opts || {};
      var d = normalizeDescriptor(stored);
      if (!d) return Promise.resolve({ ok: false, reason: "noface" });
      return runSession({
        kind: "verify",
        stored: d,
        title: opts.title || "🙂 본인 확인",
        sub: opts.sub || "QR로 출퇴근하기 전에 등록한 얼굴과 같은지 확인합니다."
      });
    },

    // 간단한 안내 팝업 (앱의 다른 화면 위에 뜬다)
    alert: function (opts) {
      opts = opts || {};
      var m = buildModal();
      if (_active && typeof _active.finish === "function") { try { _active.finish({ ok: false, reason: "cancel" }); } catch (e) {} }
      m.title.textContent = opts.title || "안내";
      m.sub.textContent = opts.message || "";
      m.stage.style.display = "none";
      m.shot.style.display = "none";
      m.status.style.display = "none";
      m.cancel.textContent = opts.cancelText || "닫기";
      m.bg.querySelector(".fid-note").style.display = "none";
      m.cancel.onclick = function () { closeAlert(); };
      m.x.onclick = function () { closeAlert(); };
      m.bg.onclick = function (ev) { if (ev.target === m.bg) closeAlert(); };
      var okBtn = m.bg.querySelector("#fidOkBtn");
      if (!okBtn) {
        okBtn = document.createElement("button");
        okBtn.type = "button";
        okBtn.className = "fid-btn";
        okBtn.id = "fidOkBtn";
        m.bg.querySelector(".fid-foot").insertBefore(okBtn, m.cancel);
      }
      okBtn.style.display = "block";
      okBtn.textContent = opts.okText || "확인";
      okBtn.onclick = function () { closeAlert(); if (typeof opts.onOk === "function") opts.onOk(); };
      function closeAlert() {
        m.bg.classList.remove("open");
        m.stage.style.display = "";
        m.status.style.display = "";
        m.bg.querySelector(".fid-note").style.display = "";
        okBtn.style.display = "none";
        _alertReset = null;
      }
      _alertReset = closeAlert;
      m.bg.classList.add("open");
      return true;
    },

    // 화면을 닫고 카메라를 끈다 (로그아웃·화면 이동 때)
    stop: function () {
      if (_active && typeof _active.finish === "function") {
        try { _active.finish({ ok: false, reason: "cancel" }); } catch (e) {}
      }
      _active = null;
      if (typeof _alertReset === "function") { try { _alertReset(); } catch (e) {} }
      if (_modal) {
        try { _modal.video.pause(); } catch (e) {}
        try { _modal.video.srcObject = null; } catch (e) {}
        _modal.bg.classList.remove("open");
      }
    }
  };
})();

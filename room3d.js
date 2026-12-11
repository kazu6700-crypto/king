/* ══════════════════════════════════════════════════════════════════════════
   출근온 — 내 방 3D 디오라마 (v1.5.0)
   room.js 가 그리던 납작한 2D 방을 진짜 입체(Three.js) 방으로 대신 그린다.

   · three.js 는 vendor/three.min.js 에 들어 있어 CDN 없이 오프라인에서도 뜬다.
   · WebGL 이 없거나 로드에 실패하면 paint() 가 false 만 돌려주고,
     room.js 가 기존 2D 화면을 그대로 그린다(폴백).
   · 아이템 19개(배경 4 · 바닥 3 · 소품 8 · 착용 4)는 room.js 의 ITEMS 목록과
     1:1 로 맞춘 3D 오브젝트다 — id 가 같으면 같은 자리에서 바뀐다.
   · 아바타는 기존 캐릭터 그림을 잘라 빌보드 스프라이트로 세우고(항상 카메라를 봄),
     착용 아이템은 그 스프라이트 위에 얹는다.
   · 성능: 드로우콜 40 이하, 정지하면 렌더 루프를 멈춘다, dpr 상한 2.
     그림자는 실시간이 아니라 발밑 원형 그림자(인스턴스 1콜)만 쓴다.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  var THREE = window.THREE;
  var failed = false;          // 한 번 실패하면 다시 시도하지 않고 2D 로 남는다
  var supCache = null;

  /* ── 0. 크기 약속 ─────────────────────────────────────────────────────── */
  var R = 1.75;                // 바닥 반폭 (방 3.5 × 3.5)
  var WALL_H = 2.15;           // 벽 높이
  var TH = 0.16;               // 벽 두께
  var AV = { x: -0.02, z: 0.60, h: 1.22 };   // 아바타 자리·키(발에서 정수리까지)
  var AZ0 = 45 * Math.PI / 180;              // 기본 시점(등각)
  var AZ_LIM = 25 * Math.PI / 180;           // 좌우 드래그 ±25도
  var ELEV = 27 * Math.PI / 180;             // 내려다보는 각

  var C = {
    wood: 0xE8BE87, woodDark: 0xCFA26B, woodLight: 0xF1DAAE, cork: 0xD3B184,
    cream: 0xFFF8EA, white: 0xFFFCF6, paper: 0xFFFDF8,
    mint: 0xACDCCB, mintDeep: 0x83C6B2, mintPale: 0xDFF2EA,
    butter: 0xFFE3A8, butterDeep: 0xF5CB6C,
    terra: 0xE8A183, terraDeep: 0xD2845F,
    leaf: 0x86C98F, leafDeep: 0x62A874,
    pink: 0xF4ADA8, blue: 0xA9C6E4, navy: 0x5B6B8C,
    grey: 0xDCDDE6, brown: 0xB98D5F, dark: 0x5B4633
  };

  /* ── 1. 잡동사니 도우미 ──────────────────────────────────────────────── */
  function canvas2d(w, h, draw) {
    var c = document.createElement("canvas");
    c.width = w; c.height = h;
    var g = c.getContext("2d");
    draw(g, w, h);
    return c;
  }
  function rrPath(g, x, y, w, h, r) {
    g.beginPath();
    g.moveTo(x + r, y);
    g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r);
    g.arcTo(x, y, x + w, y, r);
    g.closePath();
  }
  // 둥근 모서리 상자 — extrude + bevel 로 모든 모서리를 둥글린다(폴리곤 적게)
  function rboxGeo(w, h, d, r) {
    r = Math.max(0.004, Math.min(r, w / 2.4, h / 2.4, d / 2.4));
    var iw = Math.max(0.01, w - 2 * r), ih = Math.max(0.01, h - 2 * r);
    var r2 = Math.min(r, iw / 2, ih / 2);
    var s = new THREE.Shape();
    var x = -iw / 2, y = -ih / 2;
    s.moveTo(x + r2, y);
    s.lineTo(x + iw - r2, y);
    s.quadraticCurveTo(x + iw, y, x + iw, y + r2);
    s.lineTo(x + iw, y + ih - r2);
    s.quadraticCurveTo(x + iw, y + ih, x + iw - r2, y + ih);
    s.lineTo(x + r2, y + ih);
    s.quadraticCurveTo(x, y + ih, x, y + ih - r2);
    s.lineTo(x, y + r2);
    s.quadraticCurveTo(x, y, x + r2, y);
    var g = new THREE.ExtrudeGeometry(s, {
      depth: Math.max(0.004, d - 2 * r), bevelEnabled: true, bevelSegments: 2,
      steps: 1, bevelSize: r, bevelThickness: r, curveSegments: 2
    });
    g.translate(0, 0, -(d - 2 * r) / 2);
    g.computeVertexNormals();
    return g;
  }

  /* 색을 정점에 굽는 합치기 빌더 — 오브젝트 하나 = 메시 하나 = 드로우콜 하나 */
  var _m4 = new THREE.Matrix4(), _q = new THREE.Quaternion(), _e = new THREE.Euler(),
      _v3 = new THREE.Vector3(), _s3 = new THREE.Vector3(), _col = new THREE.Color();

  function Builder() { this.p = []; this.n = []; this.c = []; }
  Builder.prototype.add = function (geo, color, x, y, z, rx, ry, rz, sx, sy, sz) {
    var g = geo.index ? geo.toNonIndexed() : geo;
    if (!g.attributes.normal) g.computeVertexNormals();
    _e.set(rx || 0, ry || 0, rz || 0);
    _q.setFromEuler(_e);
    _v3.set(x || 0, y || 0, z || 0);
    _s3.set(sx === undefined ? 1 : sx, sy === undefined ? 1 : sy, sz === undefined ? 1 : sz);
    _m4.compose(_v3, _q, _s3);
    g.applyMatrix4(_m4);
    var pa = g.attributes.position.array, na = g.attributes.normal.array;
    _col.set(color);
    var cr = _col.r, cg = _col.g, cb = _col.b;
    for (var i = 0; i < pa.length; i += 3) {
      this.p.push(pa[i], pa[i + 1], pa[i + 2]);
      this.n.push(na[i], na[i + 1], na[i + 2]);
      this.c.push(cr, cg, cb);
    }
    if (g !== geo) g.dispose();
    geo.dispose();
    return this;
  };
  Builder.prototype.box = function (w, h, d, color, x, y, z, rx, ry, rz) {
    return this.add(new THREE.BoxGeometry(w, h, d), color, x, y, z, rx, ry, rz);
  };
  Builder.prototype.rbox = function (w, h, d, r, color, x, y, z, rx, ry, rz) {
    return this.add(rboxGeo(w, h, d, r), color, x, y, z, rx, ry, rz);
  };
  Builder.prototype.cyl = function (rt, rb, h, color, x, y, z, rx, ry, rz, seg) {
    return this.add(new THREE.CylinderGeometry(rt, rb, h, seg || 16), color, x, y, z, rx, ry, rz);
  };
  Builder.prototype.ball = function (rad, color, x, y, z, sx, sy, sz, wseg) {
    var seg = Math.max(4, Math.round((wseg || 12) / 2));
    return this.add(new THREE.SphereGeometry(rad, wseg || 12, seg), color,
      x, y, z, 0, 0, 0, sx === undefined ? 1 : sx, sy === undefined ? 1 : sy, sz === undefined ? 1 : sz);
  };
  Builder.prototype.mesh = function (mat) {
    var g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute("normal", new THREE.Float32BufferAttribute(this.n, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(this.c, 3));
    g.computeBoundingSphere();
    return new THREE.Mesh(g, mat || SOLID);
  };

  var SOLID = null;    // 장면을 만들 때 채운다

  /* ── 2. 상태 ──────────────────────────────────────────────────────────── */
  var renderer = null, scene = null, camera = null, canvas = null, hostEl = null, ro = null;
  var ready = false, rafId = 0, needRender = true;
  var az = 0, vel = 0, dragging = false, camDist = 8.6;
  var camTarget = new THREE.Vector3(0, 1.02, 0);
  var wallMat = null, floorMat = null, rugMesh = null;
  var props = {};              // id → { mesh, p }
  var avatarSprite = null, wearGroup = null, cutCur = null, srcCur = "";
  var wearCur = [], wearSig = "";
  var shadowMesh = null, shadowSpots = [];
  var texCache = {}, wearTexCache = {};
  var frameCount = 0, frameT0 = 0, fpsVal = 0;

  /* ── 3. 벽지·바닥 텍스처 (canvas 로 그린다) ──────────────────────────── */
  function tex(c) {
    var t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 4;
    return t;
  }
  function wallTexKind(kind) {
    if (texCache["w:" + kind]) return texCache["w:" + kind];
    var c, out;
    if (kind === "wall_peach") {
      c = canvas2d(256, 256, function (g) {
        g.fillStyle = "#FFEBDC"; g.fillRect(0, 0, 256, 256);
        g.fillStyle = "#FFDFC9";
        for (var x = 0; x < 256; x += 64) g.fillRect(x, 0, 26, 256);
        g.fillStyle = "#F7D6BE";
        var row = 0;
        for (var yy = 18; yy < 256; yy += 46) {
          row++;
          for (var xx = (row % 2 ? 40 : 16); xx < 256; xx += 52) {
            g.beginPath(); g.arc(xx, yy, 4.2, 0, 6.284); g.fill();
          }
        }
      });
    } else if (kind === "wall_brick") {
      c = canvas2d(256, 256, function (g) {
        g.fillStyle = "#F6E7D8"; g.fillRect(0, 0, 256, 256);
        var bw = 64, bh = 26, gap = 4;
        for (var row = 0; row < 8; row++) {
          var off = (row % 2) * (bw / 2);
          for (var x = -bw; x < 256 + bw; x += bw) {
            g.fillStyle = row % 3 === 0 ? "#E7C3A9" : (row % 3 === 1 ? "#EFD3BD" : "#DFBAA0");
            rrPath(g, x + off + gap / 2, row * (bh + gap) + gap / 2, bw - gap, bh - gap, 5);
            g.fill();
          }
        }
      });
    } else if (kind === "wall_night") {
      c = canvas2d(512, 272, function (g) {
        var lg = g.createLinearGradient(0, 0, 0, 272);
        lg.addColorStop(0, "#1B2748"); lg.addColorStop(1, "#3B5480");
        g.fillStyle = lg; g.fillRect(0, 0, 512, 272);
        g.fillStyle = "#FFF3CF";
        var pts = [[40, 34], [80, 74], [120, 26], [168, 60], [214, 30], [300, 44], [352, 22],
                   [404, 68], [456, 36], [492, 96], [60, 120], [150, 132], [372, 130], [430, 150],
                   [96, 200], [300, 210], [470, 214], [212, 96]];
        for (var i = 0; i < pts.length; i++) {
          g.globalAlpha = i % 3 === 0 ? 0.95 : 0.6;
          g.beginPath(); g.arc(pts[i][0], pts[i][1], i % 3 === 0 ? 2.6 : 1.7, 0, 6.284); g.fill();
        }
        g.globalAlpha = 1;
        g.fillStyle = "#0E1930"; rrPath(g, 186, 40, 152, 128, 8); g.fill();
        g.save(); rrPath(g, 186, 40, 152, 128, 8); g.clip();
        g.fillStyle = "#FFEFC0"; g.beginPath(); g.arc(262, 88, 27, 0, 6.284); g.fill();
        g.fillStyle = "#EFD9A4"; g.beginPath(); g.arc(252, 82, 5.5, 0, 6.284); g.fill();
        g.beginPath(); g.arc(271, 97, 4, 0, 6.284); g.fill();
        g.restore();
        g.strokeStyle = "#C79A63"; g.lineWidth = 12;
        rrPath(g, 186, 40, 152, 128, 8); g.stroke();
        g.lineWidth = 7; g.beginPath();
        g.moveTo(262, 42); g.lineTo(262, 166); g.moveTo(188, 104); g.lineTo(336, 104); g.stroke();
        g.fillStyle = "#D9AC76"; rrPath(g, 172, 166, 180, 12, 5); g.fill();
      });
      var t0 = tex(c);
      t0.wrapS = t0.wrapT = THREE.ClampToEdgeWrapping;
      out = { map: t0, rx: 1, ry: 1 };
      texCache["w:" + kind] = out;
      return out;
    } else {  // wall_basic
      c = canvas2d(256, 256, function (g) {
        g.fillStyle = "#FFFDF4"; g.fillRect(0, 0, 256, 256);
        g.fillStyle = "#F3E5C7";
        var row = 0;
        for (var yy = 20; yy < 256; yy += 46) {
          row++;
          for (var xx = (row % 2 ? 44 : 22); xx < 256; xx += 46) {
            g.beginPath(); g.arc(xx, yy, 5.5, 0, 6.284); g.fill();
          }
        }
      });
    }
    out = { map: tex(c), rx: 3.2, ry: 1.7 };
    texCache["w:" + kind] = out;
    return out;
  }

  function floorTexKind(kind) {
    var key = "f:" + (kind === "floor_tile" ? "tile" : "wood");
    if (texCache[key]) return texCache[key];
    var c;
    if (kind === "floor_tile") {
      c = canvas2d(256, 256, function (g) {
        g.fillStyle = "#FDF5E3"; g.fillRect(0, 0, 256, 256);
        var n = 4, w = 256 / n;
        for (var ry2 = 0; ry2 < n; ry2++) {
          for (var rx = 0; rx < n; rx++) {
            if ((rx + ry2) % 2) continue;
            g.fillStyle = "#F2E2BE"; g.fillRect(rx * w, ry2 * w, w, w);
          }
        }
        g.strokeStyle = "#E3D0A8"; g.lineWidth = 2;
        for (var i = 0; i <= n; i++) {
          g.beginPath(); g.moveTo(i * w, 0); g.lineTo(i * w, 256); g.stroke();
          g.beginPath(); g.moveTo(0, i * w); g.lineTo(256, i * w); g.stroke();
        }
      });
    } else {
      c = canvas2d(256, 256, function (g) {
        g.fillStyle = "#F9DFA0"; g.fillRect(0, 0, 256, 256);
        var ph = 256 / 5;
        for (var i = 0; i < 5; i++) {
          g.fillStyle = i % 2 ? "#F5D996" : "#EFD08A";
          g.fillRect(0, i * ph, 256, ph - 2);
          g.strokeStyle = "rgba(196,158,96,0.20)"; g.lineWidth = 1.6;
          for (var k = 0; k < 3; k++) {
            var yy = i * ph + 12 + k * 15;
            g.beginPath();
            g.moveTo(((i * 57) % 180) - 20, yy);
            g.bezierCurveTo(90, yy + 4, 150, yy - 4, 270, yy + 1);
            g.stroke();
          }
          g.strokeStyle = "rgba(186,146,84,0.38)"; g.lineWidth = 2;
          g.beginPath(); g.moveTo(0, i * ph + ph - 1); g.lineTo(256, i * ph + ph - 1); g.stroke();
          var jx = ((i * 97) % 200) + 30;
          g.beginPath(); g.moveTo(jx, i * ph); g.lineTo(jx, i * ph + ph - 2); g.stroke();
        }
      });
    }
    var out = { map: tex(c), rx: 2, ry: 2 };
    texCache[key] = out;
    return out;
  }

  function shadowTex() {
    if (texCache.sh) return texCache.sh;
    var c = canvas2d(128, 128, function (g) {
      var rg = g.createRadialGradient(64, 64, 2, 64, 64, 62);
      rg.addColorStop(0, "rgba(72,50,28,0.40)");
      rg.addColorStop(0.55, "rgba(72,50,28,0.18)");
      rg.addColorStop(1, "rgba(72,50,28,0)");
      g.fillStyle = rg; g.fillRect(0, 0, 128, 128);
    });
    var t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    texCache.sh = t;
    return t;
  }

  /* ── 4. 아이템 19개의 3D 오브젝트 ────────────────────────────────────── */
  function pot(b, x, y, z, sc) {      /* 작은 화분 + 잎 (책장 위 등) */
    sc = sc || 1;
    b.cyl(0.085 * sc, 0.065 * sc, 0.11 * sc, C.terra, x, y + 0.055 * sc, z, 0, 0, 0, 14);
    b.cyl(0.09 * sc, 0.09 * sc, 0.018 * sc, C.terraDeep, x, y + 0.112 * sc, z, 0, 0, 0, 14);
    b.cyl(0.005 * sc, 0.005 * sc, 0.06 * sc, C.leafDeep, x, y + 0.14 * sc, z, 0, 0, 0, 6);
    b.ball(0.055 * sc, C.leaf, x - 0.035 * sc, y + 0.17 * sc, z, 1.5, 0.7, 1.1, 10);
    b.ball(0.055 * sc, C.leaf, x + 0.035 * sc, y + 0.185 * sc, z, 1.5, 0.7, 1.1, 10);
    b.ball(0.05 * sc, C.leaf, x, y + 0.2 * sc, z + 0.02 * sc, 1.1, 0.8, 1.4, 10);
  }
  function buildShelf() {             /* 책장 */
    var b = new Builder();
    var W = 1.28, H = 0.66, D = 0.34;
    b.rbox(W, 0.075, D, 0.035, C.wood, 0, H - 0.04, 0);              // 상판
    b.rbox(W, 0.075, D, 0.035, C.wood, 0, 0.04, 0);                  // 하판
    b.box(0.075, H, D, C.wood, -(W / 2 - 0.04), H / 2, 0);           // 옆판
    b.box(0.075, H, D, C.wood, (W / 2 - 0.04), H / 2, 0);
    b.box(W - 0.14, H - 0.14, 0.03, C.cream, 0, H / 2, -D / 2 + 0.055); // 뒤판
    b.box(W - 0.18, 0.05, D - 0.06, C.woodLight, 0, H / 2, 0);        // 선반 한 장
    var books = [C.pink, C.blue, C.butterDeep, C.leaf, C.mintDeep, C.cork];
    var bx = -W / 2 + 0.13;
    for (var i = 0; i < 6; i++) {
      var bw = 0.055 + (i % 3) * 0.012, bh = 0.14 + (i % 2) * 0.035;
      b.box(bw, bh, 0.2, books[i], bx + bw / 2, H / 2 + 0.04 + bh / 2, 0);
      bx += bw + 0.012;
    }
    b.rbox(0.3, 0.19, 0.24, 0.03, C.mint, -W / 2 + 0.24, 0.17, 0);    // 아래 칸 상자
    b.rbox(0.26, 0.16, 0.24, 0.03, C.butter, 0.0, 0.155, 0);
    b.rbox(0.2, 0.15, 0.2, 0.03, C.butterDeep, W / 2 - 0.24, H + 0.075, 0);
    pot(b, W / 2 - 0.52, H, 0, 0.72);
    return b;
  }
  function buildPlant() {             /* 화분 (큰 것) */
    var b = new Builder();
    b.cyl(0.2, 0.155, 0.3, C.terra, 0, 0.15, 0, 0, 0, 0, 16);
    b.cyl(0.215, 0.215, 0.035, C.terraDeep, 0, 0.305, 0, 0, 0, 0, 16);
    b.cyl(0.19, 0.19, 0.03, C.brown, 0, 0.315, 0, 0, 0, 0, 16);
    b.cyl(0.022, 0.026, 0.34, C.leafDeep, 0, 0.47, 0, 0, 0, 0, 6);
    var lv = [[-0.17, 0.62, 0.55, 0.9], [0.17, 0.64, -0.5, 0.95], [0, 0.74, 0.05, 1.05],
              [-0.09, 0.80, 0.3, 0.8], [0.12, 0.86, -0.25, 0.7]];
    for (var i = 0; i < lv.length; i++) {
      var d = lv[i];
      b.add(new THREE.SphereGeometry(0.1, 10, 8), i % 2 ? C.leaf : C.leafDeep,
        d[0], d[1], 0, 0, 0, d[2], 1.5 * d[3], 0.85 * d[3], 0.32 * d[3]);
    }
    return b;
  }
  function buildDesk() {              /* 책상 */
    var b = new Builder();
    var W = 0.5, D = 1.06, H = 0.5;
    b.rbox(W, 0.06, D, 0.025, C.wood, 0, H, 0);
    [[-1, -1], [-1, 1], [1, -1], [1, 1]].forEach(function (s) {
      b.box(0.055, H, 0.055, C.woodDark, s[0] * (W / 2 - 0.06), H / 2, s[1] * (D / 2 - 0.07));
    });
    b.rbox(W - 0.08, 0.18, 0.42, 0.03, C.woodLight, 0, H - 0.13, -D / 2 + 0.24);  // 서랍
    b.box(0.03, 0.03, 0.12, C.woodDark, W / 2 - 0.06, H - 0.13, -D / 2 + 0.24);   // 손잡이
    b.rbox(0.19, 0.035, 0.26, 0.012, C.mintDeep, 0.02, H + 0.05, 0.16, 0, 0.28, 0);
    b.rbox(0.17, 0.03, 0.24, 0.01, C.paper, 0.03, H + 0.092, 0.15, 0, 0.36, 0);
    b.cyl(0.012, 0.012, 0.16, C.butterDeep, -0.07, H + 0.035, 0.33, 0, 0.5, 1.35, 6);
    return b;
  }
  function buildFrame() {             /* 액자 */
    var b = new Builder();
    b.rbox(0.46, 0.46, 0.055, 0.03, C.cork, 0, 0, 0);
    b.rbox(0.36, 0.36, 0.02, 0.015, C.paper, 0, 0, 0.032);
    b.ball(0.055, C.mint, -0.05, 0.02, 0.048, 1.5, 0.9, 0.35, 10);
    b.ball(0.05, C.mintDeep, 0.055, -0.01, 0.048, 1.4, 0.9, 0.35, 10);
    b.cyl(0.006, 0.006, 0.1, C.leafDeep, 0.0, -0.09, 0.048, 0, 0, 0, 5);
    b.ball(0.028, C.pink, 0.09, 0.12, 0.048, 1, 1, 0.35, 8);
    return b;
  }
  function buildClock() {             /* 벽시계 */
    var b = new Builder();
    b.cyl(0.19, 0.19, 0.05, C.paper, 0, 0, 0, Math.PI / 2, 0, 0, 22);
    b.add(new THREE.TorusGeometry(0.185, 0.024, 6, 26), C.butter, 0, 0, 0.026);
    b.add(new THREE.TorusGeometry(0.135, 0.008, 4, 22), C.cork, 0, 0, 0.03);
    b.box(0.018, 0.11, 0.012, C.dark, 0, 0.045, 0.036);
    b.box(0.075, 0.016, 0.012, C.dark, 0.033, 0, 0.036, 0, 0, 0.35);
    b.cyl(0.016, 0.016, 0.02, C.butterDeep, 0, 0, 0.042, Math.PI / 2, 0, 0, 10);
    return b;
  }
  function buildLamp() {              /* 스탠드 조명 */
    var b = new Builder();
    b.cyl(0.14, 0.16, 0.035, C.woodDark, 0, 0.018, 0, 0, 0, 0, 16);
    b.cyl(0.022, 0.022, 1.0, C.wood, 0, 0.53, 0, 0, 0, 0, 8);
    b.add(new THREE.CylinderGeometry(0.11, 0.21, 0.24, 18, 1, true), C.butter, 0, 1.14, 0);
    b.ball(0.075, 0xFFF6CF, 0, 1.03, 0, 1, 1, 1, 10);
    b.add(new THREE.TorusGeometry(0.205, 0.012, 4, 20), C.butterDeep, 0, 1.02, 0, Math.PI / 2, 0, 0);
    return b;
  }
  function buildCoffee() {            /* 아침 커피 */
    var b = new Builder();
    b.cyl(0.13, 0.14, 0.018, C.mintPale, 0, 0.009, 0, 0, 0, 0, 20);
    b.cyl(0.085, 0.085, 0.012, C.paper, 0, 0.022, 0, 0, 0, 0, 18);
    b.cyl(0.075, 0.06, 0.1, C.white, 0, 0.078, 0, 0, 0, 0, 18);
    b.cyl(0.066, 0.066, 0.008, 0xC98A5B, 0, 0.128, 0, 0, 0, 0, 16);
    b.add(new THREE.TorusGeometry(0.036, 0.011, 4, 12), C.white, 0.085, 0.082, 0, 0, Math.PI / 2, 0);
    b.ball(0.02, 0xF6E7D2, -0.03, 0.157, 0, 1, 1.6, 1, 8);
    return b;
  }
  function buildBear() {              /* 곰인형 */
    var b = new Builder();
    var fur = 0xDFAC82, furL = 0xF0D3B7;
    b.ball(0.155, fur, 0, 0.155, 0, 1.15, 1.05, 1, 14);        // 몸
    b.ball(0.085, furL, 0, 0.15, 0.11, 1, 1, 0.5, 12);         // 배
    b.ball(0.125, fur, 0, 0.345, 0, 1, 0.95, 1, 14);           // 머리
    b.ball(0.048, fur, -0.1, 0.44, 0, 1, 1, 1, 10);            // 귀
    b.ball(0.048, fur, 0.1, 0.44, 0, 1, 1, 1, 10);
    b.ball(0.028, furL, -0.1, 0.44, 0.03, 1, 1, 0.5, 8);
    b.ball(0.028, furL, 0.1, 0.44, 0.03, 1, 1, 0.5, 8);
    b.ball(0.058, furL, 0, 0.31, 0.09, 1, 0.8, 0.6, 10);       // 주둥이
    b.ball(0.017, C.dark, 0, 0.325, 0.14, 1, 1, 1, 8);
    b.ball(0.016, C.dark, -0.05, 0.375, 0.11, 1, 1, 1, 8);
    b.ball(0.016, C.dark, 0.05, 0.375, 0.11, 1, 1, 1, 8);
    b.ball(0.05, fur, -0.15, 0.16, 0.03, 1, 0.85, 0.8, 10);    // 팔
    b.ball(0.05, fur, 0.15, 0.16, 0.03, 1, 0.85, 0.8, 10);
    b.ball(0.07, fur, -0.08, 0.045, 0.09, 1.1, 0.7, 1.1, 10);  // 발
    b.ball(0.07, fur, 0.08, 0.045, 0.09, 1.1, 0.7, 1.1, 10);
    return b;
  }

  /* 방 안 자리 — 벽/바닥 앙커 좌표 (아이템 id 그대로) */
  var PLACE = {
    prop_shelf: { x: -0.60, z: -1.55, rot: 0, r: 0.62 },
    prop_plant: { x: 1.44, z: -1.32, rot: 0, r: 0.28 },
    prop_lamp: { x: 1.46, z: -0.40, rot: 0, r: 0.2 },
    prop_desk: { x: -1.46, z: 0.44, rot: 0, r: 0.5 },
    prop_bear: { x: -0.84, z: -0.10, rot: 0.5, r: 0.22 },
    prop_coffee: { x: 0.88, z: 1.04, rot: 0, r: 0.17 },
    prop_frame: { x: -R + 0.045, y: 1.34, z: 0.98, wall: "L", r: 0 },
    prop_clock: { x: 1.18, y: 1.50, z: -R + 0.045, wall: "B", r: 0 }
  };
  var BUILD = {
    prop_shelf: buildShelf, prop_plant: buildPlant, prop_desk: buildDesk,
    prop_frame: buildFrame, prop_clock: buildClock, prop_lamp: buildLamp,
    prop_coffee: buildCoffee, prop_bear: buildBear
  };

  /* ── 5. 장면 짓기 ────────────────────────────────────────────────────── */
  function ensure() {
    if (ready) return true;
    if (!THREE) return false;
    if (!renderer) {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.setClearAlpha(0);
      canvas = renderer.domElement;
      canvas.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block;" +
        "touch-action:pan-y;border-radius:inherit;";
      canvas.addEventListener("webglcontextlost", function (e) {
        e.preventDefault(); failed = true; ready = false;
        try { if (window.Room && window.Room.render) window.Room.render(); } catch (err) {}
      }, false);
      bindDrag();
    }
    if (!SOLID) SOLID = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92, metalness: 0.0 });

    scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xFFFFFF, 0xF4E2CA, 2.1));
    var key = new THREE.DirectionalLight(0xFFFFFF, 0.72);
    key.position.set(3.2, 6.4, 4.2);
    scene.add(key);
    var fill = new THREE.DirectionalLight(0xFFF3E2, 0.40);
    fill.position.set(-4.0, 2.6, -2.4);
    scene.add(fill);

    camera = new THREE.PerspectiveCamera(26, 1, 0.1, 60);

    /* 바닥 받침(나무 테두리) + 벽 두 면 */
    var base = new Builder();
    base.rbox(R * 2 + 0.16, 0.16, R * 2 + 0.16, 0.06, C.woodLight, 0, -0.08, 0);
    base.rbox(R * 2 + 0.16, WALL_H + 0.02, TH, 0.05, C.wood, 0, WALL_H / 2 - 0.02, -(R + TH / 2));
    base.rbox(TH, WALL_H + 0.02, R * 2 + 0.16, 0.05, C.wood, -(R + TH / 2), WALL_H / 2 - 0.02, 0);
    var plinth = base.mesh();
    plinth.updateMatrix();
    plinth.matrixAutoUpdate = false;
    scene.add(plinth);

    floorMat = new THREE.MeshStandardMaterial({ roughness: 0.95, metalness: 0, map: floorTexKind("floor_wood").map });
    var floorMesh = new THREE.Mesh(new THREE.PlaneGeometry(R * 2, R * 2), floorMat);
    floorMesh.rotation.x = -Math.PI / 2;
    floorMesh.position.y = 0.008;
    floorMesh.updateMatrix();
    floorMesh.matrixAutoUpdate = false;
    scene.add(floorMesh);

    wallMat = new THREE.MeshStandardMaterial({ roughness: 0.96, metalness: 0, map: wallTexKind("wall_basic").map });
    var fw = R * 2 - 0.13, fh = WALL_H - 0.13;
    var back = new THREE.Mesh(new THREE.PlaneGeometry(fw, fh), wallMat);
    back.position.set(0, fh / 2 + 0.02, -R + 0.003);
    back.updateMatrix(); back.matrixAutoUpdate = false;
    scene.add(back);
    var left = new THREE.Mesh(new THREE.PlaneGeometry(fw, fh), wallMat);
    left.rotation.y = Math.PI / 2;
    left.position.set(-R + 0.003, fh / 2 + 0.02, 0);
    left.updateMatrix(); left.matrixAutoUpdate = false;
    scene.add(left);

    /* 벽 밑동의 은은한 그늘 — 평면이어도 공간이 서는 느낌이 난다 */
    if (!texCache.ao) {
      var aoc = canvas2d(8, 64, function (g) {
        var lg = g.createLinearGradient(0, 0, 0, 64);
        lg.addColorStop(0, "rgba(150,116,74,0)");
        lg.addColorStop(0.75, "rgba(150,116,74,0.26)");
        lg.addColorStop(1, "rgba(150,116,74,0.52)");
        g.fillStyle = lg; g.fillRect(0, 0, 8, 64);
      });
      var aot = new THREE.CanvasTexture(aoc);
      aot.colorSpace = THREE.SRGBColorSpace;
      texCache.ao = aot;
    }
    var aoMat = new THREE.MeshBasicMaterial({ map: texCache.ao, transparent: true, depthWrite: false, opacity: 0.9 });
    var aoB = new THREE.Mesh(new THREE.PlaneGeometry(R * 2 - 0.13, 0.3), aoMat);
    aoB.position.set(0, 0.15, -R + 0.007);
    aoB.updateMatrix(); aoB.matrixAutoUpdate = false;
    scene.add(aoB);
    var aoL = new THREE.Mesh(new THREE.PlaneGeometry(R * 2 - 0.13, 0.3), aoMat);
    aoL.rotation.y = Math.PI / 2;
    aoL.position.set(-R + 0.007, 0.15, 0);
    aoL.updateMatrix(); aoL.matrixAutoUpdate = false;
    scene.add(aoL);

    /* 러그 */
    var rb = new Builder();
    rb.add(new THREE.CylinderGeometry(0.84, 0.84, 0.014, 36), C.mintPale, 0, 0.012, 0);
    rb.add(new THREE.TorusGeometry(0.82, 0.026, 5, 40), C.mint, 0, 0.018, 0, Math.PI / 2, 0, 0);
    rugMesh = rb.mesh();
    rugMesh.position.set(0.02, 0, 0.42);
    rugMesh.visible = false;
    rugMesh.updateMatrix();
    rugMesh.matrixAutoUpdate = false;
    scene.add(rugMesh);

    /* 소품 8 — id 그대로, 같은 자리에서 교체 */
    Object.keys(BUILD).forEach(function (id) {
      var mesh = BUILD[id]().mesh();
      var p = PLACE[id];
      if (p.wall === "L") {
        mesh.position.set(p.x, p.y, p.z);
        mesh.rotation.y = Math.PI / 2;
      } else if (p.wall === "B") {
        mesh.position.set(p.x, p.y, p.z);
      } else {
        mesh.position.set(p.x, 0, p.z);
        mesh.rotation.y = p.rot || 0;
      }
      mesh.updateMatrix();
      mesh.matrixAutoUpdate = false;
      scene.add(mesh);
      props[id] = { mesh: mesh, p: p };
      shadowSpots.push({ id: id, x: p.x, z: p.z, r: p.r || 0.3, wall: p.wall || null });
    });

    /* 발밑 그림자 — 인스턴스 1콜 */
    var sGeo = new THREE.PlaneGeometry(1, 1);
    sGeo.rotateX(-Math.PI / 2);
    var sMat = new THREE.MeshBasicMaterial({
      map: shadowTex(), transparent: true, depthWrite: false, opacity: 0.95
    });
    shadowMesh = new THREE.InstancedMesh(sGeo, sMat, shadowSpots.length + 1);
    shadowMesh.instanceMatrix.setUsage(THREE.StaticDrawUsage);
    shadowMesh.frustumCulled = false;
    scene.add(shadowMesh);

    wearGroup = new THREE.Group();
    scene.add(wearGroup);

    ready = true;
    layoutShadows();
    return true;
  }

  function layoutShadows() {
    if (!shadowMesh) return;
    var m = new THREE.Matrix4(), q = new THREE.Quaternion(), pos = new THREE.Vector3(), sc = new THREE.Vector3();
    var i = 0;
    shadowSpots.forEach(function (s) {
      if (s.wall) return;
      var vis = props[s.id] && props[s.id].mesh.visible;
      sc.set(vis ? s.r * 2.1 : 0.0001, 1, vis ? s.r * 2.1 : 0.0001);
      pos.set(s.x, 0.015, s.z);
      m.compose(pos, q, sc);
      shadowMesh.setMatrixAt(i++, m);
    });
    sc.set(0.86, 1, 0.56);
    pos.set(AV.x, 0.016, AV.z + 0.05);
    m.compose(pos, q, sc);
    shadowMesh.setMatrixAt(i++, m);
    shadowMesh.count = i;
    shadowMesh.instanceMatrix.needsUpdate = true;
  }

  function applyState(st) {
    var w = wallTexKind(st.wall || "wall_basic");
    wallMat.map = w.map;
    wallMat.map.repeat.set(w.rx, w.ry);

    var f = floorTexKind(st.floor || "floor_wood");
    floorMat.map = f.map;
    floorMat.map.repeat.set(f.rx, f.ry);
    rugMesh.visible = (st.floor === "floor_rug");

    var list = st.props || [];
    Object.keys(props).forEach(function (id) {
      props[id].mesh.visible = list.indexOf(id) >= 0;
    });
    layoutShadows();
    requestRender();
  }

  /* ── 6. 아바타 (빌보드 스프라이트) + 착용 ────────────────────────────── */
  function spriteTexFromURL(url, cb) {
    if (wearTexCache[url]) { cb(wearTexCache[url].t, wearTexCache[url].w, wearTexCache[url].h); return; }
    var img = new Image();
    img.onload = function () {
      var t = new THREE.Texture(img);
      t.colorSpace = THREE.SRGBColorSpace;
      t.generateMipmaps = false;
      t.minFilter = THREE.LinearFilter;
      t.magFilter = THREE.LinearFilter;
      t.needsUpdate = true;
      var out = { t: t, w: img.naturalWidth || 300, h: img.naturalHeight || 300 };
      wearTexCache[url] = out;
      cb(out.t, out.w, out.h);
    };
    img.onerror = function () { cb(null); };
    img.src = url;
  }

  /* 캐릭터 그림은 흰 바탕이다. 테두리에서 이어진 흰색만 지우므로(flood fill)
     흰 교복·날개 같은 '그림 안의 흰색'은 남는다. 2D 쪽 컷아웃보다 보존적이다. */
  var cutCache = {}, cutSeq = 0;
  function cutAvatar(src, cb) {
    if (cutCache[src]) { cb(cutCache[src]); return; }
    var img = new Image();
    img.onload = function () {
      try {
        var W = img.naturalWidth || 256, H = img.naturalHeight || 256;
        var cv = document.createElement("canvas");
        cv.width = W; cv.height = H;
        var ctx = cv.getContext("2d");
        ctx.drawImage(img, 0, 0, W, H);
        var id = ctx.getImageData(0, 0, W, H), a = id.data;
        // 바탕색은 그림 모서리에서 재고, 그보다 조금 낮은 값만 '배경 흰색'으로 본다.
        // (흰 날개·흰 옷은 안쪽 음영이 살아 있어 테두리를 건너지 못한다)
        var cIdx = [0, (W - 1), (H - 1) * W, (H - 1) * W + (W - 1)];
        var bgMin = 255;
        for (var ci = 0; ci < cIdx.length; ci++) {
          var ii = cIdx[ci] * 4;
          bgMin = Math.min(bgMin, a[ii], a[ii + 1], a[ii + 2]);
        }
        var thW = Math.max(236, Math.min(250, bgMin - 5)), satW = 10;
        var white = function (p) {
          var i = p * 4;
          var mn = Math.min(a[i], a[i + 1], a[i + 2]), mx = Math.max(a[i], a[i + 1], a[i + 2]);
          return mn >= thW && (mx - mn) <= satW;
        };
        var seen = new Uint8Array(W * H), stack = [];
        for (var x = 0; x < W; x++) { stack.push(x, (H - 1) * W + x); }
        for (var y = 0; y < H; y++) { stack.push(y * W, y * W + W - 1); }
        while (stack.length) {
          var p = stack.pop();
          if (seen[p]) continue;
          seen[p] = 1;
          if (!white(p)) continue;
          a[p * 4 + 3] = 0;
          var px = p % W, py = (p / W) | 0;
          if (px > 0) stack.push(p - 1);
          if (px < W - 1) stack.push(p + 1);
          if (py > 0) stack.push(p - W);
          if (py < H - 1) stack.push(p + W);
        }
        // 가장자리 반투명 — JPEG 번진 테두리
        for (var yy = 0; yy < H; yy++) {
          for (var xx = 0; xx < W; xx++) {
            var q = yy * W + xx;
            if (a[q * 4 + 3] === 0) continue;
            var nb = (xx > 0 && a[(q - 1) * 4 + 3] === 0) || (xx < W - 1 && a[(q + 1) * 4 + 3] === 0) ||
                     (yy > 0 && a[(q - W) * 4 + 3] === 0) || (yy < H - 1 && a[(q + W) * 4 + 3] === 0);
            if (nb) {
              var i2 = q * 4;
              var mn2 = Math.min(a[i2], a[i2 + 1], a[i2 + 2]), mx2 = Math.max(a[i2], a[i2 + 1], a[i2 + 2]);
              if (mn2 >= thW - 10 && (mx2 - mn2) <= 14) a[i2 + 3] = 0;   // 테두리에 남은 흰 번짐 제거
            }
          }
        }
        ctx.putImageData(id, 0, 0);
        var x0 = W, y0 = H, x1 = -1, y1 = -1;
        for (var y2 = 0; y2 < H; y2++) {
          for (var x2 = 0; x2 < W; x2++) {
            if (a[(y2 * W + x2) * 4 + 3] > 16) {
              if (x2 < x0) x0 = x2;
              if (x2 > x1) x1 = x2;
              if (y2 < y0) y0 = y2;
              if (y2 > y1) y1 = y2;
            }
          }
        }
        if (x1 < 0) { cb(null); return; }
        // 머리 폭·중심 — 위쪽 12% 줄의 가운데 덩어리 (모자·왕관을 머리에 맞춘다)
        var rowAt = function (frac) {
          var ry = Math.round(y0 + (y1 - y0) * frac);
          if (ry < 0 || ry >= H) return null;
          var cxp = Math.round((x0 + x1) / 2), a1 = cxp, b1 = cxp;
          var on = function (xx2) { return a[(ry * W + xx2) * 4 + 3] > 16; };
          if (!on(cxp)) return null;
          while (a1 > 0 && on(a1 - 1)) a1--;
          while (b1 < W - 1 && on(b1 + 1)) b1++;
          return { cx: (a1 + b1) / 2, w: b1 - a1 + 1 };
        };
        var head = null;
        [0.12, 0.16, 0.09, 0.2, 0.24].some(function (f) { var r = rowAt(f); if (r) { head = r; return true; } return false; });
        if (!head) head = { cx: (x0 + x1) / 2, w: Math.max(8, x1 - x0 + 1) };
        var out = {
          canvas: cv, url: cv.toDataURL("image/png"), W: W, H: H, seq: ++cutSeq,
          bbox: { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 },
          head: { cx: head.cx, w: head.w }
        };
        cutCache[src] = out;
        cb(out);
      } catch (e) { cb(null); }
    };
    img.onerror = function () { cb(null); };
    img.src = src;
  }

  function clearAvatar() {
    if (avatarSprite) { scene.remove(avatarSprite); avatarSprite.material.dispose(); avatarSprite = null; }
    clearWear();
    cutCur = null;
  }
  function clearWear() {
    while (wearGroup.children.length) {
      var c = wearGroup.children.pop();
      if (c.material) c.material.dispose();
    }
  }

  function poseAvatar() {
    var cut = cutCur;
    if (!cut) { if (avatarSprite) avatarSprite.visible = false; return; }
    var k = AV.h / cut.bbox.h;                      // 그림 1px = k 월드
    if (!avatarSprite) {
      var t = new THREE.CanvasTexture(cut.canvas);
      t.colorSpace = THREE.SRGBColorSpace;
      var pot = ((cut.W & (cut.W - 1)) === 0) && ((cut.H & (cut.H - 1)) === 0);
      t.generateMipmaps = pot;
      t.minFilter = pot ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
      t.magFilter = THREE.LinearFilter;
      t.anisotropy = 4;
      var mat = new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, depthTest: true });
      avatarSprite = new THREE.Sprite(mat);
      avatarSprite.renderOrder = 5;
      avatarSprite.center.set(0.5, 0.5);
      scene.add(avatarSprite);
    }
    avatarSprite.visible = true;
    avatarSprite.scale.set(cut.W * k, cut.H * k, 1);
    var yBase = cut.bbox.y + cut.bbox.h;
    avatarSprite.position.set(AV.x, (yBase - cut.H / 2) * k, AV.z);
    layoutShadows();
    requestRender();
  }

  function layoutWear() {
    if (!cutCur) return;
    var sig = wearCur.map(function (w) { return w.id; }).join(",") + "#" + cutCur.seq;
    if (sig === wearSig) return;
    wearSig = sig;
    clearWear();
    var k = AV.h / cutCur.bbox.h;
    var frameTop = AV.h;                                   // 발에서 정수리까지
    var headW = cutCur.head.w * k;
    var headCx = (cutCur.head.cx - cutCur.W / 2) * k;
    var face = { x: Math.sin(AZ0 + az), z: Math.cos(AZ0 + az) };
    wearCur.forEach(function (it) {
      var wr = it.wear || { headF: 1, top: 0.3, cx: 0 };
      var wW = headW * wr.headF;
      var wH = wW * (it.vb[1] / it.vb[0]);
      var cx = AV.x + headCx + (wr.cx || 0) * headW;
      var topY = frameTop - wr.top * AV.h;
      var cy = topY - wH / 2;
      spriteTexFromURL(it.dataURL, function (t) {
        if (!t) return;
        var mat = new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, depthTest: true });
        var sp = new THREE.Sprite(mat);
        sp.scale.set(wW, wH, 1);
        sp.center.set(0.5, 0.5);
        sp.position.set(cx + face.x * 0.05, cy, AV.z + face.z * 0.05);
        sp.renderOrder = 8;
        wearGroup.add(sp);
        requestRender();
      });
    });
  }

  /* ── 7. 그리기·카메라 ────────────────────────────────────────────────── */
  function fitCamera() {
    if (!hostEl || !camera || !renderer) return;
    var w = hostEl.clientWidth || 320, h = hostEl.clientHeight || 333;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();

    var corners = [];
    [-R - 0.18, R + 0.18].forEach(function (x) {
      [-R - 0.18, R + 0.18].forEach(function (z) {
        [-0.2, WALL_H + 0.06].forEach(function (y) { corners.push(new THREE.Vector3(x, y, z)); });
      });
    });
    camTarget.y = 1.02;
    var d = camDist || 8.6;
    var mxY = 0, mnY = 0;
    for (var pass = 0; pass < 3; pass++) {
      for (var it = 0; it < 5; it++) {
        placeCamera(d);
        var mx = 0;
        mxY = -9; mnY = 9;
        corners.forEach(function (v) {
          var p = v.clone().project(camera);
          mx = Math.max(mx, Math.abs(p.x));
          mxY = Math.max(mxY, p.y);
          mnY = Math.min(mnY, p.y);
        });
        var k = Math.max(mx / 0.97, Math.max(mxY, -mnY) / 0.97);
        if (Math.abs(k - 1) < 0.006) break;
        d = Math.max(3, d * k);
      }
      placeCamera(d);
      var mid = (mxY + mnY) / 2;
      if (Math.abs(mid) < 0.015) break;
      // 화면에서 치우친 만큼 시선 중심을 옴겨 방을 가운데에 둔다
      camTarget.y += mid * d * Math.tan(camera.fov * Math.PI / 360) * 0.92;
    }
    camDist = d;
    placeCamera(d);
    requestRender();
  }
  function placeCamera(d) {
    var a = AZ0 + az;
    camera.position.set(
      Math.sin(a) * Math.cos(ELEV) * d,
      Math.sin(ELEV) * d + camTarget.y,
      Math.cos(a) * Math.cos(ELEV) * d
    );
    camera.lookAt(camTarget);
    camera.updateMatrixWorld();
  }

  function render() {
    if (!ready || !renderer || !scene || !camera) return;
    needRender = false;
    renderer.render(scene, camera);
  }

  function tick() {
    rafId = 0;
    if (!ready || documentsHidden()) return;
    var moving = dragging || Math.abs(vel) > 0.00004;
    if (moving) {
      az = Math.max(-AZ_LIM, Math.min(AZ_LIM, az + vel));
      if (Math.abs(az) >= AZ_LIM - 1e-6) vel = 0;
      vel *= 0.90;
      placeCamera(camDist);
      needRender = true;
      frameCount++;
      if (!frameT0) frameT0 = performance.now();
    }
    if (needRender) render();
    if (dragging || Math.abs(vel) > 0.00004) rafId = requestAnimationFrame(tick);
    else { vel = 0; measureFps(); }
  }
  function measureFps() {
    if (!frameT0) return;
    var dt = performance.now() - frameT0;
    if (dt > 120 && frameCount > 2) fpsVal = Math.round(frameCount * 1000 / dt);
    frameT0 = 0; frameCount = 0;
  }
  function documentsHidden() {
    return document.hidden || !hostEl || !hostEl.isConnected ||
      (hostEl.offsetParent === null && hostEl.clientHeight === 0);
  }
  function requestRender() {
    needRender = true;
    if (!rafId) rafId = requestAnimationFrame(tick);
  }

  /* ── 8. 좌우 드래그 (±25도) ──────────────────────────────────────────── */
  function bindDrag() {
    var down = false, mode = 0, sx = 0, sy = 0, lx = 0;

    function start(x, y) { down = true; mode = 0; sx = lx = x; sy = y; vel = 0; }
    function move(x, y, ev) {
      if (!down) return;
      var dx = x - sx, dy = y - sy;
      if (mode === 0) {
        if (Math.abs(dx) > 7 && Math.abs(dx) > Math.abs(dy) * 1.2) mode = 1;
        else if (Math.abs(dy) > 7 && Math.abs(dy) > Math.abs(dx) * 1.2) mode = 2;
        else return;
      }
      if (mode !== 1) return;                        // 세로 스크롤은 건드리지 않는다
      if (ev && ev.cancelable) ev.preventDefault();
      var step = (x - lx) * (AZ_LIM / 80);           // 80px 로 ±25도
      az = Math.max(-AZ_LIM, Math.min(AZ_LIM, az + step));
      vel = step * 0.5;
      lx = x;
      dragging = true;
      placeCamera(camDist);
      requestRender();
    }
    function end() {
      down = false; mode = 0; dragging = false;
      if (Math.abs(vel) > 0.0002) requestRender();
    }

    canvas.addEventListener("touchstart", function (e) {
      if (e.touches.length !== 1) { down = false; return; }
      start(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: true });
    canvas.addEventListener("touchmove", function (e) {
      if (e.touches.length !== 1) return;
      move(e.touches[0].clientX, e.touches[0].clientY, e);
    }, { passive: false });
    canvas.addEventListener("touchend", end, { passive: true });
    canvas.addEventListener("touchcancel", end, { passive: true });

    canvas.addEventListener("mousedown", function (e) {
      if (e.button !== 0) return;
      start(e.clientX, e.clientY);
      e.preventDefault();
    });
    window.addEventListener("mousemove", function (e) { move(e.clientX, e.clientY, e); });
    window.addEventListener("mouseup", end);
    canvas.addEventListener("dragstart", function (e) { e.preventDefault(); });
  }

  /* ── 9. 바깥에 내주는 것 ─────────────────────────────────────────────── */
  function supported() {
    if (supCache !== null) return supCache;
    if (failed || !THREE) return (supCache = false);
    try {
      var c = document.createElement("canvas");
      var gl = c.getContext("webgl2") || c.getContext("webgl") || c.getContext("experimental-webgl");
      supCache = !!gl;
      if (gl && gl.getExtension) {
        var lose = gl.getExtension("WEBGL_lose_context");
        if (lose) lose.loseContext();
      }
    } catch (e) { supCache = false; }
    return supCache;
  }

  function overlay(el, sel, cls, html, id) {
    var d = el.querySelector(sel);
    if (!d) {
      d = document.createElement("div");
      d.className = cls;
      if (id) d.id = id;
      el.appendChild(d);
    }
    d.innerHTML = html;
    return d;
  }

  function paint(el, o) {
    o = o || {};
    if (!supported()) return false;
    try { if (!ensure()) return false; } catch (e) { failed = true; return false; }
    hostEl = el;
    if (canvas.parentNode !== el) el.appendChild(canvas);

    // 2D 잔재 정리 (모달을 다시 열었을 때 겹치지 않게)
    Array.prototype.slice.call(el.querySelectorAll(".rs-layer,.ri,.rs-shadow,.rs-char"))
      .forEach(function (n) { n.remove(); });

    overlay(el, ".room-name", "room-name", o.nameText || "", "roomName");
    if (o.newText) overlay(el, ".room-new", "room-new", "🎉 " + o.newText, "roomNewBadge");
    else { var nb = el.querySelector(".room-new"); if (nb) nb.remove(); }

    applyState(o.st || {});
    if (o.avatarSrc && o.avatarSrc !== srcCur) {
      srcCur = o.avatarSrc;
      cutAvatar(o.avatarSrc, function (cut) {
        if (!cut) { clearAvatar(); requestRender(); return; }
        cutCur = cut;
        poseAvatar();
        wearSig = "";
        layoutWear();
      });
    }
    wearCur = o.wearItems || [];
    if (cutCur) layoutWear();

    if (!ro && window.ResizeObserver) {
      ro = new ResizeObserver(function () { fitCamera(); });
      ro.observe(el);
    }
    fitCamera();
    requestRender();
    window._room3d = true;
    return true;
  }

  function release() {
    if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }
    dragging = false; vel = 0;
  }

  function stats() {
    var info = renderer ? renderer.info : null;
    var vis = 0;
    Object.keys(props).forEach(function (id) { if (props[id].mesh.visible) vis++; });
    return {
      mode: window._room3d ? "3d" : "2d",
      calls: info ? info.render.calls : 0,
      triangles: info ? info.render.triangles : 0,
      props: vis,
      wear: wearGroup ? wearGroup.children.length : 0,
      fps: fpsVal,
      az: Math.round(az * 180 / Math.PI * 10) / 10,
      dpr: renderer ? renderer.getPixelRatio() : 0,
      size: renderer ? [renderer.domElement.width, renderer.domElement.height] : null
    };
  }

  window.Room3D = { ok: supported, paint: paint, release: release, stats: stats };
})();

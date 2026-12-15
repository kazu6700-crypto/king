/* ══════════════════════════════════════════════════════════════════════════
   출근온 — 내 방 꾸미기 (v1.5.0)
   출근 일수로 아이템을 받아 캐릭터의 방을 꾸미는 화면.

   · index.html 은 그대로 두고 이 파일이 화면·버튼을 직접 만든다.
     (다른 작업과 겹치는 파일 면적을 줄이기 위해 별도 파일로 둔다)
   · 해금 기준 = 내 누적 출근 일수(같은 전화번호의 기록 중 날짜 수).
   · 저장 = 기존 계정 저장 경로 그대로 (localStorage king_user + king_users.profile jsonb)
     → 로그아웃·기기 변경에도 유지된다.
   · 돈·결제·광고 없음. 아이템 그림은 전부 코드로 그린 SVG.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  /* ── 0. 문구 (한국어·영어. 나머지 언어는 영어 → 한국어 순으로 자동 폴백) ── */
  Object.assign(I18N_ROWS, {
    "room.title": ["내 방", "My room"],
    "room.pill": ["내 방 가기", "My room"],
    "room.days": ["출근 {n}일", "{n} days"],
    "room.days_all": ["전체 해금", "All unlocked"],
    "room.cat.set": ["세트", "Set"],
    "room.cat.floor": ["바닥", "Floor"],
    "room.cat.wall": ["벽지", "Wall"],
    "room.cat.light": ["조명", "Light"],
    "room.cat.deco": ["벽장식", "Wall art"],
    "room.save": ["저장", "Save"],
    "room.revert": ["변경 취소", "Undo"],
    "room.saved": ["방을 저장했습니다", "Room saved"],
    "room.on": ["사용 중", "In use"],
    "room.pick": ["눌러서 적용", "Tap to use"],
    "room.locked_d": ["D-{n}일", "D-{n}"],
    "room.locked_toast": ["출근 {n}일 더 하면 열립니다", "{n} more days to unlock"],
    "room.next": ["다음 아이템까지", "Next item in"],
    "room.next_name": ["다음은 '{name}'", "Next: {name}"],
    "room.all": ["모든 아이템을 모았습니다", "All items collected"],
    "room.all_sub": ["출근 기록이 쌓이는 만큼 방이 채워집니다", "Your room fills up as you show up"],
    "room.new": ["새 아이템 {n}개가 열렸습니다", "{n} new items unlocked"],
    "room.new_tag": ["NEW", "NEW"],
    "room.equipped": ["'{name}' 적용했습니다", "{name} applied"],
    "room.off": ["'{name}' 해제했습니다", "{name} removed"],
    "room.note": ["출근 일수는 기록된 출근 날짜로 셉니다. 아이템은 돈 없이 출근만으로 열립니다.", "Days count each date with a work record. No money needed — just show up."],
    "room.close": ["닫기", "Close"],
    "room.head_note": ["아바타를 누르면 등급 이미지를, 아래 '내 방'을 누르면 방을 꾸밀 수 있습니다.", "Tap the avatar for tiers, tap My room below to decorate."],
    "room.open": ["내 방 꾸미기", "Decorate room"]
  });

  /* ── 1. 아이템 ─────────────────────────────────────────────────────────
     cat  : 화면 탭 (wall·floor·prop·wear)
     slot : 자리 — wall·floor·head·body·chest 는 하나만, prop 은 여러 개
     day  : 이 누적 출근 일수에 열린다
     pos  : 방 안 위치 (x=가운데 %, base=바닥에서 붙는 %, w=방 너비 대비 %)
     vb   : 그림 좌표 크기 [가로, 세로]
     art  : (uid) => SVG 마크업
  ──────────────────────────────────────────────────────────────────────── */
  const ITEMS = [
    /* ── 벽 ── */
    {
      id: "wall_basic", cat: "wall", slot: "wall", day: 0, name: ["기본 벽", "Cream wall"],
      vb: [100, 100], full: true,
      art: () => `
        <rect width="100" height="100" fill="#FFF8EE"/>
        <rect width="100" height="63" fill="#FFF2E0"/>
        ${dotRows("#EFDFC6", 0.9)}
        <rect y="0" width="100" height="20" fill="#FFFDF7" opacity="0.5"/>`
    },
    {
      id: "wall_peach", cat: "wall", slot: "wall", day: 25, name: ["살구 벽지", "Peach wall"],
      vb: [100, 100], full: true,
      art: () => `
        <rect width="100" height="63" fill="#FFEBDC"/>
        ${stripes("#FFE0CB", 10, 5)}
        ${dotRows("#F6D6BE", 0.8)}
        <rect y="0" width="100" height="18" fill="#FFF7EE" opacity="0.55"/>`
    },
    {
      id: "wall_night", cat: "wall", slot: "wall", day: 60, name: ["밤하늘 창가", "Night window"],
      vb: [100, 100], full: true,
      art: (u) => `
        <defs><linearGradient id="nw${u}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#1A2543"/><stop offset="1" stop-color="#35486F"/></linearGradient></defs>
        <rect width="100" height="63" fill="url(#nw${u})"/>
        ${starField()}
        <rect x="31" y="7" width="38" height="29" rx="2.5" fill="#0D1830" stroke="#B08C5C" stroke-width="2.6"/>
        <circle cx="42" cy="17" r="5.4" fill="#FFEFC0"/>
        <circle cx="40" cy="15.6" r="1.2" fill="#F3DFA6"/><circle cx="44" cy="19" r="0.9" fill="#F3DFA6"/>
        <path d="M31 21.5 h38 M50 7 v29" stroke="#B08C5C" stroke-width="2.2"/>
        <rect x="28" y="36" width="44" height="3.6" rx="1.8" fill="#C7A374"/>`
    },
    {
      id: "wall_brick", cat: "wall", slot: "wall", day: 150, name: ["벽돌 벽", "Brick wall"],
      vb: [100, 100], full: true,
      art: () => `
        <rect width="100" height="63" fill="#F8EBDF"/>
        ${bricks()}
        <rect y="0" width="100" height="16" fill="#FFF8F0" opacity="0.4"/>`
    },

    /* ── 바닥 ── */
    {
      id: "floor_wood", cat: "floor", slot: "floor", day: 0, name: ["원목 마루", "Wood floor"],
      vb: [100, 100], full: true,
      art: (u) => woodFloor(u, false)
    },
    {
id: "floor_rug", cat: "floor", slot: "floor", day: 14, name: ["포근한 러그", "Soft rug"],
      vb: [100, 100], full: true,
      art: (u) => woodFloor(u, true)
    },
    {
id: "floor_tile", cat: "floor", slot: "floor", day: 50, name: ["체크 타일", "Check tiles"],
      vb: [100, 100], full: true,
      art: () => `
        <rect y="63" width="100" height="37" fill="#FFF6E8"/>
        ${tiles()}
        <rect y="61.4" width="100" height="3.2" fill="#F7E9D2"/>
        <rect y="64.6" width="100" height="1.4" fill="#8E6440" opacity="0.18"/>`
    },

    /* ── 소품 ── */
    {
      id: "prop_coffee", cat: "prop", slot: "prop", day: 1, name: ["아침 커피", "Morning coffee"],
      vb: [100, 100], x: 21, base: 66.5, w: 8.5, z: 4,
      art: () => `
        <ellipse cx="50" cy="90" rx="26" ry="4.5" fill="#E7D3B8" opacity="0.55"/>
        <ellipse cx="50" cy="86" rx="23" ry="4.5" fill="#F7EEDF"/>
        <path d="M31 55 h38 v19 a12 12 0 0 1 -12 12 h-14 a12 12 0 0 1 -12 -12 z" fill="#FFFFFF" stroke="#E7D9c7" stroke-width="2.6"/>
        <path d="M69 59 h4 a7 7 0 0 1 0 13 h-4" fill="none" stroke="#E7D9C7" stroke-width="3"/>
        <ellipse cx="50" cy="55" rx="19" ry="5" fill="#C98A5B"/>
        <ellipse cx="50" cy="55" rx="13" ry="3.2" fill="#DFA570"/>
        <path d="M43 44 c-4 -7 4 -9 0 -16" stroke="#EADFD1" stroke-width="3" fill="none" stroke-linecap="round"/>
        <path d="M57 46 c-4 -7 4 -9 0 -16" stroke="#EADFD1" stroke-width="3" fill="none" stroke-linecap="round"/>`
    },
    {
      id: "prop_plant", cat: "prop", slot: "prop", day: 3, name: ["화분", "Plant"],
      vb: [100, 100], x: 63, base: 80, w: 13, z: 2,
      art: () => `
        <ellipse cx="50" cy="96" rx="19" ry="3.4" fill="#B98D5F" opacity="0.28"/>
        <path d="M50 58 C50 46 50 36 50 26" stroke="#5F9E6C" stroke-width="3.2" fill="none" stroke-linecap="round"/>
        <path d="M50 46 C40 46 31 39 27 28 C38 26 48 35 50 46" fill="#7FBF8A"/>
        <path d="M50 42 C60 42 69 35 73 24 C62 22 52 31 50 42" fill="#6FAF7B"/>
        <path d="M50 34 C44 30 42 19 46 11 C55 15 57 26 50 34" fill="#8FCF97"/>
        <path d="M33 62 h34 l-4 28 a6 6 0 0 1 -6 5 h-14 a6 6 0 0 1 -6 -5 z" fill="#E59B77"/>
        <rect x="30" y="56" width="40" height="9" rx="4.5" fill="#D98B66"/>
        <rect x="35" y="70" width="30" height="2.4" rx="1.2" fill="#D5865F" opacity="0.7"/>`
    },
    {
      id: "prop_desk", cat: "prop", slot: "prop", day: 7, name: ["책상", "Desk"],
      vb: [100, 60], x: 17, base: 89, w: 34, z: 4,
      art: () => `
        <rect x="24" y="2" width="17" height="10" rx="2" fill="#9BC49A" transform="rotate(-5 32 7)"/>
        <rect x="26" y="4" width="13" height="3" rx="1.5" fill="#B9D8B6" transform="rotate(-5 32 7)"/>
        <rect x="45" y="5" width="13" height="3.4" rx="1.7" fill="#F0B84E" transform="rotate(-9 51 6)"/>
        <rect x="4" y="12" width="92" height="9.5" rx="4" fill="#E2B27C"/>
        <rect x="4" y="20.5" width="92" height="4" fill="#C99458"/>
        <rect x="12" y="24" width="7" height="34" rx="3.2" fill="#C99458"/>
        <rect x="81" y="24" width="7" height="34" rx="3.2" fill="#C99458"/>
        <rect x="62" y="24.5" width="19" height="12" rx="3" fill="#DCA871"/>
        <rect x="65" y="29" width="13" height="3" rx="1.5" fill="#EBC49A"/>`
    },
    {
      id: "prop_frame", cat: "prop", slot: "prop", day: 10, name: ["액자", "Picture frame"],
      vb: [100, 100], x: 71, base: 32, w: 16, z: 2,
      art: () => `
        <rect x="6" y="6" width="88" height="88" rx="13" fill="#DDB183"/>
        <rect x="9" y="9" width="82" height="82" rx="11" fill="none" stroke="#F3D8B6" stroke-width="2.5"/>
        <rect x="17" y="17" width="66" height="66" rx="8" fill="#FFFAF0"/>
        <path d="M50 66 C31 52 29 40 39 33 C45 29 50 33 50 39 C50 33 55 29 61 33 C71 40 69 52 50 66 Z" fill="#F2A3A0"/>
        <circle cx="33" cy="28" r="2.4" fill="#F8D3CB"/><circle cx="67" cy="31" r="1.8" fill="#F8D3CB"/>`
    },
    {
      id: "prop_clock", cat: "prop", slot: "prop", day: 20, name: ["벽시계", "Wall clock"],
      vb: [100, 100], x: 14, base: 30, w: 13, z: 2,
      art: () => `
        <circle cx="50" cy="50" r="36" fill="#FFFCF4" stroke="#E3B778" stroke-width="7"/>
        <circle cx="50" cy="50" r="28" fill="none" stroke="#F2E3CA" stroke-width="2"/>
        <path d="M50 30 V50 H64" fill="none" stroke="#8B7A5F" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="50" cy="50" r="4.6" fill="#E3B778"/>`
    },
    {
      id: "prop_lamp", cat: "prop", slot: "prop", day: 40, name: ["스탠드 조명", "Floor lamp"],
      vb: [40, 100], x: 90, base: 86, w: 9, z: 2,
      art: () => `
        <ellipse cx="20" cy="96" rx="14" ry="3" fill="#B98D5F" opacity="0.28"/>
        <ellipse cx="20" cy="54" rx="17" ry="11" fill="#FFF1C9" opacity="0.5"/>
        <rect x="17" y="33" width="6" height="63" rx="3" fill="#B08968"/>
        <path d="M6 33 h28 l-6 -22 h-16 z" fill="#FFDDA2" stroke="#EFC985" stroke-width="1.6" stroke-linejoin="round"/>
        <path d="M13 11 h14" stroke="#F6E2B6" stroke-width="1.6"/>`
    },
    {
      id: "prop_shelf", cat: "prop", slot: "prop", day: 75, name: ["책장", "Bookshelf"],
      vb: [100, 100], x: 74, base: 70, w: 20, z: 2,
      art: () => `
        <rect x="8" y="4" width="84" height="92" rx="7" fill="#DCA871"/>
        <rect x="13" y="9" width="74" height="82" rx="4" fill="#FBF0DE"/>
        <rect x="13" y="34" width="74" height="4" fill="#C99257"/>
        <rect x="13" y="63" width="74" height="4" fill="#C99257"/>
        <rect x="17" y="18" width="6" height="16" rx="1.4" fill="#E98D7A"/>
        <rect x="24" y="14" width="5" height="20" rx="1.4" fill="#7FB8C9"/>
        <rect x="30" y="20" width="6" height="14" rx="1.4" fill="#E7C36B"/>
        <rect x="37" y="16" width="5" height="18" rx="1.4" fill="#9BC49A"/>
        <rect x="43" y="21" width="6" height="13" rx="1.4" fill="#C7A9D8"/>
        <rect x="56" y="24" width="17" height="10" rx="2" fill="#DCEFE7" stroke="#BFDDD2" stroke-width="1.2"/>
        <rect x="19" y="47" width="5" height="16" rx="1.4" fill="#7FB8C9"/>
        <rect x="25" y="43" width="6" height="20" rx="1.4" fill="#E98D7A"/>
        <rect x="32" y="49" width="5" height="14" rx="1.4" fill="#9BC49A"/>
        <path d="M66 62 v-11 M60 56 c0 -5 6 -8 6 -8 c0 0 6 3 6 8 c0 4 -12 4 -12 0" fill="#8FCF97" stroke="#6FAF7B" stroke-width="1.2"/>
        <ellipse cx="66" cy="56" rx="9" ry="7" fill="#8FCF97" opacity="0.9"/>
        <rect x="61" y="56" width="10" height="6" rx="1.6" fill="#E59B77"/>
        <rect x="22" y="78" width="16" height="11" rx="2" fill="#FFF9EE" stroke="#DDB183" stroke-width="1.6"/>`
    },
    {
      id: "prop_bear", cat: "prop", slot: "prop", day: 90, name: ["곰인형", "Teddy bear"],
      vb: [100, 100], x: 34, base: 91.5, w: 12, z: 4,
      art: () => `
        <ellipse cx="50" cy="94" rx="23" ry="4" fill="#B98D5F" opacity="0.25"/>
        <circle cx="33" cy="31" r="9" fill="#D8A278"/><circle cx="67" cy="31" r="9" fill="#D8A278"/>
        <circle cx="33" cy="31" r="4.2" fill="#EBC7A8"/><circle cx="67" cy="31" r="4.2" fill="#EBC7A8"/>
        <ellipse cx="50" cy="73" rx="20" ry="20" fill="#DFAC82"/>
        <ellipse cx="50" cy="78" rx="12" ry="12" fill="#F0D3B7"/>
        <circle cx="50" cy="41" r="18" fill="#E3B189"/>
        <ellipse cx="50" cy="47" rx="8" ry="6" fill="#F0D3B7"/>
        <circle cx="50" cy="44" r="2.6" fill="#6B5541"/>
        <circle cx="43" cy="38" r="2.3" fill="#5B4633"/><circle cx="57" cy="38" r="2.3" fill="#5B4633"/>
        <ellipse cx="31" cy="69" rx="7" ry="10" fill="#D8A278" transform="rotate(16 31 69)"/>
        <ellipse cx="69" cy="69" rx="7" ry="10" fill="#D8A278" transform="rotate(-16 69 69)"/>
        <ellipse cx="50" cy="88" rx="9" ry="5" fill="#D8A278"/>`
    },

    /* ── 착용 ── */
    {
      id: "wear_apron", cat: "wear", slot: "body", day: 5, name: ["앞치마", "Apron"],
      vb: [100, 80], wear: { headF: 0.86, top: 0.40, cx: 0 },
      art: () => `
        <path d="M36 13 C36 5 43 1 50 1 C57 1 64 5 64 13" fill="none" stroke="#63B8AE" stroke-width="5" stroke-linecap="round"/>
        <rect x="37" y="9" width="26" height="33" rx="6" fill="#8FD2CA"/>
        <path d="M23 40 h54 l4.5 32 a7 7 0 0 1 -7 7.5 h-49 a7 7 0 0 1 -7 -7.5 z" fill="#8FD2CA"/>
        <path d="M23 40 h54 l1.4 9 h-56.8 z" fill="#77C3BA"/>
        <rect x="39" y="55" width="22" height="16" rx="4.5" fill="#B4E3DD"/>
        <path d="M23 45 l-8 5 M77 45 l8 5" stroke="#63B8AE" stroke-width="4" stroke-linecap="round"/>`
    },
    {
      id: "wear_helmet", cat: "wear", slot: "head", day: 30, name: ["안전모", "Hard hat"],
      vb: [100, 50], wear: { headF: 0.98, top: 0.012, cx: 0 },
      art: () => `
        <path d="M14 40 a36 36 0 0 1 72 0 z" fill="#F8C64F" stroke="#DEA22B" stroke-width="3.4" stroke-linejoin="round"/>
        <rect x="4" y="37.5" width="92" height="9" rx="4.5" fill="#FFD873" stroke="#DEA22B" stroke-width="3.4"/>
        <rect x="45" y="4" width="10" height="13" rx="5" fill="#FFE39B" stroke="#DEA22B" stroke-width="2"/>
        <path d="M28 30 a22 20 0 0 1 44 0" fill="none" stroke="#FFF0C0" stroke-width="2.4" opacity="0.75"/>`
    },
    {
      id: "wear_badge", cat: "wear", slot: "chest", day: 100, name: ["사원증", "Work badge"],
      vb: [100, 100], wear: { headF: 0.34, top: 0.43, cx: 0 },
      art: () => `
        <path d="M37 4 L50 30 L63 4" fill="none" stroke="#5B6B8C" stroke-width="4" stroke-linecap="round"/>
        <rect x="30" y="28" width="40" height="54" rx="7" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="3"/>
        <rect x="35" y="33" width="30" height="13" rx="3" fill="#7FA6D8"/>
        <circle cx="45" cy="61" r="7" fill="#DCE6F5"/>
        <rect x="56" y="56" width="9" height="3" rx="1.5" fill="#CBD5E1"/>
        <rect x="56" y="62" width="9" height="3" rx="1.5" fill="#CBD5E1"/>
        <rect x="35" y="72" width="30" height="3" rx="1.5" fill="#E2E8F0"/>`
    },
    {
      id: "wear_crown", cat: "wear", slot: "head", day: 200, name: ["출근왕 왕관", "Crown"],
      vb: [100, 55], wear: { headF: 0.80, top: -0.005, cx: 0 },
      art: () => `
        <path d="M10 50 L14 16 L31 31 L50 6 L69 31 L86 16 L90 50 Z" fill="#FFD469" stroke="#DEA22B" stroke-width="3.2" stroke-linejoin="round"/>
        <rect x="10" y="45" width="80" height="9" rx="4.5" fill="#F8C64F" stroke="#DEA22B" stroke-width="3.2"/>
        <circle cx="50" cy="42" r="4.4" fill="#EF7C7C"/>
        <circle cx="26" cy="44" r="3.2" fill="#7FC8C0"/><circle cx="74" cy="44" r="3.2" fill="#8FA9E0"/>
        <circle cx="50" cy="9" r="3.6" fill="#FFF2C6"/>
        <circle cx="14" cy="18" r="2.6" fill="#FFF2C6"/><circle cx="86" cy="18" r="2.6" fill="#FFF2C6"/>`
    }
  ];

  /* ── 벽·바닥 무늬 도우미 ── */
  function dotRows(color, op) {
    let s = `<g fill="${color}" opacity="${op}">`;
    for (let y = 7; y < 62; y += 13) {
      for (let x = 6 + ((y / 13) % 2) * 6.5; x < 100; x += 13) {
        s += `<circle cx="${x.toFixed(1)}" cy="${y}" r="0.95"/>`;
      }
    }
    return s + "</g>";
  }
  function stripes(color, gap, width) {
    let s = `<g fill="${color}">`;
    for (let x = 2; x < 100; x += gap) s += `<rect x="${x}" y="0" width="${width}" height="63"/>`;
    return s + "</g>";
  }
  function bricks() {
    let s = `<g>`;
    const bw = 7.6, bh = 3.4, gap = 1.05;
    for (let r = 0; r < 16; r++) {
      const y = 1 + r * (bh + gap), off = (r % 2) * (bw / 2);
      for (let x = -bw + off; x < 100; x += bw) {
        s += `<rect x="${(x + 0.6).toFixed(1)}" y="${y.toFixed(1)}" width="${bw - 1.2}" height="${bh}" rx="0.9" fill="${r % 3 === 0 ? "#E7C3A9" : (r % 3 === 1 ? "#EFD3BD" : "#DFBAA0")}"/>`;
      }
    }
    return s + "</g>";
  }
  function tiles() {
    let s = `<g>`;
    const n = 10, rows = 5;
    const w = 100 / n, h = (100 - 63) / rows;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < n; c++) {
        if ((r + c) % 2) continue;
        s += `<rect x="${(c * w).toFixed(2)}" y="${(63 + r * h).toFixed(2)}" width="${w.toFixed(2)}" height="${h.toFixed(2)}" fill="#E8D0A9"/>`;
      }
    }
    let lines = `<g stroke="#D6B994" stroke-width="0.9" opacity="0.95">`;
    for (let r = 1; r < rows; r++) lines += `<path d="M0 ${(63 + r * h).toFixed(2)} H100"/>`;
    for (let c = 1; c < n; c++) lines += `<path d="M${(c * w).toFixed(2)} 63 V100"/>`;
    return s + lines + "</g>";
  }
  // 원목 마루 — 벽 쪽으로 모이는 세로 널 + 이따금 이음매 (벽돌처럼 보이지 않게)
  function woodFloor(u, withRug) {
    const tops = [0, 16, 30, 44, 57, 70, 84, 100];
    const vx = 50, vy = 40, y0 = 63, y1 = 100;
    const at = (x, y) => vx + (x - vx) * (y - vy) / (y0 - vy);
    let planks = "", seams = "", joints = "", grain = "";
    for (let i = 0; i < tops.length - 1; i++) {
      const a = tops[i], b = tops[i + 1];
      planks += `<path d="M${a} ${y0} L${b} ${y0} L${at(b, y1).toFixed(1)} ${y1} L${at(a, y1).toFixed(1)} ${y1} Z" fill="${i % 2 ? "#E0B17B" : "#E7BE8C"}"/>`;
    }
    for (let i = 1; i < tops.length - 1; i++) {
      seams += `<path d="M${tops[i]} ${y0} L${at(tops[i], y1).toFixed(1)} ${y1}"/>`;
    }
    [[1, 78], [3, 88], [5, 74], [2, 93], [6, 84], [0, 96]].forEach(([i, y]) => {
      const a = at(tops[i], y).toFixed(1), b = at(tops[i + 1], y).toFixed(1);
      joints += `<path d="M${a} ${y} H${b}"/>`;
    });
    [[1, 68, 12], [2, 82, 10], [4, 71, 14], [5, 90, 9], [3, 96, 8]].forEach(([i, y, len]) => {
      const a = at(tops[i] + 2, y).toFixed(1);
      grain += `<path d="M${a} ${y} q${len / 2} 1.4 ${len} 0.2"/>`;
    });
    return `<defs><linearGradient id="fw${u}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#C8945A" stop-opacity="0.30"/><stop offset="0.55" stop-color="#C8945A" stop-opacity="0"/></linearGradient></defs>
      ${planks}
      <g stroke="#B07C46" stroke-width="0.9" opacity="0.5" fill="none">${seams}</g>
      <g stroke="#B07C46" stroke-width="0.7" opacity="0.42" fill="none">${joints}</g>
      <g stroke="#C6945E" stroke-width="0.7" opacity="0.5" fill="none">${grain}</g>
      <rect y="63" width="100" height="20" fill="url(#fw${u})"/>
      <rect y="61.2" width="100" height="3.4" fill="#F8EBD6"/>
      <rect y="64.6" width="100" height="1.3" fill="#8E6440" opacity="0.25"/>
      ${withRug ? `<ellipse cx="50" cy="82" rx="37" ry="14" fill="#DCEFE7" stroke="#BCDECF" stroke-width="1.6"/>
        <ellipse cx="50" cy="82" rx="30" ry="10.4" fill="none" stroke="#C7E6D8" stroke-width="1.4"/>
        <circle cx="36" cy="82" r="1.8" fill="#F4D6BC"/><circle cx="50" cy="82" r="1.8" fill="#F4D6BC"/>
        <circle cx="64" cy="82" r="1.8" fill="#F4D6BC"/>
        <path d="M21 76 q4 6 0 12 M79 76 q-4 6 0 12" stroke="#CFE7DC" stroke-width="1.2" fill="none"/>` : ""}`;
  }

  function starField() {
    const pts = [[8, 8], [16, 18], [26, 5], [34, 14], [46, 6], [56, 16], [66, 9], [78, 15], [86, 6], [92, 22], [12, 34], [24, 42], [72, 34], [88, 44], [52, 26], [62, 45]];
    let s = `<g fill="#FFF3CF">`;
    pts.forEach(([x, y], i) => { s += `<circle cx="${x}" cy="${y}" r="${i % 3 === 0 ? 1.3 : 0.85}" opacity="${i % 2 ? 0.85 : 0.6}"/>`; });
    return s + "</g>";
  }

  /* ── 2. 상태·저장 ───────────────────────────────────────────────────── */
  /* 화면 탭 — 세트·바닥·벽지·조명·벽장식.
     아이템의 동작(slot)은 그대로 두고 보이는 탭만 이렇게 묶는다.
     세트 = 가구·소품 + 캐릭터가 입는 것(착용), 조명·벽장식은 소품에서 따로 세운다. */
  const TAB_OF = {
    wall_basic: "wall", wall_peach: "wall", wall_night: "wall", wall_brick: "wall",
    floor_wood: "floor", floor_rug: "floor", floor_tile: "floor",
    prop_lamp: "light",
    prop_clock: "deco", prop_frame: "deco"
  };
  ITEMS.forEach(it => { it.cat = TAB_OF[it.id] || "set"; });

  const DEFAULT_ROOM = { wall: "wall_basic", floor: "floor_wood", head: "", body: "", chest: "", props: [] };
  const CATS = [
    { key: "set", label: "room.cat.set" },
    { key: "floor", label: "room.cat.floor" },
    { key: "wall", label: "room.cat.wall" },
    { key: "light", label: "room.cat.light" },
    { key: "deco", label: "room.cat.deco" }
  ];
  let roomCat = "set";
  let roomNewIds = [];
  // 고른 것은 바로 저장하지 않는다 — 아래 '저장'을 눌렀을 때만 남는다('변경 취소' = 저장했던 상태로)
  let roomDraft = null;
  let roomSavedSig = "";

  function itemById(id) { return ITEMS.find(i => i.id === id) || null; }
  function itemName(it) {
    if (!it) return "";
    const ko = it.name[0], en = it.name[1] || ko;
    return (typeof getLang === "function" && getLang() !== "ko") ? en : ko;
  }
  // 내 누적 출근 일수 — 같은 전화번호(또는 카카오 계정)의 기록 중 '날짜'의 수
  function roomDays() {
    const u = typeof getUser === "function" ? getUser() : null;
    if (!u) return 0;
    if (typeof isMasterUser === "function" && isMasterUser(u)) return 9999;
    const my = String(u.phone || "").replace(/[^0-9]/g, "");
    const set = {};
    (typeof getLogs === "function" ? getLogs() : []).forEach(l => {
      if (!l || !l.date) return;
      const ph = String(l.userPhone || l.phone || "").replace(/[^0-9]/g, "");
      if (my && ph === my) set[l.date] = 1;
    });
    return Object.keys(set).length;
  }
  function roomUnlocked(it, days) { return days >= Number(it.day || 0); }
  // 처음 방을 열 때는 지금까지 열린 아이템으로 미리 채워 둔다 (허전하지 않게, 언제든 바꿀 수 있음)
  //  벽·바닥은 기본으로 두고, 소품·착용만 입혀 둔다 (큰 그림은 직접 고르도록)
  function roomDefaults(days) {
    const d = (typeof days === "number") ? days : roomDays();
    const out = Object.assign({}, DEFAULT_ROOM, { props: [] });
    const pick = {};
    ITEMS.forEach(it => {
      if (!roomUnlocked(it, d)) return;
      if (it.slot === "prop") out.props.push(it.id);
      else if (["head", "body", "chest"].indexOf(it.slot) >= 0) pick[it.slot] = it.id;
    });
    Object.keys(pick).forEach(k => { out[k] = pick[k]; });
    return out;
  }
  // 계정에 저장된 꾸미기 상태 (없으면 기본값으로 채운다)
  function roomGet() {
    const u = typeof getUser === "function" ? getUser() : null;
    const src = (u && u.room && typeof u.room === "object") ? u.room : null;
    if (!src) return roomDefaults();
    const out = Object.assign({}, DEFAULT_ROOM, {
      props: Array.isArray(src.props) ? src.props.filter(id => !!itemById(id)) : []
    });
    ["wall", "floor", "head", "body", "chest"].forEach(k => {
      const v = src[k];
      const it = v ? itemById(v) : null;
      out[k] = (it && it.slot === k) ? v : DEFAULT_ROOM[k];
    });
    return out;
  }
  function roomSave(st) {
    const u = typeof getUser === "function" ? getUser() : null;
    if (!u) return false;
    u.room = { wall: st.wall, floor: st.floor, head: st.head, body: st.body, chest: st.chest, props: st.props.slice() };
    if (typeof persistUser === "function") persistUser(u);
    else { try { localStorage.setItem("king_user", JSON.stringify(u)); } catch (e) {} }
    return true;
  }

  /* ── 3. 캐릭터 컷아웃 (흰 배경 → 투명) ──────────────────────────────
     chars/*.jpg 는 흰 바탕 그림이라 방에 그대로 얹으면 흰 네모가 보인다.
     가장자리에서부터 이어진 흰색만 지우므로 옷·눈의 흰색은 남는다.
     아바타 그림이 나중에 교체되어도 그때그때 다시 계산한다.        */
  const cutCache = {};
  function roomCut(src, done) {
    if (cutCache[src]) { done(cutCache[src]); return; }
    const img = new Image();
    img.onload = function () {
      try {
        const W = img.naturalWidth || 256, H = img.naturalHeight || 256;
        const cv = document.createElement("canvas");
        cv.width = W; cv.height = H;
        const ctx = cv.getContext("2d");
        ctx.drawImage(img, 0, 0, W, H);
        const id = ctx.getImageData(0, 0, W, H);
        const a = id.data;
        // 흰 배경 그림 — "밝고 색기 없는" 픽셀 수를 먼저 세어, 흰 옷·날개가 많은 그림인지 판단한다
        let lightN = 0;
        for (let p = 0; p < W * H; p++) {
          const i = p * 4;
          const mn = Math.min(a[i], a[i + 1], a[i + 2]);
          const mx = Math.max(a[i], a[i + 1], a[i + 2]);
          if (mn >= 226 && mn <= 248 && (mx - mn) <= 14) lightN++;
        }
        const cleanAll = lightN < 4000;   // 흰 날개·흰 옷이 많은 그림은 건드리지 않는다
        for (let p = 0; p < W * H; p++) {
          const i = p * 4;
          const r = a[i], g = a[i + 1], b = a[i + 2];
          const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
          if (mn >= 246 && (mx - mn) <= 10) { a[i + 3] = 0; continue; }
          if (cleanAll && mn >= 226 && (mx - mn) <= 14) a[i + 3] = 0;
        }
        // 2) JPEG 가장자리·연한 그림자 테두리 제거 — 투명한 칸에 붙은 밝은 칸을 단계적으로 반투명하게
        const passes = [[224, 70], [240, 150], [206, 40]];
        passes.forEach(([lim, val]) => {
          for (let y = 0; y < H; y++) {
            for (let x = 0; x < W; x++) {
              const p = y * W + x, i = p * 4;
              if (a[i + 3] === 0) continue;
              const r = a[i], g = a[i + 1], b = a[i + 2];
              if (Math.min(r, g, b) < lim || (Math.max(r, g, b) - Math.min(r, g, b)) > 18) continue;
              const nb = (x > 0 && a[(p - 1) * 4 + 3] < 20) || (x < W - 1 && a[(p + 1) * 4 + 3] < 20) ||
                         (y > 0 && a[(p - W) * 4 + 3] < 20) || (y < H - 1 && a[(p + W) * 4 + 3] < 20);
              if (nb) a[i + 3] = Math.min(a[i + 3], val);
            }
          }
        });
        let x0 = W, y0 = H, x1 = -1, y1 = -1;
        for (let y = 0; y < H; y++) {
          for (let x = 0; x < W; x++) {
            if (a[(y * W + x) * 4 + 3] > 18) {
              if (x < x0) x0 = x; if (x > x1) x1 = x;
              if (y < y0) y0 = y; if (y > y1) y1 = y;
            }
          }
        }
        // 머리 폭·중심 — 머리 높이(위쪽 12%) 줄에서 가운데 덩어리만 잰다
        //  (날개·지팡이·애완동물이 옆에 있어도 머리에 맞춰 모자를 씌우기 위해)
        const rowAt = frac => {
          const y = Math.round(y0 + (y1 - y0) * frac);
          if (y < 0 || y >= H) return null;
          const cx = Math.round((x0 + x1) / 2);
          let a1 = cx, b1 = cx;
          const on = x => a[(y * W + x) * 4 + 3] > 18;
          if (!on(cx)) { return null; }
          while (a1 > 0 && on(a1 - 1)) a1--;
          while (b1 < W - 1 && on(b1 + 1)) b1++;
          return { cx: (a1 + b1) / 2, w: b1 - a1 + 1 };
        };
        let head = null;
        [0.12, 0.16, 0.09, 0.2, 0.24].some(f => { const r = rowAt(f); if (r) { head = r; return true; } return false; });
        if (!head) head = { cx: (x0 + x1) / 2, w: Math.max(8, x1 - x0 + 1) };
        ctx.putImageData(id, 0, 0);
        if (x1 < 0) { done(null); return; }
        const out = {
          url: cv.toDataURL("image/png"), W: W, H: H,
          bbox: { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 },
          head: { cx: head.cx, w: head.w }
        };
        cutCache[src] = out;
        done(out);
      } catch (e) { console.warn("room cut", e); done(null); }
    };
    img.onerror = function () { done(null); };
    img.src = src;
  }

  /* ── 4. 화면 뼈대 ─────────────────────────────────────────────────── */
  function roomRoot() {
    let el = document.getElementById("roomModal");
    if (el) return el;
    el = document.createElement("div");
    el.className = "modal-bg room-bg";
    el.id = "roomModal";
    el.innerHTML = `
      <div class="room-wrap" role="dialog" aria-modal="true" aria-labelledby="roomTitle">
        <div class="room-top">
          <button type="button" class="room-back" id="roomClose" aria-label="닫기">‹</button>
          <div class="room-title" id="roomTitle"></div>
          <div class="room-sp"></div>
          <div class="room-daychip" id="roomDayChip"></div>
        </div>
        <div class="room-stage">
          <div class="room-scene" id="roomScene"></div>
        </div>
        <div class="room-prog" id="roomProg"></div>
        <div class="room-cats" id="roomCats"></div>
        <div class="room-grid" id="roomGrid"></div>
        <div class="room-foot-note" id="roomNote"></div>
        <div class="room-foot" id="roomFoot">
          <button type="button" class="room-btn ghost" id="roomRevert"></button>
          <button type="button" class="room-btn primary" id="roomSave"></button>
        </div>
      </div>`;
    document.body.appendChild(el);
    // 안드로이드 뒤로가기 — index.html 의 backInstall 은 화면이 뜰 때 이미 있는 팝업만 감시하므로,
    // 나중에 만들어진 이 팝업은 뒤로가기 목록에 직접 넣어 준다. (닫기는 roomClose 로 이어진다)
    try {
      const B = (window.KingBack && window.KingBack.state) || null;
      if (B && Array.isArray(B.modals) && B.modals.indexOf("roomModal") < 0) B.modals.push("roomModal");
    } catch (e) { console.warn("room back reg", e); }
    el.addEventListener("click", e => { if (e.target === el) roomClose(); });
    el.querySelector("#roomClose").addEventListener("click", () => roomClose());
    el.querySelector("#roomRevert").addEventListener("click", () => roomRevert());
    el.querySelector("#roomSave").addEventListener("click", () => roomCommit());
    el.querySelector("#roomCats").addEventListener("click", e => {
      const b = e.target.closest("[data-cat]");
      if (!b) return;
      roomCat = b.getAttribute("data-cat");
      paintRoomCats();
      paintRoomGrid();
    });
    el.querySelector("#roomGrid").addEventListener("click", e => {
      const b = e.target.closest("[data-item]");
      if (!b) return;
      roomPick(b.getAttribute("data-item"));
    });
    return el;
  }
  function isRoomOpen() {
    const m = document.getElementById("roomModal");
    return !!(m && m.classList.contains("open"));
  }
  function roomOpen() {
    const m = roomRoot();
    const days = roomDays();
    const u0 = getUser() || {};
    const isM = (typeof isMasterUser === "function" && isMasterUser(u0));
    const seen = u0.roomSeenDays;
    // 대표님(마스터)은 처음부터 전부 열려 있으니 '새 아이템' 알림을 띄우지 않는다
    roomNewIds = isM ? [] : ITEMS.filter(it => roomUnlocked(it, days) && Number(it.day) > Number(typeof seen === "number" ? seen : -1) && Number(it.day) > 0).map(it => it.id);
    m.classList.add("open");
    roomCat = "set";
    roomDraft = null;
    roomSavedSig = "";
    renderRoomAll();
    try { m.querySelector(".room-wrap").scrollTop = 0; } catch (e) {}
    // 새 아이템 확인은 방을 연 순간 기록한다 (배지는 다음 출근 뒤 다시 쌓인다)
    const u = getUser();
    if (u && Number(u.roomSeenDays) !== days) {
      u.roomSeenDays = days;
      if (typeof persistUser === "function") persistUser(u, { silent: true });
      else { try { localStorage.setItem("king_user", JSON.stringify(u)); } catch (e) {} }
    }
    paintRoomPill();
  }
  function roomClose() {
    const m = document.getElementById("roomModal");
    if (m) m.classList.remove("open");
    if (window.Room3D && window.Room3D.release) { try { window.Room3D.release(); } catch (e) {} }
    roomNewIds = [];
    roomDraft = null;          // 저장하지 않은 변경은 버린다
    paintRoomPill();
    roomBackToWorker();
  }

  // 뒤로가기로 방을 닫으면 근로자 화면으로 돌아간다 (다른 화면에서 열었을 때도)
  function roomBackToWorker() {
    try {
      const sw = document.getElementById("screenWorker");
      if (sw && sw.offsetParent !== null) return;   // 이미 근로자 화면이면 그대로
      if (typeof window.openRole === "function") window.openRole("worker");
    } catch (e) { console.warn("room back home", e); }
  }

  /* ── 저장·변경 취소 — 고른 것은 '저장'을 눌렀을 때만 남는다 ─────── */
  function roomSig(st) {
    return JSON.stringify({
      wall: st.wall, floor: st.floor, head: st.head, body: st.body, chest: st.chest,
      props: (st.props || []).slice().sort()
    });
  }
  function roomEnsureDraft() {
    if (!roomDraft) { roomDraft = roomGet(); roomSavedSig = roomSig(roomDraft); }
    return roomDraft;
  }
  function roomDirty() { return roomSig(roomEnsureDraft()) !== roomSavedSig; }
  function roomCommit() {
    const st = roomEnsureDraft();
    if (roomSig(st) === roomSavedSig) return;
    roomSave(st);
    roomSavedSig = roomSig(st);
    paintRoomFoot();
    showToast(t("room.saved"));
  }
  function roomRevert() {
    roomDraft = roomGet();
    roomSavedSig = roomSig(roomDraft);
    const days = roomDays();
    try { paintRoomScene(roomDraft, getUser() || {}, days); } catch (e) {}
    paintRoomGrid();
    paintRoomFoot();
  }
  if (typeof window !== "undefined") {
    window.roomOpen = roomOpen;
    window.roomClose = roomClose;
  }

  /* ── 5. 그리기 ───────────────────────────────────────────────────── */
  function renderRoomAll() {
    const u = getUser();
    if (!u) return;
    const days = roomDays();
    const st = roomEnsureDraft();
    const titleEl = document.getElementById("roomTitle");
    if (titleEl) titleEl.textContent = t("room.title");
    const chip = document.getElementById("roomDayChip");
    if (chip) {
      const isM = (typeof isMasterUser === "function" && isMasterUser(u));
      chip.innerHTML = isM ? `🗓 ${esc(t("room.days_all"))}` : `🗓 ${esc(t("room.days", { n: days }))}`;
    }
    paintRoomScene(st, u, days);
    paintRoomProg(days);
    paintRoomCats();
    paintRoomGrid();
    paintRoomFoot();
    const note = document.getElementById("roomNote");
    if (note) note.textContent = t("room.note");
  }

  // 착용 아이템 그림을 3D 스프라이트용 그림(data URL)으로 — id 별로 한 번만 굽는다
  const wearUrlCache = {};
  function wearDataURL(it) {
    if (wearUrlCache[it.id]) return wearUrlCache[it.id];
    const w = it.vb[0], h = it.vb[1], k = 4;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w * k}" height="${h * k}">${it.art(it.id)}</svg>`;
    const url = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    wearUrlCache[it.id] = url;
    return url;
  }

  // 방 그림 — 벽 → 바닥 → (뒤)소품 → 캐릭터 → (앞)소품 → 착용
  function paintRoomScene(st, u, days) {
    const sc = document.getElementById("roomScene");
    if (!sc) return;
    const W = sc.clientWidth || 328, H = sc.clientHeight || 341;
    const wall = itemById(st.wall) || itemById("wall_basic");
    const floor = itemById(st.floor) || itemById("floor_wood");
    const props = (st.props || []).map(itemById).filter(Boolean).sort((a, b) => (a.z || 2) - (b.z || 2));
    const wear = ["body", "chest", "head"].map(k => itemById(st[k])).filter(Boolean);
    const freshSet = {};

    /* ── 3D 디오라마 (vendor/three.min.js + room3d.js) ──
       뜨면 아래 2D 는 건너뛰고, 실패(WebGL 없음·로드 실패)하면 2D 로 그린다. */
    let nameTxt = "";
    let charSrc = "";
    let charShown = null;
    try {
      const s0 = getCharState(getLogs().filter(l => dg(l.phone) === dg(u.phone)), u);
      charShown = s0.shownTier || s0.tier;
      nameTxt = `${tierName(s0.tier, u.gender || "M")} · ${s0.maxed ? "Lv.MAX" : "Lv." + s0.lv}`;
    } catch (e) {}
    if (window.Room3D && window.Room3D.ok()) {
      try {
        const g2 = u.gender === "F" ? "F" : "M";
        charSrc = typeof charImgSrcTier === "function" ? charImgSrcTier(g2, charShown || 1)
          : `chars/${g2 === "F" ? "f" : "m"}_1.jpg`;
        const ok3d = window.Room3D.paint(sc, {
          st: st, days: days, user: u, nameText: nameTxt,
          newText: roomNewIds.length ? t("room.new", { n: roomNewIds.length }) : "",
          avatarSrc: charSrc, getCut: roomCut,
          wearItems: wear.map(it => ({ id: it.id, vb: it.vb, wear: it.wear, dataURL: wearDataURL(it) }))
        });
        if (ok3d) return;
      } catch (e) { console.warn("room3d", e); }
    }
    roomNewIds.forEach(id => { freshSet[id] = 1; });

    let html = "";
    html += `<div class="rs-layer" style="z-index:1">${svgOf(wall, "roomLayW", { stretch: true })}</div>`;
    html += `<div class="rs-layer" style="z-index:2">${svgOf(floor, "roomLayF", { stretch: true })}</div>`;
    props.filter(p => (p.z || 2) < 3).forEach(p => { html += `<div class="ri" style="${posCss(p, W, H)};z-index:3">${svgOf(p, "roomP" + p.id)}</div>`; });
    html += `<div class="rs-shadow" id="roomShadow" style="z-index:4"></div>`;
    html += `<div id="roomCharSlot" style="position:absolute;inset:0;z-index:5;pointer-events:none"></div>`;
    props.filter(p => (p.z || 2) >= 3).forEach(p => {
      html += `<div class="ri${freshSet[p.id] ? " fresh" : ""}" style="${posCss(p, W, H)};z-index:6">${svgOf(p, "roomP" + p.id)}</div>`;
    });
    html += `<div id="roomWearSlot" style="position:absolute;inset:0;z-index:7;pointer-events:none"></div>`;
    html += `<div class="room-name" id="roomName"></div>`;
    if (roomNewIds.length) html += `<div class="room-new" id="roomNewBadge">🎉 ${esc(t("room.new", { n: roomNewIds.length }))}</div>`;
    sc.innerHTML = html;

    // 착용 아이템은 캐릭터 위치를 알아야 얹을 수 있으므로 컷아웃 뒤에 그린다
    const nameEl = document.getElementById("roomName");
    if (nameEl) {
      try {
        const s = getCharState(getLogs().filter(l => dg(l.phone) === dg(u.phone)), u);
        nameEl.innerHTML = `${esc(tierName(s.tier, u.gender || "M"))} · ${s.maxed ? "Lv.MAX" : "Lv." + s.lv}`;
      } catch (e) { nameEl.textContent = ""; }
    }
    drawRoomChar(sc, u, wear, W, H);
  }

  function posCss(it, W, H) {
    const wPx = (it.w / 100) * W;
    const hPx = wPx * (it.vb[1] / it.vb[0]);
    const left = (it.x / 100) * W - wPx / 2;
    const top = (it.base / 100) * H - hPx;
    return `left:${(left / W * 100).toFixed(2)}%;top:${(top / H * 100).toFixed(2)}%;width:${it.w.toFixed(2)}%`;
  }
  function svgOf(it, uid, opt) {
    opt = opt || {};
    const par = opt.stretch ? ' preserveAspectRatio="none"' : "";
    const style = opt.stretch ? ' width="100%" height="100%"' : "";
    return `<svg viewBox="0 0 ${it.vb[0]} ${it.vb[1]}"${par}${style} xmlns="http://www.w3.org/2000/svg" aria-hidden="true">${it.art(uid)}</svg>`;
  }

  function drawRoomChar(sc, u, wear, W, H) {
    const gender = u.gender === "F" ? "F" : "M";
    let shown;
    try {
      const s = getCharState(getLogs().filter(l => dg(l.phone) === dg(u.phone)), u);
      shown = s.shownTier || s.tier;
    } catch (e) { shown = null; }
    const src = typeof charImgSrcTier === "function" ? charImgSrcTier(gender, shown || 1) : `chars/${gender === "F" ? "f" : "m"}_1.jpg`;
    roomCut(src, cut => {
      const slot = document.getElementById("roomCharSlot");
      if (!slot) return;
      const FH = 0.57;                // 캐릭터 키 = 방 높이의 57%
      const FOOT = 0.90;              // 발이 닿는 높이
      if (!cut) {
        // 컷아웃 실패(다른 그림 형식 등) — 그림을 액자처럼 그대로 보여 준다
        slot.innerHTML = `<img class="rs-char fallback" src="${src}" alt="" style="left:50%;top:${(FOOT * 100 - FH * 100).toFixed(2)}%;width:${(FH * 100 * W / H).toFixed(2)}%;transform:translateX(-50%);height:auto">`;
        const sh = document.getElementById("roomShadow");
        if (sh) { sh.style.left = "36%"; sh.style.top = (FOOT * 100 - 3.4).toFixed(2) + "%"; sh.style.width = "28%"; sh.style.height = "5.6%"; }
        paintRoomWear(wear, null, W, H);
        return;
      }
      const s = (FH * H) / cut.bbox.h;
      const imgW = cut.W * s, imgH = cut.H * s;
      const left = W / 2 - cut.head.cx * s;
      const top = FOOT * H - (cut.bbox.y + cut.bbox.h) * s;
      slot.innerHTML = `<img class="rs-char" src="${cut.url}" alt="" style="left:${(left / W * 100).toFixed(2)}%;top:${(top / H * 100).toFixed(2)}%;width:${(imgW / W * 100).toFixed(2)}%;height:${(imgH / H * 100).toFixed(2)}%">`;
      const sh = document.getElementById("roomShadow");
      if (sh) {
        const shW = cut.bbox.w * s / W * 100 * 1.15;
        sh.style.left = (50 - shW / 2).toFixed(2) + "%";
        sh.style.top = (FOOT * 100 - 2.6).toFixed(2) + "%";
        sh.style.width = shW.toFixed(2) + "%";
        sh.style.height = "5.2%";
      }
      const frame = {
        cx: W / 2,
        top: top + cut.bbox.y * s,
        w: cut.bbox.w * s,
        h: cut.bbox.h * s,
        headW: cut.head.w * s
      };
      paintRoomWear(wear, frame, W, H);
    });
  }

  function paintRoomWear(wear, frame, W, H) {
    const slot = document.getElementById("roomWearSlot");
    if (!slot) return;
    if (!frame) { slot.innerHTML = ""; return; }
    slot.innerHTML = wear.map(it => {
      const wr = it.wear || { headF: 1, top: 0.3, cx: 0 };
      const wPx = (frame.headW || frame.w * 0.55) * wr.headF;
      const hPx = wPx * (it.vb[1] / it.vb[0]);
      const left = frame.cx + (wr.cx || 0) * (frame.headW || frame.w) - wPx / 2;
      const top = frame.top + wr.top * frame.h;
      return `<div class="ri" style="left:${(left / W * 100).toFixed(2)}%;top:${(top / H * 100).toFixed(2)}%;width:${(wPx / W * 100).toFixed(2)}%">${svgOf(it, "roomW" + it.id)}</div>`;
    }).join("");
  }

  function paintRoomProg(days) {
    const box = document.getElementById("roomProg");
    if (!box) return;
    const locked = ITEMS.filter(it => Number(it.day) > days).sort((a, b) => a.day - b.day);
    if (!locked.length) {
      box.innerHTML = `<div class="rl"><span>${esc(t("room.all"))}</span><b>MAX</b></div>
        <div class="rp-track"><div class="rp-fill" style="width:100%"></div></div>
        <div class="rnext">${esc(t("room.all_sub"))}</div>`;
      return;
    }
    const next = locked[0];
    const prevDay = ITEMS.filter(it => Number(it.day) <= days).reduce((m, it) => Math.max(m, Number(it.day) || 0), 0);
    const span = Math.max(1, next.day - prevDay);
    const done = Math.max(0, days - prevDay);
    const pct = Math.min(100, Math.max(4, Math.round(done / span * 100)));
    box.innerHTML = `
      <div class="rl"><span>${esc(t("room.next"))}</span><b class="rp-day">${esc(t("room.locked_d", { n: Math.max(1, next.day - days) }))}</b></div>
      <div class="rp-track"><div class="rp-fill" style="width:${pct}%"></div></div>
      <div class="rnext">${esc(t("room.next_name", { name: itemName(next) }))} · ${next.day}${typeof getLang === "function" && getLang() !== "ko" ? " days" : "일"}</div>`;
  }

  function paintRoomCats() {
    const box = document.getElementById("roomCats");
    if (!box) return;
    box.innerHTML = CATS.map(c => `<button type="button" class="room-cat${roomCat === c.key ? " on" : ""}" data-cat="${c.key}">${esc(t(c.label))}</button>`).join("");
  }

  function paintRoomFoot() {
    const save = document.getElementById("roomSave");
    const rev = document.getElementById("roomRevert");
    if (!save || !rev) return;
    save.textContent = t("room.save");
    rev.textContent = t("room.revert");
    const dirty = roomDirty();
    save.disabled = !dirty;
    rev.disabled = !dirty;
    save.classList.toggle("on", dirty);
    rev.classList.toggle("on", dirty);
  }

  function paintRoomGrid() {
    const box = document.getElementById("roomGrid");
    if (!box) return;
    const days = roomDays();
    const st = roomEnsureDraft();
    const newSet = {};
    roomNewIds.forEach(id => { newSet[id] = 1; });
    const list = ITEMS.filter(it => it.cat === roomCat && !it.hidden);
    box.innerHTML = list.map(it => {
      const un = roomUnlocked(it, days);
      const on = it.slot === "prop" ? (st.props || []).indexOf(it.id) >= 0 : st[it.slot] === it.id;
      const state = !un ? t("room.locked_d", { n: Math.max(1, Number(it.day) - days) })
        : (on ? t("room.on") : t("room.pick"));
      return `<button type="button" class="room-item${on ? " on" : ""}${un ? "" : " locked"}" data-item="${it.id}">
        ${un ? "" : `<span class="ri-lock">🔒</span>`}
        ${newSet[it.id] ? `<span class="ri-new">${esc(t("room.new_tag"))}</span>` : ""}
        <span class="ri-art">${svgOf(it, "roomT" + it.id)}</span>
        <span class="ri-name">${esc(itemName(it))}</span>
        <span class="ri-state">${esc(state)}</span>
      </button>`;
    }).join("");
  }

  /* ── 6. 아이템 적용 ─────────────────────────────────────────────── */
  function roomPick(id) {
    const it = itemById(id);
    if (!it) return;
    const days = roomDays();
    if (!roomUnlocked(it, days)) {
      showToast(t("room.locked_toast", { n: Math.max(1, Number(it.day) - days) }), "err");
      return;
    }
    const st = roomEnsureDraft();
    if (it.slot === "prop") {
      const i = st.props.indexOf(it.id);
      if (i >= 0) st.props.splice(i, 1);
      else st.props.push(it.id);
    } else {
      const wasOn = st[it.slot] === it.id && it.slot !== "wall" && it.slot !== "floor";
      st[it.slot] = wasOn ? "" : it.id;
    }
    // 화면 미리보기만 바꾼다 — 저장은 아래 '저장' 버튼
    const u = getUser();
    try { paintRoomScene(st, u || {}, days); } catch (e) { console.warn(e); }
    paintRoomGrid();
    paintRoomFoot();
  }

  /* ── 7. 홈 화면 '내 방' 버튼 ───────────────────────────────────────── */
  function paintRoomPill() {
    const pill = document.getElementById("roomPill");
    if (!pill) return;
    const days = roomDays();
    const u0 = getUser() || {};
    const seen = Number(u0.roomSeenDays);
    const seenD = isNaN(seen) ? -1 : seen;
    const isM = (typeof isMasterUser === "function" && isMasterUser(u0));
    const n = isM ? 0 : ITEMS.filter(it => Number(it.day) > 0 && Number(it.day) <= days && Number(it.day) > seenD).length;
    pill.querySelector(".room-pill-t").textContent = t("room.pill");
    const dot = pill.querySelector(".rp-dot"), num = pill.querySelector(".rp-n");
    if (dot) dot.style.display = n > 0 ? "block" : "none";
    if (num) { num.style.display = n > 1 ? "block" : "none"; num.textContent = n > 9 ? "9+" : String(n); }
    pill.setAttribute("aria-label", t("room.pill"));
  }

  function mountRoomPill() {
    const head = document.querySelector("#wtabHome .wt-head");
    if (!head) return;
    let col = head.querySelector(".room-headcol");
    if (!col) {
      const av = head.querySelector(".wt-avatar");
      col = document.createElement("div");
      col.className = "room-headcol";
      head.appendChild(col);
      if (av) col.appendChild(av);
      const pill = document.createElement("button");
      pill.type = "button";
      pill.className = "room-pill";
      pill.id = "roomPill";
      pill.innerHTML = `<span class="rpill-ico">🛋️</span><span class="room-pill-t"></span><span class="rp-dot"></span><span class="rp-n"></span>`;
      pill.addEventListener("click", () => roomOpen());
      col.appendChild(pill);
    }
    paintRoomPill();
  }

  // 아바타 선택 팝업 아래에 '내 방 꾸미기' 버튼 한 줄 추가
  function mountRoomInAvatar() {
    const foot = document.querySelector("#avatarPickerModal .avatar-ap-foot");
    if (!foot || document.getElementById("roomFromAvatar")) return;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "avatar-ap-done";
    b.id = "roomFromAvatar";
    if (foot) foot.style.flexWrap = "wrap";
    b.style.cssText = "flex:1 0 100%;background:#3fbfae;border-color:#3fbfae;color:#08312c;";
    b.textContent = "🛋️ " + t("room.open");
    b.addEventListener("click", () => {
      if (typeof closeAvatarPicker === "function") closeAvatarPicker();
      roomOpen();
    });
    foot.insertBefore(b, foot.firstChild);
  }

  /* ── 8. 부팅 ─────────────────────────────────────────────────────── */
  function roomBoot() {
    try {
      roomRoot();
      mountRoomPill();
      mountRoomInAvatar();
      // 홈을 다시 그릴 때마다 '내 방' 배지를 함께 갱신한다 (출근 기록이 늘면 바로 반영)
      try {
        const origHome = window.paintWorkerHome;
        if (typeof origHome === "function" && !origHome.__roomPatched) {
          const wrapped = function () {
            const r = origHome.apply(this, arguments);
            try { paintRoomPill(); } catch (e) { console.warn(e); }
            return r;
          };
          wrapped.__roomPatched = true;
          window.paintWorkerHome = wrapped;
        }
      } catch (e) { console.warn(e); }
      document.addEventListener("keydown", e => {
        if (e && e.key === "Escape" && isRoomOpen()) { roomClose(); }
      });
      // 아바타 팝업이 열릴 때마다(내용이 다시 그려질 때) 버튼이 남아 있는지 확인
      const mo = new MutationObserver(() => { if (typeof isAvatarPickerOpen === "function" && isAvatarPickerOpen()) mountRoomInAvatar(); });
      const av = document.getElementById("avatarPickerModal");
      if (av) mo.observe(av, { attributes: true, attributeFilter: ["class"] });
      const sw = document.getElementById("screenWorker");
      if (sw) new MutationObserver(() => mountRoomPill()).observe(sw, { attributes: true, attributeFilter: ["style"] });
    } catch (e) { console.warn("room boot", e); }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", roomBoot);
  else roomBoot();

  // 다른 곳(언어 변경 등)에서 다시 그릴 수 있게
  window.Room = {
    open: roomOpen, close: roomClose, days: roomDays, items: ITEMS,
    render: function () { if (isRoomOpen()) renderRoomAll(); paintRoomPill(); },
    refresh: function () { mountRoomPill(); paintRoomPill(); }
  };
})();

/* ══════════════════════════════════════════════════════════════════════════
   출근온 — 홈 전투 배너 (v1.8.3)
   기존 카드와 별개인 배너 한 칸에서 용사가 쉬고 있다가,
     · 출근(QR 체크) 성공 → 일어나 검을 뽑아 마물과 싸운다 → 다시 쉰다
     · 퇴근 성공         → 검을 던져 버리고 뒤돌아 뛰어 나간다 → 다시 쉰다
   · 대기 상태는 CSS 애니메이션만 돈다(스크립트 부담 0). 전투·도주 때만 짧게 rAF.
   · 캐릭터는 chars/*.jpg 한 장에 이동·기울기·뒤집기·투명도만 입힌다.
     (30장 × 동작 프레임을 새로 굽지 않는다 — 공통 동작 프레임 8장을 코드로 보간)
   · 마물은 전부 코드로 그린 SVG. 외부 이미지·유료 소스 없음.
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  if (typeof t !== "function" || typeof getCharState !== "function" || typeof I18N_ROWS !== "object") return;

  /* ── 0. 문구 ─────────────────────────────────────────────────────────── */
  Object.assign(I18N_ROWS, {
    "bt.rest": ["쉬는 중", "Resting"],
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
    { from: 61,  to: 99,   pool: ["orc", "minotaur", "cyclops"] },
    { from: 100, to: 100,  pool: ["orc", "minotaur", "cyclops"] },   // 10단계 '출근온'의 마지막 레벨 — 아직 근육질 거인 계열
    { from: 101, to: 130,  pool: ["baphomet"] },                      // 염소 머리·뿔 악마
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

  /* ── 2. 마물 그림 (전부 코드로 그린 SVG · 만화풍 단순 실루엣) ─────────── */
  const OUT = 'stroke="#2b1b12" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"';

  const MOBS = {
    slime: {
      h: 40,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#177a4e" stroke-width="3" stroke-linejoin="round">
            <path d="M12 90 Q4 66 20 53 Q31 43 42 52 Q50 44 60 53 Q78 44 89 62 Q94 78 88 90 Q50 98 12 90Z" fill="#7fe3a6"/>
            <ellipse cx="33" cy="63" rx="7.5" ry="8.5" fill="#fff" stroke="none"/>
            <circle cx="34" cy="64.5" r="3.6" fill="#12314a" stroke="none"/>
            <ellipse cx="55" cy="63" rx="7.5" ry="8.5" fill="#fff" stroke="none"/>
            <circle cx="56" cy="64.5" r="3.6" fill="#12314a" stroke="none"/>
            <path d="M40 77 Q46 83 52 77" fill="none" stroke-width="2.6"/>
            <ellipse cx="22" cy="73" rx="4.4" ry="2.6" fill="#fda4af" stroke="none"/>
            <ellipse cx="66" cy="73" rx="4.4" ry="2.6" fill="#fda4af" stroke="none"/>
            <path d="M27 57 Q32 51 38 55" fill="none" stroke="#dcfce9" stroke-width="2.2"/>
          </g>
        </svg>`
    },
    mushroom: {
      h: 44,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#8a4a2a" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <path d="M40 52 h20 q4 0 4 5 v31 q0 8 -14 8 t-14 -8 v-31 q0 -5 4 -5z" fill="#f7e6c6"/>
            <path d="M6 56 Q12 13 50 13 Q88 13 94 56 Q50 66 6 56Z" fill="#e2574d"/>
            <g fill="#fff" stroke="none" opacity=".93">
              <circle cx="30" cy="36" r="6"/><circle cx="56" cy="26" r="4.4"/><circle cx="74" cy="44" r="5"/>
            </g>
            <circle cx="43" cy="72" r="3.6" fill="#2b1b12" stroke="none"/>
            <circle cx="57" cy="72" r="3.6" fill="#2b1b12" stroke="none"/>
            <path d="M46 81 Q50 85 54 81" fill="none" stroke-width="2.4"/>
          </g>
        </svg>`
    },
    /* 늑대 — 정면을 보는 아기 늑대(귀·송곳니·부채꼬리) */
    wolf: {
      h: 46,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#35425a" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <path d="M72 66 q20 -4 16 -26 q-8 10 -16 14z" fill="#8fa0b6"/>
            <path d="M40 82 v12 M60 82 v12" fill="none" stroke-width="5"/>
            <path d="M34 62 h32 q8 0 8 10 v12 q0 8 -8 8 h-32 q-8 0 -8 -8 v-12 q0 -10 8 -10z" fill="#9dafc4"/>
            <path d="M28 68 q-8 2 -8 9 q0 6 6 6 q6 0 6 -7z" fill="#8fa0b6"/>
            <path d="M72 68 q8 2 8 9 q0 6 -6 6 q-6 0 -6 -7z" fill="#8fa0b6"/>
            <path d="M22 30 q-2 -16 -12 -22 q2 14 -4 20 q8 6 16 2z" fill="#8fa0b6"/>
            <path d="M78 30 q2 -16 12 -22 q-2 14 4 20 q-8 6 -16 2z" fill="#8fa0b6"/>
            <path d="M50 12 q-22 0 -22 22 q0 20 22 26 q22 -6 22 -26 q0 -22 -22 -22z" fill="#b3c3d6"/>
            <ellipse cx="50" cy="46" rx="15" ry="11" fill="#e4ecf4"/>
            <path d="M50 38 l6 8 h-12z" fill="#2b3648"/>
            <path d="M50 46 v8 M50 54 q-6 0 -8 -4 M50 54 q6 0 8 -4" fill="none" stroke-width="2.4"/>
            <path d="M40 56 l2 9 4 -7z M60 56 l-2 9 -4 -7z" fill="#fff"/>
            <circle cx="38" cy="32" r="5.4" fill="#fff"/>
            <circle cx="39" cy="33" r="2.8" fill="#1f2937" stroke="none"/>
            <circle cx="62" cy="32" r="5.4" fill="#fff"/>
            <circle cx="61" cy="33" r="2.8" fill="#1f2937" stroke="none"/>
            <path d="M30 24 q9 -5 15 0 M70 24 q-9 -5 -15 0" fill="none" stroke-width="2.8"/>
          </g>
        </svg>`
    },
    /* 멧돼지 — 정면, 크게 벌린 코와 위로 솟은 엄니, 등털 */
    boar: {
      h: 48,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#452711" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <path d="M40 84 v10 M60 84 v10" fill="none" stroke-width="5"/>
            <path d="M34 64 h32 q9 0 9 10 v10 q0 8 -9 8 h-32 q-9 0 -9 -8 v-10 q0 -10 9 -10z" fill="#a9764e"/>
            <path d="M36 18 l6 -12 8 8 8 -8 6 12" fill="#7d5433"/>
            <path d="M50 10 q-22 0 -22 22 q0 22 22 30 q22 -8 22 -30 q0 -22 -22 -22z" fill="#c18a5d"/>
            <path d="M24 30 q-2 -14 -10 -18 q2 12 -4 16 q8 6 14 2z" fill="#a9764e"/>
            <path d="M76 30 q2 -14 10 -18 q-2 12 4 16 q-8 6 -14 2z" fill="#a9764e"/>
            <ellipse cx="50" cy="50" rx="16" ry="13" fill="#d9a97a"/>
            <ellipse cx="45" cy="50" rx="2.6" ry="3.4" fill="#3f2415" stroke="none"/>
            <ellipse cx="55" cy="50" rx="2.6" ry="3.4" fill="#3f2415" stroke="none"/>
            <path d="M36 62 q-2 12 6 16 q4 -8 2 -16z" fill="#fff"/>
            <path d="M64 62 q2 12 -6 16 q-4 -8 -2 -16z" fill="#fff"/>
            <circle cx="38" cy="32" r="4.4" fill="#2b1b12" stroke="none"/>
            <circle cx="62" cy="32" r="4.4" fill="#2b1b12" stroke="none"/>
            <path d="M30 24 q9 -4 14 1 M70 24 q-9 -4 -14 1" fill="none" stroke-width="2.8"/>
            <path d="M44 68 q6 4 12 0" fill="none" stroke-width="2.6"/>
          </g>
        </svg>`
    },
    orc: {
      h: 54,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#24401f" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <path d="M84 66 L96 30 L104 33 L96 68 Z" fill="#8a6a4a"/>
            <circle cx="100" cy="26" r="9" fill="#8a6a4a"/>
            <path d="M38 78 L36 94 M62 78 L64 94" fill="none" stroke-width="5"/>
            <path d="M34 50 h34 q10 0 10 12 v14 q0 8 -10 8 h-34 q-10 0 -10 -8 v-14 q0 -12 10 -12z" fill="#6f9a54"/>
            <path d="M30 54 Q18 58 16 72 Q15 82 24 82 Q32 82 32 72 Z" fill="#7fae60"/>
            <path d="M74 54 Q86 58 88 72 Q89 82 80 82 Q72 82 72 72 Z" fill="#7fae60"/>
            <path d="M32 30 Q32 10 52 10 Q72 10 72 30 L72 44 Q72 60 52 60 Q32 60 32 44 Z" fill="#7fae60"/>
            <path d="M32 26 L20 12 L34 8 L42 20 Z" fill="#7fae60"/>
            <path d="M72 26 L84 12 L70 8 L62 20 Z" fill="#7fae60"/>
            <circle cx="44" cy="32" r="3.6" fill="#2b1b12" stroke="none"/>
            <circle cx="60" cy="32" r="3.6" fill="#2b1b12" stroke="none"/>
            <path d="M38 24 Q46 18 52 23" fill="none" stroke-width="2.8"/>
            <path d="M66 23 Q60 18 52 23" fill="none" stroke-width="2.8"/>
            <path d="M40 46 Q52 54 64 46" fill="none" stroke-width="2.8"/>
            <path d="M42 44 L44 54 L49 46 Z" fill="#fff"/>
            <path d="M62 44 L60 54 L55 46 Z" fill="#fff"/>
          </g>
        </svg>`
    },
    /* 미노타우로스 — 위로 크게 휜 뿔 + 황소 얼굴 + 근육진 몸 */
    minotaur: {
      h: 58,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#3f2412" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <path d="M40 80 L38 94 M60 80 L62 94" fill="none" stroke-width="5"/>
            <path d="M30 52 h40 q12 0 12 14 v12 q0 8 -12 8 h-40 q-12 0 -12 -8 v-12 q0 -14 12 -14z" fill="#8a5a3c"/>
            <path d="M74 56 Q90 58 92 74 Q93 86 84 86 Q76 86 76 74 Z" fill="#9a6845"/>
            <path d="M26 56 Q10 58 8 74 Q7 86 16 86 Q24 86 24 74 Z" fill="#9a6845"/>
            <path d="M36 22 Q18 16 12 -2 Q26 8 40 12 Z" fill="#e6dcc7"/>
            <path d="M64 22 Q82 16 88 -2 Q74 8 60 12 Z" fill="#e6dcc7"/>
            <path d="M34 28 Q34 12 50 12 Q66 12 66 28 L66 38 Q66 54 50 54 Q34 54 34 38 Z" fill="#a1704c"/>
            <path d="M50 22 q-8 0 -8 6 q0 6 8 10 q8 -4 8 -10 q0 -6 -8 -6z" fill="#c99a76"/>
            <circle cx="42" cy="30" r="3.4" fill="#2b1b12" stroke="none"/>
            <circle cx="58" cy="30" r="3.4" fill="#2b1b12" stroke="none"/>
            <path d="M34 22 q9 -5 14 0 M66 22 q-9 -5 -14 0" fill="none" stroke-width="2.8"/>
            <path d="M44 62 Q50 68 56 62" fill="none" stroke-width="2.8"/>
            <circle cx="50" cy="74" r="5" fill="none" stroke="#e6c98a" stroke-width="2.6"/>
          </g>
        </svg>`
    },
    cyclops: {
      h: 58,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#2d3448" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <path d="M86 64 L96 32 L104 35 L96 66 Z" fill="#7a5a3a"/>
            <circle cx="100" cy="27" r="9" fill="#7a5a3a"/>
            <path d="M38 78 L36 94 M62 78 L64 94" fill="none" stroke-width="5"/>
            <path d="M28 52 h44 q14 0 14 16 v10 q0 10 -14 10 h-44 q-14 0 -14 -10 v-10 q0 -16 14 -16z" fill="#6b7b93"/>
            <path d="M74 58 Q92 62 94 80 Q95 90 86 90 Q78 90 78 78 Z" fill="#7c8ca4"/>
            <path d="M26 58 Q8 64 8 80 Q9 90 18 90 Q26 90 26 78 Z" fill="#7c8ca4"/>
            <path d="M30 26 Q30 8 52 8 Q74 8 74 26 L74 36 Q74 54 52 54 Q30 54 30 36 Z" fill="#8797ad"/>
            <circle cx="52" cy="30" r="12" fill="#fff"/>
            <circle cx="50" cy="30" r="5.5" fill="#1f2937" stroke="none"/>
            <circle cx="48" cy="27" r="1.8" fill="#fff" stroke="none"/>
            <path d="M32 16 Q52 4 72 16" fill="none" stroke-width="3.2"/>
            <path d="M40 44 Q52 52 64 44" fill="none" stroke-width="2.8"/>
            <path d="M42 42 L44 52 L49 44 Z" fill="#fff"/>
            <path d="M62 42 L60 52 L55 44 Z" fill="#fff"/>
          </g>
        </svg>`
    },
    /* 바포메트 — 길게 휘어 오른 염소 뿔 + 염소 얼굴 + 박쥐 날개 + 근육진 몸 */
    baphomet: {
      h: 62,
      art: () => `
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <g stroke="#3a1220" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <path d="M30 54 Q4 46 0 22 Q10 34 20 38 Z" fill="#5b2a4a"/>
            <path d="M70 54 Q96 46 100 22 Q90 34 80 38 Z" fill="#5b2a4a"/>
            <path d="M18 40 Q8 30 6 22" fill="none" stroke-width="2"/>
            <path d="M82 40 Q92 30 94 22" fill="none" stroke-width="2"/>
            <path d="M40 80 L38 96 M60 80 L62 96" fill="none" stroke-width="5"/>
            <path d="M32 50 h36 q12 0 12 14 v14 q0 10 -12 10 h-36 q-12 0 -12 -10 v-14 q0 -14 12 -14z" fill="#9c3b52"/>
            <path d="M24 56 Q12 62 12 76 Q12 86 21 86 Q29 86 29 74 Z" fill="#ac475e"/>
            <path d="M76 56 Q88 62 88 76 Q88 86 79 86 Q71 86 71 74 Z" fill="#ac475e"/>
            <path d="M33 20 Q16 4 12 -12 Q28 0 38 6 Z" fill="#e8dcc0"/>
            <path d="M67 20 Q84 4 88 -12 Q72 0 62 6 Z" fill="#e8dcc0"/>
            <path d="M34 20 Q34 8 50 8 Q66 8 66 20 L66 30 Q66 44 50 44 Q34 44 34 30 Z" fill="#b0495e"/>
            <path d="M42 34 Q42 52 50 54 Q58 52 58 34 Q54 40 50 40 Q46 40 42 34 Z" fill="#e0d3b4"/>
            <path d="M32 26 L14 30 L30 36 Z" fill="#b0495e"/>
            <path d="M68 26 L86 30 L70 36 Z" fill="#b0495e"/>
            <circle cx="43" cy="22" r="2.8" fill="#2b1b12" stroke="none"/>
            <circle cx="57" cy="22" r="2.8" fill="#2b1b12" stroke="none"/>
            <path d="M36 18 q8 -6 12 -1 M64 18 q-8 -6 -12 -1" fill="none" stroke-width="2.8"/>
            <path d="M44 46 Q50 52 56 46" fill="none" stroke-width="2.4"/>
            <path d="M47 52 Q50 62 53 52 Z" fill="#e0d3b4"/>
            <path d="M45 40 L48 45 L50 41 Z" fill="#fff"/>
            <path d="M55 40 L52 45 L50 41 Z" fill="#fff"/>
            <path d="M44 62 Q50 68 56 62" fill="none" stroke-width="2.6"/>
          </g>
        </svg>`
    },
    /* 드래곤 — 목을 길게 빼고 왼쪽을 보는 옆모습, 등 가시, 넓은 박쥐 날개, 끝이 화살촉인 꼬리 */
    dragon: {
      h: 82,
      art: (p) => {
        const k = Math.max(0, Math.min(1, Number(p) || 0));
        const body = k > .55 ? "#8d2b3b" : (k > .25 ? "#a8373f" : "#bb4a45");
        const dark = k > .55 ? "#5e1428" : "#7d2333";
        return `
        <svg viewBox="0 0 200 100" aria-hidden="true">
          <g stroke="#3f0d16" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
            <!-- 등 뒤 큰 날개 -->
            <path d="M118 44 Q140 0 194 8 Q176 24 182 42 Q160 40 164 58 Q146 48 140 64 Z" fill="${dark}"/>
            <path d="M150 16 Q148 34 154 48 M170 12 Q168 30 174 46" fill="none" stroke="#3f0d16" stroke-width="2"/>
            <!-- 꼬리 -->
            <path d="M146 68 Q176 74 184 54 Q190 38 178 32" fill="none" stroke-width="9"/>
            <path d="M178 34 L196 26 L188 48 Z" fill="${body}"/>
            <!-- 목 -->
            <path d="M104 50 Q84 34 70 26 L60 42 Q80 52 92 66 Z" fill="${body}"/>
            <!-- 등 가시 -->
            <path d="M110 38 L118 24 L126 40 Z M128 40 L136 26 L144 42 Z" fill="${dark}"/>
            <!-- 몸통 -->
            <path d="M86 62 Q86 42 118 42 Q152 42 152 64 Q152 86 118 86 Q86 86 86 62Z" fill="${body}"/>
            <path d="M98 76 Q118 86 140 76 Q134 86 118 86 Q102 86 98 76Z" fill="#e8c9a0"/>
            <!-- 머리 -->
            <circle cx="50" cy="30" r="16" fill="${body}"/>
            <path d="M40 22 L16 28 Q8 34 16 40 L40 42 Z" fill="${body}"/>
            <path d="M10 34 Q20 44 34 42" fill="none" stroke-width="2.4"/>
            <path d="M14 36 L17 46 L23 36 Z" fill="#fff"/>
            <path d="M26 42 L29 52 L35 42 Z" fill="#fff"/>
            <circle cx="42" cy="26" r="4" fill="#f7d774"/>
            <path d="M56 16 Q62 2 74 0 Q66 10 64 20 Z" fill="#e8dcc0"/>
            <path d="M68 18 Q78 6 90 8 Q78 14 74 26 Z" fill="#e8dcc0"/>
            <!-- 다리 -->
            <path d="M96 84 L96 96 M110 84 L110 96 M134 84 L134 96 M146 84 L146 96" fill="none" stroke-width="5"/>
          </g>
        </svg>`;
      }
    }
  };

  /* ── 3. 공통 동작 프레임 (여러 캐릭터가 함께 쓴다 · 코드로 보간) ────────
     x·y = 이동(px), rot = 기울기(도), sc = 크기, flip = 좌우 뒤집기, op = 투명도
     swx·swy·swr·sws·swop = 들고 있는 검의 위치·각도·크기·투명도            */
  const HERO_FRAMES = {
    rest:    { x: 0,  y: 1,  rot: 3,  sc: .97, flip: 1, op: 1, swx: -20, swy: 2,   swr: 82,  sws: .92, swop: 1 },
    stand:   { x: 0,  y: -3, rot: 0,  sc: 1,   flip: 1, op: 1, swx: 12,  swy: -4,  swr: 40,  sws: .82, swop: 0 },
    guard:   { x: 4,  y: -5, rot: -4, sc: 1.02,flip: 1, op: 1, swx: 16,  swy: -10, swr: -34, sws: .92, swop: 1 },
    swing:   { x: 10, y: -8, rot: 5,  sc: 1.05,flip: 1, op: 1, swx: 18,  swy: -13, swr: -62, sws: .95, swop: 1 },
    strike:  { x: 24, y: -2, rot: 15, sc: 1.03,flip: 1, op: 1, swx: 22,  swy: -8,  swr: 120, sws: .95, swop: 1 },
    vict:    { x: 0,  y: -10,rot: -2, sc: 1.05,flip: 1, op: 1, swx: 14,  swy: -13, swr: 42,  sws: .95, swop: 1 },
    sheathe: { x: 0,  y: 0,  rot: 2,  sc: .99, flip: 1, op: 1, swx: 2,   swy: -2,  swr: 86,  sws: .92, swop: 1 },
    flinch:  { x: -5, y: 2,  rot: -12,sc: .95, flip: 1, op: 1, swx: -12, swy: 2,   swr: 62,  sws: .86, swop: 1 },
    flee:    { x: -40,y: -4, rot: 14, sc: .99, flip: -1,op: 1, swx: 0,   swy: 0,   swr: 0,   sws: .86, swop: 0 },
    fleeFar: { x: -112,y: -3,rot: 19, sc: .98, flip: -1,op: 1, swx: 0,   swy: 0,   swr: 0,   sws: .86, swop: 0 },
    gone:    { x: -190,y: -2,rot: 17, sc: .96, flip: -1,op: 0, swx: 0,   swy: 0,   swr: 0,   sws: .86, swop: 0 }
  };
  const MOB_FRAMES = {
    idle:  { x: 0,   y: 0,  rot: 0,   sc: 1,    op: 1 },
    roar:  { x: -15, y: -7, rot: -5,  sc: 1.14, op: 1 },
    hit:   { x: 16,  y: 5,  rot: 12,  sc: .92,  op: 1 },
    hit2:  { x: 28,  y: 8,  rot: -16, sc: .84,  op: 1 },
    die:   { x: 34,  y: 22, rot: -78, sc: .78,  op: 0 },
    gone:  { x: 34,  y: 24, rot: -84, sc: .76,  op: 0 }
  };

  const NUM = ["x", "y", "rot", "sc", "flip", "op", "swx", "swy", "swr", "sws", "swop"];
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
    [0,    "rest",  "io"],
    [180,  "stand", "out"],
    [520,  "guard", "io"],
    [880,  "swing", "in"],
    [1000, "strike","out"],
    [1140, "guard", "out"],
    [1240, "swing", "in"],
    [1350, "strike","out"],
    [1540, "stand", "io"],
    [1740, "vict",  "out"],
    [2060, "vict",  "io"],
    [2220, "stand", "io"],
    [2360, "sheathe","io"],
    [2600, "rest",  "io"]
  ];
  const FIGHT_MOB = [
    [0, "idle"], [520, "idle"], [760, "roar", "out"], [1000, "hit", "out"],
    [1160, "roar", "io"], [1350, "hit2", "out"], [1560, "die", "io"], [1980, "gone"]
  ];

  /* ── 퇴근 도주 타임라인 (약 1.9초) ──────────────────────────────────── */
  const FLEE_MS = 1900;
  const FLEE_HERO = [
    [0,    "rest",  "io"],
    [130,  "flinch","out"],
    [340,  "flinch","io"],
    [430,  "flee",  "in"],
    [700,  "fleeFar","out"],
    [980,  "gone",  "io"],
    [1180, "gone",  "io"],
    [1340, "rest",  "io"]
  ];
  const FLEE_MOB = [
    [0, "idle"], [560, "idle"], [760, "roar", "out"], [1000, "idle", "io"]
  ];

  /* ── 4. 상태 ─────────────────────────────────────────────────────────── */
  const st = {
    host: null, stage: null, hero: null, heroImg: null, mobEl: null, sword: null,
    fx: null, chip: null, note: null, hit: null,
    sig: "", lv: 1, tier: 1, gender: "M", mobKey: "", power: 0,
    mode: "idle",                 // idle | fight | flee
    t0: 0, raf: 0,
    restSword: { x: -20, y: 2, rot: 82, sc: .9, op: 0 },
    throwLanded: false,
    throwState: null,
    timers: []
  };
  const cutCache = {};

  /* ── 5. 화면 뼈대 ────────────────────────────────────────────────────── */
  function mount() {
    if (st.host) return true;
    const host = document.getElementById("battleBanner");
    if (!host) return false;
    host.innerHTML = `
      <div class="bt-stage" id="btStage">
        <svg class="bt-sky" viewBox="0 0 360 120" preserveAspectRatio="none" aria-hidden="true" focusable="false">
          <defs>
            <radialGradient id="btGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0" stop-color="#fff7cd" stop-opacity=".95"/>
              <stop offset="1" stop-color="#fff7cd" stop-opacity="0"/>
            </radialGradient>
            <linearGradient id="btHillFar" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stop-color="#c3e8d6"/><stop offset="1" stop-color="#a9dcc2"/>
            </linearGradient>
            <linearGradient id="btHillNear" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stop-color="#a5dcb4"/><stop offset="1" stop-color="#8ccb9d"/>
            </linearGradient>
            <linearGradient id="btGround" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stop-color="#9bd6a4"/><stop offset="1" stop-color="#7ec08c"/>
            </linearGradient>
          </defs>
          <circle cx="308" cy="26" r="34" fill="url(#btGlow)"/>
          <circle cx="308" cy="26" r="9" fill="#ffecab"/>
          <path d="M-10 82 Q40 52 96 74 Q140 90 190 70 Q238 52 300 76 Q336 90 372 72 L372 122 L-10 122 Z" fill="url(#btHillFar)"/>
          <g opacity=".42" fill="#79b3c6">
            <path d="M24 84 l11 -10 11 10 v13 h-22 z"/>
            <path d="M56 87 l9 -8 9 8 v10 h-18 z"/>
          </g>
          <path d="M-10 96 Q60 78 130 92 Q200 104 268 90 Q320 80 372 94 L372 122 L-10 122 Z" fill="url(#btHillNear)"/>
          <path d="M-10 103 Q40 100 90 103 T190 103 T290 103 T372 103 L372 122 L-10 122 Z" fill="url(#btGround)"/>
          <g stroke="#6bb379" stroke-width="1.4" stroke-linecap="round" opacity=".75">
            <path d="M18 110 v-5"/><path d="M22 110 v-7"/><path d="M26 110 v-4"/>
            <path d="M120 112 v-5"/><path d="M124 112 v-7"/>
            <path d="M212 110 v-4"/><path d="M216 110 v-6"/>
            <path d="M318 112 v-5"/><path d="M322 112 v-7"/><path d="M326 112 v-4"/>
          </g>
        </svg>

        <div class="bt-actor bt-hero bt-resting" id="btHero">
          <img class="bt-hero-img" id="btHeroImg" alt="">
          <span class="bt-zzz" id="btZzz" aria-hidden="true"><i>z</i><i>z</i><i>z</i></span>
          <span class="bt-alert" id="btAlert" aria-hidden="true">!</span>
        </div>

        <div class="bt-actor bt-mob" id="btMob" style="height:46%"></div>

        <svg class="bt-sword" id="btSword" viewBox="0 0 32 88" aria-hidden="true" focusable="false">
          <g stroke-linejoin="round">
            <path d="M16 3 L22 20 L21 58 L16 65 L11 58 L10 20 Z" fill="#e6eef8" stroke="#2f3f56" stroke-width="2.2"/>
            <path d="M16 8 L19 21 L18.5 55" fill="none" stroke="#ffffff" stroke-width="1.5" opacity=".95"/>
            <path d="M8 62 Q16 57 24 61 L24 67 Q16 63 8 67 Z" fill="#f4a72c" stroke="#a9620d" stroke-width="1.8"/>
            <rect x="13.6" y="66" width="4.8" height="13" rx="2.4" fill="#7c4021" stroke="#44200c" stroke-width="1.4"/>
            <circle cx="16" cy="81" r="3.4" fill="#f4a72c" stroke="#a9620d" stroke-width="1.4"/>
          </g>
        </svg>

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
    st.sword = host.querySelector("#btSword");
    st.fx = host.querySelector("#btFx");
    st.chip = host.querySelector("#btChip");
    st.note = host.querySelector("#btNote");
    st.hit = host.querySelector("#btHit");

    applyRest();
    syncState();

    // 근로자 화면이 보일 때마다(등급·레벨이 바뀌었을 수 있다) 다시 맞춘다
    try {
      const sw = document.getElementById("screenWorker");
      if (sw) new MutationObserver(() => { if (sw.style.display !== "none") syncState(); })
        .observe(sw, { attributes: true, attributeFilter: ["style"] });
    } catch (e) { /* 관찰 실패해도 배너는 그대로 돈다 */ }
    setInterval(() => {
      if (document.visibilityState === "visible" && st.mode === "idle") syncState();
    }, 6000);
    return true;
  }

  /* ── 6. 흰 바탕 캐릭터 → 투명 PNG (room.js 와 같은 방식, 인물만 잘라 쓴다) ── */
  function cutChar(src, cb) {
    if (cutCache[src]) { cb(cutCache[src]); return; }
    const img = new Image();
    img.onload = function () {
      try {
        const W = img.naturalWidth || 256, H = img.naturalHeight || 256;
        const cv = document.createElement("canvas");
        cv.width = W; cv.height = H;
        const ctx = cv.getContext("2d");
        ctx.drawImage(img, 0, 0, W, H);
        const id = ctx.getImageData(0, 0, W, H), a = id.data;
        let lightN = 0;
        for (let p = 0; p < W * H; p++) {
          const i = p * 4;
          const mn = Math.min(a[i], a[i + 1], a[i + 2]);
          const mx = Math.max(a[i], a[i + 1], a[i + 2]);
          if (mn >= 226 && mn <= 248 && (mx - mn) <= 14) lightN++;
        }
        const cleanAll = lightN < 4000;
        for (let p = 0; p < W * H; p++) {
          const i = p * 4;
          const r = a[i], g = a[i + 1], b = a[i + 2];
          const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
          if (mn >= 246 && (mx - mn) <= 10) { a[i + 3] = 0; continue; }
          if (cleanAll && mn >= 226 && (mx - mn) <= 14) a[i + 3] = 0;
        }
        [[224, 70], [240, 150], [206, 40]].forEach(([lim, val]) => {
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
              if (x < x0) x0 = x;
              if (x > x1) x1 = x;
              if (y < y0) y0 = y;
              if (y > y1) y1 = y;
            }
          }
        }
        if (x1 < 0) { cb(null); return; }
        ctx.putImageData(id, 0, 0);
        const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
        const out = document.createElement("canvas");
        out.width = bw; out.height = bh;
        out.getContext("2d").drawImage(cv, x0, y0, bw, bh, 0, 0, bw, bh);
        const res = { url: out.toDataURL("image/png"), w: bw, h: bh };
        cutCache[src] = res;
        cb(res);
      } catch (e) { console.warn("battle cut", e); cb(null); }
    };
    img.onerror = function () { cb(null); };
    img.src = src;
  }

  /* ── 7. 그리기 ───────────────────────────────────────────────────────── */
  function myState() {
    const u = (typeof getUser === "function") ? getUser() : null;
    if (!u) return null;
    const logs = (typeof getLogs === "function" ? getLogs() : []).filter(l => dg(l.phone) === dg(u.phone));
    return { u: u, s: getCharState(logs, u) };
  }

  function paintHero(gender, tier) {
    const trySrc = (t, again) => {
      const src = charImgSrcTier(gender, tierByNo(t));
      cutChar(src, res => {
        if (!res) { if (again) trySrc(10, false); return; }
        st.heroImg.src = res.url;
        st.heroImg.dataset.gender = gender === "F" ? "F" : "M";
        st.heroImg.alt = "";
      });
    };
    trySrc(tier, true);
  }

  function paintMob(key, power) {
    const def = MOBS[key] || MOBS.slime;
    st.mobKey = key;
    st.power = power || 0;
    st.mobEl.style.height = def.h + "%";
    st.mobEl.style.left = (key === "dragon" ? "60%" : "74%");
    st.mobEl.innerHTML = def.art(st.power);
    if (key === "dragon") {
      const svg = st.mobEl.querySelector("svg");
      if (svg) svg.style.filter = "saturate(" + (1 + st.power * .5).toFixed(2) + ") brightness(" + (1 - st.power * .12).toFixed(2) + ")";
    }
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

  function syncState() {
    if (!mount()) return;
    const me = myState();
    if (!me) return;
    const tier = (me.s.shownTier || me.s.tier).tier;
    const gender = me.u.gender === "F" ? "F" : "M";
    const mob = mobFor(me.s.lv);
    const sig = tier + "|" + gender + "|" + me.s.lv + "|" + mob.key;
    if (sig === st.sig) return;
    st.sig = sig;
    st.lv = me.s.lv;
    st.tier = tier;
    st.gender = gender;
    paintHero(gender, tier);
    paintMob(mob.key, mob.power);
    if (st.mode === "idle") chip("😴 " + t("bt.rest"));
  }

  /* ── 8. 배치 ─────────────────────────────────────────────────────────── */
  function applyHero(p) {
    const flip = p.flip < 0 ? -1 : 1;
    st.hero.style.transform =
      "translate(-50%, 0) translate(" + p.x.toFixed(2) + "px, " + p.y.toFixed(2) + "px)" +
      " rotate(" + p.rot.toFixed(2) + "deg) scale(" + (p.sc * flip).toFixed(3) + ", " + p.sc.toFixed(3) + ")";
    st.hero.style.opacity = String(clamp01(p.op));
    // 던져서 바닥에 떨어진 검은 손에서 떠났다 — 전투 시작 전까지 그 자리에 그대로 둔다
    if (!st.throwLanded) applySword(p.swx, p.swy, p.swr, p.sws, p.swop);
  }
  function applyMob(p) {
    st.mobEl.style.transform =
      "translate(-50%, 0) translate(" + p.x.toFixed(2) + "px, " + p.y.toFixed(2) + "px)" +
      " rotate(" + p.rot.toFixed(2) + "deg) scale(" + p.sc.toFixed(3) + ")";
    st.mobEl.style.opacity = String(clamp01(p.op));
  }
  function applySword(x, y, rot, sc, op) {
    st.sword.style.transform =
      "translate(-50%, 0) translate(" + x.toFixed(2) + "px, " + y.toFixed(2) + "px)" +
      " rotate(" + rot.toFixed(2) + "deg) scale(" + sc.toFixed(3) + ")";
    st.sword.style.opacity = String(clamp01(op === undefined ? 1 : op));
  }
  function restFrame() {
    const s = st.restSword;
    return Object.assign({}, HERO_FRAMES.rest, { swx: s.x, swy: s.y, swr: s.rot, sws: s.sc, swop: s.op });
  }
  function applyRest() {
    st.hero.classList.add("bt-resting");
    st.hero.style.opacity = "1";
    st.mobEl.style.opacity = "1";
    const s = st.restSword;
    applySword(s.x, s.y, s.rot, s.sc, s.op);
  }
  function idleState() {
    st.mode = "idle";
    st.host.removeAttribute("data-act");
    applyRest();
    chip("😴 " + t("bt.rest"));
  }

  /* ── 9. 효과 ─────────────────────────────────────────────────────────── */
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

  /* ── 10. 던진 검 (짧은 물리: 포물선 + 한 번 튕김 + 바닥에 누움) ────────── */
  function throwSword() {
    st.throwLanded = false;
    st.throwState = {
      t: 0, x: 14, y: -6, vx: 118, vy: -240, rot: 30, spin: 640,
      landed: 0, settled: false, ground: 8
    };
  }
  function stepThrow(dt) {
    const s = st.throwState;
    if (!s) return;
    const k = dt / 1000;
    if (!s.settled) {
      s.t += dt;
      s.vy += 1150 * k;
      s.x += s.vx * k;
      s.y += s.vy * k;
      s.rot += s.spin * k;
      if (s.y >= s.ground) {
        s.y = s.ground;
        if (s.landed === 0) {
          s.landed = 1;
          s.vy = -s.vy * 0.34;
          s.vx = s.vx * 0.45;
          s.spin = 240;
          dust(stageW() * .24 + s.x, stageH() * .86 - 4);
        } else {
          s.settled = true;
          s.vx = 0;
          s.spin = 0;
          // 누운 각도(화면 기준)로 정리 — 같은 방향에서 가장 가까운 각도
          s.targetRot = 88 + 360 * Math.round((s.rot - 88) / 360);
        }
      }
    } else {
      const kk = Math.min(1, k * 5.5);
      s.rot += (s.targetRot - s.rot) * kk;
      s.y += (st.restSword.y - s.y) * kk;
    }
    applySword(s.x, s.y, s.rot, st.restSword.sc, 1);
    if (s.settled && Math.abs(s.targetRot - s.rot) < 2) {
      // 바닥에 누운 검을 대기 자세로 굳힌다 (다음 전투 때 여기서 다시 집어 든다)
      st.restSword = { x: Math.round(s.x), y: Math.round(s.y), rot: Math.round(s.rot), sc: st.restSword.sc, op: 1 };
      st.throwLanded = true;
      st.throwState = null;
      if (st.mode === "idle") applyRest();
    }
  }
  function stageW() { return st.stage ? st.stage.getBoundingClientRect().width : 360; }
  function stageH() { return st.stage ? st.stage.getBoundingClientRect().height : 104; }

  /* ── 11. 재생 ─────────────────────────────────────────────────────────── */
  function play(parsed, mode, msg) {
    if (!mount()) return false;
    syncState();
    clearTimers();
    st.throwState = null;
    st.throwLanded = false;
    done = {};
    st.msg = msg || "";
    st.mode = (mode === "퇴근") ? "flee" : "fight";
    st.t0 = 0;
    st.host.setAttribute("data-act", "1");
    st.hero.classList.remove("bt-resting");
    st.hero.style.opacity = "1";
    st.mobEl.style.opacity = "1";
    chip(st.mode === "flee" ? ("🏃 " + t("bt.flee")) : ("⚔️ " + t("bt.mob." + st.mobKey) + " Lv." + st.lv));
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
      applyMob(trackAtMob(FIGHT_MOB, e));
      fightCues(e);
      if (e >= FIGHT_MS) { idleState(); return; }
    } else {
      applyHero(trackAt(FLEE_HERO, e, restFrame));
      applyMob(trackAtMob(FLEE_MOB, e));
      fleeCues(e);
      stepThrow(dt);
      if (e >= FLEE_MS) { idleState(); return; }
    }
    st.raf = requestAnimationFrame(frame);
  }

  let done = {};
  function once(flag, fn) { if (done[flag]) return; done[flag] = 1; fn(); }

  function fightCues(e) {
    if (e > 700) once("dash", () => {
      const h = heroPoint(-2, 6);
      dust(h.x, h.y + 14);
    });
    if (e > 940) once("slash1", () => {
      const m = mobPoint(-16, -8);
      slash(m.x - 4, m.y);
    });
    if (e > 1000) once("hit1", () => {
      const m = mobPoint(-4, -4);
      flash(); shake(); sparks(m.x, m.y, 6);
      dmg(m.x, m.y - 6, "12");
    });
    if (e > 1300) once("slash2", () => {
      const m = mobPoint(-18, -4);
      slash(m.x - 6, m.y + 4);
    });
    if (e > 1350) once("hit2", () => {
      const m = mobPoint(-2, 0);
      flash(); shake(); sparks(m.x, m.y, 9);
      dmg(m.x, m.y - 4, "27");
    });
    if (e > 1740) once("win", () => {
      const h = heroPoint(0, -18);
      stars(h.x, h.y, 6);
      chip("🎉 " + t("bt.win"));
      note(st.msg || t("bt.in"), 2400);
    });
  }

  function fleeCues(e) {
    if (e > 300) once("threw", () => { throwSword(); });
    if (e > 440) once("run", () => {
      const h = heroPoint(0, 8);
      dust(h.x, h.y + 14);
    });
    if (e > 680) once("run2", () => {
      const h = heroPoint(0, 8);
      dust(h.x, h.y + 14);
    });
    if (e > 1020) once("out", () => { note(st.msg || t("bt.out"), 2200); });
  }

  function boot() {
    if (!mount()) return;
    idleState();
    done = {};
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  // 다른 곳에서 부를 수 있게
  // 확인용: 전투 자세를 원하는 시각으로 바로 그린다 (검사·스크린샷용)
  function seek(t, mode) {
    if (!mount()) return false;
    st.mode = (mode === "퇴근") ? "flee" : "fight";
    st.host.setAttribute("data-act", "1");
    st.hero.classList.remove("bt-resting");
    st.hero.style.opacity = "1";
    st.mobEl.style.opacity = "1";
    if (st.mode === "fight") {
      applyHero(trackAt(FIGHT_HERO, t, restFrame));
      applyMob(trackAtMob(FIGHT_MOB, t));
    } else {
      applyHero(trackAt(FLEE_HERO, t, restFrame));
      applyMob(trackAtMob(FLEE_MOB, t));
    }
    return true;
  }

  window.Battle = {
    play: play,
    seek: seek,
    refresh: syncState,
    bands: MOB_BANDS,
    mobs: MOBS,
    mobFor: mobFor,
    state: st,
    idle: idleState
  };
})();

# APK 배포 (출근온)

앱 안쪽은 `server.url`로 GitHub Pages(`https://kazu6700-crypto.github.io/king/`)를 그대로 불러오므로, 화면 수정은 APK를 다시 만들지 않아도 반영된다. APK를 다시 만드는 경우는 **이름·아이콘·권한·플러그인**처럼 껍데기가 바뀔 때다.

## 빌드

`.github/workflows/build-apk.yml`이 `main`에 푸시될 때마다(또는 수동 실행 시) Capacitor로 안드로이드 프로젝트를 새로 만들고 디버그 APK를 artifact로 올린다.

    gh workflow run build-apk.yml -R kazu6700-crypto/king
    gh run list -R kazu6700-crypto/king --limit 5

## 앱 이름

`capacitor.config.json`의 `appName`(`출근온`)이 `strings.xml`의 `app_name` → `AndroidManifest.xml`의 `android:label`로 들어간다. 설치 화면에 보이는 이름이 여기서 나온다.

## 아이콘

- 원본(브랜드 기준): `brand/logo_master_1024.png`(투명) · `brand/logo_master_1024_cream.png`(크림 배경)
- **안드로이드 런처용 원본: `assets/icon.png`** — 같은 그림을 크림 캔버스 안에서 **내용 지름 62.4%**로 줄여 놓은 것. 적응형 아이콘(108dp 중 가운데 66.7%만 보장)에서 링과 주황 획이 잘리지 않게 하려는 여백이다.
- `assets/splash.png`도 같은 계열(크림 바탕 + 가운데 로고).
- 빌드할 때 `npx @capacitor/assets generate --android`가 `assets/icon.png`에서 `res/mipmap-*/ic_launcher*.png`와 적응형 전경을 만든다. **`index.html`의 웹 로고를 바꿔도 APK 아이콘은 바뀌지 않는다** — 이 파일을 바꿔야 한다.
- 아이콘을 바꿀 때는 360px·48px에서 링과 주황 획이 모두 읽히는지, 원형 마스크에서 잘리지 않는지 확인한다.

## 배포 파일 이름

저장소 루트에 같은 빌드를 두 이름으로 둔다.

- `chulgeunon.apk` — 새 이름(배포용)
- `chulgeunwang.apk` — 옛 링크 호환용 복사본(같은 바이트)

## 서명

지금은 **디버그 서명**이다. 러너마다 `~/.android/debug.keystore`를 새로 만들기 때문에 **빌드마다 서명이 달라지고**, 폰에 이미 설치된 앱 위에는 설치되지 않는다(`앱이 설치되지 않음` / 서명 불일치). 그때는 기존 앱을 지우고 다시 설치해야 한다.

서명을 고정하려면 (1) keystore 파일을 base64로 만들어 저장소 비밀값 `ANDROID_DEBUG_KEYSTORE`에 넣고, (2) `build-apk.yml`의 `Build Debug APK` 앞에 아래 단계를 넣는다. keystore는 alias `androiddebugkey`, store/key 비밀번호 `android`.

    - name: Restore pinned debug keystore
      env:
        KS_B64: ${{ secrets.ANDROID_DEBUG_KEYSTORE }}
      run: |
        if [ -n "$KS_B64" ]; then
          mkdir -p "$HOME/.android"
          printf '%s' "$KS_B64" | base64 -d > "$HOME/.android/debug.keystore"
        fi

비밀값과 워크플로 편집은 저장소 소유자 계정으로 해야 한다(자동화 계정은 `workflows` 권한이 없어 이 파일을 푸시할 수 없다).

## 빌드별 서명 지문 (SHA-256)

| 날짜 | 파일 | 인증서 지문 |
| --- | --- | --- |
| 2026-12-11 (v1.3.24, 공개본) | `chulgeunwang.apk` | `FF:3A:85:7D:63:6F:27:FA:B5:18:13:66:60:86:BE:A2:85:5E:36:88:D3:B6:AC:C4:FC:7C:CB:B2:0C:7F:8B:78` |
| 2026-12-11 (v1.4.5 예비 빌드) | Actions artifact | `4B:E1:DA:53:D8:60:FE:4E:34:93:C8:14:CA:F4:9F:E8:1C:78:02:D9:08:FC:FC:76:ED:E9:35:36:1E:03:ED:4D` |
| 2026-12-11 (**공개본**, `chulgeunon.apk` = `chulgeunwang.apk`) | 커밋 `1931a2a` | `EE:7D:9B:EB:6D:04:12:16:E7:11:8B:7A:6D:B0:24:C4:7E:6D:C3:B0:65:94:D9:DD:E6:38:9D:50:89:7E:F9:D6` |
| 2026-12-13 (v1.9.8) | `chulgeunon-v28.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` |
| 2026-12-13 (v1.9.9) | `chulgeunon-v29.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (v28과 같은 고정 디버그 서명) |
| 2026-12-14 (v1.9.10) | `chulgeunon-v30.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (v28·v29와 같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.11) | `chulgeunon-v31.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.12) | `chulgeunon-v32.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.13) | `chulgeunon-v33.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.14) | `chulgeunon-v34.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.15) | `chulgeunon-v35.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.16) | `chulgeunon-v36.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.17) | `chulgeunon-v37.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-14 (v1.9.19) | `chulgeunon-v38.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | v37과 같은 고정 디버그 서명(같은 워크플로·같은 keystore) — 덮어 설치 가능 |
| 2026-12-15 (v1.9.21) | `chulgeunon-v39.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | v38과 같은 고정 디버그 서명(같은 워크플로·같은 keystore) — 덮어 설치 가능 |
| 2026-12-16 (v1.9.22) | `chulgeunon-v40.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (v28~v39와 같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-16 (v1.9.23) | `chulgeunon-v41.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (v28~v40와 같은 고정 디버그 서명 — 덮어 설치 가능) |
| 2026-12-21 (v1.9.26) | `chulgeunon-v42.apk` (= `chulgeunon.apk` = `chulgeunwang.apk`) | `EE:E6:D0:FE:3C:E9:F8:AE:09:A1:E4:34:45:FF:43:FE:07:F4:1E:4B:69:02:51:E3:66:91:6B:7E:73:64:9D:82` (v28~v41와 같은 고정 디버그 서명 — 덮어 설치 가능) |

v1.9.26 APK: sha256 `cff22272c56fbbcaacd97b9d71cdd010db4fbc332f1fdb9e5769822d2aa22a5e` (18,825,004 bytes · 웹 번들 `1.9.26-20261220-1944` · Actions run `50730349766` · 웹과 같은 v1.9.26으로 재빌드 · 사업자 3탭(오늘·캠프·정산) + 코스터비트2 + `brinbeat/` 폴더 삭제 후 첫 빌드)

v1.9.23 APK: sha256 `b2dfde2b17b0f79d91049e417d85d4d069e412f93fb4629ff85af03a02e29dd9` (18,823,452 bytes · 웹 번들 `1.9.23-20261216-0830` · Actions run `49673446532` · 설정 하단 '위험 구역' 카드 제거 · 로그아웃 옆 작은 '회원 탈퇴' 버튼 하나 · 탈퇴 안내 문구 '~입니다' 체)

v1.9.22 APK: sha256 `ee8a9ce9617964f64bf89c2093c0f6506ea1a8b9f4f77f1e9e03a682649249dd` (18,824,800 bytes · 웹 번들 `1.9.22-20261216-0800` · Actions run `49670075372` · 아바타 아래 게임 버튼을 아바타 폭(136px)에 맞춰 위로 · 앱 전체 문구 '~입니다' 체 통일)

v1.9.21 APK: sha256 `fabddf5ba54a7a522339a1c8a95a0df6af9d076cd8e9ed8f4de53b455eac5437` (18,824,846 bytes · 웹 번들 `1.9.21-20261215-2245` · Actions run `49553307303` · 직원 홈 아바타 아래 BRINBEAT 미니게임 — 하루 2판 · 점수 1/3 마일리지)

> **BRINBEAT은 APK 안에 넣지 않는다** — 앱은 `server.url`로 Pages를 그대로 불러오므로 게임 폴더는 저장소 루트에만 둔다. APK에 게임 자산을 싣지 않아도 폰에서 그대로 동작한다(오프라인이면 앱 자체가 안 뜨므로 손해가 없다). *(구 `brinbeat/` 폴더 33MB·106파일은 v1.9.26에서 삭제 — 코스터비트2로 완전 대체, 앱·게임에서 `brinbeat/` 경로 참조 0건 확인)*
>
> **v1.9.24 부터 게임 화면은 코스터비트 `coasterbeat/`** (index.html 422KB + assets 115개 48.43MB)다. 같은 이유로 APK에는 넣지 않고 저장소 루트에만 두며, 앱은 `coasterbeat/index.html` 상대경로로 연다. v1.9.24 는 웹 번들만 올린 배포라 APK는 v1.9.23 그대로다.
>
> **v1.9.25 — 게임을 코스터비트2로 교체** (같은 `coasterbeat/` 경로: index.html 447KB + assets 115개 47.72MB, mr-1~20 재녹음·새 UI, 에셋 URL 에 `?v=1.9.25` 캐시버스터). 게임 안에 출근온 호스트 규약(`brinbeat:*`)을 다시 붙였다. APK는 v1.9.23 그대로, 웹 번들만 갱신.
>
> **v1.9.26 — 사업자(관리자) 모드 3탭 단순화** (웹 번들 `1.9.26-20261220-1944`). 하단 탭을 `오늘`(기본 진입)·`캠프`·`정산` 3개로 줄이고 `홈` 탭을 없앴다(`switchAdminTab('home')` → `today` 매핑). 상단 바는 `← 뒤로` · `🏠 역할 선택` · `↻` 3버튼으로 정리하고 `⏮ 처음으로`를 뺐다. `오늘` 탭에 오늘 캠프 QR·마스터 승인 대기 배지(1건 이상일 때만)·숫자 3칸·당일 명단·엑셀 내보내기를 모았고, 오늘 캠프가 0곳일 때만 `새 캠프 만들기` CTA를 띄운다. 마스터 전용 `운영 현황`·`승인 관리`는 `⚙ 설정 → 👑 마스터 도구` 카드로 옮겼다. `📤 월 정산서 내보내기` 버튼은 `정산` 탭 대표 1개만 남겼다. 게임(코스터비트2) 파일과 `?v=1.9.25` 에셋 버전은 그대로라 APK·게임 리소스 변경은 없다.
> **AndroidManifest versionName 메모** — `cap add android` 템플릿 기본값(`versionName 1.0` / `versionCode 1`)이 그대로 들어가 v1.9.26 APK(v42)도 1.0이다(v41 이하 전부 같음). 앱 안 표기(`var BUILD`="1.9.26-20261220-1944" · `version.json` 1.9.26)와 화면 표기는 1.9.26이다. 워크플로가 `package.json` 버전을 `versionName`/`versionCode`로 넣게 하려면 `workflows` 권한 있는 저장소 소유자 계정이 `.github/workflows/build-apk.yml`을 편집해야 한다.

v1.9.19 APK: sha256 `94411082482a4b77a352618b69bd0c8d2c00033ee3eed5de8fc21b68607ebf22` (18,818,151 bytes · 웹 번들 `1.9.19-20261214-2121` · Actions run `49286696637` · 퇴근 5분 내 [출근] QR 복구 — 퇴근 취소·출근 복귀)

v1.9.17 APK: sha256 `41a3863d9e7bb6b42f6451cb36f47e937ed86d418d119776420f18a30391349d` (18,814,004 bytes · 웹 번들 `1.9.17-20261214-1252` · Actions run `49208312842` · 📖 어플 사용법 & TIP 화면(개요 4개) · 뒤로가기 한 길로 통일(안드로이드 물리·iOS 스와이프·앱 내 ←, 근무자 화면 ← 추가))

v1.9.16 APK: sha256 `ff0f17ffac7392aec07ce03b197b9bbd15b91bc103ab5cf905b8cfb5c5d338f5` (18,804,822 bytes · 웹 번들 `1.9.16-20261214-0252` · Actions run `49143687581` · 미래 '쉬는 중' 일상복 일러스트 남/여 + 메카 보스 4종(신규 3종) · 몬스터·아군 숨김)

v1.9.15 APK: sha256 `c33aa906d011796236e1f2b99104357208e9d1ed63692c553a353b53acd95d21` (18,257,175 bytes · 웹 번들 `1.9.15-20261214-0234` · Actions run `49141684046` (attempt 2) · 중세 '쉬는 중' 일러스트 남/여 반영 · 몬스터·아군 숨김)

v1.9.14 APK: sha256 `2a6905af05c3d25fd81ec80a3592ee92a906f493af73c869521755ffc9fb858f` (17,908,788 bytes · 웹 번들 `1.9.14-20261214-0218` · Actions run `49140338958` · 중세 몬스터 4종 = 기존 슬라임 + 날개 슬라임·선인장·버섯 · www/brand/battle 최초 포함)

v1.9.13 APK: sha256 `b4264666de60e0f85832f76dc5d8a7cfb3adf7882b16ce19a04a527422dd526c` (17,355,315 bytes · 웹 번들 `1.9.13-20261214-0155` · Actions run `49138269097` · 출근 테스트 2~3초 뒤 '쉬는 중'으로 풀리던 동기화 덮어쓰기 수정)

v1.9.12 APK: sha256 `5afcd6c8c7695a3159a6cfc4f820f57e83fba1409cf875a3daba168143a1d7cb` (17,352,988 bytes · 웹 번들 `1.9.12-20261214-0108` · Actions run `49134894766` · 하단 전투창 제거 · 대리 출석 차단 · 마스터 원클릭 테스트)

v1.9.11 APK: sha256 `2c753a55569d927c47a66db542aa62c74daea28520961b1719a557c3c35e8a01` (17,349,692 bytes · 웹 번들 `1.9.11-20261214-0035` · Actions run `49131242367` · 전투씬 순백 배경·몬스터 오른쪽)

v1.9.10 APK: sha256 `94f3b0553ba759a64d5c6744d69546d2fb66fdc026fbdaa355bc532ca4a136ec` (17,349,027 bytes · 웹 번들 `1.9.10-20261214-0005` · Actions run `49127244763`)

v1.9.9 APK: sha256 `302ffa9dccaaa6b65550a152bebc0a70f1e41eccb1f0916d79ad801788422a4b` (17,347,619 bytes · 웹 번들 `1.9.9-20261213-2335` · `brand/battle/*` 포함)

sha256: `8c8d228884dd3afc34e84d699872ac98f3cb54986ef9fcc1fbbeffa2527617ed` (17,339,147 bytes · 웹 번들 v1.9.8 포함)
공개본 sha256: `b2b49087405c6149e8135b174e01db4b29d714282523e08e738f6aac115290d5` (10,449,249 bytes)

# 브린비트 어플 넣는 법

이 폴더(`brinbeat/`)를 통째로 어플에 복사하면 돼요. 파일 하나로 합친 90MB 버전보다 가벼운 33MB 폴더 패키지예요. 외부 네트워크 없이 오프라인으로 돌아갑니다.

## 구성
- `index.html` — 게임 본체
- `assets/` — 음악·효과음·이미지 104개 파일 (경로 그대로 유지)

## 넣는 위치
- Capacitor: `www/brinbeat/` 아래에 복사
- WebView: 앱 assets에서 서빙되는 위치에 복사하고 `brinbeat/index.html`을 열기

## 어플이랑 연결하기
- 닫기 버튼: 어플 쪽에서 `window.BrinbeatClose` 함수를 정의하면 게임 ✕ 버튼이 그걸 호출해요. 정의 안 하면 `history.back()`으로 동작합니다.
- 안드로이드 뒤로가기: `window.BrinbeatBack()`으로 넘겨주세요 (Capacitor면 App backButton 리스너에서 호출). 연주 → 곡 선택 → 인트로 → 종료 순서로 처리돼요.
- 연주 중 어플을 백그라운드로 보내면 곡과 노트가 같은 박자에서 멈췄다가 그대로 이어집니다.

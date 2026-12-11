// CI 빌드 서명을 저장소의 고정 키(signing/debug.keystore)로 맞춘다.
// npm install 단계에서 @capacitor/android 템플릿의 app/build.gradle에 signingConfigs.debug를 덧붙이면,
// 이어지는 `npx cap add android`가 그 템플릿을 복사해 가므로 매 빌드가 같은 서명으로 나온다.
// 실패해도 빌드 자체를 막지는 않는다(서명만 예전처럼 매번 달라짐).
const fs = require('fs');
const path = require('path');

const MARK = '// [pinned-debug-signing]';
const SNIPPET = `

${MARK}
android {
    signingConfigs {
        debug {
            storeFile file("$rootDir/../signing/debug.keystore")
            storePassword "android"
            keyAlias "androiddebugkey"
            keyPassword "android"
        }
    }
}
`;

function walk(dir, out) {
  let names = [];
  try {
    names = fs.readdirSync(dir, { withFileTypes: true });
  } catch (e) {
    return out;
  }
  for (const d of names) {
    const p = path.join(dir, d.name);
    if (d.isDirectory()) walk(p, out);
    else out.push(p);
  }
  return out;
}

try {
  const base = path.join(__dirname, '..', 'node_modules', '@capacitor', 'android');
  const keystore = path.join(__dirname, '..', 'signing', 'debug.keystore');
  if (!fs.existsSync(base)) {
    console.log('[pin-debug-signing] @capacitor/android 없음 — 건너뜁니다');
    process.exit(0);
  }
  if (!fs.existsSync(keystore)) {
    console.log('[pin-debug-signing] signing/debug.keystore 없음 — 건너뜁니다');
    process.exit(0);
  }
  let patched = 0;
  for (const f of walk(base, [])) {
    if (path.basename(f) !== 'build.gradle') continue;
    const s = fs.readFileSync(f, 'utf8');
    if (!s.includes('com.android.application')) continue;
    if (s.includes(MARK)) continue;
    fs.writeFileSync(f, s + SNIPPET);
    patched++;
    console.log('[pin-debug-signing] patched ' + path.relative(process.cwd(), f));
  }
  console.log('[pin-debug-signing] patched files: ' + patched);
} catch (e) {
  console.log('[pin-debug-signing] 경고: ' + (e && e.message));
}
process.exit(0);

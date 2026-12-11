#!/usr/bin/env python3
"""CI 빌드 서명을 저장소의 고정 키(signing/debug.keystore)로 맞춘다.

`npx cap add android`는 @capacitor/cli 패키지 안의 assets/android-template.tar.gz 를 풀어
android/ 프로젝트를 만든다. 이 스크립트는 npm install(postinstall) 단계에서 그 템플릿의
app/build.gradle 에 signingConfigs.debug 를 덧붙여, 매 빌드가 같은 서명으로 나오게 한다.
실패해도 빌드는 막지 않는다(서명만 예전처럼 매번 달라짐).
"""
import io
import os
import sys
import tarfile

MARK = "// [pinned-debug-signing]"
SNIPPET = """

%s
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
""" % MARK

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(ROOT, "node_modules", "@capacitor", "cli", "assets", "android-template.tar.gz")
KEYSTORE = os.path.join(ROOT, "signing", "debug.keystore")


def log(msg):
    print("[pin-debug-signing] " + msg)


def main():
    if not os.path.exists(TEMPLATE):
        log("android-template.tar.gz 없음 — 건너뜁니다")
        return 0
    if not os.path.exists(KEYSTORE):
        log("signing/debug.keystore 없음 — 건너뜁니다")
        return 0

    with tarfile.open(TEMPLATE, "r:gz") as tf:
        members = tf.getmembers()
        data = {m.name: tf.extractfile(m).read() for m in members if m.isfile()}

    target = "app/build.gradle"
    if target not in data:
        log("템플릿에 app/build.gradle 이 없습니다 — 건너뜁니다")
        return 0
    src = data[target].decode("utf-8")
    if MARK in src:
        log("이미 패치됨 — 건너뜁니다")
        return 0
    if "com.android.application" not in src:
        log("app/build.gradle 에 com.android.application 없음 — 건너뜁니다")
        return 0
    data[target] = (src.rstrip("\n") + "\n" + SNIPPET).encode("utf-8")

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as out:
        for m in members:
            if m.isfile():
                payload = data[m.name]
                m2 = tarfile.TarInfo(m.name)
                m2.size = len(payload)
                m2.mode = m.mode
                m2.mtime = m.mtime
                m2.uid, m2.gid = m.uid, m.gid
                m2.uname, m2.gname = m.uname, m.gname
                out.addfile(m2, io.BytesIO(payload))
            elif m.isdir():
                m2 = tarfile.TarInfo(m.name)
                m2.type = tarfile.DIRTYPE
                m2.mode = m.mode
                m2.mtime = m.mtime
                m2.uid, m2.gid = m.uid, m.gid
                out.addfile(m2)
            elif m.issym():
                m2 = tarfile.TarInfo(m.name)
                m2.type = tarfile.SYMTYPE
                m2.linkname = m.linkname
                m2.mode = m.mode
                m2.mtime = m.mtime
                out.addfile(m2)

    with open(TEMPLATE, "wb") as f:
        f.write(buf.getvalue())
    log("패치 완료: " + TEMPLATE)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # pragma: no cover
        log("경고: %s" % e)
        sys.exit(0)

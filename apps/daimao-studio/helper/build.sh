#!/bin/bash
# AI品胜手柄助手：编译 → 自测 → 打包 → 签名 → 装到 ~/Applications
#   ./build.sh            编译并安装（不启动）
#   ./build.sh --open     装好后启动
#   ./build.sh --check    只编译 + 自测，不安装
set -euo pipefail
cd "$(dirname "$0")"
HERE="$(pwd)"
APP_DIR="$(cd .. && pwd)"                       # 工作台目录（server/ 在这里）：写进 Info.plist，助手靠它自动起服务
BUILD="${TMPDIR:-/tmp}/aipinsheng-helper-build"  # 中间产物不放 iCloud
APP="$HOME/Applications/AI品胜手柄助手.app"
EXE=AIPinshengHelper

mkdir -p "$BUILD"
echo "编译…"
swiftc -O -target arm64-apple-macos14 Sources/*.swift -o "$BUILD/$EXE" \
  -framework AppKit -framework IOKit -framework Carbon -framework AVFoundation \
  -framework CoreAudio -framework ServiceManagement -framework ApplicationServices
echo "自测…"
"$BUILD/$EXE" --selftest
[ "${1:-}" = "--check" ] && exit 0

# 先退出正在跑的旧助手，再换包
osascript -e 'tell application id "local.aipinsheng.helper" to quit' >/dev/null 2>&1 || true
for _ in 1 2 3 4 5 6 7 8 9 10; do pgrep -x "$EXE" >/dev/null || break; sleep 0.3; done
pkill -x "$EXE" 2>/dev/null || true

STAGE="$BUILD/AI品胜手柄助手.app"
rm -rf "$STAGE"
mkdir -p "$STAGE/Contents/MacOS"
cp "$BUILD/$EXE" "$STAGE/Contents/MacOS/$EXE"
cp Info.plist "$STAGE/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :DaimaoAppDir $APP_DIR" "$STAGE/Contents/Info.plist"
# 工作台服务端打进包里：源码在 iCloud 云盘时，助手起的 node 读不了 iCloud 里的文件（会一直卡住）
mkdir -p "$STAGE/Contents/Resources/workbench"
cp -R "$APP_DIR/server" "$APP_DIR/public" "$APP_DIR/package.json" "$STAGE/Contents/Resources/workbench/"

# 有本机签名证书就用它（重新编译后系统权限不丢）；没有就临时签名（重新编译后可能要重新勾权限）
ID="$(security find-identity -v -p codesigning 2>/dev/null | grep -E 'AI品胜手柄 Local Signing|AI KEY Local Signing' | awk '{print $2; exit}' || true)"
if [ -n "$ID" ]; then
  codesign --force --sign "$ID" --identifier local.aipinsheng.helper "$STAGE"
  echo "签名：本机证书"
else
  codesign --force --sign - --identifier local.aipinsheng.helper "$STAGE"
  echo "签名：临时签名（重新编译后系统可能要求重新勾权限）"
fi
codesign --verify "$STAGE"

mkdir -p "$HOME/Applications"
rm -rf "$APP"
ditto "$STAGE" "$APP"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" >/dev/null 2>&1 || true
echo "已安装：$APP"
[ "${1:-}" = "--open" ] && open "$APP"
exit 0

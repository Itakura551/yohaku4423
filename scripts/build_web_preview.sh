#!/usr/bin/env bash
# Web 版を「どのフォルダに置いても動く」静的サイトとして書き出す（プレビュー公開用）。
#   - 参照を相対パスにする（/assets/... → ./assets/...）
#   - _expo/ を app/ に改名（先頭が _ のパスを使えない公開先があるため）
#   - 環境音を MP3 に変換（M4A を受け付けない公開先があるため）
#   - 使っていないアイコンフォントを削除（Ionicons だけ残す）
# 出力: mobile/dist/
set -euo pipefail
cd "$(dirname "$0")/../mobile"
rm -rf dist
EXPO_OFFLINE=1 CI=1 npx expo export --platform web
cd dist
rm -f metadata.json
find assets/node_modules -name '*.ttf' ! -name 'Ionicons*' -delete
printf '%s\0' assets/assets/sounds/*.m4a | xargs -0 -P 4 -I{} sh -c \
  'ffmpeg -v error -y -i "$1" -c:a libmp3lame -b:a 128k "${1%.m4a}.mp3" && rm "$1"' _ {}
mv _expo app
BUNDLE=$(ls app/static/js/web/*.js)
sed -i 's#exports="/assets/#exports="./assets/#g; s#\(exports="./assets/assets/sounds/[^"]*\)\.m4a"#\1.mp3"#g' "$BUNDLE"
sed -i 's#src="/_expo/#src="./app/#; s#href="/favicon.ico"#href="./favicon.ico"#; s#<html lang="en">#<html lang="ja">#' index.html
sed -i 's#<noscript>[^<]*</noscript>#<noscript>このアプリを使うには JavaScript を有効にしてください。</noscript>#' index.html
sed -i 's#overflow: hidden;#overflow: hidden;\n        margin: 0;\n        background: \#000;#' index.html
echo "done: $(pwd)"

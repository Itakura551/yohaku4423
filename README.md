# Yohaku（余白）

森の映像と環境音で「余白の時間」をつくる、リラックス用アプリです。

| 版 | 場所 | 説明 |
| --- | --- | --- |
| **iPhone（Swift / SwiftUI）** | [`ios/`](ios/README.md) | ネイティブ版。Mac の Xcode で開いて実行 |
| Expo（React Native） | `mobile/` | iPhone / Android / ブラウザで動く版 |

## できること

| 操作 | 内容 |
| --- | --- |
| 起動 | 森の映像が静かにループ再生されます |
| **上にスワイプ** / タップ | 再生コントロールを表示（⏯ 再生・一時停止、⏮ ⏭ おすすめミックスの切り替え） |
| **下にスワイプ** | サウンドミキサー。60 種類の音をタップで重ね、音量を個別に調整。「ノイズ」「癒し」「自然」「くらし」などのタブで絞り込み |
| 🔍 | サウンドを検索（「あめ」「うみ」「coffee」なども可） |
| 🕐 | タイマー：タイマー / 集中 / おやすみ / アラーム（仮眠） |
| ☰ | ミックス一覧（お気に入り＋おすすめ 16 種） |
| ♡ | 今鳴らしているミックスをお気に入りに保存 |

- 環境音はバックグラウンドでも鳴り続けます（画面を消しても OK）。
- PC のブラウザでは、マウスホイール・↑↓キー・Esc・スペースでも操作できます。

## 起動方法（Expo 版をスマホで試す）

Swift 版の動かし方は [ios/README.md](ios/README.md) を見てください。


1. スマホに **Expo Go** をインストール（App Store / Google Play）
2. PC で:
   ```sh
   cd mobile
   npm install
   npx expo start
   ```
3. 表示された QR コードを、iPhone はカメラ、Android は Expo Go で読み取る

ブラウザで試す場合は `npx expo start --web`。
どこに置いても動く静的サイトとして書き出すには `scripts/build_web_preview.sh`（出力は `mobile/dist/`）。

> Expo SDK 58 に更新済みです（最新の Expo Go で開けます）。

## 構成

```
mobile/
  App.js                    画面全体（映像・ジェスチャー・操作 UI）
  src/sounds.js             サウンド一覧・おすすめミックス
  src/useMixer.js           ミキサー（複数の音の再生・音量・フェード）
  src/useTimer.js           タイマー（4 モード）
  src/useFavorites.js       お気に入り（端末内に保存）
  src/audio/engine.js       音声エンジン（iOS / Android: expo-audio）
  src/audio/engine.web.js   音声エンジン（Web: Web Audio API）
  src/components/           サウンドミキサー・タイマー・ミックス一覧など
  assets/videos/kesiki.mp4  背景映像（1080×1920、20 秒の継ぎ目なしループ）
  assets/sounds/*.m4a       環境音（下記スクリプトで合成）
scripts/generate_sounds.py  環境音ジェネレーター
ios/                        iPhone 版（Swift / SwiftUI）→ ios/README.md
```

### 音の一覧

| 種類 | 音 |
| --- | --- |
| ノイズ（6） | ホワイトノイズ・ピンクノイズ・ブラウンノイズ・グリーンノイズ・ディープノイズ・ゆらぎノイズ |
| 癒し（18） | 風鈴・シンギングボウル・瞑想・夢ごこち・宇宙・オーロラ・クリスタル・水琴窟・お寺の鐘・お琴・ゆめピアノ・オルゴール・カリンバ・呼吸・心臓の音・胎内音・バイノーラル・クジラの歌 |
| 自然（23） | 雨・焚き火・波・森の音・風・鳥の声・雷・小川・滝・雨だれ・テントの雨・葉ずれ・秋の虫・ひぐらし・カエル・夜の森・水の中・クジラの歌・洞窟のしずく・ししおどし・港・吹雪・雪の足音 |
| くらし（14） | カフェ・電車・飛行機・夜のドライブ・扇風機・洗濯機・時計・猫のゴロゴロ・お鍋コトコト・タイピング・えんぴつ・本をめくる・レコード・遠くの花火 |

（バイノーラルは左右で少し高さの違う音を流すので、イヤホンで聴いてください）

### 環境音を作り直す

環境音は外部素材を使わず、`scripts/generate_sounds.py` で一から合成しています（著作権の心配なし）。
音色を変えたいときはスクリプトを編集して:

```sh
python3 -m venv .venv && .venv/bin/pip install numpy scipy   # 初回のみ
.venv/bin/python scripts/generate_sounds.py          # 全部
.venv/bin/python scripts/generate_sounds.py rain     # 雨だけ
```

（ffmpeg が必要です。できた m4a は Swift 版の `ios/Yohaku/Resources/Sounds/` にも自動でコピーされます）

---

# 運用ガイド（バックアップ・復元）


現在のデザインを安全にバックアップ・復元するための運用ガイドです。

## 1. GitHub バックアップ
- 初回設定は完了済み。`origin` は `https://github.com/Itakura551/yohaku4423.git`。
- 非対話プッシュ:
  ```sh
  export GITHUB_TOKEN=<repo権限のPersonal Access Token>
  REPO_URL=https://github.com/Itakura551/yohaku4423.git ./scripts/github_backup.sh
  ```
- 通常の更新:
  ```sh
  git add -A && git commit -m "update" && git push
  ```

## 2. デザインのセーブポイント（タグ）
- 作成とプッシュ（ワンコマンド）:
  ```sh
  ./scripts/create_design_tag.sh
  ```
- 手動で作成:
  ```sh
  git tag -a "design-save-$(date +%Y%m%d-%H%M%S)" -m "Design savepoint"
  git push --tags
  ```
- 戻す（閲覧用）:
  ```sh
  git checkout tags/<タグ名>
  ```
- 戻す（完全復元）:
  ```sh
  git reset --hard <タグ名>
  git push -f
  ```
  注意: 走行中のExpoは止めてから実施してください。

## 3. 自動リリース（タグ連動）
- タグをプッシュすると、GitHub Actions が自動でリリースを作成します（有効化が必要、下記参照）。
- リリースには以下のZIPが添付されます:
  - `yohaku-mobile.zip`（`mobile` ディレクトリ、`node_modules/.expo/.cache` を除外）
  - `yohaku-root.zip`（ルート一式、`.git` や `snapshots/*.tar.gz` を除外）

## 4. 大容量ファイルの扱い
- `mobile/assets/videos/kesiki.mp4` は Git LFS で管理しています（現在は約 9MB に圧縮済み。元の 73MB 版は LFS の履歴に残っています）。
- 環境音（`mobile/assets/sounds/*.m4a`、各 1MB 前後）は通常の Git で管理しています。

## 5. スナップショット（ローカル）
- ローカルの圧縮スナップショット作成例:
  ```sh
  mkdir -p snapshots && SNAP_NAME="design-$(date +%Y%m%d-%H%M%S)" && tar -czf "snapshots/$SNAP_NAME.tar.gz" mobile
  ```
- 復元:
  ```sh
  mv mobile "mobile_backup_$(date +%Y%m%d-%H%M%S)"
  LATEST=$(ls -t snapshots/design-*.tar.gz | head -n 1)
  tar -xzf "$LATEST" -C .
  ```

## 6. Actions の有効化（ワークフロー）
- セキュリティ仕様により、Actions ワークフロー（`.github/workflows/*.yml`）を追加・更新するには、以下のいずれかが必要です:
  - クラシックPAT: `repo` に加えて `workflow` スコープを付与
  - ファイングレインPAT: 該当リポジトリに対し「Actions: Read and write」を許可
- 有効化手順:
  1) 上記スコープ/許可を満たすトークンを用意
  2) ファイルを本番配置:
     ```sh
     mv .github/release-on-tag.yml.example .github/workflows/release-on-tag.yml
     git add -A && git commit -m "ci: enable release-on-tag workflow" && git push
     ```
  3) 以降はタグをプッシュすると自動でリリースが作成されます

備考: 現状は `.github/release-on-tag.yml.example` として同梱しています。トークンの権限が整い次第、上記手順で `.github/workflows/` に移動してください。

## 7. Git LFS 導入と運用
- 目的: 大容量動画（`.mp4`）を Git LFS で管理し、通常の `git push` で安全に扱います。
- トラッキング設定（済）: リポジトリ直下の `.gitattributes` に以下を追加済み。
  ```gitattributes
  mobile/assets/videos/*.mp4 filter=lfs diff=lfs merge=lfs -text
  ```
- インストール（macOS/Apple Silicon）:
  - Homebrew がある場合:
    ```sh
    brew install git-lfs
    ```
  - Homebrew が無い場合: GitHub Releases から PKG をダウンロードしてインストール。
    - 最新版: https://github.com/git-lfs/git-lfs/releases/latest
    - 例（arm64）: `git-lfs-darwin-arm64-<version>.pkg`
- 初期化（必須・一度だけ）:
  ```sh
  git lfs install
  ```
- 動作確認:
  ```sh
  git lfs version
  git lfs status
  ```
- 既存動画のLFS化（安全策）:
  - 対象ファイルを再追加してコミット:
    ```sh
    git add mobile/assets/videos/kesiki.mp4
    git commit -m "lfs: convert kesiki.mp4"
    git push
    ```
  - 履歴までLFSへ移行する場合（高度・要合意）:
    ```sh
    git lfs migrate import --include="mobile/assets/videos/*.mp4"
    ```
    注意: 履歴を書き換えるため、共同作業者との調整と強制プッシュが必要です。
- 今後の運用:
  - 新規動画は `mobile/assets/videos/` に配置し、通常通り `git add/commit/push` でOK（`.mp4`は自動でLFS対象）。
  - GitHubへのプッシュは既存の `GITHUB_TOKEN` で問題ありません（LFSオブジェクトも同時にアップロードされます）。
# Yohaku — iPhone アプリ（Swift / SwiftUI）

Expo 版（`mobile/`）と同じ見た目・操作を、iPhone 専用のネイティブアプリとして作り直したものです。

## Mac で動かす

必要なもの：Mac、**Xcode 16 以降**（最新の Xcode を推奨）、Git LFS

1. リポジトリを取得し、背景映像（Git LFS）も取り込む
   ```sh
   git clone https://github.com/Itakura551/yohaku4423.git
   cd yohaku4423
   git checkout claude/ecstatic-pascal-892n37
   git lfs install && git lfs pull
   ```
   > `git lfs` がないと映像が中身のないファイルになり、背景が暗いグラデーションになります（`brew install git-lfs`）。
2. `ios/Yohaku.xcodeproj` をダブルクリックして Xcode で開く
3. 左のナビゲータで **Yohaku**（青いアイコン）→ TARGETS の **Yohaku** →
   **Signing & Capabilities** → **Team** で自分の Apple ID を選ぶ
   - 「Bundle Identifier が使えない」と出たら `com.itakura551.yohaku` を別の名前に変える
4. 上部の実行先で iPhone シミュレーターか、USB でつないだ iPhone を選んで **⌘R**
   - 実機の場合、初回は iPhone の「設定 → プライバシーとセキュリティ → デベロッパモード」をオンにする

> このコードは Mac のない環境で書いたため、まだ Xcode でビルドしていません。
> エラーが出たら、Xcode の赤いエラー表示（Issue navigator：⌘5）の内容をそのまま貼ってください。

## 操作（Expo 版と同じ）

| 操作 | 内容 |
| --- | --- |
| **上にスワイプ** / タップ | 再生コントロール（⏯、⏮ ⏭ でおすすめミックスを切り替え） |
| **下にスワイプ** | サウンドミキサー（9 種類の環境音を重ねて、音量を個別に調整） |
| 🔍 / 🕐 / ☰ / ♡ | 検索 / タイマー（タイマー・集中・おやすみ・アラーム）/ ミックス一覧 / お気に入り |
| 右上のバッジ | 再生中のサウンド・タイマー残り時間（タップで開く） |

## Swift 版で良くなったところ

- **継ぎ目のないループ**：音源を 1 周分まるごとメモリに展開し、`AVAudioEngine` でループ再生
- **音量がなめらか**：スライダーやフェードの音量変化を毎フレーム補間（プツッという音が出ない）
- **電話・イヤホン対応**：電話がかかってきたら止まり、終わると再開。イヤホンを抜くと一時停止
- **タイマー終了の通知**：アプリを閉じていても、集中・アラームの終了を通知でお知らせ（おやすみは通知しない）
- 何も鳴っていないときは音声エンジンを止めて電池を節約
- 背景映像は `AVPlayerLooper` でループ、画面の自動ロックは普通に働きます

## 構成

```
ios/
  Yohaku.xcodeproj           Xcode プロジェクト（Yohaku/ フォルダの中身は自動で取り込まれる）
  Yohaku-Info.plist          バックグラウンド再生・起動画面の設定
  Yohaku/
    App/                     アプリの入口・タイマー通知
    Model/                   サウンド一覧・ミキサー・タイマー・お気に入り（画面に依存しない）
    Audio/AmbientEngine.swift  音声エンジン（AVAudioEngine）
    Views/                   ホーム・操作ボタン・サウンドミキサー・タイマー・ミックス一覧
    Resources/               環境音（m4a）・背景映像（mp4, Git LFS）
    Assets.xcassets          アプリアイコン・色
```

- 対応：iOS 17 以降、iPhone（縦向き）
- 新しいファイルを `Yohaku/` に入れると、Xcode が自動でプロジェクトに加えます
- 環境音を作り直したら（`scripts/generate_sounds.py`）、`mobile/assets/sounds/*.m4a` を
  `ios/Yohaku/Resources/Sounds/` にもコピーしてください

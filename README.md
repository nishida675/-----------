# ショート動画作成ツール（無料構成・P0）

トレンド題材をもとに claude.ai で台本を書き、**ナレーション音声 → 素材取得 → 字幕付き動画合成**を自動化するツール。
有料APIは使いません（YouTube/Pexels/Pixabay の無料キーのみ）。

## P0でできること

台本ファイル(.md)を1つ渡すと、縦型9:16・日本語字幕入りのショート動画(mp4)と投稿用テキストを書き出します。

```
台本(.md) → ③取り込み → ④ナレーション(VOICEVOX)+素材(Pexels/Pixabay) → ⑤FFmpeg合成 → ⑥output/へ出力
```

## セットアップ

### 1. 必要なソフト
- **Python 3.11+**（確認済: 3.12）
- **FFmpeg**（確認済: `C:\ffmpeg\bin`）
- **VOICEVOX**（★要インストール）… 日本語ナレーション用
  - https://voicevox.hiroshiba.jp/ からダウンロードして起動
  - 起動すると `http://127.0.0.1:50021` でエンジンが立ち上がる

### 2. Python依存のインストール
```powershell
python -m pip install -r requirements.txt
```

### 3. APIキー（.env）
`.env` に以下を設定済み：
- `YOUTUBE_API_KEY`（必須・無料）… P1のトレンド取得で使用
- `PEXELS_API_KEY` / `PIXABAY_API_KEY`（任意・無料）… 素材取得

## 使い方（P0）

1. **VOICEVOX を起動**しておく。
2. claude.ai で台本を作る（`input/scripts/_prompt.md` のプロンプトを貼って題材を書く）。
3. 出力された台本を `input/scripts/<好きな名前>.md` に保存（書式は `_template.md`）。
4. 実行：

```powershell
python -m src.make input/scripts/sample.md
```

5. `output/ready/<台本名>/` に以下が出力される：
   - `video.mp4` … 完成動画（これをYouTube/TikTokへ手動アップロード）
   - `thumbnail.jpg`
   - `youtube.txt` / `tiktok.txt` … タイトル・説明文・ハッシュタグ
   - `meta.json` … 尺・素材ライセンス・AI開示ラベルの要否

> アップロード時は **AI生成コンテンツの開示ラベル**を設定してください（各テキストにリマインドあり）。

## ディレクトリ

```
input/scripts/   台本（_template.md / _prompt.md / 自分の台本.md）
src/             実装（stages/ = 各工程、clients/ = API連携）
config/          settings.yaml / ng_words.txt
storage/         中間ファイル（音声・素材・動画）
output/          完成パッケージ（ready/ review/）
```

## 設定の調整（config/settings.yaml）
- `tts.speaker_id` … VOICEVOXの話者（声）を変更
- `subtitle.font_size` / `margin_v` … 字幕の大きさ・位置
- `assets.provider_priority` … 素材の検索元の優先順位

## トレンド調査（P1）

題材を自分で探さなくても、ツールが「今伸びているネタ」を収集してスコア順に提示します。

```powershell
python -m src.trends_cli
```

出力：
- `output/topics/topics.md` … 人が読む候補一覧（**ここから題材を選ぶ**）
- `output/topics/topics.json` … 機械可読

スコアは「急上昇度・検索量・勢い・競合の少なさ」の数値だけで算出（AI不使用＝無料）。
気に入ったキーワードを決めたら、`input/scripts/_prompt.md` を使って claude.ai に台本を頼み、
`python -m src.make ...` で動画化します。

### ★ 初回だけ: YouTube Data API v3 の有効化が必要
`python -m src.trends_cli` で「候補が0件」「403 Forbidden / API_KEY_SERVICE_BLOCKED」が出る場合、
Google Cloud で API が**有効化されていない**のが原因です（キー自体は有効）。

1. https://console.cloud.google.com/apis/library/youtube.googleapis.com を開く
2. `.env` の `YOUTUBE_API_KEY` を作ったプロジェクトを選ぶ
3. 「有効にする（Enable）」をクリック
4. 数分待ってから再実行

> ソースの主軸は YouTube です。Google Trends(pytrends) は補助で、取得できない環境では自動でスキップします。

## 今後（設計書 9章）
- **P2〜**: claude.ai台本運用の整備、品質ゲート、半自動化

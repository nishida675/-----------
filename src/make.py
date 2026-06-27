"""P0 オーケストレーター: 台本ファイル1つ → 動画1本を書き出す。

使い方:
    python -m src.make input/scripts/sample.md

処理の流れ:
    ③ Script Importer → ④ Asset Builder → ⑤ Render Engine → ⑥ Packager
"""
from __future__ import annotations

import sys
from pathlib import Path

from src.config import STORAGE_DIR, ensure_dirs
from src.stages import asset_builder, packager, render_engine, script_importer


def run(script_path: str) -> None:
    ensure_dirs()

    print(f"[1/4] 台本を取り込み: {script_path}")
    script = script_importer.import_from_file(script_path)
    print(f"      タイトル: {script.title} / シーン数: {len(script.scenes)} / 想定尺: {script.estimated_duration_sec}秒")

    print("[2/4] 素材生成（ナレーション + 映像素材）...")
    bundle = asset_builder.build(script)
    print(f"      実尺: {bundle.total_duration_sec}秒")

    print("[3/4] 動画合成（FFmpeg）...")
    video_out = STORAGE_DIR / "videos" / f"{script.topic_id}.mp4"
    render_engine.render(bundle, video_out)
    thumb_out = STORAGE_DIR / "videos" / f"{script.topic_id}_thumb.jpg"
    render_engine.make_thumbnail(video_out, thumb_out)

    print("[4/4] 出力パッケージ作成...")
    dest = packager.export(script, bundle, video_out, thumb_out, ready=True)

    print("\n✅ 完成しました。")
    print(f"   動画 : {dest / 'video.mp4'}")
    print(f"   一式 : {dest}")


def main() -> None:
    if len(sys.argv) < 2:
        print("使い方: python -m src.make <台本ファイル.md>")
        print("例    : python -m src.make input/scripts/sample.md")
        sys.exit(1)
    path = sys.argv[1]
    if not Path(path).exists():
        print(f"台本ファイルが見つかりません: {path}")
        sys.exit(1)
    run(path)


if __name__ == "__main__":
    main()

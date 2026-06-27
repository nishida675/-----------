"""完成動画と投稿用メタデータを output/ に書き出す（投稿は手動）。"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from src.config import OUTPUT_DIR
from src.models import AssetBundle, Script


def _hashtags_line(script: Script, platform: str) -> str:
    tags = list(script.hashtags)
    if platform == "youtube" and not any(t.lower() == "#shorts" for t in tags):
        tags.append("#Shorts")
    return " ".join(tags)


def _youtube_text(script: Script) -> str:
    return (
        f"{script.title}\n\n"
        f"{script.description}\n\n"
        f"{_hashtags_line(script, 'youtube')}\n\n"
        "※ AI生成コンテンツです（アップロード時に「変更されたコンテンツ/合成」の開示設定を行ってください）。"
    )


def _tiktok_text(script: Script) -> str:
    return (
        f"{script.description}\n"
        f"{_hashtags_line(script, 'tiktok')}\n\n"
        "※ AI生成コンテンツです（投稿時にAIラベルを設定してください）。"
    )


def export(
    script: Script,
    bundle: AssetBundle,
    video_path: str | Path,
    thumbnail_path: str | Path,
    ready: bool = True,
) -> Path:
    """成果物一式を output/ready|review/<topic_id>/ に配置する。"""
    bucket = "ready" if ready else "review"
    dest = OUTPUT_DIR / bucket / script.topic_id
    dest.mkdir(parents=True, exist_ok=True)

    shutil.copy2(video_path, dest / "video.mp4")
    if Path(thumbnail_path).exists():
        shutil.copy2(thumbnail_path, dest / "thumbnail.jpg")

    (dest / "youtube.txt").write_text(_youtube_text(script), encoding="utf-8")
    (dest / "tiktok.txt").write_text(_tiktok_text(script), encoding="utf-8")

    meta = {
        "topic_id": script.topic_id,
        "title": script.title,
        "language": script.language,
        "duration_sec": bundle.total_duration_sec,
        "scene_count": len(bundle.scenes),
        "ai_disclosure_required": True,
        "script_source": script.source,
        "assets": [
            {"scene_id": s.scene_id, "license": s.license_note, "is_video": s.visual_is_video}
            for s in bundle.scenes
        ],
    }
    (dest / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return dest

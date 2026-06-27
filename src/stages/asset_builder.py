"""台本(Script)から素材一式(AssetBundle)を用意する。

- ナレーション: VOICEVOX で各シーンを音声化（実尺を測定）
- 映像: Pexels/Pixabay から visual_query で取得（無ければ単色フォールバック）
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from src.clients import stock, voicevox
from src.config import STORAGE_DIR, settings
from src.models import AssetBundle, SceneAsset, Script


def _fallback_visual(out_base: Path) -> Path:
    """素材が取れなかった時用の単色背景画像を生成する。"""
    out = out_base.with_suffix(".png")
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "color=c=0x202830:s=1080x1920", "-frames:v", "1", str(out),
    ]
    subprocess.run(cmd, capture_output=True, text=True)
    return out


def build(script: Script) -> AssetBundle:
    if not voicevox.is_available():
        raise RuntimeError(
            "VOICEVOX エンジンに接続できません。VOICEVOXアプリを起動してから再実行してください "
            f"(URL: 設定の tts.url / .env の VOICEVOX_URL)。"
        )

    audio_dir = STORAGE_DIR / "audio" / script.topic_id
    asset_dir = STORAGE_DIR / "assets" / script.topic_id

    scene_assets: list[SceneAsset] = []
    for scene in script.scenes:
        # 1) ナレーション
        wav = audio_dir / f"scene_{scene.id:02d}.wav"
        voicevox.synthesize(scene.narration, wav)
        dur = voicevox.wav_duration_sec(wav)

        # 2) 映像素材
        query = scene.visual_query or script.title
        out_base = asset_dir / f"scene_{scene.id:02d}"
        res = stock.fetch(query, out_base)
        if res is None:
            visual_path = _fallback_visual(out_base)
            is_video = False
            note = "fallback solid color"
        else:
            visual_path = res.path
            is_video = res.is_video
            note = res.license_note

        scene_assets.append(
            SceneAsset(
                scene_id=scene.id,
                audio_path=str(wav),
                audio_duration_sec=round(dur, 3),
                visual_path=str(visual_path),
                visual_is_video=is_video,
                subtitle_text=scene.subtitle_text(),
                license_note=note,
            )
        )

    bgm_cfg = settings().get("bgm", {})
    bgm_path = bgm_cfg.get("path") if bgm_cfg.get("enabled") else None

    return AssetBundle(
        topic_id=script.topic_id,
        title=script.title,
        scenes=scene_assets,
        bgm_path=bgm_path or None,
    )

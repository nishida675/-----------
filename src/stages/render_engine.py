"""FFmpeg を使った動画合成（Render Engine）。

各シーンを 1080x1920 の中間mp4にレンダリング（背景の拡大クロップ + ナレーション音声 +
字幕の焼き込み）してから連結する。FFmpeg 本体が PATH にある前提。
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from src.config import settings
from src.models import AssetBundle, SceneAsset

FONT_FILE = r"C:\Windows\Fonts\YuGothB.ttc"


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(
            "FFmpeg失敗:\n  cmd: " + " ".join(cmd) + "\n  stderr:\n" + (proc.stderr or "")[-2000:]
        )


def _ff_path(p: str | Path) -> str:
    """Windowsパスを ffmpeg フィルタ用にエスケープ（ドライブのコロン等）。"""
    s = str(Path(p).resolve()).replace("\\", "/")
    return s.replace(":", "\\:")


def _drawtext(text_path: Path, sub_cfg: dict) -> str:
    font = _ff_path(FONT_FILE)
    tf = _ff_path(text_path)
    size = sub_cfg.get("font_size", 64)
    outline = sub_cfg.get("outline", 4)
    # 字幕の縦位置: 画面高さに対する割合(0=上, 0.5=中央, 1=下)で字幕の中心を置く。
    y_ratio = sub_cfg.get("y_ratio", 0.6)
    return (
        f"drawtext=fontfile='{font}':textfile='{tf}'"
        f":fontcolor=white:fontsize={size}:borderw={outline}:bordercolor=black@1.0"
        f":box=0:x=(w-text_w)/2:y=(h*{y_ratio})-(text_h/2):line_spacing=12"
    )


def _render_scene(scene: SceneAsset, work_dir: Path, video_cfg: dict, sub_cfg: dict) -> Path:
    w = video_cfg.get("width", 1080)
    h = video_cfg.get("height", 1920)
    fps = video_cfg.get("fps", 30)
    dur = max(scene.audio_duration_sec, 0.5)
    out = work_dir / f"scene_{scene.scene_id:02d}.mp4"

    # 背景: 拡大して中央クロップ → 9:16
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,"
        f"crop={w}:{h},setsar=1,fps={fps}"
    )
    # 字幕
    sub_text = scene.subtitle_text.strip()
    if sub_text:
        text_file = work_dir / f"sub_{scene.scene_id:02d}.txt"
        text_file.write_text(sub_text, encoding="utf-8")
        vf += "," + _drawtext(text_file, sub_cfg)

    if scene.visual_is_video:
        in_args = ["-stream_loop", "-1", "-i", str(scene.visual_path)]
    else:
        in_args = ["-loop", "1", "-i", str(scene.visual_path)]

    cmd = [
        "ffmpeg", "-y",
        *in_args,
        "-i", str(scene.audio_path),
        "-t", f"{dur:.3f}",
        "-filter_complex", f"[0:v]{vf}[v]",
        "-map", "[v]", "-map", "1:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
        "-c:a", "aac", "-ar", "44100", "-ac", "2",
        "-shortest",
        str(out),
    ]
    _run(cmd)
    return out


def render(bundle: AssetBundle, out_path: str | Path) -> Path:
    """AssetBundle から最終動画を書き出す。"""
    cfg = settings()
    video_cfg = cfg.get("video", {})
    sub_cfg = cfg.get("subtitle", {})

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        scene_files = [
            _render_scene(s, work, video_cfg, sub_cfg) for s in bundle.scenes
        ]

        # 連結リスト
        list_file = work / "list.txt"
        list_file.write_text(
            "".join(f"file '{p.as_posix()}'\n" for p in scene_files),
            encoding="utf-8",
        )

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            str(out_path),
        ]
        _run(cmd)

    return out_path


def make_thumbnail(video_path: str | Path, out_path: str | Path, at_sec: float = 1.0) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-ss", f"{at_sec:.2f}", "-i", str(video_path),
        "-vframes", "1", "-q:v", "2", str(out_path),
    ]
    _run(cmd)
    return out_path

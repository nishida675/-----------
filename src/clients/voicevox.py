"""VOICEVOX（ローカル無料TTS）クライアント。

VOICEVOX エンジン（既定 http://127.0.0.1:50021）が起動している必要がある。
audio_query → synthesis の2段でwavを生成する。
"""
from __future__ import annotations

import wave
from pathlib import Path

import requests

from src.config import env, settings


class VoicevoxError(Exception):
    pass


def _base_url() -> str:
    return env("VOICEVOX_URL") or settings().get("tts", {}).get(
        "url", "http://127.0.0.1:50021"
    )


def is_available(timeout: float = 3.0) -> bool:
    """エンジンが起動しているか確認。"""
    try:
        r = requests.get(f"{_base_url()}/version", timeout=timeout)
        return r.status_code == 200
    except requests.RequestException:
        return False


def synthesize(text: str, out_path: str | Path, speaker: int | None = None) -> Path:
    """テキストを音声合成して wav を書き出し、パスを返す。"""
    tts_cfg = settings().get("tts", {})
    speaker = speaker if speaker is not None else tts_cfg.get("speaker_id", 3)
    base = _base_url()

    # 1) audio_query
    try:
        q = requests.post(
            f"{base}/audio_query",
            params={"text": text, "speaker": speaker},
            timeout=30,
        )
        q.raise_for_status()
        query = q.json()
    except requests.RequestException as e:
        raise VoicevoxError(f"audio_query 失敗: {e}") from e

    # 話速・ピッチ調整
    query["speedScale"] = tts_cfg.get("speed_scale", 1.0)
    query["pitchScale"] = tts_cfg.get("pitch_scale", 0.0)

    # 2) synthesis
    try:
        s = requests.post(
            f"{base}/synthesis",
            params={"speaker": speaker},
            json=query,
            timeout=60,
        )
        s.raise_for_status()
    except requests.RequestException as e:
        raise VoicevoxError(f"synthesis 失敗: {e}") from e

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(s.content)
    return out_path


def wav_duration_sec(path: str | Path) -> float:
    """wavの再生時間（秒）を返す。"""
    with wave.open(str(path), "rb") as w:
        frames = w.getnframes()
        rate = w.getframerate()
        return frames / float(rate) if rate else 0.0

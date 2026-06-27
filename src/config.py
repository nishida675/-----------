"""設定の読み込み（.env と config/settings.yaml）。"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

# プロジェクトルート = このファイルの2つ上（src/config.py → ルート）
ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")


@lru_cache(maxsize=1)
def settings() -> dict:
    """config/settings.yaml を辞書で返す（1回だけ読み込み）。"""
    path = ROOT / "config" / "settings.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def env(key: str, default: str | None = None) -> str | None:
    """環境変数を取得。"""
    return os.getenv(key, default)


# よく使うパス
INPUT_DIR = ROOT / "input"
SCRIPTS_DIR = INPUT_DIR / "scripts"
STORAGE_DIR = ROOT / "storage"
OUTPUT_DIR = ROOT / "output"


def ensure_dirs() -> None:
    """必要なディレクトリを作成する。"""
    for d in (
        SCRIPTS_DIR,
        STORAGE_DIR / "audio",
        STORAGE_DIR / "assets",
        STORAGE_DIR / "videos",
        OUTPUT_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)

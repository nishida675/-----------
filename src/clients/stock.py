"""ストック素材（Pexels / Pixabay）の検索・ダウンロード。

縦型(portrait)の動画を優先し、見つからなければ画像にフォールバックする。
両プロバイダのキーは任意。あるものだけ使う。
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import requests

from src.config import env, settings


@dataclass
class StockResult:
    path: Path
    is_video: bool
    license_note: str


def _download(url: str, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(out_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 16):
                f.write(chunk)
    return out_path


# ----------------------------- Pexels -----------------------------

def _pexels_video(query: str, out_base: Path) -> StockResult | None:
    key = env("PEXELS_API_KEY")
    if not key:
        return None
    headers = {"Authorization": key}
    try:
        r = requests.get(
            "https://api.pexels.com/videos/search",
            headers=headers,
            params={"query": query, "orientation": "portrait", "per_page": 5},
            timeout=30,
        )
        r.raise_for_status()
        videos = r.json().get("videos", [])
    except requests.RequestException:
        return None
    for v in videos:
        files = sorted(
            v.get("video_files", []),
            key=lambda f: (f.get("height") or 0),
            reverse=True,
        )
        # 縦型でHD程度のものを選ぶ
        for f in files:
            w, h = f.get("width") or 0, f.get("height") or 0
            if h >= w and h >= 1000 and f.get("link"):
                path = _download(f["link"], out_base.with_suffix(".mp4"))
                note = f"Pexels video by {v.get('user', {}).get('name', '?')} ({v.get('url')})"
                return StockResult(path=path, is_video=True, license_note=note)
    return None


def _pexels_photo(query: str, out_base: Path) -> StockResult | None:
    key = env("PEXELS_API_KEY")
    if not key:
        return None
    headers = {"Authorization": key}
    try:
        r = requests.get(
            "https://api.pexels.com/v1/search",
            headers=headers,
            params={"query": query, "orientation": "portrait", "per_page": 5},
            timeout=30,
        )
        r.raise_for_status()
        photos = r.json().get("photos", [])
    except requests.RequestException:
        return None
    for p in photos:
        src = p.get("src", {})
        url = src.get("portrait") or src.get("large2x") or src.get("original")
        if url:
            path = _download(url, out_base.with_suffix(".jpg"))
            note = f"Pexels photo by {p.get('photographer', '?')} ({p.get('url')})"
            return StockResult(path=path, is_video=False, license_note=note)
    return None


# ----------------------------- Pixabay -----------------------------

def _pixabay_video(query: str, out_base: Path) -> StockResult | None:
    key = env("PIXABAY_API_KEY")
    if not key:
        return None
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": key, "q": query, "per_page": 5},
            timeout=30,
        )
        r.raise_for_status()
        hits = r.json().get("hits", [])
    except requests.RequestException:
        return None
    for h in hits:
        videos = h.get("videos", {})
        # large→medium の順、縦横は問わず（後段でクロップ）
        for size in ("large", "medium", "small"):
            v = videos.get(size, {})
            if v.get("url"):
                path = _download(v["url"], out_base.with_suffix(".mp4"))
                note = f"Pixabay video by {h.get('user', '?')} (id={h.get('id')})"
                return StockResult(path=path, is_video=True, license_note=note)
    return None


def _pixabay_photo(query: str, out_base: Path) -> StockResult | None:
    key = env("PIXABAY_API_KEY")
    if not key:
        return None
    try:
        r = requests.get(
            "https://pixabay.com/api/",
            params={"key": key, "q": query, "per_page": 5, "image_type": "photo"},
            timeout=30,
        )
        r.raise_for_status()
        hits = r.json().get("hits", [])
    except requests.RequestException:
        return None
    for h in hits:
        url = h.get("largeImageURL") or h.get("webformatURL")
        if url:
            path = _download(url, out_base.with_suffix(".jpg"))
            note = f"Pixabay photo by {h.get('user', '?')} (id={h.get('id')})"
            return StockResult(path=path, is_video=False, license_note=note)
    return None


def fetch(query: str, out_base: Path) -> StockResult | None:
    """設定の優先順位に従って素材を1つ取得する。

    各プロバイダで「動画→画像」の順に試す。
    """
    priority = settings().get("assets", {}).get(
        "provider_priority", ["pexels", "pixabay"]
    )
    finders = {
        "pexels": (_pexels_video, _pexels_photo),
        "pixabay": (_pixabay_video, _pixabay_photo),
    }
    # まず全プロバイダの動画を試し、次に画像を試す
    for stage in (0, 1):
        for prov in priority:
            fn = finders.get(prov, (None, None))[stage]
            if fn is None:
                continue
            res = fn(query, out_base)
            if res:
                return res
    return None

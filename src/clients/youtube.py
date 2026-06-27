"""YouTube Data API v3（無料枠）でトレンド候補を集める。

人気動画(mostPopular)を取得し、各動画のタグを「今伸びているキーワード」として
集計する。タグの出現頻度=注目度、動画の再生速度=勢いの目安に使う。

google-api-python-client は使わず requests で直接叩く（依存を増やさない）。
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

import requests

from src.config import env
from src.models import TrendCandidate, TrendMetrics

API = "https://www.googleapis.com/youtube/v3"


def _hours_since(iso: str) -> float:
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - dt
        return max(delta.total_seconds() / 3600.0, 1.0)
    except (ValueError, AttributeError):
        return 24.0


def _most_popular(region: str, max_results: int, key: str) -> list[dict]:
    items: list[dict] = []
    page_token = None
    while len(items) < max_results:
        params = {
            "part": "snippet,statistics",
            "chart": "mostPopular",
            "regionCode": region,
            "maxResults": min(50, max_results - len(items)),
            "key": key,
        }
        if page_token:
            params["pageToken"] = page_token
        r = requests.get(f"{API}/videos", params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        items.extend(data.get("items", []))
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return items


def fetch_trends(region: str = "JP", max_results: int = 50) -> list[TrendCandidate]:
    """人気動画のタグを集計してトレンド候補を返す。"""
    key = env("YOUTUBE_API_KEY")
    if not key:
        raise RuntimeError("YOUTUBE_API_KEY が設定されていません（.env）。")

    videos = _most_popular(region, max_results, key)

    # タグごとに集計
    agg: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "max_velocity": 0.0, "sample_title": "", "video_id": "", "related": set()}
    )
    for v in videos:
        sn = v.get("snippet", {})
        st = v.get("statistics", {})
        tags = sn.get("tags", []) or []
        title = sn.get("title", "")
        vid = v.get("id", "")
        try:
            views = int(st.get("viewCount", 0))
        except (TypeError, ValueError):
            views = 0
        velocity = views / _hours_since(sn.get("publishedAt", ""))

        # タグが無い動画はタイトルを1キーワード扱い
        keywords = tags if tags else [title]
        for kw in keywords:
            kw = kw.strip()
            if len(kw) < 2 or len(kw) > 30:
                continue
            a = agg[kw]
            a["count"] += 1
            if velocity > a["max_velocity"]:
                a["max_velocity"] = velocity
                a["sample_title"] = title
                a["video_id"] = vid
            for other in keywords:
                if other != kw and 2 <= len(other.strip()) <= 30:
                    a["related"].add(other.strip())

    now = datetime.now(timezone.utc).isoformat()
    candidates: list[TrendCandidate] = []
    for kw, a in agg.items():
        candidates.append(
            TrendCandidate(
                keyword=kw,
                source="youtube",
                region=region,
                metrics=TrendMetrics(
                    search_volume=float(a["count"]),     # 何本の人気動画に出たか=トレンドの強さ
                    view_velocity=float(a["max_velocity"]),
                    # competition は本データから正確に測れないため neutral(0)。
                    # 出現本数を競合扱いすると本物のトレンドを誤って減点するため使わない。
                    competition=0.0,
                ),
                related_terms=sorted(a["related"])[:8],
                sample_title=a["sample_title"],
                url=f"https://www.youtube.com/watch?v={a['video_id']}" if a["video_id"] else "",
                collected_at=now,
            )
        )
    return candidates

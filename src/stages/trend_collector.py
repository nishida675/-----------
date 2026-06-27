"""① Trend Collector: 複数ソースからトレンド候補を集めて正規化・重複排除する。

主軸=YouTube人気動画、補助=Google Trends。
"""
from __future__ import annotations

import re

from src.clients import trends, youtube
from src.models import TrendCandidate


def _normalize_key(keyword: str) -> str:
    """重複判定用にキーワードを正規化（小文字化・記号/空白除去）。"""
    k = keyword.lower().strip()
    k = re.sub(r"[\s　]+", "", k)
    k = re.sub(r"[#＃/／|｜・,，、。.]+", "", k)
    return k


def collect(
    region: str = "JP",
    youtube_max: int = 50,
    trends_limit: int = 20,
    min_video_count: int = 2,
) -> list[TrendCandidate]:
    """各ソースを集めて、同一キーワードをマージした候補リストを返す。

    min_video_count: 複数の人気動画に出たキーワードだけを残す閾値。
        1本のバズ動画のタグ羅列（ノイズ）を除き、横断的に伸びている
        “本物のトレンド”に絞るための重要パラメータ。
    """
    collected: list[TrendCandidate] = []

    # YouTube（主軸）。失敗時はメッセージだけ出して続行。
    try:
        collected += youtube.fetch_trends(region, youtube_max)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] YouTube取得に失敗: {e}")

    # Google Trends（補助・失敗しても空）
    collected += trends.fetch_trending(region, trends_limit)

    # 正規化キーでマージ
    merged: dict[str, TrendCandidate] = {}
    for c in collected:
        nk = _normalize_key(c.keyword)
        if not nk:
            continue
        if nk not in merged:
            merged[nk] = c
            continue
        # 既存とマージ（指標は大きい方、ソースは結合）
        base = merged[nk]
        m, o = base.metrics, c.metrics
        m.search_volume = max(m.search_volume, o.search_volume)
        m.view_velocity = max(m.view_velocity, o.view_velocity)
        m.growth_rate = max(m.growth_rate, o.growth_rate)
        m.competition = max(m.competition, o.competition)
        if c.source not in base.source:
            base.source = f"{base.source}+{c.source}"
        base.related_terms = sorted(set(base.related_terms) | set(c.related_terms))[:8]
        if not base.sample_title and c.sample_title:
            base.sample_title = c.sample_title
        if not base.url and c.url:
            base.url = c.url

    # 複数動画に横断するキーワードへ絞る（Google Trends由来=growthありは無条件で残す）
    result = [
        c
        for c in merged.values()
        if c.metrics.search_volume >= min_video_count or c.metrics.growth_rate > 0
    ]
    return result

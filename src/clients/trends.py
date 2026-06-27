"""Google Trends（pytrends・キー不要）で急上昇ワードを取得する。

pytrends は非公式で、Googleのレート制限で失敗することがある。
その場合は例外を握りつぶして空リストを返し、パイプラインを止めない。
"""
from __future__ import annotations

from datetime import datetime, timezone

from src.models import TrendCandidate, TrendMetrics


def fetch_trending(region: str = "JP", limit: int = 20) -> list[TrendCandidate]:
    """日本の急上昇検索ワードを取得する（補助ソース）。

    pytrends は環境・Google仕様で失敗しがちなため、どんな例外でも空リストを返し、
    パイプライン（主軸はYouTube）を止めない。
    """
    pn = "japan" if region.upper() == "JP" else "united_states"
    now = datetime.now(timezone.utc).isoformat()

    try:
        from pytrends.request import TrendReq

        pytrends = TrendReq(hl="ja-JP", tz=540)
        df = pytrends.trending_searches(pn=pn)
    except Exception:
        return []

    candidates: list[TrendCandidate] = []
    rows = df[0].tolist() if not df.empty else []
    n = len(rows)
    for rank, kw in enumerate(rows[:limit]):
        kw = str(kw).strip()
        if not kw:
            continue
        # 上位ほど高スコアになるよう順位を 0〜100 に変換
        growth = 100.0 * (n - rank) / n if n else 0.0
        candidates.append(
            TrendCandidate(
                keyword=kw,
                source="google_trends",
                region=region,
                metrics=TrendMetrics(
                    growth_rate=growth,
                    search_volume=growth,   # 検索ボリュームの代理として順位スコア
                ),
                collected_at=now,
            )
        )
    return candidates

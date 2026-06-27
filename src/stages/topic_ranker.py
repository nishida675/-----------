"""② Topic Ranker: トレンド候補をルールベースの数値スコアで並べる（AI不使用）。

各指標を候補集合内で 0〜1 に正規化し、設定の重みで加重和を取る。
competition（競合の多さ）は「少ないほど高得点」になるよう反転して使う。
"""
from __future__ import annotations

from src.config import settings
from src.models import TopicCandidate, TrendCandidate


def _normalize(values: list[float]) -> list[float]:
    """min-max正規化（全部同値なら全て0.5）。"""
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        return [0.5 for _ in values]
    return [(v - lo) / (hi - lo) for v in values]


def rank(candidates: list[TrendCandidate]) -> list[TopicCandidate]:
    if not candidates:
        return []

    cfg = settings().get("topic_ranking", {})
    w = cfg.get("weights", {})
    w_growth = w.get("growth_rate", 0.4)
    w_search = w.get("search_volume", 0.2)
    w_velocity = w.get("view_velocity", 0.2)
    w_low_comp = w.get("low_competition", 0.2)

    growth = _normalize([c.metrics.growth_rate for c in candidates])
    search = _normalize([c.metrics.search_volume for c in candidates])
    velocity = _normalize([c.metrics.view_velocity for c in candidates])
    comp = _normalize([c.metrics.competition for c in candidates])

    topics: list[TopicCandidate] = []
    for i, c in enumerate(candidates):
        low_comp = 1.0 - comp[i]   # 競合が少ないほど高得点
        breakdown = {
            "growth_rate": round(growth[i], 3),
            "search_volume": round(search[i], 3),
            "view_velocity": round(velocity[i], 3),
            "low_competition": round(low_comp, 3),
        }
        score = (
            w_growth * growth[i]
            + w_search * search[i]
            + w_velocity * velocity[i]
            + w_low_comp * low_comp
        )
        topics.append(
            TopicCandidate(
                keyword=c.keyword,
                score=round(score, 4),
                score_breakdown=breakdown,
                sources=c.source.split("+"),
                related_terms=c.related_terms,
                sample_title=c.sample_title,
                url=c.url,
            )
        )

    topics.sort(key=lambda t: t.score, reverse=True)
    return topics

"""P1 オーケストレーター: トレンド収集 → 題材候補をスコア順に提示。

使い方:
    python -m src.trends_cli

出力:
    output/topics/topics.md    … 人が読む一覧（ここから題材を選ぶ）
    output/topics/topics.json  … 機械可読（後工程用）
"""
from __future__ import annotations

import json

from src.config import OUTPUT_DIR, ensure_dirs, settings
from src.stages import topic_ranker, trend_collector


def _write_outputs(topics: list, region: str) -> None:
    out_dir = OUTPUT_DIR / "topics"
    out_dir.mkdir(parents=True, exist_ok=True)

    # JSON
    (out_dir / "topics.json").write_text(
        json.dumps([t.model_dump() for t in topics], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Markdown（人が選ぶ用）
    lines = [
        f"# 題材候補（{region}） 上位{len(topics)}件",
        "",
        "スコアの高い順。作りたい題材を決めたら、その**キーワード**で claude.ai に台本を頼み、",
        "`input/scripts/<名前>.md` に保存して `python -m src.make ...` で動画化します。",
        "",
        "| # | スコア | キーワード | ソース | 参考タイトル |",
        "|---|-------|-----------|--------|-------------|",
    ]
    for i, t in enumerate(topics, 1):
        sample = (t.sample_title or "").replace("|", "／")[:40]
        kw = t.keyword.replace("|", "／")
        lines.append(
            f"| {i} | {t.score:.3f} | {kw} | {'+'.join(t.sources)} | {sample} |"
        )
    lines.append("")
    lines.append("## スコア内訳（上位10件）")
    for i, t in enumerate(topics[:10], 1):
        b = t.score_breakdown
        lines.append(
            f"{i}. **{t.keyword}** — 急上昇:{b.get('growth_rate',0)} "
            f"検索量:{b.get('search_volume',0)} 勢い:{b.get('view_velocity',0)} "
            f"競合の少なさ:{b.get('low_competition',0)}"
            + (f" / 関連: {', '.join(t.related_terms[:5])}" if t.related_terms else "")
        )
    (out_dir / "topics.md").write_text("\n".join(lines), encoding="utf-8")


def run() -> None:
    ensure_dirs()
    cfg = settings()
    region = (cfg.get("regions") or ["JP"])[0]
    ranking_cfg = cfg.get("topic_ranking", {})
    top_k = ranking_cfg.get("candidates_per_run", 10)
    min_count = ranking_cfg.get("min_video_count", 2)

    print(f"[1/2] トレンド収集中（region={region}）...")
    candidates = trend_collector.collect(region=region, min_video_count=min_count)
    print(f"      収集候補: {len(candidates)}件")

    if not candidates:
        print(
            "\n候補が0件でした。考えられる原因:\n"
            "  - YouTube Data API v3 が未有効化（Google Cloudで有効化が必要）\n"
            "  - ネットワーク/クォータの問題\n"
        )
        return

    print("[2/2] スコアリング（数値・ルールベース）...")
    topics = topic_ranker.rank(candidates)
    top = topics[:top_k]
    _write_outputs(top, region)

    print(f"\n✅ 題材候補 上位{len(top)}件を出力しました。")
    print(f"   一覧 : {OUTPUT_DIR / 'topics' / 'topics.md'}")
    print(f"   JSON : {OUTPUT_DIR / 'topics' / 'topics.json'}")
    print("\n--- 上位5件 ---")
    for i, t in enumerate(top[:5], 1):
        print(f"  {i}. [{t.score:.3f}] {t.keyword}")


if __name__ == "__main__":
    run()

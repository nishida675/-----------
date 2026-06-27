"""パイプライン全体で受け渡すデータ構造（Pydantic）。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class TrendMetrics(BaseModel):
    """トレンド候補の定量指標（0〜1に正規化前の生値）。"""

    search_volume: float = 0.0    # 検索ボリューム/人気度の目安
    view_velocity: float = 0.0    # 動画の伸び速度（再生数/経過時間 など）
    growth_rate: float = 0.0      # 急上昇度（0〜100想定）
    competition: float = 0.0      # 競合の多さ（関連動画件数など。小さいほど良い）


class TrendCandidate(BaseModel):
    """① Trend Collector が集める生の話題候補。"""

    keyword: str
    source: str                   # youtube | google_trends
    region: str = "JP"
    metrics: TrendMetrics = Field(default_factory=TrendMetrics)
    related_terms: list[str] = Field(default_factory=list)
    sample_title: str = ""        # 参考: 実際の動画タイトル等
    url: str = ""                 # 参考URL
    collected_at: str = ""


class TopicCandidate(BaseModel):
    """② Topic Ranker が提示する、スコア付き題材候補。"""

    keyword: str
    score: float                  # 総合スコア（0〜1）
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    sources: list[str] = Field(default_factory=list)
    related_terms: list[str] = Field(default_factory=list)
    sample_title: str = ""
    url: str = ""


class Scene(BaseModel):
    """台本の1シーン。"""

    id: int
    narration: str                      # 読み上げ文（TTSへ渡す）
    on_screen_text: str = ""            # 字幕用の短文（空ならnarrationを流用）
    visual_query: str = ""              # 素材検索キーワード
    duration_sec: float = 5.0           # 想定尺（実尺は音声長で上書きされる）

    def subtitle_text(self) -> str:
        return self.on_screen_text or self.narration


class Script(BaseModel):
    """1本の動画の台本。claude.ai で作成→取り込んだもの。"""

    topic_id: str
    language: str = "ja"
    title: str
    hook: str = ""
    scenes: list[Scene] = Field(default_factory=list)
    cta: str = ""
    hashtags: list[str] = Field(default_factory=list)
    description: str = ""
    source: str = "claude_ai"

    @property
    def estimated_duration_sec(self) -> float:
        return round(sum(s.duration_sec for s in self.scenes), 1)


class SceneAsset(BaseModel):
    """1シーン分の素材一式（合成前）。"""

    scene_id: int
    audio_path: str                     # ナレーション音声(wav)
    audio_duration_sec: float           # 実測した音声長
    visual_path: str                    # 背景に使う動画/画像
    visual_is_video: bool               # True=動画, False=静止画
    subtitle_text: str
    license_note: str = ""              # 素材のライセンス/出典


class AssetBundle(BaseModel):
    """1本分の素材一式。Render Engine への入力。"""

    topic_id: str
    title: str
    scenes: list[SceneAsset] = Field(default_factory=list)
    bgm_path: str | None = None

    @property
    def total_duration_sec(self) -> float:
        return round(sum(s.audio_duration_sec for s in self.scenes), 2)

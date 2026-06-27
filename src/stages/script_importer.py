"""claude.ai で作成した台本テキストを Script 構造に取り込む。

ツール内ではAIを呼ばない（パースとバリデーションのみ）。
対応書式（input/scripts/_template.md と同じ）:

    タイトル: ...
    フック: ...
    シーン1 | ナレーション: ... | 字幕: ... | 映像: ... | 秒: 5
    ...
    CTA: ...                         （プレーン文 or シーン行と同じ ` | ` 形式）
    ハッシュタグ: #a #b
    説明文: ...
"""
from __future__ import annotations

import re
from pathlib import Path

from src.config import ROOT
from src.models import Scene, Script


class ScriptParseError(Exception):
    pass


def _load_ng_words() -> list[str]:
    path = ROOT / "config" / "ng_words.txt"
    if not path.exists():
        return []
    words = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.append(line)
    return words


def _parse_scene_fields(body: str) -> dict:
    """` | ` 区切りの「キー: 値」群を辞書化する。

    コロンを含まない先頭セグメント（CTA行の素のセリフ等）はナレーション扱い。
    """
    fields: dict[str, str] = {}
    for part in body.split("|"):
        part = part.strip()
        if not part:
            continue
        if ":" not in part and "：" not in part:
            # キー無しの文 → ナレーション（未設定の場合のみ）
            fields.setdefault("ナレーション", part)
            continue
        sep = ":" if ":" in part else "："
        key, _, value = part.partition(sep)
        fields[key.strip()] = value.strip()
    return fields


def _to_scene(scene_id: int, body: str) -> Scene:
    f = _parse_scene_fields(body)
    narration = f.get("ナレーション", "").strip()
    if not narration:
        raise ScriptParseError(f"シーン{scene_id}: ナレーションが空です。")
    try:
        duration = float(f.get("秒", "5"))
    except ValueError:
        duration = 5.0
    return Scene(
        id=scene_id,
        narration=narration,
        on_screen_text=f.get("字幕", "").strip(),
        visual_query=f.get("映像", "").strip(),
        duration_sec=duration,
    )


def parse_script(text: str, topic_id: str) -> Script:
    """台本テキストをパースして Script を返す。"""
    title = ""
    hook = ""
    cta = ""
    hashtags: list[str] = []
    description = ""
    scenes: list[Scene] = []
    scene_counter = 0

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue

        # シーン行
        if line.startswith("シーン"):
            scene_counter += 1
            _, _, body = line.partition("|")
            scenes.append(_to_scene(scene_counter, body))
            continue

        # CTA：シーン行形式（| を含む）なら最後のシーンとして扱う
        if line.startswith("CTA"):
            _, _, body = line.partition(":")
            if "|" in body or "｜" in body:
                scene_counter += 1
                scenes.append(_to_scene(scene_counter, body))
                # cta テキストも保持（字幕優先、なければナレーション）
                cta = scenes[-1].subtitle_text()
            else:
                cta = body.strip()
            continue

        # メタ行
        for key, setter in (
            ("タイトル", "title"),
            ("フック", "hook"),
            ("ハッシュタグ", "hashtags"),
            ("説明文", "description"),
        ):
            if line.startswith(key):
                _, _, value = line.partition(":")
                if not value and "：" in line:
                    _, _, value = line.partition("：")
                value = value.strip()
                if key == "タイトル":
                    title = value
                elif key == "フック":
                    hook = value
                elif key == "ハッシュタグ":
                    hashtags = re.findall(r"#\S+", value)
                elif key == "説明文":
                    description = value
                break

    if not title:
        raise ScriptParseError("タイトルが見つかりません。")
    if not scenes:
        raise ScriptParseError("シーンが1つもありません。")

    script = Script(
        topic_id=topic_id,
        title=title,
        hook=hook,
        scenes=scenes,
        cta=cta,
        hashtags=hashtags,
        description=description,
    )
    _validate(script)
    return script


def _validate(script: Script) -> None:
    # 尺チェック
    if script.estimated_duration_sec > 65:
        raise ScriptParseError(
            f"想定尺が長すぎます（{script.estimated_duration_sec}秒）。60秒以内に収めてください。"
        )
    # NGワードチェック
    ng = _load_ng_words()
    haystack = " ".join(
        [script.title, script.hook, script.description]
        + [s.narration + " " + s.on_screen_text for s in script.scenes]
    )
    hit = [w for w in ng if w in haystack]
    if hit:
        raise ScriptParseError(f"NGワードが含まれています: {', '.join(hit)}")


def import_from_file(path: str | Path) -> Script:
    """ファイルパスから台本を取り込む。topic_id はファイル名(拡張子なし)。"""
    p = Path(path)
    if not p.exists():
        raise ScriptParseError(f"台本ファイルが見つかりません: {p}")
    topic_id = p.stem
    return parse_script(p.read_text(encoding="utf-8"), topic_id=topic_id)

"""Claudeで「なぜ動いたか」を調べ、投稿の文章（JSON）を作る。

1. research(): Web検索で前日の米国市場の材料を集める
2. compose():  取得済みの数字＋材料から、画像用の短文とキャプションをJSONで返す

数字は market.py の値だけを使わせる（AIに数字を作らせない）。
"""
from __future__ import annotations

import json
import os

import anthropic

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
BETAS = ["server-side-fallback-2026-07-01"]  # 安全フィルタで断られたとき別モデルで自動再試行

client = anthropic.Anthropic()

WEATHER = ["晴れ", "晴れ時々くもり", "くもり", "くもり時々雨", "雨"]

RULES = """\
# 守ること（金融商品取引法・景表法の観点）
- 個別銘柄の「買い」「売り」「目標株価」は書かない。セクターや指数の話にとどめる
- 「必ず上がる」「確実」など断定しない。「〜の可能性」「〜が意識されそう」
- 数字は与えたデータにあるものだけ使う。データにない数字（予想値・目標値）は作らない
- 出所が確認できない噂は書かない
- 煽らない。初心者が読んで落ち着いて判断できるトーン
"""


def _text(msg) -> str:
    return "".join(b.text for b in msg.content if b.type == "text")


def _check(msg):
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Claudeが応答を拒否しました: {msg.stop_details}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("出力が途中で切れました（max_tokens）")


def research(market: dict) -> str:
    """前日の米国市場の主な材料をWeb検索でまとめる。"""
    prompt = f"""あなたは日本の個人投資家向けに米国市場を解説するアナリストです。
米国市場 {market['us_date']}（現地日付）の取引について、Web検索で主な値動きの材料を調べてください。

取得済みの終値データ（これが正。検索結果の数字と食い違ったらこちらを優先）:
{json.dumps(market['indices'] + market['stocks'], ensure_ascii=False)}

調べること:
1. 主要3指数が動いた理由（経済指標、FRB要人発言、決算、地政学など）上位3〜4個
2. 大きく動いたセクター・銘柄とその理由
3. 東京市場 {market['jp_session']} に影響しそうな材料（為替、半導体、日本時間の予定：日銀・指標・決算など）

出力: 箇条書きのメモ（日本語）。各項目に出典メディア名を添える。推測は「推測」と明記。"""
    messages = [{"role": "user", "content": prompt}]
    for _ in range(4):  # pause_turn（長い検索の途中停止）に対応
        msg = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=BETAS,
            fallbacks="default",
            output_config={"effort": "medium"},
            tools=[{"type": "web_search_20260318", "name": "web_search", "max_uses": 8}],
            messages=messages,
        )
        if msg.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": msg.content})
            continue
        _check(msg)
        return _text(msg)
    raise RuntimeError("Web検索が終わりませんでした")


SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["cover_title", "cover_sub", "ny_points", "jp", "caption", "hashtags"],
    "properties": {
        "cover_title": {"type": "string", "description": "表紙の見出し。全角14文字以内。その日を一言で"},
        "cover_sub": {"type": "string", "description": "表紙のサブ見出し。全角24文字以内"},
        "ny_points": {
            "type": "array",
            "description": "NY市場が動いた理由。重要な順に3つ",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["head", "body"],
                "properties": {
                    "head": {"type": "string", "description": "全角14文字以内"},
                    "body": {"type": "string", "description": "全角60文字以内。中学生にもわかる言葉で"},
                },
            },
        },
        "jp": {
            "type": "object",
            "additionalProperties": False,
            "required": ["weather", "headline", "summary", "tailwinds", "headwinds", "watch_sectors"],
            "properties": {
                "weather": {"type": "string", "enum": WEATHER, "description": "東京市場の地合いを天気で"},
                "headline": {"type": "string", "description": "全角16文字以内"},
                "summary": {"type": "string", "description": "全角80文字以内。日経先物とドル円を根拠に"},
                "tailwinds": {"type": "array", "items": {"type": "string"}, "description": "追い風。各全角20文字以内、2〜3個"},
                "headwinds": {"type": "array", "items": {"type": "string"}, "description": "向かい風。各全角20文字以内、2〜3個"},
                "watch_sectors": {"type": "array", "items": {"type": "string"}, "description": "注目セクター名（業種名のみ、個別銘柄名は不可）2〜3個"},
            },
        },
        "caption": {"type": "string", "description": "Instagram本文。冒頭1行で要点、改行多め、600字以内。ハッシュタグと免責文は含めない"},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "#付き、8〜12個"},
    },
}


def compose(market: dict, notes: str) -> dict:
    prompt = f"""Instagramの投資アカウント「ほんね株」の毎朝の投稿を作ります。
読者は日本の個人投資家（初心者〜中級者）。画像はカルーセル4枚（表紙／NY指数一覧／NYが動いた理由／今日の日本株）。

{RULES}

# 取得済みデータ（数字はこれだけを使う）
{json.dumps(market, ensure_ascii=False)}

日経先物の読み方: nikkei.gap が「日経先物 − 前日の日経平均終値」。プラスなら高く始まりやすい。

# 材料メモ（Web調査）
{notes}

指定の文字数を必ず守ってください（画像に入りきらないため）。"""
    msg = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=BETAS,
        fallbacks="default",
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    _check(msg)
    return json.loads(_text(msg))


if __name__ == "__main__":
    import sys

    m = json.load(open(sys.argv[1]))
    n = research(m)
    print(n)
    print(json.dumps(compose(m, n), ensure_ascii=False, indent=2))

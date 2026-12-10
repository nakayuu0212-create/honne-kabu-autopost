"""毎朝の処理。

  python -m src.main generate          データ取得→文章→画像（output/日付/ に保存）
  python -m src.main generate --mock   Claudeを呼ばずにダミー文章で画像だけ作る（見た目確認用）
  python -m src.main publish 日付       output/日付/ をInstagramに投稿
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DISCLAIMER = "※投資助言ではありません。情報提供を目的とした個人の見解です。投資判断はご自身の責任でお願いします。"


def build_caption(c: dict) -> str:
    return f"{c['caption'].strip()}\n\n{DISCLAIMER}\n\n{' '.join(c['hashtags'])}"


def generate(mock: bool = False, force: bool = False) -> Path | None:
    from . import market as mk
    from .render import render

    data = mk.fetch(require_fresh=not force)
    if data.get("skip"):
        print("SKIP:", data["reason"])
        return None
    outdir = ROOT / "output" / data["us_date"]
    if mock:
        content = json.loads((ROOT / "tests" / "mock_content.json").read_text())
        notes = "(mock)"
    else:
        from . import writer
        notes = writer.research(data)
        content = writer.compose(data, notes)
    images = render(data, content, outdir)
    post = {"us_date": data["us_date"], "jp_session": data["jp_session"],
            "caption": build_caption(content), "images": [p.name for p in images]}
    (outdir / "market.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    (outdir / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=2))
    (outdir / "notes.md").write_text(notes)
    (outdir / "post.json").write_text(json.dumps(post, ensure_ascii=False, indent=2))
    (outdir / "slides.html").unlink(missing_ok=True)
    print(outdir)
    _gh_output("date", data["us_date"])
    return outdir


def publish(date: str, caption: str | None = None) -> str:
    from .instagram import publish_carousel

    outdir = ROOT / "output" / date
    post = json.loads((outdir / "post.json").read_text())
    base = os.environ["IMAGE_BASE_URL"].rstrip("/")  # 例: https://raw.githubusercontent.com/OWNER/REPO/main/output
    urls = [f"{base}/{date}/{name}" for name in post["images"]]
    link = publish_carousel(urls, caption or post["caption"])
    print(link)
    return link


def _gh_output(key: str, val: str):
    if p := os.environ.get("GITHUB_OUTPUT"):
        with open(p, "a") as f:
            f.write(f"{key}={val}\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["generate"]:
        generate(mock="--mock" in args, force="--force" in args)
    elif args[:1] == ["publish"]:
        cap_file = os.environ.get("CAPTION_FILE")
        publish(args[1], Path(cap_file).read_text() if cap_file else None)
    else:
        print(__doc__)

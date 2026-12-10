"""承認用Issueの本文を作る。"""
import json, os, sys
from pathlib import Path

date = sys.argv[1]
d = Path("output") / date
post = json.loads((d / "post.json").read_text())
base = os.environ["IMAGE_BASE_URL"].rstrip("/")
imgs = "\n".join(f'<img src="{base}/{date}/{n}" width="270">' for n in post["images"])
print(f"""## {post['us_date']} のNY → {post['jp_session']} の日本株

{imgs}

### キャプション（この欄を編集してから承認すると、編集後の文で投稿されます）
<!-- caption:start -->
{post['caption']}
<!-- caption:end -->

---
- 投稿する → コメントで `/ok`
- 見送る → コメントで `/ng`
- 調査メモ: [notes.md](../blob/main/output/{date}/notes.md)

数字・固有名詞・「見通し」の書きぶりを確認してから承認してください。
""")

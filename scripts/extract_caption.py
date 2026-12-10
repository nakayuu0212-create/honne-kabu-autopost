"""Issue本文（標準入力）からキャプション部分を取り出す。"""
import re, sys

body = sys.stdin.read()
m = re.search(r"<!-- caption:start -->\s*(.*?)\s*<!-- caption:end -->", body, re.S)
if not m:
    sys.exit("caption markers not found")
print(m.group(1).replace("\r\n", "\n"))

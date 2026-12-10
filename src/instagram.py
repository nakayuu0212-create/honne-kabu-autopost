"""Instagram API（Instagramログイン方式）でカルーセル投稿する。

Facebookページは不要。必要なのはプロアカウント＋Metaアプリ＋長期アクセストークン。
画像は公開URL（JPEG）である必要がある → GitHubの公開リポジトリのraw URLを使う。
"""
from __future__ import annotations

import os
import sys
import time

import requests

VER = os.environ.get("IG_GRAPH_VERSION", "v24.0")
BASE = f"https://graph.instagram.com/{VER}"


def _token() -> str:
    return os.environ["IG_ACCESS_TOKEN"]


def _call(method: str, path: str, **params) -> dict:
    params["access_token"] = _token()
    r = requests.request(method, f"{BASE}/{path}", data=params if method == "POST" else None,
                         params=params if method == "GET" else None, timeout=60)
    if r.status_code >= 400:
        # トークンを含めないようにエラー本文だけ出す
        raise RuntimeError(f"Instagram API {r.status_code}: {r.text}")
    return r.json()


def whoami() -> dict:
    return _call("GET", "me", fields="user_id,username,account_type")


def _wait(container_id: str, timeout: int = 300):
    start = time.time()
    while time.time() - start < timeout:
        st = _call("GET", container_id, fields="status_code,status").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"メディア処理失敗: {container_id} {st}")
        time.sleep(5)
    raise TimeoutError(container_id)


def publish_carousel(image_urls: list[str], caption: str) -> str:
    uid = os.environ["IG_USER_ID"]
    children = []
    for url in image_urls:
        c = _call("POST", f"{uid}/media", image_url=url, is_carousel_item="true")
        children.append(c["id"])
    for cid in children:
        _wait(cid)
    parent = _call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)
    _wait(parent["id"])
    res = _call("POST", f"{uid}/media_publish", creation_id=parent["id"])
    media_id = res["id"]
    link = _call("GET", media_id, fields="permalink").get("permalink", "")
    return link or media_id


def refresh_token() -> str:
    """60日の長期トークンを延長する（発行から24時間以上・期限内なら可）。新しいトークンを返す。"""
    r = requests.get("https://graph.instagram.com/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": _token()}, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"トークン更新失敗 {r.status_code}: {r.text}")
    return r.json()["access_token"]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "whoami"
    if cmd == "whoami":
        print(whoami())
    elif cmd == "refresh":
        print(refresh_token())

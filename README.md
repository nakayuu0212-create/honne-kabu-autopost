# honne_kabu 自動投稿

毎朝、NY市場のまとめと「今日の日本株」の見通しをカルーセル画像4枚にして、承認後にInstagramへ投稿する。

```
06:15 JST  GitHub Actions が起動（火〜土）
  ├ yfinance で終値を取得（NY指数・SOX・VIX・金利・ドル円・原油・金・BTC・大型株・日経先物）
  ├ Claude（Web検索）で「なぜ動いたか」を調査
  ├ Claude で画像用の短文とキャプションを作成（数字はAIに作らせない）
  ├ テンプレートHTML → 1080x1350 JPEG を4枚
  └ 承認用Issueを作る → GitHubアプリに通知が来る
あなた     Issueで画像と文を確認 → コメント「/ok」（見送りは「/ng」）
  └ Instagram API でカルーセル投稿 → Issueに投稿リンク
```

米国が休場の日は自動でスキップする。東京が休場の日（土曜・祝日）は次の営業日の見通しになる。

## 初回セットアップ

### 1. GitHubに公開リポジトリを作って push
Instagram APIは「誰でも見られるURLの画像」しか受け付けないため、画像はリポジトリのraw URLで渡す。**リポジトリは Public** にする（コードに秘密情報は入っていない。キー類はSecretsに入れる）。

```bash
cd ~/Projects/honne-kabu-autopost
git init && git add . && git commit -m "init"
git branch -M main
git remote add origin https://github.com/<あなたのID>/honne-kabu-autopost.git
git push -u origin main
```

### 2. Instagram（Facebookページは不要）
「Instagramログインを使ったInstagram API」を使う。プロアカウントであればFBページ連携は要らない。

1. https://developers.facebook.com/apps → アプリを作成 → ユースケース「Instagramでメッセージとコンテンツを管理」
2. 「Instagramログインによる API 設定」→ アカウントを追加で **honne_kabu** を接続
3. 権限 `instagram_business_basic` と `instagram_business_content_publish` を付けてアクセストークンを生成（これが長期トークン・60日）
4. ユーザーIDを確認:
   ```bash
   IG_ACCESS_TOKEN=取得したトークン .venv/bin/python -m src.instagram whoami
   ```
   出てきた `user_id` を控える

アプリは「開発モード」のままでよい（自分のアカウントにだけ投稿するため、アプリレビューは不要）。

### 3. GitHub Secrets（Settings → Secrets and variables → Actions）

| 名前 | 中身 |
|---|---|
| `ANTHROPIC_API_KEY` | Claude APIキー（console.anthropic.com） |
| `IG_ACCESS_TOKEN` | 手順2のトークン |
| `IG_USER_ID` | 手順2の user_id |
| `GH_PAT` | トークン自動延長用。Fine-grained PAT（このリポジトリのみ・Secrets: Read and write） |

### 4. キャラクター画像
`assets/character.png`（背景透過PNG）を置くと表紙の右側に入る。丸いアイコン画像しかなければ `assets/avatar.png` にすると丸く切り抜いて入れる。置かなければキャラなしで作る。

### 5. 動作確認
1. Actions →「毎朝の下書き作成」→ Run workflow → **mock にチェック・force にチェック**（Claude代がかからない見た目確認）
2. Issueが立ち、画像が見えればOK
3. 次に mock を外して実行 → 文章の質を確認
4. Instagram投稿まで試すなら、そのIssueに `/ok` とコメント

GitHubアプリ（スマホ）で通知をONにしておくと、毎朝6時台に通知が来てスマホだけで承認できる。

## ローカルで試す

```bash
.venv/bin/python -m src.main generate --mock --force   # ダミー文章で画像だけ
ANTHROPIC_API_KEY=... .venv/bin/python -m src.main generate --force
```
画像は `output/日付/1〜4.jpg`。

## 運用ルール（大事）
- **個別銘柄の売買推奨はしない。** 無料のSNS発信でも、有料サロン・note・紹介料などで報酬が絡むと投資助言・代理業（金商法）の登録が要る領域に入る。プロンプトでも禁止している
- 「必ず」「確実」など断定しない。4枚目とキャプションに免責文を自動で入れている
- 数字は yfinance の値だけを画像に載せる。AIの文章中の数字が合っているかは承認時に確認
- yfinance は非公式の取得方法で、まれに止まる。止まったら Actions のログに出る

## 費用の目安
- GitHub Actions: 公開リポジトリは無料
- Claude API: 1日あたり Web検索（最大8回）＋生成2回で、数十円程度
- Instagram API: 無料

# 話題チェック

農業とイオングループに関する記事・投稿を、見出しで一覧し、タップで元記事に飛べるアプリ。
日次ブリーフ（daily-brief）とは、コード・URL・データを完全に分けている。

- 取得：`run.py`（本体は `newscheck/`）。毎朝 5:00 JST に GitHub Actions で実行（`.github/workflows/update.yml`、Actions タブから手動実行も可）
- 画面：`docs/index.html`（GitHub Pages で公開。スマホのブラウザで開き、ホーム画面に追加）
- データ：`docs/data/日付.json`（日ごとに1ファイル）、`docs/data/dates.json`（日付の一覧）
- 取得条件：`config/sources.json`（キーワード、イオングループの会社名など）

## 取得元
| 欄 | 取得元 | 件数 |
|---|---|---|
| 農業の記事 | Googleニュースのキーワード検索（直近1日）。見出しに「農」「食」（「食事」「外食」は除く）または農業キーワードを含むもの | すべて |
| イオングループの記事 | 同上。見出しにイオングループの会社名を含むもの | すべて |
| バズっているキーワード | Googleトレンドの急上昇（日本）、検索数の多い順 | ベスト3 |
| つぶやき・投稿 | note のハッシュタグ新着（RSS）、足りなければ Googleニュース経由で note の投稿 | 農業・イオン それぞれ10 |
| 面白トピック | 世界のニュース見出し（Googleニュース英語版、BBC、Guardian、Phys.org など）から Claude が選ぶ | 10 |

見出しとリンクだけを載せ、本文の転載はしない。取得できなかったものは画面下の「取得できなかったもの」に出る。

## 設定が必要なもの
- 面白トピック：リポジトリの Settings → Secrets and variables → Actions に `ANTHROPIC_API_KEY` を登録する（無ければこの欄だけ省略）
- 公開：Settings → Pages で「Deploy from a branch」、ブランチ `main`、フォルダ `/docs`

# 状態ファイル

`stage` には、いま取り組んでいる段階を書きます。承認を受けたら、次の段階に書き換えます。

## `_plan/course.yml`（教材全体）

```yaml
title: ネットワーク基礎
stage: sources
```

`title` と `stage` は必須です。`courseware:publish` がページを作ると、`preview`（確認用）と `share`（共有用）に、アーティファクトのURLが加わります。

| `stage` | 段階 |
| --- | --- |
| `initialized` | 初期化が済んだ |
| `sources` | 素材集め |
| `ingest` | 取り込み |
| `materials` | 棚卸し |
| `knowledge-map` | 知識マップ |
| `units` | ユニット一覧 |
| `libraries` | ライブラリの整理 |
| `done` | 計画が済んだ。ユニットの制作に進む |

## `lecture/<ユニット>/_unit.yml`（ユニット）

```yaml
id: 03-dns
title: DNSの名前解決
stage: figures
figures:
  - { id: F1, type: svg, status: approved, section: 問い合わせの流れ }
  - { id: F2, type: js, status: draft, section: キャッシュの働き, data: F2/data.json }
  - { id: F3, type: manim, status: todo, section: キャッシュの働き, data: F2/data.json }
handson: [dig-trace]
```

項目は5つとも必須です。図や演習がないときは `[]` と書きます。

| 項目 | 書くこと |
| --- | --- |
| `id` | フォルダ名と同じ |
| `title` | ページのタイトル |
| `stage` | 下の表の段階 |
| `figures` | このページの図の一覧 |
| `handson` | このページで使う演習。`handson/` のフォルダ名 |

| `stage` | 段階 |
| --- | --- |
| `outline` | 構成 |
| `draft` | 本文 |
| `figures` | 図解 |
| `handson` | ハンズオン |
| `review` | 検査 |
| `done` | 完了 |

`figures` の項目は次のとおりです。`data` だけは省けます。

| 項目 | 書くこと |
| --- | --- |
| `id` | `F1`、`F2` の形。ユニットの中で重ねない |
| `type` | `svg`（静的な図）、`js`（コマ送り）、`manim`（動画） |
| `status` | `todo`（これから作る）、`draft`（作成中、確認待ち）、`approved`（承認済み） |
| `section` | 図を置く節の見出し（`##`）。`index.qmd` と同じ文字で書く。見出しを変えたら、ここも直す |
| `data` | 使うデータ。`_figures/` からのパス。複数の図で同じデータを使える |

## `_plan/brief.md`（方針）

4つの行は、名前も順序も変えません。決まっていない項目は「未定」と書き、棚卸しの前にすべて決めます。

```markdown
# 方針

| 項目 | 内容 |
| --- | --- |
| 読者 | 開発を始めたばかりの人 |
| 目的 | 自分のアプリをコンテナで動かせる |
| 扱う範囲 | 1台の機械での利用。複数の機械での運用は含めない |
| 前提とする知識 | コマンドラインの基本的な操作 |
```

## 計画の資料（`_plan/`）

棚卸し、知識マップ、ユニット一覧、ライブラリの一覧、素材のライセンス（`licenses.md`）、提案（`proposals.md`）と、ユニットの構成（`_notes/outline.md`）は、決まった列の表で書きます。列の名前と順序を変えると、検査で読めません。書式と作り方は `courseware:outline` スキルにあります。`licenses.md` は `courseware:licensing` にあります。

## 検査の時期

まだ作っていないものを誤りにしないよう、次の5つは途中の段階から検査します。

| 検査 | 始まる `stage` |
| --- | --- |
| `_plan/` の資料がある | 教材全体の `stage` が、それを作る段階より先に進んだとき |
| `_notes/outline.md` があり、必ず入れる素材がすべて節にある | `draft`（表に行があれば `outline` から） |
| 構成の節がすべて `index.qmd` の見出しにある | `figures` |
| `section` が `index.qmd` の見出しにある | `figures` |
| 演習のフォルダが `handson/` にあり、今の手順で動かした結果がある | `review` |

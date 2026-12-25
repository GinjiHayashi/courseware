# フォルダ構成

1つのテーマを1つのリポジトリで作ります。

| 場所 | 中身 |
| --- | --- |
| `_quarto.yml` | サイドバーの章立てとサイトの設定 |
| `index.qmd`、`glossary.qmd` | 表紙、用語集 |
| `_chapters.md` | 生成物。表紙に載せる章の一覧 |
| `CLAUDE.md` | 入口と、質問に答えるときの決まり |
| `requirements.txt` | 図のスクリプトで使うライブラリ |
| `lecture/<ユニット>/` | 学習教材。1フォルダが1ページ |
| `_plan/` | 教材全体の状態（`course.yml`）、方針（`brief.md`）、改善の提案（`proposals.md`）、全体の計画（`units.md`）、素材の棚卸し、知識マップ、ライブラリの一覧、素材のライセンス（`licenses.md`） |
| `_kit/` | プラグインから複製したもの。手で編集しない |
| `library/raw/` | 渡された元の資料と、取り出した文字（`_text/`）。Gitに入れず、プロジェクトのファイル置き場に置く |
| `library/sources/` | 元の資料を話題ごとに整理したものと、調査の結果。Gitに入れる |

`library/sources/` には、資料ごとのフォルダ（`<資料名>/index.md` と `extracted/`）が並びます。先に `index.md` を読みます。形は `courseware:ingest` と `courseware:research` にあります。前の版で作った教材には、フォルダのない資料（`<名前>.md`）もあります。

## ユニットの中

| 場所 | 中身 |
| --- | --- |
| `index.qmd` | 本文 |
| `_unit.yml` | 状態と依存の記録 |
| `_notes/` | 構成（`outline.md`）、決定記録（`decisions.md`）、検査の指摘（`review.md`）、学習ログ（`learning-log.md`） |
| `_figures/<図のID>/` | 指示書（`brief.md`）、図の原稿（`<図のID>.py`）、データ。指摘に応える案は `candidates/a/`〜`c/` に置き、Gitに入れない。図が確定したら消す |
| `assets/` | ページで使う出力（SVG、動画など） |

## 決まり

- ルートの `lecture/` は名前を変えない
- `lecture/` のフォルダは入れ子にしない。章立ては `_quarto.yml` のサイドバーで、章とページの2階層までで表す
- 作業用のファイルとフォルダは、名前を `_` で始める。Quartoがページにしない
- 原稿は `_figures/`、ページで使う出力は `assets/` に分ける

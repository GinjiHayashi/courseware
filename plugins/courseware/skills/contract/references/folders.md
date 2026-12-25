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
| `handson/<演習>/` | ハンズオン。ページにしない |
| `_plan/` | 教材全体の状態（`course.yml`）、方針（`brief.md`）、改善の提案（`proposals.md`）、素材の棚卸し、知識マップ、ユニット一覧、ライブラリの一覧、素材のライセンス（`licenses.md`） |
| `_kit/` | プラグインから複製したもの。手で編集しない |
| `library/raw/`、`library/sources/` | 元の資料と、構造化した資料。Gitに入れず、プロジェクトのファイル置き場に置く |

`library/sources/` には、はじめからMarkdownの資料（`<名前>.md`）と、取り込みや調査で作った資料のフォルダ（`<資料名>/index.md` と `extracted/`）が並びます。フォルダの資料は、先に `index.md` を読みます。形は `courseware:ingest` と `courseware:research` にあります。

## ユニットの中

| 場所 | 中身 |
| --- | --- |
| `index.qmd` | 本文 |
| `_unit.yml` | 状態と依存の記録 |
| `_notes/` | 構成（`outline.md`）、決定記録（`decisions.md`）、検査の指摘（`review.md`）、学習ログ（`learning-log.md`） |
| `_figures/<図のID>/` | 指示書（`brief.md`）、図の原稿（`<図のID>.py`）、データ。指摘に応える案は `candidates/a/`〜`c/` に置き、Gitに入れない。図が確定したら消す |
| `assets/` | ページで使う出力（SVG、動画など） |

## 演習の中

| 場所 | 中身 |
| --- | --- |
| `README.md` | 目的、必要なもの、手順、片付け |
| `check.sh` | 確認のスクリプト。必ず置く |
| `setup.sh`、`cleanup.sh`、環境の定義 | 準備、片付け、演習を動かすためのもの |
| `results/` | 実行結果。`run_handson.py` が作るので、手で編集しない |

## 決まり

- ルートの `lecture/` と `handson/` は名前を変えない
- `lecture/` のフォルダは入れ子にしない。章立ては `_quarto.yml` のサイドバーで、章とページの2階層までで表す
- 作業用のファイルとフォルダは、名前を `_` で始める。Quartoがページにしない
- 原稿は `_figures/`、ページで使う出力は `assets/` に分ける

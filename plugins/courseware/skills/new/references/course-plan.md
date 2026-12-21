# 教材の計画

何をどの順で教えるかを、段階ごとに決めます。1回の呼び出しで進めるのは、1つの段階だけです。

始める前に、次の3つのスキルを読み込みます。

- `courseware:contract`：状態ファイルの書式
- `courseware:outline`：資料の作り方。`SKILL.md` と、今の段階のファイルだけを読む
- `courseware:git-flow`：コミットのしかた

## 段階

| `stage` | 段階 | 作るもの | コミットの文 | 次の `stage` |
| --- | --- | --- | --- | --- |
| `initialized`、`sources` | 素材集め | — | `plan: 素材をそろえる` | `materials` |
| `materials` | 棚卸し | `_plan/materials.md` | `plan: 素材の棚卸しを確定する` | `knowledge-map` |
| `knowledge-map` | 知識マップ | `_plan/knowledge-map.md` | `plan: 知識マップを確定する` | `units` |
| `units` | ユニット一覧 | `_plan/units.md` | `plan: ユニット一覧を確定する` | `libraries` |
| `libraries` | ライブラリの整理 | `_plan/libraries.md`、`requirements.txt` | `plan: ライブラリの一覧を確定する` | `done` |

`ingest`（取り込み）は準備中なので飛ばします。この段階で止まっている教材は、`materials` として進めます。

## 素材集め

`library/sources/` に、資料のMarkdownがあるかを確かめます。

- **ないとき**：`library/raw/` と `library/sources/` を作り、`_plan/course.yml` の `stage` を `sources` にする。「教材のもとになる資料を、Markdownで `library/sources/` に置いてください。置いたら、もう一度 `/courseware:new` を呼んでください」と伝えて止まる。このときはコミットしない
- **あるとき**：ファイルの一覧と、それぞれの内容を1行で示す。「素材はこれでそろいましたか。確定してコミットし、棚卸しに進めてよいですか」と尋ねる

PDFなどMarkdownでない資料だけがあるときは、取り込みは準備中なので、Markdownにして置いてもらうよう伝えます。資料をAIの知識で書いて補うことはしません。

## 棚卸しからライブラリの整理まで

どの段階も、次の順で進めます。

1. 前の段階までの `_plan/` の資料を読む。棚卸しと知識マップでは、`library/sources/` も読む
2. 作るファイルがすでにあれば、作り直さずに続きから直す。前の会話で作りかけたもの
3. `outline` の決まりに従ってファイルを書く
4. `python _kit/tools/check_contract.py` を実行し、合格するまで直す
5. `python _kit/tools/build_plan.py` を実行して、計画の一覧ページを作り直す。作った表をそのまま見せ、判断に迷ったところを、推奨と理由を添えて示す。最後に「図とカードで見るときは、`quarto preview` を実行して `/plan.html` を開いてください（実行中なら再読み込み）」と添える
6. 「この内容で確定し、コミットしてよいですか」と尋ねて止まる。**承認の前に `stage` を変えたり、コミットしたりしない**
7. 直す依頼を受けたら、3から6をくり返す
8. 承認を受けたら、`stage` を次に進め、検査をもう一度通してからコミットする。作ったファイルと `_plan/course.yml` を1つのコミットにする

前の段階の内容を変えたほうがよいと気づいたときは、勝手に直さず、どこをどう変えるかを示して承認を受けます。

## ライブラリの整理

一覧（`_plan/libraries.md`）の承認を受けたら、`requirements.txt` も書き、一覧と同じコミットにします。書き方は `outline` の「ライブラリの一覧」にあります。`requirements.txt` を変えたときは、コミットのあとで「Dev Containers: Rebuild Container でコンテナを作り直してください。作り直したら、もう一度 `/courseware:new` を呼んでください」と伝えて止まります。次に呼ばれたら、ライブラリを読み込めるかを確かめてから進めます。

## 終わり方

コミットしたら、決まったことを1〜2行でまとめ、次の段階の名前と、「次にすること」を示して止まります。続けて次の段階に入りません。

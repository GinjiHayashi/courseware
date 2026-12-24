# 教材リポジトリの構成

教材は1テーマにつき1つのリポジトリで作ります（例：ネットワーク基礎、DNS）。ルートのフォルダは `lecture/`（学習教材）と `handson/`（ハンズオン）に固定し、テーマに依存する名前は使いません。`lecture/` には1ページにつき1つのユニットのフォルダを並べ、`handson/` には演習ごとのフォルダを置きます。

```text
course-network-basics/     # 1テーマにつき1リポジトリ
├─ _quarto.yml             # サイドバーの章立てとサイトの設定
├─ index.qmd               # 表紙（最初のページ。全体像と章の一覧）
├─ _chapters.md            # 生成物：表紙に載せる章の一覧
├─ glossary.qmd            # 用語集
├─ CLAUDE.md               # 入口と、質問に答えるときの決まり
├─ requirements.txt        # 図のスクリプトで使うライブラリ
├─ .devcontainer/          # 制作環境（Quarto一式とClaude Code）
├─ .claude/settings.json   # プラグインの登録
├─ lecture/                # 学習教材。1フォルダが1ページ
│  ├─ 01-osi-model/
│  ├─ 02-ip-address/
│  └─ 03-dns/              # ユニット
│     ├─ index.qmd         # 本文
│     ├─ _unit.yml         # 状態と依存の記録
│     ├─ _notes/           # 構成（outline.md）、決定記録（decisions.md）、検査の指摘（review.md）、学習ログ（learning-log.md）
│     ├─ _figures/F1/      # 指示書、図の原稿、スクリプト、データ
│     └─ assets/           # ページで使う出力（SVG、動画など）
├─ handson/                # ハンズオン。演習ごとのフォルダ
│  └─ dig-trace/           # 演習（ユニットとは別に名前を付ける）
│     ├─ README.md         # 目的、前提、手順
│     ├─ （環境の定義、確認スクリプト）
│     └─ results/          # 実行結果（ログ、画像）
├─ _kit/                   # プラグインから複製。手で編集しない
│  ├─ VERSION
│  ├─ tokens.json          # デザインの正本
│  ├─ theme/               # 生成物：SCSS、CSS、書体、共通スクリプト
│  ├─ palette.json        # 図の色の表（tokens.json から作る）
│  ├─ manim/  icons/       # 動画の共通スタイル、アイコンと出典
│  └─ tools/               # ビルドと検査のスクリプト
├─ _plan/                  # 教材全体の状態（course.yml）、素材の棚卸し、知識マップ、ユニット一覧
├─ plan.qmd                # 計画の一覧。ビルドのたびに _plan/ から作る（Gitの管理外）
└─ library/                # 資料（Gitの管理外）
   ├─ raw/                 # 手元の資料を置く場所
   └─ sources/             # 構造化した資料（調査の結果もここ）
```

## サイドバーの階層

ページを増やすときは、`lecture/` にユニットのフォルダを足します。フォルダは入れ子にせず、階層は `_quarto.yml` のサイドバーの設定で表します（この構成で確認済み）。

| 階層 | 表し方 | 例 |
| --- | --- | --- |
| 最初のページ | ルートの `index.qmd` | 表紙。全体像と章の一覧 |
| まとまり（部） | `_quarto.yml` の `section`。入れ子にしない（サイドバーは最大2階層） | 「名前解決」 |
| ページ | `lecture/` のユニット | `03-dns` |
| ページ内 | 見出し。右側の目次に出る | 節 |

```yaml
# _quarto.yml（サイドバーの部分）
website:
  sidebar:
    contents:
      - index.qmd
      - section: "基礎"
        contents:
          - lecture/01-osi-model/index.qmd
          - lecture/02-ip-address/index.qmd
      - section: "名前解決"
        contents:
          - lecture/03-dns/index.qmd
      - glossary.qmd
```

フォルダを平らに保つのは、まとまりを組み替えてもユニットのフォルダ名とIDが変わらないようにするためです。1ページが長くなったときは、階層を深くせずにユニットを分けます。

## 名前の規則

名前は次の規則で付けます。リポジトリ名は、`new` が初期化のときにこの規則で提案します。

| 対象 | 規則 | 例 |
| --- | --- | --- |
| リポジトリ | `course-<テーマ>` | `course-network-basics`、`course-dns` |
| テーマ | 英語で1〜3語。小文字、数字、ハイフンのみ | `bigquery-internals` |
| ユニットのフォルダ | `<2桁の番号>-<短い英語名>`。番号はサイドバーの並び順 | `03-dns` |
| ユニットのID | フォルダ名と同じ | `03-dns` |
| ハンズオンのフォルダ | `<短い英語名>`。ユニットとは別に付ける | `dig-trace` |
| 図のID | ユニット内の連番 | `F1`、`F2` |
| 素材のID、概念のID | 教材の中の連番。番号は使い回さない | `M1`、`C1` |
| 入れないもの | 日付、版番号、ローマ字 | — |

## フォルダの決まり

フォルダの使い方には、次の決まりを置きます。

| 決まり | 理由 |
| --- | --- |
| ルートのフォルダ名は `lecture/` と `handson/` に固定する | どの教材でも同じ構成になり、スキルと検査をそのまま使える |
| `handson/` はページにしない | `_quarto.yml` でビルドの対象を表紙・用語集・`lecture/` に限定する。実行結果は `lecture/` のページから読み込める（この構成で確認済み） |
| 作業用のファイルは名前を `_` で始める | Quartoがページにしない（この構成で確認済み） |
| ページで使う出力は `assets/` に置く | 原稿と出力を分ける。動画は設定でコピー対象に指定する |
| `_kit/` は手で編集しない | プラグインの更新で上書きするため。変更はプラグイン側で行う |
| 役割ごとに書き込む場所を決める | 担当外のファイルを変えさせない |
| `library/` は既存の学習ライブラリと同じ約束にする | doc-ingest で取り込んだ資料をそのまま使える |

## 制作環境

`.devcontainer/` の目的は、同じ環境の再現です。プラグインのひな形を `new` が初期化のときにコピーして作ります。リポジトリを取得してコンテナで開けば、教材のビルドも、Claudeへの質問も、同じ環境でできます。

| 入れるもの | 方法 | 目的 |
| --- | --- | --- |
| Quarto・Manim・Matplotlib・日本語フォント・Python | Dockerfileで版を固定する | 誰が作っても同じ出力にする |
| 図のスクリプトで使うライブラリ | `requirements.txt` で版を固定し、`postCreateCommand` で入れる | 教材ごとに要るものだけを入れる。Dockerfileのビルドからは教材のファイルが見えないため |
| PyYAML | Dockerfileで版を固定する | 状態ファイルの検査 |
| Playwright（Chromium） | Dockerfileで版を固定する | ページの見た目の照合と、横幅のはみ出しの検査 |
| Claude Code | Dev Container Feature で入れる。版は固定せず、最新版を使う | コンテナの中で教材を作り、質問しながら学ぶ |
| サインインの情報 | `~/.claude` を教材ごとの名前付きボリュームに保存し、`CLAUDE_CONFIG_DIR` で設定の保存先もそこに向ける | コンテナを作り直しても再サインインしない。教材どうしで設定や会話の履歴が混ざらない |
| `courseware` プラグイン | `.claude/settings.json` に登録し、`devcontainer.json` の `postCreateCommand` で導入する | リポジトリを開いた人が同じスキルを使える |
| QuartoのVS Code拡張 | `devcontainer.json` で指定する | プレビューに使う |
| Git | 土台のイメージに含める | 版の管理 |
| Gitの設定と認証 | Dev Containers拡張が手元の `.gitconfig` と認証情報を引き継ぐ | コンテナからpushする |
| `gh` | Dev Container Feature（`github-cli`）で入れる | リポジトリとプルリクエストの操作 |
| `gh` の認証 | `~/.config/gh` を教材ごとの名前付きボリュームに保存する。`git push` はVS Codeが手元の認証情報を渡すので、サインインは要らない。`gh` のコマンドを使うときだけ `gh auth login` する（段階1-10で確認） | コンテナを作り直しても再サインインしない |
| Node.js | Dev Container Feature（`node`）で入れる | 今は使わない。段階3のコマ送りで要否を決める |

Featureの正確な版は `devcontainer-lock.json` に記録し、ひな形に含めて配ります。Dev Containersが自動で作るファイルなので、Featureの指定を変えたときは作り直します。

D2は入れません（段階2-5で、構成図をSVGで直接描くと決めた）。日本語フォントは、Manim と図のスクリプトが使うOS側の書体（Noto Sans JPとRoboto Mono）で、ページに同梱する書体とは別に入れます。

プラグインの開発も、同じ定義のコンテナで行います。教材と同じ環境で試すことで、手元とコンテナの違いによる不具合を防ぐためです。Dockerfileはひな形のものを直接参照し、開発用の追加は、手元のプラグインのフォルダを読み込む設定（環境変数 `CLAUDE_CODE_PLUGIN_DIRS`）だけにします。

Claudeの隔離は主目的にしません。Claudeが実行するコマンドはコンテナの中で動きますが、リポジトリのファイルは手元と共有されるためです（[公式：開発コンテナ](https://code.claude.com/docs/en/devcontainer)）。隔離のためのDocker Sandboxesは併用しません。公式ドキュメントに、devcontainerとの併用もWSL2での対応も記載がないためです（2026-12-20に確認。実機では試していません）。

学習中の質問には、教材リポジトリの `CLAUDE.md` に書いた決まりで答えます。ページと `library/sources/` を検索してから答え、出典を示すか、教材と資料にないことを最初に伝える決まりです。質問のための専用スキルは設けません。

`CLAUDE.md` に書くだけでは、一般的な話題の質問で検索せずに答えることがあります（段階1-10で確認）。そのため、プラグインのフック（`UserPromptSubmit`）で、依頼のたびに「質問なら `CLAUDE.md` の手順で答える」という1文を渡します。渡すのは、`_plan/course.yml` があるフォルダで作業しているときだけです。

コンテナを使わない場合に備えて、ツールの版を確認するスクリプトを `_kit/tools/` に置き、ビルドの前に実行します。

書籍などの元資料は著作物なので、Gitでは管理しません。`library/` を `.gitignore` に指定し、必要なら別の非公開リポジトリで管理します。

教材は `quarto preview` で手元のブラウザーに表示します。VS Codeでは「Quarto: Preview」を使うと、エディタの横に表示できます。ほかの人に渡すときは、リポジトリを共有するか、ビルド結果のフォルダ（`_site/`）を渡します。

`_site/` のファイルを直接開くと、本文と数式は読めますが、検索の結果と用語集の「元のページに戻る」は出ません。ふだん読むときは `quarto preview` を使います。

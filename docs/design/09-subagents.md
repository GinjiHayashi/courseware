# サブエージェントの構成

役割は9つに分け、それぞれに読み込むスキルと書き込める場所を決めます。対話と本文の執筆は、サブエージェントに出さずメインエージェントが担当します。質問と修正のやり取りそのものが学習になるためです。

| 役割 | 仕事 | 読み込むスキル | 書き込む場所 | モデル（初期値） |
| --- | --- | --- | --- | --- |
| `source-ingester` | 手元の資料を構造化する | `ingest` | `library/sources/` | sonnet |
| `researcher` | 依頼された調査を行い、根拠を集める | `research` | `library/` | sonnet |
| `illustrator` | 静的な図を作る。必要ならPythonで計算し、グラフを生成する | `figure-static`、`design-system` | `_figures/`、`assets/` | opus |
| `js-animator` | コマ送りアニメーションを作る | `anim-js`、`design-system` | `_figures/`、`assets/` | opus |
| `manim-animator` | 解説動画を作る | `anim-manim`、`design-system` | `_figures/`、`assets/` | opus |
| `handson-builder` | 演習を作り、実際に動かす | `handson` | `handson/` | sonnet |
| `fact-checker` | 本文と図の事実と、情報の抜けを確認する | `fact-check`、`research` | なし（指摘を返す） | opus |
| `ja-editor` | 日本語を校正する | `writing` | なし（指摘を返す） | opus |
| `page-qa` | ビルドして表示を確認する | `page-qa` | なし（指摘を返す） | sonnet |

モデルは、精度が要る作図と検証を上位に、読む量が多い調査を中位に置いた初期値です。試作の結果を見て変える前提にします。全役割が `contract` も読み込みます。

設計に効く仕様は次の4点です（[公式：サブエージェント](https://code.claude.com/docs/en/sub-agents)）。

| 仕様 | 設計での扱い |
| --- | --- |
| `skills` に書いたスキルは、起動時に全文が読み込まれる | 役割ごとに必要なスキルだけを指定する |
| メインが読み込んだスキルは引き継がれない | 必要なスキルは役割の定義に必ず書く |
| プラグインの役割では `hooks`・`mcpServers`・`permissionMode` が無視される | この3つに頼る設計にしない |
| 入れ子の呼び出しは既定で3層まで可能 | 追跡しやすいよう1層に限る（`Agent` を使わせない） |

プラグインの役割では、書き込める場所をフォルダ単位で制限できません（`permissionMode` と `hooks` が無視されるため）。書き込む場所は役割の定義に書き、役割が終わったあとにメインが `git status` で確かめます。決まった場所の外の変更があれば、元に戻してユーザーに伝えます。道具は `tools` で絞り、`Agent` と `Skill` は渡しません（段階2-2で決定）。

作図役は、検査で落ちたら自分で直します。直すのは3回までで、それでも通らなければ未解決として報告します。

検査役の3つは直さずに指摘だけを返し、反映するかはメインとユーザーが決めます。同時に動かす数は既定で1とし、並列にするかは作業の前に確認します。

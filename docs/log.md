# 作業の記録

ステップが終わるたびに、新しい記録を下に足します。最後の記録が現在地です。

## 段階0-1：リポジトリの作成（2026-12-20）

- `GinjiHayashi/courseware` と `GinjiHayashi/ghayashi-plugins` を公開リポジトリとして作成した。形式はSHA-1
- 両方の `main` に、READMEだけの最初のコミットを入れた
- 目録を別リポジトリに分ける構成（`git-subdir`）は、手元のリポジトリで導入と更新が動くことを確かめた。GitHub上とVS Code拡張での確認は段階1-1で行う

## 段階0-2：設計書の配置（2026-12-20）

- 設計書を15章に分けて `docs/design/` に置いた（PR #1）
- 設計書の正本はこのリポジトリに移った。Claude上の設計書は更新しない

## 段階0-3：試作の配置（2026-12-20）

- 試作を `prototype/` に置いた（PR #2）。予定に加えて `prototype/animation/` を入れた
- 書体のファイルは入れていない。取得方法は `prototype/page-theme/fonts.md`

## 段階0-4：CLAUDE.md（2026-12-20）

- `CLAUDE.md`、`docs/log.md`、`docs/backlog.md` を作った
- 次は段階0-5（手元の環境の確認）

## 段階0-5：手元の環境の確認（2026-12-20）

| 道具 | 版・状態 |
| --- | --- |
| Claude Code | 2.1.353 |
| Docker | 29.5.2 |
| Dev Containers拡張 | 導入済み（VS Codeの拡張機能の画面で確認） |
| `gh` | 2.103.3。`GinjiHayashi` でサインイン済み |

- 段階0は完了。次は段階1-1（プラグインの骨組み）。手元のVS Codeで新しいセッションを始めて進める

## 段階0の追加：開発環境の見直し（2026-12-20）

- プラグインの開発も教材と同じdevcontainerで行うと決めた。段階1のdevcontainerを1-2に繰り上げ、キットとサイトのひな形を1-3と1-4にずらした
- 設計書の制作環境に、Git、Gitの認証、`gh` とその認証、Node.jsを足した
- 次は段階1-1（プラグインの骨組み）。1-1だけ手元のWSL2で行い、1-2以降はコンテナの中で進める

## 段階1-1：プラグインの骨組み（2026-12-20）

- `plugin.json` と、準備中と答えるだけの `new` スキルを作った（PR #6）。目録は `ghayashi-plugins` の `marketplace.json`（同リポジトリのPR #1）
- 版は `plugin.json` だけに書き、目録には書かない。目録は `main` を指し、版を上げるまで利用側に更新は届かない
- `claude plugin validate` が通り、手元のフォルダの直接読み込みと、目録からの導入の両方で `/courseware:new` が応答した（コマンドラインとVS Code拡張）
- 版を `0.1.1` に上げ（PR #7）、`claude plugin update courseware@ghayashi-plugins` で更新が届くことを確かめた
- 手元のフォルダを直接読み込む方法は、コマンドラインでは `--plugin-dir`、VS Code拡張では設定 `claudeCode.environmentVariables` の `CLAUDE_CODE_PLUGIN_DIRS`
- 残した課題は `docs/backlog.md` に書いた（ライセンス、目録の登録にSSHが使われる点）
- 次は段階1-2（開発環境：devcontainer）。1-2以降はコンテナの中で進める

## 段階1-2：開発環境（2026-12-20）

- 定義は `plugins/courseware/templates/devcontainer/`（教材のひな形）と `.devcontainer/`（このリポジトリ用。Dockerfileはひな形を直接参照）（PR #9）
- 設計書に、Playwrightの追加、サインイン情報を教材ごとに分けること、Docker Sandboxesを使わないことを書いた
- 手元のWSL2からコマンドでビルドし、各道具の版、日本語入りのQuarto・D2・Manimの出力、Chromium、手元のプラグインの読み込みを確かめた。イメージは約7GB
- 書体は、標準と太字に分けたファイルを入れる。配布元の可変フォントのままだと、D2の文字が極細になるため
- 目録は、SSHの鍵がないコンテナでも登録できた。`GinjiHayashi/ghayashi-plugins` の形では自動でHTTPSに切り替わり、`https://` のURLでも登録できる
- コンテナの中で、`/courseware:new` の応答（VS Code拡張）、`git push` と `gh` によるプルリクエストの作成を確かめた
- コンテナを作り直しても、Claude Codeと `gh` のサインイン、Claude Codeの会話の履歴が残った
- 次は段階1-3（キット：トークンとテーマ）

## 段階1-3：キットのトークンとテーマ（2026-12-20）

- `plugins/courseware/kit/` に、`tokens.json`、SCSSの変数の生成、ページのテーマ、コードの配色、書体を作った（PR #11）。生成したSCSSはコミットしない
- キットのスクリプトはPythonで書く。Node.jsはD2.jsのように必要なものだけに使う
- 見本サイトと確認スクリプトは `tests/kit/` に置いた。`python tests/kit/check.py` で、2色×ライトとダークのビルド、撮影、176項目の検査をする。すべて合格した
- コードの配色は、試作の値が公式と違ったので、GitHub Light Default / Dark Default の値に直した
- ライトの淡い背景は、ベースカラーの7%にした。8%では `#1f7a8c` の「補足」の文字がコントラスト比4.5に届かないため
- 出典の番号は丸で囲まない。見出しを「出典」と書くと自動でこの形になる
- 次は段階1-4（ひな形：サイトとユニット）。着手のときに、表紙のレイアウトと検索の候補をすべて実際に作り、見比べて決める（`docs/backlog.md`）

## 段階1-4：ひな形（サイトとユニット）（2026-12-20）

- `plugins/courseware/templates/` に、サイト（設定、表紙、用語集、`CLAUDE.md`、プラグインの登録）とユニットのひな形を作った（PR #13）
- 表紙は「教材の説明、全体像、章ごとの一覧」の順にした。章の一覧は、サイドバーの設定と各ページの `description` から生成する。説明が足りないとビルドを止める
- 検索はQuartoの標準のものを使い、サイドバーの上に置いた
- 数式はKaTeXをキットに同梱して表示する。Quartoの既定のMathJaxは、外部から読み込むため使わない
- `.claude/settings.json` に登録しただけでは、プラグインは導入されない。コンテナを作るときの自動導入は段階1-6で作る
- `_site/` のファイルを直接開くと、検索の結果と「元のページに戻る」は出ない。ふだんは `quarto preview` で読む
- 見本の教材と確認スクリプトは `tests/site/` に置いた。`python tests/site/check.py` の96項目と、`python tests/kit/check.py` の180項目がすべて合格した
- 次は段階1-5（`contract` スキル）

## 段階1-5：`contract` スキル（2026-12-20）

- `plugins/courseware/skills/contract/` に、フォルダ構成、状態ファイルの書式、名前の規則をまとめた（PR #15）。メニューには出さず、Claudeが必要なときに読む
- 教材全体の状態は `_plan/course.yml`、ユニットの状態は `_unit.yml` に書く。`stage` は、いま取り組んでいる段階を指す
- 図を置く節は、番号ではなく見出しで書く。番号だと、節を並べ替えたときに別の節を指しても気づけないため
- 検査は `kit/tools/check_contract.py`。教材に複製されるので、プラグインがなくても動く。リポジトリ名と、日付、版番号、ローマ字の有無は検査しない
- 状態ファイルを読むため、PyYAML 6.0.5をDockerfileに足した。コンテナを作り直して動くことを確かめた
- `python tests/contract/check.py` で、正しい例13通りを受け付け、崩した例28通りをはじいた
- 次は段階1-6（`new`：初期化）

## 段階1-6：`new` の初期化（2026-12-20）

- `/courseware:new` で教材名とベースカラーを答えると、教材のリポジトリができるようにした（PR #17）。ファイルの作成と最初のコミットは `init_course.py` が行い、失敗したら何も残さない
- 手元に必要なものにPython 3を足した。別のGitリポジトリの中には作らない
- プラグインは `devcontainer.json` の `postCreateCommand` で自動で導入する
- `devcontainer-lock.json` をひな形に含めた。含めないと、コンテナを作るたびに未コミットのファイルが残るため
- 手元（WSL2）で `course-sandbox` を作り、コンテナで開いて、プラグインの導入と警告のないビルドを確かめた。確認後に削除した
- プラグインの版を `0.2.0` に上げ、手元に更新が届いた
- GitHubのリポジトリの作成とpushは、まだ試していない。段階1-10で確かめる（`docs/backlog.md`）
- 次は段階1-7（`new`：計画と本文）

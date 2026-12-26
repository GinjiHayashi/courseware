---
name: contract
description: 教材リポジトリのフォルダ構成、状態ファイル（_plan/course.yml、_unit.yml）の書式、名前とIDの規則。教材のファイルを作る、動かす、名前を付ける、状態を読み書きするときに読む。
user-invocable: false
---

# 教材リポジトリの約束

教材のどこに何を置き、状態をどう書き、どう名付けるかの決まりです。必要なものだけを読んでください。

| すること | 読むもの |
| --- | --- |
| ファイルやフォルダを作る、動かす | [フォルダ構成](${CLAUDE_SKILL_DIR}/references/folders.md) |
| `_plan/course.yml`、`_unit.yml` を読み書きする | [状態ファイル](${CLAUDE_SKILL_DIR}/references/state-files.md) |
| リポジトリ、ユニット、図に名前を付ける | [名前の規則](${CLAUDE_SKILL_DIR}/references/names.md) |

## いつも守ること

- `_kit/` と `_chapters.md` は手で編集しない。編集の道具での書き込みはフックが止め、コマンドでの `_kit/` の書き換えは `check_contract.py` が見つける
- 自分の担当の場所だけに書き込む
- 状態ファイルに、決まりにない項目や値を足さない

## 検査

構成、状態ファイル、名前のどれかを変えたら、教材リポジトリのルートで実行します。問題があれば、直す場所が一覧で出ます。

```bash
python _kit/tools/check_contract.py
```

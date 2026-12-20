---
name: outline
description: 教材の計画の作り方。素材の棚卸し、知識マップ、ユニット一覧、ライブラリの一覧、ユニットの構成の書式と決め方。教材の計画や構成を作るとき、直すときに読む。
user-invocable: false
---

# 教材の計画と構成

何をどの順で教えるかを決める資料の作り方です。作る段階のものだけを読んでください。

| 作るもの | 読むもの |
| --- | --- |
| 棚卸し `_plan/materials.md` | [棚卸し](${CLAUDE_SKILL_DIR}/references/materials.md) |
| 知識マップ `_plan/knowledge-map.md` | [知識マップ](${CLAUDE_SKILL_DIR}/references/knowledge-map.md) |
| ユニット一覧 `_plan/units.md` | [ユニット一覧](${CLAUDE_SKILL_DIR}/references/units.md) |
| ライブラリの一覧 `_plan/libraries.md` | [ライブラリの一覧](${CLAUDE_SKILL_DIR}/references/libraries.md) |
| ユニットの構成 `_notes/outline.md` | [構成](${CLAUDE_SKILL_DIR}/references/outline.md) |

## 表の書き方

- 列の名前と順序は変えない。スクリプトが読む
- 空の欄は作らず、ないときは `—` と書く
- IDを並べるときは「、」で区切る（例：`C1、C2`）
- 表の中で `|` は使わない
- IDは付けたら変えない。行を消しても、番号は使い回さない

書いたら、教材のルートで `python _kit/tools/check_contract.py` を実行し、合格してからユーザーに見せます。

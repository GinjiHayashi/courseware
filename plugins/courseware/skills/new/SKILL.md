---
name: new
description: 学習教材を新しく作る。続きから進めるときも使う
disable-model-invocation: true
---

# 新規作成

呼ばれるたびに今の状態を確かめ、**次の1段階だけ**を進めて止まります。本文だけは、節を承認するたびに、同じ会話のまま次の節へ進みます。

## 1. 今の状態を確かめる

次を実行して、結果で分かれます。

```bash
[ -f _plan/course.yml ] && cat _plan/course.yml || echo "教材なし"
{ [ -f /.dockerenv ] || [ -n "${REMOTE_CONTAINERS:-}" ]; } && echo "コンテナの中" || echo "コンテナの外"
```

| 教材 | 場所 | すること |
| --- | --- | --- |
| なし | 外 | 初期化を始める。[初期化の手順](${CLAUDE_SKILL_DIR}/references/init.md) を読んで従う |
| なし | 中 | 何も作らずに止まる。「初期化はコンテナの外で行います。手元のフォルダでClaude Codeを開いて、`/courseware:new` を呼んでください」と伝える |
| あり | 外 | 教材名と今の段階を示して止まる。「続きはコンテナの中で進めます。VS Codeでこのフォルダを開き、『Reopen in Container』を実行してください」と伝える |
| あり | 中 | 教材名と今の段階を示して、次へ進む（下の「2」） |

## 2. 次の段階へ進む

`_plan/course.yml` の `stage` で分かれます。

| `stage` | すること |
| --- | --- |
| `done` より前 | [教材の計画](${CLAUDE_SKILL_DIR}/references/course-plan.md) を読んで、今の段階を進める |
| `done` | [ユニットの制作](${CLAUDE_SKILL_DIR}/references/unit.md) を読んで、作りかけのユニットか、次のユニットを進める |

次に作るユニットは、まだ完了していないもののうち、優先度がいちばん高いものです。同じ優先度なら、表の上の行を先にします。

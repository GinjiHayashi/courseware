---
name: writing
description: 教材のページの書き方。構成の部分、節の書き出し、日本語の基準、太字、用語集、出典、数式。ページの本文を書くとき、直すとき、校正するときに読む。
user-invocable: false
---

# ページの書き方

文章は短く保ちます。短くするのは表現で、情報は減らしません。

| すること | 読むもの |
| --- | --- |
| ページや節を書く | [ページと節](${CLAUDE_SKILL_DIR}/references/page.md) と [日本語の基準](${CLAUDE_SKILL_DIR}/references/japanese.md) |
| 用語、出典を書く | [用語集と出典](${CLAUDE_SKILL_DIR}/references/glossary-sources.md) |
| 数式を書く | [数式](${CLAUDE_SKILL_DIR}/references/math.md) |

コマンド、表、補足、確認問題などのMarkdownの形は、`courseware:design-system` にあります。

## いつも守ること

- 根拠は `library/sources/` の資料にする。**資料にない説明を、一般的な知識で補わない**。足りないときは、書く前に止まって尋ねる
- 資料の文をそのまま写さない。読者に向けて書き起こし、出典を付ける。原文が要るときは、引用（`>`）にする
- 「必ず入れる」素材の情報を落とさない
- 数値、仕様、引用は、資料の値をそのまま使う
- 教材の日本語を書いたり直したりしたら、**必ず** `yomiyasu:yomiyasu` で整える。手順は「日本語の基準」の「yomiyasuで整える」にある。1文だけの直しでも省かない

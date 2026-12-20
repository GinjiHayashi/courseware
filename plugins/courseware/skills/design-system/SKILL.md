---
name: design-system
description: 教材の見た目の決まりと、ページ部品のMarkdownの書き方。コマンドと出力、コード、表、補足、確認問題。ページの部品を書くとき、色や書体を扱うときに読む。
user-invocable: false
---

# デザインの決まり

見た目は、キットのテーマが決めます。ページには、決まった形のMarkdownだけを書きます。

- ページに色、文字の大きさ、余白を書かない。`style` 属性と、ページごとのCSSは使わない
- 色や書体の値は `_kit/tokens.json` だけにある。`_kit/` は手で編集しない
- 囲みは「補足」の1種類だけ。ほかの色付きの囲みは使わない

部品の書き方は [ページ部品](${CLAUDE_SKILL_DIR}/references/page-parts.md) にあります。

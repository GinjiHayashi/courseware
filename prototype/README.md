# 試作

設計を決めるために作った試作です。実装では見本として使い、そのままは写しません。設計書の決まりに合わせて作り直します。

## 設計書との対応

| フォルダ | 内容 | 設計書の章 | 使う段階 |
| --- | --- | --- | --- |
| `page-theme/` | ページのテーマ、コードの色分け、用語集の戻るリンク、見本ページ | [デザインの再現性](../docs/design/11-design-system.md)、[ページの書き方](../docs/design/06-page-writing.md) | 段階1 |
| `d2/` | 構成図の規則、配色の生成、ビルドと検査のスクリプト、アイコン | [図解の使い方](../docs/design/05-figures.md) | 段階2 |
| `animation/convolution/` | 畳み込みのコマ送り（JavaScript）と動画（Manim） | [図解の使い方](../docs/design/05-figures.md) | 段階3 |
| `animation/mlp/` | 2-2-1 MLPの学習のコマ送りと動画、学習スクリプト | [図解の使い方](../docs/design/05-figures.md) | 段階3 |
| `previews/` | 決定のときに見比べた見本の画像 | 各章 | 照合用 |

## ファイルごとの補足

| ファイル | 補足 |
| --- | --- |
| `page-theme/base.scss` | 色と書体の変数。Quartoのテーマ指定では最後に並べる |
| `page-theme/course.scss` | 決定済みの見た目。比較用の案（用語リンクの `.t-a`〜`.t-e` など）も残っている。採用は `.t-b` |
| `page-theme/github-light-default.theme` | 色の値は未確認。段階1-3で公式の定義と照合する |
| `page-theme/sidebar-numbering.css` | サイドバーの番号付け（採用した案） |
| `page-theme/fonts.md` | 書体の取得方法。書体のファイルはnpmから取り直す |
| `d2/tools/mkfont.py` | 試作環境の書体のパスに依存している |
| `animation/convolution/ojs-conv.qmd` | Observable JS版。不採用だが比較のために残す |

## 見本の画像

| 画像 | 決めたこと |
| --- | --- |
| `base-color-preview.png` | ベースカラー2色 |
| `font-preview.png`、`design-preview.png` | 書体、文字サイズ、余白、コードと表 |
| `list-preview.png` | 箇条書きと番号付きリスト |
| `dark-preview.png` | ダークモード |
| `parts-preview.png`、`parts2-preview.png` | TL;DR、補足、確認問題、図の説明、出典 |
| `diagram-tools-preview.png` | 構成図の道具の比較（D2を採用） |
| `d2-data-flow.png`、`d2-operations.png` | D2の構成図の見本 |
| `sidebar-preview.png`、`sidebar-preview2.png` | サイドバーの番号付け |
| `glossary-back-preview.png`、`glossary-back-preview2.png` | 用語集の戻るリンク |
| `term-link-preview.png` | 本文の用語リンク（B案を採用） |

# courseware 設計書

学習教材づくりの手順を、1つのClaude Codeプラグイン（`courseware`）にまとめる設計です。教材は1テーマにつき1つのリポジトリで作り、Quartoでサイドバーつきのサイト形式に仕上げます。Webには公開しません。ユーザーが直接使うスキルは「新規作成」と「変更」の2つに絞り、デザインは「トークン・部品・機械チェック・環境の固定」の4つで再現性を保ちます。

この設計書が正本です。変更するときは、先にこの設計書を直し、プルリクエストで承認を受けます。

## 目次

| 章 |
| --- |
| [設計方針](01-principles.md) |
| [全体構成](02-architecture.md) |
| [新規作成の流れ](03-new-flow.md) |
| [変更の流れ](04-change-flow.md) |
| [図解の使い方](05-figures.md) |
| [ページの書き方](06-page-writing.md) |
| [ハンズオン](07-handson.md) |
| [スキルの構成](08-skills.md) |
| [サブエージェントの構成](09-subagents.md) |
| [オーケストレーション](10-orchestration.md) |
| [デザインの再現性](11-design-system.md) |
| [教材リポジトリの構成](12-course-repo.md) |
| [Gitの運用とCI](13-git.md) |
| [拡張の仕組みと導入の順序](14-rollout.md) |
| [決まったこと](15-decisions.md) |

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

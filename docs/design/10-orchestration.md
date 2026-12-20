# オーケストレーション

進行は、メインエージェントが `new` と `change` のスキルに従って行います。`new` は呼ばれるたびに状態ファイルを読み、次の1段階だけを実行して、関門で止まります。状態がファイルにあるので、会話を閉じても続きから再開できます。

```yaml
# lecture/<ユニット>/_unit.yml
id: 03-dns
title: DNSの名前解決
stage: figures   # outline → draft → figures → handson → review → done
figures:
  - { id: F1, type: svg,   status: approved, section: 2 }
  - { id: F2, type: js,    status: draft,    section: 3, data: F2/data.json }
  - { id: F3, type: manim, status: todo,     section: 3, data: F2/data.json }
handson: [dig-trace]   # このページで使う演習
```

サブエージェントとの受け渡しは、3つのファイルの形に固定します。

| 受け渡すもの | 中身 | 場所 |
| --- | --- | --- |
| 指示書 | 伝えたいこと、必ず含める情報、図にする理由、種類の目安、使うデータ | `_figures/<図ID>/brief.md` |
| 成果物 | 原稿（`.d2`・`.svg`・`.js`・`.py`）と出力 | `_figures/<図ID>/`、`assets/` |
| 報告 | 作ったもの、検査の結果、未解決の点 | 返答（メインが記録） |

指示書には「何を伝えたいか」を書き、配置や表現の細部は指定しません。表現は作図役が自由に決め、色・書体・読みやすさの基準だけを守ります。

図の種類は「図解の使い方」の目安で選び、種類に応じた作図役に渡します。

プラグインにはスクリプトで多数のエージェントを動かす「ワークフロー」も同梱できます。ただし実行中にユーザーの入力を受けられないため、関門のある制作には使いません（[公式：ワークフロー](https://code.claude.com/docs/en/workflows)）。全ユニットの再検査や、デザイン変更後の全図の作り直しのような一括処理に、後の段階で使います。

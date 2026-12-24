# オーケストレーション

進行は、メインエージェントが `new` と `change` のスキルに従って行います。`new` は呼ばれるたびに状態ファイルを読み、次の1段階だけを実行して、関門で止まります。状態がファイルにあり、関門ごとにGitHubへ送るので、別のスレッドでも続きから再開できます。

```yaml
# lecture/<ユニット>/_unit.yml
id: 03-dns
title: DNSの名前解決
stage: figures   # outline → draft → figures → handson → review → done
figures:
  - { id: F1, type: svg,   status: approved, section: 問い合わせの流れ }
  - { id: F2, type: js,    status: draft,    section: キャッシュの働き, data: F2/data.json }
  - { id: F3, type: manim, status: todo,     section: キャッシュの働き, data: F2/data.json }
handson: [dig-trace]   # このページで使う演習
```

`stage` には、いま取り組んでいる段階を書きます。`section` には図を置く節の見出しを書きます。番号で書くと、節を並べ替えたときに別の節を指しても気づけないためです。

教材全体の進み具合は、`_plan/course.yml` に書きます。

```yaml
# _plan/course.yml
title: ネットワーク基礎
stage: sources   # initialized → sources → ingest → materials → knowledge-map → units → libraries → done
```

2つのファイルの書式は `_kit/tools/check_contract.py` で検査します。図の節と見出しの照合は本文を書き終えた `figures` から、演習のフォルダがあるかの確認は `review` から行います。それより前は、まだ作っていないことがあるためです。

サブエージェントとの受け渡しは、3つのファイルの形に固定します。

| 受け渡すもの | 中身 | 場所 |
| --- | --- | --- |
| 指示書 | 伝えたいこと、必ず含める情報、図にする理由、種類の目安、使うデータ | `_figures/<図ID>/brief.md` |
| 成果物 | 原稿（`.py`・`.js`）と出力。原稿は図のIDで名付け（`F1.py`）、出力はライト用とダーク用（`F1-light.svg`、`F1-dark.svg`）。指摘を受けて作る3案は `candidates/` に置く | `_figures/<図ID>/`、`assets/` |
| 報告 | 作ったもの、検査の結果、未解決の点 | 返答（メインが記録） |

指示書は、プラグインのひな形（`templates/figure/brief.md`）から書きます。指示書には「何を伝えたいか」を書き、配置や表現の細部は指定しません。表現は作図役が自由に決め、色・書体・読みやすさの基準だけを守ります。

図の種類は「図解の使い方」の目安で選び、種類に応じた作図役に渡します。

プラグインにはスクリプトで多数のエージェントを動かす「ワークフロー」も同梱できます。ただし実行中にユーザーの入力を受けられないため、関門のある制作には使いません（[公式：ワークフロー](https://code.claude.com/docs/en/workflows)）。全ユニットの再検査や、デザイン変更後の全図の作り直しのような一括処理に、後の段階で使います。

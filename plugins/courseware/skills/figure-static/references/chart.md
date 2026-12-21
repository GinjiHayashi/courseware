# グラフの書き方

統計や機械学習の解説では、Pythonのスクリプトで計算し、その結果からグラフを作ります。Matplotlib を使います。

## スクリプトの形

スクリプトは `lecture/<ID>/_figures/F1/F1.py` に置きます。入力のデータも同じフォルダに置きます。スクリプトはグラフを描くだけにして、保存はしません。保存と配色は `build_chart.py` が行います。

```python
# 伝えたいこと：正規分布では、平均から標準偏差1つ分の幅に、データのおよそ68%が入る
import matplotlib.pyplot as plt
import numpy as np

data = np.random.normal(loc=50, scale=10, size=2000)
mean, sd = data.mean(), data.std()
inside = np.mean(np.abs(data - mean) <= sd)
print(f"平均 {mean:.1f}、標準偏差 {sd:.1f}、1標準偏差の幅に入る割合 {inside:.1%}")

fig, ax = plt.subplots()
ax.axvspan(mean - sd, mean + sd, color=COLORS["ordered"][2], alpha=0.5, linewidth=0)
ax.hist(data, bins=40, color=COLORS["axis"])
ax.axvline(mean, color=COLORS["accent"])
ax.set_xlabel("値")
ax.set_ylabel("件数")
```

## 決まり

| 項目 | 決まり |
| --- | --- |
| 色 | 色の名前やコードを書かない。`COLORS` から取る。何も指定しなければ、種類の違う系列の色が順に付く |
| 伝えたい点や線 | `COLORS["accent"]`。それ以外は `COLORS["ink"]`（黒系）や `COLORS["axis"]`（灰色）で描く |
| 種類の違う系列 | 4つまで。`COLORS["series"]` の順に使う。5つ以上になるなら、図を分けるか、まとめる |
| 順序のある系列 | `COLORS["ordered"]`。前ほど目立つ |
| 文字の大きさ | `fontsize` を書かない。スタイルで14pxになる。12〜18pxの外にすると、ビルドで止まる |
| 図の大きさ | `figsize` は書かないのが基本。幅は760pxで、高さだけ変えたいときは `plt.subplots(figsize=(760 / 72, 高さpx / 72))` |
| 格子、上と右の軸線 | 使わない（スタイルで消してある） |
| 乱数 | 種はビルドで 0 に固定される。スクリプトで別の種を指定しない |
| 数値 | 図や本文に書く数値は、スクリプトの出力（`print`）から取る。計算せずに書かない |
| ライブラリ | Matplotlib と、`requirements.txt` にあるものだけを使う。足りないときは、作らずに報告する |
| 点が多いグラフ | 数千点を超える散布図などは、`--png` で画像にする |
| ダークモード | `MODE` で場合分けしない。同じスクリプトを、配色を変えて2回実行する |

## ビルドと検査

```bash
python _kit/tools/build_chart.py lecture/<ID>/_figures/F1/F1.py --out lecture/<ID>/assets
python _kit/tools/check_chart.py lecture/<ID>/assets/F1-light.svg lecture/<ID>/assets/F1-dark.svg --shot
```

`--shot` で保存された画像を Read で開き、ライトとダークの両方で、伝えたいことが見て取れるか、文字や線が重なっていないかを確かめます。

| 出た指摘 | 直し方 |
| --- | --- |
| 文字の大きさが外にあります | `fontsize` の指定を消す |
| 図の幅が表示幅より広い | `figsize` の幅を760px（`760 / 72`）以下にする |
| 配色にない色 | 色を `COLORS` から取る |
| 色覚で差が小さい | 系列を減らす。線の種類（`linestyle`）やマーカー（`marker`）を系列ごとに変え、色だけに頼らない |

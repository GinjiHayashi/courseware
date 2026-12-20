# MLP（2-2-1）の可視化

| ファイル | 役割 |
|---|---|
| `train.py` | データ生成と学習。`mlp.json`（点・重み・決定境界）を出力 |
| `mlp-anim.template.html` | JavaScript版。`__MLP_DATA__` を `mlp.json` の中身に置き換えて使う |
| `mlp_scene.py` | Manim版。`manim -qm mlp_scene.py MLPScene` で動画を書き出す |
| `index.qmd` / `viz.css` | 教材ページの原稿と見た目 |

手順：`python3 train.py 0.008` → JavaScript版のデータ差し込み → Manimで動画を書き出し → `quarto render`

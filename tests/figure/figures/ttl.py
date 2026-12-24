"""TTLの減り方（グラフ）。
伝えたいこと：TTLは処理のたびに減り、0になったデータグラムは捨てられる
"""

import io
import re

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402

from common import FAMILY, args, faces, palette  # noqa: E402

a = args()
c = palette(a.mode, "chart")
plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "ttl", "font.family": FAMILY, "font.size": 14,
                     "text.color": c["ink"], "axes.labelcolor": c["ink"], "xtick.color": c["ink"], "ytick.color": c["ink"],
                     "axes.edgecolor": c["axis"], "figure.facecolor": c["background"], "axes.facecolor": c["background"],
                     "axes.spines.top": False, "axes.spines.right": False})

steps = ["処理前", "1回目", "2回目", "3回目"]
values = [3, 2, 1, 0]
fig, ax = plt.subplots(figsize=(640 / 72, 300 / 72), dpi=72)
ax.bar(steps, values, color=[c["ordered"][3]] * 3 + [c["accent"]], width=0.55)
for x, v in enumerate(values):
    ax.text(x, v + 0.08, str(v), ha="center", va="bottom")
ax.annotate("0で捨てられる", xy=(3, 0.35), xytext=(3, 1.6), ha="center", color=c["accent"],
            arrowprops={"arrowstyle": "->", "color": c["accent"]})
ax.set_ylabel("TTLの値")
ax.set_yticks([0, 1, 2, 3])
fig.tight_layout(pad=2)

buffer = io.StringIO()
fig.savefig(buffer, format="svg", metadata={"Date": None})
svg = buffer.getvalue()
# 幅と高さを px にし、種類と書体を足す
svg = re.sub(r'width="([\d.]+)pt" height="([\d.]+)pt"', r'data-kind="chart" width="\1" height="\2"', svg, count=1)
used = "".join(re.findall(r">([^<>]+)</text>", svg))
svg = svg.replace("<defs>", f"<defs><style>{faces({400: used})}</style>", 1)
a.out.mkdir(parents=True, exist_ok=True)
a.path.write_text(svg, encoding="utf-8")

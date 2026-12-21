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
ax.axvline(mean, color=COLORS["accent"], linewidth=2)
ax.text(mean + sd + 1, ax.get_ylim()[1] * 0.9, f"平均±標準偏差に {inside:.0%}", color=COLORS["ink"])
ax.set_xlabel("値")
ax.set_ylabel("件数")

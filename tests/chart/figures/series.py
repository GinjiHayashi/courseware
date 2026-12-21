# 伝えたいこと：4つの系列を見分けられる（配色の見本）
import matplotlib.pyplot as plt
import numpy as np

x = np.arange(10)
fig, ax = plt.subplots()
for i, name in enumerate(["系列A", "系列B", "系列C", "系列D"]):
    ax.plot(x, x * (i + 1) * 0.5 + np.random.normal(0, 0.4, 10), marker="o", label=name)
ax.legend()
ax.set_xlabel("時間")
ax.set_ylabel("値")

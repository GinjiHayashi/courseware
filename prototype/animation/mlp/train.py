"""XOR型の2クラスデータで 2-2-1 のMLP（中間層・出力層ともシグモイド）を学習し、
各層の出力と決定境界をJSONに保存する。JavaScript版とManim版の共通データ。"""
import json
import numpy as np

sig = lambda z: 1 / (1 + np.exp(-z))
rng = np.random.default_rng(7)

# 4つの塊。右上と左下がクラス0、左上と右下がクラス1（直線では分けられない）
centers = [(1.2, 1.2, 0), (-1.2, -1.2, 0), (-1.2, 1.2, 1), (1.2, -1.2, 1)]
X, y = [], []
for cx, cy, c in centers:
    X.append(rng.normal([cx, cy], 0.38, size=(20, 2)))
    y += [c] * 20
X = np.vstack(X); y = np.array(y, float)

import sys
LAM = float(sys.argv[1]) if len(sys.argv) > 1 else 0.003
best = None
for seed in range(40):
    r = np.random.default_rng(seed)
    W1 = r.normal(0, 1, (2, 2)); b1 = r.normal(0, 1, 2)
    w2 = r.normal(0, 1, 2); b2 = r.normal()
    lr = 0.5
    for _ in range(6000):
        z1 = X @ W1.T + b1; h = sig(z1)
        p = sig(h @ w2 + b2)
        g = (p - y) / len(y)                 # 交差エントロピーの勾配
        gw2 = h.T @ g; gb2 = g.sum()
        gh = np.outer(g, w2) * h * (1 - h)
        gW1 = gh.T @ X; gb1 = gh.sum(0)
        lam = LAM  # 重みが大きくなりすぎないよう軽く正則化（図を見やすくするため）
        W1 -= lr * (gW1 + lam * W1); b1 -= lr * gb1; w2 -= lr * (gw2 + lam * w2); b2 -= lr * gb2
    p = sig(sig(X @ W1.T + b1) @ w2 + b2)
    loss = -np.mean(y * np.log(p + 1e-9) + (1 - y) * np.log(1 - p + 1e-9))
    acc = np.mean((p > .5) == y)
    if best is None or loss < best[0]:
        best = (loss, acc, W1.copy(), b1.copy(), w2.copy(), b2)
loss, acc, W1, b1, w2, b2 = best
print(f"loss={loss:.3f} acc={acc:.3f}")
print("W1", W1.round(2), "b1", b1.round(2), "w2", w2.round(2), "b2", round(b2, 2))

# 決定境界：中間層の空間では直線 w2・h + b2 = 0。それを入力空間へ逆算すると曲線になる
# 決定境界：入力空間の細かい格子で出力を計算し、0.5の等高線を折れ線として取り出す
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
g = np.linspace(-3, 3, 400); GX, GY = np.meshgrid(g, g)
G = np.stack([GX.ravel(), GY.ravel()], 1)
P = sig(sig(G @ W1.T + b1) @ w2 + b2).reshape(GX.shape)
cs = plt.contour(GX, GY, P, levels=[0.5])
segs = [p for p in cs.allsegs[0] if len(p) > 5]
def thin(sg, step=0.06):
    out = [sg[0]]
    for p in sg[1:]:
        if np.linalg.norm(p - out[-1]) >= step: out.append(p)
    return np.array(out)
xb = [thin(sg) for sg in segs]

json.dump({
    "points": [[*map(lambda v: round(float(v), 4), p), int(c)] for p, c in zip(X, y)],
    "W1": W1.round(4).tolist(), "b1": b1.round(4).tolist(),
    "w2": w2.round(4).tolist(), "b2": round(float(b2), 4),
    "boundary": [sg.round(4).tolist() for sg in xb],
    "accuracy": round(float(acc), 3),
}, open("mlp.json", "w"), separators=(",", ":"))
z1 = X @ W1.T + b1
print("z1 range", z1.min(0).round(1), z1.max(0).round(1), "boundary segs", [len(sg) for sg in xb])

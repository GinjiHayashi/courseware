"""2-2-1 MLP の各層の出力の推移を可視化する動画（Manim Community版）。

JavaScript版と同じ mlp.json（データと学習済みの重み）を使う。
描画: manim -qm mlp_scene.py MLPScene
"""
import json
import numpy as np
from manim import *

JP = "Noto Sans CJK JP"
BG, INK, MUTED = "#14171f", "#e4e7ee", "#8b93a3"
C0, C1, ACCENT = "#4a8cff", "#ff5a5a", "#ff8a00"

D = json.load(open("mlp.json"))
W, b, w, c = np.array(D["W1"]), np.array(D["b1"]), np.array(D["w2"]), D["b2"]
sig = lambda z: 1 / (1 + np.exp(-z))

PTS = np.array([p[:2] for p in D["points"]])
CLS = [p[2] for p in D["points"]]
JIT = np.array([((i * 37) % 80) / 80 * 1.2 - 0.6 for i in range(len(PTS))])


def stages(X, jit):
    """入力の点の配列を、5つの段階の座標の配列に変換する。"""
    z = X @ W.T + b
    h = sig(z)
    u = h @ w + c
    return [X, z, h, np.stack([u, jit], 1), np.stack([sig(u), jit], 1)]


S_PTS = stages(PTS, JIT)
GRID = []
for k in range(-3, 4):
    t = np.linspace(-3, 3, 61)
    for L in (np.stack([np.full_like(t, k), t], 1), np.stack([t, np.full_like(t, k)], 1)):
        GRID.append(stages(L, np.zeros(len(L)))[:3])
BOUND = [stages(np.array(sg), np.zeros(len(sg)))[:3] for sg in D["boundary"]]

VIEWS = [(-3.2, 3.2, -3.2, 3.2), (-11.5, 5, -11, 5.5), (-0.12, 1.12, -0.12, 1.12),
         (-2.6, 2.6, -1.2, 1.2), (-0.08, 1.08, -1.2, 1.2)]
# 画面上の描画領域（Manimの座標）
AX0, AX1, AY0, AY1 = -5.2, 2.6, -2.6, 2.4
RATIO = (AX1 - AX0) / (AY1 - AY0)


def fit(i):
    x0, x1, y0, y1 = VIEWS[i]
    if i >= 3:
        return np.array(VIEWS[i])
    wv, hv = x1 - x0, y1 - y0
    if wv / hv < RATIO:
        d = (hv * RATIO - wv) / 2; x0 -= d; x1 += d
    else:
        d = (wv / RATIO - hv) / 2; y0 -= d; y1 += d
    return np.array([x0, x1, y0, y1])


def smooth_pair(s):
    """連続値 s（0〜4）を、隣り合う段階の番号と補間率に分ける。"""
    a = int(np.clip(np.floor(s), 0, 3)); t = s - a
    return a, a + 1, smooth(t) if 0 < t < 1 else t


def to_screen(P, v):
    x = AX0 + (P[:, 0] - v[0]) / (v[1] - v[0]) * (AX1 - AX0)
    y = AY0 + (P[:, 1] - v[2]) / (v[3] - v[2]) * (AY1 - AY0)
    return np.stack([x, y, np.zeros(len(P))], 1)


def clip_runs(pts):
    """描画領域の外に出た点で折れ線を分割し、内側の区間だけを返す。"""
    inside = (pts[:, 0] >= AX0) & (pts[:, 0] <= AX1) & (pts[:, 1] >= AY0) & (pts[:, 1] <= AY1)
    runs, cur = [], []
    for p, ok in zip(pts, inside):
        if ok: cur.append(p)
        elif cur: runs.append(np.array(cur)); cur = []
    if cur: runs.append(np.array(cur))
    return [r for r in runs if len(r) > 1]


def jp(text, size=26, color=INK, weight=NORMAL):
    return Text(text, font=JP, font_size=size, color=color, weight=weight)


STEP_TEXT = [
    ("① 入力", "赤と青は直線1本では分けられない"),
    ("② 中間層：線形変換  z = Wx + b", "回転・拡大・平行移動。格子は平行なまま"),
    ("③ 中間層：シグモイド  h = σ(z)", "値を0〜1に押し込む非線形変換。格子が曲がる"),
    ("④ 出力層：線形変換  u = w·h + b", "2次元を1つの数にまとめる（縦のばらつきは表示用）"),
    ("⑤ 出力層：シグモイド  ŷ = σ(u)", "0〜1の確率。0.5以上を赤と判定する"),
]


class MLPScene(Scene):
    def construct(self):
        self.camera.background_color = BG
        s = ValueTracker(0)

        frame = Rectangle(width=AX1 - AX0, height=AY1 - AY0, stroke_color=MUTED, stroke_width=1.5,
                          stroke_opacity=0.5).move_to([(AX0 + AX1) / 2, (AY0 + AY1) / 2, 0])

        def view():
            a, bb, t = smooth_pair(s.get_value())
            return fit(a) * (1 - t) + fit(bb) * t, a, bb, t

        def lerp_pts(arrs, a, bb, t):
            return arrs[min(a, len(arrs) - 1)] * (1 - t) + arrs[min(bb, len(arrs) - 1)] * t

        def make_axes():
            v, a, bb, t = view()
            g = VGroup()
            o = to_screen(np.array([[0.0, 0.0]]), v)[0]
            if v[2] < 0 < v[3]:
                g.add(Line([AX0, o[1], 0], [AX1, o[1], 0], stroke_color=MUTED, stroke_width=1.5))
            if v[0] < 0 < v[1]:
                g.add(Line([o[0], AY0, 0], [o[0], AY1, 0], stroke_color=MUTED, stroke_width=1.5))
            # シグモイドの出力範囲 [0,1]^2 の枠
            op = (1 - t) * (a == 2) + t * (bb == 2)
            if op > 0.01:
                q = to_screen(np.array([[0, 0], [1, 1]]), v)
                g.add(DashedVMobject(Rectangle(width=q[1][0] - q[0][0], height=q[1][1] - q[0][1],
                                               stroke_color=MUTED).move_to((q[0] + q[1]) / 2),
                                     num_dashes=40).set_opacity(op))
            return g

        def make_grid():
            v, a, bb, t = view()
            op = (1 - t) * (a <= 2) + t * (bb <= 2)
            g = VGroup()
            if op < 0.01:
                return g
            for L in GRID:
                for r in clip_runs(to_screen(lerp_pts(L, a, bb, t), v)):
                    g.add(VMobject(stroke_color=INK, stroke_width=1, stroke_opacity=0.16 * op).set_points_as_corners(r))
            for L in BOUND:
                for r in clip_runs(to_screen(lerp_pts(L, a, bb, t), v)):
                    n = max(4, int(np.sum(np.linalg.norm(np.diff(r, axis=0), axis=1)) / 0.18))
                    g.add(DashedVMobject(VMobject(stroke_color=ACCENT, stroke_width=4).set_points_as_corners(r),
                                         num_dashes=n).set_opacity(op))
            return g

        def make_lines():
            """中間層の空間の境界（直線）と、1次元の段階のしきい値の線。"""
            v, a, bb, t = view()
            g = VGroup()
            op = (1 - t) * (a == 2) + t * (bb == 2)
            if op > 0.01:
                p0, p1 = np.array([0, -c / w[1]]), np.array([-c / w[0], 0])
                q = to_screen(np.array([p0 + (p0 - p1) * .3, p1 + (p1 - p0) * .3]), v)
                g.add(DashedLine(q[0], q[1], color=ACCENT, stroke_width=4).set_opacity(op))
            thr = {3: 0.0, 4: 0.5}
            op = (1 - t) * (a in thr) + t * (bb in thr)
            if op > 0.01:
                xv = (1 - t) * thr.get(a, thr.get(bb)) + t * thr.get(bb, thr.get(a))
                x = to_screen(np.array([[xv, 0]]), v)[0][0]
                g.add(DashedLine([x, AY0, 0], [x, AY1, 0], color=ACCENT, stroke_width=4).set_opacity(op))
            return g

        def make_points():
            v, a, bb, t = view()
            pos = to_screen(lerp_pts(S_PTS, a, bb, t), v)
            return VGroup(*[Dot(p, radius=0.06, color=C1 if k else C0) for p, k in zip(pos, CLS)])

        axes = always_redraw(make_axes)
        grid = always_redraw(make_grid)
        lines = always_redraw(make_lines)
        points = always_redraw(make_points)

        # 右側のネットワーク図（今の層を強調）
        layer_pos = [[(4.0, 0.9), (4.0, -0.1)], [(5.0, 0.9), (5.0, -0.1)], [(6.0, 0.4)]]
        names = [["x₁", "x₂"], ["h₁", "h₂"], ["ŷ"]]
        edges = [VGroup(*[Line([*p, 0], [*q, 0], stroke_color=MUTED, stroke_width=2) for p in layer_pos[l] for q in layer_pos[l + 1]])
                 for l in range(2)]
        nodes = [VGroup(*[Circle(0.24, color=MUTED, stroke_width=2).set_fill(BG, 1).move_to([*p, 0])
                          for p in layer_pos[l]]) for l in range(3)]
        labels = VGroup(*[Text(n, font=JP, font_size=20, color=INK).move_to([*p, 0])
                          for l in range(3) for p, n in zip(layer_pos[l], names[l])])
        net = VGroup(*edges, *nodes, labels)
        net_cap = jp("2 - 2 - 1", 18, MUTED).next_to(net, DOWN, buff=0.2)

        def highlight(step):
            act = 0 if step == 0 else 1 if step <= 2 else 2
            anims = []
            for l in range(3):
                for n in nodes[l]:
                    anims.append(n.animate.set_fill(ACCENT if l == act else BG, 1).set_stroke(ACCENT if l == act else MUTED))
            for l in range(2):
                anims.append(edges[l].animate.set_stroke(ACCENT if act == l + 1 else MUTED, width=4 if act == l + 1 else 2))
            return anims

        title = jp("MLP（2-2-1）の中間層で何が起きているか", 32, weight=BOLD).to_edge(UP, buff=0.3)
        head = jp(STEP_TEXT[0][0], 26, weight=BOLD).move_to([0, -3.05, 0])
        sub = jp(STEP_TEXT[0][1], 22, MUTED).next_to(head, DOWN, buff=0.12)
        legend = VGroup(
            Dot(color=C0), jp("クラス0", 20, MUTED), Dot(color=C1), jp("クラス1", 20, MUTED),
            DashedLine(ORIGIN, RIGHT * 0.5, color=ACCENT), jp("決定境界", 20, MUTED)).arrange(RIGHT, buff=0.15)
        legend.move_to([5.0, -1.6, 0]).scale(0.95)
        legend2 = VGroup(legend[:4].copy().arrange(RIGHT, buff=0.15), legend[4:].copy().arrange(RIGHT, buff=0.15)).arrange(DOWN, aligned_edge=LEFT, buff=0.18).move_to([5.0, -1.6, 0])

        self.play(FadeIn(title, shift=DOWN * 0.2))
        self.add(grid, axes, lines, points)
        self.play(FadeIn(net), FadeIn(net_cap), FadeIn(legend2), FadeIn(head), FadeIn(sub), *highlight(0))
        self.wait(2.2)

        for step in range(1, 5):
            new_head = jp(STEP_TEXT[step][0], 26, weight=BOLD).move_to(head)
            new_sub = jp(STEP_TEXT[step][1], 22, MUTED).next_to(new_head, DOWN, buff=0.12)
            self.play(FadeOut(head), FadeOut(sub), FadeIn(new_head), FadeIn(new_sub), *highlight(step), run_time=0.6)
            head, sub = new_head, new_sub
            self.play(s.animate.set_value(step), run_time=2.6, rate_func=linear)
            self.wait(2.6)

        self.wait(1.0)

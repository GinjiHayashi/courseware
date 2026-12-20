"""畳み込み層の計算を解説する動画（Manim Community版）。

描画: manim -qm conv_scene.py ConvScene
"""
from manim import *

JP = "Noto Sans CJK JP"
BG = "#14171f"
INK = "#e4e7ee"
MUTED = "#8b93a3"
ACCENT = "#ff8a00"
BLUE = "#4a8cff"

X = [
    [1, 1, 1, 5, 5, 5],
    [1, 1, 1, 5, 5, 5],
    [1, 1, 2, 5, 5, 4],
    [1, 1, 1, 5, 5, 5],
    [1, 2, 1, 5, 4, 5],
    [1, 1, 1, 5, 5, 5],
]
K = [[-1, 0, 1], [-1, 0, 1], [-1, 0, 1]]
S = 0.62  # マスの一辺


def jp(text, size=28, color=INK, weight=NORMAL):
    return Text(text, font=JP, font_size=size, color=color, weight=weight)


def grid(values, fill=None, num_color=INK, size=S):
    """数値入りのマス目。values[r][c] が None なら空欄。"""
    cells = VGroup()
    for r, row in enumerate(values):
        for c, v in enumerate(row):
            sq = Square(size, stroke_color=MUTED, stroke_width=1.5)
            if fill is not None:
                op = fill(v) if callable(fill) else 0.15
                sq.set_fill(color=INK if callable(fill) else fill, opacity=op)
            sq.move_to([c * size, -r * size, 0])
            g = VGroup(sq)
            if v is not None:
                g.add(Text(str(v), font=JP, font_size=22, color=num_color).move_to(sq))
            cells.add(g)
    return cells


class ConvScene(Scene):
    def construct(self):
        self.camera.background_color = BG
        n, k = 6, 3
        o = n - k + 1

        title = jp("畳み込み層の計算", 40, weight=BOLD).to_edge(UP, buff=0.4)
        self.play(FadeIn(title, shift=DOWN * 0.2))

        # 入力・カーネル・出力を並べる
        inp = grid(X, fill=lambda v: 0.06 + v * 0.05)
        ker = grid(K, fill=ACCENT, num_color=INK)
        out = grid([[None] * o for _ in range(o)])
        inp.move_to(LEFT * 4.1 + DOWN * 0.3)
        ker.move_to(DOWN * 0.3)
        out.move_to(RIGHT * 4.3 + DOWN * 0.3)
        cap_in = jp("入力（6×6）", 24, MUTED).next_to(inp, UP, buff=0.25)
        cap_k = jp("カーネル（3×3）", 24, MUTED).next_to(ker, UP, buff=0.25)
        cap_out = jp("出力（4×4）", 24, MUTED).next_to(out, UP, buff=0.25)

        self.play(LaggedStart(FadeIn(inp), Write(cap_in), lag_ratio=0.3), run_time=1.2)
        note = jp("左が暗く（1）、右が明るい（5）画像。間に縦の境界がある", 24, MUTED).to_edge(DOWN, buff=0.5)
        self.play(FadeIn(note))
        self.wait(1.2)
        self.play(FadeIn(ker), Write(cap_k), FadeOut(note))
        note = jp("このカーネルは「右−左」を計算し、縦の境界に強く反応する", 24, MUTED).to_edge(DOWN, buff=0.5)
        self.play(FadeIn(note))
        self.wait(1.2)
        self.play(FadeIn(out), Write(cap_out), FadeOut(note))

        # 入力の上を動く窓（オレンジの枠）
        def win_pos(r, c):
            tl = inp[r * n + c][0].get_center()
            return tl + RIGHT * S + DOWN * S

        window = Square(S * 3, stroke_color=ACCENT, stroke_width=6).move_to(win_pos(0, 0))
        self.play(Create(window))

        calc = VGroup()
        for idx in range(o * o):
            r, c = divmod(idx, o)
            target = win_pos(r, c)
            val = sum(X[r + i][c + j] * K[i][j] for i in range(k) for j in range(k))
            detailed = idx < 3  # 最初の3回だけ計算を丁寧に見せる
            rt = 0.8 if detailed else 0.35

            if idx > 0:
                self.play(window.animate.move_to(target), run_time=rt)

            if detailed:
                # 掛け算の対象（カーネルが0でないマス）を光らせる
                hl = VGroup(*[
                    inp[(r + i) * n + (c + j)][0].copy().set_stroke(ACCENT, 4).set_fill(ACCENT, 0.35)
                    for i in range(k) for j in range(k) if K[i][j] != 0
                ])
                terms = " + ".join(f"{X[r+i][c+j]}×({K[i][j]})" for i in range(k) for j in range(k) if K[i][j] != 0)
                new_calc = jp(f"{terms} = {val}", 26).to_edge(DOWN, buff=0.5)
                self.play(FadeIn(hl), FadeOut(calc), FadeIn(new_calc), run_time=0.6)
                calc = new_calc
                self.wait(0.8)
                self.play(FadeOut(hl), run_time=0.3)

            cell = out[idx][0]
            num = Text(str(val), font=JP, font_size=22, color=INK, weight=BOLD).move_to(cell)
            glow = cell.copy().set_fill(BLUE, 0.15 + min(abs(val), 12) / 12 * 0.6).set_stroke(BLUE, 2)
            flyer = num.copy().move_to(window)
            self.play(Transform(flyer, num), FadeIn(glow), run_time=rt)
            self.add(glow, flyer)
            self.bring_to_front(flyer)

            if idx == 2:
                self.play(FadeOut(calc))
                calc = jp("残りの位置も同じ計算をくり返す", 26, MUTED).to_edge(DOWN, buff=0.5)
                self.play(FadeIn(calc))

        self.play(FadeOut(window), FadeOut(calc))

        # まとめ：境界の位置だけ値が大きい
        col = VGroup(*[out[r * o + c][0] for r in range(o) for c in (1, 2)])
        frame = SurroundingRectangle(col, color=BLUE, buff=0.06, stroke_width=5)
        summary = jp("境界にあたる中央の2列だけ値が大きい ＝ 縦の境界を検出できた", 26).to_edge(DOWN, buff=0.5)
        self.play(Create(frame), FadeIn(summary))
        self.wait(2.5)

"""畳み込みは、カーネルを1マスずつずらし、重なった9マスを掛けて足す（試作のコマ送りを、部品で作り直したもの）。"""

import json

from common import Canvas, args, palette

X = [[1, 1, 1, 5, 5, 5], [1, 1, 1, 5, 5, 5], [1, 1, 2, 5, 5, 4], [1, 1, 1, 5, 5, 5], [1, 2, 1, 5, 4, 5], [1, 1, 1, 5, 5, 5]]
K = [[-1, 0, 1]] * 3
CASES = {"ストライド1": (1, 0), "ストライド2": (2, 0), "ストライド2・パディング1": (2, 1)}
CELL, LEFT, TOP, OUT = 34, 20, 56, 318

a = args()
c = palette(a.mode, "diagram")
cv = Canvas("diagram")
first = next(iter(CASES))


def value(r, col):
    return X[r][col] if 0 <= r < 6 and 0 <= col < 6 else 0


def group(items, step, case, shown):
    """items を、step のコマと case の場合にだけ見える部品にする。"""
    hidden = "" if shown else ' display="none"'
    cv.add(f'<g data-case="{case}"' + (f' data-step="{step}"' if step else "") + hidden + ">")
    items()
    cv.add("</g>")


def cell(x, y, text, fill, line, ink, weight=400):
    cv.add(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" fill="{fill}" stroke="{line}"/>')
    cv.text(x + CELL / 2, y + 22, text, size=14, fill=ink, weight=weight, anchor="middle")


steps = {}
for case, (stride, pad) in CASES.items():
    size, out = 6 + 2 * pad, (6 + 2 * pad - 3) // stride + 1
    last = out * out
    steps[case] = []

    def board():
        for r in range(size):
            for col in range(size):
                edge = r < pad or col < pad or r >= size - pad or col >= size - pad
                cell(LEFT + col * CELL, TOP + r * CELL, str(value(r - pad, col - pad)), c["group-bg"] if edge else c["card"],
                     c["group-line"], c["muted"] if edge else c["ink"])
        for i in range(last):
            cv.add(f'<rect x="{OUT + i % out * CELL}" y="{TOP + i // out * CELL}" width="{CELL}" height="{CELL}" '
                   f'fill="none" stroke="{c["group-line"]}"/>')

    group(board, None, case, case == first)
    for i in range(last):
        n, r0, c0 = i + 1, i // out * stride, i % out * stride
        total = sum(value(r0 - pad + r, c0 - pad + col) * K[r][col] for r in range(3) for col in range(3))
        plus = sum(value(r0 - pad + r, c0 - pad + 2) for r in range(3))
        steps[case].append(f"右の列の和 {plus} から左の列の和 {plus - total} を引き、{total} になる")

        def window():
            cv.add(f'<rect x="{LEFT + c0 * CELL}" y="{TOP + r0 * CELL}" width="{CELL * 3}" height="{CELL * 3}" '
                   f'fill="none" stroke="{c["accent"]}" stroke-width="3"/>')

        x, y = OUT + i % out * CELL, TOP + i // out * CELL
        group(window, f"{n}", case, case == first and n == last)
        group(lambda: cell(x, y, str(total), c["accent"], c["accent"], c["on-accent"], 700), f"{n}", case, case == first and n == last)
        if n < last:
            group(lambda: cell(x, y, str(total), c["layer-2-bg"], c["group-line"], c["ink"]), f"{n + 1}-", case, case == first)
cv.text(LEFT, 40, "入力", size=15, fill=c["ink"], weight=700)
cv.text(OUT, 40, "出力", size=15, fill=c["ink"], weight=700)
cv.text(OUT, TOP + 164, "カーネル", size=15, fill=c["ink"], weight=700)
for r in range(3):
    for col in range(3):
        cell(OUT + col * CELL, TOP + 176 + r * CELL, str(K[r][col]), c["layer-1-bg"], c["accent"], c["ink"])
cv.save(a.path, 474, 354, steps)

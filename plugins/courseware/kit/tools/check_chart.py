"""build_chart.py で作ったグラフを調べる。

調べること
- 図の幅が、本文の表示幅（tokens.json の chart.width、760px）以下か。広いと縮小されて文字が小さくなる
- 使っている色が、グラフの配色（tokens.json の chart）の中にあるか
- 種類の違う系列の色を2つ以上使っているとき、3種類の色覚（P型、D型、T型）のシミュレーションでも
  見分けられるか。どの2色の組でも、色の差（CIE76 の ΔE）が20以上あること

ファイル名の末尾（-light、-dark）で、どちらの配色で調べるかを決める。
文字の大きさは、ビルドのとき（build_chart.py）に調べる。

使い方: python _kit/tools/check_chart.py グラフ.svg [グラフ.svg ...] [--shot [フォルダ]]
       python _kit/tools/check_chart.py --palette   （配色そのものの見分けやすさだけを示す）
満たさないものが1つでもあれば、終了コード1を返す。
--shot を付けると、ページと同じ幅で表示したグラフを画像（PNG）で保存する。フォルダを省くと一時フォルダに保存する。
"""

import argparse
import base64
import itertools
import json
import re
import struct
import sys
import tempfile
from pathlib import Path

from build_chart import PNG_SCALE, colors

KIT = Path(__file__).resolve().parent.parent
MIN_DELTA = 20

# 色覚のシミュレーション（Machado ほか 2009、程度 1.0）。線形RGBにかける
VISION = {
    "P型": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "D型": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "T型": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}


def linear(color):
    values = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]


def lab(rgb):
    matrix = [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]
    xyz = [sum(m * v for m, v in zip(row, rgb)) / white for row, white in zip(matrix, (0.95047, 1.0, 1.08883))]
    f = [v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116 for v in xyz]
    return (116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2]))


def simulate(color, vision):
    rgb = linear(color)
    if vision is None:
        return rgb
    return [min(1.0, max(0.0, sum(m * v for m, v in zip(row, rgb)))) for row in VISION[vision]]


def closest(palette):
    """色覚ごとに、いちばん近い2色の組と差を返す。"""
    result = {}
    for vision in (None, *VISION):
        points = {c: lab(simulate(c, vision)) for c in palette}
        pairs = [(sum((x - y) ** 2 for x, y in zip(points[a], points[b])) ** 0.5, a, b)
                 for a, b in itertools.combinations(palette, 2)]
        result[vision or "一般"] = min(pairs)
    return result


def used_colors(svg):
    return {c.lower() for c in re.findall(r"(?:fill|stroke|stop-color)\s*[:=]\s*\"?\s*(#[0-9a-fA-F]{6})", svg)}


def png_width(path):
    with path.open("rb") as f:
        head = f.read(24)
    return struct.unpack(">I", head[16:20])[0] / PNG_SCALE


def check(path, tokens):
    found = []
    mode = "dark" if path.stem.endswith("-dark") else "light"
    palette = colors(tokens, mode)
    limit = tokens["chart"]["width"]
    if path.suffix == ".png":
        width = png_width(path)
        used = set()
    else:
        svg = path.read_text(encoding="utf-8")
        match = re.search(r'<svg [^>]*width="([\d.]+)', svg)
        width = float(match.group(1)) if match else 0
        if not match or re.search(r'<svg [^>]*width="[\d.]+pt"', svg):
            found.append("図の幅が px で書かれていません。build_chart.py で作り直してください")
        used = used_colors(svg)
    if width > limit + 0.5:
        found.append(f"図の幅が {width:.0f}px あり、表示幅 {limit}px より広いため縮小されます。"
                     "figsize の幅を指定しないか、狭くしてください")
    allowed = {palette["ink"], palette["axis"], palette["background"], *palette["series"], *palette["ordered"]}
    allowed = {c.lower() for c in allowed}
    for color in sorted(used - allowed):
        found.append(f"配色にない色 {color} を使っています。COLORS の色だけを使ってください")
    series = [c for c in (s.lower() for s in palette["series"]) if c in used]
    if len(series) >= 2:
        for vision, (delta, a, b) in closest(series).items():
            if delta < MIN_DELTA:
                found.append(f"{vision}の色覚で、{a} と {b} の差が {delta:.1f} しかありません（{MIN_DELTA}以上）。"
                             "系列を減らすか、線の種類やマーカーでも見分けられるようにしてください")
    return mode, width, found


def shoot(paths, folder, width):
    """グラフを表示幅で開き、PNG で保存する。保存したパスを返す。"""
    from playwright.sync_api import sync_playwright

    folder.mkdir(parents=True, exist_ok=True)
    saved = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width + 40, "height": 900})
        for path in paths:
            background = "#222222" if path.stem.endswith("-dark") else "#ffffff"
            kind = "image/png" if path.suffix == ".png" else "image/svg+xml"
            data = base64.b64encode(path.read_bytes()).decode()
            page.set_content(f'<body style="margin:20px;background:{background}"><div id="w" style="width:{width}px">'
                             f'<img src="data:{kind};base64,{data}" style="max-width:100%;display:block"></div></body>')
            page.wait_for_function("document.querySelector('#w img').complete")
            if not page.evaluate("document.querySelector('#w img').naturalWidth"):
                raise SystemExit(f"{path} を画像として開けませんでした")
            target = folder.resolve() / f"{path.stem}.png"
            page.locator("#w").screenshot(path=str(target))
            saved[path] = target
        browser.close()
    return saved


def show_palette(tokens):
    failed = False
    for mode in ("light", "dark"):
        series = colors(tokens, mode)["series"]
        print(f"{mode}: {'、'.join(series)}")
        for vision, (delta, a, b) in closest(series).items():
            ok = delta >= MIN_DELTA
            failed |= not ok
            print(f"  {vision}: いちばん近い {a} と {b} の差 {delta:.1f}{'' if ok else '（20未満）'}")
    return failed


def main():
    parser = argparse.ArgumentParser(description="build_chart.py で作ったグラフを調べる")
    parser.add_argument("charts", nargs="*", type=Path, help="グラフ（.svg、.png）")
    parser.add_argument("--palette", action="store_true", help="配色そのものの見分けやすさを示す")
    parser.add_argument("--shot", type=Path, nargs="?", const=Path(tempfile.gettempdir()) / "courseware-figures",
                        help="表示したグラフをPNGで保存するフォルダ（省くと一時フォルダ）")
    args = parser.parse_args()
    tokens = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))

    if args.palette:
        sys.exit(1 if show_palette(tokens) else 0)
    if not args.charts:
        parser.error("グラフのファイルを指定してください")
    failed = False
    shots = shoot(args.charts, args.shot, tokens["chart"]["width"]) if args.shot else {}
    for path in args.charts:
        mode, width, found = check(path, tokens)
        failed |= bool(found)
        print(f"{path}: {'必ず直すところがあります' if found else '合格'}")
        print(f"  配色 {mode}、図の幅 {width:.0f}px")
        for line in found:
            print(f"  - {line}")
        if path in shots:
            print(f"  画像: {shots[path]}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

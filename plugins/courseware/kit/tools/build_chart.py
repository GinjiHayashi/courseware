"""図のスクリプト（Matplotlib）から、ライト用とダーク用のグラフを作る。

スクリプトはグラフを描くだけにして、保存も色の指定もしない。
ここで、tokens.json の chart から作ったスタイルを当てて、スクリプトを2回実行し、保存する。
スクリプトの中では、次の名前が使える。
  COLORS["accent"]   伝えたい点や線の色（ベースカラー）
  COLORS["ink"]      黒系の基準色（線、文字）
  COLORS["axis"]     軸線の色
  COLORS["series"]   種類の違う系列の色（4色）
  COLORS["ordered"]  順序のある系列の色（4色。前ほど目立つ）
  MODE               "light" か "dark"
乱数の種は、実行のたびに 0 に固定する。

使い方: python _kit/tools/build_chart.py スクリプト.py [--out 出力先のフォルダ] [--png]
出力:   <スクリプトの名前>-light.svg と <スクリプトの名前>-dark.svg（--png なら .png）
"""

import argparse
import contextlib
import json
import os
import random
import re
import runpy
import sys
from pathlib import Path

from build_theme import mix, resolve_colors

KIT = Path(__file__).resolve().parent.parent
MODES = ("light", "dark")
FONTS = Path("/usr/local/share/fonts/courseware")
DPI = 72        # 1pt を 1px として描く。文字の大きさと図の幅を、ページでの見た目の px で決めるため
PNG_SCALE = 2   # PNG は2倍の細かさで保存し、表示では半分の大きさにする
FONT_MIN, FONT_MAX = 12, 18  # 文字の大きさ（px）。SVGでは文字が図形になり、あとから測れないため、ここで調べる


def resolve(tokens, mode, value):
    if isinstance(value, str):
        return value
    origin = resolve_colors(tokens, mode)[value["of"]] if "of" in value else tokens["baseColor"]
    return mix(origin, value["base"], value["with"])


def colors(tokens, mode):
    """グラフの色を返す。ベースカラーごとの差し替え（seriesOverride）もここで当てる。"""
    chart = tokens["chart"]
    palette = {name: resolve(tokens, mode, value) for name, value in chart[mode].items() if isinstance(value, str)}
    for name in ("series", "ordered"):
        palette[name] = [resolve(tokens, mode, value) for value in chart[mode][name]]
    override = chart.get("seriesOverride", {}).get(tokens["baseColor"], {})
    for index, color in override.get(mode, {}).items():
        palette["series"][int(index)] = color
    palette["accent"] = palette["series"][0]
    return palette


def style(tokens, mode):
    """Matplotlib の設定を返す。"""
    from cycler import cycler

    chart = tokens["chart"]
    c = colors(tokens, mode)
    size = chart["fontSize"]
    return {
        "font.family": "Noto Sans JP",
        "font.size": size,
        "axes.titlesize": size,
        "axes.labelsize": size,
        "xtick.labelsize": size,
        "ytick.labelsize": size,
        "legend.fontsize": size,
        "text.color": c["ink"],
        "axes.labelcolor": c["ink"],
        "axes.edgecolor": c["axis"],
        "axes.facecolor": c["background"],
        "figure.facecolor": c["background"],
        "savefig.facecolor": c["background"],
        "axes.grid": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.prop_cycle": cycler(color=c["series"]),
        "xtick.color": c["axis"],
        "ytick.color": c["axis"],
        "xtick.labelcolor": c["ink"],
        "ytick.labelcolor": c["ink"],
        "lines.linewidth": 2,
        "lines.color": c["ink"],
        "patch.edgecolor": c["background"],
        "legend.frameon": False,
        "figure.dpi": DPI,
        "savefig.dpi": DPI,
        "figure.figsize": (chart["width"] / DPI, chart["width"] * 0.5 / DPI),
        "figure.constrained_layout.use": True,
        "svg.fonttype": "path",
        "svg.hashsalt": "courseware",
        "axes.unicode_minus": False,
    }


def px_size(svg):
    """SVG の幅と高さを pt から px に書き直す（DPI 72 なので数値はそのまま）。"""
    return re.sub(r'(width|height)="([\d.]+)pt"', r'\1="\2"', svg, count=2)


def check_fonts(figure):
    from matplotlib.text import Text

    bad = [(t.get_text().strip()[:20], t.get_fontsize()) for t in figure.findobj(Text)
           if t.get_visible() and t.get_text().strip() and not FONT_MIN <= t.get_fontsize() <= FONT_MAX]
    if bad:
        lines = "\n".join(f"  - 「{text}」{size:g}px" for text, size in bad)
        sys.exit(f"文字の大きさが {FONT_MIN}〜{FONT_MAX}px の外にあります。fontsize を指定しないでください:\n{lines}")


def render(script, mode, tokens, out, png):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for name in ("NotoSansJP-Regular.ttf", "NotoSansJP-Bold.ttf"):
        if (FONTS / name).exists():
            font_manager.fontManager.addfont(str(FONTS / name))

    plt.close("all")
    random.seed(0)
    with contextlib.suppress(ImportError):
        import numpy

        numpy.random.seed(0)
    with matplotlib.rc_context(style(tokens, mode)):
        cwd = Path.cwd()
        os.chdir(script.parent)
        try:
            runpy.run_path(str(script), init_globals={"COLORS": colors(tokens, mode), "MODE": mode}, run_name="__main__")
        finally:
            os.chdir(cwd)
        figure = plt.gcf()
        check_fonts(figure)
        if png:
            target = out / f"{script.stem}-{mode}.png"
            figure.savefig(target, dpi=DPI * PNG_SCALE, metadata={"Software": None})
        else:
            target = out / f"{script.stem}-{mode}.svg"
            figure.savefig(target, format="svg", metadata={"Date": None, "Creator": None})
            target.write_text(px_size(target.read_text(encoding="utf-8")), encoding="utf-8")
    plt.close("all")
    return target


def main():
    parser = argparse.ArgumentParser(description="図のスクリプトから、ライト用とダーク用のグラフを作る")
    parser.add_argument("script", type=Path, help="図のスクリプト（.py）")
    parser.add_argument("--out", type=Path, help="出力先のフォルダ（省くとスクリプトと同じフォルダ）")
    parser.add_argument("--png", action="store_true", help="点が多いグラフを、SVGでなくPNGで保存する")
    args = parser.parse_args()

    try:
        import matplotlib  # noqa: F401
    except ImportError:
        sys.exit("Matplotlib がありません。教材のコンテナの中で実行してください")

    script = args.script.resolve()
    out = (args.out or script.parent).resolve()
    out.mkdir(parents=True, exist_ok=True)
    tokens = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))
    for mode in MODES:
        print(f"作成: {render(script, mode, tokens, out, args.png)}")


if __name__ == "__main__":
    main()

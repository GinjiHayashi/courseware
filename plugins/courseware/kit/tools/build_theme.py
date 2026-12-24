"""tokens.json から、ページのテーマで使うSCSSの変数と、図の色の表を作る。

quarto render の前に自動で実行される。図を作る前に、手で実行してもよい。

使い方: python _kit/tools/build_theme.py
出力:   _kit/theme/tokens-light.scss、_kit/theme/tokens-dark.scss
        _kit/palette.json（図の色。ライト用とダーク用の、構成図用 diagram とグラフ用 chart）
"""

import json
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
MODES = ("light", "dark")


def to_rgb(color):
    return [int(color[i : i + 2], 16) for i in (1, 3, 5)]


def mix(base, percent, other):
    """base を percent %、other を残りの割合で混ぜた色を返す。"""
    pairs = zip(to_rgb(base), to_rgb(other))
    return "#" + "".join(f"{int((b * percent + o * (100 - percent)) / 100 + 0.5):02x}" for b, o in pairs)


def resolve_colors(tokens, mode):
    """ベースカラーとの混色を計算し、{名前: 色} にして返す。"""
    base = tokens["baseColor"]
    return {
        name: value if isinstance(value, str) else mix(base, value["base"], value["with"])
        for name, value in tokens["colors"][mode].items()
    }


def resolve(tokens, mode, value):
    """色の指定を1つの色にする。of があれば、ベースカラーの代わりにページの色に混ぜる。"""
    if isinstance(value, str):
        return value
    origin = resolve_colors(tokens, mode)[value["of"]] if "of" in value else tokens["baseColor"]
    return mix(origin, value["base"], value["with"])


def chart_colors(tokens, mode):
    """グラフの色。ベースカラーごとの差し替え（seriesOverride）もここで当てる。"""
    chart = tokens["chart"]
    colors = {name: resolve(tokens, mode, value) for name, value in chart[mode].items() if not isinstance(value, list)}
    for name in ("series", "ordered"):
        colors[name] = [resolve(tokens, mode, value) for value in chart[mode][name]]
    override = chart.get("seriesOverride", {}).get(tokens["baseColor"], {})
    for index, color in override.get(mode, {}).items():
        colors["series"][int(index)] = color
    colors["accent"] = colors["series"][0]
    return colors


def palette(tokens):
    """図の色の表。作図役は、図の中でこの値だけを使う。"""
    return {
        mode: {
            "diagram": {name: resolve(tokens, mode, value) for name, value in tokens["diagram"][mode].items()},
            "chart": chart_colors(tokens, mode),
        }
        for mode in MODES
    }


def write(path, text):
    # 中身が同じなら書き直さない（quarto preview が変更とみなすのを防ぐ）
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
        print(f"作成: {path}")


def kebab(name):
    return re.sub(r"[A-Z]", lambda m: "-" + m.group().lower(), name)


def rem(px):
    return f"{px / 16:g}rem"


def to_scss(tokens, mode):
    variables = {
        "font-text": f'"{tokens["fonts"]["text"]}"',
        "font-code": f'"{tokens["fonts"]["code"]}"',
        "code-scale": f'{tokens["fontSize"]["code"] / tokens["fontSize"]["body"]:g}em',
    }
    for group, prefix in (("fontSize", "size"), ("spacing", "space"), ("radius", "radius")):
        for name, px in tokens[group].items():
            variables[f"{prefix}-{kebab(name)}"] = rem(px)
    for name, value in tokens["lineHeight"].items():
        variables[f"leading-{kebab(name)}"] = value
    for name, color in resolve_colors(tokens, mode).items():
        variables[f"color-{kebab(name)}"] = color
    for name, color in tokens["colors"]["terminal"].items():
        variables[f"term-{kebab(name)}"] = color

    lines = ["/*-- scss:defaults --*/", "// tokens.json から生成したファイル。手で編集しない"]
    lines += [f"$kit-{name}: {value};" for name, value in variables.items()]
    return "\n".join(lines) + "\n"


def main():
    tokens = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))
    if tokens["baseColor"] not in tokens["baseColorOptions"]:
        options = "、".join(tokens["baseColorOptions"])
        sys.exit(f"baseColor は次から選んでください: {options}（今の値: {tokens['baseColor']}）")
    for mode in MODES:
        write(KIT / "theme" / f"tokens-{mode}.scss", to_scss(tokens, mode))
    write(KIT / "palette.json", json.dumps(palette(tokens), ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()

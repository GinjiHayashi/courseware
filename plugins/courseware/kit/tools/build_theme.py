"""tokens.json から、ページのテーマで使うSCSSの変数を作る。

quarto render の前に自動で実行される。

使い方: python _kit/tools/build_theme.py
出力:   _kit/theme/tokens-light.scss と _kit/theme/tokens-dark.scss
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
        path = KIT / "theme" / f"tokens-{mode}.scss"
        text = to_scss(tokens, mode)
        # 中身が同じなら書き直さない（quarto preview が変更とみなすのを防ぐ）
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
            print(f"作成: {path}")


if __name__ == "__main__":
    main()

"""テストの見本の図で共通に使う小道具。作図役が図ごとに書く処理の一例で、キットには入れない。

見本の図は、作図役との約束どおり `python 図.py --mode light --out フォルダ` で
`フォルダ/<図の名前>-light.svg` を書き出す。教材のルート（_kit/ のあるフォルダ）で実行する。
"""

import argparse
import base64
import io
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from fontTools import subset
from fontTools.ttLib import TTFont

FONTS = Path("/usr/local/share/fonts/courseware")
FAMILY = "Noto Sans JP"
_fonts = {}


def args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("light", "dark"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    result = parser.parse_args()
    result.path = result.out / f"{Path(sys.argv[0]).stem}-{result.mode}.svg"  # 出力の名前は原稿の名前から
    return result


def palette(mode, kind):
    return json.loads(Path("_kit/palette.json").read_text(encoding="utf-8"))[mode][kind]


def font(weight):
    if weight not in _fonts:
        _fonts[weight] = TTFont(FONTS / f"NotoSansJP-{'Bold' if weight >= 700 else 'Regular'}.ttf")
    return _fonts[weight]


def width(text, size, weight=400):
    """文字列の幅（px）。配置を計算するときに使う。"""
    f = font(weight)
    cmap, metrics = f.getBestCmap(), f["hmtx"].metrics
    units = f["head"].unitsPerEm
    return sum(metrics[cmap[ord(c)]][0] for c in text if ord(c) in cmap) * size / units


def faces(texts):
    """使った文字だけの書体を、@font-face にして返す。texts は {太さ: 文字列}。"""
    rules = []
    for weight, chars in texts.items():
        # 保存の日時を書き換えない（同じ原稿から同じ出力にするため）
        f = TTFont(FONTS / f"NotoSansJP-{'Bold' if weight >= 700 else 'Regular'}.ttf", recalcTimestamp=False)
        sub = subset.Subsetter(subset.Options())
        sub.populate(text="".join(sorted(set(chars))))
        sub.subset(f)
        f.flavor = "woff"
        data = io.BytesIO()
        f.save(data)
        encoded = base64.b64encode(data.getvalue()).decode()
        rules.append(f"@font-face{{font-family:'{FAMILY}';font-weight:{weight};"
                     f"src:url(data:font/woff;base64,{encoded}) format('woff')}}")
    return "".join(rules)


def icon(name, x, y, size=36):
    data = base64.b64encode(Path(f"_kit/icons/{name}.svg").read_bytes()).decode()
    return f'<image href="data:image/svg+xml;base64,{data}" x="{x}" y="{y}" width="{size}" height="{size}"/>'


class Canvas:
    """SVGの要素をためて、最後に書体を埋め込んで書き出す。"""

    def __init__(self, kind):
        self.kind, self.items, self.chars = kind, [], {}

    def add(self, element):
        self.items.append(element)

    def text(self, x, y, value, size=15, weight=400, fill="#000000", anchor="start"):
        self.chars[weight] = self.chars.get(weight, "") + value
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                 f'text-anchor="{anchor}">{escape(value)}</text>')

    def save(self, path, w, h, steps=None):
        """steps（コマの説明）を渡すと、コマ送りの図になる。"""
        style = f"<style>{faces(self.chars)} text{{font-family:'{FAMILY}'}}</style>"
        extra = f" data-steps={quoteattr(json.dumps(steps, ensure_ascii=False))}" if steps else ""
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" data-kind="{self.kind}"{extra} width="{w}" height="{h}" '
               f'viewBox="0 0 {w} {h}">{style}' + "".join(self.items) + "</svg>\n")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(svg, encoding="utf-8")

"""D2の原稿から、ライト用とダーク用のSVGを作る。

原稿には図の中身だけを書く。配色（tokens.json の diagram）と共通スタイル（_kit/d2/style.d2）は、
ここで原稿の先頭に足す。アイコンは `icon: icons/bigquery.svg` のように、_kit/icons/ からの名前で書ける。

使い方: python _kit/tools/build_d2.py 原稿.d2 [--out 出力先のフォルダ] [--layout elk]
出力:   <原稿の名前>-light.svg と <原稿の名前>-dark.svg（出力先を省くと原稿と同じフォルダ）
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from build_theme import mix, resolve_colors

KIT = Path(__file__).resolve().parent.parent
MODES = ("light", "dark")
FONTS = Path("/usr/local/share/fonts/courseware")
FONT_FILES = {
    "--font-regular": "NotoSansJP-Regular.ttf",
    "--font-bold": "NotoSansJP-Bold.ttf",
    "--font-semibold": "NotoSansJP-Bold.ttf",
    "--font-italic": "NotoSansJP-Regular.ttf",
    "--font-mono": "RobotoMono-Regular.ttf",
    "--font-mono-bold": "RobotoMono-Bold.ttf",
}
PAD = 8             # 図のまわりの余白（px）
LINE_HEIGHT = 1.5   # 複数行の文字の行間（文字サイズの倍数）。D2は指定できないため、描いたあとにそろえる
ICON_SIZE = 36      # アイコンの大きさ（px）。D2は箱に合わせて拡大するため、描いたあとに縮める
ICON_LEFT = 18      # アイコンと箱の左端の間（px）
# ELKの間隔（px）。まとまりの内側は、上だけ名前の分を空ける
ELK = {
    "--elk-padding": "[top=56,left=24,bottom=24,right=24]",
    "--elk-nodeNode": "24",
    "--elk-nodeNodeBetweenLayers": "56",
}


def palette(tokens, mode):
    """図の色を {変数名: 色} にして返す。of があれば、ページの色にベースカラーの代わりに混ぜる。"""
    page = resolve_colors(tokens, mode)
    colors = {}
    for name, value in tokens["diagram"][mode].items():
        if isinstance(value, str):
            colors[name] = value
        else:
            origin = page[value["of"]] if "of" in value else tokens["baseColor"]
            colors[name] = mix(origin, value["base"], value["with"])
    return colors


def prepare(body):
    """原稿のアイコンの名前を _kit/icons/ のパスに直し、サービスの文字の右に余白を作る。"""
    def icon(match):
        path = KIT / "icons" / match.group(1)
        if not path.exists():
            sys.exit(f"アイコンがありません: {path}")
        return f"icon: {path}"

    body = re.sub(r"icon:\s*icons/([\w.-]+\.svg)", icon, body)

    # service の文字は箱の右に寄るため、各行の末尾に全角空白と半角空白を足して、右の枠から離す
    def pad(match):
        lines = match.group(1).split("\\n")
        return '"' + "\\n".join(line + "\u3000 " for line in lines) + '" {class: service'

    return re.sub(r'"([^"]+)" \{class: service', pad, body)


def compose(tokens, mode, body):
    variables = "\n".join(f'  {name}: "{color}"' for name, color in palette(tokens, mode).items())
    style = (KIT / "d2/style.d2").read_text(encoding="utf-8")
    return f"vars: {{\n{variables}\n}}\n\n{style}\n{body}"


def set_line_height(svg):
    """複数行の文字の行間を、文字サイズの LINE_HEIGHT 倍にそろえる。行の中心は動かさない。"""
    pattern = re.compile(
        r'<text ([^>]*?)y="([\d.-]+)"([^>]*?)font-size:([\d.]+)px([^>]*)>((?:<tspan[^>]*>[\s\S]*?</tspan>)+)</text>'
    )

    def fix(match):
        head, y, middle, size, tail, spans = match.groups()
        count = spans.count("<tspan")
        if count < 2:
            return match.group(0)
        step = float(size) * LINE_HEIGHT
        old = [float(dy) for dy in re.findall(r'dy="([\d.-]+)"', spans)][1:]
        old_step = sum(old) / len(old)
        index = 0

        def dy(found):
            nonlocal index
            index += 1
            return found.group(0) if index == 1 else f'dy="{step:.1f}"'

        spans = re.sub(r'dy="[\d.-]+"', dy, spans)
        new_y = float(y) - (step - old_step) * (count - 1) / 2
        return f'<text {head}y="{new_y:.1f}"{middle}font-size:{size}px{tail}>{spans}</text>'

    return pattern.sub(fix, svg)


def shrink_icons(svg):
    """箱の中のアイコンを ICON_SIZE に縮め、箱の左端から ICON_LEFT、上下の中央に置く。"""
    pattern = re.compile(
        r'(<g class="shape"><rect x="([\d.-]+)" y="([\d.-]+)" width="[\d.]+" height="([\d.]+)"[^>]*/></g>'
        r'<image [^>]*?)x="[\d.-]+" y="[\d.-]+" width="[\d.]+" height="[\d.]+"'
    )

    def fix(match):
        head, x, y, height = match.groups()
        left = float(x) + ICON_LEFT
        top = float(y) + float(height) / 2 - ICON_SIZE / 2
        return f'{head}x="{left:.1f}" y="{top:.1f}" width="{ICON_SIZE}" height="{ICON_SIZE}"'

    return pattern.sub(fix, svg)


def finish(svg):
    """XMLの宣言を外し、本来の幅と高さを書く。表示側では縮小だけを許し、拡大させない。"""
    svg = re.sub(r"^<\?xml[^>]*\?>", "", svg)
    svg = set_line_height(svg)
    svg = shrink_icons(svg)
    return re.sub(
        r'<svg ([^>]*?)viewBox="0 0 ([\d.]+) ([\d.]+)"',
        r'<svg \1width="\2" height="\3" viewBox="0 0 \2 \3"',
        svg,
        count=1,
    )


def render(source, mode, text, out, layout):
    work = source.parent / f".{source.stem}.{mode}.build.d2"
    target = out / f"{source.stem}-{mode}.svg"
    work.write_text(text, encoding="utf-8")
    command = ["d2", f"--layout={layout}", f"--pad={PAD}", "--theme=0"]
    command += [f"{flag}={FONTS / name}" for flag, name in FONT_FILES.items()]
    if layout == "elk":
        command += [f"{flag}={value}" for flag, value in ELK.items()]
    try:
        result = subprocess.run(command + [str(work), str(target)], capture_output=True, text=True)
    finally:
        work.unlink()
    if result.returncode != 0:
        message = result.stderr.strip().replace(str(work), str(source))
        sys.exit(f"D2で描けませんでした（{mode}）:\n{message}")
    target.write_text(finish(target.read_text(encoding="utf-8")), encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description="D2の原稿から、ライト用とダーク用のSVGを作る")
    parser.add_argument("source", type=Path, help="原稿（.d2）")
    parser.add_argument("--out", type=Path, help="出力先のフォルダ（省くと原稿と同じフォルダ）")
    parser.add_argument("--layout", default="elk", help="配置エンジン（elk を基本にする）")
    args = parser.parse_args()

    if shutil.which("d2") is None:
        sys.exit("d2 がありません。教材のコンテナの中で実行してください")
    missing = [name for name in set(FONT_FILES.values()) if not (FONTS / name).exists()]
    if missing:
        sys.exit(f"書体がありません: {', '.join(sorted(missing))}（{FONTS}）。教材のコンテナの中で実行してください")

    source = args.source.resolve()
    out = (args.out or source.parent).resolve()
    out.mkdir(parents=True, exist_ok=True)
    tokens = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))
    body = prepare(source.read_text(encoding="utf-8"))
    for mode in MODES:
        print(f"作成: {render(source, mode, compose(tokens, mode, body), out, args.layout)}")


if __name__ == "__main__":
    main()

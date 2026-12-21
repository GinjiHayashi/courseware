"""D2のキット（build_d2.py と check_d2.py）を確かめる。

試作の2つの構成図をライト用とダーク用に描き、検査を通るかを調べる。
わざと崩した図が検査で落ちることも確かめる。図の画像は --out に撮れる。

使い方: python tests/d2/check.py [--out 出力先]
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "plugins/courseware/kit"
FIGURES = Path(__file__).resolve().parent / "figures"
sys.path.insert(0, str(KIT / "tools"))
from build_d2 import palette  # noqa: E402

# 試作の配色（prototype/d2/theme/palette-*.d2、ベースカラー #0047ab）
PROTOTYPE = {
    "light": {"group-bg": "#f0f4fa", "group-line": "#bfd1ea", "group-label": "#003989", "card-line": "#8cacd9",
              "layer-3": "#002e6f", "layer-2-bg": "#e6edf7", "line": "#336cbc", "ctl": "#80a3d5"},
}

# 余白が足りない図：狭い箱に長い文字、間隔の狭い箱
TIGHT = """\
direction: right
a: "とても長い説明の文字を入れた箱" {class: box; width: 120}
b: "箱" {class: box}
"""


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail).replace("\n", "\n      ")[:2000])
        report.failed = True


report.failed = False


def run(*args):
    return subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True, text=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, help="図の出力先（省くと一時フォルダ）")
    args = parser.parse_args()
    tokens = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))

    print("配色")
    light = palette(tokens, "light")
    report(all(light[k] == v for k, v in PROTOTYPE["light"].items()), "ライトの配色が試作と同じ",
           {k: (light[k], v) for k, v in PROTOTYPE["light"].items() if light[k] != v})
    dark = palette(tokens, "dark")
    report(set(light) == set(dark), "ライトとダークで同じ名前の色がそろう", set(light) ^ set(dark))
    report(dark["layer-2"] == dark["accent"] != light["accent"], "ダークの強調は、ページのダークの強調色と同じ明るさ")

    with tempfile.TemporaryDirectory() as tmp:
        out = args.out.resolve() if args.out else Path(tmp) / "out"
        out.mkdir(parents=True, exist_ok=True)

        print("\n試作の構成図")
        svgs = []
        for name in ("data-flow", "operations"):
            r = run(KIT / "tools/build_d2.py", FIGURES / f"{name}.d2", "--out", out)
            report(r.returncode == 0, f"{name} をライトとダークで描ける", r.stderr)
            svgs += [out / f"{name}-{mode}.svg" for mode in ("light", "dark")]
        report(not list(FIGURES.glob(".*.build.d2")), "作業用のファイルが残らない")
        text = {p.name: p.read_text(encoding="utf-8") for p in svgs if p.exists()}
        report(len(text) == 4, "4枚の図ができる", sorted(text))
        report(all(not t.startswith("<?xml") and re.match(r'<svg [^>]*width="[\d.]+" height="[\d.]+"', t)
                   for t in text.values()), "本来の幅と高さが書かれている（拡大させない）")
        report(light["group-bg"] in text.get("data-flow-light.svg", "") and dark["group-bg"] in text.get("data-flow-dark.svg", ""),
               "それぞれの配色で描かれる")
        report(light["group-bg"] not in text.get("data-flow-dark.svg", ""), "ダークの図にライトの色が混ざらない")
        report("data:image/svg+xml" in text.get("operations-light.svg", ""), "アイコンが図の中に入る")
        r = run(KIT / "tools/check_d2.py", *svgs)
        report(r.returncode == 0 and r.stdout.count(": 合格") == 4, "4枚とも検査に合格する", r.stdout + r.stderr)
        print("      " + r.stdout.strip().replace("\n", "\n      "))

        print("\n崩した図")
        work = Path(tmp) / "bad"
        work.mkdir()
        (work / "tight.d2").write_text(TIGHT, encoding="utf-8")
        r = run(KIT / "tools/build_d2.py", work / "tight.d2")
        report(r.returncode == 0, "描ける", r.stderr)
        r = run(KIT / "tools/check_d2.py", work / "tight-light.svg")
        report(r.returncode == 1 and "文字と枠の余白が狭い" in r.stdout, "余白が足りないと落ちる", r.stdout + r.stderr)

        enlarged = re.sub(r'(<svg [^>]*?)width="[\d.]+" height="[\d.]+" ', r"\1",
                          (out / "operations-light.svg").read_text(encoding="utf-8"), count=1)
        (work / "enlarged.svg").write_text(enlarged, encoding="utf-8")
        r = run(KIT / "tools/check_d2.py", work / "enlarged.svg")
        report(r.returncode == 1 and "拡大" in r.stdout, "幅と高さがなく拡大されると落ちる", r.stdout)

        squeezed = re.sub(r'dy="22\.5"', 'dy="18.5"', (out / "operations-light.svg").read_text(encoding="utf-8"))
        (work / "squeezed.svg").write_text(squeezed, encoding="utf-8")
        r = run(KIT / "tools/check_d2.py", work / "squeezed.svg")
        report(r.returncode == 1 and "行間" in r.stdout, "行間が1.5倍でないと落ちる", r.stdout)

        (work / "icon.d2").write_text('a: "A" {class: service; icon: icons/none.svg}\n', encoding="utf-8")
        r = run(KIT / "tools/build_d2.py", work / "icon.d2")
        report(r.returncode != 0 and "アイコンがありません" in r.stderr, "ないアイコンは名前を示して止まる", r.stderr)

        r = run(KIT / "tools/check_d2.py", "--width", "360", out / "data-flow-light.svg")
        report(r.returncode == 1 and "文字が小さすぎます" in r.stdout, "表示幅が狭いと、文字が小さすぎて落ちる", r.stdout)

        r = run(KIT / "tools/check_d2.py", out / "operations-dark.svg", "--shot", work / "shot")
        shot = work / "shot/operations-dark.png"
        report(r.returncode == 0 and shot.exists() and shot.stat().st_size > 1000 and str(shot) in r.stdout,
               "--shot で、表示した図をPNGで保存し、パスを示す", r.stdout + r.stderr)

        if args.out:
            shutil.rmtree(work)

    if report.failed:
        sys.exit("\n合格しなかった項目があります")
    print("\nすべて合格しました")


if __name__ == "__main__":
    main()

"""グラフのキット（build_chart.py と check_chart.py）を確かめる。

見本のグラフをライト用とダーク用に作り、検査を通るかを調べる。
決まりにない色、大きすぎる図、決まりの外の文字の大きさが、それぞれ止められることも確かめる。

使い方: python tests/chart/check.py [--out 出力先]
"""

import argparse
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "plugins/courseware/kit"
FIGURES = Path(__file__).resolve().parent / "figures"
sys.path.insert(0, str(KIT / "tools"))
from build_chart import colors  # noqa: E402
from check_chart import MIN_DELTA, closest  # noqa: E402

BROKEN = {
    "color.py": ('import matplotlib.pyplot as plt\nplt.plot([1, 2], [1, 2], color="#ff0000")\n',
                 "配色にない色 #ff0000"),
    "wide.py": ('import matplotlib.pyplot as plt\nplt.subplots(figsize=(1000 / 72, 300 / 72))\nplt.plot([1, 2])\n',
                "表示幅 760px より広い"),
}
SMALL = ('import matplotlib.pyplot as plt\nplt.plot([1, 2])\nplt.title("小さい", fontsize=9)\n', "「小さい」9px")


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail).replace("\n", "\n      ")[:2000])
        report.failed = True


report.failed = False


def run(*args, cwd=None):
    return subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True, text=True, cwd=cwd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, help="グラフの出力先（省くと一時フォルダ）")
    args = parser.parse_args()
    tokens = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))

    print("配色")
    for base in tokens["baseColorOptions"]:
        tried = dict(tokens, baseColor=base)
        for mode in ("light", "dark"):
            series = colors(tried, mode)["series"]
            worst = min(closest(series).values())
            report(worst[0] >= MIN_DELTA, f"{base} の{mode}で、系列の4色を3種類の色覚でも見分けられる（最小 {worst[0]:.1f}）",
                   worst)
    light = colors(tokens, "light")
    report(light["accent"] == tokens["baseColor"], "ライトの強調はベースカラー")
    report(light["ink"] == "#495057" and light["axis"] == "#adb5bd", "黒系の基準色と軸線が設計書どおり")

    with tempfile.TemporaryDirectory() as tmp:
        out = args.out.resolve() if args.out else Path(tmp) / "out"
        out.mkdir(parents=True, exist_ok=True)

        print("\n見本のグラフ")
        charts = []
        for name in ("normal", "series"):
            r = run(KIT / "tools/build_chart.py", FIGURES / f"{name}.py", "--out", out)
            report(r.returncode == 0, f"{name} をライトとダークで作れる", r.stderr)
            charts += [out / f"{name}-{mode}.svg" for mode in ("light", "dark")]
        r = run(KIT / "tools/build_chart.py", FIGURES / "normal.py", "--out", out)
        report("68.9%" in r.stdout, "スクリプトの出力（数値）がそのまま見える", r.stdout)
        first = (out / "normal-light.svg").read_text(encoding="utf-8")
        run(KIT / "tools/build_chart.py", FIGURES / "normal.py", "--out", out)
        report(first == (out / "normal-light.svg").read_text(encoding="utf-8"), "作り直しても同じファイルになる（乱数の種と日付）")
        report('width="760" height="380"' in first and "pt\"" not in first.split(">", 3)[2], "幅と高さが px で、760px")
        report("<text" not in first, "文字が図形になっている（書体に左右されない）")
        r = run(KIT / "tools/check_chart.py", *charts, "--shot", Path(tmp) / "shot")
        report(r.returncode == 0 and r.stdout.count(": 合格") == 4, "4枚とも検査に合格する", r.stdout + r.stderr)
        shot = Path(tmp) / "shot/normal-dark.png"
        size = struct.unpack(">II", shot.read_bytes()[16:24]) if shot.exists() else (0, 0)
        report(size[0] >= 760 and size[1] >= 300, "--shot で、グラフが写った画像を保存する（760px幅の図の大きさ）", size)
        r = run(KIT / "tools/build_chart.py", FIGURES / "series.py", "--out", Path(tmp) / "png", "--png")
        report(r.returncode == 0 and (Path(tmp) / "png/series-dark.png").exists(), "--png で画像にできる", r.stderr)
        r = run(KIT / "tools/check_chart.py", Path(tmp) / "png/series-light.png")
        report(r.returncode == 0 and "図の幅 760px" in r.stdout, "PNG も幅を調べられる", r.stdout)

        print("\n崩したグラフ")
        work = Path(tmp) / "bad"
        work.mkdir()
        for name, (code, message) in BROKEN.items():
            (work / name).write_text(code, encoding="utf-8")
            r = run(KIT / "tools/build_chart.py", work / name)
            report(r.returncode == 0, f"{name} を作れる", r.stderr)
            r = run(KIT / "tools/check_chart.py", work / f"{Path(name).stem}-light.svg")
            report(r.returncode == 1 and message in r.stdout, f"{name} が検査で落ちる（{message}）", r.stdout)
        (work / "small.py").write_text(SMALL[0], encoding="utf-8")
        r = run(KIT / "tools/build_chart.py", work / "small.py")
        report(r.returncode != 0 and SMALL[1] in r.stderr, "文字が小さすぎると、ビルドで止まる", r.stderr)

        if args.out:
            shutil.rmtree(work)

    if report.failed:
        sys.exit("\n合格しなかった項目があります")
    print("\nすべて合格しました")


if __name__ == "__main__":
    main()

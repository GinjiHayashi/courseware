"""図を確定する。選ばれた案の原稿を写し、ライト用とダーク用を書き出して検査し、ほかの案を消す。

図を作る処理は持たない。図の原稿（_figures/<図ID>/<図ID>.py）を、作図役との約束どおりに実行するだけ。
  python <図ID>.py --mode light --out <フォルダ>   →  <フォルダ>/<図ID>-light.svg
  python <図ID>.py --mode dark  --out <フォルダ>   →  <フォルダ>/<図ID>-dark.svg
動画の原稿（kit_scene を使うもの）は、render_video.py で書き出す。

使い方（教材のルートで実行する）:
  python _kit/tools/pick_figure.py lecture/01-ip F1 b   … 案 b（_figures/F1/candidates/b/）で確定する
  python _kit/tools/pick_figure.py lecture/01-ip F1     … 案を作らずに承認された図を確定する（ダーク用を作る）

先に一時フォルダへ書き出して検査し、通ったときだけ、原稿を写して assets/ に置き、_figures/<図ID>/candidates/ を消す。
通らなければ何も変えず、終了コード1を返す。
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import render_video
from check_figure import check, report

OUTPUTS = (".svg", ".png", ".mp4", ".json")  # 案のフォルダにある、原稿ではないもの


def main():
    parser = argparse.ArgumentParser(description="図を確定する")
    parser.add_argument("unit", type=Path, help="ユニットのフォルダ（例：lecture/01-ip）")
    parser.add_argument("figure", help="図ID（例：F1）")
    parser.add_argument("candidate", nargs="?", help="選ばれた案（a、b、c）。省くと今の原稿で確定する")
    args = parser.parse_args()

    if not Path("_kit").is_dir():
        sys.exit("教材のルート（_kit/ のあるフォルダ）で実行してください")
    folder = args.unit / "_figures" / args.figure
    source = folder / f"{args.figure}.py"
    candidates = folder / "candidates"

    chosen = candidates / args.candidate if args.candidate else folder
    script = chosen / source.name
    if not script.exists():
        sys.exit(f"原稿 {script} がありません")

    # 先に一時フォルダへ書き出して検査する。通るまで、今の原稿と assets/ には触れない
    with tempfile.TemporaryDirectory() as tmp:
        outputs = []
        if render_video.is_video(script):
            with ThreadPoolExecutor() as pool:
                made = list(pool.map(lambda mode: render_video.render(script, folder / "brief.md", args.figure, mode, Path(tmp)), ("light", "dark")))
            for mode, (problems, text, _) in zip(("light", "dark"), made):
                print(f"{args.figure}-{mode}.mp4: {'必ず直すところがあります' if problems else '合格'}（{text}）")
                print("".join(f"  - {line}\n" for line in problems), end="")
                if problems:
                    sys.exit("検査に通らなかったため、確定していません。原稿を直してから、もう一度実行してください")
                outputs += [Path(tmp) / f"{args.figure}-{mode}.{kind}" for kind in ("mp4", "png")]
            outputs.append(Path(tmp) / f"{args.figure}.json")
        for mode in ("light", "dark") if not outputs else ():
            result = subprocess.run([sys.executable, "-B", str(script), "--mode", mode, "--out", tmp],
                                    capture_output=True, text=True)
            output = Path(tmp) / f"{args.figure}-{mode}.svg"
            if result.returncode != 0 or not output.exists():
                print(result.stdout + result.stderr)
                sys.exit(f"{script} を --mode {mode} で実行しても {output.name} ができませんでした。原稿を直してください")
            outputs.append(output)
        if not render_video.is_video(script) and report(check(outputs)):
            sys.exit("検査に通らなかったため、確定していません。原稿を直してから、もう一度実行してください")
        assets = args.unit / "assets"
        assets.mkdir(exist_ok=True)
        for output in outputs:
            shutil.copy2(output, assets / output.name)
            print(f"書き出した: {assets / output.name}")

    if args.candidate:
        for path in chosen.iterdir():
            if path.is_file() and not (path.name.startswith(args.figure) and path.name.endswith(OUTPUTS)):
                shutil.copy2(path, folder / path.name)
                print(f"写した: {path} → {folder / path.name}")
        # アイコンは、選ばれた案が使うものだけにする
        shutil.rmtree(folder / "icons", ignore_errors=True)
        if (chosen / "icons").is_dir():
            shutil.copytree(chosen / "icons", folder / "icons")
            print(f"写した: {chosen / 'icons'} → {folder / 'icons'}")
    if candidates.exists():
        shutil.rmtree(candidates)
        print(f"消した: {candidates}")
    print(f"{args.figure} を確定しました")


if __name__ == "__main__":
    main()

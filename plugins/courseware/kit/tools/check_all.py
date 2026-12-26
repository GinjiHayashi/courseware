"""教材の全体を、まとめて機械で検査する。何も直さない。

実行するもの
- check_contract.py … 構成、状態ファイル、名前、キットの書き換え
- check_text.py … 全ページの文章
- check_copy.py … 元の資料と同じ文が続くところ
- check_pages.py … ビルド、リンク、用語集、ページの形、画面の表示
- check_figure.py … assets/ にある、すべての図（ライト用とダーク用）

使い方: python _kit/tools/check_all.py [--external]（教材リポジトリのルートで実行）
--external を付けると、外部のサイトへのリンクが開けるかも調べる（通信する）。
「必ず直す」が1つでもあれば終了コード1、「確かめる」だけなら0で終わる。
"""

import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path.cwd()
TOOLS = Path(__file__).resolve().parent


def run(name, *args):
    result = subprocess.run([sys.executable, str(TOOLS / name), *args], cwd=ROOT, capture_output=True, text=True)
    return result.returncode, (result.stdout + result.stderr).strip()


def main():
    parser = argparse.ArgumentParser(description="教材の全体を、まとめて機械で検査する")
    parser.add_argument("--external", action="store_true", help="外部のサイトへのリンクが開けるかも調べる")
    args = parser.parse_args()
    if not (ROOT / "_plan/course.yml").is_file():
        sys.exit("教材リポジトリのルートで実行してください")

    figures = sorted(str(p.relative_to(ROOT)) for p in ROOT.glob("lecture/*/assets/F*-*.svg"))
    with ThreadPoolExecutor() as pool:
        jobs = {
            "構成と状態": pool.submit(run, "check_contract.py"),
            "文章": pool.submit(run, "check_text.py"),
            "元の資料との重なり": pool.submit(run, "check_copy.py"),
            "ページと表示": pool.submit(run, "check_pages.py", *(["--external"] if args.external else [])),
        }
        results = {title: job.result() for title, job in jobs.items()}
    if figures:  # 図の検査が使う色の表は、ページのビルドで作られるので、あとで実行する
        results["図"] = run("check_figure.py", *figures)

    for title, (_, log) in results.items():
        print(f"## {title}\n\n{log or '指摘はありません'}\n")
    failed = [title for title, (code, _) in results.items() if code]
    print("必ず直すところがある検査：" + "、".join(failed) if failed else "必ず直すところはありません")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()

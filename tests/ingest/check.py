"""資料の取り込みのスクリプトが、PDFを正しく書き出し、わざと作った抜けを見つけるかを確かめる。

試験用のPDFは、Matplotlib でその場で作る。使い方: python tests/ingest/check.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/courseware/skills/ingest/scripts"
failures = []
TEXT = {
    1: ["Container guide 1", "Containers isolate processes from each other", "$ docker run hello-world"],
    2: ["Container guide 2", "name    size    note", "alpine    8 MB    small image", "debian    120 MB    larger image", "ubuntu    78 MB    common image"],
    3: ["Container guide 3", "Volumes keep data after removal"],
    4: [],  # 画像だけのページ
}


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'} {label}" + (f"\n{detail}" if detail and not ok else ""))
    if not ok:
        failures.append(label)


def run(name, *args):
    result = subprocess.run([sys.executable, "-B", SCRIPTS / name, *map(str, args)], capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def make_pdf(path):
    with matplotlib.rc_context({"pdf.fonttype": 42, "font.family": "DejaVu Sans Mono"}), PdfPages(path) as pdf:
        for lines in TEXT.values():
            figure = plt.figure(figsize=(8, 6))
            for i, line in enumerate(lines):
                figure.text(0.05, 0.9 - i * 0.1, line)
            if not lines:
                figure.add_axes([0.1, 0.1, 0.8, 0.8]).imshow([[0, 1], [1, 0]])
                plt.axis("off")
            pdf.savefig(figure)
            plt.close(figure)


def write_source(folder):
    (folder / "extracted").mkdir(parents=True)
    (folder / "index.md").write_text(
        "# guide\n\n| ファイル | 内容 | 元のページ |\n| --- | --- | --- |\n"
        "| extracted/01_a.md | はじめ | 1-2 |\n| extracted/02_b.md | 続き | 3、4 |\n", encoding="utf-8")
    (folder / "extracted/01_a.md").write_text(
        "<!-- page: 1 | src: p1 -->\n# A\n\nContainers isolate processes from **each other**\n\n```bash\ndocker run hello-world\n```\n\n"
        "<!-- page: 2 | src: p2 -->\n\n| name | size | note |\n| --- | --- | --- |\n| alpine | 8 MB | small image |\n"
        "| debian | 120 MB | larger image |\n| ubuntu | 78 MB | common image |\n", encoding="utf-8")
    (folder / "extracted/02_b.md").write_text(
        "<!-- page: 3 | src: p3 -->\n# B\n\nVolumes keep data after removal\n\n<!-- page: ? | src: p4 -->\n\n> [図] 市松模様\n", encoding="utf-8")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pdf, work, source = tmp / "guide.pdf", tmp / "work", tmp / "sources/guide"
        make_pdf(pdf)

        print("\nPDFの書き出し")
        code, log = run("pdf_pages.py", pdf)
        report(code == 0 and "4ページ" in log and "画像だけのページ（1ページ）" in log and "目次: PDFには付いていません" in log, "形式とページ数を示す", log)
        code, log = run("pdf_pages.py", pdf, "--pages", "1-3,4", "--out", work)
        report(code == 0 and all((work / f"{n:03d}.{ext}").is_file() for n in TEXT for ext in ("txt", "png")), "文字と画像を書き出す", log)
        rows = {line.split("|")[1].strip(): line.split("|")[3].strip() for line in log.splitlines() if line.startswith("| ") and line[2].isdigit()}
        report(rows == {"1": "コード", "2": "表", "3": "—", "4": "文字がない"}, "画像で見るページと理由を示す", str(rows))
        code, log = run("pdf_pages.py", pdf, "--pages", "2", "--out", tmp / "zoom", "--crop", "0,0,1,0.5")
        full, part = (plt.imread(p).shape for p in (work / "002.png", tmp / "zoom/002.png"))
        report(code == 0 and abs(part[0] - full[0] / 2) <= 2 and part[1] == full[1], "一部を切り出す", f"{full} {part}")
        code, log = run("pdf_pages.py", pdf, "--pages", "9", "--out", work)
        report(code != 0 and "1から4まで" in log, "ないページを断る", log)

        print("\n抜けの検査")
        write_source(source)
        code, log = run("check_ingest.py", source, work)
        report(code == 0 and "必ず直す" not in log and "見つかりません" not in log and "4ページは文字がない" in log, "正しい書き起こしを受け付ける", log)
        first, second, card = source / "extracted/01_a.md", source / "extracted/02_b.md", source / "index.md"
        for label, path, old, new, words, wanted in (
            ("ページの印の抜け", second, "<!-- page: 3 | src: p3 -->\n", "", "3ページの印", 1),
            ("ページの順の入れ替わり", second, "src: p3", "src: p9", "ページの順が入れ替わって", 1),
            ("資料カードにないファイル", card, "| extracted/02_b.md | 続き | 3、4 |\n", "", "index.md に extracted/02_b.md の行", 1),
            ("資料カードのページの違い", card, "| 1-2 |", "| 1 |", "元のページが、本文の印と合いません", 1),
            ("本文の抜け", second, "Volumes keep data after removal", "", "「Volumes keep data after removal」が見つかりません", 0),
            ("コマンドの記号の違い", first, "run hello-world", "run hello_world", "コマンド「docker run hello-world」が、記号まで", 0),
            ("表の数値の違い", first, "| 120 MB |", "| 12 MB |", "数値「120」が見つかりません", 0),
        ):
            before = path.read_text(encoding="utf-8")
            assert old in before
            path.write_text(before.replace(old, new), encoding="utf-8")
            code, log = run("check_ingest.py", source, work)
            report(code == wanted and words in log, f"{label}を見つける", log)
            path.write_text(before, encoding="utf-8")

    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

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
        "# guide\n\n## 本文\n\n| ファイル | 内容 | 元の場所 |\n| --- | --- | --- |\n"
        "| extracted/01_隔離.md | 隔離と大きさ | p1-2 |\n| extracted/02_保存.md | 保存 | p3、p4 |\n\n"
        "## 省いたもの\n\n- なし\n\n## 要確認\n\n- なし\n", encoding="utf-8")
    (folder / "extracted/01_隔離.md").write_text(
        "# 隔離\n\n## プロセスの隔離\n\n<!-- src: p1 -->\n\ncontainers は processes を互いに分ける（isolate、each other）。\n\n"
        "```bash\n## コードの中\ndocker run hello-world\n```\n\n"
        "## 大きさ\n\n<!-- src: p2 -->\n\n| name | size | note |\n| --- | --- | --- |\n| alpine | 8 MB | small image |\n"
        "| debian | 120 MB | larger image |\n| ubuntu | 78 MB | common image |\n", encoding="utf-8")
    (folder / "extracted/02_保存.md").write_text(
        "# 保存\n\n## データの保存先\n\n<!-- src: p3-4 -->\n\nvolumes の data は、after removal でも keep される。\n\n> [図] 市松模様\n", encoding="utf-8")


NOTE = """\
コンテナ メモ

ボリュームは消しても残る。上限は512MB
たぶん docker volume prune で消える？
"""
NOTE_PAGE = """\
# ボリューム

## 残るデータ

<!-- src: L1-3 -->

コンテナを消しても、ボリュームの中身は残る。大きさの上限は512MB。

## 消し方

<!-- src: L4 -->

メモの推測：`docker volume prune` で消える。
"""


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

        print("\n抜けの検査：PDF")
        write_source(source)
        code, log = run("check_ingest.py", source, work)
        report(code == 0 and "必ず直す" not in log and "見つかりません" not in log and "p4 は文字がない" in log, "書き直した資料を受け付ける", log)
        first, second, card = source / "extracted/01_隔離.md", source / "extracted/02_保存.md", source / "index.md"
        for label, path, old, new, words, wanted in (
            ("元の場所の抜け", first, "<!-- src: p2 -->\n\n", "", "「## 大きさ」の下に、元の場所がありません", 1),
            ("どこにもないページ", second, "p3-4", "p3", "p4 が、どの見出しにもありません", 1),
            ("範囲にないページ", second, "p3-4", "p3-5", "p5 は、渡された範囲にありません", 1),
            ("読めない書き方", second, "p3-4", "3ページ", "元の場所「3ページ」を読めません", 1),
            ("資料カードにないファイル", card, "| extracted/02_保存.md | 保存 | p3、p4 |\n", "", "index.md に extracted/02_保存.md の行", 1),
            ("資料カードの場所の違い", card, "| p1-2 |", "| p1 |", "元の場所が、本文と合いません", 1),
            ("省いたものの節がない", card, "## 省いたもの", "## メモ", "「省いたもの」の節がありません", 1),
            ("用語の抜け", second, "volumes の data は", "保存先の中身は", "p3: 用語「Volumes」「data」が見つかりません", 0),
            ("コマンドの記号の違い", first, "run hello-world", "run hello_world", "コマンド「docker run hello-world」が、記号まで", 0),
            ("表の数値の違い", first, "| 120 MB |", "| 12 MB |", "数値「120」が見つかりません", 0),
        ):
            before = path.read_text(encoding="utf-8")
            assert old in before
            path.write_text(before.replace(old, new), encoding="utf-8")
            code, log = run("check_ingest.py", source, work)
            report(code == wanted and words in log, f"{label}を見つける", log)
            path.write_text(before, encoding="utf-8")
        second.write_text(second.read_text(encoding="utf-8").replace("p3-4", "p3"), encoding="utf-8")
        card.write_text(card.read_text(encoding="utf-8").replace("| p3、p4 |", "| p3 |").replace("もの\n\n- なし", "もの\n\n- p4：飾りの模様"), encoding="utf-8")
        code, log = run("check_ingest.py", source, work)
        report(code == 0, "わざと省いたページは、理由があれば受け付ける", log)

        print("\n抜けの検査：メモ")
        note, memo = tmp / "memo.md", tmp / "sources/memo"
        note.write_text(NOTE, encoding="utf-8")
        (memo / "extracted").mkdir(parents=True)
        page = memo / "extracted/01_ボリューム.md"
        page.write_text(NOTE_PAGE, encoding="utf-8")
        (memo / "index.md").write_text("| extracted/01_ボリューム.md | 残り方と消し方 | L1-4 |\n\n## 省いたもの\n\n- なし\n\n## 要確認\n\n- なし\n", encoding="utf-8")
        code, log = run("check_ingest.py", memo, note)
        report(code == 0 and "確かめる" not in log, "行で元の場所を示せる", log)
        gap = tmp / "gap.md"
        gap.write_text("ログは90日で消す\n\n写しは7日ごとに取る\n", encoding="utf-8")
        blank = tmp / "sources/gap"
        (blank / "extracted").mkdir(parents=True)
        (blank / "extracted/01_保存.md").write_text("# 保存\n\n## 期間\n<!-- src: L1、L3 -->\n\nログは90日、写しは7日ごと。\n", encoding="utf-8")
        (blank / "index.md").write_text("| extracted/01_保存.md | 期間 | L1-3 |\n\n## 省いたもの\n\n- なし\n\n## 要確認\n\n- なし\n", encoding="utf-8")
        code, log = run("check_ingest.py", blank, gap)
        report(code == 0, "空行を含めて書いた範囲と、分けて書いた範囲を同じとみなす", log)
        page.write_text(NOTE_PAGE.replace("L1-3", "L1").replace("512", "51"), encoding="utf-8")
        code, log = run("check_ingest.py", memo, note)
        report(code == 1 and "L3 が、どの見出しにも" in log, "割り当てていない行を見つける", log)
        other = tmp / "todo.txt"
        other.write_text("ログは90日で消す\n", encoding="utf-8")
        page.write_text(NOTE_PAGE.replace("L1-3", "memo.md L1-3、todo.txt L1").replace("L4", "memo.md L4") + "\nログは90日で消す。\n", encoding="utf-8")
        (memo / "index.md").write_text((memo / "index.md").read_text(encoding="utf-8").replace("| L1-4 |", "| memo.md L1-4、todo.txt L1 |"), encoding="utf-8")
        code, log = run("check_ingest.py", memo, note, other)
        report(code == 0 and "確かめる" not in log, "2つの資料を1つにまとめられる", log)

        print("\n同じ文の検査")
        course = tmp / "course"
        long = "コンテナを削除すると、書き込み用のレイヤーに保存したデータも一緒に失われるため、残したいデータはボリュームに保存します"
        for name, text in {"library/raw/_text/book/001.txt": "前書き\n" + long[:30] + "\n  " + long[30:] + "。\n", "library/raw/_sources/x.md": "別の" * 40,
                           "lecture/01-a/index.qmd": f"---\ntitle: A\n---\n\n## 節\n\n**コンテナ**を削除すると{long[9:]}。\n",
                           "lecture/01-a/_notes/x.md": long, "library/sources/book/extracted/01.md": f"> {long}\n\n```text\n{long}\n```\n\n短く写した「残したいデータはボリュームに保存します」\n",
                           "glossary.qmd": "別の" * 40}.items():
            path = course / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        tool = [sys.executable, "-B", str(SCRIPTS.parents[2] / "kit/tools/check_copy.py")]
        log = subprocess.run(tool, cwd=course, capture_output=True, text=True).stdout
        report("lecture/01-a/index.qmd:7:" in log and "「book」と同じ" in log and "1か所あります" in log, "ページの長い写しだけを見つけ、引用とコードは数えない", log)
        (course / "lecture/01-a/index.qmd").write_text("データは、コンテナと一緒に消えます。\n", encoding="utf-8")
        log = subprocess.run(tool, cwd=course, capture_output=True, text=True).stdout
        report("同じ文が続くところはありません" in log, "書き直した文は知らせない", log)
        names = ["containerd を使う実行環境", "ネットワークファイアウォールの設定", "ストレージドライバーの一覧表"]
        (course / "library/raw/_text/book/002.txt").write_text("\n".join(f"• {n}" for n in names), encoding="utf-8")
        listed = course / "library/sources/book/extracted/02.md"
        for text in ("".join(f"- {n}\n" for n in names), "| 名前 | 用途 |\n| --- | --- |\n" + "| " + " | ".join(names) + " |\n"):
            listed.write_text(text, encoding="utf-8")
            log = subprocess.run(tool, cwd=course, capture_output=True, text=True).stdout
            report("同じ文が続くところはありません" in log, "名前を並べただけの一覧と表は知らせない", log)
        listed.write_text(f"| 説明 |\n| --- |\n| {long} |\n", encoding="utf-8")
        log = subprocess.run(tool, cwd=course, capture_output=True, text=True).stdout
        report("02.md:3:" in log, "表のマスの中の、長い写しは見つける", log)

    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

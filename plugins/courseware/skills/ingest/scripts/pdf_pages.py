"""PDFの形式と目次を示す。ページを選ぶと、ページごとの文字と画像を書き出す。

使い方:
  python pdf_pages.py <PDF>                                      形式、ページ数、目次を示す
  python pdf_pages.py <PDF> --pages 133,217-220 --out <フォルダ>   <番号>.txt と <番号>.png を書き出す
    --dpi 150            画像の細かさ
    --crop 0,0.1,1,0.5   画像の一部だけを切り出す（左、上、右、下を0から1の割合で。文字は書き出さない）
ページは、PDFの先頭から数えた番号で書く。poppler-utils のコマンドを使う。
"""

import argparse
import re
import shutil
import signal
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SCANNED = 40  # 文字がこれより少ないページは、画像だけとみなす
TABLE = re.compile(r"\S {3,}\S.* {3,}\S")
CODE = re.compile(r"^\s*([$#] \S|\w+[({].*[;{]\s*$)")


def run(*command):
    result = subprocess.run([str(c) for c in command], capture_output=True)
    if result.returncode:
        sys.exit(f"{command[0]} が失敗しました\n{result.stderr.decode(errors='replace').strip()[-800:]}")
    return result.stdout.decode("utf-8", errors="replace")


def page_count(pdf):
    return int(re.search(r"^Pages:\s+(\d+)", run("pdfinfo", pdf), re.M)[1])


def page_texts(pdf):
    """全ページの文字を、ページごとの一覧にする。"""
    return run("pdftotext", "-layout", pdf, "-").split("\f")[:page_count(pdf)]


def parse_pages(text, last):
    pages = []
    for part in re.split(r"[,、]", text):
        found = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", part)
        if not found:
            sys.exit(f"ページの書き方が違います：{part}（例：133,217-220）")
        first, end = int(found[1]), int(found[2] or found[1])
        if not 1 <= first <= end <= last:
            sys.exit(f"ページ {part.strip()} がありません。1から{last}までで選んでください")
        pages += range(first, end + 1)
    return sorted(set(pages))


def outline(pdf):
    """PDFに付いている目次（しおり）を、(深さ, 題名, ページ) の一覧にする。"""
    text = run("pdftohtml", "-xml", "-i", "-stdout", "-f", "1", "-l", "1", pdf)
    found = re.search(r"<outline>.*</outline>", text, re.S)
    if not found:
        return []
    rows = []

    def walk(node, depth):
        for child in node:
            if child.tag == "item":
                rows.append((depth, "".join(child.itertext()).strip(), child.get("page")))
            else:
                walk(child, depth + 1)

    try:
        walk(ET.fromstring(found[0]), 0)
    except ET.ParseError:
        return []
    return rows


def images(pdf, first, last):
    """ページごとの、画像の数。"""
    counts = {}
    for line in run("pdfimages", "-list", "-f", first, "-l", last, pdf).splitlines()[2:]:
        page = int(line.split()[0])
        counts[page] = counts.get(page, 0) + 1
    return counts


def overview(pdf):
    texts = page_texts(pdf)
    empty = sum(len("".join(t.split())) < SCANNED for t in texts)
    kind = "文字を取り出せる" if not empty else "画像だけ" if empty == len(texts) else f"文字を取り出せるページと、画像だけのページ（{empty}ページ）が混ざる"
    print(f"{pdf.name}: {len(texts)}ページ、{kind}")
    for key in ("Title", "Author", "CreationDate"):
        if found := re.search(rf"^{key}:\s+(\S.*)$", run("pdfinfo", pdf), re.M):
            print(f"{key}: {found[1]}")
    rows = outline(pdf)
    if not rows:
        print("目次: PDFには付いていません。はじめの数ページを書き出して、紙面の目次を読んでください")
        return
    print("目次（右の数字は、PDFの先頭から数えたページ）:")
    for depth, title, page in rows:
        print(f"{'  ' * depth}{title} … {page or '?'}")


def export(pdf, pages, out, dpi, crop):
    out.mkdir(parents=True, exist_ok=True)
    texts, pictures = page_texts(pdf), images(pdf, pages[0], pages[-1])
    rows = []
    for page in pages:
        area = []
        if crop:
            size = re.search(rf"^Page\s+{page} size:\s+([\d.]+) x ([\d.]+)", run("pdfinfo", "-f", page, "-l", page, pdf), re.M)
            width, height = (float(v) * dpi / 72 for v in size.groups())
            left, top, right, bottom = crop
            area = ["-x", int(left * width), "-y", int(top * height), "-W", int((right - left) * width), "-H", int((bottom - top) * height)]
        run("pdftoppm", "-r", dpi, "-f", page, "-l", page, "-singlefile", "-png", *area, pdf, out / f"{page:03d}")
        if crop:
            continue
        text = texts[page - 1]
        (out / f"{page:03d}.txt").write_text(text, encoding="utf-8")
        chars, lines = len("".join(text.split())), text.splitlines()
        reasons = ["文字がない"] if chars < SCANNED else []
        reasons += ["図か写真"] if pictures.get(page) and chars >= SCANNED else []
        reasons += ["表"] if sum(bool(TABLE.search(line)) for line in lines) >= 3 else []
        reasons += ["コード"] if any(CODE.search(line) for line in lines) else []
        rows.append(f"| {page} | {chars} | {'、'.join(reasons) or '—'} |")
    print(f"{len(pages)}ページを {out} に書き出しました")
    if rows:
        print("| ページ | 文字数 | 見る理由 |\n| --- | --- | --- |\n" + "\n".join(rows))
        print("線だけで描かれた図は見つけられません。本文が図を指していたら、画像を見てください")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--pages")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--dpi", type=int, default=150)
    parser.add_argument("--crop", type=lambda t: [float(v) for v in t.split(",")])
    args = parser.parse_args()
    missing = [c for c in ("pdfinfo", "pdftotext", "pdftoppm", "pdfimages", "pdftohtml") if not shutil.which(c)]
    if missing:
        sys.exit(f"{'、'.join(missing)} がありません。apt-get install -y poppler-utils で入れてください")
    if not args.pdf.is_file():
        sys.exit(f"ファイルがありません：{args.pdf}")
    if args.crop and (len(args.crop) != 4 or not (0 <= args.crop[0] < args.crop[2] <= 1 and 0 <= args.crop[1] < args.crop[3] <= 1)):
        sys.exit("--crop は、左、上、右、下を0から1の割合で書いてください（例：0,0.1,1,0.5）")
    if not args.pages:
        overview(args.pdf)
    elif not args.out:
        sys.exit("--out で、書き出すフォルダを指定してください")
    else:
        export(args.pdf, parse_pages(args.pages, page_count(args.pdf)), args.out, args.dpi, args.crop)


if __name__ == "__main__":
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # head などで途中までしか読まれなくても、エラーを出さない
    main()

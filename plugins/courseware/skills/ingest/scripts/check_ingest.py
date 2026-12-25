"""書き起こしに、ページや文字の抜けがないかを調べる。

「必ず直す」が1つでもあれば終了コード1、「確かめる」だけなら0で終わる。

使い方: python check_ingest.py library/sources/<資料名> <作業フォルダ>
作業フォルダは、pdf_pages.py の --out に指定したもの。そこにあるページを、取り込んだはずのページとする。
"""

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

MARK = re.compile(r"<!-- page: \S+ \| src: p(\d+) -->")
SCANNED = 40  # pdf_pages.py と同じ
COMMAND = re.compile(r"^\s*[$#]\s+(\S.*?)\s*$", re.M)  # 「$ 」か「# 」で始まるコマンド
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
SHORT = 6  # これより短い文字のかたまりは、調べない


def plain(text):
    """空白と記号を除き、全角と半角をそろえる。書式の違いを抜けと数えないため。"""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c)[0] in "LN").lower()


def pieces(text):
    """PDFの文字を、続いて書かれているかたまりに分ける。"""
    return [p.strip() for line in text.splitlines() for p in re.split(r"\s{2,}", line) if len(plain(p)) >= SHORT]


def read_index(path):
    """資料カードのユニットの表を {ファイル: 元のページの集まり} にする。"""
    units = {}
    for file, pages in re.findall(r"^\|\s*(extracted/[^|]+?)\s*\|[^|]*\|\s*([^|]*?)\s*\|$", path.read_text(encoding="utf-8"), re.M):
        units[file] = {n for a, b in re.findall(r"(\d+)(?:\s*-\s*(\d+))?", pages) for n in range(int(a), int(b or a) + 1)}
    return units


def check(source, work):
    must, look = [], []
    files = {p.relative_to(source).as_posix(): p.read_text(encoding="utf-8") for p in sorted(source.glob("extracted/*.md"))}
    marks = {name: [int(n) for n in MARK.findall(text)] for name, text in files.items()}
    counts = Counter(n for found in marks.values() for n in found)
    texts = {int(p.stem): p.read_text(encoding="utf-8") for p in sorted(work.glob("*.txt")) if p.stem.isdigit()}
    if not texts:
        sys.exit(f"{work} に、書き出したページがありません")

    for page in texts:
        if not counts[page]:
            must.append(f"{page}ページの印（<!-- page: … | src: p{page} -->）がありません")
    for name, found in marks.items():
        if len(found) != len(set(found)):
            must.append(f"{name}: 同じページの印が2つ以上あります")
        if found != sorted(found):
            must.append(f"{name}: ページの順が入れ替わっています")

    card = source / "index.md"
    units = read_index(card) if card.is_file() else {}
    if not units:
        must.append("index.md（資料カード）に、ユニットの表がありません")
    for name in files:
        if units and name not in units:
            must.append(f"index.md に {name} の行がありません")
        elif units and units[name] != set(marks[name]):
            must.append(f"index.md の {name} の元のページが、本文の印と合いません")
    must += [f"{name} がありません" for name in units if name not in files]

    # 柱（各ページにくり返し出る書名やページ番号）は、数字を除いて比べて、抜けに数えない
    repeated = Counter(key for text in texts.values() for key in {re.sub(r"\d", "", plain(p)) for p in pieces(text)})
    header = {key for key, n in repeated.items() if n >= max(3, len(texts) * 0.5)}
    written = plain(re.sub(r"<!--.*?-->", "", "".join(files.values()), flags=re.S))
    scanned = [page for page, text in texts.items() if len("".join(text.split())) < SCANNED]
    numbers = set(NUMBER.findall(unicodedata.normalize("NFKC", re.sub(r"<!--.*?-->", "", "\n".join(files.values()), flags=re.S))))
    symbols = re.sub(r"\s", "", "".join(files.values()))
    total = lost = 0
    for page, text in texts.items():
        # 短い語は上の照合から外れるので、表などの数値は別に調べる
        body = [line for line in text.splitlines() if re.sub(r"\d", "", plain(line)) not in header]
        absent = dict.fromkeys(n for n in NUMBER.findall(unicodedata.normalize("NFKC", "\n".join(body))) if len(n) > 1 and n not in numbers)
        if absent:
            look.append(f"{page}ページ: 数値「{'」「'.join(absent)}」が見つかりません")
        for command in COMMAND.findall(text):  # 記号の写し間違いも見つけるため、空白だけを除いて比べる
            if re.sub(r"\s", "", command) not in symbols:
                look.append(f"{page}ページ: コマンド「{command[:80]}」が、記号まで同じ形では見つかりません")
        for piece in pieces(text):
            if re.sub(r"\d", "", plain(piece)) in header:
                continue
            total += 1
            if plain(piece) not in written:
                lost += 1
                look.append(f"{page}ページ: 「{piece[:60]}」が見つかりません")
    print(f"{len(texts)}ページ、文字のかたまり {total}個のうち {total - lost}個を確かめました")
    if scanned:
        look.append(f"{'、'.join(map(str, scanned))}ページは文字がないため、機械では確かめていません。画像と見比べてください")
    for name, text in files.items():
        if n := text.count("[判読不能"):
            look.append(f"{name}: 判読不能が{n}か所あります")
    return must, look


def main():
    if len(sys.argv) != 3 or not all(Path(p).is_dir() for p in sys.argv[1:]):
        sys.exit("使い方: python check_ingest.py library/sources/<資料名> <作業フォルダ>")
    must, look = check(Path(sys.argv[1]), Path(sys.argv[2]))
    for title, found in (("必ず直す", must), ("確かめる", look)):
        if found:
            print(f"\n{title}\n" + "\n".join(f"- {m}" for m in found))
    if not must and not look:
        print("抜けは見つかりませんでした")
    sys.exit(1 if must else 0)


if __name__ == "__main__":
    main()

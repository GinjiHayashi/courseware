"""教材のページと整理した資料に、元の資料と同じ文が長く続くところがないかを調べる。

見つかったところは、自分の言葉に直すか、引用（>）にして出典を付ける。引用とコードは調べない。
一覧と表は、項目とマスごとに比べる。名前や値を並べただけのところを、同じ文と数えないため。
見つかっても終了コードは0。確かめるための一覧で、よい悪いは決めない。

使い方: python _kit/tools/check_copy.py [ファイルやフォルダ...]
省くと、lecture/、glossary.qmd、index.qmd、library/sources/ を調べる。
"""

import re
import sys
import unicodedata
from pathlib import Path

LENGTH = 40  # この字数より長く同じなら知らせる
RAW = Path("library/raw")
CUT = "\0"  # 項目やマスの切れ目。元の資料にはないので、またいで一致しない
TEXTS = {".txt", ".md", ".qmd", ".html"}


def plain(text):
    """記号と空白を除き、{残した文字列, 元の位置} にする。書式の違いを、違う文と数えないため。"""
    kept = [(c, i) for i, raw in enumerate(text) for c in unicodedata.normalize("NFKC", raw).lower()
            if c == CUT or unicodedata.category(c)[0] in "LN"]
    return "".join(c for c, _ in kept), [i for _, i in kept]


def blank(match):
    return re.sub(r"[^\n]", " ", match[0])


def body(text):
    """先頭の設定、コード、引用、コメント、URLを空白にし、一覧と表に切れ目を入れる。行の位置は変えない。"""
    text = re.sub(r"\A---\n.*?\n---\n", blank, text, flags=re.S)
    text = re.sub(r"^ {0,3}(`{3,}|~{3,}).*?^ {0,3}\1[ \t]*$", blank, text, flags=re.M | re.S)
    text = re.sub(r"<!--.*?-->", blank, text, flags=re.S)
    text = re.sub(r"^\s*>.*$", blank, text, flags=re.M)
    text = re.sub(r"https?://[^\s)>]+|`[^`\n]+`", blank, text)
    text = re.sub(r"^\s*(?:[-*+]|\d+\.)(?=\s)", lambda m: m[0][:-1] + CUT, text, flags=re.M)
    return re.sub(r"^\s*\|.*$", lambda m: m[0].replace("|", CUT), text, flags=re.M)


def originals():
    """元の資料の文字を {名前: 文字列} にする。"""
    found = {}
    for path in sorted(RAW.rglob("*")) if RAW.is_dir() else []:
        inside = path.relative_to(RAW).parts
        if path.is_file() and path.suffix.lower() in TEXTS and inside[0] != "_sources":
            name = inside[1] if inside[0] == "_text" and len(inside) > 2 else inside[0]
            words = path.read_text(encoding="utf-8", errors="replace").replace(CUT, " ")
            found[name] = found.get(name, "") + plain(words)[0]
    return found


def grams(texts):
    """LENGTH字ごとの並びを {並び: 資料の名前} にする。"""
    return {text[i:i + LENGTH]: name for name, text in texts.items() for i in range(len(text) - LENGTH + 1)}


def matches(text, known):
    """同じ文が続くところを、(行, 文, 資料の名前) の一覧で返す。"""
    letters, places = plain(body(text))
    found, i = [], 0
    while i <= len(letters) - LENGTH:
        name = known.get(letters[i:i + LENGTH])
        if name is None:
            i += 1
            continue
        end = i + LENGTH
        while end < len(letters) and letters[end - LENGTH + 1:end + 1] in known:
            end += 1
        first, last = places[i], places[end - 1]
        found.append((text.count("\n", 0, first) + 1, " ".join(text[first:last + 1].split()), end - i, name))
        i = end
    return found


def targets(names):
    paths = [Path(n) for n in names] or [Path("lecture"), Path("glossary.qmd"), Path("index.qmd"), Path("library/sources")]
    for path in paths:
        if path.is_dir():
            yield from sorted(p for p in path.rglob("*") if p.suffix in (".md", ".qmd")
                              and not any(part.startswith("_") for part in p.relative_to(path).parts))
        elif path.is_file():
            yield path


def main():
    known = grams(originals())
    if not known:
        print("元の資料の文字がないので、調べていません（library/raw/ に資料がないか、つながっていません）")
        return
    total = 0
    for path in targets(sys.argv[1:]):
        for line, words, length, name in matches(path.read_text(encoding="utf-8"), known):
            total += 1
            print(f"{path}:{line}: {length}字が「{name}」と同じです「{words[:60]}{'…' if len(words) > 60 else ''}」")
    print(f"{total}か所あります。自分の言葉に直すか、引用にして出典を付けてください" if total else "元の資料と同じ文が続くところはありません")


if __name__ == "__main__":
    main()

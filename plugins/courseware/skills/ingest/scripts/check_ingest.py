"""整理した資料に、元の資料の情報が抜けていないかを調べる。

元のページと行が、すべてどこかの見出しに割り当てられているか、数値、コマンド、用語が
残っているかを見る。文は書き直してあるので、同じ文があるかは調べない。
「必ず直す」が1つでもあれば終了コード1、「確かめる」だけなら0で終わる。

使い方: python check_ingest.py library/sources/<資料名> <元の資料>...
元の資料は、pdf_pages.py の --out に指定したフォルダか、文字のファイル。
"""

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

MARK = re.compile(r"<!--\s*src:\s*(.*?)\s*-->")
PLACE = re.compile(r"(?:(?P<name>\S.*?)\s+)?(?P<kind>[pL])(?P<first>\d+)(?:\s*-\s*[pL]?(?P<last>\d+))?")
SCANNED = 40  # pdf_pages.py と同じ
COMMAND = re.compile(r"^\s*[$#]\s+(\S.*?)\s*$", re.M)  # 「$ 」か「# 」で始まるコマンド
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
# 英字の名前（docker、cgroup_v2 など）と、カタカナの用語
TERM = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-_./][A-Za-z0-9]+)*|[ァ-ヴー]{3,}")
COMMON = set("the and for with that this from are was not you can will have has its into than then when which "
             "http https www com html pdf".split())
LIMIT = 40  # 1つの場所について、続けて示す数


def normal(text):
    """全角と半角をそろえ、行の折り返しで切れたカタカナの語をつなぐ。"""
    return re.sub(r"(?<=[ァ-ヴー])\n[ \t]*(?=[ァ-ヴー])", "", unicodedata.normalize("NFKC", text))


def fold(word):
    """用語を比べる形にする。大文字と小文字、長音の有無（データ、データー）の違いは見ない。"""
    return word.lower().replace("ー", "")


class Original:
    """元の資料1つ。ページか行の番号と、その文字を持つ。"""

    def __init__(self, path):
        self.name = path.name
        pages = {int(p.stem): p.read_text(encoding="utf-8") for p in sorted(path.glob("*.txt")) if p.stem.isdigit()} if path.is_dir() else {}
        texts = sorted(path.glob("text.md")) if path.is_dir() else [path]
        if pages:
            self.kind, self.parts = "p", pages
        elif texts:
            lines = texts[0].read_text(encoding="utf-8").splitlines()
            self.kind, self.parts = "L", {n: line for n, line in enumerate(lines, 1) if line.strip()}
        else:
            sys.exit(f"{path} に、取り出した文字がありません")
        self.header = self.repeated() if pages else set()

    def repeated(self):
        """各ページにくり返し出る書名やページ番号。抜けに数えない。"""
        keys = Counter(key for text in self.parts.values() for key in {self.key(line) for line in text.splitlines()})
        return {key for key, n in keys.items() if key and n >= max(3, len(self.parts) * 0.5)}

    @staticmethod
    def key(line):
        return re.sub(r"[\d\s]", "", normal(line))

    def body(self, number):
        return "\n".join(line for line in self.parts[number].splitlines() if self.key(line) not in self.header)

    def label(self, numbers):
        """番号の一覧を「p3-5、p8」の形にする。"""
        spans = []
        for n in sorted(numbers):
            if spans and n == spans[-1][1] + 1:
                spans[-1][1] = n
            else:
                spans.append([n, n])
        return "、".join(f"{self.kind}{a}" + (f"-{b}" if b > a else "") for a, b in spans)


def places(text, originals):
    """元の場所の書き方を読み、{資料の名前: 番号の集まり} と、読めなかったものを返す。"""
    found, wrong, name = {}, [], originals[0].name if len(originals) == 1 else None
    kinds = {o.name: o.kind for o in originals}
    for part in filter(None, (p.strip() for p in re.split(r"[、,]", text))):
        match = PLACE.fullmatch(part)
        name = (match and match["name"]) or name
        if not match or kinds.get(name) != match["kind"]:
            wrong.append(part)
            continue
        found.setdefault(name, set()).update(range(int(match["first"]), int(match["last"] or match["first"]) + 1))
    return found, wrong


def read_index(text):
    """資料カードの本文の表を {ファイル: 元の場所} にする。"""
    return dict(re.findall(r"^\|\s*(extracted/[^|]+?)\s*\|[^|]*\|\s*([^|]*?)\s*\|$", text, re.M))


def missing(pattern, text, written, skip=lambda word: False):
    """text にあって written にない語を、出てくる順に返す。"""
    return list(dict.fromkeys(w for w in pattern.findall(text) if fold(w) not in written and not skip(w)))


def filled(found, by_name):
    """行で示した元の場所から、空行の番号を除く。空行を含めて書いても、分けて書いても同じとみなす。"""
    return {name: numbers & set(by_name[name].parts) if by_name[name].kind == "L" else numbers for name, numbers in found.items()}


def check(source, originals):
    must, look = [], []
    by_name = {o.name: o for o in originals}
    files = {p.relative_to(source).as_posix(): p.read_text(encoding="utf-8") for p in sorted(source.glob("extracted/*.md"))}
    card = source / "index.md"
    card_text = card.read_text(encoding="utf-8") if card.is_file() else ""
    index = read_index(card_text)
    if not index:
        must.append("index.md（資料カード）に、本文の表がありません")
    for title in ("省いたもの", "要確認"):
        if card_text and not re.search(rf"^## {title}\s*$", card_text, re.M):
            must.append(f"index.md に「{title}」の節がありません。ないときは「なし」と書いてください")

    covered = {name: set() for name in by_name}
    for file, text in files.items():
        in_file = {}
        for mark in MARK.findall(text):
            found, wrong = places(mark, originals)
            must += [f"{file}: 元の場所「{part}」を読めません（例：p133-134、L10-25）" for part in wrong]
            for name, numbers in found.items():
                in_file.setdefault(name, set()).update(numbers)
        for name, numbers in in_file.items():
            covered[name] |= numbers
        for title in re.findall(r"^## .+\n(?!\s*<!--\s*src:)", re.sub(r"^(`{3,}|~{3,}).*?^\1", "", text, flags=re.M | re.S), re.M):
            must.append(f"{file}: 「{title.strip()}」の下に、元の場所がありません")
        if index and file not in index:
            must.append(f"index.md に {file} の行がありません")
        elif index and filled(places(index[file], originals)[0], by_name) != filled(in_file, by_name):
            must.append(f"index.md の {file} の元の場所が、本文と合いません")
    must += [f"{file} がありません" for file in index if file not in files]

    omitted = re.search(r"^## 省いたもの\s*$(.*?)(?=^## |\Z)", card_text, re.M | re.S)
    skipped = {}
    for line in re.findall(r"^- ([^：:\n]+)[：:]", omitted[1] if omitted else "", re.M):
        for name, numbers in places(line, originals)[0].items():
            skipped.setdefault(name, set()).update(numbers)

    body = normal(re.sub(r"<!--.*?-->", "", "\n".join([*files.values(), omitted[1] if omitted else ""]), flags=re.S))
    numbers, terms = set(NUMBER.findall(body)), {fold(w) for w in TERM.findall(body)}
    joined, folded = re.sub(r"\s", "", body), fold(body)
    for original in originals:
        gone = set(original.parts) - covered[original.name] - skipped.get(original.name, set())
        prefix = f"{original.name} " if len(originals) > 1 else ""
        if gone:
            must.append(f"{prefix}{original.label(gone)} が、どの見出しにもありません。省いたのなら「省いたもの」に書いてください")
        extra = covered[original.name] - set(original.parts)
        if original.kind == "p" and extra:
            must.append(f"{prefix}{original.label(extra)} は、渡された範囲にありません")
        scanned = []
        for number in original.parts:
            if number in gone:
                continue
            text, where = normal(original.body(number)), f"{prefix}{original.kind}{number}"
            if original.kind == "p" and len("".join(original.parts[number].split())) < SCANNED:
                scanned.append(number)
            lost = missing(NUMBER, text, numbers, lambda w: len(w) < 2)
            if lost:
                look.append(f"{where}: 数値「{'」「'.join(lost[:LIMIT])}」が見つかりません")
            for command in COMMAND.findall(text) if original.kind == "p" else ():
                if re.sub(r"\s", "", command) not in joined:
                    look.append(f"{where}: コマンド「{command[:80]}」が、記号まで同じ形では見つかりません")
            lost = missing(TERM, text, terms, lambda w: len(w) < 3 or w.lower() in COMMON or fold(w) in folded)
            if lost:
                look.append(f"{where}: 用語「{'」「'.join(lost[:LIMIT])}」が見つかりません")
        if scanned:
            look.append(f"{prefix}{original.label(scanned)} は文字がないため、機械では確かめていません。画像と見比べてください")
        size = sum(len("".join(t.split())) for n, t in original.parts.items() if n in covered[original.name])
        print(f"{original.name}: {len(original.parts)}{'ページ' if original.kind == 'p' else '行'}、{size}字")
    written = len("".join(body.split()))
    print(f"整理した資料: {len(files)}ファイル、{written}字")
    for file, text in files.items():
        if n := text.count("[判読不能"):
            look.append(f"{file}: 判読不能が{n}か所あります")
    return must, look


def main():
    paths = [Path(p) for p in sys.argv[1:]]
    if len(paths) < 2 or not paths[0].is_dir() or not all(p.exists() for p in paths):
        sys.exit("使い方: python check_ingest.py library/sources/<資料名> <元の資料>...")
    must, look = check(paths[0], [Original(p) for p in paths[1:]])
    for title, found in (("必ず直す", must), ("確かめる", look)):
        if found:
            print(f"\n{title}\n" + "\n".join(f"- {m}" for m in found))
    if not must and not look:
        print("抜けは見つかりませんでした")
    sys.exit(1 if must else 0)


if __name__ == "__main__":
    main()

"""ページの原稿（.qmd）を、検査しやすい形に読み分ける。check_pages.py と check_text.py が使う。"""

import re
from dataclasses import dataclass
from pathlib import Path

FENCE = re.compile(r"\s*(`{3,}|~{3,})(.*)")
HEADING = re.compile(r"(#{1,6})\s+(.+?)\s*(?:\{([^}]*)\})?\s*$")
ITEM = re.compile(r"\s*(?:[-*+]|\d+\.|:)\s+(.*)")


@dataclass
class Block:
    """原稿のひとまとまり。kind は heading、paragraph、item、cell、raw のどれか。"""

    kind: str
    line: int
    text: str
    level: int = 0
    attributes: str = ""


def pages(root):
    """ページになる原稿を、表紙、用語集、ユニットの順に返す。"""
    found = [root / "index.qmd", root / "glossary.qmd", *sorted((root / "lecture").glob("*/index.qmd"))]
    return [path for path in found if path.is_file()]


def read(path):
    """先頭の設定、コード、数式、コメントを空行に置き換えた行の一覧を返す。行番号は変わらない。"""
    text = Path(path).read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    lines, result = text.splitlines(), []
    fence, skip = None, None
    for number, line in enumerate(lines):
        mark = FENCE.match(line)
        if skip:  # 設定か数式の中
            if line.strip().startswith(skip):
                skip = None
            result.append("")
        elif fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = None
            result.append("")
        elif number == 0 and line.strip() == "---":
            skip = "---"
            result.append("")
        elif mark:
            fence = mark[1]
            result.append("")
        elif line.strip().startswith("$$"):
            if not line.strip()[2:].rstrip().endswith("$$"):
                skip = "$$"
            result.append("")
        else:
            result.append(line)
    return result


def blocks(path):
    """原稿を Block の一覧にする。段落は、続いた行を1つにまとめる。"""
    found, open_block = [], None
    for number, line in enumerate(read(path), 1):
        text = line.strip()
        if not text:
            open_block = None
        elif heading := HEADING.match(text):
            found.append(Block("heading", number, heading[2], len(heading[1]), heading[3] or ""))
            open_block = None
        elif text.startswith((":::", "<", "{{<")):
            found.append(Block("raw", number, text))
            open_block = None
        elif text.startswith("|"):
            if not re.fullmatch(r"[|:\-\s]+", text):
                found += [Block("cell", number, cell.strip()) for cell in text.strip("|").split("|") if cell.strip()]
            open_block = None
        elif item := ITEM.match(line):
            open_block = Block("item", number, item[1])
            found.append(open_block)
        elif open_block:
            open_block.text += "\n" + text
        else:
            open_block = Block("paragraph", number, text)
            found.append(open_block)
    return found

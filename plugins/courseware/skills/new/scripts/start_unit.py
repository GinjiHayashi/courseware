"""ユニットのフォルダをひな形から作り、サイドバーと章の説明に足す。

IDとタイトル、章は _plan/units.md から取る。サイドバーには、フォルダのあるユニットだけを表の順に並べる。

使い方: python start_unit.py <ユニットのID>（教材リポジトリのルートで実行）
"""

import json
import re
import shutil
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[3] / "templates/unit"
ROOT = Path.cwd()
CONFIG = ROOT / "_quarto.yml"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_kit/tools"))

FIRST = "        href: index.qmd\n"
LAST = "      - glossary.qmd\n"
DESCRIPTIONS = re.compile(r"^chapter-descriptions:.*\n(?:[ \t]+.*\n)*", re.M)


def quote(text):
    return json.dumps(text, ensure_ascii=False)


def replace(text, old, new, name):
    if text.count(old) != 1:
        sys.exit(f"{name} に「{old.strip()}」が1つだけあるはずです。手で直してください")
    return text.replace(old, new)


def sidebar(text, chapters, units):
    """サイドバーの「はじめに」と「用語集」の間と、章の説明を書き換える。"""
    if text.count(FIRST) != 1 or text.count(LAST) != 1 or len(DESCRIPTIONS.findall(text)) != 1:
        sys.exit("_quarto.yml のサイドバーか chapter-descriptions の形が、ひな形と違います。手で直してください")
    head, rest = text.split(FIRST)
    between, tail = rest.split(LAST)
    listed = [f"lecture/{unit['ID']}/index.qmd" for unit in units]
    if extra := [page for page in re.findall(r"lecture/\S+\.qmd", between) if page not in listed]:
        sys.exit(f"サイドバーの {'、'.join(extra)} が、_plan/units.md にありません")

    sections, descriptions = "", ""
    for chapter in chapters:
        pages = [unit["ID"] for unit in units if unit["章"] == chapter["章"] and (ROOT / "lecture" / unit["ID"]).is_dir()]
        if pages:
            sections += f"      - section: {quote(chapter['章'])}\n        contents:\n"
            sections += "".join(f"          - lecture/{page}/index.qmd\n" for page in pages)
            descriptions += f"  {quote(chapter['章'])}: {quote(chapter['説明'])}\n"
    text = head + FIRST + sections + LAST + tail
    return DESCRIPTIONS.sub(lambda _: "chapter-descriptions:\n" + descriptions, text)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    from check_contract import CHAPTERS, UNITS, read_table

    plan = (ROOT / UNITS[0]).read_text(encoding="utf-8")
    chapters, units = read_table(plan, CHAPTERS[2]) or [], read_table(plan, UNITS[2]) or []
    unit = next((row for row in units if row["ID"] == sys.argv[1]), None)
    if unit is None:
        sys.exit(f"{sys.argv[1]} が _plan/units.md にありません")
    folder = ROOT / "lecture" / unit["ID"]
    if folder.exists():
        sys.exit(f"{folder.relative_to(ROOT)} は、もうあります")

    shutil.copytree(TEMPLATE, folder)
    try:
        config = sidebar(CONFIG.read_text(encoding="utf-8"), chapters, units)
        state, page = folder / "_unit.yml", folder / "index.qmd"
        text = replace(state.read_text(encoding="utf-8"), "id: 00-unit-name", f"id: {unit['ID']}", "_unit.yml")
        state.write_text(replace(text, "title: ページのタイトル", f"title: {quote(unit['タイトル'])}", "_unit.yml"), encoding="utf-8")
        text = page.read_text(encoding="utf-8")
        page.write_text(replace(text, 'title: "ページのタイトル"', f"title: {quote(unit['タイトル'])}", "index.qmd"), encoding="utf-8")
    except SystemExit:
        shutil.rmtree(folder)
        raise
    CONFIG.write_text(config, encoding="utf-8")
    print(f"作成しました: {folder.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

"""教材リポジトリが、決められた構成、状態ファイルの書式、名前の規則を守っているかを検査する。

使い方: python _kit/tools/check_contract.py（教材リポジトリのルートで実行）
守っていれば終了コード0、直すところがあれば一覧を示して1で終わる。
"""

import re
import sys
from pathlib import Path

try:
    import yaml
except ModuleNotFoundError:
    sys.exit("PyYAML がありません。教材のコンテナの中で実行してください")

REQUIRED = ["_quarto.yml", "index.qmd", "glossary.qmd", "CLAUDE.md", "_kit/tokens.json", "_plan/course.yml"]
COURSE_STAGES = ["initialized", "sources", "ingest", "materials", "knowledge-map", "units", "libraries", "done"]
UNIT_STAGES = ["outline", "draft", "figures", "handson", "review", "done"]
FIGURE_TYPES = ["svg", "js", "manim"]
FIGURE_STATUSES = ["todo", "draft", "approved"]

WORDS = r"[a-z0-9]+(-[a-z0-9]+)*"
UNIT_NAME = re.compile(rf"\d{{2}}-{WORDS}")
HANDSON_NAME = re.compile(WORDS)
FIGURE_ID = re.compile(r"F[1-9]\d*")


class Checker:
    def __init__(self, root):
        self.root = root
        self.problems = []

    def add(self, path, message):
        self.problems.append(f"{path.relative_to(self.root)}: {message}")

    def load(self, path):
        """YAMLを読む。読めなければ問題を記録して None を返す。"""
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            self.add(path, "UTF-8で保存してください")
            return None
        except yaml.YAMLError as error:
            mark = getattr(error, "problem_mark", None)
            self.add(path, f"{f'{mark.line + 1}行目付近を' if mark else ''}YAMLとして読めません")
            return None
        if not isinstance(data, dict):
            self.add(path, "「項目: 値」の形で書いてください")
            return None
        return data

    def keys(self, path, data, required, optional=(), where=""):
        for key in required:
            if key not in data:
                self.add(path, f"{where}{key} がありません")
        for key in data:
            if key not in required and key not in optional:
                self.add(path, f"{where}{key} は決まりにない項目です。使えるのは {'、'.join([*required, *optional])}")

    def text(self, path, data, key, where=""):
        if key in data and not (isinstance(data[key], str) and data[key].strip()):
            self.add(path, f"{where}{key} には文字を書いてください（数字だけのときは引用符で囲む）")

    def choice(self, path, data, key, choices, where=""):
        if key in data and data[key] not in choices:
            self.add(path, f"{where}{key} の「{data[key]}」は決まりにありません。使えるのは {'、'.join(choices)}")

    def items(self, path, data, key):
        value = data.get(key, [])
        if isinstance(value, list):
            return value
        self.add(path, f"{key} は一覧で書いてください。ないときは []")
        return []

    def course(self):
        for name in REQUIRED:
            if not (self.root / name).is_file():
                self.add(self.root / name, "ファイルがありません")
        path = self.root / "_plan/course.yml"
        data = self.load(path) if path.is_file() else None
        if data is not None:
            self.keys(path, data, ["title", "stage"])
            self.text(path, data, "title")
            self.choice(path, data, "stage", COURSE_STAGES)

    def handson(self):
        for folder in folders(self.root / "handson"):
            if not HANDSON_NAME.fullmatch(folder.name):
                self.add(folder, "フォルダ名は小文字の英数字とハイフンで付けてください（例：dig-trace）")

    def unit(self, folder):
        if not UNIT_NAME.fullmatch(folder.name):
            self.add(folder, "フォルダ名は「2桁の番号-短い英語名」にしてください（例：03-dns）")
        path = folder / "_unit.yml"
        if not path.is_file():
            self.add(path, "ファイルがありません")
            return
        data = self.load(path)
        if data is None:
            return
        self.keys(path, data, ["id", "title", "stage", "figures", "handson"])
        if "id" in data and data["id"] != folder.name:
            self.add(path, f"id の「{data['id']}」をフォルダ名の「{folder.name}」に合わせてください")
        self.text(path, data, "title")
        self.choice(path, data, "stage", UNIT_STAGES)

        step = UNIT_STAGES.index(data["stage"]) if data.get("stage") in UNIT_STAGES else 0
        page = folder / "index.qmd"
        sections = None  # 見出しとの照合は、本文を書き終えてから行う
        if step >= UNIT_STAGES.index("figures"):
            if page.is_file():
                sections = headings(page)
            else:
                self.add(page, "ファイルがありません")
        self.figures(path, self.items(path, data, "figures"), sections)

        for name in self.items(path, data, "handson"):
            if not (isinstance(name, str) and HANDSON_NAME.fullmatch(name)):
                self.add(path, f"handson の「{name}」は演習のフォルダ名で書いてください（例：dig-trace）")
            elif step >= UNIT_STAGES.index("review") and not (self.root / "handson" / name).is_dir():
                self.add(path, f"handson の「{name}」が handson/ にありません")

    def figures(self, path, figures, sections):
        ids = [f.get("id") for f in figures if isinstance(f, dict)]
        for name in sorted({str(i) for i in ids if i is not None and ids.count(i) > 1}):
            self.add(path, f"図のID「{name}」が重複しています")
        for number, figure in enumerate(figures, 1):
            if not isinstance(figure, dict):
                self.add(path, f"figures の{number}番目は {{ id: F1, type: svg, … }} の形で書いてください")
                continue
            name = figure.get("id")
            where = f"figures の {name} の " if name else f"figures の{number}番目の "
            self.keys(path, figure, ["id", "type", "status", "section"], ["data"], where)
            if "id" in figure and not (isinstance(name, str) and FIGURE_ID.fullmatch(name)):
                self.add(path, f"図のID「{name}」は F1、F2 の形にしてください")
            self.choice(path, figure, "type", FIGURE_TYPES, where)
            self.choice(path, figure, "status", FIGURE_STATUSES, where)
            self.text(path, figure, "section", where)
            section = figure.get("section")
            if sections is not None and isinstance(section, str) and section.strip() not in sections:
                self.add(path, f"{where}section の「{section}」が index.qmd の見出し（##）にありません")
            if "data" in figure:
                owner, _, file = str(figure["data"]).partition("/")
                if owner not in ids or not file:
                    self.add(path, f"{where}data は、このページの図のIDから始まるパスで書いてください（例：F2/data.json）")

    def run(self):
        self.course()
        self.handson()
        for folder in folders(self.root / "lecture"):
            self.unit(folder)
        return self.problems


def folders(parent):
    if not parent.is_dir():
        return []
    return sorted(p for p in parent.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))


def headings(page):
    """節（##）の見出しを集める。コードの中の ## は数えない。"""
    found, fence = set(), None
    for line in page.read_text(encoding="utf-8").splitlines():
        mark = re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = None
        elif mark:
            fence = mark[1]
        elif title := re.match(r"##\s+(.+?)(\s+#+)?(\s*\{[^}]*\})?\s*$", line):
            found.add(title[1].strip())
    return found


def main():
    problems = Checker(Path.cwd()).run()
    if problems:
        sys.exit("決まりに合わないところがあります\n" + "\n".join(f"- {p}" for p in problems))
    print("構成、状態ファイル、名前は決まりどおりです")


if __name__ == "__main__":
    main()

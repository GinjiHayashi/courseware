"""教材リポジトリが、決められた構成、状態ファイルの書式、名前の規則を守っているかを検査する。

使い方: python _kit/tools/check_contract.py（教材リポジトリのルートで実行）
守っていれば終了コード0、直すところがあれば一覧を示して1で終わる。
"""

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ModuleNotFoundError:
    sys.exit("PyYAML がありません。python _kit/tools/setup_env.py を実行してください")

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_handson import fingerprint  # noqa: E402

REQUIRED = ["_quarto.yml", "index.qmd", "glossary.qmd", "CLAUDE.md", "_kit/tokens.json", "_plan/course.yml"]
COURSE_STAGES = ["initialized", "sources", "ingest", "materials", "knowledge-map", "units", "libraries", "done"]
UNIT_STAGES = ["outline", "draft", "figures", "handson", "review", "done"]
FIGURE_TYPES = ["svg", "js", "manim"]
FIGURE_STATUSES = ["todo", "draft", "approved"]
MATERIAL_USES = ["必ず入れる", "任意", "入れない"]
PRIORITIES = ["高", "中", "低"]
# 計画の資料と、それを作る段階、表の列
MATERIALS = ("_plan/materials.md", "materials", ["ID", "素材", "出どころ", "扱い"])
CONCEPTS = ("_plan/knowledge-map.md", "knowledge-map", ["ID", "概念", "説明", "前提"])
CHAPTERS = ("_plan/units.md", "units", ["章", "説明"])
UNITS = ("_plan/units.md", "units", ["ID", "タイトル", "章", "狙い", "概念", "素材", "優先度"])
OUTLINE = ["節", "狙い", "素材", "図の候補"]
PROPOSALS = ("_plan/proposals.md", "initialized", ["日付", "場所", "提案", "状態"])
# 方針。ない教材（0.12.0 までに作ったもの）は、そのまま認める
BRIEF = ("_plan/brief.md", "initialized", ["項目", "内容"])
BRIEF_ITEMS = ["読者", "目的", "扱う範囲", "前提とする知識"]
PROPOSAL_STATES = ["未対応", "対応済み", "見送り"]
# setup_env.py が入れるので、requirements.txt に書かないライブラリ
PREINSTALLED = {"matplotlib"}
LIBRARIES = ("_plan/libraries.md", "libraries", ["ライブラリ", "用途", "使うユニット", "ライセンス"])

# 素材のライセンス。ない教材（0.14.2 までに作ったもの）は、そのまま認める
LICENSES = ("_plan/licenses.md", "initialized", ["素材", "種類", "ライセンス", "商用利用", "出典", "使う場所"])
LICENSE_KINDS = ["資料", "画像", "アイコン", "データ", "ライブラリ"]
COMMERCIAL_USES = ["可", "条件つき", "不可", "要確認"]
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".mp4", ".webm"}

WORDS = r"[a-z0-9]+(-[a-z0-9]+)*"
UNIT_NAME = re.compile(rf"\d{{2}}-{WORDS}")
HANDSON_NAME = re.compile(WORDS)
FIGURE_ID = re.compile(r"F[1-9]\d*")

MATERIAL_ID = re.compile(r"M[1-9]\d*")
CONCEPT_ID = re.compile(r"C[1-9]\d*")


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
        """教材全体の状態を調べ、いまの段階を返す。"""
        for name in REQUIRED:
            if not (self.root / name).is_file():
                self.add(self.root / name, "ファイルがありません")
        path = self.root / "_plan/course.yml"
        data = self.load(path) if path.is_file() else None
        if data is not None:
            self.keys(path, data, ["title", "stage"], ["preview", "share"])
            self.text(path, data, "title")
            for key in ("preview", "share"):  # 確認用と共有用のアーティファクト
                if key in data and not str(data[key]).startswith("https://claude.ai/"):
                    self.add(path, f"{key} には、アーティファクトのURL（https://claude.ai/…）を書いてください")
            self.choice(path, data, "stage", COURSE_STAGES)
            if data.get("stage") in COURSE_STAGES:
                return data["stage"]
        return COURSE_STAGES[0]

    def table(self, spec, stage, pattern=None):
        """計画の資料から表を読み、行の一覧を返す。まだ作っていなければ None を返す。"""
        name, made_in, columns = spec
        path = self.root / name
        if not path.is_file():
            if COURSE_STAGES.index(stage) > COURSE_STAGES.index(made_in):
                self.add(path, "ファイルがありません")
            return None
        rows = read_table(path.read_text(encoding="utf-8"), columns)
        if rows is None:
            self.add(path, f"表がありません。列は {'、'.join(columns)} の順にしてください")
            return None
        key, seen = columns[0], set()
        for number, row in enumerate(rows, 1):
            if len(row) != len(columns):
                self.add(path, f"「{key}」の表の{number}行目は、列の数が合いません")
                continue
            value = row[key]
            if value in seen:
                self.add(path, f"{key}「{value}」が重複しています")
            seen.add(value)
            if pattern and not pattern.fullmatch(value):
                self.add(path, f"{key}「{value}」の形が決まりに合いません")
            for column in columns:
                if not row[column]:
                    self.add(path, f"{value or f'{number}行目'} の{column}が空です。ないときは — と書いてください")
        return [row for row in rows if len(row) == len(columns)]

    def plan(self, stage):
        """棚卸し、知識マップ、ユニット一覧のつながりを調べる。"""
        self.brief(stage)
        self.licenses(stage)
        materials = self.table(MATERIALS, stage, MATERIAL_ID)
        concepts = self.table(CONCEPTS, stage, CONCEPT_ID)
        chapters = self.table(CHAPTERS, stage)
        units = self.table(UNITS, stage, UNIT_NAME)
        libraries = self.table(LIBRARIES, stage)
        if libraries is not None and COURSE_STAGES.index(stage) > COURSE_STAGES.index("libraries"):
            self.requirements(libraries)
        for row in self.table(PROPOSALS, stage) or []:
            self.choice(self.root / PROPOSALS[0], row, "状態", PROPOSAL_STATES, f"{row['日付']} の提案の")

        for row in materials or []:
            self.choice(self.root / MATERIALS[0], row, "扱い", MATERIAL_USES, f"{row['ID']} の")
        if concepts is not None:
            path = self.root / CONCEPTS[0]
            known = {row["ID"] for row in concepts}
            for row in concepts:
                for need in split(row["前提"]):
                    if need not in known:
                        self.add(path, f"{row['ID']} の前提「{need}」が表にありません")
            for loop in find_loops({row["ID"]: split(row["前提"]) for row in concepts}):
                self.add(path, f"前提が輪になっています：{' → '.join(loop)}")
        if units is not None:
            self.units(units, materials, concepts, chapters)

    def brief(self, stage):
        """方針の4つの項目があり、棚卸しに進む前に決まっているかを調べる。"""
        path = self.root / BRIEF[0]
        if not path.is_file():
            return
        rows = {row["項目"]: row["内容"] for row in self.table(BRIEF, stage) or []}
        for item in BRIEF_ITEMS:
            if item not in rows:
                self.add(path, f"「{item}」の行がありません")
            elif rows[item] == "未定" and COURSE_STAGES.index(stage) >= COURSE_STAGES.index("materials"):
                self.add(path, f"「{item}」が未定です。棚卸しの前に決めてください")

    def licenses(self, stage):
        """素材のライセンスの表と、外から持ってきた画像が表にあるかを調べる。"""
        path = self.root / LICENSES[0]
        rows = (self.table(LICENSES, stage) or []) if path.is_file() else []
        for row in rows:
            self.choice(path, row, "種類", LICENSE_KINDS, f"{row['素材']} の")
            self.choice(path, row, "商用利用", COMMERCIAL_USES, f"{row['素材']} の")
        listed = {row["素材"] for row in rows}
        for file in sorted(self.root.glob("lecture/*/assets/**/*")):
            made = re.match(r"F[1-9]\d*[-.]", file.name)  # 教材の図（F1-light.svg など）
            if file.suffix.lower() in IMAGES and not made and file.name not in listed:
                self.add(file, "外から持ってきた画像なら、_plan/licenses.md に出典とライセンスを書いてください")

    def requirements(self, libraries):
        """ライブラリの一覧にあるものが、版を固定して requirements.txt にあるかを調べる。"""
        path = self.root / "requirements.txt"
        if not path.is_file():
            self.add(path, "ファイルがありません。ライブラリがなくても、コメントだけのファイルを置いてください")
            return
        pinned = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            match = re.fullmatch(r"([A-Za-z0-9._-]+)(\[[^\]]*\])?==[\w.+-]+", line)
            if not match:
                self.add(path, f"「{line}」は版を == で固定してください（例：numpy==2.5.5）")
                continue
            pinned[normalize(match[1])] = line
        for row in libraries:
            name = normalize(row["ライブラリ"])
            if name in PREINSTALLED:
                continue
            if name not in pinned:
                self.add(path, f"ライブラリの一覧にある「{row['ライブラリ']}」がありません。版を固定して書いてください")

    def units(self, units, materials, concepts, chapters):
        path = self.root / UNITS[0]
        for row in units:
            self.choice(path, row, "優先度", PRIORITIES, f"{row['ID']} の")
            if chapters is not None and row["章"] not in [c["章"] for c in chapters]:
                self.add(path, f"{row['ID']} の章「{row['章']}」が、章の表にありません")

        if materials is not None:
            uses = {row["ID"]: row["扱い"] for row in materials}
            for row in units:
                items = split(row["素材"])
                self.needed[row["ID"]] = (items, [item for item in items if uses.get(item) == "必ず入れる"])
            placed = [(row["ID"], item) for row in units for item in split(row["素材"])]
            for unit, item in placed:
                if item not in uses:
                    self.add(path, f"{unit} の素材「{item}」が materials.md にありません")
                elif uses[item] == "入れない":
                    self.add(path, f"{unit} の素材「{item}」は「入れない」に決めたものです")
            for row in materials:
                if row["扱い"] == "必ず入れる" and row["ID"] not in [item for _, item in placed]:
                    self.add(path, f"必ず入れる素材「{row['ID']} {row['素材']}」が、どのユニットにもありません")

        if concepts is not None:
            known = {row["ID"]: row for row in concepts}
            place = {}  # 概念のID: 何番目のユニットで説明するか
            for number, row in enumerate(units):
                for item in split(row["概念"]):
                    if item not in known:
                        self.add(path, f"{row['ID']} の概念「{item}」が knowledge-map.md にありません")
                    elif item in place:
                        self.add(path, f"概念「{item}」が {units[place[item]]['ID']} と {row['ID']} の両方にあります")
                    else:
                        place[item] = number
            for item, row in known.items():
                if item not in place:
                    self.add(path, f"概念「{item} {row['概念']}」が、どのユニットにもありません")
                    continue
                for need in split(row["前提"]):
                    if place.get(need, -1) > place[item]:
                        self.add(path, f"{units[place[item]]['ID']} の概念「{item}」の前提「{need}」が、あとの {units[place[need]]['ID']} に出てきます")

        listed = [row["ID"] for row in units]
        for folder in folders(self.root / "lecture"):
            if folder.name not in listed:
                self.add(path, f"lecture/{folder.name} が、ユニットの表にありません")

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
        self.outline(folder, step, sections)
        self.figures(path, self.items(path, data, "figures"), sections)

        for name in self.items(path, data, "handson"):
            if not (isinstance(name, str) and HANDSON_NAME.fullmatch(name)):
                self.add(path, f"handson の「{name}」は演習のフォルダ名で書いてください（例：dig-trace）")
            elif step >= UNIT_STAGES.index("review") and not (self.root / "handson" / name).is_dir():
                self.add(path, f"handson の「{name}」が handson/ にありません")
            elif step >= UNIT_STAGES.index("review"):
                self.results(self.root / "handson" / name)
        if page.is_file():
            used = set(re.findall(r"\{\{<\s*include\s+\S*?handson/([^/\s]+)/results/", page.read_text(encoding="utf-8")))
            for name in sorted(used - {str(x) for x in data.get("handson") or []}):
                self.add(path, f"ページに結果を載せた演習「{name}」を、handson に書いてください")

    def results(self, folder):
        """演習の結果が、今の手順で動かしたものかを調べる。"""
        path, again = folder / "results/run.json", f"python _kit/tools/run_handson.py {folder.name} で動かしてください"
        if not path.is_file():
            self.add(folder, f"実行結果がありません。{again}")
        elif json.loads(path.read_text(encoding="utf-8")).get("source") != fingerprint(folder):
            self.add(folder, f"結果を保存したあとに、手順かスクリプトが変わっています。{again}")

    def outline(self, folder, step, sections):
        """構成の表に、必ず入れる素材がそろっているかと、構成の節がページにあるかを調べる。"""
        path = folder / "_notes/outline.md"
        if not path.is_file():
            if step > 0:
                self.add(path, "ファイルがありません")
            return
        rows = read_table(path.read_text(encoding="utf-8"), OUTLINE)
        if rows is None:
            self.add(path, f"表がありません。列は {'、'.join(OUTLINE)} の順にしてください")
            return
        if not rows:
            if step > 0:
                self.add(path, "節がありません")
            return  # 構成の段階で、まだ書いていない
        for number, row in enumerate(rows, 1):
            if len(row) != len(OUTLINE):
                self.add(path, f"表の{number}行目は、列の数が合いません")
                return
            for column in OUTLINE:
                if not row[column]:
                    self.add(path, f"表の{number}行目の{column}が空です。ないときは — と書いてください")
        names = [row["節"] for row in rows]
        for name in sorted({name for name in names if names.count(name) > 1}):
            self.add(path, f"節「{name}」が重複しています")

        placed = [item for row in rows for item in split(row["素材"])]
        if folder.name in self.needed:
            allowed, must = self.needed[folder.name]
            for item in dict.fromkeys(placed):
                if item not in allowed:
                    self.add(path, f"素材「{item}」は、units.md でこのユニットに割り当てられていません")
            for item in must:
                if item not in placed:
                    self.add(path, f"必ず入れる素材「{item}」が、どの節にもありません")
        for name in names:
            if sections is not None and name not in sections:
                self.add(path, f"節「{name}」が index.qmd の見出し（##）にありません")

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
        self.needed = {}  # ユニットのID: (使える素材、必ず入れる素材)
        self.plan(self.course())
        self.handson()
        for folder in folders(self.root / "lecture"):
            self.unit(folder)
        return self.problems


def normalize(name):
    """パッケージ名を比べられる形にする（大文字小文字、-、_、. を区別しない）。"""
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def read_table(text, columns):
    """見出し行が columns と同じ表を探し、行を {列: 値} の一覧にして返す。なければ None を返す。"""
    rows = None
    for line in text.splitlines():
        line = line.strip()
        cells = [cell.strip() for cell in line.strip("|").split("|")] if line.startswith("|") else None
        if rows is None:
            if cells == columns:
                rows = []
        elif cells is None:
            break
        elif not all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            rows.append(dict(zip(columns, cells)) if len(cells) == len(columns) else {columns[0]: cells[0]})
    return rows


def split(text):
    """「C1、C2」を一覧にする。「—」は、なしを表す。"""
    return [item.strip() for item in re.split(r"[、,]", text) if item.strip() not in ("", "—", "-")]


def find_loops(needs):
    """前提をたどって、輪になっているところを返す。"""
    loops, done = [], set()

    def follow(item, trail):
        if item in trail:
            loops.append(trail[trail.index(item):] + [item])
        elif item not in done:
            for need in needs.get(item, []):
                follow(need, trail + [item])
            done.add(item)

    for item in needs:
        follow(item, [])
    return loops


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

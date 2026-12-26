"""教材の _kit/ を、プラグインのキットの版に入れ替える。

ベースカラーは教材のものを残す。キットの版が前提にするひな形の設定
（_quarto.yml のページと前処理、.gitignore）を足し、ページの古い書き方
（出典の「（出典1）」）を新しい書き方に直す。D2 で描いた図や、--mode を受け取らない
図の原稿があれば、描き直しが要ることを知らせる（自動では描き直さない）。使わなくなった
コンテナの定義（.devcontainer/）は消し、CLAUDE.md に共有のスキルを足す。対象から外した
ハンズオンの設定も消す。計画の段階の名前と、資料の置き場所（整理した資料をGitに入れる）も
今の形に直す。
版が同じでも、_kit/ が手で書き換えられていれば入れ直す。Pythonの標準ライブラリだけで動く。

使い方: python3 update_kit.py [--check]（教材リポジトリのルートで実行）
--check を付けると、版の違いと、変わるところだけを示す。
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3]
KIT = PLUGIN / "kit"
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT / "tools"))
import kit_files  # noqa: E402
ROOT = Path.cwd()
LIBRARY_ROWS = "\n".join(line for line in (PLUGIN / "templates/site/CLAUDE.md").read_text(encoding="utf-8").splitlines()
                         if line.startswith("| `library/"))


def version(path):
    return path.read_text(encoding="utf-8").strip() if path.exists() else "不明"


def plugin_version():
    return json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]


def settings(apply):
    """キットが前提にする設定のうち、足りないものを返す。apply なら足す。"""
    changes = []
    quarto = ROOT / "_quarto.yml"
    text = quarto.read_text(encoding="utf-8")
    render = re.search(r"^(\s*render:\s*\[)(.*)(\])", text, re.M)
    if render and "plan.qmd" not in render[2]:
        changes.append('_quarto.yml の render に "plan.qmd"（計画の一覧）を足す')
        text = text[:render.start(2)] + render[2] + ', "plan.qmd"' + text[render.end(2):]
    elif not render:
        changes.append('_quarto.yml の render が見つかりません。"plan.qmd" を手で足してください')
    chapters = re.search(r"^(\s*- )python _kit/tools/build_chapters\.py\n", text, re.M)
    if "build_plan.py" not in text:
        if chapters:
            changes.append("_quarto.yml の pre-render に build_plan.py を足す")
            text = text[:chapters.end()] + f"{chapters[1]}python _kit/tools/build_plan.py\n" + text[chapters.end():]
        else:
            changes.append("_quarto.yml の pre-render が見つかりません。build_plan.py を手で足してください")
    if not re.search(r"^crossref:", text, re.M):
        changes.append("_quarto.yml に図の番号と説明の区切り（crossref）を足す")
        block = '# 図の番号と説明の区切り（「図 1　説明」）\ncrossref:\n  title-delim: "　"\n\n'
        anchor = re.search(r"^(# 表紙に載せる.*\n)?chapter-descriptions:", text, re.M)
        text = text[:anchor.start()] + block + text[anchor.start():] if anchor else text.rstrip("\n") + "\n\n" + block
    if "video.html" not in text:
        block = "# コマ送りの図と、動画を動かす\n{0}include-after-body: [_kit/theme/steps.html, _kit/theme/video.html]\n"
        old = re.search(r"^(\s+)(?:# コマ送りの図を動かす\n\s+)?include-after-body: _kit/theme/steps\.html\n", text, re.M)
        css = re.search(r"^(\s+)css: _kit/theme/fonts/fonts\.css\n", text, re.M)
        if old:
            changes.append("_quarto.yml に、動画を動かす部品（video.html）を足す")
            text = text[:old.start()] + old[1] + block.format(old[1]) + text[old.end():]
        elif css and not re.search(r"^\s+include-after-body:", text, re.M):
            changes.append("_quarto.yml に、コマ送りの図と動画を動かす部品（steps.html、video.html）を足す")
            text = text[:css.end()] + css[1] + block.format(css[1]) + text[css.end():]
        else:
            changes.append("_quarto.yml の format.html に、include-after-body: [_kit/theme/steps.html, _kit/theme/video.html] を手で足してください")
    if "/lecture/*/assets/*" not in text:
        resources = re.search(r'^\s+resources: \[[^\]\n]*(?=\])', text, re.M)
        if resources:
            changes.append("_quarto.yml の resources に、図と動画のフォルダを足す")
            text = text[:resources.end()] + ', "/lecture/*/assets/*"' + text[resources.end():]
        else:
            changes.append("_quarto.yml の resources に、/lecture/*/assets/* を手で足してください")
    ignore = ROOT / ".gitignore"
    ignored = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
    if "/plan.qmd" not in ignored.split():
        changes.append(".gitignore に /plan.qmd を足す")
        ignored = ignored.replace("/_kit/theme/tokens-*.scss\n", "/_kit/theme/tokens-*.scss\n/plan.qmd\n", 1)
        if "/plan.qmd" not in ignored:
            ignored += "/plan.qmd\n"
    for line, reason in (("/_kit/palette.json", "図の色の表"), ("/_export/", "共有用に書き出したもの"), ("**/_figures/*/candidates/", "図の案")):
        if line not in ignored.split():
            changes.append(f".gitignore に {line}（{reason}）を足す")
            ignored = ignored.rstrip("\n") + f"\n{line}\n"
    if "/library/raw" not in ignored.split():
        changes.append(".gitignore で除くのを /library/raw だけにする（整理した資料はGitに入れる）")
        ignored = re.sub(r"^(?:# 資料（著作物.*\n)?/library/?\n", "", ignored, flags=re.M).rstrip("\n")
        ignored += "\n\n# 渡された元の資料。プロジェクトのファイル置き場へのリンク\n/library/raw\n"
    glossary = ROOT / "glossary.qmd"
    terms = glossary.read_text(encoding="utf-8") if glossary.exists() else ""
    if terms and "term-pages.lua" not in terms:
        after = "include-after-body: _kit/theme/glossary.html\n"
        if after in terms and not re.search(r"^filters:", terms, re.M):
            changes.append("glossary.qmd に、用語が登場するページの一覧（term-pages.lua）を足す")
            terms = terms.replace(after, after + "filters: [_kit/theme/term-pages.lua]\n", 1)
        else:
            changes.append("glossary.qmd の先頭の設定に、filters: [_kit/theme/term-pages.lua] を手で足してください")
    if apply:
        if terms:
            glossary.write_text(terms, encoding="utf-8")
        quarto.write_text(text, encoding="utf-8")
        ignore.write_text(ignored, encoding="utf-8")
    return changes


def old_figures():
    """今のキットでは作り直せない図の原稿を返す。描き直しは図の修正で頼む。"""
    notes = []
    for path in sorted(ROOT.glob("lecture/*/_figures/*/*.d2")):
        notes.append(f"{path.relative_to(ROOT)} は D2 の原稿です。D2 は使えなくなったので、図の修正で描き直してください")
    for path in sorted(ROOT.glob("lecture/*/_figures/*/*.py")):
        text = path.read_text(encoding="utf-8")
        if path.stem == path.parent.name and "--mode" not in text and "from kit_scene import" not in text:  # 動画は別の約束で動く
            notes.append(f"{path.relative_to(ROOT)} は --mode と --out を受け取りません。図の修正で描き直してください")
    return notes


def sources(apply):
    """ページの「（出典1）」を [1] のリンクにし、出典の欄に行き先を付ける。直すページの一覧を返す。"""
    changed = []
    for page in sorted(ROOT.glob("lecture/*/index.qmd")):
        text = page.read_text(encoding="utf-8")
        new = re.sub(r"（出典(\d+)）", r"[[\1]](#source-\1){.cite}", text)
        part = re.search(r"^## 出典[ \t]*\n(.*?)(?=^## |\Z)", new, re.M | re.S)
        if part:
            listed = re.sub(r"^(\d+)\. (?!\[\]\{#source-)", lambda m: f"{m[1]}. []{{#source-{m[1]}}}",
                            part[1], flags=re.M)
            new = new[:part.start(1)] + listed + new[part.end(1):]
        if new != text:
            changed.append(f"{page.relative_to(ROOT)} の出典の書き方を [1] にする")
            if apply:
                page.write_text(new, encoding="utf-8")
    return changed


def leftovers(apply):
    """古い版で作った教材の、キットの外の設定を直す。変えるものを返す。"""
    changes = []
    container = ROOT / ".devcontainer"
    if container.exists():
        changes.append(".devcontainer/（使わなくなったコンテナの定義）を消す")
        if apply:
            shutil.rmtree(container)
    guide = ROOT / "CLAUDE.md"
    text = guide.read_text(encoding="utf-8") if guide.exists() else ""
    row = "| キットを更新する | `courseware:change` |\n"
    if row in text and "courseware:publish" not in text:
        changes.append("CLAUDE.md の表に、共有のスキル（courseware:publish）を足す")
        if apply:
            new = row + "| ページを画面で見る、人に共有する（「共有して」） | `courseware:publish` |\n"
            guide.write_text(text.replace(row, new, 1), encoding="utf-8")
    text = guide.read_text(encoding="utf-8") if guide.exists() else ""
    new = re.sub(r"^\| `library/sources/` \|.*Gitに入れない \|$", lambda _: LIBRARY_ROWS, text, flags=re.M)
    if new != text:
        changes.append("CLAUDE.md の、資料の置き場所の説明を直す")
        if apply:
            guide.write_text(new, encoding="utf-8")
    course = ROOT / "_plan/course.yml"
    text = course.read_text(encoding="utf-8") if course.exists() else ""
    new = re.sub(r"^stage:[ \t]*(?:materials|knowledge-map|units|libraries)\b", "stage: plan", text, flags=re.M)
    new = new.replace("ingest → materials → knowledge-map → units → libraries → done", "ingest → plan → done")
    if new != text:
        changes.append("_plan/course.yml の段階の名前を直す（棚卸しからライブラリの整理までを、plan の1つにする）")
        if apply:
            course.write_text(new, encoding="utf-8")
    if (ROOT / "library").is_symlink():
        changes.append("library/ のリンクを外す。prepare.py を実行すると、library/raw だけをつなぐ")
        if apply:
            (ROOT / "library").unlink()
    requirements = ROOT / "requirements.txt"
    if not requirements.exists():
        changes.append("requirements.txt（図のスクリプトで使うライブラリの一覧）を作る")
        if apply:
            shutil.copy(PLUGIN / "templates/site/requirements.txt", requirements)
    return changes


def handson(apply):
    """対象から外したハンズオンの設定を消す。変えるものを返す。演習の中身は消さない。"""
    changes, edits = [], {}
    for path in sorted(ROOT.glob("lecture/*/_unit.yml")):
        text = path.read_text(encoding="utf-8")
        new = re.sub(r"^(?:# このページで使う演習.*\n)?handson:[ \t]*\[\][ \t]*(?:#.*)?\n?", "", text, flags=re.M)
        new = new.replace("figures → handson → review", "figures → review")
        new = re.sub(r"^stage:[ \t]*handson\b", "stage: review", new, flags=re.M)
        name = path.relative_to(ROOT)
        if new != text:
            changes.append(f"{name} から、ハンズオンの項目を消す")
            edits[path] = new
        if re.search(r"^handson:", new, re.M):
            changes.append(f"{name} の handson に演習が書かれています。ハンズオンは使えなくなったので、項目を手で消してください")
    for name, old, new in (("CLAUDE.md", "| `handson/` | ハンズオン。ページにはしない |\n", ""),
                           ("_quarto.yml", "ページにするもの。handson/ はページにしない。", "ページにするもの。")):
        path = ROOT / name
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        if old in text:
            changes.append(f"{name} から、ハンズオンの説明を消す")
            edits[path] = text.replace(old, new)
    if (ROOT / "handson").exists():
        changes.append("handson/ は使わなくなりましたが、中身は残します。要らなければ手で消してください")
    if apply:
        for path, text in edits.items():
            path.write_text(text, encoding="utf-8")
    return changes


def replace_kit():
    tokens = ROOT / "_kit/tokens.json"
    color = json.loads(tokens.read_text(encoding="utf-8"))["baseColor"]
    work = ROOT / "_kit.new"
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(KIT, work, ignore=shutil.ignore_patterns("__pycache__", "tokens-*.scss", "palette.json"))
    new_tokens = work / "tokens.json"
    current = json.loads(new_tokens.read_text(encoding="utf-8"))["baseColor"]
    text = new_tokens.read_text(encoding="utf-8")
    new_tokens.write_text(text.replace(f'"baseColor": "{current}"', f'"baseColor": "{color}"', 1), encoding="utf-8")
    (work / "VERSION").write_text(plugin_version() + "\n", encoding="utf-8")
    kit_files.write(work)
    shutil.rmtree(ROOT / "_kit")
    work.rename(ROOT / "_kit")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not (ROOT / "_kit/tokens.json").exists() or not (ROOT / "_quarto.yml").exists():
        sys.exit("教材リポジトリのルートで実行してください")
    old, new = version(ROOT / "_kit/VERSION"), plugin_version()
    print(f"キットの版: 教材 {old}、プラグイン {new}")
    broken = kit_files.changed(ROOT / "_kit")
    if broken:
        print("手で書き換えられたファイル（入れ直すと、書き換えは消えます）:\n" + "".join(f"- _kit/{name}: {how}\n" for name, how in broken), end="")
    if old == new and not broken:
        print("キットは最新です")
        return
    changes = settings(apply=not args.check) + sources(apply=not args.check) + leftovers(apply=not args.check)
    changes += handson(apply=not args.check)
    notes = old_figures()
    if args.check:
        print("入れ替えると変わるところ:\n- _kit/ をプラグインのキットにする（ベースカラーは残す）")
        print("".join(f"- {c}\n" for c in changes), end="")
        print("".join(f"描き直しが要る図: {n}\n" for n in notes), end="")
        return
    replace_kit()
    print(f"キットを {new} に入れ替えました")
    print("".join(f"- {c}\n" for c in changes), end="")
    print("".join(f"描き直しが要る図: {n}\n" for n in notes), end="")


if __name__ == "__main__":
    main()

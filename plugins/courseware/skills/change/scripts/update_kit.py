"""教材の _kit/ を、プラグインのキットの版に入れ替える。

ベースカラーは教材のものを残す。キットの版が前提にするひな形の設定
（_quarto.yml のページと前処理、.gitignore）を足し、ページの古い書き方
（出典の「（出典1）」）を新しい書き方に直す。D2 で描いた図や、--mode を受け取らない
図の原稿があれば、描き直しが要ることを知らせる（自動では描き直さない）。コンテナの定義（Dockerfile と、
requirements.txt を入れる postCreateCommand）もプラグインのひな形に合わせる。
Pythonの標準ライブラリだけで動く。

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
ROOT = Path.cwd()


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
    ignore = ROOT / ".gitignore"
    ignored = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
    if "/plan.qmd" not in ignored.split():
        changes.append(".gitignore に /plan.qmd を足す")
        ignored = ignored.replace("/_kit/theme/tokens-*.scss\n", "/_kit/theme/tokens-*.scss\n/plan.qmd\n", 1)
        if "/plan.qmd" not in ignored:
            ignored += "/plan.qmd\n"
    for line, reason in (("/_kit/palette.json", "図の色の表"), ("**/_figures/*/candidates/", "図の案")):
        if line not in ignored.split():
            changes.append(f".gitignore に {line}（{reason}）を足す")
            ignored = ignored.rstrip("\n") + f"\n{line}\n"
    if apply:
        quarto.write_text(text, encoding="utf-8")
        ignore.write_text(ignored, encoding="utf-8")
    return changes


def old_figures():
    """今のキットでは作り直せない図の原稿を返す。描き直しは図の修正で頼む。"""
    notes = []
    for path in sorted(ROOT.glob("lecture/*/_figures/*/*.d2")):
        notes.append(f"{path.relative_to(ROOT)} は D2 の原稿です。D2 は使えなくなったので、図の修正で描き直してください")
    for path in sorted(ROOT.glob("lecture/*/_figures/*/*.py")):
        if path.stem == path.parent.name and "--mode" not in path.read_text(encoding="utf-8"):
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


def container(apply):
    """コンテナの定義をひな形に合わせる。変えるものを返す。"""
    changes = []
    templates = PLUGIN / "templates"
    dockerfile = ROOT / ".devcontainer/Dockerfile"
    new = (templates / "devcontainer/Dockerfile").read_text(encoding="utf-8")
    if dockerfile.exists() and dockerfile.read_text(encoding="utf-8") != new:
        changes.append(".devcontainer/Dockerfile をプラグインのひな形にする（コンテナの作り直しが要る）")
        if apply:
            dockerfile.write_text(new, encoding="utf-8")
    config = ROOT / ".devcontainer/devcontainer.json"
    text = config.read_text(encoding="utf-8") if config.exists() else ""
    install = " && pip install --user --no-cache-dir -r requirements.txt"
    command = re.search(r'("postCreateCommand":\s*")([^"]*)(")', text)
    if command and "requirements.txt" not in command[2]:
        changes.append(".devcontainer/devcontainer.json の postCreateCommand で requirements.txt を入れる")
        if apply:
            config.write_text(text[:command.end(2)] + install + text[command.end(2):], encoding="utf-8")
    elif not command and config.exists():
        changes.append("postCreateCommand が見つかりません。pip install -r requirements.txt を手で足してください")
    requirements = ROOT / "requirements.txt"
    if not requirements.exists():
        changes.append("requirements.txt（図のスクリプトで使うライブラリの一覧）を作る")
        if apply:
            shutil.copy(templates / "site/requirements.txt", requirements)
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
    if old == new:
        print("キットは最新です")
        return
    changes = settings(apply=not args.check) + sources(apply=not args.check) + container(apply=not args.check)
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
    if any(".devcontainer" in c for c in changes):
        print("コンテナの定義が変わりました。コミットしたあと、Dev Containers: Rebuild Container を実行してください")


if __name__ == "__main__":
    main()

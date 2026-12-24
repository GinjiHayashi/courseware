"""教材のリポジトリを作る。ひな形とキットをコピーし、値を書き込んで、最初のコミットまで行う。

途中で失敗したときは、何も残さずに止まる。Pythonの標準ライブラリだけで動く。

使い方: python3 init_course.py --name course-network-basics --title ネットワーク基礎 --color "#0047ab" [--parent 置き場所] [--check]
--check を付けると、作れるかどうかだけを確かめる。
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3]
KIT = PLUGIN / "kit"
TEMPLATES = PLUGIN / "templates"
NAME = re.compile(r"course-[a-z0-9]+(-[a-z0-9]+){0,2}")
TITLE = "教材名"  # ひな形に書いてある仮の名前


def git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True)


def check(name, title, color, parent):
    """作れない理由の一覧を返す。"""
    problems = []
    if not NAME.fullmatch(name):
        problems.append("リポジトリ名は course- のあとに英語で1〜3語、小文字の英数字とハイフンで付けてください（例：course-network-basics）")
    if not title.strip() or not title.isprintable():
        problems.append("教材名を1行で書いてください")
    options = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))["baseColorOptions"]
    if color not in options:
        problems.append(f"ベースカラーは次から選んでください：{'、'.join(options)}")
    if not parent.is_dir():
        problems.append(f"置き場所のフォルダがありません：{parent}")
    elif (parent / name).exists():
        problems.append(f"同じ名前のフォルダがあります：{parent / name}")
    if not shutil.which("git"):
        problems.append("Git がありません。入れてからやり直してください")
    elif parent.is_dir():
        if git(parent, "rev-parse", "--is-inside-work-tree").returncode == 0:
            problems.append(f"別のGitリポジトリの中には作れません。外のフォルダで始めてください：{parent}")
        for key in ("user.name", "user.email"):
            if not git(parent, "config", key).stdout.strip():
                problems.append(f"Git の {key} が未設定です。git config --global {key} で設定してください")
    return problems


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError(f"ひな形の {path.name} に「{old}」が1つだけあるはずです")
    path.write_text(text.replace(old, new), encoding="utf-8")


def build(root, title, color):
    shutil.copytree(TEMPLATES / "site", root, dirs_exist_ok=True)
    shutil.copytree(TEMPLATES / "devcontainer", root / ".devcontainer")
    shutil.copytree(KIT, root / "_kit", ignore=shutil.ignore_patterns("__pycache__", "tokens-*.scss", "palette.json"))
    # 資料の置き場所。library/ は Git に入れないので、手元にだけできる
    for folder in ("library/raw", "library/sources"):
        (root / folder).mkdir(parents=True)

    quoted = json.dumps(title, ensure_ascii=False)  # 記号があっても、YAMLとJSONのどちらでも読める形
    replace(root / "_quarto.yml", f'title: "{TITLE}"', f"title: {quoted}")
    replace(root / "index.qmd", f'title: "{TITLE}"', f"title: {quoted}")
    replace(root / "_plan/course.yml", f"title: {TITLE}", f"title: {quoted}")
    replace(root / ".devcontainer/devcontainer.json", '"name": "教材の制作環境"', f'"name": {quoted}')

    tokens = root / "_kit/tokens.json"
    current = json.loads(tokens.read_text(encoding="utf-8"))["baseColor"]
    replace(tokens, f'"baseColor": "{current}"', f'"baseColor": "{color}"')
    version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    (root / "_kit/VERSION").write_text(version + "\n", encoding="utf-8")


def commit(root):
    for args in (["init", "-b", "main"], ["add", "-A"], ["commit", "-m", "plan: 教材を初期化する"]):
        result = git(root, *args)
        if result.returncode:
            raise RuntimeError(f"git {args[0]} に失敗しました\n{result.stderr or result.stdout}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--color", required=True)
    parser.add_argument("--parent", type=Path, default=Path.cwd())
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    parent, title, color = args.parent.resolve(), args.title.strip(), args.color.lower()

    if problems := check(args.name, title, color, parent):
        sys.exit("教材を作れません\n" + "\n".join(f"- {p}" for p in problems))
    target = parent / args.name
    if args.check:
        print(f"作れます: {target}")
        return

    # 別の名前で作り、できあがってから正しい名前にする
    work = Path(tempfile.mkdtemp(prefix=f".{args.name}-", dir=parent))
    try:
        work.chmod(0o755)
        build(work, title, color)
        commit(work)
        work.rename(target)
    except (OSError, RuntimeError, shutil.Error) as error:
        sys.exit(f"教材を作れませんでした。途中のファイルは消しました\n{error}")
    finally:
        if work.exists():
            shutil.rmtree(work)
    print(f"作成しました: {target}")


if __name__ == "__main__":
    main()

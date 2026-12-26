"""空のリポジトリに教材を作る。ひな形とキットをコピーし、値を書き込んで、main への最初のコミットまで行う。

GitHubへは送らない。途中で失敗したときは、何も残さずに止まる。Pythonの標準ライブラリだけで動く。

使い方: python3 init_course.py --title ネットワーク基礎 --color "#0047ab" [--reader 読者] [--goal 目的] [--scope 範囲] [--prior 前提知識]
        [--repo リポジトリ] [--check]
--check を付けると、作れるかどうかだけを確かめる。
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3]
KIT = PLUGIN / "kit"
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT / "tools"))
import kit_files  # noqa: E402
TEMPLATES = PLUGIN / "templates"
TITLE = "教材名"  # ひな形に書いてある仮の名前
BRIEF = {"reader": "読者", "goal": "目的", "scope": "扱う範囲", "prior": "前提とする知識"}


def git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True)


def check(repo, title, color, brief):
    """作れない理由の一覧を返す。"""
    problems = []
    if not title.strip() or not title.isprintable():
        problems.append("教材名を1行で書いてください")
    for name, text in brief.items():
        if not text or not text.isprintable() or "|" in text:
            problems.append(f"{name}は、| を使わずに1行で書いてください")
    options = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))["baseColorOptions"]
    if color not in options:
        problems.append(f"ベースカラーは次から選んでください：{'、'.join(options)}")
    if not shutil.which("git"):
        return problems + ["Git がありません。入れてからやり直してください"]
    if not (repo / ".git").exists():
        return problems + [f"Gitリポジトリのルートではありません：{repo}"]
    if git(repo, "rev-parse", "--verify", "-q", "HEAD").returncode == 0 or [p.name for p in repo.iterdir()] != [".git"]:
        problems.append(f"空のリポジトリにだけ作れます。中身があります：{repo}")
    elif git(repo, "remote", "get-url", "origin").returncode == 0:
        heads = git(repo, "ls-remote", "--heads", "origin")
        if heads.returncode:
            problems.append(f"GitHubのリポジトリを確かめられません：{heads.stderr.strip()}")
        elif heads.stdout.strip():
            problems.append("GitHubのリポジトリに、すでにブランチがあります。空のリポジトリを使ってください")
    for key in ("user.name", "user.email"):
        if not git(repo, "config", key).stdout.strip():
            problems.append(f"Git の {key} が未設定です。git config --global {key} で設定してください")
    return problems


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError(f"ひな形の {path.name} に「{old}」が1つだけあるはずです")
    path.write_text(text.replace(old, new), encoding="utf-8")


def build(root, title, color, brief):
    shutil.copytree(TEMPLATES / "site", root, dirs_exist_ok=True)
    shutil.copytree(KIT, root / "_kit", ignore=shutil.ignore_patterns("__pycache__", "tokens-*.scss", "palette.json"))

    quoted = json.dumps(title, ensure_ascii=False)  # 記号があっても、YAMLとJSONのどちらでも読める形
    replace(root / "_quarto.yml", f'title: "{TITLE}"', f"title: {quoted}")
    replace(root / "index.qmd", f'title: "{TITLE}"', f"title: {quoted}")
    replace(root / "_plan/course.yml", f"title: {TITLE}", f"title: {quoted}")

    for name, text in brief.items():
        replace(root / "_plan/brief.md", f"| {name} | 未定 |", f"| {name} | {text} |")

    tokens = root / "_kit/tokens.json"
    current = json.loads(tokens.read_text(encoding="utf-8"))["baseColor"]
    replace(tokens, f'"baseColor": "{current}"', f'"baseColor": "{color}"')
    version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    (root / "_kit/VERSION").write_text(version + "\n", encoding="utf-8")
    kit_files.write(root / "_kit")


def commit(repo):
    for args in (["symbolic-ref", "HEAD", "refs/heads/main"], ["add", "-A"], ["commit", "-m", "plan: 教材を初期化する"]):
        result = git(repo, *args)
        if result.returncode:
            raise RuntimeError(f"git {args[0]} に失敗しました\n{result.stderr or result.stdout}")


def undo(repo, branch):
    """始める前の、空のリポジトリに戻す。check で空と確かめたあとにだけ呼ぶ。"""
    for path in repo.iterdir():
        if path.name != ".git":
            shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
    git(repo, "read-tree", "--empty")
    git(repo, "symbolic-ref", "HEAD", branch)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--title", required=True)
    parser.add_argument("--color", required=True)
    for option, name in BRIEF.items():
        parser.add_argument(f"--{option}", default="未定", help=name)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    repo, title, color = args.repo.resolve(), args.title.strip(), args.color.lower()
    brief = {name: getattr(args, option).strip() for option, name in BRIEF.items()}

    if problems := check(repo, title, color, brief):
        sys.exit("教材を作れません\n" + "\n".join(f"- {p}" for p in problems))
    if args.check:
        print(f"作れます: {repo}")
        return

    branch = git(repo, "symbolic-ref", "HEAD").stdout.strip()
    try:
        build(repo, title, color, brief)
        commit(repo)
    except (OSError, RuntimeError, shutil.Error) as error:
        undo(repo, branch)
        sys.exit(f"教材を作れませんでした。途中のファイルは消しました\n{error}")
    print(f"作成しました: {repo}（main に最初のコミット）")
    if branch != "refs/heads/main":
        print(f"もとのブランチ: {branch.removeprefix('refs/heads/')}")


if __name__ == "__main__":
    main()

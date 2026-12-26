"""init_course.py で教材を作り、値、Git、ビルド、失敗したときの動きを確かめる。

使い方: python tests/init/check.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
SCRIPT = PLUGIN / "skills/new/scripts/init_course.py"
GOOD = {"title": "ネットワーク基礎", "reader": "新人の開発者", "color": "#0047ab"}
failures = []


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}  {detail}".rstrip())
    if not ok:
        failures.append(label)


def run(command, cwd, **env):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, env={**os.environ, **env})
    return result.returncode, result.stdout + result.stderr


def init(cwd, *flags, env=None, **values):
    options = [x for key, value in {**GOOD, **values}.items() for x in (f"--{key}", value)]
    return run([sys.executable, str(SCRIPT), *options, *flags], cwd, **(env or {}))


def empty(work, branch="claude/some-thread"):
    """スレッドに用意されるのと同じ、指定のブランチにいる空のリポジトリ。"""
    work.mkdir(parents=True)
    run(["git", "init", "-q", "-b", branch], work)
    return work


def names(folder):
    return sorted(p.name for p in folder.iterdir())


def check_course(parent, title, color):
    print(f"\n作る（{title}、{color}）")
    work = empty(parent)
    code, log = init(work, title=title, color=color)
    report(code == 0 and "もとのブランチ: claude/some-thread" in log, "作成し、もとのブランチを示す", log)

    version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    quarto = yaml.safe_load((work / "_quarto.yml").read_text(encoding="utf-8"))
    course = yaml.safe_load((work / "_plan/course.yml").read_text(encoding="utf-8"))
    cover = yaml.safe_load((work / "index.qmd").read_text(encoding="utf-8").split("---")[1])
    names = [quarto["website"]["title"], course["title"], cover["title"]]
    report(names == [title] * 3, "教材名が3か所に入る")
    brief = (work / "_plan/brief.md").read_text(encoding="utf-8")
    report("| 読者 | 新人の開発者 |" in brief and brief.count("| 未定 |") == 3, "方針が入り、尋ねていない項目は未定になる")
    report(course["stage"] == "initialized", "状態が initialized")
    report(json.loads((work / "_kit/tokens.json").read_text(encoding="utf-8"))["baseColor"] == color, "ベースカラー")
    report((work / "_kit/VERSION").read_text().strip() == version, "キットの版", version)
    report((work / "_kit/CHECKSUMS").is_file(), "キットのチェックサムを書く")
    report(not any((work / f).exists() for f in (".devcontainer", ".claude")), "使わない設定を入れない")

    log = run(["git", "log", "--format=%s", "--all"], work)[1].strip()
    branch = run(["git", "branch", "--show-current"], work)[1].strip()
    report(log == "plan: 教材を初期化する" and branch == "main", "main に最初のコミットが1つ")

    code, log = run([sys.executable, "_kit/tools/check_contract.py"], work)
    report(code == 0, "contract の検査", "" if code == 0 else log)
    code, log = run(["quarto", "render"], work)
    report(code == 0 and "WARN" not in log, "警告のないビルド", "" if code == 0 and "WARN" not in log else log)
    status = run(["git", "status", "--porcelain"], work)[1].strip()
    report(not status, "ビルドしてもGitの差分が出ない", status)
    return work


def check_rejects(tmp):
    print("\n作らずに止まる")
    cases = [
        ("空の教材名", {"title": " "}, "教材名を"),
        ("改行のある教材名", {"title": "a\nb"}, "教材名を"),
        ("決まりにない色", {"color": "#ff0000"}, "ベースカラーは"),
        ("区切りの記号がある方針", {"goal": "a|b"}, "目的は、| を使わずに"),
        ("ないフォルダ", {"repo": str(tmp / "none")}, "Gitリポジトリのルートではありません"),
    ]
    for i, (label, values, message) in enumerate(cases):
        work = empty(tmp / f"bad{i}")
        code, log = init(work, **values)
        report(code == 1 and message in log and names(work) == [".git"], label, "" if message in log else log)

    work = empty(tmp / "used")
    (work / "memo.txt").write_text("x")
    code, log = init(work)
    report(code == 1 and "中身があります" in log and names(work) == [".git", "memo.txt"], "ファイルがあるリポジトリ")

    remote = empty(tmp / "remote", "main")
    run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x"], remote)
    work = empty(tmp / "behind")
    run(["git", "remote", "add", "origin", str(remote)], work)
    code, log = init(work)
    report(code == 1 and "すでにブランチがあります" in log and names(work) == [".git"], "GitHubの側に中身がある")

    work = empty(tmp / "nouser")
    code, log = init(work, env={"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"})
    report(code == 1 and "user.name が未設定" in log and names(work) == [".git"], "Gitの名前が未設定")

    # コミットを必ず失敗させて、空のリポジトリに戻ることを見る
    work = empty(tmp / "fail")
    hooks = tmp / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text("#!/bin/sh\nexit 1\n")
    (hooks / "pre-commit").chmod(0o755)
    env = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": str(hooks)}
    code, log = init(work, env=env)
    status = run(["git", "status", "--short", "--branch"], work)[1].strip()
    report(code == 1 and "git commit に失敗" in log and names(work) == [".git"], "途中で失敗したら消す")
    report(status == "## No commits yet on claude/some-thread", "失敗したら、もとのブランチに戻る", status)

    work = empty(tmp / "dry")
    code, log = init(work, "--check")
    report(code == 0 and names(work) == [".git"], "--check では何も作らない")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        check_course(tmp / "blue", GOOD["title"], "#0047ab")
        check_course(tmp / "teal", 'C++の"型"と\\記号: #1', "#1f7a8c")
        check_rejects(tmp)
    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

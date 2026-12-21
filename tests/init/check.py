"""init_course.py で教材を作り、値、Git、ビルド、失敗したときの動きを確かめる。

使い方: python tests/init/check.py [--plugin]
--plugin を付けると、コンテナを作るときのプラグインの導入も、仮の設定フォルダで確かめる（通信する）。
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
SCRIPT = PLUGIN / "skills/new/scripts/init_course.py"
GOOD = {"name": "course-sandbox", "title": "ネットワーク基礎", "color": "#0047ab"}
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


def read_jsonc(path):
    text = re.sub(r"^\s*//.*$", "", path.read_text(encoding="utf-8"), flags=re.M)
    return json.loads(text)


def check_course(parent, title, color):
    print(f"\n作る（{title}、{color}）")
    parent.mkdir()
    code, log = init(parent, title=title, color=color)
    work = parent / "course-sandbox"
    report(code == 0 and work.is_dir(), "作成", "" if code == 0 else log)
    report([p.name for p in parent.iterdir()] == ["course-sandbox"], "余分なファイルが残らない")

    version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    quarto = yaml.safe_load((work / "_quarto.yml").read_text(encoding="utf-8"))
    course = yaml.safe_load((work / "_plan/course.yml").read_text(encoding="utf-8"))
    cover = yaml.safe_load((work / "index.qmd").read_text(encoding="utf-8").split("---")[1])
    container = read_jsonc(work / ".devcontainer/devcontainer.json")
    names = [quarto["website"]["title"], course["title"], cover["title"], container["name"]]
    report(names == [title] * 4, "教材名が4か所に入る")
    report(course["stage"] == "initialized", "状態が initialized")
    report(json.loads((work / "_kit/tokens.json").read_text(encoding="utf-8"))["baseColor"] == color, "ベースカラー")
    report((work / "_kit/VERSION").read_text().strip() == version, "キットの版", version)
    report(all((work / f).is_dir() for f in ("library/raw", "library/sources")), "資料の置き場所ができる")

    lock = json.loads((work / ".devcontainer/devcontainer-lock.json").read_text(encoding="utf-8"))
    report(set(lock["features"]) == set(container["features"]), "コンテナの部品の指定と、版の記録が一致する")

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
        ("course- で始まらない名前", {"name": "sandbox"}, "リポジトリ名は"),
        ("大文字の名前", {"name": "course-Sandbox"}, "リポジトリ名は"),
        ("4語の名前", {"name": "course-a-b-c-d"}, "リポジトリ名は"),
        ("パスを含む名前", {"name": "course-a/../b"}, "リポジトリ名は"),
        ("空の教材名", {"title": " "}, "教材名を"),
        ("改行のある教材名", {"title": "a\nb"}, "教材名を"),
        ("決まりにない色", {"color": "#ff0000"}, "ベースカラーは"),
        ("ない置き場所", {"parent": str(tmp / "none")}, "置き場所のフォルダがありません"),
    ]
    for i, (label, values, message) in enumerate(cases):
        parent = tmp / f"bad{i}"
        parent.mkdir()
        code, log = init(parent, **values)
        report(code == 1 and message in log and not list(parent.iterdir()), label, "" if message in log else log)

    parent = tmp / "exists"
    (parent / "course-sandbox").mkdir(parents=True)
    (parent / "course-sandbox/memo.txt").write_text("x")
    code, log = init(parent)
    kept = [p.name for p in (parent / "course-sandbox").iterdir()] == ["memo.txt"]
    report(code == 1 and "同じ名前のフォルダ" in log and kept, "同じ名前のフォルダがある")

    parent = tmp / "repo"
    parent.mkdir()
    run(["git", "init"], parent)
    code, log = init(parent)
    report(code == 1 and "別のGitリポジトリの中" in log and not (parent / "course-sandbox").exists(), "別のリポジトリの中")

    parent = tmp / "nouser"
    parent.mkdir()
    code, log = init(parent, env={"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"})
    report(code == 1 and "user.name が未設定" in log and not list(parent.iterdir()), "Gitの名前が未設定")

    # コミットを必ず失敗させて、途中のファイルが残らないことを見る
    parent = tmp / "fail"
    parent.mkdir()
    hooks = tmp / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text("#!/bin/sh\nexit 1\n")
    (hooks / "pre-commit").chmod(0o755)
    env = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": str(hooks)}
    code, log = init(parent, env=env)
    report(code == 1 and "git commit に失敗" in log and not list(parent.iterdir()), "途中で失敗したら消す")

    parent = tmp / "dry"
    parent.mkdir()
    code, log = init(parent, "--check")
    report(code == 0 and not list(parent.iterdir()), "--check では何も作らない")


def check_plugin(work, tmp):
    print("\nコンテナを作るときのプラグインの導入")
    command = read_jsonc(work / ".devcontainer/devcontainer.json")["postCreateCommand"]
    env = {"CLAUDE_CONFIG_DIR": str(tmp / "claude"), "CLAUDE_CODE_PLUGIN_DIRS": ""}
    for label in ("初回", "作り直したとき（設定が残っている）"):
        code, log = run(["/bin/sh", "-c", command], work, **env)
        report(code == 0, label, "" if code == 0 else log)
    code, log = run(["claude", "plugin", "list"], work, **env)
    report("courseware@ghayashi-plugins" in log, "導入済みの一覧に出る", " ".join(log.split()))
    status = run(["git", "status", "--porcelain"], work)[1].strip()
    report(not status, "導入してもGitの差分が出ない", run(["git", "diff"], work)[1] if status else "")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        check_course(tmp / "blue", GOOD["title"], "#0047ab")
        work = check_course(tmp / "teal", 'C++の"型"と\\記号: #1', "#1f7a8c")
        check_rejects(tmp)
        if "--plugin" in sys.argv:
            check_plugin(work, tmp)
    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

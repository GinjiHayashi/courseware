"""prepare.py が、教材を探し、資料の置き場所をつなぎ、続きの場所を示すかを確かめる。道具がそろった環境で実行する。

使い方: python tests/prepare/check.py
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugins/courseware"
SCRIPTS = PLUGIN / "skills/new/scripts"
failures = []


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail).replace("\n", "\n      ")[:2000])
        failures.append(label)


def run(cwd, *args, files=None):
    env = {**os.environ, **({"COURSEWARE_FILES": str(files)} if files else {})}
    result = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, env=env)
    return result.returncode, result.stdout + result.stderr


def prepare(cwd, files, *args):
    return run(cwd, sys.executable, "-B", SCRIPTS / "prepare.py", *args, files=files)


def unit(root, stage):
    folder = root / "lecture/01-image"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "_unit.yml").write_text(f"id: 01-image\ntitle: イメージ\nstage: {stage}\nfigures: []\n", encoding="utf-8")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        files, home, remote = tmp / "files", tmp / "home", tmp / "docker-basics.git"
        files.mkdir()
        home.mkdir()
        run(tmp, "git", "init", "-q", "--bare", "-b", "main", remote)

        print("\n教材がないとき")
        work = home / "one"
        run(home, "git", "clone", "-q", remote, work)
        run(work, "git", "symbolic-ref", "HEAD", "refs/heads/claude/one")
        code, log = prepare(home, files)
        report(code == 0 and "教材: なし" in log and f"空のリポジトリ: {work}" in log, "空のリポジトリを示す", log)

        print("\n初期化したあと")
        code, log = run(work, sys.executable, "-B", SCRIPTS / "init_course.py", "--title", "Docker", "--color", "#0047ab")
        report(code == 0, "初期化", log)
        run(work, "git", "push", "-q", "-u", "origin", "main")
        run(work, "git", "switch", "-q", "-c", "claude/one")
        code, log = prepare(home, files)
        report(code == 0 and f"場所: {work}" in log and "道具はそろっています" in log, "親のフォルダからでも見つける", log)
        report((work / "library/raw").resolve() == files / "docker-basics/library/raw" and not (work / "library").is_symlink(), "元の資料だけをファイル置き場につなぐ")
        report((work / "library/sources").is_dir() and not run(work, "git", "status", "--short")[1], "つないでもGitの差分が出ない",
               run(work, "git", "status", "--short")[1])
        (work / "library/sources/image").mkdir()
        (work / "library/sources/image/index.md").write_text("# イメージ\n", encoding="utf-8")
        status = run(work, "git", "status", "--short", "-uall")[1]
        report("library/sources/image/index.md" in status and "raw" not in status, "整理した資料はGitに入り、元の資料は入らない", status)
        code, log = prepare(work, files)
        report("Markdown 1件" in log and "取り込んでいないコミット 0、マージ前のコミット 0" in log, "2回目も同じ結果になる", log)

        (work / "library/raw/guide.pdf").write_bytes(b"%PDF")
        (work / "library/raw/_text").mkdir()
        code, log = prepare(work, files)
        report("整理していない資料: guide.pdf（" in log, "整理していない資料を知らせる", log)
        (work / "library/sources/guide").mkdir()
        (work / "library/sources/guide/index.md").write_text("| 元のファイル | guide.pdf |\n", encoding="utf-8")
        report("整理していない資料" not in prepare(work, files)[1], "整理したあとは知らせない")
        old = files / "docker-basics/library/sources"
        old.mkdir()
        (old / "ports.md").write_text("# ポート\n", encoding="utf-8")
        (old / "guide").mkdir()
        code, log = prepare(work, files)
        report(f"前の版の形の資料: ports.md（{old}）" in log, "前の版の形の資料を知らせる", log)

        inbox = files / "docker-basics-raw"
        report(f"資料を入れるフォルダ: {inbox}/" in log and [p.name for p in inbox.iterdir()] == ["ここに資料を入れる.md"]
               and "届いた資料" not in log, "資料を入れるフォルダを作り、案内は資料に数えない", log)
        (inbox / "講義").mkdir(parents=True)
        (inbox / "手引き.pdf").write_bytes(b"%PDF")
        (inbox / "講義/メモ.txt").write_text("あ", encoding="utf-8")
        (inbox / ".DS_Store").write_text("x", encoding="utf-8")
        code, log = prepare(work, files)
        report(f"届いた資料: 講義/メモ.txt（{inbox}/）" in log and "手引き" not in log and "DS_Store" not in log,
               "入れるフォルダの、まだ写していない資料だけを知らせる", log)
        (work / "library/raw/memo.txt").write_text("あ", encoding="utf-8")
        (work / "library/sources/guide/index.md").write_text("| 元のファイル | guide.pdf、memo.txt（渡されたときの名前：メモ.txt） |\n", encoding="utf-8")
        report("届いた資料" not in prepare(work, files)[1], "名前を変えて写したあとは知らせない")
        (inbox / "講義/メモ.txt").write_text("い", encoding="utf-8")
        code, log = prepare(work, files)
        report("差し替えられた資料: 講義/メモ.txt" in log and "届いた資料" not in log, "同じ大きさでも、中身が変わった資料を知らせる", log)

        run(home, "git", "init", "-q", "blank")
        code, log = prepare(home, files)
        report(f"場所: {work}" in log and f"空のリポジトリ: {home / 'blank'}" in log, "教材があっても、空のリポジトリを示す", log)
        shutil.rmtree(home / "blank")

        print("\n別のスレッドで続けるとき")
        unit(work, "draft")
        code, log = prepare(work, files)
        report("作りかけ 01-image（draft）" in log.split("未コミット")[0], "コミットしていない段階も示す", log)
        run(work, "git", "add", "lecture", "library/sources")
        run(work, "git", "commit", "-qm", "content: 途中")
        run(work, "git", "push", "-q", "-u", "origin", "claude/one")
        other = tmp / "home2/two"
        other.parent.mkdir()
        run(tmp, "git", "clone", "-q", "--depth", "1", "--branch", "main", f"file://{remote}", other)
        run(other, "git", "switch", "-q", "-c", "claude/two")
        code, log = prepare(other, files)
        report("ほかのブランチの続き: origin/claude/one" in log and "作りかけ 01-image（draft）" in log, "続きのブランチを示す", log)
        report((other / "library/raw/guide.pdf").is_file(), "前のスレッドの元の資料を読める")
        code, log = run(other, "git", "merge", "--ff-only", "origin/claude/one")
        report(code == 0 and (other / "library/sources/image/index.md").is_file(), "続きと、整理した資料を取り込める", log)
        code, log = prepare(other, files)
        report("ほかのブランチの続き" not in log and "マージ前のコミット 1" in log, "取り込んだら、続きとして示さない", log)

        print("\n資料の置き場所")
        (other / "library/raw").unlink()
        (other / "library/raw").mkdir()
        (other / "library/raw/own.md").write_text("x", encoding="utf-8")
        code, log = prepare(other, files)
        report("そのまま使う" in log and (other / "library/raw/own.md").is_file(), "中身のある library/raw は消さない", log)
        shutil.rmtree(other / "library")
        code, log = prepare(other, tmp / "none")
        report("スレッドが終わると消える" in log and (other / "library/sources").is_dir(), "ファイル置き場がないことを知らせる", log)
        shutil.rmtree(other / "library")
        ignore = other / ".gitignore"
        ignore.write_text(ignore.read_text(encoding="utf-8").replace("/library/raw", "/library"), encoding="utf-8")
        code, log = prepare(other, files)
        report((other / "library").resolve() == files / "docker-basics/library" and "Markdown 1件" in log, "前の版のキットの教材は、前と同じようにつなぐ", log)

        print("\n教材が2つあるとき")
        shutil.copytree(work, home / "copy", symlinks=True)
        code, log = prepare(home, files)
        report("教材: 複数ある" in log and "copy" in log, "選んでもらう", log)
        code, log = prepare(home, files, work)
        report(f"場所: {work}" in log, "フォルダを渡すと決まる", log)

    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

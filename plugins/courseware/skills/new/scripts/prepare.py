"""作業の準備をする。教材を探し、資料の置き場所をつなぎ、道具をそろえ、今の状態を示す。

スレッドの作業場所は、始まるたびに新しくなる。そのため new と change は、最初にこれを実行する。
Pythonの標準ライブラリだけで動く。何度実行しても結果は同じ。

使い方: python3 prepare.py [教材のフォルダ]
フォルダを省くと、今のフォルダと、その近くのGitリポジトリから探す。
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3]
# プロジェクトのファイル置き場。スレッドが終わっても残る
FILES = Path(os.environ.get("COURSEWARE_FILES", "/mnt/project-files"))
FOLDERS = ("raw", "sources")
# ユーザーが資料を入れるフォルダに置く案内。空のフォルダは、画面の一覧に出ないおそれがある
GUIDE = "ここに資料を入れる.md"


def git(folder, *args):
    result = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


def is_course(folder):
    return (folder / "_plan/course.yml").is_file()


def is_empty_repo(folder):
    """最初のコミットもファイルもない、Gitリポジトリか。"""
    return (folder / ".git").exists() and not git(folder, "rev-parse", "--verify", "-q", "HEAD") \
        and [p.name for p in folder.iterdir()] == [".git"]


def find(start):
    """教材と、空のリポジトリを探す。今いる教材があれば、それだけを返す。"""
    for folder in (start, *start.parents):
        if is_course(folder):
            return [folder], []
    near = {start, *start.iterdir()}
    if git(start, "rev-parse", "--show-toplevel"):
        near |= set(Path(git(start, "rev-parse", "--show-toplevel")).parent.iterdir())
    near = sorted(p for p in near if p.is_dir() and os.access(p, os.R_OK))
    return [p for p in near if is_course(p)], [p for p in near if is_empty_repo(p)]


def repo_name(root):
    url = git(root, "remote", "get-url", "origin")
    return re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1]) if url else root.name


def show_inbox(root, raw, cards):
    """ユーザーが資料を入れるフォルダ（<リポジトリ名>-raw）を用意し、library/raw に写していないものを示す。

    写すときに名前を変えるので、名前ではなく中身で比べる。
    """
    inbox = FILES / f"{repo_name(root)}-raw"
    if not FILES.is_dir():
        return ""
    if not inbox.is_dir():
        inbox.mkdir()
        (inbox / GUIDE).write_text(
            f"# {repo_name(root)} の資料\n\nこのフォルダに、教材のもとになる資料を入れてください。"
            "PDF、Word、画像、書きかけのメモなど、形式はそろっていなくてかまいません。\n\n"
            "入れたら、プロジェクトのチャットに「資料を置いた」と書いてください。\n", encoding="utf-8")
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    copied = {}
    for path in raw.iterdir():
        if path.is_file():
            copied.setdefault(path.stat().st_size, []).append(path)
    new, changed = [], []
    for path in sorted(p for p in inbox.rglob("*") if p.is_file()):
        name = path.relative_to(inbox)
        if path.name == GUIDE or any(part.startswith(".") for part in name.parts):
            continue
        same = copied.get(path.stat().st_size, [])
        if not same or digest(path) not in map(digest, same):
            (changed if path.name in cards else new).append(str(name))
    note = f"\n資料を入れるフォルダ: {inbox}/"
    note += f"\n届いた資料: {'、'.join(new)}（{inbox}/）" if new else ""
    return note + (f"\n差し替えられた資料: {'、'.join(changed)}（{inbox}/）" if changed else "")


def link_library(root):
    """元の資料の置き場所をつなぎ、整理した資料と、まだ整理していない資料を示す。"""
    ignore = root / ".gitignore"
    if "/library/raw" not in (ignore.read_text(encoding="utf-8").split() if ignore.is_file() else []):
        return link_old_library(root)
    library, store = root / "library", FILES / repo_name(root) / "library"
    if library.is_symlink():  # 0.18.0 までは library/ ごとつないでいた
        library.unlink()
    raw, sources = library / "raw", library / "sources"
    sources.mkdir(parents=True, exist_ok=True)
    note = ""
    if raw.is_symlink() and raw.resolve() != (store / "raw").resolve():
        raw.unlink()
    if not raw.is_symlink():
        if raw.is_dir() and any(raw.iterdir()):
            note = "\n注意: library/raw に資料があるので、そのまま使う。ファイル置き場にはつないでいない"
        elif not FILES.is_dir():
            raw.mkdir(exist_ok=True)
            note = "\n注意: ファイル置き場がないので、library/raw の資料はスレッドが終わると消える"
        else:
            if raw.is_dir():
                raw.rmdir()
            raw.symlink_to(store / "raw", target_is_directory=True)
    if raw.is_symlink():
        (store / "raw").mkdir(parents=True, exist_ok=True)
    cards = "\n".join(p.read_text(encoding="utf-8") for p in sources.rglob("index.md"))
    waiting = sorted(p.name for p in raw.iterdir() if not p.name.startswith((".", "_")) and p.name not in cards)
    note += show_inbox(root, raw, cards)
    if waiting:
        note += f"\n整理していない資料: {'、'.join(waiting)}（library/raw/）"
    done = {p.stem for p in sources.iterdir()}
    old = sorted(p.name for p in (store / "sources").iterdir() if p.stem not in done) if (store / "sources").is_dir() else []
    if old:
        note += f"\n前の版の形の資料: {'、'.join(old)}（{store}/sources）"
    return f"{sources}（Markdown {sum(1 for _ in sources.rglob('*.md'))}件）{note}"


def link_old_library(root):
    """0.18.0 までのキットの教材。資料をGitに入れず、library/ ごとつなぐ。"""
    library = root / "library"
    store = FILES / repo_name(root) / "library"
    if library.is_symlink() and library.resolve() != store.resolve():
        library.unlink()
    if not library.is_symlink():
        if any(p.is_file() for p in library.rglob("*")):
            return f"{library} に資料があるので、そのまま使う。ファイル置き場にはつないでいない"
        if not FILES.is_dir():
            for name in FOLDERS:
                (library / name).mkdir(parents=True, exist_ok=True)
            return f"{library}（ファイル置き場がないので、スレッドが終わると消える）"
        for folder in sorted(library.rglob("*"), reverse=True):
            folder.rmdir()
        if library.exists():
            library.rmdir()
        library.symlink_to(store, target_is_directory=True)
    for name in FOLDERS:
        (store / name).mkdir(parents=True, exist_ok=True)
    count = sum(1 for p in (store / "sources").rglob("*.md"))
    waiting = sorted(p.name for p in (store / "raw").iterdir()
                     if not p.name.startswith(".") and not (store / "sources" / p.stem / "index.md").is_file())
    note = f"\n取り込んでいない資料: {'、'.join(waiting)}" if waiting else ""
    return f"{store}/sources（Markdown {count}件）{note}"


def value(text, key):
    found = re.search(rf"^{key}:\s*(.+?)\s*$", text, re.M)
    return found[1].strip("\"'") if found else "不明"


def progress(root, ref=None):
    """計画の段階と、作りかけのユニットを1行にする。ref がなければ、コミットしていない変更も含む今の状態を読む。"""
    if ref:
        read = lambda path: git(root, "show", f"{ref}:{path}")
        files = git(root, "ls-tree", "-r", "--name-only", ref, "lecture").splitlines()
    else:
        read = lambda path: (root / path).read_text(encoding="utf-8")
        files = [p.relative_to(root).as_posix() for p in sorted(root.glob("lecture/*/_unit.yml"))]
    parts = [f"計画 {value(read('_plan/course.yml'), 'stage')}"]
    for path in files:
        if path.endswith("/_unit.yml"):
            stage = value(read(path), "stage")
            if stage != "done":
                parts.append(f"作りかけ {path.split('/')[1]}（{stage}）")
    return "、".join(parts)


def show_git(root):
    if git(root, "remote", "get-url", "origin"):
        deep = ["--unshallow"] if git(root, "rev-parse", "--is-shallow-repository") == "true" else []
        fetched = subprocess.run(["git", "fetch", "-q", "--prune", *deep, "origin", "+refs/heads/*:refs/remotes/origin/*"],
                                 cwd=root, capture_output=True, text=True)
        if fetched.returncode:
            print(f"注意: GitHubの最新の状態を取れませんでした。{fetched.stderr.strip()[-200:]}")
    changed = git(root, "status", "--short")
    print(f"ブランチ: {git(root, 'branch', '--show-current') or 'なし'}（{progress(root)}）")
    print("未コミットの変更: " + ("なし" if not changed else "\n" + changed))
    if git(root, "rev-parse", "--verify", "-q", "origin/main"):
        behind, ahead = git(root, "rev-list", "--left-right", "--count", "origin/main...HEAD").split()
        print(f"main との差: 取り込んでいないコミット {behind}、マージ前のコミット {ahead}")
        others = git(root, "for-each-ref", "--sort=-committerdate", "--no-merged=origin/main", "--no-merged=HEAD",
                     "--format=%(refname:short)", "refs/remotes/origin")
        for ref in others.splitlines():
            print(f"ほかのブランチの続き: {ref}（{git(root, 'log', '-1', '--format=%cs %s', ref)}。{progress(root, ref)}）")


def main():
    start = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    if not start.is_dir():
        sys.exit(f"フォルダがありません: {start}")
    courses, empty = find(start)
    print("".join(f"空のリポジトリ: {p}\n" for p in empty), end="")
    if len(courses) != 1:
        print("教材: " + ("なし" if not courses else "複数ある。どれを使うかを決めて、フォルダを渡してください"))
        print("".join(f"- {p}\n" for p in courses), end="")
        return
    root = courses[0]
    print(f"教材: {value((root / '_plan/course.yml').read_text(encoding='utf-8'), 'title')}")
    print(f"場所: {root}")
    show_git(root)
    print(f"資料: {link_library(root)}")
    kit = root / "_kit/VERSION"
    old = kit.read_text(encoding="utf-8").strip() if kit.exists() else "不明"
    new = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    print(f"キット: {old}" + ("（最新）" if old == new else f"（新しい版 {new} がある）"))
    setup = root / "_kit/tools/setup_env.py"
    if not setup.exists():
        setup = PLUGIN / "kit/tools/setup_env.py"
    sys.stdout.flush()
    sys.exit(subprocess.run([sys.executable, "-B", str(setup)], cwd=root).returncode)


if __name__ == "__main__":
    main()

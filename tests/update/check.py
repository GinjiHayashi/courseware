"""update_kit.py が、古い版のキットで作った教材を、今の版に入れ替えるかを確かめる。

0.5.0 のひな形の形（計画の一覧ページがない、出典が「（出典1）」）の教材を作り、
入れ替え前の確認、入れ替え、ベースカラーの保持、設定とページの書き方の更新、
2回目の実行、ビルドと検査を調べる。
使い方: python tests/update/check.py
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
SCRIPT = PLUGIN / "skills/change/scripts/update_kit.py"
VERSION = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
TEAL = "#1f7a8c"
PAGE = """\
---
title: "IPの役割"
description: "IPを学びます。"
---

## 本文

IPは運ぶ手順です（出典1）。番号を使います（出典2）。

## 出典

1. [RFC 791](https://www.rfc-editor.org/rfc/rfc791.txt)
2. 教科書、第3章
"""


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail).replace("\n", "\n      ")[:2000])
        report.failed = True


report.failed = False


def run(work, *args):
    result = subprocess.run(list(args), cwd=work, capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


def old_course(work):
    """0.5.0 のひな形とキットで作った教材と同じ形にする。"""
    shutil.copytree(PLUGIN / "templates/site", work)
    shutil.copytree(PLUGIN / "kit", work / "_kit", ignore=shutil.ignore_patterns("__pycache__"))
    replace(work / "_quarto.yml", ', "plan.qmd"]', "]")
    replace(work / "_quarto.yml", "    - python _kit/tools/build_plan.py\n", "")
    replace(work / ".gitignore", "/plan.qmd\n", "")
    replace(work / ".gitignore", "/_kit/palette.json\n", "")
    replace(work / "CLAUDE.md", "| ページを画面で見る、人に共有する（「共有して」） | `courseware:publish` |\n", "")
    replace(work / ".gitignore", "/_export/\n", "")
    replace(work / ".gitignore", "# 図の案。図が確定したら消す\n**/_figures/*/candidates/\n\n", "")
    replace(work / "_quarto.yml", '# 図の番号と説明の区切り（「図 1　説明」）\ncrossref:\n  title-delim: "　"\n\n', "")
    replace(work / "_quarto.yml", "    # コマ送りの図と、動画を動かす\n    include-after-body: [_kit/theme/steps.html, _kit/theme/video.html]\n", "")
    replace(work / "_quarto.yml", ', "/lecture/*/assets/*"]', "]")
    replace(work / "glossary.qmd", "filters: [_kit/theme/term-pages.lua]\n", "")
    (work / "_kit/tools/build_plan.py").unlink()
    (work / "_kit/VERSION").write_text("0.5.0\n", encoding="utf-8")
    replace(work / "_kit/tokens.json", '"baseColor": "#0047ab"', f'"baseColor": "{TEAL}"')
    (work / "requirements.txt").unlink()
    replace(work / ".gitignore", "# 渡された元の資料。プロジェクトのファイル置き場へのリンク\n/library/raw\n",
            "# 資料（著作物なのでGitに入れない）。プロジェクトのファイル置き場へのリンク\n/library/\n")
    guide = work / "CLAUDE.md"
    guide.write_text(re.sub(r"\| `library/sources/` \|.*\n\| `library/raw/` \|.*\n", "| `library/sources/` | 教材のもとになる資料。Gitに入れない |\n",
                            guide.read_text(encoding="utf-8")), encoding="utf-8")
    replace(work / "_plan/course.yml", "stage: initialized", "stage: knowledge-map")
    replace(work / "_plan/course.yml", "ingest → plan → done", "ingest → materials → knowledge-map → units → libraries → done")
    (work.parent / f"{work.name}-files").mkdir()
    (work / "library").symlink_to(work.parent / f"{work.name}-files")
    (work / ".devcontainer").mkdir()
    (work / ".devcontainer/Dockerfile").write_text("FROM python\n", encoding="utf-8")
    page = work / "lecture/01-ip/index.qmd"
    page.parent.mkdir(parents=True)
    page.write_text(PAGE, encoding="utf-8")
    (page.parent / "_unit.yml").write_text(
        "id: 01-ip\ntitle: IP\n# outline → draft → figures → handson → review → done\nstage: handson\nfigures: []\n"
        "# このページで使う演習（handson/ のフォルダ名）\nhandson: []\n", encoding="utf-8")
    (work / "lecture/02-dns").mkdir()
    (work / "lecture/02-dns/_unit.yml").write_text("id: 02-dns\nstage: done\nfigures: []\nhandson: [dig-trace]\n", encoding="utf-8")
    (work / "handson/dig-trace").mkdir(parents=True)
    (work / "handson/dig-trace/README.md").write_text("# 演習\n", encoding="utf-8")
    replace(work / "CLAUDE.md", "| `_plan/` |", "| `handson/` | ハンズオン。ページにはしない |\n| `_plan/` |")
    replace(work / "_quarto.yml", "ページにするもの。", "ページにするもの。handson/ はページにしない。")
    figures = page.parent / "_figures"
    (figures / "F1").mkdir(parents=True)
    (figures / "F1/F1.d2").write_text("a -> b\n", encoding="utf-8")
    (figures / "F2").mkdir()
    (figures / "F2/F2.py").write_text("import matplotlib.pyplot as plt\nplt.plot([1, 2])\n", encoding="utf-8")
    (figures / "F3").mkdir()
    (figures / "F3/F3.py").write_text("from kit_scene import *\n", encoding="utf-8")
    replace(work / "_quarto.yml", '      - text: "はじめに"\n        href: index.qmd\n',
            '      - text: "はじめに"\n        href: index.qmd\n      - section: "IP"\n        contents:\n          - lecture/01-ip/index.qmd\n')
    replace(work / "_quarto.yml", "chapter-descriptions: {}", 'chapter-descriptions:\n  "IP": "IPを学びます。"')
    for args in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                 ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "old"]):
        run(work, *args)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "course"
        old_course(work)

        print("\n入れ替える前の確認")
        code, log = run(work, sys.executable, str(SCRIPT), "--check")
        report(code == 0 and f"教材 0.5.0、プラグイン {VERSION}" in log, "版の違いを示す", log)
        for words in ('render に "plan.qmd"', "pre-render に build_plan.py", ".gitignore に /plan.qmd", "lecture/01-ip/index.qmd の出典",
                      ".devcontainer/（使わなくなった", "除くのを /library/raw だけにする", "CLAUDE.md の、資料の置き場所", "段階の名前を直す", "library/ のリンクを外す", "crossref", "steps.html", "図と動画のフォルダ", "requirements.txt（",
                      ".gitignore に /_kit/palette.json", "glossary.qmd に、用語が登場するページの一覧", ".gitignore に **/_figures/*/candidates/",
                      "lecture/01-ip/_unit.yml から、ハンズオンの項目を消す", "lecture/02-dns/_unit.yml の handson に演習",
                      "CLAUDE.md から、ハンズオンの説明", "_quarto.yml から、ハンズオンの説明", "handson/ は使わなくなりましたが",
                      "描き直しが要る図: lecture/01-ip/_figures/F1/F1.d2 は D2 の原稿",
                      "描き直しが要る図: lecture/01-ip/_figures/F2/F2.py は --mode と --out を受け取りません"):
            report(words in log, f"変わるところ：{words}", log)
        report("F3.py" not in log, "動画の原稿は、描き直しの対象にしない", log)
        report(run(work, "git", "status", "--porcelain")[1] == "", "--check では何も変えない")

        print("\n入れ替え")
        code, log = run(work, sys.executable, str(SCRIPT))
        report(code == 0 and f"キットを {VERSION} に入れ替えました" in log, "入れ替える", log)
        report((work / "_kit/VERSION").read_text().strip() == VERSION, "キットの版を記録する")
        report(json.loads((work / "_kit/tokens.json").read_text(encoding="utf-8"))["baseColor"] == TEAL, "ベースカラーは教材のものを残す")
        report((work / "_kit/tools/build_plan.py").exists() and not (work / "_kit.new").exists(), "新しいキットのファイルが入り、作業用のフォルダが残らない")
        quarto = (work / "_quarto.yml").read_text(encoding="utf-8")
        report('"lecture/", "plan.qmd"]' in quarto and "    - python _kit/tools/build_plan.py\n" in quarto, "_quarto.yml に足す")
        report(quarto.count("crossref:") == 1 and '  title-delim: "　"' in quarto, "_quarto.yml に図の区切りを足す")
        line = "    # コマ送りの図と、動画を動かす\n    include-after-body: [_kit/theme/steps.html, _kit/theme/video.html]\n"
        report(quarto.count(line) == 1 and quarto.count(', "/lecture/*/assets/*"]') == 1, "_quarto.yml に、コマ送りの図と動画の部品を足す", quarto)
        (work / "_quarto.yml").write_text(quarto.replace(line, "    # コマ送りの図を動かす\n    include-after-body: _kit/theme/steps.html\n"), encoding="utf-8")
        (work / "_kit/VERSION").write_text("0.16.0\n", encoding="utf-8")
        run(work, sys.executable, str(SCRIPT))
        report((work / "_quarto.yml").read_text(encoding="utf-8") == quarto, "0.16.0 の設定に、動画の部品だけを足す")
        ignored = (work / ".gitignore").read_text(encoding="utf-8").split()
        report(all(line in ignored for line in ("/plan.qmd", "/_kit/palette.json", "**/_figures/*/candidates/", "/library/raw")) and not {"/library/", "/library"} & set(ignored),
               ".gitignore に足す", ignored)
        report((work / "glossary.qmd").read_text(encoding="utf-8").count("filters: [_kit/theme/term-pages.lua]") == 1, "用語集に、登場するページの一覧を足す")
        report("描き直しが要る図" in log and (work / "lecture/01-ip/_figures/F1/F1.d2").exists(),
               "描き直しが要る図を知らせ、原稿は消さない", log)
        page = (work / "lecture/01-ip/index.qmd").read_text(encoding="utf-8")
        report("手順です[[1]](#source-1){.cite}。" in page and "使います[[2]](#source-2){.cite}。" in page, "本文の出典を [1] にする")
        report("1. []{#source-1}[RFC 791]" in page and "2. []{#source-2}教科書" in page, "出典の欄に行き先を付ける")
        report("（出典" not in page, "古い書き方が残らない")
        report(not (work / ".devcontainer").exists(), "使わなくなったコンテナの定義を消す")
        report((work / "requirements.txt").exists(), "requirements.txt を作る")
        report((work / "CLAUDE.md").read_text(encoding="utf-8").count("courseware:publish") == 1, "CLAUDE.md に共有のスキルがある")

        guide = (work / "CLAUDE.md").read_text(encoding="utf-8")
        report(guide.count("| `library/raw/` |") == 1 and guide.count("| `library/sources/` |") == 1, "CLAUDE.md の資料の説明を直す", guide)
        course = (work / "_plan/course.yml").read_text(encoding="utf-8")
        report("stage: plan\n" in course and "ingest → plan → done" in course and "knowledge-map" not in course, "計画の段階の名前を直す", course)
        report(not (work / "library").exists() and (work.parent / f"{work.name}-files").is_dir(), "リンクだけを外し、資料は消さない")

        unit = (work / "lecture/01-ip/_unit.yml").read_text(encoding="utf-8")
        report(unit == "id: 01-ip\ntitle: IP\n# outline → draft → figures → review → done\nstage: review\nfigures: []\n", "ハンズオンの項目と段階を消す", unit)
        report("handson: [dig-trace]" in (work / "lecture/02-dns/_unit.yml").read_text(encoding="utf-8") and (work / "handson/dig-trace/README.md").exists(),
               "書かれている演習と、その中身は消さない")
        report(not any("handson" in (work / x).read_text(encoding="utf-8") for x in ("CLAUDE.md", "_quarto.yml")), "ハンズオンの説明を消す")

        print("\n2回目")
        before = run(work, "git", "diff")[1]
        code, log = run(work, sys.executable, str(SCRIPT))
        report(code == 0 and "キットは最新です" in log and run(work, "git", "diff")[1] == before, "何も変えない", log)

        with (work / "_kit/theme/course.scss").open("a", encoding="utf-8") as file:
            file.write("/* 手で足した行 */\n")
        code, log = run(work, sys.executable, str(SCRIPT))
        report(code == 0 and "_kit/theme/course.scss: 書き換えられています" in log and run(work, "git", "diff")[1] == before,
               "版が同じでも、手で書き換えられたキットを入れ直す", log)

        print("\nビルドと検査")
        code, log = run(work, "quarto", "render")
        report(code == 0 and "WARN" not in log and (work / "_site/plan.html").exists(), "警告なくビルドでき、計画の一覧ページができる", log[-1500:])
        code, log = run(work, sys.executable, "_kit/tools/check_text.py")
        report(code == 0 and "確かめるところはありません" in log, "文章の検査", log)
        status = run(work, "git", "status", "--porcelain")[1]
        report("plan.qmd" not in status and "palette.json" not in status, "計画の一覧ページと色の表は Git の差分に出ない", status)

        print("\n設定が見つからないとき")
        other = Path(tmp) / "other"
        old_course(other)
        replace(other / "_quarto.yml", '  render: ["index.qmd", "glossary.qmd", "lecture/"]\n', "")
        code, log = run(other, sys.executable, str(SCRIPT))
        report(code == 0 and re.search(r"render が見つかりません。.*手で足して", log) is not None, "手で足すよう伝える", log)

    if report.failed:
        sys.exit(1)
    print("\nすべて合格しました")


if __name__ == "__main__":
    main()

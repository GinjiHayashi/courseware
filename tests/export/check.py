"""export_site.py が、確認用と共有用のページを正しく書き出すかを確かめる。道具がそろった環境で実行する。

使い方: python tests/export/check.py
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/kit"))
from check import failures, report, serve  # noqa: E402

PLUGIN = ROOT / "plugins/courseware"
PAGE = """\
---
title: "イメージ"
description: "イメージを学びます。"
---

## 本文

本文の文

""" + "段落です。\n\n" * 60 + "[イメージ](../../glossary.qmd#image){.term}は、ひな形です。\n"
GLOSSARY = "\n## イメージ（image） {#image}\n\nひな形です。\n"


def run(cwd, *args):
    result = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def save(work, message):
    run(work, "git", "add", "-A")
    code, log = run(work, "git", "commit", "-qm", message)
    assert code == 0, log


def unit(work, name, title, stage, text):
    folder = work / "lecture" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.qmd").write_text(PAGE.replace("本文の文", text).replace('"イメージ"', f'"{title}"'), encoding="utf-8")
    (folder / "_unit.yml").write_text(f"id: {name}\ntitle: {title}\nstage: {stage}\nfigures: []\n", encoding="utf-8")


def export(work, kind):
    code, log = run(work, sys.executable, "-B", "_kit/tools/export_site.py", kind)
    files = {}
    if code == 0:
        files = {f["as"]: Path(f["path"]) for f in json.loads(log.strip().splitlines()[-1])}
    return code, log, files


def words(files):
    return "".join(p.read_text(encoding="utf-8") for n, p in files.items() if n.endswith((".html", ".json")))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        work, remote = tmp / "docker", tmp / "docker.git"
        run(tmp, "git", "init", "-q", "--bare", "-b", "main", remote)
        run(tmp, "git", "clone", "-q", remote, work)
        code, log = run(work, sys.executable, "-B", PLUGIN / "skills/new/scripts/init_course.py", "--title", "Docker & 基礎", "--color", "#0047ab")
        assert code == 0, log
        run(work, "git", "push", "-q", "origin", "main")

        print("\n共有用")
        code, log, _ = export(work, "share")
        report(code != 0 and "まだありません" in log, "完成したユニットがなければ止まる", log)
        run(work, "git", "switch", "-q", "-c", "work")
        with open(work / "glossary.qmd", "a", encoding="utf-8") as f:
            f.write(GLOSSARY)
        unit(work, "01-image", "イメージ", "done", "完成した文です。")
        config = work / "_quarto.yml"
        text = config.read_text(encoding="utf-8")
        chapter = '      - section: "仕組み"\n        contents:\n          - lecture/01-image/index.qmd\n'
        text = text.replace("      - glossary.qmd\n", chapter + "      - glossary.qmd\n")
        config.write_text(text.replace("chapter-descriptions: {}\n", 'chapter-descriptions:\n  "仕組み": "仕組みです。"\n'), encoding="utf-8")
        source = work / "library/sources/book/extracted/01_原本.md"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("整理した資料の文です。\n", encoding="utf-8")
        save(work, "content: 1ページ目")
        run(work, "git", "push", "-q", "origin", "work:main")
        # 作業中：2ページ目と、完成したページと用語集への未確定の変更
        unit(work, "02-draft", "書きかけの題", "draft", "書きかけの文です。")
        config.write_text(config.read_text(encoding="utf-8").replace("01-image/index.qmd\n", "01-image/index.qmd\n          - lecture/02-draft/index.qmd\n"), encoding="utf-8")
        unit(work, "01-image", "イメージ", "done", "未確定の文です。")
        with open(work / "glossary.qmd", "a", encoding="utf-8") as f:
            f.write("\n## 未確定の語（draft） {#draft}\n\n未確定の説明です。\n")
        before = run(work, "git", "status", "--short")

        code, log, share = export(work, "share")
        report(code == 0, "書き出せる", "" if code == 0 else log)
        text = words(share)
        report("完成した文です" in text and "書きかけ" not in text and "未確定" not in text, "main の内容だけが入り、作業中の内容が入らない")
        report(not any("library" in n for n in share) and "整理した資料の文" not in text, "Gitに入れた、整理した資料が入らない")
        report("plan.html" not in share and "計画の一覧" not in text, "計画の一覧が入らない")
        report(run(work, "git", "status", "--short") == before and len(run(work, "git", "worktree", "list")[1].splitlines()) == 1, "作業中のフォルダを変えない")

        print("\n確認用")
        code, log, preview = export(work, "preview")
        report(code == 0, "書き出せる", "" if code == 0 else log)
        text = words(preview)
        report("書きかけの文です" in text and "未確定の文です" in text, "作業中の内容が入る")
        report(not any("library" in n for n in preview) and "整理した資料の文" not in text, "整理した資料が入らない")
        report("plan.html" in preview and 'href="plan.html"' in preview["index.html"].read_text(encoding="utf-8"), "表紙から計画の一覧に行ける")

        print("\n置き場所の決まり")
        for name, files in (("共有用", share), ("確認用", preview)):
            bad = [n for n in files if any(part.startswith(("_", ".")) for part in n.split("/"))]
            left = [n for n, p in files.items() if p.suffix in (".html", ".css") and "/_kit/" in p.read_text(encoding="utf-8")]
            fonts = [n for n in files if n.endswith(".woff2") and n.startswith("kit/theme/fonts/")]
            report(not bad and not left and len(files) <= 256, f"{name}：_ で始まるパスがなく、256ファイル以内", f"{bad} {left} {len(files)}")
            report(len(fonts) == 4, f"{name}：書体が4ファイル", str(fonts))
            head = files["index.html"].read_text(encoding="utf-8").split("</head>")[0]
            report('<meta name="claude:search" content="学習教材「Docker &amp; 基礎' in head, f"{name}：検索用の説明が入る")

        print("\n画面")
        server = serve(str(work / "_export/share"))
        url = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            missing = []
            page.on("response", lambda r: r.status >= 400 and missing.append(r.url))
            # 共有画面と同じように、どのページから来たかを渡さない
            page.add_init_script("Object.defineProperty(document, 'referrer', { get: () => '' })")
            start = url + "/lecture/01-image/index.html"
            page.goto(start, wait_until="networkidle")
            loaded = page.evaluate("document.fonts.ready.then(() => [...document.fonts].filter(f => f.status === 'loaded').length)")
            report(loaded > 0, "絞り込んだ書体を読み込む")
            page.locator("a.term").scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            position = page.evaluate("scrollY")
            page.locator("a.term").click()
            page.wait_for_url("**/glossary.html#image")
            report(page.locator(".term-back").count() == 1, "用語集に戻るリンクが出る")
            page.reload()
            report(page.locator(".term-back").count() == 1, "読み直しても戻るリンクが残る")
            page.locator(".term-back").first.click()
            page.wait_for_url(start)
            page.wait_for_timeout(500)
            report(position > 300 and abs(page.evaluate("scrollY") - position) < 5, "読んでいた位置に戻る")
            page.locator("#quarto-sidebar a[href*='glossary.html']").click()
            page.wait_for_url("**/glossary.html")
            report(page.locator(".term-back").count() == 0, "サイドバーから開いたときは出ない")
            report(not missing, "足りないファイルがない", "\n".join(missing))
            browser.close()
        server.shutdown()

        print("\n書きかけが main にあるとき")
        save(work, "content: 書きかけ")
        run(work, "git", "push", "-q", "origin", "work:main")
        code, log, _ = export(work, "share")
        report(code != 0 and "02-draft" in log and not (work / "_export/share").exists(), "共有用を書き出さずに止まる", log)

    print(f"\n{'合格' if not failures else f'不合格 {len(failures)}件'}")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

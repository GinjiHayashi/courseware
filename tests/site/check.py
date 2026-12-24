"""ひな形とキットを合わせて、教材サイトとして動くかを確かめる。

ひな形だけのビルドと、ページを足したときの表紙、用語集、検索、数式を検査して、画面を撮影する。

使い方: python tests/site/check.py [--out 出力先]
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/kit"))
from check import KIT, WIDTHS, failures, report, resolve_colors, serve, to_rgb  # noqa: E402

TEMPLATES = ROOT / "plugins/courseware/templates"
PAGES = Path(__file__).resolve().parent
OSI, IP, DNS, LOSS = (f"lecture/{name}/index.qmd" for name in ("01-osi-model", "02-ip-address", "03-dns", "04-loss"))
MODES = {"light": "default", "dark": "alternate"}


def assemble(work, color="#0047ab"):
    """初期化と同じように、ひな形とキットを並べる。"""
    shutil.copytree(TEMPLATES / "site", work)
    shutil.copytree(KIT, work / "_kit", ignore=shutil.ignore_patterns("__pycache__", "tokens-*.scss"))
    tokens = work / "_kit/tokens.json"
    data = json.loads(tokens.read_text(encoding="utf-8"))
    data["baseColor"] = color
    tokens.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def render(work):
    result = subprocess.run(["quarto", "render"], cwd=work, capture_output=True, text=True)
    return result.returncode, result.stderr


def set_chapters(work, chapters):
    """_quarto.yml に章とページを書き込む。"""
    sections, descriptions = "", ""
    for name, description, pages in chapters:
        sections += f'      - section: "{name}"\n        contents:\n' + "".join(f"          - {p}\n" for p in pages)
        descriptions += f'  "{name}": "{description}"\n'
    text = (TEMPLATES / "site/_quarto.yml").read_text(encoding="utf-8")
    text = text.replace("      - glossary.qmd\n", sections + "      - glossary.qmd\n")
    text = text.replace("chapter-descriptions: {}\n", "chapter-descriptions:\n" + descriptions)
    (work / "_quarto.yml").write_text(text.replace('"教材名"', '"ネットワーク基礎"'), encoding="utf-8")


def check_templates(out):
    """ひな形だけ、ユニットのひな形を足したとき、説明が足りないときのビルド。"""
    print("\nひな形")
    work = out / "template"
    assemble(work)
    code, log = render(work)
    report(code == 0 and "WARN" not in log, "ひな形だけのビルド", "" if code == 0 else log)

    (work / "lecture").mkdir()
    shutil.copytree(TEMPLATES / "unit", work / "lecture/01-sample")
    set_chapters(work, [("最初の章", "章の説明です。", ["lecture/01-sample/index.qmd"])])
    code, log = render(work)
    report(code == 0 and "WARN" not in log, "ユニットのひな形を足したビルド", "" if code == 0 else log)

    page = work / "lecture/01-sample/index.qmd"
    lines = page.read_text(encoding="utf-8").splitlines(keepends=True)
    page.write_text("".join(x for x in lines if not x.startswith("description:")), encoding="utf-8")
    code, log = render(work)
    report(code != 0 and "01-sample/index.qmd に description" in log, "説明がないページを知らせて止まる")


def build_course(work, color):
    assemble(work, color)
    shutil.copytree(PAGES / "lecture", work / "lecture")
    for name in ("index.qmd", "glossary.qmd"):
        shutil.copy(PAGES / name, work / name)
    set_chapters(work, [
        ("基礎", "通信の全体像と、機器を識別する方法を学びます。", [OSI, IP]),
        ("名前解決", "名前で通信先を指定できる仕組みを学びます。", [DNS, LOSS]),
    ])
    code, log = render(work)
    report(code == 0 and "WARN" not in log, "教材のビルド", log if code or "WARN" in log else "")


def check_cover(page, url, label):
    """表紙の番号とページ名が、サイドバーと同じ順に並ぶか。"""
    page.goto(url + "/index.html", wait_until="networkidle")
    cover = page.eval_on_selector_all(
        "main .chapter-page",
        "es => es.map(e => e.querySelector('.chapter-number').textContent + ' ' + e.querySelector('a').textContent)",
    )
    sidebar = page.evaluate(
        "[...document.querySelectorAll('#quarto-sidebar .sidebar-menu-container > ul > li.sidebar-item-section')]"
        ".flatMap((s, i) => [...s.querySelectorAll(':scope > ul .menu-text')].map((e, j) => `${i + 1}.${j + 1} ${e.textContent.trim()}`))"
    )
    report(bool(cover) and cover == sidebar, label, " / ".join(cover))


def check_term_pages(page, url):
    """用語集の各用語に、その用語にリンクしているページが、並び順に出るか。"""
    page.goto(url + "/glossary.html", wait_until="networkidle")
    shown = page.eval_on_selector_all(
        "main section.level2", "es => es.map(e => [e.id, [...e.querySelectorAll('.term-pages a')].map(a => a.href.match(/lecture\\/([^/]+)/)[1])])")
    wanted = []
    for term, _ in shown:
        pages = [p.parent.name for p in sorted((PAGES / "lecture").glob("*/index.qmd")) if f"glossary.qmd#{term})" in p.read_text(encoding="utf-8")]
        wanted.append([term, pages])
    report(any(pages for _, pages in wanted) and shown == wanted, "用語ごとに、登場するページが出る", str(shown))


def check_glossary(page, url):
    def backs():
        return page.locator(".term-back").count()

    start = url + "/lecture/03-dns/index.html"
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(start, wait_until="networkidle")
    link = page.locator("a.term").first
    link.scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    before = page.evaluate("scrollY")
    link.click()
    page.wait_for_url("**/glossary.html#dns")
    report(backs() == 3, "用語リンクで用語集へ移り、戻るリンクが出る", f"{backs()}個")
    page.locator("#dns .term-back").click()
    page.wait_for_url(start)
    page.wait_for_timeout(500)
    after = page.evaluate("scrollY")
    report(before > 500 and abs(before - after) < 5, "読んでいた位置に戻る", f"{before:.0f} → {after:.0f}")

    page.locator("a.term").first.click()
    page.wait_for_url("**/glossary.html#dns")
    page.locator("#toc-loss-function").click()
    page.locator("#toc-ip-address").click()
    page.go_back()
    page.wait_for_timeout(300)
    page.locator("#loss-function .term-back").click()
    page.wait_for_timeout(500)
    report(page.url == start, "用語集の中を移動したあとも、元のページに戻る", page.url.removeprefix(url))

    page.goto("about:blank")
    page.goto(url + "/glossary.html#dns", wait_until="networkidle")
    report(backs() == 0, "直接開いたときは戻るリンクが出ない")
    page.goto(start)
    page.locator("#quarto-sidebar a[href*='glossary.html']").click()
    page.wait_for_url("**/glossary.html")
    report(backs() == 0, "サイドバーから開いたときは戻るリンクが出ない")


def check_math(page, url):
    page.goto(url + "/lecture/04-loss/index.html", wait_until="networkidle")
    report(page.locator(".katex-error").count() == 0 and page.locator("main .katex-display").count() == 5, "数式の表示")
    tags = page.locator("main .katex-display .katex-tag").all_inner_texts()
    report([t.strip() for t in tags] == ["(1)", "(2)"], "名前を付けた式だけに番号が付く", str(tags))
    report(page.locator("a.quarto-xref").inner_text().replace("\xa0", " ") == "式 1", "式へのリンク")
    for width in WIDTHS:
        page.set_viewport_size({"width": width, "height": 900})
        overlap = page.evaluate(
            "[...document.querySelectorAll('main .katex-display .katex-tag')].some(t => {"
            " const right = Math.max(...[...t.parentElement.querySelectorAll('.katex-base')].map(b => b.getBoundingClientRect().right));"
            " return right > t.getBoundingClientRect().left; })"
        )
        report(not overlap, f"幅{width}px で式と番号が重ならない")
        clipped = page.evaluate(
            "[...document.querySelectorAll('main .katex-display')].some(e => e.scrollHeight > e.clientHeight + 1)"
        )
        report(not clipped, f"幅{width}px で式の上下が欠けない")


def open_mode(page, address, mode):
    page.goto(address)
    page.evaluate("m => localStorage.setItem('quarto-color-scheme', m)", MODES[mode])
    page.reload(wait_until="networkidle")


def check_screens(page, url, prefix, tokens):
    screens = {"cover": "index", "glossary": "glossary", "terms": "lecture/03-dns/index", "math": "lecture/04-loss/index"}
    for mode in MODES:
        for name, path in screens.items():
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 900})
                open_mode(page, f"{url}/{path}.html", mode)
                if name == "glossary":  # 戻るリンクが出た状態で確かめる
                    page.goto(f"{url}/lecture/03-dns/index.html", wait_until="networkidle")
                    page.locator("a.term").first.click()
                    page.wait_for_selector(".term-back")
                over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                report(over <= 0, f"{mode} {name} 幅{width}px のはみ出し", f"{over}px")
                if name == "terms":
                    page.locator("a.term").first.scroll_into_view_if_needed()
                if width != 760:
                    page.screenshot(path=f"{prefix}-{mode}-{name}-{width}.png", full_page=name != "terms")
        page.set_viewport_size({"width": 1280, "height": 700})
        page.locator(".aa-Input").fill("DNS")
        page.wait_for_selector("li.aa-Item")
        page.wait_for_timeout(300)
        page.screenshot(path=f"{prefix}-{mode}-search-1280.png")
        selected = "li.aa-Item[aria-selected=true] .search-item"
        colors = resolve_colors(tokens, mode)
        text, *backgrounds = page.evaluate(
            "s => { const e = document.querySelector(s), c = x => getComputedStyle(x);"
            " return [c(e).color, c(e).backgroundColor,"
            " ...[...e.querySelectorAll('*:not(mark)')].map(x => c(x).backgroundColor)"
            "   .filter(b => b !== 'rgba(0, 0, 0, 0)')]; }",
            selected,
        )
        expected = ["rgb({}, {}, {})".format(*to_rgb(colors[k])) for k in ("text", "accentSoft")]
        report([text, *backgrounds] == expected, f"{mode} 検索で選択中の結果の色", " ".join([text, *backgrounds]))


def check_course(browser, color, out):
    print(f"\n{color}")
    work = out / color[1:]
    build_course(work, color)
    server = serve(work / "_site")
    url = f"http://127.0.0.1:{server.server_port}"
    page = browser.new_context().new_page()
    external = set()
    page.on("request", lambda r: None if r.url.startswith((url, "data:", "file:", "about:")) else external.add(r.url))

    check_cover(page, url, "表紙の一覧がサイドバーと一致する")
    check_term_pages(page, url)
    check_glossary(page, url)
    check_math(page, url)
    tokens = json.loads((work / "_kit/tokens.json").read_text(encoding="utf-8"))
    check_screens(page, url, out / color[1:], tokens)
    report(not external, "外部への通信がない", " ".join(sorted(external)))

    page.goto((work / "_site/lecture/04-loss/index.html").as_uri())
    page.wait_for_timeout(500)
    loaded = page.evaluate("[...document.fonts].some(f => f.family.startsWith('KaTeX') && f.status === 'loaded')")
    report(page.locator(".katex-display").count() == 5 and loaded, "ファイルを直接開いても数式が出る")

    set_chapters(work, [("名前解決", "説明です。", [LOSS, DNS]), ("基礎", "説明です。", [IP]), ("補講", "説明です。", [OSI])])
    code, _ = render(work)
    report(code == 0, "並べ替えたあとのビルド")
    check_cover(page, url, "並べ替えても表紙がサイドバーと一致する")
    page.context.close()
    server.shutdown()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, help="ビルド結果と画像の置き場所（なければ一時フォルダ）")
    out = (parser.parse_args().out or Path(tempfile.mkdtemp(prefix="site-check-"))).resolve()
    if out.exists() and any(out.iterdir()):
        sys.exit(f"空のフォルダを指定してください: {out}")
    out.mkdir(parents=True, exist_ok=True)

    check_templates(out)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for color in json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))["baseColorOptions"]:
            check_course(browser, color, out)
        browser.close()
    print(f"\n画像: {out}")
    if failures:
        sys.exit(f"{len(failures)}件の不合格があります")
    print("すべて合格しました")


if __name__ == "__main__":
    main()

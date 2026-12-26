"""キットの見た目を確かめる。

見本サイトを2色それぞれでビルドし、設計書の値と照合して、画面を撮影する。

使い方: python tests/kit/check.py [--out 出力先]
"""

import argparse
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "plugins/courseware/kit"
SITE = Path(__file__).resolve().parent / "site"
sys.path.insert(0, str(KIT / "tools"))
sys.dont_write_bytecode = True
from build_theme import resolve_colors, to_rgb  # noqa: E402

DNS = "lecture/03-dns/index.html"
LISTS = "lecture/04-dns-cache/index.html"
WIDTHS = (390, 760, 1280)

# 設計書「書体、文字サイズ、余白」の値（px）。rem からの換算の誤差は 0.5px まで許す
EXPECTED = [
    (".quarto-title .title", "font-size", 30),
    ("main h2", "font-size", 23),
    ("main h3", "font-size", 18),
    ("main p", "font-size", 16),
    ("main p", "line-height", 16 * 1.8),
    ("main td", "font-size", 16),
    ("main pre code", "font-size", 14),
    ("main pre code", "line-height", 14 * 1.65),
    ("main p > code", "font-size", 14),
    ("#title-block-header", "margin-bottom", 35),
    ("main section + section > h2", "margin-top", 51),
    ("main h2", "margin-bottom", 19),
    ("main h3", "margin-top", 35),
    ("main h3", "margin-bottom", 13),
    ("main section > p", "margin-bottom", 19),
    ("main section > ul", "margin-bottom", 19),
    ("main table", "margin-top", 26),
    ("main .callout", "margin-top", 26),
]
# 設計書「ダークモード」のコントラスト比の基準（前景、背景）
CONTRASTS = [
    ("accent", "background"),
    ("accent", "accentSoft"),
    ("onAccent", "accent"),
    ("text", "background"),
    ("text", "accentSoft"),
    ("inlineCodeText", "accentSoft"),
    ("tableHeadText", "tableHeadBackground"),
    ("text", "accentLine"),
]

failures = []


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}  {detail}".rstrip())
    if not ok:
        failures.append(label)


def contrast(a, b):
    def luminance(color):
        channels = [c / 255 for c in to_rgb(color)]
        r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def build(color, work):
    """教材リポジトリと同じ形（_kit/ に複製）を作り、色だけを変えてビルドする。"""
    shutil.copytree(SITE, work)
    shutil.copytree(KIT, work / "_kit", ignore=shutil.ignore_patterns("__pycache__"))
    tokens_path = work / "_kit/tokens.json"
    tokens = json.loads(tokens_path.read_text(encoding="utf-8"))
    tokens["baseColor"] = color
    tokens_path.write_text(json.dumps(tokens, ensure_ascii=False, indent=2), encoding="utf-8")
    subprocess.run([sys.executable, "_kit/tools/build_theme.py"], cwd=work, check=True, stdout=subprocess.DEVNULL)
    result = subprocess.run(["quarto", "render"], cwd=work, capture_output=True, text=True)
    report(result.returncode == 0 and "WARN" not in result.stderr, "ビルド")
    if failures and failures[-1] == "ビルド":
        print(result.stderr)
    if result.returncode:
        sys.exit(1)
    return tokens


def serve(directory):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=directory))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def check_parts(page, tokens, mode):
    """Quartoの既定の見た目に負けやすい部品を確かめる。"""
    colors = resolve_colors(tokens, mode)
    terminal = tokens["colors"]["terminal"]

    def style(selector, prop, pseudo=None):
        script = "(e, [p, s]) => getComputedStyle(e, s)[p]"
        return page.eval_on_selector(selector, script, [prop, pseudo])

    def same_color(selector, prop, expected, label, pseudo=None):
        actual = style(selector, prop, pseudo)
        report(actual == "rgb({}, {}, {})".format(*to_rgb(expected)), f"{mode} {label}", f"{actual}（設計 {expected}）")

    same_color("main p > code", "backgroundColor", colors["accentSoft"], "文中のコードの背景")
    same_color("main .callout", "backgroundColor", colors["accentSoft"], "補足の背景")
    same_color("main .callout-title-container", "color", colors["accent"], "補足の見出しの色")
    same_color("main thead th", "backgroundColor", colors["tableHeadBackground"], "表の見出し行の背景")
    same_color("pre.bash span.dt", "color", terminal["option"], "コマンドの行継続の色")
    opacity = page.eval_on_selector(
        "main .callout-title-container",
        "e => { let o = 1; for (; e; e = e.parentElement) o *= getComputedStyle(e).opacity; return o; }",
    )
    report(opacity == 1, f"{mode} 補足の見出しが薄くない", str(opacity))
    gap = page.evaluate(
        "(() => { const o = document.querySelector('pre.output'); const r = e => e.getBoundingClientRect();"
        "return [r(o).top - r(o.previousElementSibling.querySelector('div.sourceCode')).bottom,"
        " r(o.nextElementSibling).top - r(o).bottom]; })()"
    )
    report(abs(gap[0]) < 1 and abs(gap[1] - 26) <= 0.5, f"{mode} コマンドと出力がつながり、下に余白がある", str(gap))
    icon = style(".code-copy-outer-scaffold:has(pre.bash) .code-copy-button > .bi", "backgroundColor", "::before")
    report(icon == "rgba(0, 0, 0, 0)", f"{mode} コピーのアイコンが塗りつぶされていない", icon)
    same_color(".aa-Form", "backgroundColor", colors["inputBackground"], "検索欄の背景")
    same_color("main .breadcrumb-item a", "color", colors["accent"], "パンくずのリンクの色")
    tops = page.eval_on_selector_all("main .breadcrumb-item a", "es => es.map(e => e.getBoundingClientRect().top)")
    report(len(tops) == 2 and abs(tops[0] - tops[1]) < 0.5, f"{mode} パンくずの縦の位置がそろう", str(tops))
    lefts = page.evaluate("['main .breadcrumb-item a', 'main h1'].map(s => document.querySelector(s).getBoundingClientRect().left)")
    report(abs(lefts[0] - lefts[1]) < 0.5, f"{mode} パンくずとタイトルの左端がそろう", str(lefts))
    gap = style("#サーバーの役割 ol > li", "paddingLeft")
    report(gap == "6px", f"{mode} 番号と文字の間", gap)
    starts = page.evaluate("""['#tldr ul > li', '#サーバーの役割 ol > li', '#出典 ol > li'].map(s => {
      const e = document.querySelector(s); return e.getBoundingClientRect().left + parseFloat(getComputedStyle(e).paddingLeft); })""")
    report(max(starts) - min(starts) < 0.5, f"{mode} 箇条書きと番号付きリストの文字の始まりがそろう", str(starts))
    same_color("#tldr ul > li", "color", colors["accent"], "箇条書きの記号の色", "::marker")
    for name, selector, color, weight in (
        ("番号付きリスト", "#サーバーの役割 ol", "accent", "700"), ("出典", "#出典 ol", "text", "400"),
    ):
        numbers = style(selector, "listStyleType"), style(f"{selector} > li", "content", "::before")
        report(numbers == ("decimal", "none"), f"{mode} {name}の番号が「1.」の形", str(numbers))
        same_color(f"{selector} > li", "color", colors[color], f"{name}の番号の色", "::marker")
        actual = style(f"{selector} > li", "fontWeight", "::marker")
        report(actual == weight, f"{mode} {name}の番号の太さ", actual)
    report(style(".breadcrumb-item", "content", "::before") in ("none", "normal"), f"{mode} パンくずに番号が付かない")


def check_color(browser, color, out):
    print(f"\n{color}")
    work = out / color[1:]
    tokens = build(color, work)
    for mode in ("light", "dark"):
        colors = resolve_colors(tokens, mode)
        for fg, bg in CONTRASTS:
            ratio = contrast(colors[fg], colors[bg])
            report(ratio >= 4.5, f"{mode} コントラスト比 {fg} / {bg}", f"{ratio:.1f}")

    server = serve(work / "_site")
    origin = f"http://127.0.0.1:{server.server_port}"
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=origin)
    page = context.new_page()
    external = set()
    page.on("request", lambda r: None if r.url.startswith((origin, "data:")) else external.add(r.url))

    def open_page(path, mode):
        page.goto(f"{origin}/{path}")
        page.evaluate("mode => localStorage.setItem('quarto-color-scheme', mode)", "alternate" if mode == "dark" else "default")
        page.reload(wait_until="networkidle")
        page.evaluate("document.fonts.ready")

    for mode in ("light", "dark"):
        for path, name in ((DNS, "dns"), (LISTS, "lists")):
            page.set_viewport_size({"width": 1280, "height": 900})
            open_page(path, mode)
            applied = page.evaluate("document.body.classList.contains('quarto-dark') ? 'dark' : 'light'")
            report(applied == mode, f"{mode} {name} 表示の切り替え")
            page.screenshot(path=out / f"{color[1:]}-{mode}-{name}.png", full_page=True)
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 900})
                over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                report(over <= 0, f"{mode} {name} 幅{width}px のはみ出し", f"{over}px")
                if width == 390:
                    bottom = page.eval_on_selector("#title-block-header", "e => parseFloat(getComputedStyle(e).marginBottom)")
                    report(abs(bottom - 35) <= 0.5, f"{mode} {name} 幅{width}px のタイトルの下の余白", f"{bottom:.1f}px")
                    near = page.evaluate("""[...document.querySelectorAll('main .code-copy-button')].map(b =>
                      b.getBoundingClientRect().left - b.parentElement.querySelector('pre').getBoundingClientRect().right)""")
                    report(all(gap >= 0 for gap in near), f"{mode} {name} 幅{width}px でコピーのボタンがコードに重ならない", str(near))
                    out_of_text = page.evaluate("""[...document.querySelectorAll('main p > code')].filter(c =>
                      [...c.getClientRects()].some(r => r.right > c.parentElement.getBoundingClientRect().right + 0.5)).map(c => c.textContent)""")
                    report(not out_of_text, f"{mode} {name} 幅{width}px で文中のコードの背景が本文からはみ出さない", str(out_of_text))
                    page.screenshot(path=out / f"{color[1:]}-{mode}-{name}-390.png", full_page=True)

    page.set_viewport_size({"width": 1280, "height": 900})
    open_page(DNS, "light")
    for selector, prop, expected in EXPECTED:
        actual = page.eval_on_selector(selector, "(e, p) => parseFloat(getComputedStyle(e)[p])", prop)
        report(abs(actual - expected) <= 0.5, f"{selector} の {prop}", f"{actual:.1f}px（設計 {expected:.1f}px）")

    check_parts(page, tokens, "light")
    open_page(DNS, "dark")
    check_parts(page, tokens, "dark")
    open_page(DNS, "light")

    for font in tokens["fonts"].values():
        loaded = page.evaluate("f => [...document.fonts].some(x => x.family.includes(f) && x.status === 'loaded')", font)
        report(loaded, f"同梱の書体 {font} の読み込み")

    commands = ["dig +trace example.com", "docker run --rm \\\n  --name resolver \\\n  alpine nslookup example.com"]
    for i, command in enumerate(commands):
        block = page.locator("div.sourceCode:has(> pre.bash)").nth(i)
        block.hover()
        page.locator(".code-copy-outer-scaffold:has(pre.bash) > .code-copy-button").nth(i).click()
        page.wait_for_timeout(200)
        copied = page.evaluate("navigator.clipboard.readText()")
        report(copied.strip() == command, f"コマンド{i + 1}のコピー", repr(copied))
    report(page.locator("pre.output .code-copy-button").count() == 0, "出力にコピーのボタンがない")

    numbers = page.evaluate(
        "[...document.querySelectorAll('#quarto-sidebar .sidebar-item .menu-text')]"
        ".map(e => getComputedStyle(e, '::before').content !== 'none')"
    )
    report(numbers == [False, True, True, True, True, True, True, False], "サイドバーの番号の有無", str(numbers))
    report(not external, "外部への通信がない", " ".join(sorted(external)))
    context.close()
    server.shutdown()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, help="ビルド結果と画像の置き場所（なければ一時フォルダ）")
    out = parser.parse_args().out or Path(tempfile.mkdtemp(prefix="kit-check-"))
    out = out.resolve()
    if out.exists() and any(out.iterdir()):
        sys.exit(f"空のフォルダを指定してください: {out}")
    out.mkdir(parents=True, exist_ok=True)

    options = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))["baseColorOptions"]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for color in options:
            check_color(browser, color, out)
        browser.close()
    print(f"\n画像: {out}")
    if failures:
        sys.exit(f"{len(failures)}件の不合格があります")
    print("すべて合格しました")


if __name__ == "__main__":
    main()

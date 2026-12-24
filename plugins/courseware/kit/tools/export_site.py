"""教材を、Claudeのアーティファクトとして出せる形に書き出す。

preview は、今の作業中の内容を書き出す。計画の一覧ページも入れる。
share は、main に入っている完成した内容だけを書き出す。作業中の変更は入らない。

書き出した先は _export/<種類>/（Gitに入れない）。最後の行に、送るファイルの一覧を JSON で出す。

使い方: python _kit/tools/export_site.py preview|share（教材リポジトリのルートで実行）
"""

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / "_export"
FONT_DIR = Path("/usr/local/share/fonts/courseware")  # setup_env.py が入れる場所
FONTS = [("Noto Sans JP", "NotoSansJP"), ("Roboto Mono", "RobotoMono")]
WEIGHTS = [(400, "Regular"), (700, "Bold")]
MAX_FILES, MAX_TOTAL, MAX_FILE = 256, 64 * 2**20, 32 * 2**20  # 1回に送れる量
TEXT = {".html", ".css", ".js", ".json"}
# 用語のリンクを押したページを、用語集に伝える（_kit/theme/glossary.html が読む）
REMEMBER = """<script>
document.addEventListener('click', function (event) {
  if (!event.target.closest('a.term')) return;
  try { sessionStorage.setItem('courseware-term-from', location.href.split('#')[0]); } catch (error) { /* 保存できない画面 */ }
}, true);
</script>
"""
PLAN_LINK = '<p><a href="plan.html">計画の一覧を見る</a>（確認用のページにだけ出ます）</p>\n'


def run(*command, cwd=ROOT):
    result = subprocess.run([str(c) for c in command], cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"{' '.join(map(str, command))} に失敗しました\n{(result.stderr or result.stdout).strip()[-2000:]}")
    return result.stdout.strip()


def unfinished(root):
    """完成していないユニットを返す。"""
    units = sorted(root.glob("lecture/*/_unit.yml"))
    return [u.parent.name for u in units if not re.search(r"^stage:\s*done\s*$", u.read_text(encoding="utf-8"), re.M)]


def build(kind, target):
    """ビルドして target に写す。share は、main の内容だけを別の場所に取り出してビルドする。"""
    if kind == "preview":
        run("quarto", "render")
        shutil.copytree(ROOT / "_site", target)
        return
    run("git", "fetch", "-q", "origin", "main")
    with tempfile.TemporaryDirectory() as temp:
        tree = Path(temp) / "main"
        run("git", "worktree", "add", "-q", "--detach", tree, "origin/main")
        try:
            if left := unfinished(tree):
                sys.exit(f"main に、完成していないユニットがあります：{'、'.join(left)}")
            if not any(tree.glob("lecture/*/index.qmd")):
                sys.exit("main に、完成したユニットがまだありません")
            run("quarto", "render", cwd=tree)
            shutil.copytree(tree / "_site", target)
        finally:
            run("git", "worktree", "remove", "--force", tree)


def subset_fonts(target):
    """書体を、教材で使う文字だけの4つのファイルにする。"""
    from fontTools import subset
    from fontTools.ttLib import TTFont

    folder = target / "_kit/theme/fonts"
    shutil.rmtree(folder / "files", ignore_errors=True)
    letters = set(map(chr, range(32, 127)))
    for path in target.rglob("*"):
        if path.suffix in (".html", ".json"):
            letters |= set(html.unescape(path.read_text(encoding="utf-8")))
    rules = []
    for family, base in FONTS:
        for weight, name in WEIGHTS:
            font = TTFont(FONT_DIR / f"{base}-{name}.ttf", recalcTimestamp=False)
            options = subset.Options(flavor="woff2", layout_features=["*"])
            subsetter = subset.Subsetter(options)
            subsetter.populate(text="".join(sorted(letters)))
            subsetter.subset(font)
            font.flavor = "woff2"
            font.save(folder / f"{base}-{weight}.woff2")
            rules.append(f"@font-face {{ font-family: '{family}'; font-weight: {weight}; font-display: swap; "
                         f"src: url({base}-{weight}.woff2) format('woff2'); }}\n")
    (folder / "fonts.css").write_text("".join(rules), encoding="utf-8")


def adapt(kind, target):
    """共有画面の決まりに合わせる。"""
    if kind == "share":
        (target / "plan.html").unlink(missing_ok=True)
    index = target / "index.html"
    text = index.read_text(encoding="utf-8")
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    about = f"学習教材「{title[1].strip()}」のサイト。{'作成中の内容と計画を確かめるためのページ。' if kind == 'preview' else '完成したページを読める。'}"
    text = text.replace(title[0], f'{title[0]}\n<meta name="claude:search" content="{about}">', 1)
    if kind == "preview" and (target / "plan.html").is_file():
        text = text.replace("</main>", f"{PLAN_LINK}</main>", 1)
    index.write_text(text, encoding="utf-8")
    pages = {p: p.read_text(encoding="utf-8") for p in target.rglob("*.html")}
    # 使っていない部品を除く。計画の図は Mermaid、数式は KaTeX で描く
    if not any("quarto-diagram/" in text for text in pages.values()):
        shutil.rmtree(target / "site_libs/quarto-diagram", ignore_errors=True)
    if not any('class="math' in text for text in pages.values()):
        shutil.rmtree(target / "_kit/theme/katex", ignore_errors=True)
    for path, text in pages.items():
        if path.name != "glossary.html" and "</body>" in text:
            head, tail = text.rsplit("</body>", 1)
            path.write_text(f"{head}{REMEMBER}</body>{tail}", encoding="utf-8")
    subset_fonts(target)

    # _ で始まるパスは置けない
    (target / "_kit").rename(target / "kit")
    for path in target.rglob("*"):
        if path.suffix in TEXT and path.is_file():
            text = path.read_text(encoding="utf-8")
            new = re.sub(r"(?<![\w-])_kit/", "kit/", text)
            if new != text:
                path.write_text(new, encoding="utf-8")
    bad = [str(p.relative_to(target)) for p in target.rglob("*") if p.name.startswith(("_", "."))]
    if bad:
        sys.exit(f"_ か . で始まるため、送れないファイルがあります：{'、'.join(bad)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["preview", "share"])
    kind = parser.parse_args().kind
    if not (ROOT / "_plan/course.yml").is_file():
        sys.exit("教材リポジトリのルートで実行してください")
    target = OUT / kind
    shutil.rmtree(target, ignore_errors=True)
    OUT.mkdir(exist_ok=True)
    try:
        build(kind, target)
        adapt(kind, target)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)  # 途中のものを送らせない
        raise
    files = sorted(p for p in target.rglob("*") if p.is_file())
    sizes = {p: p.stat().st_size for p in files}
    if len(files) > MAX_FILES or sum(sizes.values()) > MAX_TOTAL or max(sizes.values()) > MAX_FILE:
        print("注意: 1回に送れる量（256ファイル、合計64MB、1ファイル32MB）を超えています")
    print(f"書き出しました: {target}（{len(files)}ファイル、{sum(sizes.values()) / 1e6:.1f}MB）")
    listing = [{"as": p.relative_to(target).as_posix(), "path": str(p)} for p in files]
    print(json.dumps(listing, ensure_ascii=False))


if __name__ == "__main__":
    main()

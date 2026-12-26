"""教材をビルドし、リンク、用語集、ページの形、画面の表示を調べる。

「必ず直す」が1つでもあれば終了コード1、「確かめる」だけなら0で終わる。

使い方: python _kit/tools/check_pages.py [--external]（教材リポジトリのルートで実行）
--external を付けると、外部のサイトへのリンクが開けるかも調べる（通信する）。
"""

import argparse
import functools
import http.server
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_source import blocks, pages, read  # noqa: E402

WIDTHS = (390, 760, 1280)
FIRST_PARTS = ["TL;DR", "全体像"]
LAST_PARTS = ["確認問題", "出典"]
FINISHED = ("review", "done")
# ひな形に書いてある仮の文
PLACEHOLDERS = [
    "（ページの要点を、1項目に1文で言い切る）",
    "（ページ全体の見取り図を、図か短い文章で書く）",
    "（節の見出し）",
    "（最初の1〜2文で結論を書き、続けて理由や仕組みを説明する）",
    "（理解を確かめる問い）",
    "（解答）",
    "（タイトル）",
    "（表紙に載せる1行の説明）",
    "（この教材で学ぶことと、読むのに必要な知識を1〜2文で書く）",
    "（章どうしのつながりを、図か短い文章で書く）",
]
LINK = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^()\s]*(?:\([^()]*\)[^()\s]*)*)(?:\s+\"[^\"]*\")?\)(\{[^}]*\})?")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


class Ids(HTMLParser):
    """ビルドしたページから id を集める。"""

    def __init__(self, path):
        super().__init__()
        self.found = set()
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        self.found.update(value for key, value in attrs if key == "id" and value)


class Checker:
    def __init__(self, root):
        self.root = root
        self.site = root / "_site"
        self.must, self.look = [], []
        self.external = {}  # URL: 書いてある場所
        self.ids = {}

    def add(self, group, path, line, message):
        place = path.relative_to(self.root)
        group.append(f"{place}:{line}: {message}" if line else f"{place}: {message}")

    def build(self):
        result = subprocess.run(["quarto", "render"], cwd=self.root, capture_output=True, text=True)
        log = ANSI.sub("", result.stdout + result.stderr)
        if result.returncode:
            sys.exit(f"必ず直すところ\n- ビルドに失敗しました\n{log.strip()}")
        self.must += [f"ビルドの警告: {line.strip()}" for line in log.splitlines()
                      if "WARN" in line and "Unable to resolve link target" not in line]  # ないページは links で調べる

    def page_ids(self, source):
        """原稿に対応するページの id の一覧。ページにならない原稿なら None。"""
        page = self.site / source.relative_to(self.root).with_suffix(".html")
        if page not in self.ids:
            self.ids[page] = Ids(page).found if page.is_file() else None
        return self.ids[page]

    def links(self, path):
        glossary, used = self.root / "glossary.qmd", {}
        for line, text in enumerate(read(path), 1):
            for image, _, target, attributes in LINK.findall(re.sub(r"`[^`]*`", "", text)):
                if re.match(r"(https?:)?//", target):
                    self.external.setdefault(target, (path, line))
                    continue
                if re.match(r"[a-z]+:", target):
                    continue
                parts = urlsplit(target)
                name, anchor = unquote(parts.path), unquote(parts.fragment)
                file = path if not name else self.root / name.lstrip("/") if name.startswith("/") else path.parent / name
                file = file.resolve()
                if not target or not file.is_file() or not file.is_relative_to(self.root):
                    self.add(self.must, path, line, f"{'画像' if image else 'リンク先'}「{target}」がありません")
                    continue
                if file.suffix == ".qmd":
                    ids = self.page_ids(file)
                    if ids is None:
                        self.add(self.must, path, line, f"リンク先「{target}」は、ページになりません")
                    elif file == glossary and anchor and anchor not in ids:
                        self.add(self.must, path, line, f"用語「{anchor}」が用語集にありません。glossary.qmd に足してください")
                    elif anchor and anchor not in ids:
                        self.add(self.must, path, line, f"リンク先「{target}」の見出しがありません")
                if ".term" in attributes:
                    if file != glossary or not anchor:
                        self.add(self.must, path, line, "用語のリンク（.term）は、用語集の見出しに向けてください")
                    elif anchor in used:
                        self.add(self.look, path, line, f"用語「{anchor}」は{used[anchor]}行目でリンク済みです。リンクは最初の1回だけにする")
                    used.setdefault(anchor, line)
        return set(used)

    def glossary(self, used):
        path = self.root / "glossary.qmd"
        names, ids = {}, {}
        for block in blocks(path):
            if block.kind != "heading" or block.level != 2:
                continue
            name = re.search(r"#([\w-]+)", block.attributes)
            if not name:
                self.add(self.must, path, block.line, f"用語「{block.text}」に英語の名前がありません（例：{{#dns}}）")
            for value, seen in ((block.text, names), (name and name[1], ids)):
                if value and value in seen:
                    self.add(self.must, path, block.line, f"「{value}」は{seen[value]}行目にもあります")
                elif value:
                    seen[value] = block.line
        for name, line in ids.items():
            if name not in used:
                self.add(self.look, path, line, f"用語「{name}」は、どのページからもリンクされていません")

    def form(self, path, stage):
        """ページの部分の順、残ったひな形の文、使わない書き方を調べる。"""
        text = path.read_text(encoding="utf-8")
        lines, body = text.splitlines(), read(path)
        if stage in FINISHED:
            for number, line in enumerate(lines, 1):
                for words in PLACEHOLDERS:
                    if words in line:
                        self.add(self.must, path, number, f"ひな形の文「{words}」が残っています")
        callout = False
        for number, line in enumerate(body, 1):
            if re.search(r"<style|\bstyle\s*=", re.sub(r"`[^`]*`", "", line)):
                self.add(self.must, path, number, "ページに見た目の指定（style）があります。テーマに任せてください")
            if kind := re.search(r"\.callout-(\w+)", line):
                if kind[1] != "note":
                    self.add(self.must, path, number, f"囲み「{kind[0]}」は使いません。補足（.callout-note）にするか、本文に書いてください")
                callout = kind[1] == "note"
            elif callout and line.strip():
                if not re.match(r"##\s+補足\s*$", line):
                    self.add(self.must, path, number, "囲みの見出しは「## 補足」にしてください")
                callout = False
        if path.parent.parent == self.root / "lecture":
            self.sources(path, body)
            self.figures(path, body)
        if path.parent.parent != self.root / "lecture" or stage not in FINISHED:
            return
        parts = [b.text for b in blocks(path) if b.kind == "heading" and b.level == 2 and b.text != "補足"]
        for name in FIRST_PARTS + LAST_PARTS:
            if name not in parts:
                self.add(self.must, path, 0, f"「## {name}」がありません")
        if all(name in parts for name in FIRST_PARTS + LAST_PARTS) and (parts[:2], parts[-2:]) != (FIRST_PARTS, LAST_PARTS):
            self.add(self.must, path, 0, "部分の順は、TL;DR、全体像、節、確認問題、出典にしてください")

    def sources(self, path, body):
        """本文の [1] と、出典の欄の行き先（[]{#source-1}）が対応しているかを調べる。"""
        cited, targets, old = {}, {}, []
        for number, line in enumerate(body, 1):
            line = re.sub(r"`[^`]*`", "", line)
            for n in re.findall(r"\]\(#source-(\d+)\)", line):
                cited.setdefault(n, number)
            for n in re.findall(r"\{#source-(\d+)\}", line):
                targets.setdefault(n, number)
            if re.search(r"（出典\d+）", line):
                old.append(number)
        if old:
            self.add(self.look, path, old[0], f"「（出典1）」の書き方が{len(old)}か所あります。[1] と書き、出典の欄へのリンクにしてください"
                     "（例：[[1]](#source-1){.cite}。出典の欄は 1. []{#source-1}[資料名](URL)）")
        for n, number in targets.items():
            if n not in cited:
                self.add(self.look, path, number, f"出典 {n} は、本文から指されていません")

    def figures(self, path, body):
        """図の枠（::: {#fig-f1}）に、ライト用とダーク用の画像と説明があるか、_unit.yml の図と合うかを調べる。"""
        try:
            unit = yaml.safe_load((path.parent / "_unit.yml").read_text(encoding="utf-8")) or {}
            listed = {f.get("id"): f for f in unit.get("figures") or [] if isinstance(f, dict)}
        except (OSError, AttributeError, yaml.YAMLError):
            listed = {}  # 状態ファイルの不備は check_contract.py で調べる
        placed, frame = set(), None
        for number, line in enumerate(body + [""], 1):
            start = re.match(r"\s*:::+\s*\{#fig-([\w-]+)([^}]*)", line)
            if start:
                frame = {"id": start[1], "steps": ".steps" in start[2].split(), "video": ".video" in start[2].split(), "line": number, "images": [], "links": [], "text": []}
                continue
            if frame is None:
                continue
            if re.match(r"\s*:::+\s*$", line) or number > len(body):
                self.figure(path, frame, listed)
                placed.add(frame["id"].upper())
                frame = None
            elif re.search(r"!\[", line):
                frame["images"] += re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)\{([^}]*)\}", line) or [("", "")]
                frame["links"] += re.findall(r"\}\]\(([^)\s]+)\)", line)
            elif line.strip():
                frame["text"].append(line.strip())
        for name, figure in listed.items():
            if figure.get("status") == "approved" and figure.get("type") in ("svg", "js", "manim") and str(name).upper() not in placed:
                self.add(self.must, path, 0, f"承認済みの図 {name} が、ページに置かれていません（::: {{#fig-{str(name).lower()}}}）")

    def figure(self, path, frame, listed):
        name, line = frame["id"].upper(), frame["line"]
        if name not in listed:
            self.add(self.must, path, line, f"図「fig-{frame['id']}」は、_unit.yml の figures にありません。ID は小文字で fig-f1 の形にしてください")
        for mode in ("light", "dark"):
            found = [src for src, attrs in frame["images"] if f".{mode}-content" in attrs]
            if not found:
                self.add(self.must, path, line, f"図 {name} に{'ライト' if mode == 'light' else 'ダーク'}用の画像がありません"
                         f"（![](assets/{name}-{mode}.svg){{.{mode}-content}}）")
            elif not re.search(rf"(^|/){name}-{mode}\.(svg|png)$", found[0]):
                self.add(self.must, path, line, f"図 {name} の{mode}用の画像は assets/{name}-{mode}.svg にしてください（今は {found[0]}）")
        pair = [path.parent / src for src, _ in frame["images"] if src]
        if len(pair) == 2 and pair[0] != pair[1] and all(p.is_file() for p in pair) and pair[0].read_bytes() == pair[1].read_bytes():
            self.add(self.must, path, line, f"図 {name} のライト用とダーク用が同じ画像です。pick_figure.py で作り直してください")
        steps = any(p.is_file() and "data-steps=" in p.read_text(encoding="utf-8", errors="ignore") for p in pair)
        if steps and not frame["steps"]:
            self.add(self.must, path, line, f"図 {name} はコマ送りの図です。枠に .steps を付けてください（::: {{#fig-{frame['id']} .steps}}）")
        elif frame["steps"] and not steps:
            self.add(self.must, path, line, f"図 {name} の枠に .steps がありますが、画像がコマ送りの図ではありません（SVGに data-steps がない）")
        elif steps and listed.get(name, {}).get("type") not in (None, "js"):
            self.add(self.must, path, line, f"図 {name} はコマ送りの図です。_unit.yml の type を js にしてください")
        self.video(path, frame, name, listed)
        if not frame["text"]:
            self.add(self.must, path, line, f"図 {name} に説明がありません。画像の下の段落に、図で伝えたいことを1文で書いてください")

    def video(self, path, frame, name, listed):
        """動画の枠に、動画へのリンクと、再生の情報のファイルがあるかを調べる。"""
        line, kind = frame["line"], listed.get(name, {}).get("type")
        if frame["video"] != (kind == "manim") and name in listed:
            self.add(self.must, path, line, f"図 {name} の枠の .video と、_unit.yml の type が合いません。動画なら、枠に .video を付け、type を manim にしてください")
        if not frame["video"]:
            return
        for mode in ("light", "dark"):
            if f"assets/{name}-{mode}.mp4" not in frame["links"]:
                self.add(self.must, path, line, f"動画 {name} の{mode}用の画像を、assets/{name}-{mode}.mp4 へのリンクで包んでください")
        if not (path.parent / f"assets/{name}.json").is_file():
            self.add(self.must, path, line, f"動画 {name} の再生の情報（assets/{name}.json）がありません。pick_figure.py で作り直してください")

    def screens(self, sources):
        from playwright.sync_api import sync_playwright

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=self.site))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as tool:
                browser = tool.chromium.launch()
                for path in sources:
                    self.screen(browser, address, path)
                browser.close()
        finally:
            server.shutdown()

    def screen(self, browser, address, path):
        outside, missing = set(), set()
        written = "\n".join(self.must)  # 画像のリンクとして、もう見つけたもの

        def route(request):
            if request.request.url.startswith((address, "data:", "blob:")):
                request.continue_()
            else:
                outside.add(request.request.url)
                request.abort()

        page = browser.new_page()
        page.route("**/*", route)
        page.on("response", lambda r: missing.add(unquote(urlsplit(r.url).path)) if r.status >= 400 else None)
        page.goto(address + path.relative_to(self.root).with_suffix(".html").as_posix())
        page.evaluate("document.querySelectorAll('details').forEach(e => e.open = true)")
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 900})
            page.wait_for_timeout(200)
            over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if over > 0:
                culprit = page.evaluate("""() => {
                  const limit = document.documentElement.clientWidth;
                  const wide = [...document.querySelectorAll('main *')].filter(e => e.getBoundingClientRect().right > limit + 0.5);
                  const last = wide.filter(e => !wide.some(o => o !== e && e.contains(o)))[0];
                  return last ? (last.textContent.trim() || last.getAttribute('src') || last.tagName).slice(0, 40) : ''; }""")
                self.add(self.must, path, 0, f"幅{width}pxの画面で、横に{over}pxはみ出しています" + (f"（「{culprit}」のあたり）" if culprit else ""))
        for i in range(page.locator("main .steps").count()):
            box = page.locator("main .steps").nth(i)
            following = box.locator('.kit-steps button[aria-label="次へ"]')
            if following.count():
                following.click()
            if not following.count() or not box.locator(".kit-steps-count").inner_text().startswith("2 /"):
                self.add(self.must, path, 0, f"コマ送りの図 {box.get_attribute('id')} が動きません。"
                         "_quarto.yml の include-after-body に _kit/theme/steps.html があるか確かめてください")
            elif not all(box.locator(f".kit-steps-stage img.{mode}-content").count() for mode in ("light", "dark")):
                self.add(self.must, path, 0, f"コマ送りの図 {box.get_attribute('id')} が、ライトかダークのどちらかで表示されません。"
                         "画像を、それぞれ同じ画像へのリンクで包んでください")
        for i in range(page.locator("main .video").count()):
            box = page.locator("main .video").nth(i)
            name, problem = box.get_attribute("id"), None
            if not box.locator("video").count():
                problem = "が動きません。_quarto.yml の include-after-body に _kit/theme/video.html があるか確かめてください"
            else:
                state = box.locator("video").evaluate("""async video => {
                  video.scrollIntoView();
                  try { await video.play(); } catch (error) { return 'error'; }
                  await new Promise(done => setTimeout(done, 400));
                  video.pause();
                  return video.currentTime > 0 && video.videoWidth ? 'ok' : 'error'; }""")
                if state != "ok":
                    problem = "を再生できません。pick_figure.py で作り直してください"
                elif not box.locator(".kit-steps-text > p.on, .kit-steps-controls").count():
                    problem = "の場面の説明か、止めるボタンが出ません。_quarto.yml の resources に /lecture/*/assets/* があるか確かめてください"
            if problem:
                self.add(self.must, path, 0, f"動画 {name} {problem}")
        page.close()
        for name in sorted(missing):
            if name != "/favicon.ico" and Path(name).name not in written:
                self.add(self.must, path, 0, f"表示に必要なファイルがありません：{name}")
        for url in sorted(outside):
            self.add(self.must, path, 0, f"表示するときに外部と通信しています：{url}")

    def external_links(self):
        blocked = {}  # 通信の設定で止められたサイト: 書いてある場所
        for url, (path, line) in self.external.items():
            request = urllib.request.Request(url if url.startswith("http") else "https:" + url, headers={"User-Agent": "Mozilla/5.0"})
            try:
                with urllib.request.urlopen(request, timeout=15):
                    pass
            except urllib.error.HTTPError as error:
                self.add(self.look, path, line, f"{url} を開けませんでした（{error.code}）。ブラウザーで確かめてください")
            except (OSError, ValueError) as error:
                reason = str(getattr(error, "reason", error))
                if "Tunnel connection failed" in reason:  # サイトではなく、作業場所の通信の設定が断っている
                    blocked.setdefault(urlsplit(url).netloc, []).append((path, line))
                else:
                    self.add(self.look, path, line, f"{url} を開けませんでした（{reason}）。ブラウザーで確かめてください")
        if blocked:
            path, line = next(iter(blocked.values()))[0]
            count = sum(len(places) for places in blocked.values())
            self.add(self.look, path, line, f"通信の設定で確かめられないリンクが{count}件あります（{'、'.join(sorted(blocked))}）。リンク切れとは限りません。Webを読む道具かブラウザーで確かめてください")

    def stage(self, path):
        try:
            data = yaml.safe_load((path.parent / "_unit.yml").read_text(encoding="utf-8"))
            return data.get("stage", "")
        except (OSError, AttributeError, yaml.YAMLError):
            return ""  # 状態ファイルの不備は check_contract.py で調べる

    def run(self, external):
        self.build()
        sources = pages(self.root)
        stages = {path: self.stage(path) for path in sources if path.parent != self.root}
        finished = any(stage in FINISHED for stage in stages.values())
        used = set()
        for path in sources:
            used |= self.links(path)
            self.form(path, stages.get(path, "done" if finished else ""))
        self.glossary(used)
        self.screens(sources)
        if external:
            self.external_links()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--external", action="store_true")
    checker = Checker(Path.cwd().resolve())
    checker.run(parser.parse_args().external)
    for title, items in (("必ず直すところ", checker.must), ("確かめるところ", checker.look)):
        if items:
            print(title + "\n" + "\n".join(f"- {item}" for item in items))
    if not checker.must and not checker.look:
        print("ビルド、リンク、用語集、ページの形、画面に問題はありません")
    sys.exit(bool(checker.must))


if __name__ == "__main__":
    main()

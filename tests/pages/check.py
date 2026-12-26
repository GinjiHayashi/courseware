"""check_pages.py と check_text.py が、わざと入れた不備を見つけ、正しいページでは何も言わないかを確かめる。

使い方: python tests/pages/check.py
"""

import functools
import http.server
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest.mock
import urllib.error
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
sys.path.insert(0, str(PLUGIN / "kit/tools"))
import check_pages  # noqa: E402
import check_text  # noqa: E402

PAGE = "lecture/01-dns/index.qmd"
GLOSSARY = "glossary.qmd"
COVER = "index.qmd"
UNITS_TEXT = """\
| 章 | 説明 |
| --- | --- |
| 名前解決 | 名前を学びます。 |

| ID | タイトル | 章 | 狙い | 概念 | 素材 | 優先度 |
| --- | --- | --- | --- | --- | --- | --- |
| 01-dns | DNSの名前解決 | 名前解決 | 流れがわかる | — | — | 高 |
"""
PAGE_TEXT = """\
---
title: "DNSの名前解決"
description: "名前からIPアドレスを調べる流れを学びます。"
---

## TL;DR

- DNSは、**名前をIPアドレスに変える**仕組みです。

## 全体像

はじめに問い合わせの流れを見て、次に[確かめ方](#確かめ方)を学びます。

## 問い合わせの流れ

[DNS](/glossary.qmd#dns){.term}は、ルートから順に問い合わせます[[1]](#source-1){.cite}。詳しくは[表紙](/index.qmd)に戻って確かめます。
外側の説明は（かっこの中の文です。）のように書きます。

1. ルートに尋ねる
2. `com` に尋ねる

@fig-f1 のとおり、答えは順にたどって見つかります。

::: {#fig-f1}
[![](assets/F1-light.svg){.light-content}](assets/F1-light.svg)
[![](assets/F1-dark.svg){.dark-content}](assets/F1-dark.svg)

名前は、ルートから順に尋ねて調べる
:::

| 種類 | 例 |
| --- | --- |
| ルート | `a.root-servers.net` → 応答 |

::: {.callout-note appearance="simple" icon=false}
## 補足
結果は、しばらく保存されます。
:::

$$
L = 1
$$

## 確かめ方

`dig` で確かめます。コードの中の `[例](/none.qmd)` や `を行います` は調べません。

```bash
dig example.com  # [例](/none.qmd) を行います。ことができます。
```

## 確認問題

::: {.quiz}
最初に尋ねるのはどのサーバーですか。

<details>
<summary>解答を見る</summary>

**ルート**です。

</details>
:::

## 出典

1. []{#source-1}[RFC 1034](https://www.rfc-editor.org/rfc/rfc1034)
"""
FIGURE_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="120" viewBox="0 0 320 120"><rect width="320" height="120" fill="{}"/></svg>\n'
GLOSSARY_TERM = "\n## DNS {#dns}\n\n名前をIPアドレスに変える仕組みです。\n"
LONG = "この文は長さを確かめるための文で、" + "とても長い説明が続くので、" * 6 + "読みにくくなります。"

MUST, LOOK = "必ず直すところ", "確かめるところ"
# 名前、扱い、ファイル、置き換える前、置き換えた後、出るはずの知らせ
PAGE_CASES = [
    ("ないページ", MUST, PAGE, "(/index.qmd)", "(/lecture/99-none/index.qmd)", r"index.qmd:16: リンク先「/lecture/99-none/index.qmd」がありません"),
    ("ない見出し", MUST, PAGE, "(#確かめ方)", "(#ない見出し)", r"index.qmd:12: リンク先「#ない見出し」の見出しがありません"),
    ("ない画像", MUST, PAGE, "1. ルートに尋ねる", "![図](assets/none.svg)\n\n1. ルートに尋ねる", r"画像「assets/none.svg」がありません"),
    ("用語集にない用語", MUST, PAGE, "#dns){.term}", "#dnss){.term}", r"index.qmd:16: 用語「dnss」が用語集にありません"),
    ("用語集に向いていない用語", MUST, PAGE, "(/glossary.qmd#dns)", "(/index.qmd)", r"用語のリンク（.term）は、用語集の見出しに"),
    ("2回目の用語リンク", LOOK, PAGE, "`dig` で確かめます。", "[DNS](/glossary.qmd#dns){.term}は `dig` で確かめます。", r"用語「dns」は16行目でリンク済み"),
    ("用語の重複", MUST, GLOSSARY, GLOSSARY_TERM, GLOSSARY_TERM + "\n## DNS {#dns2}\n\n別の説明です。\n", r"「DNS」は\d+行目にもあります"),
    ("英語の名前がない用語", MUST, GLOSSARY, GLOSSARY_TERM, GLOSSARY_TERM + "\n## 権威サーバー\n\n答えるサーバーです。\n", r"用語「権威サーバー」に英語の名前が"),
    ("使われていない用語", LOOK, GLOSSARY, GLOSSARY_TERM, GLOSSARY_TERM + "\n## TTL {#ttl}\n\n保存する秒数です。\n", r"用語「ttl」は、どのページからも"),
    ("部分の不足", MUST, PAGE, "## 全体像\n", "## 見取り図\n", r"「## 全体像」がありません"),
    ("部分の順", MUST, PAGE, "## 出典\n\n1. []{#source-1}[RFC 1034](https://www.rfc-editor.org/rfc/rfc1034)\n", "## 出典\n\n1. []{#source-1}RFC 1034\n\n## 追加の節\n\n説明です。\n", r"部分の順は"),
    ("残ったひな形の文", MUST, PAGE, "最初に尋ねるのはどのサーバーですか。", "（理解を確かめる問い）", r"ひな形の文「（理解を確かめる問い）」"),
    ("残った表紙のひな形の文", MUST, COVER, "見本の説明です。", "（この教材で学ぶことと、読むのに必要な知識を1〜2文で書く）", r"- index.qmd:\d+: ひな形の文"),
    ("決まりにない囲み", MUST, PAGE, ".callout-note", ".callout-warning", r"囲み「.callout-warning」は使いません"),
    ("決まりにない囲みの見出し", MUST, PAGE, "## 補足", "## 注意", r"囲みの見出しは「## 補足」"),
    ("見た目の指定", MUST, PAGE, "1. ルートに尋ねる", '<span style="color: red">赤</span>\n\n1. ルートに尋ねる', r"見た目の指定（style）"),
    ("横のはみ出し", MUST, PAGE, "1. ルートに尋ねる", '<svg width="900" height="10"><text>広い図</text></svg>\n\n1. ルートに尋ねる', r"幅390pxの画面で、横に\d+pxはみ出して"),
    ("HTMLで書いた、ない画像", MUST, PAGE, "1. ルートに尋ねる", '<img src="none.png" alt="ない画像">\n\n1. ルートに尋ねる', r"表示に必要なファイルがありません：/lecture/01-dns/none.png"),
    ("外部との通信", MUST, PAGE, "1. ルートに尋ねる", '<img src="https://example.com/a.png" alt="外部の画像">\n\n1. ルートに尋ねる', r"外部と通信しています：https://example.com/a.png"),
    ("出典の行き先がない", MUST, PAGE, "[[1]](#source-1)", "[[2]](#source-2)", r"リンク先「#source-2」の見出しがありません"),
    ("本文から指されていない出典", LOOK, PAGE, "[[1]](#source-1){.cite}", "", r"出典 1 は、本文から指されていません"),
    ("古い出典の書き方", LOOK, PAGE, "[[1]](#source-1){.cite}", "（出典1）", r"「（出典1）」の書き方が1か所あります"),
    ("ダーク用の画像がない図", MUST, PAGE, "[![](assets/F1-dark.svg){.dark-content}](assets/F1-dark.svg)\n", "", r"図 F1 にダーク用の画像がありません"),
    ("説明がない図", MUST, PAGE, "名前は、ルートから順に尋ねて調べる\n", "", r"図 F1 に説明がありません"),
    ("一覧にない図", MUST, PAGE, "::: {#fig-f1}", "::: {#fig-f9}", r"図「fig-f9」は、_unit.yml の figures にありません"),
    ("置かれていない承認済みの図", MUST, "lecture/01-dns/_unit.yml", "status: approved, section: 問い合わせの流れ }", "status: approved, section: 問い合わせの流れ }\n  - { id: F2, type: svg, status: approved, section: 確かめ方 }", r"承認済みの図 F2 が、ページに置かれていません"),
    ("ビルドの警告", MUST, PAGE, "`dig` で確かめます。", "@fig-none のとおりです。`dig` で確かめます。", r"ビルドの警告: .*fig-none"),
    ("ビルドの失敗", MUST, PAGE, 'title: "DNSの名前解決"', 'title: "DNSの名前解決', r"ビルドに失敗しました"),
]
TEXT_CASES = [
    ("長い文", LONG, r"1文が\d+文字あります"),
    ("文体の混在", "DNSは名前を変える仕組みである。", "です・ます調ではない"),
    ("文全体の太字", "**ルートから順に尋ねます。**", "文全体が太字"),
    ("できる、の言い回し", "名前を調べることができます。", "ことができ"),
    ("行う、の言い回し", "問い合わせを行います。", "を行い"),
    ("翻訳調", "キャッシュは高速化を可能にします。", "を可能に"),
    ("大げさな言葉", "DNSは非常に重要です。", "非常に"),
    ("前置き", "ここでは流れを見ていきましょう。", "見ていきましょう"),
    ("呼びかけ", "この順番を覚えておきましょう。", "覚えておきましょう"),
    ("否定からの言い換え", "DNSは単なる表ではなく、仕組みです。", "単なる表ではなく"),
    ("文中の矢印", "名前→番号の順に調べます。", "記号を言葉にする"),
]
failures = []


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}  {detail}".rstrip())
    if not ok:
        failures.append(label)



def run(work, script, *args):
    result = subprocess.run([sys.executable, f"_kit/tools/{script}", *args], cwd=work, capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def pages(work, *args):
    return run(work, "check_pages.py", *args)


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{path.name} に「{old}」が1つだけあるはずです"
    path.write_text(text.replace(old, new), encoding="utf-8")


def group(log, title):
    """知らせのうち、title の見出しの下だけを返す。"""
    match = re.search(rf"^{title}$\n(.*?)(?=^(?:{MUST}|{LOOK})$|\Z)", log, re.M | re.S)
    return match[1] if match else ""


def assemble(work):
    shutil.copytree(PLUGIN / "templates/site", work)
    shutil.copytree(PLUGIN / "kit", work / "_kit", ignore=shutil.ignore_patterns("__pycache__"))


def add_unit(work):
    (work / "_plan/units.md").write_text(UNITS_TEXT, encoding="utf-8")
    result = subprocess.run([sys.executable, str(PLUGIN / "skills/new/scripts/start_unit.py"), "01-dns"], cwd=work, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def finish_unit(work):
    (work / PAGE).write_text(PAGE_TEXT, encoding="utf-8")
    replace(work / "lecture/01-dns/_unit.yml", "stage: outline", "stage: review")
    replace(work / "lecture/01-dns/_unit.yml", "figures: []", "figures:\n  - { id: F1, type: svg, status: approved, section: 問い合わせの流れ }")
    (work / "lecture/01-dns/assets").mkdir(exist_ok=True)
    for mode, color in (("light", "#ffffff"), ("dark", "#1b1f24")):
        (work / f"lecture/01-dns/assets/F1-{mode}.svg").write_text(FIGURE_SVG.format(color), encoding="utf-8")
    with (work / GLOSSARY).open("a", encoding="utf-8") as file:
        file.write(GLOSSARY_TERM)
    cover = work / COVER
    text = cover.read_text(encoding="utf-8")
    text = text.replace("（この教材で学ぶことと、読むのに必要な知識を1〜2文で書く）", "見本の説明です。")
    cover.write_text(text.replace("（章どうしのつながりを、図か短い文章で書く）", "見本の全体像です。"), encoding="utf-8")


def check_good(tmp):
    print("\n何も言わない")
    for label, steps in (("ひな形だけの教材", []), ("作り始めたユニット", [add_unit]), ("完成したユニット", [add_unit, finish_unit])):
        work = tmp / label
        assemble(work)
        for step in steps:
            step(work)
        code, log = pages(work)
        report(code == 0 and "問題はありません" in log, f"{label}：ページ", "" if "問題はありません" in log else log)
        code, log = run(work, "check_text.py")
        report(code == 0 and "確かめるところはありません" in log, f"{label}：文章", "" if "確かめるところはありません" in log else log)
    return work


def check_bad_pages(base, tmp):
    print("\nページの不備を見つける")
    for i, (label, title, file, old, new, message) in enumerate(PAGE_CASES):
        work = tmp / f"bad{i}"
        shutil.copytree(base, work, ignore=shutil.ignore_patterns("_site", ".quarto"))
        replace(work / file, old, new)
        code, log = pages(work)
        found = re.search(rf"^.*(?:{message}).*$", group(log, title), re.M)
        report(bool(found) and code == (1 if title == MUST else 0) and "Traceback" not in log, label, found[0] if found else log)


def check_same_figure(base, tmp):
    print("\nライト用とダーク用が同じ図を見つける")
    work = tmp / "same-figure"
    shutil.copytree(base, work, ignore=shutil.ignore_patterns("_site", ".quarto"))
    assets = work / "lecture/01-dns/assets"
    shutil.copyfile(assets / "F1-light.svg", assets / "F1-dark.svg")
    code, log = pages(work)
    report(code == 1 and "図 F1 のライト用とダーク用が同じ画像です" in group(log, MUST), "同じ画像の図", log if code != 1 else "")


def check_steps(base, tmp):
    print("\nコマ送りの図")
    work = tmp / "steps"
    shutil.copytree(base, work, ignore=shutil.ignore_patterns("_site", ".quarto"))
    for mode, color in (("light", "#ffffff"), ("dark", "#1b1f24")):
        svg = FIGURE_SVG.format(color).replace("<svg ", """<svg data-steps='["1つ目", "2つ目"]' """)
        svg = svg.replace("</svg>", '<circle data-step="2" cx="60" cy="60" r="20" fill="#0047ab"/></svg>')
        (work / f"lecture/01-dns/assets/F1-{mode}.svg").write_text(svg, encoding="utf-8")
    code, log = pages(work)
    must = group(log, MUST)
    report(code == 1 and "枠に .steps を付けてください" in must and "type を js" not in must, "枠に .steps がない", log)
    replace(work / PAGE, "::: {#fig-f1}", "::: {#fig-f1 .steps}")
    code, log = pages(work)
    report(code == 1 and "type を js にしてください" in group(log, MUST), "_unit.yml の種類が違う", log)
    replace(work / "lecture/01-dns/_unit.yml", "type: svg, status: approved", "type: js, status: approved")
    code, log = pages(work)
    report(code == 0 and "問題はありません" in log, "正しく置いたコマ送りの図は、操作でき、何も言わない", log)
    linked = "[![](assets/F1-{0}.svg){{.{0}-content}}](assets/F1-{0}.svg)"
    for mode in ("light", "dark"):
        replace(work / PAGE, linked.format(mode), f"![](assets/F1-{mode}.svg){{.{mode}-content}}")
    code, log = pages(work)
    report(code == 1 and "どちらかで表示されません" in group(log, MUST), "リンクで包まず、片方の画像が消える", log)
    replace(work / "_quarto.yml", "    include-after-body: [_kit/theme/steps.html, _kit/theme/video.html]\n", "")
    code, log = pages(work)
    report(code == 1 and "fig-f1 が動きません" in group(log, MUST), "部品を読み込んでいない", log)


def check_video(base, tmp):
    print("\n動画")
    work = tmp / "video"
    shutil.copytree(base, work, ignore=shutil.ignore_patterns("_site", ".quarto"))
    assets = work / "lecture/01-dns/assets"
    for mode, color in (("light", "white"), ("dark", "black")):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={color}:s=640x360:d=2", "-pix_fmt", "yuv420p", assets / f"F1-{mode}.mp4"], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-i", assets / f"F1-{mode}.mp4", "-frames:v", "1", assets / f"F1-{mode}.png"], check=True)
        replace(work / PAGE, "[![](assets/F1-{0}.svg){{.{0}-content}}](assets/F1-{0}.svg)".format(mode),
                "[![動画](assets/F1-{0}.png){{.{0}-content}}](assets/F1-{0}.mp4)".format(mode))
    replace(work / PAGE, "::: {#fig-f1}", "::: {#fig-f1 .video}")
    code, log = pages(work)
    must = group(log, MUST)
    report(code == 1 and "type を manim に" in must and "assets/F1.json）がありません" in must, "種類の違いと、再生の情報がないこと", log)
    replace(work / "lecture/01-dns/_unit.yml", "type: svg, status: approved", "type: manim, status: approved")
    (assets / "F1.json").write_text('{"duration": 2, "scenes": [{"time": 0, "text": "1つ目"}, {"time": 1, "text": "2つ目"}]}', encoding="utf-8")
    code, log = pages(work)
    report(code == 0 and "問題はありません" in log, "正しく置いた動画は、再生でき、何も言わない", log)
    (assets / "F1.json").write_text('{"duration": 2, "loop": true, "scenes": []}', encoding="utf-8")
    code, log = pages(work)
    report(code == 0 and "問題はありません" in log, "動きだけの動画も、何も言わない", log)
    motion(work / "_site")
    (assets / "F1-light.mp4").write_bytes(b"broken")
    code, log = pages(work)
    report(code == 1 and "fig-f1 を再生できません" in group(log, MUST), "壊れた動画", log)


def motion(site):
    """動きだけの動画が、画面に入ると始まり、止めるボタンで止まることを確かめる。"""
    from playwright.sync_api import sync_playwright

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=site))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as tool:
        browser = tool.chromium.launch()
        for reduced in (False, True):
            page = browser.new_page(reduced_motion="reduce" if reduced else "no-preference")
            page.goto(f"http://127.0.0.1:{server.server_port}/lecture/01-dns/index.html")
            video = page.locator("#fig-f1 video")
            video.scroll_into_view_if_needed()
            page.wait_for_timeout(700)
            paused = video.evaluate("v => v.paused")
            if reduced:
                report(paused, "動きを減らす設定では、自動で始まらない")
                continue
            report(not paused and video.evaluate("v => v.loop && !v.controls"), "画面に入ると、自動で始まって繰り返す")
            page.click('#fig-f1 button[aria-label="一時停止"]')
            page.evaluate("scrollTo(0, 0)")
            video.scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            report(video.evaluate("v => v.paused"), "止めたあとは、画面に入り直しても始まらない")
        browser.close()
    server.shutdown()


def check_external(base, tmp):
    """手元のサーバーで、開けるURLと開けないURLを試す。"""
    print("\n外部のサイトへのリンク")

    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path == "/ok" else 404)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    work = tmp / "external"
    shutil.copytree(base, work, ignore=shutil.ignore_patterns("_site", ".quarto"))
    replace(work / PAGE, "1. []{#source-1}[RFC 1034](https://www.rfc-editor.org/rfc/rfc1034)", f"1. []{{#source-1}}[ある]({address}/ok)\n2. [ない]({address}/none)")
    code, log = pages(work)
    report(code == 0 and "開けませんでした" not in log, "付けないときは調べない")
    code, log = pages(work, "--external")
    look = group(log, LOOK)
    report(code == 0 and f"{address}/none を開けませんでした（404）" in look and f"{address}/ok" not in look, "開けないものだけを示す", look.strip())
    server.shutdown()

    checker = check_pages.Checker(work)  # 作業場所の通信の設定が、接続を断った場合
    checker.external = {"https://a.example/1": (work / PAGE, 3), "https://a.example/2": (work / PAGE, 4), "https://b.example/": (work / PAGE, 5)}
    refused = urllib.error.URLError(OSError("Tunnel connection failed: 403 Forbidden"))
    with unittest.mock.patch("urllib.request.urlopen", side_effect=refused):
        checker.external_links()
    report(len(checker.look) == 1 and "3件あります（a.example、b.example）" in checker.look[0], "通信の設定で確かめられないリンクは、1件にまとめる", str(checker.look))


def check_bad_text(tmp):
    print("\n文章の不備を見つける")
    file = tmp / "text.qmd"
    for label, text, message in TEXT_CASES:
        file.write_text(f"## 見出し\n\n前の文です。\n{text}\n", encoding="utf-8")
        found = check_text.check(file)
        report(len(found) == 1 and found[0][0] == 4 and re.search(message, found[0][1]), label, str(found))
    file.write_text("## 見出し\n\n" + f"[![{'あ' * 60}](a.png){{.light-content}}](a.mp4)\n[![{'あ' * 60}](b.png){{.dark-content}}](b.mp4)\n", encoding="utf-8")
    report(not check_text.check(file), "画像の説明は、文として調べない", check_text.check(file))
    for title in ("DNSとは", "なぜ必要か", "何が起きる？"):
        file.write_text(f"## {title}\n", encoding="utf-8")
        report([x[0] for x in check_text.check(file)] == [1], f"疑問形の見出し「{title}」")
    file.write_text("## 見出し\n\n" + "あ" * 78 + "す。\n", encoding="utf-8")
    report(not any("文字あります" in x[1] for x in check_text.check(file)), "ちょうど80文字の文は指摘しない")

    page = tmp / "lecture/01-dns/index.qmd"  # 太字の割合は、ユニットのページだけで調べる
    page.parent.mkdir(parents=True)
    rest = "この文は説明を続けます。" * 16
    for label, bold, message in [("太字のない節", "名前から調べます。", r"太字が文章の0%"),
                                 ("太字が多すぎる節", f"**{'調' * 90}**ます。", r"太字が文章の3\d%"),
                                 ("目安に収まる節", f"**{'調' * 40}**ます。", None)]:
        page.write_text(f"## TL;DR\n\n- {rest}\n\n## 節\n\n{bold}{rest}\n\n## 確認問題\n\n{rest}\n", encoding="utf-8")
        found = [x for x in check_text.check(page) if "太字" in x[1]]
        report(len(found) == 1 and re.search(message, found[0][1]) if message else not found, label, str(found))
    page.write_text("## TL;DR\n\n- **要点**です。\n\n## 節\n\nホストで**ポートを公開**します。\n\n| **表** |\n| --- |\n", encoding="utf-8")
    a, b, c = "名前を調べます。", "番地を返します。", "通信を始めます。"
    for label, text, line in [("同じ文末が3つ続く", f"前の文です。{a}\n{b}{c}", 3), ("段落をまたいで続く", f"{a}{b}\n\n{c}", 3),
                              ("2つまで", f"{a}{b}名前の仕組みです。{c}", None), ("コードで区切る", f"{a}{b}\n\n```bash\nls\n```\n\n{c}", None),
                              ("箇条書きは数えない", f"- {a}\n- {b}\n- {c}", None), ("見出しで区切る", f"{a}{b}\n\n### 次\n\n{c}", None)]:
        file.write_text(f"## 見出し\n\n{text}\n", encoding="utf-8")
        found = [x[0] for x in check_text.check(file) if "続いています" in x[1]]
        report(found == ([line] if line else []), f"文末：{label}", str(found))
    report([(x[1], x[3]) for x in check_text.sections(page)] == [("節", ["ポートを公開"])], "太字の抜き出しは、解説の節の文章だけ")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        base = check_good(tmp)
        check_bad_pages(base, tmp)
        check_same_figure(base, tmp)
        check_steps(base, tmp)
        check_video(base, tmp)
        check_external(base, tmp)
        check_bad_text(tmp)

    print("\nひな形、説明との一致")
    texts = "".join((PLUGIN / "templates" / name).read_text(encoding="utf-8") for name in ("site/index.qmd", "unit/index.qmd"))
    written = set(re.findall(r"（[^（）]{2,}）", texts))
    report(written == set(check_pages.PLACEHOLDERS), "ひな形の仮の文", str(written ^ set(check_pages.PLACEHOLDERS)))
    guide = (PLUGIN / "skills/writing/references/japanese.md").read_text(encoding="utf-8")
    report(f"{check_text.MAX_LENGTH}文字" in guide, "1文の長さの目安")

    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

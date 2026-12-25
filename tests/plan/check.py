"""build_plan.py が、計画の表から一覧ページを作るかを確かめる。

計画ができる途中の3つの状態と、できあがった計画で、ページの中身とビルドを調べる。
使い方: python tests/plan/check.py
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"

MATERIALS = """\
| ID | 素材 | 出どころ | 扱い |
| --- | --- | --- | --- |
| M1 | IPの役割 | ip.md「IPの役割」 | 必ず入れる |
| M2 | アドレスの長さ | ip.md「長さ」 | 任意 |
| M3 | ポート番号 | tcp.md「ポート番号」 | 必ず入れる |
| M4 | 使わない話 | tcp.md「歴史」 | 入れない |
| M5 | 割り当て忘れ | tcp.md「UDP」 | 任意 |
"""
CONCEPTS = """\
| ID | 概念 | 説明 | 前提 |
| --- | --- | --- | --- |
| C1 | IP | 運ぶ手順 | — |
| C2 | IPアドレス | 番号 | C1 |
| C3 | ポート番号 | サービスの番号 | C2 |
| C4 | ソケット | アドレスとポートの組 | C3 |
| C5 | コネクション | ソケットの組 | C4 |
| C6 | TCP | 信頼性のある通信 | C5 |
"""
UNITS = """\
## 章

| 章 | 説明 |
| --- | --- |
| IPとアドレス | IPを学びます。 |
| TCP | TCPを学びます。 |

## ユニット

| ID | タイトル | 章 | 狙い | 概念 | 素材 | 優先度 |
| --- | --- | --- | --- | --- | --- | --- |
| 01-ip | IPの役割 | IPとアドレス | IPを説明できる | C1、C2 | M1、M2 | 高 |
| 02-port | ポートとソケット | TCP | ポートを見分けられる | C3、C4 | M3 | 中 |
| 03-tcp | TCPのつながり | TCP | TCPを説明できる | C5、C6 | — | 高 |

## 書くこと

### 01-ip

- IPが運ぶもの
- アドレスの読み方

### 02-port

- ポート番号の役割

### 03-tcp

- つながりの始まりと終わり
"""


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail).replace("\n", "\n      ")[:2000])
        report.failed = True


report.failed = False


def build(work):
    result = subprocess.run([sys.executable, "_kit/tools/build_plan.py"], cwd=work, capture_output=True, text=True)
    page = work / "plan.qmd"
    return result.returncode, page.read_text(encoding="utf-8") if page.exists() else result.stderr


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "course"
        shutil.copytree(PLUGIN / "templates/site", work)
        shutil.copytree(PLUGIN / "kit", work / "_kit", ignore=shutil.ignore_patterns("__pycache__"))
        plan = work / "_plan"

        print("\n計画の途中")
        code, page = build(work)
        report(code == 0 and "まだ計画がありません" in page, "計画がないとき")
        (plan / "materials.md").write_text("# 素材の棚卸し\n\n" + MATERIALS, encoding="utf-8")
        code, page = build(work)
        report(code == 0 and "## 素材" in page and "```{mermaid}" not in page, "棚卸しだけのとき、素材の表を出す")
        (plan / "knowledge-map.md").write_text("# 知識マップ\n\n## 概念\n\n" + CONCEPTS, encoding="utf-8")
        code, page = build(work)
        report(page.count("```{mermaid}") == 1 and "## 知識マップ" in page, "知識マップまでのとき、図を1つ出す")

        print("\nできあがった計画")
        (plan / "units.md").write_text("# ユニット一覧\n\n" + UNITS, encoding="utf-8")
        code, page = build(work)
        report(code == 0, "作れる", page)
        report(page.count("```{mermaid}") == 2, "章ごとに知識マップがある")
        report(page.count('class="plan-card"') == 3, "ユニットごとにカードがある")
        cards = "".join(re.findall(r'<div class="plan-card">.*?</dl>\n</div>', page, re.S))
        report(not re.search(r"\b[MC]\d+\b", cards), "カードの中は ID ではなく名前", cards[:300])
        report('<span class="plan-tag must">IPの役割</span>' in page and '<span class="plan-tag">アドレスの長さ</span>' in page,
               "必ず入れる素材を強調する")
        report(re.search(r"<h4>ポートとソケット</h4>\n<div class=\"plan-meta\"><span>02-port</span>"
                         r"<span class=\"plan-priority p-中\">優先度 中</span>", page) is not None,
               "1行目にタイトル、2行目に ID と優先度")
        report("<dt>先に学ぶユニット</dt><dd>IPの役割</dd>" in page, "先に学ぶユニットを、前提からたどる")
        report("<ul><li>IPが運ぶもの</li><li>アドレスの読み方</li></ul>" in cards and "<dt>資料</dt><dd>ip</dd>" in cards, "書くことと、使う資料を載せる", cards[:600])
        text = subprocess.run([sys.executable, "_kit/tools/build_plan.py", "--text"], cwd=work, capture_output=True, text=True).stdout
        report("### 2. ポートとソケット\n\n狙い：ポートを見分けられる\n\n- ポート番号の役割\n\n資料：tcp\n" in text and "入れない内容：使わない話" in text
               and not re.search(r"\b[MC]\d+\b", text), "会話で見せる箇条書きの計画を、IDなしで出す", text)
        report("IPアドレス（前の章）" in page, "ほかの章の前提を、点線の箱で示す")
        left = page.split("## どこにも入らない素材")[1].split("## 入れない素材")
        report("割り当て忘れ" in left[0] and "使わない話" in left[1] and "使わない話" not in left[0],
               "どこにも入らない素材と、入れない素材を分ける")
        report("flowchart TB" in page.split("## 2　TCP")[1], "前提が縦に長い章は、上から下に描く")

        print("\nビルド")
        result = subprocess.run(["quarto", "render"], cwd=work, capture_output=True, text=True)
        log = result.stdout + result.stderr
        report(result.returncode == 0 and "WARN" not in log and (work / "_site/plan.html").exists(), "警告なくページになる", log[-1500:])
        html = (work / "_site/plan.html").read_text(encoding="utf-8") if (work / "_site/plan.html").exists() else ""
        sidebar = re.search(r'<nav id="quarto-sidebar".*?</nav>', html, re.S)
        report(sidebar is not None and "plan.html" not in sidebar[0], "サイドバーには載らない")
        ignored = (work / ".gitignore").read_text(encoding="utf-8").split()
        report("/plan.qmd" in ignored, "Gitには入れない")

    if report.failed:
        sys.exit(1)
    print("\nすべて合格しました")


if __name__ == "__main__":
    main()

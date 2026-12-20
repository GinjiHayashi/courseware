"""表紙に載せる章の一覧を作る。quarto render の前に自動で実行される。

章とページの並びは _quarto.yml のサイドバー、章の説明は _quarto.yml の
chapter-descriptions、ページの説明は各ページの description から取る。

使い方: python _kit/tools/build_chapters.py（教材リポジトリのルートで実行）
出力:   _chapters.md
"""

import json
import subprocess
import sys
from pathlib import Path

OUTPUT = Path("_chapters.md")
HEADER = "<!-- build_chapters.py で作ったファイル。手で編集しない -->\n"


def inspect():
    result = subprocess.run(["quarto", "inspect", "."], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"_quarto.yml を読み取れません\n{result.stderr}")
    return json.loads(result.stdout)


def build(project):
    config = project["config"]
    files = project["fileInformation"]
    descriptions = config.get("chapter-descriptions") or {}
    contents = config["website"]["sidebar"]["contents"]
    chapters = [item for item in contents if isinstance(item, dict) and "section" in item]
    lines, problems = [], []
    for i, chapter in enumerate(chapters, 1):
        name = chapter["section"]
        if not descriptions.get(name):
            problems.append(f"_quarto.yml の chapter-descriptions に「{name}」の説明がありません")
        lines += [f"## {i}　{name} {{#chapter-{i}}}", "", descriptions.get(name, ""), "", "::: {.chapter-list}"]
        for j, item in enumerate(chapter.get("contents", []), 1):
            if isinstance(item, dict) and "section" in item:
                problems.append(f"「{name}」の中に「{item['section']}」があります。階層は章とページの2つまでです")
                continue
            path = item["href"] if isinstance(item, dict) else item
            page = files.get(path, {}).get("metadata", {})
            if not page:
                problems.append(f"{path} が見つかりません")
            for key, label in (("title", "タイトル"), ("description", "1行の説明")):
                if page and not page.get(key):
                    problems.append(f"{path} に {key}（{label}）がありません")
            lines += [
                "",
                "::: {.chapter-page}",
                f"[{i}.{j}]{{.chapter-number}} [{page.get('title')}]({path}){{.chapter-title}} "
                f"[{page.get('description')}]{{.chapter-description}}",
                ":::",
            ]
        lines += [":::", ""]
    if problems:
        sys.exit("表紙の一覧を作れません\n" + "\n".join(f"- {p}" for p in problems))
    return HEADER + "\n" + "\n".join(lines)


def main():
    if not OUTPUT.exists():
        OUTPUT.write_text(HEADER, encoding="utf-8")  # 表紙が読み込むので、先に空で作る
    text = build(inspect())
    if OUTPUT.read_text(encoding="utf-8") != text:
        OUTPUT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()

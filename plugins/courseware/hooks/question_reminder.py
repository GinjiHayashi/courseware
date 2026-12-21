"""教材のフォルダで、依頼のたびに質問の答え方を思い出させる。

UserPromptSubmit のフックから呼ばれる。標準出力に書いた文が、Claude の文脈に入る。
_plan/course.yml があるフォルダ（またはその中）で作業しているときだけ書く。
"""

import json
import os
import sys
from pathlib import Path

REMINDER = (
    "この依頼が質問なら、CLAUDE.md の「質問に答えるとき」の手順で答える。"
    "lecture/ と library/sources/ を検索してから答え、根拠のページと節、資料を示すか、"
    "教材と資料にないことを最初の1文で伝える。"
)


def course_root(start: Path) -> Path | None:
    for folder in (start, *start.parents):
        if (folder / "_plan" / "course.yml").is_file():
            return folder
    return None


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        data = {}
    cwd = data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if course_root(Path(cwd)):
        print(REMINDER)


if __name__ == "__main__":
    main()

"""教材の、手で編集しない場所への書き込みを止めるフック（PreToolUse）。

止めるのは、教材リポジトリ（_plan/course.yml があるフォルダ）の _kit/ の中と _chapters.md だけ。
ほかのファイルと、教材ではないフォルダには何もしない。入力を読めないときも、作業を妨げないように何もしない。
コマンドでの書き換えはここでは止めず、check_contract.py がチェックサムで見つける。
"""

import json
import sys
from pathlib import Path

REASONS = {
    "_kit": "_kit/ は手で編集しません。プラグインが作る場所で、キットの更新で書き換えが消えます。"
            "ページや設定で直せないかを考え、キットの不具合なら、直さずにユーザーに伝えてください。",
    "_chapters.md": "_chapters.md は手で編集しません。ビルドのたびに作り直されます。"
                    "章の並びと説明は _quarto.yml、ページの題名と説明は各ページの先頭で直してください。",
}


def reason(path):
    """止める理由を返す。止めなければ None。"""
    for part in (path, *path.parents):
        if part.name in REASONS and (part.parent / "_plan/course.yml").is_file():
            return REASONS[part.name]
    return None


def main():
    try:
        data = json.load(sys.stdin)
        target = data["tool_input"].get("file_path") or data["tool_input"].get("notebook_path")
        found = reason((Path(data.get("cwd") or ".") / target).resolve()) if target else None
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return
    if found:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": found}}, ensure_ascii=False))


if __name__ == "__main__":
    main()

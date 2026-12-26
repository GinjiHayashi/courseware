"""手で編集しない場所を守る仕組みと、教材全体の検査（check_all.py）を確かめる。

使い方: python tests/protect/check.py
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
INIT = PLUGIN / "skills/new/scripts/init_course.py"
failures = []


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail)[:1500].replace("\n", "\n      "))
        failures.append(label)


def run(cwd, *command, text=None):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, input=text)
    return result.returncode, result.stdout + result.stderr


def hook(cwd, tool, path):
    """hooks.json に書いたとおりにフックを動かし、止める理由を返す。止めなければ空の文字。"""
    entry = json.loads((PLUGIN / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
    if tool not in entry["matcher"].split("|"):
        return ""
    command = entry["hooks"][0]
    args = [arg.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN)) for arg in command["args"]]
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    code, log = run(cwd, command["command"], *args, text=json.dumps({"cwd": str(cwd), "tool_name": tool, "tool_input": {key: str(path)}}))
    assert code == 0, log
    output = json.loads(log)["hookSpecificOutput"] if log.strip() else {}
    return output["permissionDecisionReason"] if output.get("permissionDecision") == "deny" else ""


def check_hook(course, other):
    print("\nフック")
    for tool, path in (("Write", course / "_kit/theme/course.scss"), ("Edit", "_kit/tokens.json"), ("Edit", "lecture/../_kit/VERSION"),
                       ("NotebookEdit", course / "_kit/a.ipynb")):
        report("_kit/ は手で編集しません" in hook(course, tool, path), f"止める：{tool} {Path(path).name}")
    report("_quarto.yml" in hook(course, "Write", course / "_chapters.md"), "止める：_chapters.md。代わりに直す場所を示す")
    for path in (course / "index.qmd", course / "lecture/01-a/index.qmd", other / "_kit/a.txt", other / "_chapters.md"):
        report(hook(course, "Write", path) == "", f"止めない：{path.relative_to(course.parent)}")
    code, log = run(course, sys.executable, str(PLUGIN / "hooks/guard.py"), text="こわれた入力")
    report(code == 0 and not log, "入力を読めないときは、作業を妨げない", log)


def check_sums(course):
    print("\nチェックサム")
    contract = (sys.executable, "_kit/tools/check_contract.py")
    code, log = run(course, *contract)
    report(code == 0, "作ったばかりの教材は合格する", log)
    tokens = course / "_kit/tokens.json"
    before = tokens.read_text(encoding="utf-8")
    tokens.write_text(re.sub(r'"baseColor": "[^"]*"', '"baseColor": "#1f7a8c"', before), encoding="utf-8")
    report(run(course, *contract)[0] == 0, "ベースカラーは変えてよい")
    tokens.write_text(before, encoding="utf-8")

    style, steps, extra = course / "_kit/theme/course.scss", course / "_kit/theme/steps.html", course / "_kit/memo.txt"
    saved = {path: path.read_bytes() for path in (style, steps)}
    style.write_bytes(saved[style] + b"\n")
    steps.unlink()
    extra.write_text("x", encoding="utf-8")
    code, log = run(course, *contract)
    report(code == 1 and all(words in log for words in ("course.scss: キットのファイルが書き換えられています", "steps.html: キットのファイルが消えています",
                                                        "memo.txt: キットのファイルが足されています")), "書き換え、削除、追加を見つける", log)
    extra.unlink()
    for path, data in saved.items():
        path.write_bytes(data)

    sums = course / "_kit/CHECKSUMS"
    data = sums.read_bytes()
    sums.unlink()
    report(run(course, *contract)[0] == 0, "チェックサムがない、前の版の教材は、そのまま認める")
    sums.write_bytes(data)


def check_all(course):
    print("\n教材全体の検査")
    command = (sys.executable, "_kit/tools/check_all.py")
    code, log = run(course, *command)
    report(code == 0 and all(f"## {name}\n" in log for name in ("構成と状態", "文章", "元の資料との重なり", "ページと表示")) and "必ず直すところはありません" in log,
           "すべての検査をまとめて動かす", log)
    status = run(course, "git", "status", "--porcelain")[1]
    report(not status, "教材のファイルを変えない。ビルドのあともチェックサムが合う", status)

    page = course / "index.qmd"
    page.write_text(page.read_text(encoding="utf-8") + "\n[ない](nai.qmd)\n", encoding="utf-8")
    (course / "lecture/01-a/assets").mkdir(parents=True)
    (course / "lecture/01-a/assets/F1-light.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
    code, log = run(course, *command)
    report(code == 1 and "必ず直すところがある検査：構成と状態、ページと表示、図" in log and "nai.qmd" in log, "直すところがある検査を最後に示す", log)
    code, log = run(course.parent, sys.executable, str(course / "_kit/tools/check_all.py"))
    report(code == 1 and "ルートで実行してください" in log, "教材のルートでないときは止まる", log)


def check_ci():
    print("\nCIのひな形")
    text = (PLUGIN / "templates/ci/check.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(text)["jobs"]["check"]["steps"]
    scripts = [step["run"].split()[1] for step in steps if "run" in step]
    report(scripts == ["_kit/tools/setup_env.py", "_kit/tools/check_all.py"] and all((PLUGIN / "kit/tools" / Path(s).name).is_file() for s in scripts),
           "道具をそろえてから、教材全体を検査する", scripts)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        course, other = tmp / "course", tmp / "other"
        for folder in (course, other):
            folder.mkdir()
        run(course, "git", "init", "-q", "-b", "work")
        code, log = run(course, sys.executable, str(INIT), "--title", "見本", "--color", "#0047ab")
        assert code == 0, log
        check_hook(course, other)
        check_sums(course)
        check_all(course)
    check_ci()
    if failures:
        sys.exit(f"\n{len(failures)}件の不合格があります")
    print("\nすべて合格しました")


if __name__ == "__main__":
    main()

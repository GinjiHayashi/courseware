"""演習を動かすスクリプト run_handson.py を確かめる。Dockerは使わない。

使い方: python tests/handson/check.py
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins/courseware"
sys.path.insert(0, str(PLUGIN / "kit/tools"))
import run_handson as tool  # noqa: E402

failed = []


def report(ok, label, detail=""):
    print(f"  {'ok' if ok else 'NG'}  {label}" + ("" if ok else f"\n{detail}"))
    if not ok:
        failed.append(label)


README = """# 試し

```bash step=write
memo="牛乳を買う"
echo "$memo" > memo.txt
for i in 1 2; do
  echo "$i"
done
```

```bash
echo 実行しない > "$OUT/skipped"
```

```bash step=read fail
printf '\\033[31m%s\\033[0m' "$memo"
cat memo.txt none.txt
```
"""
CHECK = 'set -e\ngrep -q "牛乳" "$RESULTS/read.md"\n'

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    folder, results = root / "handson/memo", root / "handson/memo/results"

    def run(readme=README, check=CHECK, **files):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        shutil.copytree(PLUGIN / "kit/tools", root / "_kit/tools", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        for name, text in {"README.md": readme, "check.sh": check, **{f"{k}.sh": v for k, v in files.items()}}.items():
            if text is not None:
                (folder / name).write_text(text.replace("$OUT", str(root)), encoding="utf-8")
        return again()

    def again():
        done = subprocess.run([sys.executable, "-B", "_kit/tools/run_handson.py", "memo"], cwd=root, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    print("\n動かして保存する")
    code, log = run(cleanup='echo x > "$OUT/cleaned"\n')
    report(code == 0, "手順どおりに動けば合格する", log)
    write, read = ((results / f"{x}.md").read_text(encoding="utf-8") if code == 0 else "" for x in ("write", "read"))
    report("```bash\nfor i in 1 2; do\n  echo \"$i\"\ndone\n```\n\n```{.output}\n1\n2\n```" in write, "複数行のコマンドを1つにまとめ、出力を続ける", write)
    report(write.startswith("::: {.session}\n") and write.endswith(":::\n"), "1つの画面として囲む", write)
    report("```{.output}\n牛乳を買う\n```" in read and "none.txt: No such file" in read and "\x1b" not in read, "変数を引き継ぎ、色の指定を除き、失敗の表示を残す", read)
    report(not (root / "skipped").exists(), "名前のないブロックは動かさない")
    report((root / "cleaned").exists() and not (folder / "memo.txt").exists(), "片付けを実行し、教材にファイルを残さない")
    info = json.loads((results / "run.json").read_text(encoding="utf-8"))
    report(info["source"] == tool.fingerprint(folder) and info["steps"] == ["write", "read"], "中身を表す値を残す", info)
    (folder / "check.sh").write_text(CHECK + "true\n", encoding="utf-8")
    report(info["source"] != tool.fingerprint(folder), "スクリプトを直すと、値が変わる")

    print("\n合格にしない")
    (folder / "check.sh").write_text("exit 3\n", encoding="utf-8")
    code, log = again()
    report(code == 1 and "終了コード 3" in log and (results / "run.json").exists(), "確認に失敗したら、前の結果を残す", log)
    (root / "cleaned").unlink()
    code, log = run(README.replace("none.txt", "memo.txt"), cleanup='echo x > "$OUT/cleaned"\n')
    report(code == 1 and "失敗するはず" in log and not results.exists(), "失敗するはずの手順が成功した", log)
    report((root / "cleaned").exists(), "失敗しても片付けを実行する")
    code, log = run(README.replace('for i in 1 2; do', 'nothing-here\nfor i in 1 2; do'))
    report(code == 1 and "終了コード 127" in log, "途中のコマンドの失敗に気づく", log)
    code, log = run(README.replace('for i in 1 2; do', 'exit 0\nfor i in 1 2; do'))
    report(code == 1 and "最後まで動きません" in log, "exit で途中で終わったことに気づく", log)
    code, log = run(setup="exit 2\n")
    report(code == 1 and "setup.sh" in log and "--- write" not in log, "準備に失敗したら、手順に進まない", log)
    for label, change, message in (
        ("手順がない", {"readme": "# 空\n"}, "ブロックがありません"),
        ("名前が重なる", {"readme": README.replace("step=read", "step=write")}, "重ならないように"),
        ("確認のスクリプトがない", {"check": None}, "check.sh がありません"),
    ):
        code, log = run(**change)
        report(code == 1 and message in log and "Traceback" not in log, label, log)

    print("\n時間")
    tool.MINUTES = 0.02
    done, late = tool.run_steps([("wait", False, ["echo a", "sleep 30"])], root)
    report(late and done[0][0][2] == 0 and done[0][1][2] is None, "終わらないコマンドを止め、どれかを示す", done)

    print("\nひな形")
    shutil.rmtree(folder)
    shutil.copytree(PLUGIN / "templates/handson", folder)
    code, log = again()
    report(code == 0, "ひな形がそのまま動く", log)

print(f"\n{'失敗：' + '、'.join(failed) if failed else 'すべて合格'}")
sys.exit(1 if failed else 0)

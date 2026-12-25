"""演習を実際に動かし、コマンドと出力を保存する。保存したものは、ページから読み込んで載せる。

使い方（教材のルートで実行する）:
  python _kit/tools/run_handson.py <演習のフォルダ名>

演習のフォルダ（handson/<演習>/）に置くもの:
  README.md  … 目的、前提、手順。```bash step=<名前> と書いたブロックを、上から順に実行する。
               わざと失敗させるブロックは ```bash step=<名前> fail と書く
  setup.sh   … 始める前の準備（なくてもよい）。出力は保存しない
  check.sh   … 期待どおりになったかの確認。失敗したら終了コードを0以外にする。保存する出力は $RESULTS にあり、
               ページに載せる画像は、このスクリプトが $RESULTS に書く
  cleanup.sh … 後片付け（なくてもよい）。途中で失敗しても必ず実行する

フォルダの写しの中で動かすので、演習が作るファイルは教材に残らない。
すべて成功したときだけ、results/ に <名前>.md（コマンドと出力）と run.json を書く。失敗したら終了コード1を返し、前の結果を残す。
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

NAME = r"[a-z0-9]+(?:-[a-z0-9]+)*"
BLOCK = re.compile(r"^```bash[ \t]+step=(\S+)([ \t]+fail)?[ \t]*\n(.*?)^```[ \t]*$", re.S | re.M)
MINUTES = 10  # 手順の全体にかけてよい時間
LONG = 30  # ページに載せるには長い出力の行数


def fingerprint(folder):
    """演習の中身（results/ を除く）を表す値。結果を保存したあとに中身が変わったかを調べる。"""
    total = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        name = path.relative_to(folder)
        if name.parts[0] != "results" and "__pycache__" not in name.parts:
            total.update(f"{name.as_posix()}\0".encode() + hashlib.sha256(path.read_bytes()).digest())
    return total.hexdigest()


def read_steps(readme):
    """README.md から [(名前, 失敗させるか, [コマンド, …]), …] を読む。"""
    steps = [(name, bool(fail), split_commands(body)) for name, fail, body in BLOCK.findall(readme.read_text(encoding="utf-8"))]
    names = [step[0] for step in steps]
    if not steps:
        sys.exit(f"{readme} に、```bash step=<名前> のブロックがありません")
    for name, _, commands in steps:
        if not re.fullmatch(NAME, name) or names.count(name) > 1:
            sys.exit(f"{readme}: 手順の名前「{name}」は、小文字の英数字とハイフンで、重ならないように付けてください")
        if not commands:
            sys.exit(f"{readme}: 手順「{name}」にコマンドがありません")
    return steps


def split_commands(body):
    """ブロックを、1つずつ実行できるコマンドに分ける。複数行にわたるものは、つないだままにする。"""
    commands, part = [], []
    for line in body.splitlines():
        if not part and not line.strip():
            continue
        part.append(line)
        if line.endswith("\\") or all(x.lstrip().startswith("#") for x in part):
            continue
        tried = subprocess.run(["bash", "-n"], input="\n".join(part) + "\n", capture_output=True, text=True)
        if tried.returncode == 0 and not tried.stderr:  # 閉じていない引用符や for は、続きの行を待つ
            commands.append("\n".join(part))
            part = []
    return commands + (["\n".join(part)] if part else [])


def bash(script, folder, extra, seconds):
    """スクリプトを動かし、(終了コード, 出力) を返す。時間を過ぎたら、起動した子も止めて None を返す。"""
    env = {**os.environ, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TERM": "dumb", "NO_COLOR": "1", **extra}
    with tempfile.TemporaryFile() as log:  # 裏で動き続けるコマンドがあっても、出力を待ち続けないようにファイルで受ける
        process = subprocess.Popen(["bash", script], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = process.wait(seconds)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            code = None
        log.seek(0)
        return code, log.read().decode("utf-8", "replace")


def clean(text):
    """色の指定と、上書きされた途中経過を除く。"""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).replace("\r\n", "\n")
    return "\n".join(line.rstrip("\r").rsplit("\r", 1)[-1].rstrip() for line in text.split("\n")).strip("\n")


def run_steps(steps, folder):
    """手順を1つのシェルで続けて動かし、手順ごとの [(コマンド, 出力, 終了コード), …] を返す。"""
    mark = f"==={uuid.uuid4().hex}"
    flat = [command for _, _, commands in steps for command in commands]
    lines = []
    for i, command in enumerate(flat):
        lines += [f"printf '{mark} begin {i}\\n'", command, f"printf '\\n{mark} end {i} %d\\n' \"$?\""]
    with tempfile.TemporaryDirectory() as temp:
        script = Path(temp) / "steps.sh"
        script.write_text("\n".join(lines) + "\n", encoding="utf-8")
        code, log = bash(script, folder, {}, MINUTES * 60)
    done = []
    for i, command in enumerate(flat):
        _, found, rest = log.partition(f"{mark} begin {i}\n")
        ended = re.search(rf"\n{mark} end {i} (\d+)\n", "\n" + rest) if found else None
        if not found:
            done.append((command, "", None))
        elif not ended:
            done.append((command, clean(rest), None))
        else:
            done.append((command, clean(("\n" + rest)[: ended.start()]), int(ended[1])))
    results, at = [], 0
    for _, _, commands in steps:
        results.append(done[at:at + len(commands)])
        at += len(commands)
    return results, code is None


def markdown(done):
    """ページに読み込む形にする。コマンドは bash、出力は output のブロックにし、.session で1つの画面につなぐ。"""
    parts = []
    for command, output, _ in done:
        fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", command + output)), default=0))
        parts.append(f"{fence}bash\n{command}\n{fence}\n")
        if output:
            parts.append(f"{fence}{{.output}}\n{output}\n{fence}\n")
    return "::: {.session}\n" + "\n".join(parts) + ":::\n"


def main():
    parser = argparse.ArgumentParser(description="演習を動かし、結果を保存する")
    parser.add_argument("name")
    name = parser.parse_args().name.rstrip("/").split("/")[-1]
    if not Path("_kit").is_dir():
        sys.exit("教材のルート（_kit/ のあるフォルダ）で実行してください")
    source = Path("handson") / name
    for path in (source / "README.md", source / "check.sh"):
        if not path.is_file():
            sys.exit(f"{path} がありません")
    steps, before = read_steps(source / "README.md"), fingerprint(source)
    problems = []

    with tempfile.TemporaryDirectory(prefix=f"handson-{name}-") as temp:
        work, made = Path(temp) / name, Path(temp) / "results"
        shutil.copytree(source, work, ignore=shutil.ignore_patterns("results"))
        made.mkdir()

        def helper(file):
            """準備、確認、後片付けのスクリプトを動かす。"""
            if (work / file).is_file():
                code, log = bash((work / file).resolve(), work, {"RESULTS": str(made)}, MINUTES * 60)
                if code:
                    problems.append(f"{file} が終了コード {code} で終わりました\n{clean(log)}")
                elif code is None:
                    problems.append(f"{file} が{MINUTES}分以内に終わりませんでした\n{clean(log)}")

        try:
            helper("setup.sh")
            if not problems:
                results, late = run_steps(steps, work)
                for (step, fail, _), done in zip(steps, results):
                    text = markdown(done)
                    (made / f"{step}.md").write_text(text, encoding="utf-8")
                    print(f"--- {step}\n{text}")
                    for i, (command, output, code) in enumerate(done):
                        wanted = fail and i == len(done) - 1
                        if code is None:
                            problems.append(f"手順「{step}」の「{command}」が、" + (f"{MINUTES}分以内に終わりませんでした" if late else "最後まで動きませんでした"))
                            break
                        if bool(code) != wanted:
                            problems.append(f"手順「{step}」の「{command}」が終了コード {code} で終わりました" + ("（失敗するはずの手順です）" if wanted else ""))
                    if problems:
                        break
                    if text.count("\n") > LONG:
                        print(f"（「{step}」は{text.count(chr(10))}行あります。ページに載せるなら、出力を絞るオプションを付けられないか確かめてください）\n")
            if not problems:
                helper("check.sh")
        finally:
            helper("cleanup.sh")

        if problems:
            print("必ず直すところがあります。結果は保存していません")
            for line in problems:
                print(f"- {line}")
            sys.exit(1)
        info = {"date": datetime.date.today().isoformat(), "source": before, "steps": [step[0] for step in steps]}
        (made / "run.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        shutil.rmtree(source / "results", ignore_errors=True)
        shutil.copytree(made, source / "results")
    print(f"合格。{source / 'results'} に保存しました：" + "、".join(f"{step[0]}.md" for step in steps))


if __name__ == "__main__":
    main()

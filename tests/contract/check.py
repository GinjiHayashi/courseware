"""check_contract.py が、正しい教材を受け付け、崩した教材をはじくかを確かめる。

使い方: python tests/contract/check.py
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
sys.path.insert(0, str(PLUGIN / "kit/tools"))
import check_contract  # noqa: E402

COURSE = "_plan/course.yml"
UNIT = "lecture/03-dns/_unit.yml"
PAGE = "lecture/03-dns/index.qmd"
UNIT_TEXT = """\
id: 03-dns
title: DNSの名前解決
stage: review
figures:
  - { id: F1, type: svg, status: approved, section: 問い合わせの流れ }
  - { id: F2, type: js, status: draft, section: キャッシュの働き, data: F2/data.json }
  - { id: F3, type: manim, status: todo, section: キャッシュの働き, data: F2/data.json }
handson: [dig-trace]
"""
PAGE_TEXT = """\
---
title: DNSの名前解決
---

## 問い合わせの流れ

```bash
## コードの中の見出し
```

## キャッシュの働き {#cache}
"""

# 名前、ファイル、置き換える前、置き換えた後、出るはずの知らせ
BROKEN = [
    ("全体：項目の不足", COURSE, "title: 教材名\n", "", "title がありません"),
    ("全体：知らない項目", COURSE, "title:", "author: x\ntitle:", "author は決まりにない項目"),
    ("全体：決まりにない段階", COURSE, "stage: initialized", "stage: start", "「start」は決まりにありません"),
    ("全体：YAMLとして読めない", COURSE, "title: 教材名", "title: [教材名", "YAMLとして読めません"),
    ("項目の不足", UNIT, "title: DNSの名前解決\n", "", "title がありません"),
    ("知らない項目", UNIT, "handson:", "memo: x\nhandson:", "memo は決まりにない項目"),
    ("決まりにない段階", UNIT, "stage: review", "stage: writing", "「writing」は決まりにありません"),
    ("フォルダ名と違うID", UNIT, "id: 03-dns", "id: 04-dns", "フォルダ名の「03-dns」に合わせて"),
    ("数字だけのタイトル", UNIT, "title: DNSの名前解決", "title: 2026", "title には文字を"),
    ("一覧でない図", UNIT, "figures:\n", "figures: なし\nfigures_old:\n", "figures は一覧で"),
    ("図の項目の不足", UNIT, "type: svg, ", "", "F1 の type がありません"),
    ("図の知らない項目", UNIT, "type: svg,", "type: svg, size: 3,", "F1 の size は決まりにない項目"),
    ("図のIDの形", UNIT, "id: F1", "id: fig1", "図のID「fig1」は"),
    ("図のIDの重複", UNIT, "id: F3", "id: F1", "図のID「F1」が重複"),
    ("決まりにない図の種類", UNIT, "type: svg", "type: png", "「png」は決まりにありません"),
    ("決まりにない図の状態", UNIT, "status: todo", "status: ok", "「ok」は決まりにありません"),
    ("本文にない見出し", UNIT, "section: 問い合わせの流れ", "section: 問い合わせ", "「問い合わせ」が index.qmd の見出し"),
    ("コードの中の見出し", UNIT, "section: 問い合わせの流れ", "section: コードの中の見出し", "index.qmd の見出し"),
    ("番号で書いた節", UNIT, "section: 問い合わせの流れ", "section: 2", "section には文字を"),
    ("ない図のデータ", UNIT, "manim, status: todo, section: キャッシュの働き, data: F2", "manim, status: todo, section: キャッシュの働き, data: F9", "F3 の data は"),
    ("存在しない演習", UNIT, "[dig-trace]", "[dig-test]", "「dig-test」が handson/ にありません"),
]
failures = []


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}  {detail}".rstrip())
    if not ok:
        failures.append(label)


def assemble(work):
    """ひな形とキットに、正しいユニットと演習を足す。"""
    shutil.copytree(PLUGIN / "templates/site", work)
    shutil.copytree(PLUGIN / "kit", work / "_kit", ignore=shutil.ignore_patterns("__pycache__", "fonts", "katex"))
    (work / "lecture/03-dns").mkdir(parents=True)
    (work / "handson/dig-trace").mkdir(parents=True)
    (work / UNIT).write_text(UNIT_TEXT, encoding="utf-8")
    (work / PAGE).write_text(PAGE_TEXT, encoding="utf-8")


def run(work):
    result = subprocess.run([sys.executable, "_kit/tools/check_contract.py"], cwd=work, capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{path.name} に「{old}」が1つだけあるはずです"
    path.write_text(text.replace(old, new), encoding="utf-8")


def accepts(base, work, label, change):
    shutil.copytree(base, work)
    change(work)
    code, log = run(work)
    report(code == 0, label, log if code else "")


def rejects(base, work, label, change, message):
    shutil.copytree(base, work)
    change(work)
    code, log = run(work)
    found = [x for x in log.splitlines() if message in x]
    report(code == 1 and bool(found) and "Traceback" not in log, label, found[0] if found else log)


def add_unit_template(work):
    shutil.copytree(PLUGIN / "templates/unit", work / "lecture/04-cdn")
    replace(work / "lecture/04-cdn/_unit.yml", "00-unit-name", "04-cdn")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        base = tmp / "base"
        assemble(base)

        print("\n受け付ける")
        good = [
            ("正しい教材", lambda w: None),
            ("ひな形だけの教材", lambda w: [shutil.rmtree(w / x) for x in ("lecture", "handson")]),
            ("ユニットのひな形", add_unit_template),
            ("本文の前の段階では、見出しと演習がなくてよい", lambda w: [
                replace(w / UNIT, "stage: review", "stage: outline"), (w / PAGE).unlink(), shutil.rmtree(w / "handson")]),
            ("ハンズオンの段階では、演習のフォルダがなくてよい", lambda w: [
                replace(w / UNIT, "stage: review", "stage: handson"), shutil.rmtree(w / "handson")]),
            *((f"教材全体の {s}", lambda w, s=s: replace(w / COURSE, "stage: initialized", f"stage: {s}"))
              for s in check_contract.COURSE_STAGES),
        ]
        for i, (label, change) in enumerate(good):
            accepts(base, tmp / f"good{i}", label, change)

        print("\nはじく")
        bad = [(label, lambda w, f=file, o=old, n=new: replace(w / f, o, n), message)
               for label, file, old, new, message in BROKEN]
        bad += [
            ("状態ファイルがないユニット", lambda w: (w / UNIT).unlink(), "_unit.yml: ファイルがありません"),
            ("空の状態ファイル", lambda w: (w / UNIT).write_text(""), "「項目: 値」の形で"),
            ("全体の状態ファイルがない", lambda w: (w / COURSE).unlink(), "course.yml: ファイルがありません"),
            ("本文がない", lambda w: (w / PAGE).unlink(), "index.qmd: ファイルがありません"),
            ("番号のないユニット", lambda w: (w / "lecture/03-dns").rename(w / "lecture/dns"), "2桁の番号-短い英語名"),
            ("大文字のユニット", lambda w: (w / "lecture/03-dns").rename(w / "lecture/03-DNS"), "2桁の番号-短い英語名"),
            ("規則に合わない演習", lambda w: (w / "handson/dig-trace").rename(w / "handson/dig_trace"), "小文字の英数字とハイフン"),
        ]
        for i, (label, change, message) in enumerate(bad):
            rejects(base, tmp / f"bad{i}", label, change, message)

    print("\n説明と検査の一致")
    text = (PLUGIN / "skills/contract/references/state-files.md").read_text(encoding="utf-8")
    tables = re.findall(r"\| `stage` \| 段階 \|\n\|.*\n((?:\|.*\n)+)", text)
    stages = [re.findall(r"^\| `([^`]+)`", t, re.M) for t in tables]
    report(stages == [check_contract.COURSE_STAGES, check_contract.UNIT_STAGES], "段階の名前と順序")
    for key, values in (("type", check_contract.FIGURE_TYPES), ("status", check_contract.FIGURE_STATUSES)):
        row = re.search(rf"^\| `{key}` \|(.*)\|$", text, re.M)[1]
        report(re.findall(r"`([^`]+)`", row) == values, f"図の {key}")
    example = re.search(r"```yaml\n(id: .*?)```", text, re.S)[1]
    report(example.replace("stage: figures", "stage: review") == UNIT_TEXT, "説明の例が、受け付ける例と同じ")

    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

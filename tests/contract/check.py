"""check_contract.py が、正しい教材を受け付け、崩した教材をはじくかを確かめる。start_unit.py の結果も確かめる。

使い方: python tests/contract/check.py
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
sys.path.insert(0, str(PLUGIN / "kit/tools"))
import check_contract  # noqa: E402
from run_handson import fingerprint  # noqa: E402

COURSE = "_plan/course.yml"
UNIT = "lecture/03-dns/_unit.yml"
PAGE = "lecture/03-dns/index.qmd"
RUN = "handson/dig-trace/results/run.json"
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
OUTLINE = "lecture/03-dns/_notes/outline.md"
OUTLINE_TEXT = """\
# 構成

| 節 | 狙い | 素材 | 図の候補 |
| --- | --- | --- | --- |
| 問い合わせの流れ | 順序がわかる | M1 | 順序の図（svg） |
| キャッシュの働き | 速い理由がわかる | — | — |
"""
MATERIALS = "_plan/materials.md"
MAP = "_plan/knowledge-map.md"
UNITS = "_plan/units.md"
LIBRARIES = "_plan/libraries.md"
PLAN = {
    MATERIALS: """\
# 素材の棚卸し

| ID | 素材 | 出どころ | 扱い |
| --- | --- | --- | --- |
| M1 | 名前解決の流れ | dns.md | 必ず入れる |
| M2 | 用語の由来 | dns.md | 任意 |
| M3 | DNSの歴史 | dns.md | 入れない |
""",
    MAP: """\
# 知識マップ

| ID | 概念 | 説明 | 前提 |
| --- | --- | --- | --- |
| C1 | IPアドレス | 通信先を表す番号 | — |
| C2 | ドメイン名 | 人が読める名前 | C1 |
| C3 | 名前解決 | 名前から番号を調べる | C1、C2 |
""",
    UNITS: """\
# ユニット一覧

| 章 | 説明 |
| --- | --- |
| 基礎 | 番号を学びます。 |
| 名前解決 | 名前を学びます。 |

| ID | タイトル | 章 | 狙い | 概念 | 素材 | 優先度 |
| --- | --- | --- | --- | --- | --- | --- |
| 02-ip | IPアドレス | 基礎 | 番号を読める | C1 | — | 中 |
| 03-dns | DNSの名前解決 | 名前解決 | 流れを説明できる | C2、C3 | M1 | 高 |
""",
    "_plan/brief.md": """\
# 方針

| 項目 | 内容 |
| --- | --- |
| 読者 | 新人の開発者 |
| 目的 | 名前解決を説明できる |
| 扱う範囲 | 問い合わせの流れ |
| 前提とする知識 | — |
""",
    "_plan/proposals.md": """\
| 日付 | 場所 | 提案 | 状態 |
| --- | --- | --- | --- |
| 2026-12-21 | 03-dns | 例を足す | 未対応 |
""",
    LIBRARIES: """\
# ライブラリの一覧

| ライブラリ | 用途 | 使うユニット | ライセンス |
| --- | --- | --- | --- |
""",
}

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
    ("構成：必ず入れる素材の漏れ", OUTLINE, "| M1 |", "| — |", "必ず入れる素材「M1」が、どの節にも"),
    ("構成：割り当てのない素材", OUTLINE, "| M1 |", "| M1、M2 |", "素材「M2」は、units.md でこのユニットに"),
    ("構成：ページにない節", OUTLINE, "| キャッシュの働き |", "| TTLの働き |", "節「TTLの働き」が index.qmd の見出し"),
    ("構成：節の重複", OUTLINE, "| キャッシュの働き |", "| 問い合わせの流れ |", "節「問い合わせの流れ」が重複"),
    ("構成：空の欄", OUTLINE, "| 速い理由がわかる |", "| |", "2行目の狙いが空です"),
    ("構成：列の名前", OUTLINE, "| 図の候補 |", "| 図 |", "表がありません"),
    ("方針：行がない", "_plan/brief.md", "| 目的 |", "| ねらい |", "「目的」の行がありません"),
    ("提案：決まりにない状態", "_plan/proposals.md", "| 未対応 |", "| 保留 |", "の提案の状態 の「保留」は"),
    ("棚卸し：決まりにない扱い", MATERIALS, "| 任意 |", "| 保留 |", "M2 の扱い の「保留」は"),
    ("棚卸し：IDの重複", MATERIALS, "| M2 |", "| M1 |", "ID「M1」が重複"),
    ("棚卸し：IDの形", MATERIALS, "| M2 |", "| 2 |", "ID「2」の形が"),
    ("棚卸し：列の名前", MATERIALS, "| 出どころ |", "| 出典 |", "表がありません"),
    ("棚卸し：列の数", MATERIALS, "| dns.md | 任意 |", "| 任意 |", "2行目は、列の数が"),
    ("棚卸し：空の欄", MATERIALS, "| 用語の由来 |", "| |", "M2 の素材が空です"),
    ("知識マップ：ない前提", MAP, "C1、C2", "C1、C9", "C3 の前提「C9」が"),
    ("知識マップ：前提の輪", MAP, "| 通信先を表す番号 | — |", "| 通信先を表す番号 | C3 |", "前提が輪になっています"),
    ("ユニット一覧：必ず入れる素材の漏れ", UNITS, "| C2、C3 | M1 |", "| C2、C3 | M2 |", "必ず入れる素材「M1 名前解決の流れ」"),
    ("ユニット一覧：入れない素材", UNITS, "| C2、C3 | M1 |", "| C2、C3 | M1、M3 |", "素材「M3」は「入れない」"),
    ("ユニット一覧：ない素材", UNITS, "| C2、C3 | M1 |", "| C2、C3 | M1、M8 |", "素材「M8」が materials.md に"),
    ("ユニット一覧：前提の逆転", UNITS, "| C1 | — | 中 |\n| 03-dns | DNSの名前解決 | 名前解決 | 流れを説明できる | C2、C3 |",
     "| C2 | — | 中 |\n| 03-dns | DNSの名前解決 | 名前解決 | 流れを説明できる | C1、C3 |", "前提「C1」が、あとの 03-dns に"),
    ("ユニット一覧：概念の漏れ", UNITS, "| C2、C3 |", "| C3 |", "概念「C2 ドメイン名」が、どのユニットにも"),
    ("ユニット一覧：概念の重複", UNITS, "| C2、C3 |", "| C1、C2、C3 |", "概念「C1」が 02-ip と 03-dns の両方"),
    ("ユニット一覧：ない章", UNITS, "| IPアドレス | 基礎 |", "| IPアドレス | 入門 |", "章「入門」が、章の表に"),
    ("ユニット一覧：決まりにない優先度", UNITS, "| 高 |", "| 1 |", "03-dns の優先度 の「1」は"),
    ("ユニット一覧：IDの形", UNITS, "| 02-ip |", "| ip |", "ID「ip」の形が"),
    ("ユニット一覧：表にないユニット", UNITS, "| 03-dns |", "| 04-dns |", "lecture/03-dns が、ユニットの表に"),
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
    (work / "handson/dig-trace/results").mkdir(parents=True)
    (work / "handson/dig-trace/README.md").write_text("# 試し\n", encoding="utf-8")
    (work / RUN).write_text(json.dumps({"source": fingerprint(work / "handson/dig-trace")}), encoding="utf-8")
    (work / UNIT).write_text(UNIT_TEXT, encoding="utf-8")
    (work / PAGE).write_text(PAGE_TEXT, encoding="utf-8")
    for name, text in PLAN.items():
        (work / name).write_text(text, encoding="utf-8")
    (work / OUTLINE).parent.mkdir()
    (work / OUTLINE).write_text(OUTLINE_TEXT, encoding="utf-8")


def remove_plan(work):
    for name in PLAN:
        (work / name).unlink()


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


def add_libraries(work, *names):
    rows = "".join(f"| {name} | グラフ | 03-dns | BSD-3-Clause |\n" for name in names)
    append(work / LIBRARIES, rows)


def append(path, text):
    with path.open("a", encoding="utf-8") as file:
        file.write(text)


def add_unit_template(work):
    shutil.copytree(PLUGIN / "templates/unit", work / "lecture/04-cdn")
    replace(work / "lecture/04-cdn/_unit.yml", "00-unit-name", "04-cdn")
    with (work / UNITS).open("a", encoding="utf-8") as file:
        file.write("| 04-cdn | CDN | 名前解決 | 役割を説明できる | — | — | 低 |\n")


def check_start_unit(base, tmp):
    """start_unit.py が、フォルダ、状態ファイル、サイドバーを正しく作るかを確かめる。"""
    print("\nユニットを作る")

    def start(work, unit):
        script = PLUGIN / "skills/new/scripts/start_unit.py"
        result = subprocess.run([sys.executable, str(script), unit], cwd=work, capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr

    def config(work):
        data = yaml.safe_load((work / "_quarto.yml").read_text(encoding="utf-8"))
        return data["website"]["sidebar"]["contents"], data["chapter-descriptions"]

    work = tmp / "start"
    shutil.copytree(base, work)
    shutil.rmtree(work / "lecture/03-dns")
    replace(work / UNITS, "DNSの名前解決", 'DNSの"名前"解決')
    code, log = start(work, "03-dns")
    unit = yaml.safe_load((work / UNIT).read_text(encoding="utf-8")) if code == 0 else {}
    report(unit.get("id") == "03-dns" and unit.get("title") == 'DNSの"名前"解決', "IDとタイトルが入る", log if code else "")
    contents, descriptions = config(work)
    report(contents[1] == {"section": "名前解決", "contents": ["lecture/03-dns/index.qmd"]}
           and descriptions == {"名前解決": "名前を学びます。"}, "フォルダのある章だけがサイドバーに出る")

    start(work, "02-ip")
    contents, descriptions = config(work)
    report([c.get("section") for c in contents if isinstance(c, dict)] == [None, "基礎", "名前解決"]
           and contents[-1] == "glossary.qmd" and list(descriptions) == ["基礎", "名前解決"], "あとから作っても、表の順に並ぶ")
    code, log = run(work)
    report(code == 0, "作った直後に contract の検査が通る", log if code else "")

    before = (work / "_quarto.yml").read_text(encoding="utf-8")
    for label, unit, message in (("もうあるユニット", "02-ip", "もうあります"), ("表にないユニット", "09-none", "units.md にありません")):
        code, log = start(work, unit)
        report(code == 1 and message in log and (work / "_quarto.yml").read_text(encoding="utf-8") == before, f"{label}は作らない")

    work = tmp / "start-broken"
    shutil.copytree(base, work)
    shutil.rmtree(work / "lecture/03-dns")
    replace(work / "_quarto.yml", "      - glossary.qmd\n", "")
    code, log = start(work, "03-dns")
    report(code == 1 and "手で直してください" in log and not (work / "lecture/03-dns").exists(), "サイドバーの形が違えば、何も作らない")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        base = tmp / "base"
        assemble(base)

        print("\n受け付ける")
        good = [
            ("正しい教材", lambda w: None),
            ("ひな形だけの教材", lambda w: [remove_plan(w), *(shutil.rmtree(w / x) for x in ("lecture", "handson"))]),
            ("計画の資料がまだない教材", remove_plan),
            ("ユニットのひな形", add_unit_template),
            ("棚卸しの前の、未定の方針", lambda w: replace(w / "_plan/brief.md", "| 新人の開発者 |", "| 未定 |")),
            ("方針がない、前の版で作った教材", lambda w: [
                replace(w / COURSE, "stage: initialized", "stage: done"), (w / "_plan/brief.md").unlink()]),
            ("本文の前の段階では、見出しと演習がなくてよい", lambda w: [
                replace(w / UNIT, "stage: review", "stage: outline"), (w / PAGE).unlink(), shutil.rmtree(w / "handson")]),
            ("ハンズオンの段階では、演習のフォルダがなくてよい", lambda w: [
                replace(w / UNIT, "stage: review", "stage: handson"), shutil.rmtree(w / "handson")]),
            *((f"教材全体の {s}", lambda w, s=s: replace(w / COURSE, "stage: initialized", f"stage: {s}"))
              for s in check_contract.COURSE_STAGES),
            ("版を固定したライブラリ（Matplotlib は書かなくてよい）", lambda w: [
                replace(w / COURSE, "stage: initialized", "stage: done"), add_libraries(w, "SciPy", "Matplotlib"),
                append(w / "requirements.txt", "scipy==1.17.0\n")]),
        ]
        for i, (label, change) in enumerate(good):
            accepts(base, tmp / f"good{i}", label, change)

        print("\nはじく")
        bad = [(label, lambda w, f=file, o=old, n=new: replace(w / f, o, n), message)
               for label, file, old, new, message in BROKEN]
        bad += [
            ("本文の段階で構成がない", lambda w: [
                replace(w / UNIT, "stage: review", "stage: draft"), (w / OUTLINE).unlink()], "outline.md: ファイルがありません"),
            ("本文の段階で構成が空", lambda w: [replace(w / UNIT, "stage: review", "stage: draft"), (w / OUTLINE).write_text(
                "\n".join(OUTLINE_TEXT.splitlines()[:4]) + "\n", encoding="utf-8")], "節がありません"),
            ("状態ファイルがないユニット", lambda w: (w / UNIT).unlink(), "_unit.yml: ファイルがありません"),
            ("空の状態ファイル", lambda w: (w / UNIT).write_text(""), "「項目: 値」の形で"),
            ("共有用のURLがアーティファクトでない", lambda w: append(w / COURSE, "share: http://example.com/\n"), "share には、アーティファクトのURL"),
            ("全体の状態ファイルがない", lambda w: (w / COURSE).unlink(), "course.yml: ファイルがありません"),
            *((f"{made_in} のあとに {Path(name).name} がない", lambda w, n=name, s=after: [
                (w / n).unlink(), replace(w / COURSE, "stage: initialized", f"stage: {s}")], f"{name}: ファイルがありません")
              for (name, made_in, _), after in (
                  (check_contract.MATERIALS, "knowledge-map"), (check_contract.CONCEPTS, "units"),
                  (check_contract.UNITS, "libraries"), (check_contract.LIBRARIES, "done"))),
            ("ライブラリの一覧にあり、requirements.txt にない", lambda w: [
                replace(w / COURSE, "stage: initialized", "stage: done"), add_libraries(w, "scipy")],
             "ライブラリの一覧にある「scipy」がありません"),
            ("requirements.txt の版を固定していない", lambda w: [
                replace(w / COURSE, "stage: initialized", "stage: done"), add_libraries(w, "scipy"),
                append(w / "requirements.txt", "scipy>=1.0\n")], "「scipy>=1.0」は版を == で固定"),
            ("ライブラリの整理のあとに requirements.txt がない", lambda w: [
                replace(w / COURSE, "stage: initialized", "stage: done"), (w / "requirements.txt").unlink()],
             "requirements.txt: ファイルがありません"),
            ("棚卸しの段階で方針が未定", lambda w: [
                replace(w / COURSE, "stage: initialized", "stage: materials"),
                replace(w / "_plan/brief.md", "| 新人の開発者 |", "| 未定 |")], "「読者」が未定です"),
            ("ライセンスの表の値が違う", lambda w: append(
                w / "_plan/licenses.md", "| 写真 | 画像 | CC0-1.0 | たぶん可 | https://example.com | 03-dns |\n"), "商用利用 の「たぶん可」"),
            ("ライセンスを書いていない画像", lambda w: [
                (w / "lecture/03-dns/assets").mkdir(exist_ok=True), (w / "lecture/03-dns/assets/photo.png").write_bytes(b"x")], "photo.png: 外から持ってきた画像なら"),
            ("本文がない", lambda w: (w / PAGE).unlink(), "index.qmd: ファイルがありません"),
            ("番号のないユニット", lambda w: (w / "lecture/03-dns").rename(w / "lecture/dns"), "2桁の番号-短い英語名"),
            ("大文字のユニット", lambda w: (w / "lecture/03-dns").rename(w / "lecture/03-DNS"), "2桁の番号-短い英語名"),
            ("動かしていない演習", lambda w: (w / RUN).unlink(), "実行結果がありません"),
            ("動かしたあとに手順を直した演習", lambda w: append(w / "handson/dig-trace/README.md", "追加\n"), "手順かスクリプトが変わっています"),
            ("状態に書いていない演習の結果を載せたページ", lambda w: [
                shutil.copytree(w / "handson/dig-trace", w / "handson/dig-more"),
                append(w / PAGE, "\n{{< include /handson/dig-more/results/a.md >}}\n")], "「dig-more」を、handson に書いてください"),
            ("規則に合わない演習", lambda w: (w / "handson/dig-trace").rename(w / "handson/dig_trace"), "小文字の英数字とハイフン"),
        ]
        for i, (label, change, message) in enumerate(bad):
            rejects(base, tmp / f"bad{i}", label, change, message)

        check_start_unit(base, tmp)

    print("\n説明と検査の一致")
    text = (PLUGIN / "skills/contract/references/state-files.md").read_text(encoding="utf-8")
    tables = re.findall(r"\| `stage` \| 段階 \|\n\|.*\n((?:\|.*\n)+)", text)
    stages = [re.findall(r"^\| `([^`]+)`", t, re.M) for t in tables]
    report(stages == [check_contract.COURSE_STAGES, check_contract.UNIT_STAGES], "段階の名前と順序")
    for key, values in (("type", check_contract.FIGURE_TYPES), ("status", check_contract.FIGURE_STATUSES)):
        row = re.search(rf"^\| `{key}` \|(.*)\|$", text, re.M)[1]
        report(re.findall(r"`([^`]+)`", row) == values, f"図の {key}")
    guides = PLUGIN / "skills/outline/references"
    for name, _, columns in (check_contract.MATERIALS, check_contract.CONCEPTS, check_contract.CHAPTERS,
                             check_contract.UNITS, check_contract.LIBRARIES):
        guide = (guides / Path(name).name).read_text(encoding="utf-8")
        report(check_contract.read_table(guide, columns) is not None, f"{Path(name).name} の列", "、".join(columns))
    guide = (PLUGIN / "skills/licensing/SKILL.md").read_text(encoding="utf-8")
    report(check_contract.read_table(guide, check_contract.LICENSES[2]) is not None, "licenses.md の列")
    report(all(f"| {v} |" in guide for v in check_contract.LICENSE_KINDS + check_contract.COMMERCIAL_USES), "licenses.md の値")
    guide = (guides / "outline.md").read_text(encoding="utf-8")
    report(check_contract.read_table(guide, check_contract.OUTLINE) is not None, "outline.md の列")
    example = re.search(r"```yaml\n(id: .*?)```", text, re.S)[1]
    report(example.replace("stage: figures", "stage: review") == UNIT_TEXT, "説明の例が、受け付ける例と同じ")

    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

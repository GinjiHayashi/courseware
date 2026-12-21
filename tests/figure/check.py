"""作図役（illustrator）と、静的な図のスキル（figure-static）の書き方を確かめる。

役割の定義に要る項目、読み込むスキルの有無、指示書のひな形の見出しを調べる。
スキルに載せたD2の見本が、実際に描けて検査を通ることも確かめる。

使い方: python tests/figure/check.py
"""

import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
KIT = PLUGIN / "kit"


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail).replace("\n", "\n      ")[:2000])
        report.failed = True


report.failed = False


def front(path):
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    return (yaml.safe_load(match.group(1)), match.group(2)) if match else ({}, text)


def build(source, out):
    return subprocess.run([sys.executable, "-B", KIT / "tools/build_d2.py", source, "--out", out], capture_output=True, text=True)


def check_one_figure(tmp, sample):
    """図を1枚だけ作り直したとき、ほかの図のファイルが変わらないかを確かめる（change の図の修正）。"""
    out = tmp / "assets"
    for name in ("F1", "F2"):
        (tmp / f"{name}.d2").write_text(sample, encoding="utf-8")
        build(tmp / f"{name}.d2", out)
    digest = lambda: {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())}
    before = digest()
    (tmp / "F1.d2").write_text(sample + "\nadded: 足した箱\n", encoding="utf-8")
    r = build(tmp / "F1.d2", out)
    after = digest()
    report(r.returncode == 0 and before["F1-light.svg"] != after["F1-light.svg"], "直した図だけが作り直される", r.stderr)
    others = [n for n in before if not n.startswith("F1-") and before[n] != after.get(n)]
    report(set(before) == set(after) and not others, "ほかの図のファイルは変わらない", others)


def main():
    print("作図役の定義")
    meta, body = front(PLUGIN / "agents/illustrator.md")
    report(meta.get("name") == "illustrator", "名前が illustrator", meta.get("name"))
    report(bool(meta.get("description")), "いつ使うかの説明がある")
    report(meta.get("model") == "opus", "モデルが opus（設計書の初期値）", meta.get("model"))
    tools = [t.strip() for t in str(meta.get("tools", "")).split(",")]
    report(set(tools) == {"Read", "Write", "Edit", "Bash", "Glob", "Grep"}, "道具が6つだけ", tools)
    report("Agent" not in tools and "Skill" not in tools, "Agent と Skill を渡さない", tools)
    ignored = {"hooks", "mcpServers", "permissionMode"} & set(meta)
    report(not ignored, "プラグインで無視される項目を書かない", ignored)
    skills = meta.get("skills") or []
    report(skills == ["figure-static", "design-system", "contract"], "読み込むスキルが設計書どおり", skills)
    for name in skills:
        path = PLUGIN / "skills" / name / "SKILL.md"
        skill, _ = front(path) if path.exists() else ({}, "")
        report(path.exists() and not skill.get("disable-model-invocation"), f"スキル {name} があり、読み込める", path)
    report("_figures/" in body and "assets/" in body, "書き込む場所を書いている")
    report("3回" in body, "直す回数の上限を書いている")

    print("\n静的な図のスキル")
    skill, text = front(PLUGIN / "skills/figure-static/SKILL.md")
    report(skill.get("name") == "figure-static" and skill.get("user-invocable") is False,
           "名前が figure-static で、ユーザーは直接呼ばない", skill)
    for tool in re.findall(r"_kit/tools/([\w]+\.py)", text):
        report((KIT / "tools" / tool).exists(), f"手順のスクリプト {tool} がキットにある")
    for link in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w/.-]+)", text):
        report((PLUGIN / "skills/figure-static" / link).exists(), f"参照 {link} がある")
    reference = (PLUGIN / "skills/figure-static/references/d2.md").read_text(encoding="utf-8")
    style = (KIT / "d2/style.d2").read_text(encoding="utf-8")
    classes = set(re.findall(r"^  ([\w-]+): \{", style, re.M))
    named = set(re.findall(r"\| `([\w-]+)`", reference)) | {"layer-1", "layer-2", "layer-3"}
    report(classes <= named, "共通スタイルのクラスを、すべて説明している", classes - named)

    print("\n指示書のひな形")
    brief = (PLUGIN / "templates/figure/brief.md").read_text(encoding="utf-8")
    for heading in ("伝えたいこと", "必ず含める情報", "図にする理由", "本文で説明すること"):
        report(f"## {heading}" in brief, f"見出し「{heading}」がある")
    for row in ("ユニット", "置く節", "種類の目安", "使うデータ"):
        report(f"| {row} |" in brief, f"項目「{row}」がある")

    print("\nスキルの見本")
    sample = re.search(r"```d2\n(.*?)```", reference, re.S)
    report(bool(sample), "D2の見本がある")
    if sample:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "F1.d2"
            source.write_text(sample.group(1), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", KIT / "tools/build_d2.py", source], capture_output=True, text=True)
            report(r.returncode == 0, "見本を描ける", r.stderr)
            r = subprocess.run([sys.executable, "-B", KIT / "tools/check_d2.py", Path(tmp) / "F1-light.svg",
                                Path(tmp) / "F1-dark.svg"], capture_output=True, text=True)
            report(r.returncode == 0, "見本が検査に合格する", r.stdout + r.stderr)
            check_one_figure(Path(tmp), sample.group(1))

    if report.failed:
        sys.exit("\n合格しなかった項目があります")
    print("\nすべて合格しました")


if __name__ == "__main__":
    main()

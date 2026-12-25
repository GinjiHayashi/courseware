"""役割の定義とスキルが、設計書の表と合い、つながっているかを確かめる。

使い方: python tests/agents/check.py
"""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
failures = []


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'} {label}" + (f"（{detail}）" if detail and not ok else ""))
    if not ok:
        failures.append(label)


def head(path):
    return yaml.safe_load(path.read_text(encoding="utf-8").split("---\n")[1])


def main():
    skills = {p.parent.name: head(p) for p in PLUGIN.glob("skills/*/SKILL.md")}
    agents = {p.stem: head(p) for p in PLUGIN.glob("agents/*.md")}
    design = (ROOT / "docs/design/09-subagents.md").read_text(encoding="utf-8")
    planned = {}
    for name, used, writes, model in re.findall(r"^\| `([\w-]+)` \|[^|]*\| ([^|]*) \| ([^|]*) \| (\w+) \|$", design, re.M):
        planned[name] = (set(re.findall(r"`([\w-]+)`", used)) | {"contract"}, not writes.startswith("なし"), model)

    print("\n役割")
    for name, data in sorted(agents.items()):
        used, writes, model = planned.get(name, (set(), True, ""))
        tools = set(re.split(r",\s*", data["tools"]))
        report(data["name"] == name and name in planned, f"{name}：設計書にある")
        report(set(data["skills"]) == used and used <= set(skills), f"{name}：読み込むスキル", str(data["skills"]))
        report(data["model"] == model, f"{name}：モデル", data["model"])
        report(not tools & {"Agent", "Skill"}, f"{name}：ほかの役割やスキルを呼ばない")
        report(bool(tools & {"Write", "Edit"}) == writes, f"{name}：検査役は書き込む道具を持たない", data["tools"])

    print("\nスキル")
    for name, data in sorted(skills.items()):
        report(data["name"] == name and len(data["description"]) <= 1024, f"{name}：名前と説明")
        report((data.get("user-invocable") is False) == (name not in ("new", "change", "publish")), f"{name}：メニューに出すのは3つだけ")
    known = set(skills) | set(agents)
    for path in sorted(PLUGIN.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        missing = {n for n in re.findall(r"courseware:([\w-]+)", text) if n not in known}
        missing |= {link for link in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+)", text)
                    if not (PLUGIN / "skills" / path.relative_to(PLUGIN / "skills").parts[0] / link).exists()}
        if missing:
            report(False, f"{path.relative_to(PLUGIN)}：呼び出し先がある", "、".join(sorted(missing)))
    report(True, "呼び出し先とファイルを確かめた")

    print(f"\n{len(failures)}件の不合格: {failures}" if failures else "\nすべて合格しました")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()

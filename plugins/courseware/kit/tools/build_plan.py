"""計画の一覧ページを作る。quarto render の前に自動で実行される。

_plan/ の素材の棚卸し、知識マップ、ユニット一覧、ライブラリの一覧を読み、
ID を名前に置き換えて、章ごとの知識マップとユニットのカードを1ページにまとめる。
計画の正本は _plan/ の表で、このページは見るためだけのもの。

使い方: python _kit/tools/build_plan.py（教材リポジトリのルートで実行）
出力:   plan.qmd（Gitに入れない。quarto preview で /plan.html を開いて見る）
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_contract import CHAPTERS, CONCEPTS, LIBRARIES, MATERIALS, UNITS, read_table, split  # noqa: E402

OUTPUT = Path("plan.qmd")
HEAD = """---
title: "計画の一覧"
toc: false
search: false
page-layout: full
format:
  html:
    mermaid:
      theme: neutral
---

<!-- build_plan.py で作ったファイル。手で編集しない -->

::: {.plan-note}
`_plan/` の表から作ったページです。計画を直したら、ビルドし直すと反映されます。
:::

"""
# 図の書式。色はページの灰色にそろえる。名前は折り返さない（囲みの名前が箱に重ならないように）
INIT = ('%%{init: {"flowchart": {"wrappingWidth": 1000, "nodeSpacing": 30, "rankSpacing": 40, '
        '"subGraphTitleMargin": {"top": 4, "bottom": 18}}}}%%')
CLASSES = """  classDef concept fill:#ffffff,stroke:#adb5bd,color:#212529
  classDef outside fill:#f1f3f5,stroke:#ced4da,color:#6c757d,stroke-dasharray:3 3
"""
GROUP = "fill:#f8f9fa,stroke:#dee2e6,color:#495057"


def table(spec):
    path, _, columns = spec
    file = Path(path)
    return read_table(file.read_text(encoding="utf-8"), columns) if file.exists() else None


def label(text):
    """図の箱の文字。引用符と山かっこは全角にする。"""
    return text.replace('"', "＂").replace("<", "＜").replace(">", "＞")


def node(name):
    return name.replace("-", "_")


class Plan:
    def __init__(self):
        self.materials = {row["ID"]: row for row in table(MATERIALS) or []}
        self.concepts = {row["ID"]: row for row in table(CONCEPTS) or []}
        self.chapters = table(CHAPTERS) or []
        self.units = table(UNITS) or []
        self.libraries = table(LIBRARIES) or []
        self.unit_of = {c: u["ID"] for u in self.units for c in split(u.get("概念", ""))}
        self.used = {m for u in self.units for m in split(u.get("素材", ""))}

    def name(self, kind, key):
        source = self.materials if kind == "素材" else self.concepts
        return source.get(key, {}).get(kind, key)

    def must(self, key):
        return self.materials.get(key, {}).get("扱い") == "必ず入れる"

    def before(self, unit):
        """このユニットの概念が前提にする、ほかのユニット。"""
        found = []
        for c in split(unit.get("概念", "")):
            for p in split(self.concepts.get(c, {}).get("前提", "")):
                other = self.unit_of.get(p)
                if other and other != unit["ID"] and other not in found:
                    found.append(other)
        return found

    def title(self, unit_id):
        return next((u["タイトル"] for u in self.units if u["ID"] == unit_id), unit_id)

    # ページの部分

    def summary(self):
        left = [m for m, row in self.materials.items() if row["扱い"] != "入れない" and m not in self.used]
        boxes = [(len(self.chapters), "章"), (len(self.units), "ユニット"), (len(self.concepts), "概念"),
                 (f"{sum(self.must(m) for m in self.materials)} / {len(self.materials)}", "必ず入れる素材 / 素材")]
        if self.units:
            boxes.append((len(left), "どこにも入らない素材"))
        cells = "".join(f'<div><b>{value}</b><span>{text}</span></div>' for value, text in boxes)
        return f"::: {{.plan-summary}}\n{cells}\n:::\n\n"

    def direction(self, ids):
        """前提の段の数が横に並ぶ数より多ければ上から下、そうでなければ左から右に描く。"""
        depth = {}

        def level(c):
            if c not in depth:
                depth[c] = 0  # 輪になっていても止まるように、先に入れておく
                depth[c] = 1 + max((level(p) for p in split(self.concepts[c]["前提"]) if p in ids), default=-1)
            return depth[c]

        levels = [level(c) for c in ids]
        widest = max(levels.count(n) for n in set(levels))
        return "TB" if max(levels) + 1 > widest * 1.5 else "LR"

    def concept_map(self, ids, groups):
        """概念を groups（[(囲みの名前, 囲みのID, [概念])]）で囲み、前提を矢印で結ぶ。"""
        lines = ["::: {.plan-map}", "```{mermaid}", INIT, f"flowchart {self.direction(ids)}", CLASSES.rstrip("\n")]
        outside = sorted({p for c in ids for p in split(self.concepts[c]["前提"]) if p not in ids},
                         key=lambda k: int(k[1:]))
        for p in outside:
            lines.append(f'  {p}["{label(self.name("概念", p))}（前の章）"]:::outside')
        for name, key, members in groups:
            if name:
                lines.append(f'  subgraph {node(key)}["{label(name)}"]')
            for c in members:
                lines.append(f'    {c}["{label(self.name("概念", c))}"]:::concept')
            if name:
                lines += ["  end", f"  style {node(key)} {GROUP}"]
        for c in ids:
            for p in split(self.concepts[c]["前提"]):
                lines.append(f"  {p} --> {c}")
        return "\n".join(lines + ["```", ":::", ""]) + "\n"

    def card(self, unit):
        concepts = "、".join(self.name("概念", c) for c in split(unit["概念"]))
        tags = "".join(f'<span class="plan-tag{" must" if self.must(m) else ""}">{self.name("素材", m)}</span>'
                       for m in split(unit["素材"]))
        before = "、".join(self.title(u) for u in self.before(unit)) or "なし"
        return (f'<div class="plan-card">\n<h4>{unit["タイトル"]}</h4>\n'
                f'<div class="plan-meta"><span>{unit["ID"]}</span>'
                f'<span class="plan-priority p-{unit["優先度"]}">優先度 {unit["優先度"]}</span></div>\n'
                f'<p>{unit["狙い"]}</p>\n<dl><dt>学ぶ概念</dt><dd>{concepts}</dd>'
                f'<dt>使う素材</dt><dd>{tags}</dd><dt>先に学ぶユニット</dt><dd>{before}</dd></dl>\n</div>\n')

    def by_chapter(self):
        text = ""
        for i, chapter in enumerate(self.chapters, 1):
            units = [u for u in self.units if u["章"] == chapter["章"]]
            ids = [c for u in units for c in split(u["概念"]) if c in self.concepts]
            groups = [(u["タイトル"], u["ID"], [c for c in split(u["概念"]) if c in self.concepts]) for u in units]
            text += f'## {i}　{chapter["章"]}\n\n{chapter["説明"]}\n\n'
            if ids:
                text += "概念を、学ぶユニットごとに囲みました。矢印は前提の関係です。\n\n" + self.concept_map(ids, groups)
            text += "::: {.plan-cards}\n" + "".join(self.card(u) for u in units) + ":::\n\n"
        return text

    def materials_table(self):
        rows = "".join(f'| {row["素材"]} | {row["扱い"]} | {row["出どころ"]} |\n' for row in self.materials.values())
        return "## 素材\n\n| 素材 | 扱い | 出どころ |\n| --- | --- | --- |\n" + rows + "\n"

    def leftovers(self):
        left = [m for m, row in self.materials.items() if row["扱い"] != "入れない" and m not in self.used]
        excluded = [m for m, row in self.materials.items() if row["扱い"] == "入れない"]

        def items(keys, cls=""):
            return "".join(f'- [{self.name("素材", m)}]{{{cls}}}（{self.materials[m]["扱い"]}）\n'
                           for m in keys) or "なし\n"

        return (f"## どこにも入らない素材\n\n{items(left, '.plan-warn')}\n"
                f"## 入れない素材\n\n{items(excluded)}\n")

    def libraries_table(self):
        rows = [r for r in self.libraries if r.get("ライブラリ")]
        if not rows:
            return ""
        body = "".join(f'| {r["ライブラリ"]} | {r["用途"]} | {r["使うユニット"]} | {r["ライセンス"]} |\n' for r in rows)
        return "## ライブラリ\n\n| ライブラリ | 用途 | 使うユニット | ライセンス |\n| --- | --- | --- | --- |\n" + body + "\n"

    def page(self):
        if not self.materials:
            return HEAD + "まだ計画がありません。`/courseware:new` で、素材の棚卸しから始めます。\n"
        text = HEAD + self.summary()
        if self.units:
            text += self.by_chapter() + self.leftovers()
        else:
            if self.concepts:
                ids = list(self.concepts)
                text += "## 知識マップ\n\n矢印は前提の関係です。\n\n" + self.concept_map(ids, [("", "all", ids)])
            text += self.materials_table()
        return text + self.libraries_table()


def main():
    text = Plan().page()
    if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != text:
        OUTPUT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()

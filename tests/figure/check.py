"""図の作り方（作図役、figure-static、色の表、check_figure.py、pick_figure.py）を確かめる。

- 作図役の定義と、スキル、指示書のひな形の書き方
- 色の表（palette.json）：試作の配色と同じか、系列の色を3種類の色覚でも見分けられるか
- 見本の図（試作の2つの構成図とグラフ）を、約束どおりライト用とダーク用に作れて、検査に通るか
- わざと崩した図が、検査で落ちるか
- 3案から1つを確定すると、ダーク用ができて案が消え、ほかの図が変わらないか。案がGitに入らないか

使い方: python tests/figure/check.py [--out 画像の出力先]
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/courseware"
KIT = PLUGIN / "kit"
FIGURES = Path(__file__).resolve().parent / "figures"
sys.path.insert(0, str(KIT / "tools"))
sys.path.insert(0, str(FIGURES))
from build_theme import palette  # noqa: E402
from check_figure import MIN_DELTA, closest  # noqa: E402

# 試作の配色（prototype/d2/theme/palette-*.d2、ベースカラー #0047ab）
PROTOTYPE = {"group-bg": "#f0f4fa", "group-line": "#bfd1ea", "group-label": "#003989", "card-line": "#8cacd9",
             "layer-3": "#002e6f", "layer-2-bg": "#e6edf7", "line": "#336cbc", "ctl": "#80a3d5"}
SAMPLES = ("data-flow", "operations", "ttl")
GIT_USER = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


def report(ok, label, detail=""):
    print(f"  {'OK' if ok else 'NG'}  {label}")
    if not ok:
        print("      " + str(detail).replace("\n", "\n      ")[:2000])
        report.failed = True


report.failed = False


def run(*args, cwd=None):
    return subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True, text=True, cwd=cwd)


def git(work, *args):
    return subprocess.run(["git", *args], cwd=work, capture_output=True, text=True, check=True).stdout


def front(path):
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    return (yaml.safe_load(match.group(1)), match.group(2)) if match else ({}, text)


def digest(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def check_definitions():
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
    report("3回" in body and "3案" in body and "ダーク用" in body, "直す回数、3案、ダーク用を作らないことを書いている")

    print("\n静的な図のスキル")
    skill, text = front(PLUGIN / "skills/figure-static/SKILL.md")
    report(skill.get("name") == "figure-static" and skill.get("user-invocable") is False,
           "名前が figure-static で、ユーザーは直接呼ばない", skill)
    for tool in sorted(set(re.findall(r"_kit/tools/([\w]+\.py)", text))):
        report((KIT / "tools" / tool).exists(), f"手順のスクリプト {tool} がキットにある")
    for link in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w/.-]+)", text):
        report((PLUGIN / "skills/figure-static" / link).exists(), f"参照 {link} がある")
    report("--mode light" in text and "candidates/" in text and "palette.json" in text,
           "約束（--mode、案の置き場所、色の表）を書いている")
    # D2 をやめたことを説明する文と、古い原稿を見つける処理だけは残してよい
    allowed = re.compile(r"D2 などの[^。]*。|D2 の原稿[^\"]*|D2 は使えなくなった|D2 で描いた図|\*\.d2")
    words = re.compile(r"\bD2\b|\.d2\b|build_chart|check_chart|build_d2|check_d2|COLORS\[")
    left = [str(p.relative_to(PLUGIN)) for p in PLUGIN.rglob("*")
            if p.suffix in (".md", ".py", ".json", ".yml") and words.search(allowed.sub("", p.read_text(encoding="utf-8")))]
    report(not left, "プラグインに、D2 と作図のプログラムの記述が残っていない", left)
    report(not (KIT / "d2").exists() and not (KIT / "tools/build_chart.py").exists(), "D2 の道具と build_chart.py がない")

    print("\n指示書のひな形")
    brief = (PLUGIN / "templates/figure/brief.md").read_text(encoding="utf-8")
    for heading in ("伝えたいこと", "図を見たあとに説明できてほしいこと", "必ず含める情報", "図にする理由", "本文で説明すること"):
        report(f"## {heading}" in brief, f"見出し「{heading}」がある")
    for row in ("ユニット", "置く節", "種類の目安", "使うデータ"):
        report(f"| {row} |" in brief, f"項目「{row}」がある")


def check_palette():
    print("\n色の表")
    tokens = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))
    colors = palette(tokens)
    light, dark = colors["light"]["diagram"], colors["dark"]["diagram"]
    report(all(light[k] == v for k, v in PROTOTYPE.items()), "構成図のライトの色が試作と同じ",
           {k: (light[k], v) for k, v in PROTOTYPE.items() if light[k] != v})
    report(set(light) == set(dark), "構成図のライトとダークで同じ名前の色がそろう", set(light) ^ set(dark))
    report(dark["layer-2"] == dark["accent"] != light["accent"], "ダークの強調は、ページのダークの強調色と同じ明るさ")
    chart = colors["light"]["chart"]
    report(chart["accent"] == tokens["baseColor"], "グラフのライトの強調はベースカラー")
    report(chart["ink"] == "#495057" and chart["axis"] == "#adb5bd", "グラフの黒系の基準色と軸線が設計書どおり")
    for base in tokens["baseColorOptions"]:
        tried = palette(dict(tokens, baseColor=base))
        for mode in ("light", "dark"):
            worst = min(closest(tried[mode]["chart"]["series"]).values())
            report(worst[0] >= MIN_DELTA, f"{base} の{mode}で、系列の4色を3種類の色覚でも見分けられる（最小 {worst[0]:.1f}）", worst)


def course(tmp):
    """見本の教材を作る（キット、色の表、.gitignore、Git）。"""
    work = tmp / "course"
    work.mkdir()
    shutil.copytree(KIT, work / "_kit", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(PLUGIN / "templates/site/.gitignore", work / ".gitignore")
    r = run(work / "_kit/tools/build_theme.py", cwd=work)
    assert r.returncode == 0, r.stderr
    git(work, "init", "-q")
    git(work, "add", "-A")
    git(work, *GIT_USER, "commit", "-qm", "init")
    report(not git(work, "ls-files", "_kit/palette.json"), "色の表（palette.json）は Git に入らない")
    return work


def check_samples(work, shots):
    print("\n見本の図（試作の2つの構成図とグラフ）")
    out = work / "out"
    for name in SAMPLES:
        for mode in ("light", "dark"):
            r = run(FIGURES / f"{name}.py", "--mode", mode, "--out", out, cwd=work)
            report(r.returncode == 0 and (out / f"{name}-{mode}.svg").exists(), f"{name} の{mode}を約束どおり書き出せる", r.stderr)
    first = (out / "ttl-light.svg").read_text(encoding="utf-8")
    run(FIGURES / "ttl.py", "--mode", "light", "--out", out, cwd=work)
    report(first == (out / "ttl-light.svg").read_text(encoding="utf-8"), "作り直しても同じファイルになる")
    report("<text" in first and "@font-face" in first, "文字が <text> のまま残り、書体が埋め込まれている")
    files = sorted(out.glob("*.svg"))
    r = run(work / "_kit/tools/check_figure.py", *files, "--shot", shots, cwd=work)
    report(r.returncode == 0 and r.stdout.count(": 合格") == len(files) == 6, "6枚とも検査に合格する", r.stdout + r.stderr)
    shot = shots / "data-flow-dark.png"
    size = struct.unpack(">II", shot.read_bytes()[16:24]) if shot.exists() else (0, 0)
    report(size[0] >= 760 and size[1] >= 300, "--shot で、図が写った画像を保存する", size)
    return out


def check_steps(work, out, shots):
    """試作の畳み込みをコマ送りの部品で作り直した図と、その崩した形を調べる。"""
    print("\nコマ送りの図")
    for mode in ("light", "dark"):
        r = run(FIGURES / "convolution.py", "--mode", mode, "--out", out, cwd=work)
        report(r.returncode == 0, f"畳み込みの図の{mode}を書き出せる", r.stderr)
    files = [out / f"convolution-{mode}.svg" for mode in ("light", "dark")]
    r = run(work / "_kit/tools/check_figure.py", *files, "--shot", shots, cwd=work)
    report(r.returncode == 0 and r.stdout.count("コマ送り 29コマ") == 2, "3つの場合の29コマが、すべて検査に合格する", r.stdout + r.stderr)
    shot = shots / "convolution-light.png"
    size = struct.unpack(">II", shot.read_bytes()[16:24]) if shot.exists() else (0, 0)
    report(size[0] > 900 and size[1] > 4000, "--shot の画像に、すべてのコマが並ぶ", size)

    source = files[0].read_text(encoding="utf-8")
    edits = {
        "説明がJSONでない": (lambda s: re.sub(r"data-steps='[^']*'", 'data-steps="あ"', s), "data-steps は、コマの説明を"),
        "番号が多い": (lambda s: s.replace('data-step="16"', 'data-step="99"'), 'data-step="99" は'),
        "知らない場合": (lambda s: s.replace('data-case="ストライド2"', 'data-case="別"', 1), 'data-case="別" が'),
        "同じコマ": (lambda s: re.sub(r' data-step="\d+-?"', "", s), "前のコマと同じです"),
        "最初に見えるコマ": (lambda s: s.replace(' display="none"', "", 1), "最後のコマになりません"),
        "小さい文字のコマ": (lambda s: s.replace('font-size="14"', 'font-size="13"', 1), "14px以上"),
        "広い幅": (lambda s: s.replace('width="474"', 'width="600"', 1), "480px以下"),
    }
    bad = work / "bad-steps"
    bad.mkdir()
    for label, (edit, message) in edits.items():
        changed = edit(source)
        path = bad / f"{label}-light.svg"
        path.write_text(changed, encoding="utf-8")
        r = run(work / "_kit/tools/check_figure.py", path, cwd=work)
        report(changed != source and r.returncode == 1 and message in r.stdout, f"{label}が検査で落ちる（{message}）", (r.stdout + r.stderr)[:600])


VIDEO = """from kit_scene import *


class F2(KitScene):
    def construct(self):
        card = VGroup(self.box(200, 120, 200, 80), self.text("イメージ", 300, 160))
        self.scene()
        self.play(FadeIn(card))
        self.scene()
        self.play(card.animate.shift(RIGHT * 0.5))
"""
VIDEO_BRIEF = "# F2 の指示書\n\n## 場面の説明\n\n1. 1つ目の説明です。\n2. `docker run` で動かします。\n\n## 図にする理由\n\n1. ちがう一覧\n"


def check_video(work):
    """小さな動画を、下見、検査、確定の順に作る。Manim が要る（setup_env.py --manim）。"""
    print("\n動画")
    unit = work / "lecture/01-v"
    folder = unit / "_figures/F2"
    folder.mkdir(parents=True)
    (folder / "brief.md").write_text(VIDEO_BRIEF, encoding="utf-8")
    source = folder / "F2.py"

    def draft(text):
        source.write_text(text, encoding="utf-8")
        return run(work / "_kit/tools/render_video.py", "lecture/01-v", "F2", "--draft", cwd=work)

    r = draft(VIDEO)
    report(r.returncode == 0 and "合格" in r.stdout and "2場面" in r.stdout and not (unit / "assets").exists(), "下見は合格し、assets/ に書かない", r.stdout + r.stderr)
    second = "        self.scene()\n        self.play(card.animate"
    broken = {
        "場面の数": (VIDEO.replace(second, "        self.play(card.animate"), "数をそろえてください"),
        "端に近い": (VIDEO.replace("RIGHT * 0.5", "RIGHT * 2.3"), "場面2: 部品が画面の端に近すぎます"),
        "小さい文字": (VIDEO.replace("300, 160)", "300, 160, 12)"), "場面1、場面2: 文字の大きさ"),
        "重なる文字": (VIDEO.replace("300, 160))", "300, 160), self.text(\"重なり\", 310, 162))"), "文字が重なっています"),
        "表にない色": (VIDEO.replace("RIGHT * 0.5)", "RIGHT * 0.5).set_fill(\"#ff0000\")"), "色の表にない色 #ff0000"),
    }
    with ThreadPoolExecutor(3) as pool:  # 原稿の場所を分けて、同時に調べる
        def one(item):
            label, (text, message) = item
            place = work / f"lecture/02-{len(label)}-{abs(hash(label))}/_figures/F2"
            place.mkdir(parents=True)
            shutil.copy2(folder / "brief.md", place)
            (place / "F2.py").write_text(text, encoding="utf-8")
            return label, message, run(work / "_kit/tools/render_video.py", place.parents[1].relative_to(work), "F2", "--draft", cwd=work)
        for label, message, r in pool.map(one, broken.items()):
            report(r.returncode == 1 and message in r.stdout, f"{label}が検査で落ちる（{message}）", r.stdout + r.stderr)
    for path in work.glob("lecture/02-*"):
        shutil.rmtree(path)

    # 「場面の説明」がなければ、動きだけの動画になる
    place = work / "lecture/03-motion/_figures/F2"
    place.mkdir(parents=True)
    (place / "brief.md").write_text(VIDEO_BRIEF.split("## 場面の説明")[0], encoding="utf-8")
    motion = VIDEO.replace("        self.scene()\n", "")
    for label, text, code, message in (
        ("動きだけの動画と数式", motion + '        self.play(FadeIn(self.formula(r"\\sigma(W\\boldsymbol{x})", 300, 280)))\n', 0, "動きだけ"),
        ("動きだけの動画の余白", motion.replace("RIGHT * 0.5", "RIGHT * 2.3"), 1, "秒: 部品が画面の端に近すぎます"),
        ("動きだけの動画での scene()", VIDEO, 1, "数をそろえてください"),
    ):
        (place / "F2.py").write_text(text, encoding="utf-8")
        r = run(work / "_kit/tools/render_video.py", "lecture/03-motion", "F2", "--draft", cwd=work)
        report(r.returncode == code and message in r.stdout, f"{label}（{message}）", r.stdout + r.stderr)
    info = json.loads((Path(tempfile.gettempdir()) / "courseware-video/03-motion/main/F2.json").read_text(encoding="utf-8"))
    report(info["loop"] is True and info["scenes"] == [], "動きだけの動画は、繰り返す指定になる", info)
    shutil.rmtree(place.parents[1])

    chosen = folder / "candidates/b"
    chosen.mkdir(parents=True)
    (chosen / "F2.py").write_text(VIDEO.replace("イメージ", "案b"), encoding="utf-8")
    (chosen / "F2-sheet.png").write_bytes(b"x")
    r = run(work / "_kit/tools/pick_figure.py", "lecture/01-v", "F2", "b", cwd=work)
    names = sorted(p.name for p in (unit / "assets").glob("*")) if (unit / "assets").exists() else []
    report(r.returncode == 0 and names == ["F2-dark.mp4", "F2-dark.png", "F2-light.mp4", "F2-light.png", "F2.json"], "確定すると、2本の動画、静止画、場面の説明ができる", (names, r.stdout + r.stderr))
    if names:
        info = json.loads((unit / "assets/F2.json").read_text(encoding="utf-8"))
        report([s["text"] for s in info["scenes"]] == ["1つ目の説明です。", "`docker run` で動かします。"] and info["scenes"][1]["time"] >= 1.9, "場面の説明と時刻が入る", info)
        data = (unit / "assets/F2-light.mp4").read_bytes()
        report(0 < data.find(b"moov") < data.find(b"mdat"), "読み込みの途中から再生できる形になっている")
        report((unit / "assets/F2-light.png").read_bytes() != (unit / "assets/F2-dark.png").read_bytes(), "ライト用とダーク用で色が違う")
    report("案b" in source.read_text(encoding="utf-8") and not (folder / "candidates").exists() and not list(folder.glob("*.png")), "選んだ原稿だけが残る")


def small(work, name, build):
    """小さな構成図を作って保存し、パスを返す。"""
    from common import Canvas, palette as colors

    cv = Canvas("diagram")
    size = build(cv, colors("light", "diagram"))
    path = work / "bad" / f"{name}-light.svg"
    cv.save(path, *size)
    return path


def box(cv, c, x, y, w, h, *lines, step=22.5, group=False):
    fill, line = (c["group-bg"], c["group-line"]) if group else (c["card"], c["card-line"])
    cv.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{line}"/>')
    for i, text in enumerate(lines):
        cv.text(x + 16, y + 31 + i * step, text, fill=c["ink"])


def check_broken(work, out):
    print("\n崩した図")
    os.chdir(work)  # 見本の小道具は、教材のルートから色の表を読む
    source = (out / "data-flow-light.svg").read_text(encoding="utf-8")
    bad = work / "bad"
    bad.mkdir()
    edits = {
        "種類がない": (lambda s: s.replace(' data-kind="diagram"', ""), "data-kind"),
        "幅が pt": (lambda s: re.sub(r'width="(\d+)"', r'width="\1pt"', s, count=1), "px の数で書いてください"),
        "幅が広い": (lambda s: re.sub(r'width="760" height="(\d+)" viewBox="0 0 760', r'width="900" height="\1" viewBox="0 0 900',
                                     s, count=1), "表示幅 760px より広い"),
        "表にない色": (lambda s: s.replace('stroke="', 'stroke="#ff0000" data-x="', 1), "色の表にない色 #ff0000"),
        "外のファイル": (lambda s: s.replace("<style>", '<image href="icons/a.svg" x="0" y="0" width="1" height="1"/><style>', 1),
                    "外のファイル「icons/a.svg」"),
        "小さい文字": (lambda s: s.replace('font-size="13"', 'font-size="9"', 1), "文字が小さすぎます"),
        "書体がない": (lambda s: re.sub(r"@font-face\{[^}]*\}", "", s), "埋め込まれていません"),
        "書体に文字がない": (lambda s: s.replace(">ロード<", ">ロード鬱<", 1), "使った文字が入っていません: 鬱"),
        "はみ出し": (lambda s: s.replace('>ロード<', ' dx="700">ロード<', 1), "はみ出しています"),
    }
    for label, (edit, message) in edits.items():
        changed = edit(source)
        if changed == source:
            report(False, f"{label}：図を崩せた", "置き換えが効いていない")
            continue
        path = bad / f"{label}-light.svg"
        path.write_text(changed, encoding="utf-8")
        r = run(work / "_kit/tools/check_figure.py", path)
        report(r.returncode == 1 and message in r.stdout, f"{label}が検査で落ちる（{message}）", r.stdout + r.stderr)

    layouts = {
        "狭い余白": (lambda cv, c: (box(cv, c, 4, 4, 120, 50, "とても長い名前の箱です"), (300, 60))[1], "文字と枠の余白が狭い"),
        "文字の重なり": (lambda cv, c: (box(cv, c, 20, 20, 200, 80, "1行目", "2行目", step=6), (240, 120))[1], "文字が重なっています"),
        "端の余白": (lambda cv, c: (box(cv, c, 20, 4, 200, 80, "1行目", "2行目"), (240, 104))[1], "図の端の余白が狭い"),
        "行間": (lambda cv, c: (box(cv, c, 4, 4, 200, 80, "1行目", "2行目", step=16), (220, 90))[1], "行間が狭い"),
    }
    for label, (build, message) in layouts.items():
        r = run(work / "_kit/tools/check_figure.py", small(work, label, build))
        report(r.returncode == 1 and message in r.stdout, f"{label}が検査で落ちる（{message}）", r.stdout + r.stderr)
    good = small(work, "正しい", lambda cv, c: (box(cv, c, 20, 20, 200, 80, "1行目", "2行目"), (240, 120))[1])
    r = run(work / "_kit/tools/check_figure.py", good)
    report(r.returncode == 0, "正しい小さな構成図は合格する", r.stdout + r.stderr)
    free = small(work, "自由な形", lambda cv, c: (box(cv, c, 20, 20, 300, 120, "外", group=True), box(cv, c, 26, 60, 120, 50, "箱A"),
                                              box(cv, c, 146, 60, 120, 50, "箱B"), (340, 160))[3])
    r = run(work / "_kit/tools/check_figure.py", free)
    report(r.returncode == 0, "箱が接していても、並べ方は指摘しない", r.stdout + r.stderr)

    table = work / "_kit/palette.json"
    original = table.read_text(encoding="utf-8")
    colors = json.loads(original)
    colors["light"]["chart"]["series"][1] = "#0a4fb0"
    table.write_text(json.dumps(colors), encoding="utf-8")
    series = colors["light"]["chart"]["series"]
    marks = "".join(f'<rect x="{1 + 3 * i}" y="1" width="2" height="2" fill="{color}"/>' for i, color in enumerate(series[:2]))
    path = bad / "色覚-light.svg"
    path.write_text((out / "ttl-light.svg").read_text(encoding="utf-8").replace("</svg>", marks + "</svg>"), encoding="utf-8")
    r = run(work / "_kit/tools/check_figure.py", path)
    report(r.returncode == 1 and "色覚で" in r.stdout, "系列の色が近いグラフが検査で落ちる（色覚）", r.stdout + r.stderr)
    table.write_text(original, encoding="utf-8")
    shutil.rmtree(bad)
    shutil.rmtree(out)


def check_pick(work):
    print("\n3案から確定する")
    unit = work / "lecture/01-x"
    f1, f2 = unit / "_figures/F1", unit / "_figures/F2"
    for folder, sample in ((f1, "data-flow"), (f2, "ttl")):
        folder.mkdir(parents=True)
        shutil.copy(FIGURES / f"{sample}.py", folder / f"{folder.name}.py")
        shutil.copy(FIGURES / "common.py", folder / "common.py")
        (folder / "brief.md").write_text("# 指示書\n", encoding="utf-8")
    r = run(f1 / "F1.py", "--mode", "light", "--out", unit / "assets", cwd=work)
    report(r.returncode == 0 and sorted(p.name for p in (unit / "assets").iterdir()) == ["F1-light.svg"],
           "最初の1案は、ライト用だけを書き出す", r.stderr)
    r = run(work / "_kit/tools/pick_figure.py", "lecture/01-x", "F2", cwd=work)
    report(r.returncode == 0 and (unit / "assets/F2-dark.svg").exists(), "案を作らずに確定すると、ダーク用ができる", r.stdout + r.stderr)
    r = run(work / "_kit/tools/pick_figure.py", "lecture/01-x", "F1", cwd=work)
    report(r.returncode == 0 and (unit / "assets/F1-dark.svg").exists(), "F1 も確定できる", r.stdout + r.stderr)
    git(work, "add", "-A")
    git(work, *GIT_USER, "commit", "-qm", "figures")

    for name, sample in (("a", "data-flow"), ("b", "operations"), ("c", "data-flow")):
        folder = f1 / "candidates" / name
        folder.mkdir(parents=True)
        shutil.copy(FIGURES / f"{sample}.py", folder / "F1.py")
        shutil.copy(FIGURES / "common.py", folder / "common.py")
        (folder / "icons").mkdir()
        (folder / "icons" / f"{name}.svg").write_text("<svg/>\n", encoding="utf-8")
        r = run(folder / "F1.py", "--mode", "light", "--out", folder, cwd=work)
        report(r.returncode == 0 and (folder / "F1-light.svg").exists() and not (folder / "F1-dark.svg").exists(),
               f"案 {name} はライト用だけを案のフォルダに書き出す", r.stderr)
    status = git(work, "status", "--porcelain")
    report(status == "", "3案があっても、Git には何も出ない（candidates/ は管理外）", status)

    before = {k: v for k, v in digest(unit).items() if "F2" in k}
    r = run(work / "_kit/tools/pick_figure.py", "lecture/01-x", "F1", "b", cwd=work)
    report(r.returncode == 0, "案 b で確定できる", r.stdout + r.stderr)
    report((f1 / "F1.py").read_text(encoding="utf-8") == (FIGURES / "operations.py").read_text(encoding="utf-8"),
           "選んだ案の原稿が _figures/F1/ に入る")
    report([p.name for p in (f1 / "icons").iterdir()] == ["b.svg"], "選んだ案のアイコンだけが入る")
    report(not (f1 / "candidates").exists(), "ほかの案（candidates/）が消える")
    report((unit / "assets/F1-dark.svg").exists() and not (f1 / "F1-light.svg").exists(), "ダーク用ができ、案の出力は写さない")
    after = {k: v for k, v in digest(unit).items() if "F2" in k}
    report(before == after, "ほかの図（F2）のファイルは変わらない", set(before.items()) ^ set(after.items()))
    changed = sorted(line[3:] for line in git(work, "status", "--porcelain").splitlines())
    report(changed == ["lecture/01-x/_figures/F1/F1.py", "lecture/01-x/_figures/F1/icons/", "lecture/01-x/assets/F1-dark.svg", "lecture/01-x/assets/F1-light.svg"],
           "Git に出るのは、確定した図の原稿と出力だけ", changed)

    folder = f1 / "candidates/a"
    folder.mkdir(parents=True)
    (folder / "F1.py").write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
    r = run(work / "_kit/tools/pick_figure.py", "lecture/01-x", "F1", "a", cwd=work)
    report(r.returncode == 1 and (f1 / "candidates").exists(), "書き出せない案では確定せず、案を消さない", r.stdout + r.stderr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, help="検査の画像の出力先（省くと一時フォルダ）")
    args = parser.parse_args()
    check_definitions()
    check_palette()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        work = course(tmp)
        shots = args.out.resolve() if args.out else tmp / "shots"
        out = check_samples(work, shots)
        check_steps(work, out, shots)
        check_video(work)
        check_broken(work, out)
        check_pick(work)
        os.chdir(ROOT)
    if report.failed:
        sys.exit("\n合格しなかった項目があります")
    print("\nすべて合格しました")


if __name__ == "__main__":
    main()

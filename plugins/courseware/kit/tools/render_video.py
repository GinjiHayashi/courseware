"""動画（Manim）を書き出して、読みやすさを調べる。

原稿は _figures/<図ID>/<図ID>.py。_figures/<図ID>/brief.md に「場面の説明」があれば、説明の付く動画になる。
なければ、動きだけを見せる短い動画になり、ページでは操作しなくても繰り返し再生される。

使い方（教材のルートで実行する）:
  python _kit/tools/render_video.py lecture/01-ip F2 --draft … 下見。小さく粗い動画と、途中の画面を並べた画像だけを作る
  python _kit/tools/render_video.py lecture/01-ip F2         … ライト用の1案目を、本番の画質で assets/ に書き出す
  python _kit/tools/render_video.py lecture/01-ip F2 --candidate a [--draft] … 案 a を、案のフォルダに書き出す

ライト用だけを書き出す。確定とダーク用は pick_figure.py で行う。
作るもの: <図ID>-light.mp4、<図ID>-light.png（再生する前に見える、最後の画像）、<図ID>.json（場面の時刻と説明）、
<図ID>-sheet.png（途中の画面を並べた画像。assets/ には置かず、保存先を表示する）
直すところがあれば、終了コード1を返す。
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
MANIM = Path("/opt/courseware-manim/bin/python")  # setup_env.py --manim が入れる場所
SECONDS_MAX, MOTION_MAX = 60, 20  # 説明の付く動画と、動きだけの動画
SIZE_MAX = 8 * 2**20


def is_video(script):
    return bool(re.search(r"^from kit_scene import", script.read_text(encoding="utf-8"), re.M))


def captions(brief):
    """指示書の「場面の説明」を、順に返す。"""
    section = re.search(r"^## 場面の説明\s*\n(.*?)(?=^## |\Z)", brief.read_text(encoding="utf-8"), re.S | re.M)
    return re.findall(r"^\d+\.\s+(.+?)\s*$", section[1], re.M) if section else []


def still(video, second, output, width=None):
    size = ["-vf", f"scale={width}:-2"] if width else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{second:.2f}", "-i", video, "-frames:v", "1", *size, output], check=True)


def render(script, brief, name, mode, out, draft=False):
    """1つの配色を書き出し、(直すところ, 要約) を返す。"""
    if not MANIM.exists():
        sys.exit("Manim が入っていません。python _kit/tools/setup_env.py --manim を実行してください")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg がありません。入れてから、もう一度実行してください")
    if not (KIT / "palette.json").exists():
        sys.exit("_kit/palette.json がありません。先に python _kit/tools/build_theme.py を実行してください")
    words = captions(brief)
    out.mkdir(parents=True, exist_ok=True)
    video = out / f"{name}-{mode}.mp4"
    with tempfile.TemporaryDirectory() as temp:
        made = Path(temp) / video.name
        result = subprocess.run(
            [MANIM, "-B", KIT / "manim/kit_scene.py", script, made, "--captions", json.dumps(words, ensure_ascii=False),
             "--scale", "1" if draft else "2", "--fps", "15" if draft else "60"],
            capture_output=True, text=True, env={**os.environ, "COURSEWARE_MODE": mode})
        if result.returncode or not made.exists():
            sys.exit(f"{script} から動画を作れませんでした\n{(result.stderr or result.stdout).strip()[-3000:]}")
        info = json.loads(result.stdout.strip().splitlines()[-1])
        shutil.copy2(made, video)
    problems = info["problems"]
    limit = SECONDS_MAX if words else MOTION_MAX
    if info["duration"] > limit:
        problems.append(f"動画が{info['duration']:.0f}秒あります（{limit}秒以下）。見せる動きを減らすか、動画を分けてください")
    size = video.stat().st_size
    if size > SIZE_MAX:
        problems.append(f"動画が{size / 2**20:.1f}MBあります（{SIZE_MAX // 2**20}MB以下）")
    still(video, info["duration"] - 0.2, out / f"{name}-{mode}.png")
    scenes = [{"time": t, "text": w} for t, w in zip(info["starts"], words)]
    (out / f"{name}.json").write_text(json.dumps({"duration": info["duration"], "loop": not words, "scenes": scenes}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return problems, f"{info['duration']:.1f}秒、{f'{len(scenes)}場面' if words else '動きだけ'}、{size / 1024:.0f}KB", info


def sheet(video, info, words, output):
    """場面ごとに途中と終わりの2コマを、動きだけの動画では等間隔の12コマを、並べた画像を作る。"""
    import base64
    import html

    from playwright.sync_api import sync_playwright

    parts = [(start, [start + (end - start) * 0.35, end - 0.15], f"<b>場面{n}</b>（{start:.1f}秒から）　{html.escape(text).replace('`', '')}")
             for n, (start, end, text) in enumerate(zip(info["starts"], info["ends"], words), 1)]
    if not words:
        times = [(info["duration"] - 0.2) * k / 11 for k in range(12)]
        parts = [(times[k], times[k:k + 3], "　".join(f"{t:.1f}秒" for t in times[k:k + 3])) for k in range(0, 12, 3)]
    cells = []
    with tempfile.TemporaryDirectory() as temp:
        for _, seconds, title in parts:
            images = []
            for second in seconds:
                shot = Path(temp) / f"{second:.2f}.png"
                still(video, second, shot, 640)
                images.append(f'<img src="data:image/png;base64,{base64.b64encode(shot.read_bytes()).decode()}">')
            cells.append(f"<p>{title}</p><div>{''.join(images)}</div>")
    page_html = ('<style>body{margin:20px;font:15px/1.6 "Noto Sans JP";width:1000px}div{display:flex;gap:12px}p{margin:14px 0 6px}'
                 'img{flex:1;min-width:0;outline:1px solid #8886}</style>' + "".join(cells))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1040, "height": 900})
        page.set_content(page_html)
        page.screenshot(path=str(output), full_page=True)
        browser.close()


def main():
    parser = argparse.ArgumentParser(description="動画を書き出す")
    parser.add_argument("unit", type=Path)
    parser.add_argument("figure")
    parser.add_argument("--candidate")
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    if not Path("_kit").is_dir():
        sys.exit("教材のルート（_kit/ のあるフォルダ）で実行してください")
    folder = args.unit / "_figures" / args.figure
    home = folder / "candidates" / args.candidate if args.candidate else folder
    script, brief = home / f"{args.figure}.py", folder / "brief.md"
    for path in (script, brief):
        if not path.exists():
            sys.exit(f"{path} がありません")
    scratch = Path(tempfile.gettempdir()) / "courseware-video" / args.unit.name / (args.candidate or "main")
    out = scratch if args.draft else home if args.candidate else args.unit / "assets"
    problems, text, info = render(script, brief, args.figure, "light", out, args.draft)
    image = (home if args.candidate else scratch) / f"{args.figure}-sheet.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    sheet(out / f"{args.figure}-light.mp4", info, captions(brief), image)
    print(f"{out / f'{args.figure}-light.mp4'}: {'必ず直すところがあります' if problems else '合格'}\n  {text}")
    for line in problems:
        print(f"  - {line}")
    print(f"  画像: {image}")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()

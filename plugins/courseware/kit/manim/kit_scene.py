"""動画の共通シーン。色、書体、座標、場面の進め方をそろえ、場面の終わりごとに読みやすさを測る。

動画の原稿（_figures/<図ID>/<図ID>.py）は、KitScene を継いだ、図IDと同じ名前のクラスを1つ持つ。

    from kit_scene import *

    class F2(KitScene):
        def construct(self):
            box = self.box(40, 40, 200, 100, "card", "card-line")
            self.scene()                     # 1つ目の場面を始める
            self.play(FadeIn(box))
            self.scene()                     # 前の説明を読む時間を待ってから、2つ目の場面へ
            self.play(box.animate.shift(RIGHT))

指示書に「場面の説明」がない原稿は、動きだけを見せる短い動画になる。scene() を呼ばずに、動きだけを書く。

座標は、左上が (0, 0)、右下が (640, 360) の px で書く。ページでも、この大きさで見える。

実行は _kit/tools/render_video.py が行う。直接は呼ばない。
"""

import argparse
import importlib.util
import json
import os
import re
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=SyntaxWarning)
import svgelements  # noqa: E402
from manim import *  # noqa: E402, F403
from manim.mobject.svg.svg_mobject import VMobjectFromSVGPath  # noqa: E402

WIDTH, HEIGHT = 640, 360
UNIT = 100  # Manim の1は100px。線の太さは、そのまま px になる
EDGE = 20
FONT_MIN, FONT_MAX = 16, 32
FONTS = {"sans": "Noto Sans JP", "mono": "Roboto Mono"}
KIT = Path(__file__).resolve().parent.parent
MODE = os.environ.get("COURSEWARE_MODE", "light")
BACKGROUND = {"light": "#ffffff", "dark": "#222222"}
TABLE = json.loads((KIT / "palette.json").read_text(encoding="utf-8"))[MODE]["diagram"]


def color(name):
    """色の表の名前を、今の配色の色にする。背景の色は background。"""
    return BACKGROUND[MODE] if name == "background" else TABLE[name]


def at(x, y):
    """px の位置を、Manim の座標にする。"""
    return np.array([(x - WIDTH / 2) / UNIT, (HEIGHT / 2 - y) / UNIT, 0])


def reading(words):
    """説明を読むのにかかる秒数。コマ送りの自動再生と同じ式。"""
    return max(2.0, 0.8 + len(words.replace("`", "")) * 0.09)


# 書体を足さない、小さな LaTeX でも動く書き出し方。文字の形と余白は、Manim が測り直す
TEX = TexTemplate(documentclass=r"\documentclass{article}", preamble=r"\usepackage{amsmath}\usepackage{amssymb}\pagestyle{empty}")
FORMULA = 1.063  # MathTex の font_size を、text() の数字の高さにそろえる倍率


class KitScene(Scene):
    captions = []  # 指示書の「場面の説明」。render_video.py が渡す。空なら、動きだけの動画
    icons = None  # 原稿と同じフォルダの icons/

    def setup(self):
        self.camera.background_color = color("background")
        self.started, self.problems = [], []

    # ---- 部品 ----
    def text(self, words, x, y, size=18, fill="ink", bold=False, mono=False, align="center"):
        """文字。(x, y) は、align（left、center、right）の側の、上下の中央。"""
        # 小さい大きさで組むと字間が乱れるので、大きく組んで縮める
        made = Text(words, font=FONTS["mono" if mono else "sans"], weight=BOLD if bold else NORMAL,
                    font_size=size * 7.2, color=color(fill)).scale(0.1)
        made.kit_text, made.kit_size, made.kit_height = words, size, made.height
        made.move_to(at(x, y))
        return made.align_to(at(x, y), {"left": LEFT, "right": RIGHT, "center": ORIGIN}[align])

    def formula(self, tex, x, y, size=24, fill="ink", align="center"):
        """LaTeX の数式。size は、text() の数字と同じ大きさに見える値。tex をリストにすると、部分ごとに動かせる。"""
        parts = [tex] if isinstance(tex, str) else tex
        made = MathTex(*parts, tex_template=TEX, color=color(fill), font_size=size * FORMULA)
        made.kit_text, made.kit_size, made.kit_height = "".join(parts), size, made.height
        made.move_to(at(x, y))
        return made.align_to(at(x, y), {"left": LEFT, "right": RIGHT, "center": ORIGIN}[align])

    def box(self, x, y, w, h, fill="card", line="card-line", stroke=1.5, radius=8, dash=False):
        """角丸の箱。(x, y) は左上。fill か line を None にすると、塗りか線をなくす。"""
        made = RoundedRectangle(width=w / UNIT, height=h / UNIT, corner_radius=min(radius, w / 2, h / 2) / UNIT)
        return self.paint(made.move_to(at(x + w / 2, y + h / 2)), fill, line, stroke, dash)

    def shape(self, points, fill="card", line="card-line", stroke=1.5):
        """px の点を結んだ多角形。"""
        return self.paint(Polygon(*[at(*p) for p in points], joint_type=LineJointType.ROUND), fill, line, stroke)

    def paint(self, made, fill, line, stroke, dash=False):
        made.set_fill(color(fill) if fill else None, opacity=1 if fill else 0)
        made.set_stroke(color(line) if line else None, width=stroke if line else 0)
        if dash and line:
            edge = DashedVMobject(made.copy().set_fill(opacity=0), num_dashes=max(8, round(made.get_arc_length() * UNIT / 9)))
            return VGroup(made.set_stroke(width=0), edge)
        return made

    def icon(self, name, x, y, size=28, line="ink", stroke=2):
        """アイコン。(x, y) は中央。name は、原稿と同じフォルダの icons/<name>.svg。"""
        source = (self.icons / f"{name}.svg").read_text(encoding="utf-8")
        side = float(re.search(r'viewBox="0 0 ([\d.]+)', source)[1])
        paths = [re.search(r'\bd="([^"]+)"', p)[1] for p in re.findall(r"<path[^>]*>", source) if 'stroke="none"' not in p]
        made = VGroup(*[VMobjectFromSVGPath(svgelements.Path(d)) for d in paths])
        # 素材の座標は、左上が原点で下向き。24×24 などの枠の中央を (x, y) に合わせる
        made.shift([-side / 2, -side / 2, 0]).stretch(-1, 1, about_point=ORIGIN).scale(size / side / UNIT, about_point=ORIGIN)
        if "stroke-width" in source:
            made.set_fill(opacity=0).set_stroke(color(line), stroke, 1)
            for part in made:  # 点は、長さのない線として描かれている
                part.set_cap_style(CapStyleType.ROUND)
        else:  # 製品のロゴと、塗りのアイコン
            made.set_fill(color(line), 1).set_stroke(width=0)
        return made.shift(at(x, y))

    # ---- 場面 ----
    def scene(self):
        """次の場面を始める。前の場面の説明を読み終える時間まで待つ。"""
        self.finish_scene()
        self.started.append(self.renderer.time)

    def finish_scene(self):
        if not self.started:
            return
        n = len(self.started)
        words = self.captions[n - 1] if n <= len(self.captions) else ""
        rest = self.started[-1] + reading(words) - self.renderer.time
        self.wait(max(0.6, rest))
        self.measure(f"場面{n}")

    def play(self, *args, **kwargs):
        super().play(*args, **kwargs)
        if not self.captions:  # 場面の区切りがないので、動きが止まるたびに測る
            self.measure(f"{self.renderer.time:.1f}秒")

    def tear_down(self):
        if self.captions or self.started:
            self.finish_scene()
        else:
            self.wait(1.2)  # 結果を見せてから、初めに戻る
        if len(self.started) != len(self.captions):
            self.problems.append(("", f"scene() が{len(self.started)}回、指示書の「場面の説明」が{len(self.captions)}個です。数をそろえてください"))

    def measure(self, place):
        """今見えている部品を測る。place は、指摘に添える場所。"""
        texts, parts = [], []
        for top in self.mobjects:
            for m in top.get_family():
                if getattr(m, "kit_text", None) is not None and any(s.get_fill_opacity() > 0.05 for s in m.get_family() if len(s.points)):
                    texts.append(m)
                elif isinstance(m, VMobject) and len(m.points) and max(m.get_fill_opacity(), m.get_stroke_opacity() if m.get_stroke_width() else 0) > 0.05:
                    parts.append(m)
        allowed = {c.lower() for c in TABLE.values()} | {BACKGROUND[MODE]}
        say = lambda line: self.problems.append((place, line))
        for m in {id(m): m for m in parts}.values():
            used = {m.get_fill_color().to_hex().lower()} if m.get_fill_opacity() > 0.05 else set()
            if m.get_stroke_width() and m.get_stroke_opacity() > 0.05:
                used.add(m.get_stroke_color().to_hex().lower())
            for c in used - allowed:
                say(f"色の表にない色 {c} を使っています")
        for m in [*texts, *parts]:
            left, right = m.get_left()[0] * UNIT + WIDTH / 2, m.get_right()[0] * UNIT + WIDTH / 2
            top, bottom = HEIGHT / 2 - m.get_top()[1] * UNIT, HEIGHT / 2 - m.get_bottom()[1] * UNIT
            gap = min(left, WIDTH - right, top, HEIGHT - bottom)
            if gap < EDGE - 0.6:
                name = f"「{m.kit_text}」" if hasattr(m, "kit_text") else "部品"
                say(f"{name}が画面の端に近すぎます（{gap:.0f}px。四辺とも{EDGE}px以上）")
                break
        for i, m in enumerate(texts):
            size = m.kit_size * m.height / m.kit_height  # 拡大や縮小をしたあとの大きさ
            if not FONT_MIN - 0.1 <= size <= FONT_MAX + 0.1:
                say(f"文字の大きさ: 「{m.kit_text}」{size:.0f}px（{FONT_MIN}〜{FONT_MAX}px）")
            for o in texts[i + 1:]:
                w = min(m.get_right()[0], o.get_right()[0]) - max(m.get_left()[0], o.get_left()[0])
                h = min(m.get_top()[1], o.get_top()[1]) - max(m.get_bottom()[1], o.get_bottom()[1])
                if w > 0.02 and h > min(m.height, o.height) * 0.35:
                    say(f"文字が重なっています: 「{m.kit_text}」と「{o.kit_text}」")


def gather(problems):
    """同じ指摘は、出た場面をまとめて1行にする。"""
    where = {}
    for place, words in problems:
        where.setdefault(words, {})[place] = True
    return [(f"{'、'.join(list(p)[:3])}{f' など{len(p)}か所' if len(p) > 3 else ''}: " if any(p) else "") + words for words, p in where.items()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--captions", type=json.loads, required=True)
    parser.add_argument("--scale", type=float, required=True)
    parser.add_argument("--fps", type=int, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(args.source.stem, args.source)
    module = importlib.util.module_from_spec(spec)
    sys.modules["kit_scene"] = sys.modules[__name__]
    spec.loader.exec_module(module)
    kind = getattr(module, args.source.stem, None)
    if not (isinstance(kind, type) and issubclass(kind, KitScene)):
        sys.exit(f"{args.source} に、KitScene を継いだクラス {args.source.stem} がありません")
    kind.captions, kind.icons = args.captions, args.source.resolve().parent / "icons"
    settings = {"pixel_width": round(WIDTH * args.scale), "pixel_height": round(HEIGHT * args.scale), "frame_rate": args.fps,
                "frame_width": WIDTH / UNIT, "frame_height": HEIGHT / UNIT, "media_dir": str(args.output.parent / "media"),
                "output_file": args.output.stem, "progress_bar": "none", "verbosity": "ERROR", "disable_caching": True}
    with tempconfig(settings):
        made = kind()
        made.render()
        length = made.renderer.time
        # 読み込みの途中から再生できるように、索引を先頭に移す（絵は作り直さない）
        import av
        with av.open(str(made.renderer.file_writer.movie_file_path)) as before, \
                av.open(str(args.output), "w", options={"movflags": "+faststart"}) as after:
            stream = after.add_stream_from_template(before.streams.video[0])
            for packet in before.demux(video=0):
                if packet.dts is not None:
                    packet.stream = stream
                    after.mux(packet)
    ends = [*made.started[1:], length]
    print(json.dumps({"duration": round(length, 2), "starts": [round(t, 2) for t in made.started], "ends": [round(t, 2) for t in ends],
                      "problems": gather(made.problems)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

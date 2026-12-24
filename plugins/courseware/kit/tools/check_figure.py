"""図（SVG）を、本文と同じ表示幅で開いて測る。構成図もグラフも、作り方に関係なく同じように調べる。

調べること（設計書「構成図の規則」と「作図役との約束」。数値は表示幅760pxでの見た目の大きさ）
- どの図も
  - ルートの <svg> に data-kind（diagram か chart）と、px の width と height がある。幅は760px以下
  - はみ出し、本来の大きさより拡大していないか
  - 図の端と、いちばん外側の箱や文字の余白（四辺とも20px）
  - 文字が <text> のままで、大きさが12〜18px
  - 書体がSVGに埋め込まれていて、使った文字がすべて入っている。外のファイルを読み込んでいない
  - 色が _kit/palette.json の中にある（diagram は構成図用、chart はグラフ用）
- 構成図（diagram）
  - 文字と箱の枠（左右16px・上下12px）、アイコンと箱の左端（16px）
  - まとまりの枠と中の箱（20px。上はまとまりの名前の下から）、箱どうしの間隔（16px）
  - 複数行の文字の行間（文字の1.5倍）
- グラフ（chart）
  - 種類の違う系列の色を2つ以上使っているとき、3種類の色覚（P型、D型、T型）でも見分けられるか
    どの2色の組でも、色の差（CIE76 の ΔE）が20以上

箱は <rect> で見分ける。文字とアイコン（<image>）は、中心を含むいちばん小さい箱に属するとみなす。
ファイル名の末尾（-light、-dark）で、どちらの色で調べるかを決める。

使い方: python _kit/tools/check_figure.py 図.svg [図.svg ...] [--shot [フォルダ]]
       python _kit/tools/check_figure.py --palette   （グラフの系列の色そのものの見分けやすさだけを示す）
満たさないものが1つでもあれば、終了コード1を返す。
--shot を付けると、ページと同じ幅で表示した図を画像（PNG）で保存する。フォルダを省くと一時フォルダに保存する。
"""

import argparse
import base64
import io
import itertools
import json
import re
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
WIDTH = 760
FONT_MIN, FONT_MAX = 12, 18
PAD_X, PAD_Y = 16, 12
GROUP_PAD = 20
EDGE = 20
GAP = 16
LINE_HEIGHT, LINE_TOLERANCE = 1.5, 0.05
MIN_DELTA = 20
BACKGROUND = {"light": "#ffffff", "dark": "#222222"}

# 色覚のシミュレーション（Machado ほか 2009、程度 1.0）。線形RGBにかける
VISION = {
    "P型": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "D型": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "T型": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}

MEASURE = r"""
() => {
  const svg = document.querySelector('#w > svg');
  const view = svg.viewBox.baseVal;
  const frame = svg.getBoundingClientRect();
  const scale = view && view.width ? frame.width / view.width : 1;
  const out = {width: frame.width, room: document.querySelector('#w').clientWidth, scale,
               edge: null, texts: [], over: [], pads: [], groups: [], gaps: [], lines: []};
  const short = s => s.replace(/\s+/g, ' ').trim().slice(0, 24);
  const inside = (r, f, m = 0.5) => r.left >= f.left - m && r.right <= f.right + m && r.top >= f.top - m && r.bottom <= f.bottom + m;

  // はみ出し：図の枠の外に出た文字や形。端の余白：残りの文字や形と、図の枠の間（全体を覆う背景は除く）
  const drawn = [];
  for (const el of svg.querySelectorAll('text, rect, path, line, polyline, polygon, circle, ellipse, image')) {
    if (el.closest('defs, clipPath, mask, marker, pattern')) continue;
    const r = el.getBoundingClientRect();
    if (!r.width && !r.height) continue;
    if (!inside(r, frame, 1)) out.over.push(el.tagName === 'text' ? `「${short(el.textContent)}」` : `<${el.tagName}>`);
    if (!inside(frame, r, 1)) drawn.push(r);
  }
  if (drawn.length) out.edge = {
    left: Math.min(...drawn.map(r => r.left)) - frame.left, right: frame.right - Math.max(...drawn.map(r => r.right)),
    top: Math.min(...drawn.map(r => r.top)) - frame.top, bottom: frame.bottom - Math.max(...drawn.map(r => r.bottom))};

  // 文字の大きさと書体
  const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim() && !t.closest('defs'));
  for (const t of texts) {
    const style = getComputedStyle(t);
    out.texts.push({text: short(t.textContent), content: t.textContent, size: parseFloat(style.fontSize) * scale,
                    family: style.fontFamily.split(',')[0].replace(/["']/g, '').trim(), weight: parseInt(style.fontWeight)});
  }
  if (svg.dataset.kind !== 'diagram') return out;

  // 箱（rect）と、その中の文字・アイコン
  const boxes = [...svg.querySelectorAll('rect')].filter(r => !r.closest('defs, clipPath, mask, marker, pattern'))
    .map(el => ({el, box: el.getBoundingClientRect()})).filter(o => o.box.width > 20 && o.box.height > 20);
  const owner = r => {
    const x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
    const hits = boxes.filter(o => x >= o.box.left && x <= o.box.right && y >= o.box.top && y <= o.box.bottom);
    return hits.sort((a, b) => a.box.width * a.box.height - b.box.width * b.box.height)[0];
  };
  for (const o of boxes) { o.items = []; o.children = boxes.filter(i => i !== o && inside(i.box, o.box) && !inside(o.box, i.box)); }
  for (const el of [...texts, ...svg.querySelectorAll('image')]) {
    const r = el.getBoundingClientRect();
    const o = owner(r);
    if (o) o.items.push({el, r});
  }
  const label = o => short(o.items.find(i => i.el.tagName === 'text')?.el.textContent || '（名前のない箱）');

  for (const o of boxes) {
    if (!o.items.length && !o.children.length) continue;
    if (o.items.length) {
      const r = o.items.map(i => i.r);
      const left = Math.min(...r.map(b => b.left)), right = Math.max(...r.map(b => b.right));
      const top = Math.min(...r.map(b => b.top)), bottom = Math.max(...r.map(b => b.bottom));
      // まとまりの名前は上に置くので、下の余白は中の箱で測る
      const y = o.children.length ? top - o.box.top : Math.min(top - o.box.top, o.box.bottom - bottom);
      out.pads.push({label: label(o), x: Math.min(left - o.box.left, o.box.right - right), y});
    }
    if (o.children.length) {
      const c = o.children.map(i => i.box);
      // まとまりの名前：中の箱より上にある文字（線に添えた文字は数えない）
      const first = Math.min(...c.map(b => b.top));
      const title = o.items.filter(i => i.el.tagName === 'text' && i.r.bottom <= first).map(i => i.r.bottom);
      const under = title.length ? Math.max(...title) : o.box.top;
      out.groups.push({label: label(o),
                       side: Math.min(Math.min(...c.map(b => b.left)) - o.box.left, o.box.right - Math.max(...c.map(b => b.right))),
                       top: first - under, bottom: o.box.bottom - Math.max(...c.map(b => b.bottom))});
    }
  }

  // 箱どうしの間隔（入れ子でない箱の組）
  for (const [i, a] of boxes.entries()) for (const b of boxes.slice(i + 1)) {
    if (inside(a.box, b.box) || inside(b.box, a.box)) continue;
    const gap = Math.max(b.box.left - a.box.right, a.box.left - b.box.right, b.box.top - a.box.bottom, a.box.top - b.box.bottom);
    out.gaps.push({a: label(a), b: label(b), gap});
  }

  // 行間：同じ箱の中で、同じ大きさの文字の行が続くところ
  const lines = [];
  for (const t of texts) {
    const spans = [...t.querySelectorAll('tspan')].filter(s => s.hasAttribute('y') || s.hasAttribute('dy'));
    for (const el of spans.length ? spans : [t]) {
      const r = el.getBoundingClientRect();
      lines.push({el, r, size: parseFloat(getComputedStyle(el).fontSize) * scale, o: owner(r)});
    }
  }
  for (const [i, a] of lines.entries()) for (const b of lines.slice(i + 1)) {
    if (a.o !== b.o || Math.abs(a.size - b.size) > 0.5) continue;
    const step = Math.abs(b.r.top - a.r.top) / a.size;
    const overlap = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
    if (step > 0.5 && step < 2 && overlap > 0) out.lines.push({text: short(a.el.textContent), ratio: step});
  }
  return out;
}
"""


def load_palette():
    path = KIT / "palette.json"
    if not path.exists():
        sys.exit(f"{path} がありません。先に python _kit/tools/build_theme.py を実行してください")
    return json.loads(path.read_text(encoding="utf-8"))


def linear(color):
    values = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]


def lab(rgb):
    matrix = [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]
    xyz = [sum(m * v for m, v in zip(row, rgb)) / white for row, white in zip(matrix, (0.95047, 1.0, 1.08883))]
    f = [v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116 for v in xyz]
    return (116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2]))


def simulate(color, vision):
    rgb = linear(color)
    if vision is None:
        return rgb
    return [min(1.0, max(0.0, sum(m * v for m, v in zip(row, rgb)))) for row in VISION[vision]]


def closest(colors):
    """色覚ごとに、いちばん近い2色の組と差を返す。"""
    result = {}
    for vision in (None, *VISION):
        points = {c: lab(simulate(c, vision)) for c in colors}
        pairs = [(sum((x - y) ** 2 for x, y in zip(points[a], points[b])) ** 0.5, a, b)
                 for a, b in itertools.combinations(colors, 2)]
        result[vision or "一般"] = min(pairs)
    return result


def without_data(svg):
    """埋め込んだ書体と画像（data:）を除いた本文。色や外の参照を調べるときに使う。"""
    return re.sub(r"data:[^)\"']+", "data:", svg)


def used_colors(svg):
    text = without_data(svg)
    found = re.findall(r"(?:fill|stroke|stop-color|color)\s*[:=]\s*[\"']?\s*(#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|[a-zA-Z]+)", text)
    colors = set()
    for value in found:
        value = value.lower()
        if value in ("none", "transparent", "currentcolor", "inherit"):
            continue
        if re.fullmatch(r"#[0-9a-f]{3}", value):
            value = "#" + "".join(c * 2 for c in value[1:])
        colors.add(value)
    return colors


def faces(svg):
    """埋め込んだ書体を {(名前, 太さ): 文字の集合} にして返す。"""
    from fontTools.ttLib import TTFont

    result = {}
    for block in re.findall(r"@font-face\s*\{([^}]*)\}", svg):
        family = re.search(r"font-family\s*:\s*[\"']?([^;\"']+)", block)
        source = re.search(r"url\(\s*[\"']?data:[^;,]*(?:;base64)?,([A-Za-z0-9+/=\s]+)", block)
        weight = re.search(r"font-weight\s*:\s*(\w+)", block)
        if not family or not source:
            continue
        weight = {"normal": 400, "bold": 700}.get(weight.group(1), weight.group(1)) if weight else 400
        try:
            font = TTFont(io.BytesIO(base64.b64decode(source.group(1))))
            chars = {chr(code) for code in font.getBestCmap()}
        except Exception as error:  # noqa: BLE001  壊れた書体は、文字がないものとして扱う
            print(f"  （書体「{family.group(1)}」を読めませんでした: {error}）")
            chars = set()
        result[(family.group(1).strip(), int(weight))] = chars
    return result


def static_problems(svg, mode, palette):
    found = []
    root = re.search(r"<svg\b[^>]*>", svg)
    root = root.group(0) if root else ""
    kind = re.search(r'data-kind="(\w+)"', root)
    kind = kind.group(1) if kind else None
    if kind not in ("diagram", "chart"):
        found.append('ルートの <svg> に data-kind="diagram"（構成図）か data-kind="chart"（グラフ）を書いてください')
        kind = None
    for name in ("width", "height"):
        value = re.search(rf'\s{name}="([^"]*)"', root)
        if not value or not re.fullmatch(r"[\d.]+(px)?", value.group(1)):
            found.append(f"ルートの <svg> の {name} を px の数で書いてください（今は {value.group(1) if value else 'なし'}）")
    width = re.search(r'\swidth="([\d.]+)', root)
    if width and float(width.group(1)) > WIDTH + 0.5:
        found.append(f"図の幅が {float(width.group(1)):.0f}px あり、表示幅 {WIDTH}px より広いため縮小されます")
    outside = re.findall(r"(?:href|src)\s*=\s*[\"'](?!data:|#)([^\"']+)|url\(\s*[\"']?(?!data:|#)([^)\"']+)", svg)
    for ref in sorted({a or b for a, b in outside} - {"http://www.w3.org/2000/svg", "http://www.w3.org/1999/xlink"}):
        found.append(f"外のファイル「{ref}」を読み込んでいます。SVGの中に取り込んでください（data: で埋め込む）")
    if kind:
        colors = palette[mode][kind]
        allowed = {c.lower() for v in colors.values() for c in (v if isinstance(v, list) else [v])}
        used = used_colors(svg)
        for color in sorted(used - allowed):
            found.append(f"色の表にない色 {color} を使っています。_kit/palette.json の {mode}.{kind} の色だけを使ってください")
        if kind == "chart":
            series = [c for c in (s.lower() for s in colors["series"]) if c in used]
            if len(series) >= 2:
                for vision, (delta, a, b) in closest(series).items():
                    if delta < MIN_DELTA:
                        found.append(f"{vision}の色覚で、{a} と {b} の差が {delta:.1f} しかありません（{MIN_DELTA}以上）。"
                                     "系列を減らすか、線の種類やマーカーでも見分けられるようにしてください")
    return kind, found


def measured_problems(r, embedded):
    found = []
    if r["width"] > r["room"] + 1:
        found.append(f"図が表示幅からはみ出しています（図 {r['width']:.0f}px、表示幅 {r['room']}px）")
    if r["scale"] > 1.01:
        found.append(f"図が本来の大きさより拡大されています（{r['scale']:.2f}倍）。width と height を viewBox と同じにしてください")
    for name in r["over"][:5]:
        found.append(f"{name} が図の枠からはみ出しています。キャンバスを広げるか、配置を詰めてください")
    edge = r["edge"]
    if edge and not r["over"] and min(edge.values()) < EDGE - 0.05:
        found.append(f"図の端の余白が狭い: 左 {edge['left']:.1f}px、右 {edge['right']:.1f}px、上 {edge['top']:.1f}px、"
                     f"下 {edge['bottom']:.1f}px（四辺とも{EDGE}px以上）")
    families = {name for name, _ in embedded}
    missing = {}
    for t in r["texts"]:
        if t["size"] < FONT_MIN - 0.05:
            found.append(f"文字が小さすぎます: 「{t['text']}」{t['size']:.1f}px（{FONT_MIN}px以上）")
        elif t["size"] > FONT_MAX + 0.05:
            found.append(f"文字が大きすぎます: 「{t['text']}」{t['size']:.1f}px（{FONT_MAX}px以下）")
        if t["family"] not in families:
            found.append(f"「{t['text']}」の書体「{t['family']}」がSVGに埋め込まれていません（@font-face に data: で入れる）")
            continue
        weight = min((w for name, w in embedded if name == t["family"]), key=lambda w: abs(w - t["weight"]))
        lacking = {c for c in t["content"] if not c.isspace()} - embedded[(t["family"], weight)]
        if lacking:
            missing.setdefault((t["family"], weight), set()).update(lacking)
    for (family, weight), chars in missing.items():
        found.append(f"埋め込んだ書体「{family}」（太さ {weight}）に、使った文字が入っていません: {''.join(sorted(chars))}")
    for p in r["pads"]:
        if p["x"] < PAD_X - 0.05 or p["y"] < PAD_Y - 0.05:
            found.append(f"文字と枠の余白が狭い: 「{p['label']}」左右 {p['x']:.1f}px、上下 {p['y']:.1f}px"
                         f"（左右{PAD_X}px・上下{PAD_Y}px以上）")
    for g in r["groups"]:
        if min(g["side"], g["top"], g["bottom"]) < GROUP_PAD - 0.05:
            found.append(f"まとまりの余白が狭い: 「{g['label']}」左右 {g['side']:.1f}px、上 {g['top']:.1f}px、"
                         f"下 {g['bottom']:.1f}px（{GROUP_PAD}px以上。上は名前の下から）")
    for g in r["gaps"]:
        if g["gap"] < GAP - 0.05:
            found.append(f"箱の間隔が狭い: 「{g['a']}」と「{g['b']}」{g['gap']:.1f}px（{GAP}px以上）")
    for line in r["lines"]:
        if abs(line["ratio"] - LINE_HEIGHT) > LINE_TOLERANCE:
            found.append(f"行間が文字の{LINE_HEIGHT}倍ではありません: 「{line['text']}」{line['ratio']:.2f}倍")
    return found


def summary(kind, r):
    parts = [{"diagram": "構成図", "chart": "グラフ"}.get(kind, "種類不明"), f"図の幅 {r['width']:.0f}px"]
    if r["edge"]:
        parts.append(f"図の端 {min(r['edge'].values()):.1f}px")
    sizes = [t["size"] for t in r["texts"]]
    if sizes:
        parts.append(f"文字 {min(sizes):.1f}〜{max(sizes):.1f}px")
    if r["pads"]:
        parts.append(f"文字と枠 左右 {min(p['x'] for p in r['pads']):.1f}px・上下 {min(p['y'] for p in r['pads']):.1f}px")
    if r["groups"]:
        parts.append(f"まとまり {min(min(g['side'], g['top'], g['bottom']) for g in r['groups']):.1f}px")
    if r["gaps"]:
        parts.append(f"箱の間隔 {min(g['gap'] for g in r['gaps']):.1f}px")
    return "、".join(parts)


def check(paths, shot=None):
    """図を調べ、{パス: (種類, 要約, 直すところ, 画像)} を返す。"""
    from playwright.sync_api import sync_playwright

    palette = load_palette()
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH + 40, "height": 900})
        for path in paths:
            svg = path.read_text(encoding="utf-8")
            mode = "dark" if path.stem.endswith("-dark") else "light"
            kind, found = static_problems(svg, mode, palette)
            body = re.sub(r"^\s*<\?xml[^>]*>\s*(<!DOCTYPE[^>]*>\s*)?", "", svg)
            page.set_content(f'<body style="margin:20px;background:{BACKGROUND[mode]}"><div id="w" style="width:{WIDTH}px">'
                             f"{body}</div><style>#w > svg{{max-width:100%;height:auto;display:block}}</style></body>")
            page.wait_for_timeout(300)
            if not page.query_selector("#w > svg"):
                results[path] = (kind, "", found + ["SVGとして読めませんでした"], None)
                continue
            measured = page.evaluate(MEASURE)
            found += measured_problems(measured, faces(svg))
            image = None
            if shot:
                # ページと同じく画像（<img>）として表示して撮る
                data = base64.b64encode(svg.encode("utf-8")).decode()
                page.set_content(f'<body style="margin:20px;background:{BACKGROUND[mode]}"><div id="w" style="width:{WIDTH}px">'
                                 f'<img src="data:image/svg+xml;base64,{data}" style="max-width:100%;display:block"></div></body>')
                page.wait_for_function("document.querySelector('#w img').complete")
                page.wait_for_timeout(200)
                if not page.evaluate("document.querySelector('#w img').naturalWidth"):
                    found.append("画像として開けませんでした。SVGの書き方を確かめてください")
                shot.mkdir(parents=True, exist_ok=True)
                image = shot.resolve() / f"{path.stem}.png"
                page.locator("#w").screenshot(path=str(image))
            results[path] = (kind, summary(kind, measured), found, image)
        browser.close()
    return results


def report(results):
    """結果を表示し、直すところがあれば True を返す。"""
    failed = False
    for path, (kind, text, found, image) in results.items():
        failed |= bool(found)
        print(f"{path}: {'必ず直すところがあります' if found else '合格'}")
        if text:
            print(f"  {text}")
        for line in found:
            print(f"  - {line}")
        if image:
            print(f"  画像: {image}")
    return failed


def show_palette():
    failed = False
    for mode, colors in load_palette().items():
        series = colors["chart"]["series"]
        print(f"{mode}: {'、'.join(series)}")
        for vision, (delta, a, b) in closest(series).items():
            ok = delta >= MIN_DELTA
            failed |= not ok
            print(f"  {vision}: いちばん近い {a} と {b} の差 {delta:.1f}{'' if ok else '（20未満）'}")
    return failed


def main():
    parser = argparse.ArgumentParser(description="図（SVG）を、本文と同じ表示幅で開いて測る")
    parser.add_argument("figures", nargs="*", type=Path, help="図（.svg）")
    parser.add_argument("--palette", action="store_true", help="グラフの系列の色そのものの見分けやすさを示す")
    parser.add_argument("--shot", type=Path, nargs="?", const=Path(tempfile.gettempdir()) / "courseware-figures",
                        help="表示した図をPNGで保存するフォルダ（省くと一時フォルダ）")
    args = parser.parse_args()
    if args.palette:
        sys.exit(1 if show_palette() else 0)
    if not args.figures:
        parser.error("図のファイルを指定してください")
    sys.exit(1 if report(check(args.figures, args.shot)) else 0)


if __name__ == "__main__":
    main()

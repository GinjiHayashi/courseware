"""図（SVG）を、本文と同じ表示幅で開いて測る。構成図もグラフも、作り方に関係なく同じように調べる。

図の形、並べ方、箱の数は調べない。内容に合わせて自由に描くため。

調べること（設計書「読みやすさの下限」と「作図役との約束」。数値は表示幅760pxでの見た目の大きさ）
- どの図も
  - ルートの <svg> に data-kind（diagram か chart）と、px の width と height がある。幅は760px以下
  - はみ出し、本来の大きさより拡大していないか
  - 図の端と、いちばん外側の箱や文字の余白（四辺とも20px）
  - 文字が <text> のままで、大きさが12〜24px。文字どうしが重なっていない
  - 書体がSVGに埋め込まれていて、使った文字がすべて入っている。外のファイルを読み込んでいない
  - 色が _kit/palette.json の中にある（diagram は構成図用、chart はグラフ用）
- 構成図（diagram）
  - 文字やアイコンと、それを囲む箱の枠（左右8px・上下6px）
  - 複数行の文字の行間（文字の1.25倍以上）
- コマ送り（ルートに data-steps がある図）
  - data-steps（コマの説明）と、部品の data-step、data-case の書き方
  - 何もしないで開いたときに、最後のコマが見えるか。どのコマも、前のコマから変わっているか
  - 幅は480px以下、文字は14px以上（スマートフォンでも読めるようにするため）
  - ほかの項目は、すべてのコマで測る
- グラフ（chart）
  - 種類の違う系列の色を2つ以上使っているとき、3種類の色覚（P型、D型、T型）でも見分けられるか
    どの2色の組でも、色の差（CIE76 の ΔE）が20以上

箱は <rect> で見分ける。文字とアイコン（<image>）は、中心を含むいちばん小さい箱に属するとみなす。
ファイル名の末尾（-light、-dark）で、どちらの色で調べるかを決める。

使い方: python _kit/tools/check_figure.py 図.svg [図.svg ...] [--shot [フォルダ]]
       python _kit/tools/check_figure.py --palette   （グラフの系列の色そのものの見分けやすさだけを示す）
満たさないものが1つでもあれば、終了コード1を返す。
--shot を付けると、ページと同じ幅で表示した図を画像（PNG）で保存する。フォルダを省くと一時フォルダに保存する。
コマ送りの図は、すべてのコマを説明と並べた1枚にする。
"""

import argparse
import base64
import html
import io
import itertools
import json
import re
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
WIDTH = 760
FONT_MIN, FONT_MAX = 12, 24
PAD_X, PAD_Y = 8, 6
EDGE = 20
LINE_HEIGHT = 1.25
MIN_DELTA = 20
STEPS_WIDTH = 480
STEPS_FONT_MIN = 14
STEPS_MAX = 20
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
               edge: null, texts: [], over: [], pads: [], clash: [], lines: []};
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
  const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim() && !t.closest('defs') && t.getBoundingClientRect().width);
  for (const t of texts) {
    const style = getComputedStyle(t);
    out.texts.push({text: short(t.textContent), content: t.textContent, size: parseFloat(style.fontSize) * scale,
                    family: style.fontFamily.split(',')[0].replace(/["']/g, '').trim(), weight: parseInt(style.fontWeight)});
  }

  // 文字どうしの重なり
  const placed = texts.map(t => ({text: short(t.textContent), r: t.getBoundingClientRect()}));
  for (const [i, a] of placed.entries()) for (const b of placed.slice(i + 1)) {
    const w = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
    const h = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
    if (w > 2 && h > Math.min(a.r.height, b.r.height) * 0.35) out.clash.push({a: a.text, b: b.text});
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
    if (!r.width) continue; // ほかのコマの部品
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
  }

  // 行間：同じ箱の中で、同じ大きさの文字の行が続くところ
  const lines = [];
  for (const t of texts) {
    const spans = [...t.querySelectorAll('tspan')].filter(s => s.hasAttribute('y') || s.hasAttribute('dy'));
    for (const el of spans.length ? spans : [t]) {
      const r = el.getBoundingClientRect();
      if (!r.width) continue;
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
    if width and "data-steps=" in root and float(width.group(1)) > STEPS_WIDTH + 0.5:
        found.append(f"コマ送りの図の幅が {float(width.group(1)):.0f}px あります（{STEPS_WIDTH}px以下）")
    elif width and float(width.group(1)) > WIDTH + 0.5:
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


def measured_problems(r, embedded, smallest=FONT_MIN):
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
        if t["size"] < smallest - 0.05:
            found.append(f"文字が小さすぎます: 「{t['text']}」{t['size']:.1f}px（{smallest}px以上）")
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
    for o in r["clash"]:
        found.append(f"文字が重なっています: 「{o['a']}」と「{o['b']}」")
    for line in r["lines"]:
        if line["ratio"] < LINE_HEIGHT - 0.01:
            found.append(f"行間が狭い: 「{line['text']}」{line['ratio']:.2f}倍（文字の{LINE_HEIGHT}倍以上）")
    return found


def step_player():
    """コマの読み方と見せ方。ページで動かすもの（steps.html）と同じ処理を使う。"""
    source = (KIT / "theme/steps.html").read_text(encoding="utf-8")
    return re.search(r"window\.kitSteps = \{.*?\n\};", source, re.S).group(0)


def step_problems(page):
    """コマ送りの約束を調べ、(コマの一覧, 直すところ) を返す。コマは {name, n, words}。"""
    page.evaluate(step_player())
    try:
        cases = page.evaluate("kitSteps.read(document.querySelector('#w > svg'))")
    except Exception:  # noqa: BLE001  JSONとして読めないとき
        cases = None
    if (not isinstance(cases, dict) or not cases
            or not all(isinstance(v, list) and v and all(isinstance(w, str) and w.strip() for w in v) for v in cases.values())):
        return [], ['data-steps は、コマの説明を順に並べたJSONの配列か、{"場合の名前": [説明, …]} にしてください']
    found = []
    for name, words in cases.items():
        if not 2 <= len(words) <= STEPS_MAX:
            found.append(f"コマの数が {len(words)} です{f'（{name}）' if name else ''}。2〜{STEPS_MAX}にしてください")
    longest = max(len(words) for words in cases.values())
    used = page.evaluate("[...document.querySelectorAll('#w > svg [data-step], #w > svg [data-case]')]"
                         ".map(e => [e.getAttribute('data-step'), e.getAttribute('data-case')])")
    for step, case in used:
        match = re.fullmatch(r"([1-9]\d*)(?:(-)([1-9]\d*)?)?", step or "1-")
        if not match or int(match[1]) > longest or (match[3] and not int(match[1]) <= int(match[3]) <= longest):
            found.append(f'data-step="{step}" は、「2」「2-4」「2-」の形で、コマの数（{longest}）までの番号にしてください')
        if case is not None and case not in cases:
            found.append(f'data-case="{case}" が、data-steps の場合の名前にありません')
    if found:
        return [], sorted(set(found))
    # 見えている部品の並びで、コマどうしを比べる
    seen = """() => [...document.querySelectorAll('#w > svg [data-step], #w > svg [data-case]')]
      .map(e => e.closest('[display="none"]') ? '0' : '1').join('')"""
    start = page.evaluate(seen)
    frames = [{"name": name, "n": n, "words": text} for name, words in cases.items() for n, text in enumerate(words, 1)]
    before = None
    for frame in frames:
        page.evaluate("f => kitSteps.show(document.querySelector('#w > svg'), f.name, f.n)", frame)
        now = page.evaluate(seen)
        if frame["n"] > 1 and now == before:
            found.append(f"{place(frame)} が、前のコマと同じです。変わる部品に data-step を付けてください")
        before = now
        if frame["name"] == next(iter(cases)) and frame["n"] == len(cases[frame["name"]]) and now != start:
            found.append('何もしないで開くと、最後のコマになりません。最後のコマで見えない部品に display="none" を付けてください')
    return frames, found


def place(frame):
    return f"コマ{frame['n']}" + (f"（{frame['name']}）" if frame["name"] else "")


def sheet(page, frames, background):
    """すべてのコマを、説明と並べて表示する。"""
    cells = []
    for frame in frames:
        svg = page.evaluate("f => { const s = document.querySelector('#w > svg'); kitSteps.show(s, f.name, f.n);"
                            " return new XMLSerializer().serializeToString(s); }", frame)
        data = base64.b64encode(svg.encode("utf-8")).decode()
        cells.append(f'<div><p><b>{html.escape(place(frame))}</b>　{html.escape(frame["words"]).replace("`", "")}</p>'
                     f'<img src="data:image/svg+xml;base64,{data}"></div>')
    ink = "#212529" if background == BACKGROUND["light"] else "#dee2e6"
    return (f'<body style="margin:20px;background:{background};color:{ink};font:15px/1.6 \'Noto Sans JP\'">'
            f'<div id="w" style="width:{STEPS_WIDTH * 2 + 24}px;display:grid;grid-template-columns:1fr 1fr;gap:24px;align-items:end">'
            f'{"".join(cells)}</div><style>p{{margin:0 0 8px}}img{{max-width:100%;display:block;outline:1px solid #8886}}</style></body>')


def summary(kind, r):
    parts = [{"diagram": "構成図", "chart": "グラフ"}.get(kind, "種類不明"), f"図の幅 {r['width']:.0f}px"]
    if r["edge"]:
        parts.append(f"図の端 {min(r['edge'].values()):.1f}px")
    sizes = [t["size"] for t in r["texts"]]
    if sizes:
        parts.append(f"文字 {min(sizes):.1f}〜{max(sizes):.1f}px")
    if r["pads"]:
        parts.append(f"文字と枠 左右 {min(p['x'] for p in r['pads']):.1f}px・上下 {min(p['y'] for p in r['pads']):.1f}px")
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
            frames = []
            if page.evaluate("document.querySelector('#w > svg').hasAttribute('data-steps')"):
                frames, problems = step_problems(page)
                found += problems
            if frames:
                where = {}  # 同じ指摘は、出たコマをまとめて1行にする
                for frame in frames:
                    page.evaluate("f => kitSteps.show(document.querySelector('#w > svg'), f.name, f.n)", frame)
                    measured = page.evaluate(MEASURE)
                    for line in measured_problems(measured, faces(svg), STEPS_FONT_MIN):
                        where.setdefault(line, {})[place(frame)] = True
                found += [f"{'、'.join(list(places)[:3])}{f' など{len(places)}コマ' if len(places) > 3 else ''}: {line}"
                          for line, places in where.items()]
            else:
                measured = page.evaluate(MEASURE)
                found += measured_problems(measured, faces(svg))
            text = summary(kind, measured) + (f"、コマ送り {len(frames)}コマ" if frames else "")
            image = None
            if shot:
                # ページと同じく画像（<img>）として表示して撮る
                data = base64.b64encode(svg.encode("utf-8")).decode()
                if frames:
                    page.set_viewport_size({"width": STEPS_WIDTH * 2 + 64, "height": 900})
                    page.set_content(sheet(page, frames, BACKGROUND[mode]))
                else:
                    page.set_content(f'<body style="margin:20px;background:{BACKGROUND[mode]}"><div id="w" style="width:{WIDTH}px">'
                                     f'<img src="data:image/svg+xml;base64,{data}" style="max-width:100%;display:block"></div></body>')
                page.wait_for_function("[...document.querySelectorAll('#w img')].every(i => i.complete)")
                page.wait_for_timeout(200)
                if not page.evaluate("document.querySelector('#w img').naturalWidth"):
                    found.append("画像として開けませんでした。SVGの書き方を確かめてください")
                shot.mkdir(parents=True, exist_ok=True)
                image = shot.resolve() / f"{path.stem}.png"
                page.locator("#w").screenshot(path=str(image))
                page.set_viewport_size({"width": WIDTH + 40, "height": 900})
            results[path] = (kind, text, found, image)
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

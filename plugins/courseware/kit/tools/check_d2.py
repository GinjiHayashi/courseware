"""D2で描いた図を、本文と同じ表示幅で開いて測る。

調べること（設計書「構成図の規則」。数値は表示幅760pxでの見た目の大きさ）
- はみ出し、本来の大きさより拡大していないか
- 文字の大きさ（12〜18px）、複数行の文字の行間（文字の1.5倍）
- 文字と箱の枠（左右16px・上下12px）、アイコンと箱の左端（16px）
- まとまりの枠と中の箱（20px。上はまとまりの名前の下から）、箱どうしの間隔（16px）

使い方: python _kit/tools/check_d2.py 図.svg [図.svg ...] [--width 760] [--shot [フォルダ]]
満たさないものが1つでもあれば、終了コード1を返す。
--shot を付けると、表示した図を画像（PNG）で保存する。フォルダを省くと一時フォルダに保存する。
"""

import argparse
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

FONT_MIN, FONT_MAX = 12, 18
PAD_X, PAD_Y = 16, 12
GROUP_PAD = 20
GAP = 16
LINE_HEIGHT = 1.5
LINE_TOLERANCE = 0.05

MEASURE = r"""
() => {
  const svg = document.querySelector('#w > svg');
  const view = svg.viewBox.baseVal;
  const shown = svg.getBoundingClientRect();
  const out = {width: shown.width, natural: view.width, room: document.querySelector('#w').clientWidth,
               scale: shown.width / view.width, texts: [], lines: [], pads: [], groups: [], gaps: []};
  const name = el => (el.querySelector('text')?.textContent || '').replace(/[\u3000 ]+/g, ' ').trim().slice(0, 24);

  for (const t of svg.querySelectorAll('text')) {
    if (!t.textContent.trim()) continue;
    const size = parseFloat(getComputedStyle(t).fontSize) * out.scale;
    out.texts.push({text: t.textContent.trim().slice(0, 24), size});
    const spans = [...t.querySelectorAll('tspan')];
    if (spans.length > 1) {
      const steps = spans.slice(1).map(s => parseFloat(s.getAttribute('dy')));
      out.lines.push({text: name(t.parentElement), ratio: Math.min(...steps) / parseFloat(getComputedStyle(t).fontSize)});
    }
  }

  // 箱と、その中の文字・アイコン
  const shapes = [...svg.querySelectorAll('g.shape > rect, g.shape > path')].map(s => {
    const node = s.closest('g.shape').parentElement;
    return {node, box: s.getBoundingClientRect(), label: name(node)};
  }).filter(o => o.box.width > 20 && o.box.height > 20);

  for (const {node, box, label} of shapes) {
    const inner = [...node.children].filter(c => c.tagName === 'text' || c.tagName === 'image');
    if (!inner.length) continue;
    const r = inner.map(c => c.getBoundingClientRect());
    const left = Math.min(...r.map(b => b.left)), right = Math.max(...r.map(b => b.right));
    const top = Math.min(...r.map(b => b.top)), bottom = Math.max(...r.map(b => b.bottom));
    // まとまりは名前を枠の上辺の近くに置くため、ここでは測らない
    const isGroup = shapes.some(o => o.node !== node && o.box.left >= box.left && o.box.right <= box.right
                                     && o.box.top >= box.top && o.box.bottom <= box.bottom);
    if (isGroup) continue;
    // 右に寄せた文字は、末尾の全角空白を余白に数える
    const text = node.querySelector('text');
    const trail = text && /\u3000 ?$/.test(text.textContent) ? parseFloat(getComputedStyle(text).fontSize) * out.scale : 0;
    out.pads.push({label, x: Math.min(left - box.left, box.right - right + trail), y: Math.min(top - box.top, box.bottom - bottom)});
  }

  for (const g of shapes) {
    const inner = shapes.filter(o => o !== g && o.box.left >= g.box.left - .5 && o.box.right <= g.box.right + .5
                                     && o.box.top >= g.box.top - .5 && o.box.bottom <= g.box.bottom + .5);
    if (!inner.length) continue;
    const title = g.node.querySelector(':scope > text');
    const under = title ? title.getBoundingClientRect().bottom : g.box.top;
    const left = Math.min(...inner.map(o => o.box.left)), right = Math.max(...inner.map(o => o.box.right));
    const top = Math.min(...inner.map(o => o.box.top)), bottom = Math.max(...inner.map(o => o.box.bottom));
    out.groups.push({label: g.label, side: Math.min(left - g.box.left, g.box.right - right),
                     top: top - under, bottom: g.box.bottom - bottom});
  }

  const leaves = shapes.filter(o => !shapes.some(i => i !== o && i.box.left >= o.box.left && i.box.right <= o.box.right
                                                    && i.box.top >= o.box.top && i.box.bottom <= o.box.bottom));
  for (let i = 0; i < leaves.length; i++) for (let j = i + 1; j < leaves.length; j++) {
    const a = leaves[i].box, b = leaves[j].box;
    const gap = Math.max(b.left - a.right, a.left - b.right, b.top - a.bottom, a.top - b.bottom);
    out.gaps.push({a: leaves[i].label, b: leaves[j].label, gap});
  }
  return out;
}
"""


def problems(r):
    """測った結果から、満たさない項目を文の一覧にして返す。"""
    found = []
    if r["width"] > r["room"] + 1:
        found.append(f"図が表示幅からはみ出しています（図 {r['width']:.0f}px、表示幅 {r['room']}px）")
    if r["scale"] > 1.01:
        found.append(f"図が本来の大きさより拡大されています（{r['scale']:.2f}倍）。SVGに width と height を書いてください")
    for t in r["texts"]:
        if t["size"] < FONT_MIN:
            found.append(f"文字が小さすぎます: 「{t['text']}」{t['size']:.1f}px（{FONT_MIN}px以上）。図を分けるか、幅を詰めてください")
        elif t["size"] > FONT_MAX + 0.05:
            found.append(f"文字が大きすぎます: 「{t['text']}」{t['size']:.1f}px（{FONT_MAX}px以下）")
    for line in r["lines"]:
        if abs(line["ratio"] - LINE_HEIGHT) > LINE_TOLERANCE:
            found.append(f"行間が文字の{LINE_HEIGHT}倍ではありません: 「{line['text']}」{line['ratio']:.2f}倍")
    for p in r["pads"]:
        if p["x"] < PAD_X - 0.05 or p["y"] < PAD_Y - 0.05:
            found.append(f"文字と枠の余白が狭い: 「{p['label']}」左右 {p['x']:.1f}px、上下 {p['y']:.1f}px"
                         f"（左右{PAD_X}px・上下{PAD_Y}px以上）")
    for g in r["groups"]:
        if min(g["side"], g["top"], g["bottom"]) < GROUP_PAD - 0.05:
            found.append(f"まとまりの余白が狭い: 「{g['label']}」左右 {g['side']:.1f}px、上 {g['top']:.1f}px、"
                         f"下 {g['bottom']:.1f}px（{GROUP_PAD}px以上）")
    for g in r["gaps"]:
        if g["gap"] < GAP - 0.05:
            found.append(f"箱の間隔が狭い: 「{g['a']}」と「{g['b']}」{g['gap']:.1f}px（{GAP}px以上）")
    return found


def summary(r):
    parts = [f"図の幅 {r['width']:.0f}px（本来 {r['natural']:.0f}px）"]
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


def main():
    parser = argparse.ArgumentParser(description="D2で描いた図を、本文と同じ表示幅で開いて測る")
    parser.add_argument("figures", nargs="+", type=Path, help="図（.svg）")
    parser.add_argument("--width", type=int, default=760, help="表示幅（px）")
    parser.add_argument("--shot", type=Path, nargs="?", const=Path(tempfile.gettempdir()) / "courseware-figures",
                        help="表示した図をPNGで保存するフォルダ（省くと一時フォルダ）")
    args = parser.parse_args()
    if args.shot:
        args.shot.mkdir(parents=True, exist_ok=True)

    failed = False
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": args.width + 40, "height": 900})
        for path in args.figures:
            svg = path.read_text(encoding="utf-8")
            background = "#222222" if path.stem.endswith("-dark") else "#ffffff"
            page.set_content(
                f'<body style="margin:20px;background:{background}"><div id="w" style="width:{args.width}px">{svg}</div>'
                "<style>#w > svg{max-width:100%;height:auto;display:block}</style></body>"
            )
            page.wait_for_timeout(300)
            r = page.evaluate(MEASURE)
            found = problems(r)
            failed |= bool(found)
            print(f"{path}: {'必ず直すところがあります' if found else '合格'}")
            print(f"  {summary(r)}")
            for line in found:
                print(f"  - {line}")
            if args.shot:
                shot = args.shot.resolve() / f"{path.stem}.png"
                page.locator("#w").screenshot(path=str(shot))
                print(f"  画像: {shot}")
        browser.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

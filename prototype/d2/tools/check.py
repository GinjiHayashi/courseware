"""描画した図を、本文と同じ表示幅で開いて計測する。

使い方: python3 tools/check.py build/gcp-platform-light.svg [表示幅px ...]
規則（DIAGRAM_RULES.md）の数値を満たさない項目を一覧にし、1件でもあれば終了コード1を返す。
"""
import sys, json
from pathlib import Path
from playwright.sync_api import sync_playwright

MIN_FONT_PX = 12      # 表示上の最小文字サイズ
MAX_FONT_PX = 18      # 表示上の最大文字サイズ（本文より大きくしない）
MIN_PAD_X = 16        # 文字と枠の左右の余白（表示上）
MIN_PAD_Y = 12        # 文字と枠の上下の余白（表示上）
MIN_GROUP_PAD = 20    # まとまりの枠と中の箱の余白（表示上）
MIN_GAP = 16          # 箱どうしの間隔（表示上）

JS = r"""
(minFont) => {
  const svg = document.querySelector('#w > svg');
  const box = document.querySelector('#w').getBoundingClientRect();
  const sr = svg.getBoundingClientRect();
  const out = {svgWidth: sr.width, containerWidth: box.width, overflow: sr.width > box.width + 1,
               scale: 0, minFont: 999, maxFont: 0, smallTexts: [], tightNodes: [], overlaps: []};
  const vb = svg.viewBox.baseVal; out.scale = sr.width / vb.width;
  const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim());
  for (const t of texts) {
    const fs = parseFloat(getComputedStyle(t).fontSize) * out.scale;
    out.minFont = Math.min(out.minFont, fs); out.maxFont = Math.max(out.maxFont, fs);
    if (fs < minFont) out.smallTexts.push([t.textContent.trim().slice(0, 20), +fs.toFixed(1)]);
  }
  // 箱（rect）と、その箱の中にある文字・アイコンの余白
  const shapes = [...svg.querySelectorAll('g.shape > rect, g.shape > path')];
  for (const s of shapes) {
    const g = s.closest('g.shape').parentElement;
    const r = s.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;
    const inner = [...g.children].filter(c => c !== s.parentElement && (c.tagName === 'text' || c.tagName === 'image'));
    if (!inner.length) continue;
    // まとまり（group）のラベルは枠の上辺に置くので除外：文字が箱の中央付近にあるものだけ測る
    const tb = inner.map(c => c.getBoundingClientRect());
    const L = Math.min(...tb.map(b => b.left)), R = Math.max(...tb.map(b => b.right));
    const T = Math.min(...tb.map(b => b.top)), B = Math.max(...tb.map(b => b.bottom));
    // まとまり（group）の見出しは枠の上辺に置く設計なので測らない
    if (r.height > 120 && T - r.top < 16) continue;
    // 右寄せの文字は末尾に全角空白を入れて余白を作るので、その幅を余白に含める
    const tx = g.querySelector('text');
    const trail = tx && /\u3000 ?$/.test(tx.textContent) ? parseFloat(getComputedStyle(tx).fontSize) * out.scale : 0;
    const px = Math.min(L - r.left, r.right - R + trail), py = Math.min(T - r.top, r.bottom - B);
    const label = (g.querySelector('text')?.textContent || '').trim().slice(0, 24);
    out.tightNodes.push({label, padX: +px.toFixed(1), padY: +py.toFixed(1)});
  }
  // まとまりの枠と中の箱の余白、箱どうしの間隔
  const rects = shapes.map(s => ({s, r: s.getBoundingClientRect(), label: (s.closest('g.shape').parentElement.querySelector('text')?.textContent || '').trim().slice(0, 16)}))
    .filter(o => o.r.width > 20 && o.r.height > 20);
  out.groupPads = []; out.gaps = [];
  for (const g of rects) {
    const inner = rects.filter(o => o !== g && o.r.left >= g.r.left - .5 && o.r.right <= g.r.right + .5 && o.r.top >= g.r.top - .5 && o.r.bottom <= g.r.bottom + .5);
    if (!inner.length) continue;
    const gl = g.s.closest('g.shape').parentElement.querySelector('text');
    const labelBottom = gl ? gl.getBoundingClientRect().bottom : g.r.top;
    const L = Math.min(...inner.map(o => o.r.left)), R = Math.max(...inner.map(o => o.r.right));
    const T = Math.min(...inner.map(o => o.r.top)), B = Math.max(...inner.map(o => o.r.bottom));
    out.groupPads.push({label: g.label, side: +Math.min(L - g.r.left, g.r.right - R).toFixed(1), top: +(T - labelBottom).toFixed(1), bottom: +(g.r.bottom - B).toFixed(1)});
  }
  const leaves = rects.filter(o => !rects.some(i => i !== o && i.r.left >= o.r.left && i.r.right <= o.r.right && i.r.top >= o.r.top && i.r.bottom <= o.r.bottom));
  for (let i = 0; i < leaves.length; i++) for (let j = i + 1; j < leaves.length; j++) {
    const a = leaves[i].r, b = leaves[j].r;
    const dx = Math.max(b.left - a.right, a.left - b.right), dy = Math.max(b.top - a.bottom, a.top - b.bottom);
    const gap = Math.max(dx, dy);
    if (gap < 200) out.gaps.push({a: leaves[i].label, b: leaves[j].label, gap: +gap.toFixed(1)});
  }
  return out;
}
"""

def main():
    path = Path(sys.argv[1]).resolve()
    widths = [int(w) for w in sys.argv[2:]] or [760, 360]
    svg = path.read_text(encoding='utf-8')
    failed = False
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
        for w in widths:
            pg = b.new_page(viewport={'width': w + 40, 'height': 900})
            pg.set_content(f'<body style="margin:20px"><div id="w" style="width:{w}px">{svg}</div>'
                           '<style>#w svg{max-width:100%;height:auto;display:block}</style></body>')
            pg.wait_for_timeout(500)
            r = pg.evaluate(JS, MIN_FONT_PX)
            tight = [n for n in r['tightNodes'] if n['padX'] < MIN_PAD_X or n['padY'] < MIN_PAD_Y]
            big = r['maxFont'] > MAX_FONT_PX
            gpad = [g for g in r['groupPads'] if min(g['side'], g['top'], g['bottom']) < MIN_GROUP_PAD]
            gaps = [g for g in r['gaps'] if g['gap'] < MIN_GAP]
            ok = not r['overflow'] and not r['smallTexts'] and not tight and not big and not gpad and not gaps
            failed |= not ok
            print(f"--- 表示幅 {w}px: {'OK' if ok else 'NG'}")
            print(f"  図の幅 {r['svgWidth']:.0f}px / 縮小率 {r['scale']:.2f} / 最小文字 {r['minFont']:.1f}px")
            if r['overflow']: print('  NG はみ出し')
            if big: print(f"  NG 文字が大きすぎる（最大{r['maxFont']:.1f}px）")
            for t, fs in r['smallTexts'][:8]: print(f'  NG 文字が小さい: {t} ({fs}px)')
            for n in tight[:8]: print(f"  NG 余白が狭い: {n['label']} (左右{n['padX']}px 上下{n['padY']}px)")
            for g in gpad[:8]: print(f"  NG まとまりの余白が狭い: {g['label']} (左右{g['side']}px 上{g['top']}px 下{g['bottom']}px)")
            for g in gaps[:8]: print(f"  NG 箱の間隔が狭い: {g['a']} と {g['b']} ({g['gap']}px)")
            if w == widths[0]:
                pads = [n for n in r['tightNodes']]
                if pads: print(f"  文字と枠の余白 最小: 左右{min(n['padX'] for n in pads)}px 上下{min(n['padY'] for n in pads)}px")
                if r['groupPads']: print('  まとまりの余白:', [(g['label'], g['side'], g['top'], g['bottom']) for g in r['groupPads']])
                if r['gaps']: print(f"  箱の間隔 最小: {min(g['gap'] for g in r['gaps'])}px")
            pg.close()
        b.close()
    sys.exit(1 if failed else 0)

main()

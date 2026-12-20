// ベースカラー1色から、図の配色（ライト用・ダーク用）を作る。
// 使い方: node tools/palette.mjs "#0047ab"
// 色はベースカラーの濃淡（白や背景色を混ぜた段階）と、文字用の灰色だけで作る。
import { writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
const base = process.argv[2] || '#0047ab';
const root = resolve(dirname(new URL(import.meta.url).pathname), '..');
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const hex = c => '#' + c.map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
const mix = (a, b, w) => hex(rgb(a).map((v, i) => v * w + rgb(b)[i] * (1 - w)));   // a を w の割合で混ぜる
const tint = (c, w) => mix('#ffffff', c, w);   // 白を w 混ぜる
const shade = (c, w) => mix('#000000', c, w);  // 黒を w 混ぜる
const BG_DARK = '#222222';
const light = {
  ink: '#212529', muted: '#495057',
  'group-bg': tint(base, .94), 'group-line': tint(base, .75), 'group-label': shade(base, .2),
  card: '#ffffff', 'card-line': tint(base, .55),
  'layer-1': tint(base, .55), 'layer-2': base, 'layer-3': shade(base, .35),
  'layer-1-bg': '#ffffff', 'layer-2-bg': tint(base, .9), 'layer-3-bg': tint(base, .8),
  line: tint(base, .2), ctl: tint(base, .5), accent: base,
};
const lb = tint(base, .5);  // ダークでのベースカラー（ページの見出しと同じ明るさ）
const dark = {
  ink: '#dee2e6', muted: '#adb5bd',
  'group-bg': mix(base, BG_DARK, .14), 'group-line': mix(base, BG_DARK, .45), 'group-label': tint(base, .6),
  card: '#2b2e33', 'card-line': mix(lb, BG_DARK, .55),
  'layer-1': mix(lb, BG_DARK, .55), 'layer-2': lb, 'layer-3': tint(base, .75),
  'layer-1-bg': '#2b2e33', 'layer-2-bg': mix(base, BG_DARK, .22), 'layer-3-bg': mix(base, BG_DARK, .35),
  line: tint(base, .4), ctl: mix(lb, BG_DARK, .6), accent: lb,
};
for (const [mode, v] of [['light', light], ['dark', dark]]) {
  const body = Object.entries(v).map(([k, c]) => `  ${k}: "${c}"`).join('\n');
  writeFileSync(resolve(root, `theme/palette-${mode}.d2`), `# 自動生成（tools/palette.mjs ${base}）。手で編集しない\nvars: {\n${body}\n}\n`);
}
console.log('palette for', base);

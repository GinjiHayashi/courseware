// D2の図をライト用・ダーク用のSVGに描画する。
// 使い方: node tools/build.mjs src/gcp-platform.d2 [tala|elk|dagre]
// 手元にD2の本体（CLI）があれば、`...@` の読み込みとアイコンのパスはCLIがそのまま解決する。
// ここではD2.js（1ファイルしか扱えない）を使うため、読み込みとアイコンを事前に展開している。
import { D2 } from '@terrastruct/d2';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, resolve, basename } from 'node:path';
import { execFileSync } from 'node:child_process';

const [srcPath, layout = 'tala'] = process.argv.slice(2);
const root = resolve(dirname(new URL(import.meta.url).pathname), '..');

function expand(path) {
  const dir = dirname(path);
  let text = readFileSync(path, 'utf8');
  text = text.replace(/^\.\.\.@(.+)$/gm, (_, p) => expand(resolve(dir, p.trim())));
  text = text.replace(/icon: (\.\.?\/[^\s;}]+)/g, (_, p) => {
    const svg = readFileSync(resolve(dir, p));
    return `icon: "data:image/svg+xml;base64,${svg.toString('base64')}"`;
  });
  // service の文字は右寄せになるため、各行の末尾に全角空白を足して右側の余白を作る
  text = text.replace(/"([^"]+)" \{class: service/g,
    (_, lab) => '"' + lab.split('\\n').map(l => l + '\u3000 ').join('\\n') + '" {class: service');
  return text;
}

const body = expand(resolve(srcPath));

// 図の文字だけを含む日本語フォントを作る（文字幅を正しく計算させるため）
const fontDir = resolve(root, 'tools/fonts');
writeFileSync(resolve(fontDir, 'chars.txt'), body);
execFileSync('python3', [resolve(root, 'tools/mkfont.py'), 'chars.txt'], { cwd: fontDir });
const reg = new Uint8Array(readFileSync(resolve(fontDir, 'jp-regular.ttf')));
const bold = new Uint8Array(readFileSync(resolve(fontDir, 'jp-bold.ttf')));

// D2は箱の大きさに合わせてアイコンを拡大するため、描画後に一定の大きさへ縮める
const ICON_SIZE = 36;
function shrinkIcons(svg, size) {
  return svg.replace(/<image ([^>]*?)x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"/g,
    (m, pre, x, y, w, h) => {
      const cy = +y + +h / 2;
      return `<image ${pre}x="${(+x + 18).toFixed(1)}" y="${(cy - size / 2).toFixed(1)}" width="${size}" height="${size}"`;
    });
}

// D2は行間を指定できないため、描画後に複数行の文字の行間をそろえる（文字サイズの倍数）
const LINE_HEIGHT = 1.5;
function setLineHeight(svg, lh) {
  return svg.replace(/<text ([^>]*?)y="([\d.-]+)"([^>]*?)font-size:([\d.]+)px([^>]*)>((?:<tspan[^>]*>[\s\S]*?<\/tspan>)+)<\/text>/g,
    (m, a, y, b, fs, c, spans) => {
      const n = (spans.match(/<tspan/g) || []).length;
      if (n < 2) return m;
      const step = +fs * lh;
      let i = 0, oldStep = 0;
      const out = spans.replace(/dy="([\d.-]+)"/g, (mm, dy) => { if (i++ === 0) return mm; oldStep = +dy; return `dy="${step.toFixed(1)}"`; });
      const ny = (+y - (step - oldStep) * (n - 1) / 2).toFixed(1);
      return `<text ${a}y="${ny}"${b}font-size:${fs}px${c}>${out}</text>`;
    });
}

const d2 = new D2();
const name = basename(srcPath, '.d2');
for (const mode of ['light', 'dark']) {
  const palette = readFileSync(resolve(root, `theme/palette-${mode}.d2`), 'utf8');
  const src = palette + '\n' + body;
  const r = await d2.compile(src, {
    layout, fontRegular: reg, fontBold: bold, fontSemibold: bold, fontItalic: reg,
  });
  let svg = await d2.render(r.diagram, { ...r.renderOptions, pad: 8, noXMLTag: true, center: true });
  svg = shrinkIcons(svg, ICON_SIZE);
  svg = setLineHeight(svg, LINE_HEIGHT);
  // 本来の幅を指定し、表示側の max-width:100% で縮小だけを許す（拡大させない）
  svg = svg.replace(/<svg ([^>]*?)viewBox="0 0 ([\d.]+) ([\d.]+)"/, '<svg $1width="$2" height="$3" viewBox="0 0 $2 $3"');
  const out = resolve(root, `build/${name}-${mode}.svg`);
  writeFileSync(out, svg);
  console.log(out);
}
process.exit(0);

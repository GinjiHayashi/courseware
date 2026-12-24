"""データの流れ：ソースからダッシュボードまで。
伝えたいこと：生データはCloud Storageを経て、BigQuery内で3層に磨かれる
"""

from common import Canvas, args, icon, palette, width

a = args()
c = palette(a.mode, "diagram")
cv = Canvas("diagram")
W = 760
SIZE, PITCH = 15, 22.5
BOX_H = 76


def two_lines(x, y, first, second, anchor="start"):
    """名前と説明の2行。y は箱の上端。"""
    cv.text(x, y + 33, first, fill=c["ink"], anchor=anchor)
    cv.text(x, y + 33 + PITCH, second, fill=c["muted"], anchor=anchor)


def service(x, y, name, note, icon_name, w):
    cv.add(f'<rect x="{x}" y="{y}" width="{w}" height="{BOX_H}" rx="8" fill="{c["card"]}" stroke="{c["card-line"]}"/>')
    cv.add(icon(icon_name, x + 16, y + (BOX_H - 36) / 2))
    two_lines(x + 64, y, name, note)


def service_width(*texts):
    return round(64 + max(width(t, SIZE) for t in texts) + 20)


def arrow(x1, y1, x2, y2, color):
    cv.add(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{color}" stroke-width="2" fill="none"/>')
    dx, dy = x2 - x1, y2 - y1
    n = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / n, dy / n
    p1 = (x2 - 9 * ux + 5 * uy, y2 - 9 * uy - 5 * ux)
    p2 = (x2 - 9 * ux - 5 * uy, y2 - 9 * uy + 5 * ux)
    cv.add(f'<path d="M{x2},{y2} L{p1[0]:.1f},{p1[1]:.1f} L{p2[0]:.1f},{p2[1]:.1f} Z" fill="{color}"/>')


# データソース（まとまり）
sources = [("PostgreSQL", "アプリのDB", "postgresql"), ("Google Analytics", "アクセスログ", "google-analytics"),
           ("Google Sheets", "手入力のマスタ", "google-sheets")]
sw = max(service_width(n, d) for n, d, _ in sources)
gap = 16
group_w = 3 * sw + 2 * gap + 40
gx = (W - group_w) / 2
gy = 20
group_h = 44 + 24 + BOX_H + 20
cv.add(f'<rect x="{gx}" y="{gy}" width="{group_w}" height="{group_h}" rx="12" fill="{c["group-bg"]}" stroke="{c["group-line"]}"/>')
cv.text(gx + 20, gy + 32, "データソース", size=16, weight=700, fill=c["group-label"])
centers = []
for i, (name, note, ic) in enumerate(sources):
    x = gx + 20 + i * (sw + gap)
    service(x, gy + 68, name, note, ic, sw)
    centers.append(x + sw / 2)

# Cloud Storage
gcs_w = service_width("Cloud Storage", "生データを保存")
gcs_x, gcs_y = (W - gcs_w) / 2, gy + group_h + 56
service(gcs_x, gcs_y, "Cloud Storage", "生データを保存", "cloud-storage", gcs_w)
for cx in centers:
    arrow(cx, gy + 68 + BOX_H, W / 2 + (cx - W / 2) * 0.3, gcs_y - 2, c["line"])

# BigQuery（まとまり）と3層
layers = [("Bronze", "生データの複製", "layer-1", "layer-1-bg"), ("Silver", "型・重複を整形", "layer-2", "layer-2-bg"),
          ("Gold", "集計・指標", "layer-3", "layer-3-bg")]
lw = round(max(width(t, SIZE) for _, t, _, _ in layers) + 40)
lgap = 64
bq_w = 3 * lw + 2 * lgap + 40
bq_x, bq_y = (W - bq_w) / 2, gcs_y + BOX_H + 56
bq_h = 44 + 24 + BOX_H + 20
cv.add(f'<rect x="{bq_x}" y="{bq_y}" width="{bq_w}" height="{bq_h}" rx="12" fill="{c["group-bg"]}" stroke="{c["group-line"]}"/>')
cv.add(icon("bigquery", bq_x + 20, bq_y + 12, 28))
cv.text(bq_x + 56, bq_y + 32, "BigQuery", size=16, weight=700, fill=c["group-label"])
arrow(W / 2, gcs_y + BOX_H, W / 2, bq_y - 2, c["line"])
cv.text(W / 2 + 10, gcs_y + BOX_H + 33, "ロード", size=13, fill=c["muted"])
lx = []
for i, (name, note, line, bg) in enumerate(layers):
    x = bq_x + 20 + i * (lw + lgap)
    y = bq_y + 68
    cv.add(f'<rect x="{x}" y="{y}" width="{lw}" height="{BOX_H}" rx="8" fill="{c[bg]}" stroke="{c[line]}" stroke-width="2"/>')
    two_lines(x + lw / 2, y, name, note, anchor="middle")
    lx.append(x)
for i in range(2):
    x1, x2 = lx[i] + lw, lx[i + 1]
    y = bq_y + 68 + BOX_H / 2 + 8
    arrow(x1 + 4, y, x2 - 4, y, c["line"])
    cv.text((x1 + x2) / 2, y - 10, "dbt", size=13, fill=c["muted"], anchor="middle")

# Looker
lk_w = service_width("Looker", "ダッシュボード")
lk_x, lk_y = (W - lk_w) / 2, bq_y + bq_h + 56
gold_cx = lx[2] + lw / 2
cv.add(f'<path d="M{gold_cx},{bq_y + 68 + BOX_H} L{gold_cx},{bq_y + bq_h + 28} L{W / 2},{bq_y + bq_h + 28}" '
       f'stroke="{c["line"]}" stroke-width="2" fill="none"/>')
arrow(W / 2, bq_y + bq_h + 28, W / 2, lk_y - 2, c["line"])
cv.text(gold_cx + 10, bq_y + bq_h + 18, "参照", size=13, fill=c["muted"])
service(lk_x, lk_y, "Looker", "ダッシュボード", "looker", lk_w)

cv.save(a.path, W, round(lk_y + BOX_H + 20))

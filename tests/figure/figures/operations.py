"""運用：誰が何を動かすか。
伝えたいこと：Composerが処理の順番を管理し、dbtの変更はGitHub Actionsが配置する
"""

from common import Canvas, args, icon, palette, width

a = args()
c = palette(a.mode, "diagram")
cv = Canvas("diagram")
W, H, BOX_H, PITCH = 760, 0, 76, 22.5


def service(x, y, name, note, icon_name):
    w = round(64 + max(width(name, 15), width(note, 15)) + 20)
    cv.add(f'<rect x="{x}" y="{y}" width="{w}" height="{BOX_H}" rx="8" fill="{c["card"]}" stroke="{c["card-line"]}"/>')
    cv.add(icon(icon_name, x + 16, y + 20))
    cv.text(x + 64, y + 33, name, fill=c["ink"])
    cv.text(x + 64, y + 33 + PITCH, note, fill=c["muted"])
    return w


def line(points, color, dashed=False):
    d = " ".join(f"{'M' if i == 0 else 'L'}{x},{y}" for i, (x, y) in enumerate(points))
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    cv.add(f'<path d="{d}" stroke="{color}" stroke-width="2" fill="none"{dash}/>')
    (x1, y1), (x2, y2) = points[-2], points[-1]
    if x1 == x2:
        s = 1 if y2 > y1 else -1
        head = f"M{x2},{y2} L{x2 - 5},{y2 - 9 * s} L{x2 + 5},{y2 - 9 * s} Z"
    else:
        s = 1 if x2 > x1 else -1
        head = f"M{x2},{y2} L{x2 - 9 * s},{y2 - 5} L{x2 - 9 * s},{y2 + 5} Z"
    cv.add(f'<path d="{head}" fill="{color}"/>')


top, mid, low = 20, 176, 332
gha_w = service(20, top, "GitHub Actions", "dbtのテストと配置", "github-actions")
cmp_w = service(420, top, "Cloud Composer", "処理を順に実行", "cloud-composer")
dbt_w = service(20, mid, "dbt", "SQLで変換", "dbt")
gcs_w = service(420, mid, "Cloud Storage", "取り込み", "cloud-storage")
bq_w = service(220, low, "BigQuery", "3層のテーブル", "bigquery")

ctl, flow = c["ctl"], c["line"]
line([(20 + gha_w / 2, top + BOX_H), (20 + gha_w / 2, mid - 2)], ctl, dashed=True)
cv.text(20 + gha_w / 2 + 10, top + BOX_H + 44, "配置", size=13, fill=c["muted"])
line([(420 + cmp_w / 2, top + BOX_H), (420 + cmp_w / 2, mid - 2)], ctl, dashed=True)
cv.text(420 + cmp_w / 2 + 10, top + BOX_H + 44, "1. 取り込み", size=13, fill=c["muted"])
line([(420, top + BOX_H / 2 + 14), (300, top + BOX_H / 2 + 14), (300, mid + BOX_H / 2), (20 + dbt_w + 2, mid + BOX_H / 2)],
     ctl, dashed=True)
cv.text(310, top + BOX_H / 2 + 56, "2. 変換を実行", size=13, fill=c["muted"])
line([(20 + dbt_w / 2, mid + BOX_H), (20 + dbt_w / 2, low + BOX_H / 2), (218, low + BOX_H / 2)], flow)
cv.text(20 + dbt_w / 2 + 10, mid + BOX_H + 30, "SQLを実行", size=13, fill=c["muted"])
line([(420 + gcs_w / 2, mid + BOX_H), (420 + gcs_w / 2, low + BOX_H / 2), (220 + bq_w + 2, low + BOX_H / 2)], flow)
cv.text(420 + gcs_w / 2 + 10, mid + BOX_H + 30, "ロード", size=13, fill=c["muted"])

cv.save(a.path, W, low + BOX_H + 20)

"""ビルド済みのページを、画面の幅と明るさを変えて撮る。長いページは上から順に分ける。

使い方: python shoot_page.py <ユニットのID> --out <フォルダ>（教材リポジトリのルートで実行）
撮る前に、quarto render か check_pages.py で _site/ を作っておく。
"""

import argparse
import functools
import http.server
import sys
import threading
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ModuleNotFoundError:
    sys.exit("Playwright がありません。python _kit/tools/setup_env.py を実行してください")

OVERLAP = 120  # 続きの画像と重ねる高さ。図や文字が境目で切れても、どちらかで見えるようにする
VIEWS = [("light", 1280, 1400), ("dark", 1280, 1400), ("narrow", 390, 1600)]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def shoot(page, name, width, height, out):
    """ページを高さごとに分けて撮り、ファイル名の一覧を返す。"""
    page.set_viewport_size({"width": width, "height": height})
    # 確認問題の解答など、折りたたみの中も撮る
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    page.evaluate("document.fonts.ready")
    # 動画は始まりの画面だけでは中身がわからないので、中ほどの場面で止める。
    # このサーバーは途中からの読み込みに応じないので、全体を読み込んでから位置を動かす
    page.evaluate("""() => Promise.all([...document.querySelectorAll('.kit-video')].map(async box => {
        const video = box.querySelector('video'), slider = box.querySelector('input[type=range]');
        const wait = name => new Promise(done => { video.addEventListener(name, done, { once: true }); setTimeout(done, 5000); });
        const data = await (await fetch(video.src)).blob(), loaded = wait('loadedmetadata');
        video.src = URL.createObjectURL(data);
        await loaded;
        const moved = wait('seeked');
        if (slider) { slider.value = video.duration / 2; slider.dispatchEvent(new Event('input')); }
        else video.currentTime = video.duration / 2;
        await moved;
    }))""")
    page.wait_for_timeout(500)
    total = page.evaluate("document.documentElement.scrollHeight")
    files = []
    for number, top in enumerate(range(0, max(total - OVERLAP, 1), height - OVERLAP), 1):
        file = out / f"{name}-{number:02d}.png"
        page.screenshot(path=file, full_page=True, clip={"x": 0, "y": top, "width": width, "height": min(height, total - top)})
        files.append(file)
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("unit")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    site = Path("_site").resolve()
    target = f"lecture/{args.unit}/index.html"
    if not (site / target).is_file():
        sys.exit(f"_site/{target} がありません。先に python _kit/tools/check_pages.py を実行してください")
    args.out.mkdir(parents=True, exist_ok=True)
    for old in args.out.glob("*-[0-9][0-9].png"):
        old.unlink()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=site))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, width, height in VIEWS:
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/{target}")
            if name == "dark":
                page.locator(".quarto-color-scheme-toggle").first.click()
            print("\n".join(str(f) for f in shoot(page, name, width, height, args.out)))
            page.close()
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    main()

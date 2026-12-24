"""教材づくりに使う道具をそろえる。すでに入っているものは入れ直さない。

入れるもの
- Quarto
- 図に埋め込む書体（Noto Sans JP と Roboto Mono の標準と太字）
- Python のライブラリ（検査と作図に使うもの、教材の requirements.txt に書いたもの）
- 画面の検査に使う Playwright。ブラウザーが用意されている環境では、それに合う版を入れる

プロジェクトのスレッドは、始まるたびに作業場所が新しくなるので、作業の前に毎回実行する。
Pythonの標準ライブラリだけで動く。版を変えるときは、下の定数とチェックサムを一緒に直す。

使い方: python _kit/tools/setup_env.py [--check]
--check を付けると、足りないものを示すだけで、何も入れない。足りなければ終了コード1を返す。
"""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

QUARTO = "1.11.9"
QUARTO_SUMS = {
    "amd64": "9d037baa3b38ffac7217edca1d2e53760b0fab4d5749220740a32056e03a1530",
    "arm64": "8a96da89026c8cba0fc2607f62d99836eae8c5b65465b5d476af16f54c10d191",
}
PACKAGES = {"matplotlib": "3.11.2", "fonttools": "4.69.1", "brotli": None, "pyyaml": "6.0.5"}  # None は版を問わない
PLAYWRIGHT = "1.66.0"  # ブラウザーが用意されていない環境で使う版

# 書体は google/fonts のコミットで固定する（どちらも SIL Open Font License 1.1）
FONTS_URL = "https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl"
FONTS = {
    "NotoSansJP": ("notosansjp/NotoSansJP%5Bwght%5D.ttf", "c2f3b4d463500a2ddcd3849cded1fceeb9fd6d1c32e6cbecd568453ba50fc68f"),
    "RobotoMono": ("robotomono/RobotoMono%5Bwght%5D.ttf", "66a80e79d17e4c7cabd162e2916578a4cc08fd19eef6e2a643305eae9c567b2b"),
}
WEIGHTS = {"Regular": 400, "Bold": 700}
FONT_DIR = Path("/usr/local/share/fonts/courseware")  # 図の原稿が、この場所から読む


def run(*command):
    result = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{' '.join(map(str, command))}\n{result.stderr.strip()[-1500:]}")
    return result.stdout.strip()


def download(url, checksum):
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read()
    actual = hashlib.sha256(data).hexdigest()
    if actual != checksum:
        raise RuntimeError(f"チェックサムが違います：{url}\n  期待した値 {checksum}\n  実際の値   {actual}")
    return data


def quarto_ready():
    return bool(shutil.which("quarto")) and run("quarto", "--version") == QUARTO


def install_quarto():
    machine = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower())
    if platform.system() != "Linux" or not machine:
        raise RuntimeError(f"この環境には自動で入れられません。Quarto {QUARTO} を入れてください：https://quarto.org/docs/download/")
    name = f"quarto-{QUARTO}-linux-{machine}.tar.gz"
    data = download(f"https://github.com/quarto-dev/quarto-cli/releases/download/v{QUARTO}/{name}", QUARTO_SUMS[machine])
    base = Path("/opt")
    folder = base / f"quarto-{QUARTO}"
    with tempfile.TemporaryDirectory(dir=base) as temp:  # 途中で止まっても、壊れたフォルダを残さない
        archive = Path(temp) / name
        archive.write_bytes(data)
        with tarfile.open(archive) as tar:
            tar.extractall(temp, filter="data")
        shutil.rmtree(folder, ignore_errors=True)
        (Path(temp) / f"quarto-{QUARTO}").rename(folder)
    link = Path("/usr/local/bin/quarto")
    link.unlink(missing_ok=True)
    link.symlink_to(folder / "bin/quarto")


def missing_fonts():
    return [name for name in FONTS if not all((FONT_DIR / f"{name}-{w}.ttf").is_file() for w in WEIGHTS)]


def install_font(name):
    """太さを変えられる形式から、標準と太字を取り出す。そのまま図に埋め込むと、最も細い太さになることがあるため。"""
    path, checksum = FONTS[name]
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=FONT_DIR.parent) as temp:
        source = Path(temp) / f"{name}.ttf"
        source.write_bytes(download(f"{FONTS_URL}/{path}", checksum))
        for label, weight in WEIGHTS.items():
            made = Path(temp) / f"{name}-{label}.ttf"
            run(sys.executable, "-m", "fontTools", "varLib.instancer", "--static", "--update-name-table", "-o", made, source, f"wght={weight}")
            made.replace(FONT_DIR / made.name)


def bundled_playwright():
    """用意されているブラウザーに合う Playwright の版。なければ None。"""
    folder = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if not folder or not any(Path(folder).glob("chromium-*")) or not shutil.which("npm"):
        return None
    package = Path(run("npm", "root", "-g")) / "playwright/package.json"
    return json.loads(package.read_text(encoding="utf-8"))["version"] if package.is_file() else None


def missing_packages():
    wanted = dict(PACKAGES, playwright=bundled_playwright() or PLAYWRIGHT)
    listed = ROOT / "requirements.txt"
    if listed.is_file():
        for line in listed.read_text(encoding="utf-8").splitlines():
            found = re.match(r"\s*([A-Za-z0-9._-]+)(?:\[[^\]]*\])?\s*==\s*([^\s;#]+)", line)
            if found:
                wanted[found[1]] = found[2]
    missing = []
    for name, version in wanted.items():
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            installed = None
        if installed is None or (version and installed != version):
            missing.append(f"{name}=={version}" if version else name)
    return missing


def main():
    parser = argparse.ArgumentParser(description="教材づくりに使う道具をそろえる")
    parser.add_argument("--check", action="store_true", help="足りないものを示すだけで、何も入れない")
    args = parser.parse_args()

    packages, fonts, quarto = missing_packages(), missing_fonts(), not quarto_ready()
    needed = ([f"Quarto {QUARTO}"] if quarto else []) + [f"書体 {name}" for name in fonts] + packages
    if not needed:
        print("道具はそろっています")
        return
    print("足りないもの：" + "、".join(needed))
    if args.check:
        sys.exit(1)

    try:
        with ThreadPoolExecutor() as pool:
            jobs = [pool.submit(install_quarto)] if quarto else []
            if packages:  # 書体の取り出しに fontTools を使うので、先に入れる
                run(sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--root-user-action=ignore", *packages)
            jobs += [pool.submit(install_font, name) for name in fonts]
            for job in jobs:
                job.result()
        if fonts and shutil.which("fc-cache"):
            run("fc-cache", "-f")
        if any(p.startswith("playwright==") for p in packages) and not bundled_playwright():
            run(sys.executable, "-m", "playwright", "install", "--with-deps", "chromium")
        if not quarto_ready():
            raise RuntimeError("入れた Quarto を呼び出せません。/usr/local/bin が PATH にあるかを確かめてください")
    except (OSError, RuntimeError, tarfile.TarError) as error:
        sys.exit(f"道具をそろえられませんでした\n{error}")
    print("道具をそろえました")


if __name__ == "__main__":
    main()

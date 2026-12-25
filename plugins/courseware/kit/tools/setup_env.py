"""教材づくりに使う道具をそろえる。すでに入っているものは入れ直さない。

入れるもの
- Quarto
- 図に埋め込む書体（Noto Sans JP と Roboto Mono の標準と太字）
- 図に使うアイコンの素材集（一般のアイコンと製品のロゴ）
- Python のライブラリ（検査と作図に使うもの、教材の requirements.txt に書いたもの）
- 画面の検査に使う Playwright。ブラウザーが用意されている環境では、それに合う版を入れる
- --manim を付けたときだけ、動画を作る Manim と、数式を描く LaTeX（約1分かかり、450MBほど使うため）

プロジェクトのスレッドは、始まるたびに作業場所が新しくなるので、作業の前に毎回実行する。
Pythonの標準ライブラリだけで動く。版を変えるときは、下の定数とチェックサムを一緒に直す。

使い方: python _kit/tools/setup_env.py [--manim] [--check]
--check を付けると、足りないものを示すだけで、何も入れない。足りなければ終了コード1を返す。
"""

import argparse
import hashlib
import importlib.metadata
import io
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

# アイコンは npm の配布物から、SVGと利用条件だけを取り出す
ICONS = {
    "tabler": ("@tabler/icons", "3.62.0", "f29993e2339f7ab57936494bcd9b9c498e00d5a81936f17e51c42cde1c542016"),  # 一般のアイコン（MIT）
    "logos": ("simple-icons", "16.41.0", "1c3449241d3069e6cdb778f64477ac7e4ebc5fff3e315a46b06d5386eceb42c1"),  # 製品のロゴ（CC0-1.0）
}
ICON_DIR = Path("/usr/local/share/courseware/icons")  # 作図役が、ここから使うものを写す

MANIM = "0.22.1"
MANIM_DIR = Path("/opt/courseware-manim")  # ほかのライブラリと版がぶつからないように、専用の場所に入れる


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


def missing_icons():
    return [name for name, (_, version, _) in ICONS.items() if not (ICON_DIR / name / f"VERSION-{version}").is_file()]


def install_icons(name):
    package, version, checksum = ICONS[name]
    data = download(f"https://registry.npmjs.org/{package}/-/{package.split('/')[-1]}-{version}.tgz", checksum)
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ICON_DIR) as temp:  # 途中で止まっても、壊れたフォルダを残さない
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            wanted = [m for m in tar.getmembers() if re.match(r"package/(icons/.+\.svg|LICENSE[^/]*)$", m.name)]
            tar.extractall(temp, members=wanted, filter="data")
        made = Path(temp) / "package"
        (made / f"VERSION-{version}").touch()
        shutil.rmtree(ICON_DIR / name, ignore_errors=True)
        made.rename(ICON_DIR / name)


def manim_ready():
    return (MANIM_DIR / f"VERSION-{MANIM}").is_file() and all(map(shutil.which, ("ffmpeg", "latex", "dvisvgm")))


def install_manim():
    """文字を描く部品（Pango）は配布物に入っていないので、開発用のファイルから作る。"""
    system = [] if shutil.which("ffmpeg") else ["ffmpeg"]
    system += [] if shutil.which("latex") else ["texlive-latex-base"]
    system += [] if shutil.which("dvisvgm") else ["dvisvgm"]
    if not shutil.which("gcc"):
        system.append("build-essential")
    if not shutil.which("pkg-config") or subprocess.run(["pkg-config", "--exists", "pangocairo"]).returncode:
        system += ["libpango1.0-dev", "libcairo2-dev", "pkg-config"]
    if system:
        if not shutil.which("apt-get") or os.geteuid():
            raise RuntimeError(f"この環境には自動で入れられません。次を入れてから、もう一度実行してください：{' '.join(system)}")
        run("apt-get", "update", "-qq")
        run("apt-get", "install", "-y", "-qq", "--no-install-recommends", *system)
    if (MANIM_DIR / f"VERSION-{MANIM}").is_file():
        return
    shutil.rmtree(MANIM_DIR, ignore_errors=True)
    run(sys.executable, "-m", "venv", MANIM_DIR)
    run(MANIM_DIR / "bin/python", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", f"manim=={MANIM}")
    (MANIM_DIR / f"VERSION-{MANIM}").touch()  # 最後まで入ったときだけ置く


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
    parser.add_argument("--manim", action="store_true", help="動画を作る Manim もそろえる")
    args = parser.parse_args()

    packages, fonts, icons, quarto = missing_packages(), missing_fonts(), missing_icons(), not quarto_ready()
    needed = ([f"Quarto {QUARTO}"] if quarto else []) + [f"書体 {name}" for name in fonts] + [f"アイコン {ICONS[name][0]}" for name in icons] + packages
    manim = args.manim and not manim_ready()
    needed += [f"Manim {MANIM}"] if manim else []
    if not needed:
        print("道具はそろっています")
        return
    print("足りないもの：" + "、".join(needed))
    if args.check:
        sys.exit(1)

    try:
        with ThreadPoolExecutor() as pool:
            jobs = [pool.submit(install_quarto)] if quarto else []
            jobs += [pool.submit(install_icons, name) for name in icons]
            if packages:  # 書体の取り出しに fontTools を使うので、先に入れる
                run(sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--root-user-action=ignore", *packages)
            jobs += [pool.submit(install_font, name) for name in fonts]
            jobs += [pool.submit(install_manim)] if manim else []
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

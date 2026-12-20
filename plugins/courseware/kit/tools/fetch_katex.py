"""数式の表示に使う KaTeX を npm から取得する。

KaTeX はキットに入っているので、ふだんは実行しない。版を上げるときに、
VERSION と INTEGRITY（npm view katex@<版> dist.integrity）を直して実行する。

使い方: python kit/tools/fetch_katex.py
出力:   kit/theme/katex/
"""

import re
import shutil
from pathlib import Path

from npm_package import download

KATEX = Path(__file__).resolve().parent.parent / "theme" / "katex"
VERSION = "0.19.1"
INTEGRITY = "sha512-jG8uKntjSEcm2EpQOh0XturpPuuC9r3Sq5HLHdsFdWZT27E672SF19QEi+of0/YeOy15lDgRhKvr5614uRrEfA=="


def main():
    read = download("katex", VERSION, INTEGRITY)
    shutil.rmtree(KATEX, ignore_errors=True)
    (KATEX / "fonts").mkdir(parents=True)
    # woff2 だけを使い、woff と ttf の指定は外す
    css = re.sub(r',url\([^)]*\.(?:woff|ttf)\) format\("\w+"\)', "", read("dist/katex.min.css").decode())
    (KATEX / "katex.min.css").write_text(css, encoding="utf-8")
    for font in sorted(set(re.findall(r"url\((fonts/[\w-]+\.woff2)\)", css))):
        (KATEX / font).write_bytes(read(f"dist/{font}"))
    (KATEX / "katex.min.js").write_bytes(read("dist/katex.min.js"))
    (KATEX / "LICENSE.txt").write_bytes(read("LICENSE"))
    print(f"取得: katex {VERSION}")


if __name__ == "__main__":
    main()

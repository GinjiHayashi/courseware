"""ページに同梱する書体を npm の Fontsource から取得する。

書体はキットに入っているので、ふだんは実行しない。版を上げるときに、
PACKAGES の version と integrity（npm view <名前>@<版> dist.integrity）を直して実行する。

使い方: python kit/tools/fetch_fonts.py
出力:   kit/theme/fonts/（woff2、fonts.css、ライセンス文）
"""

import re
import shutil
from pathlib import Path

from npm_package import download

FONTS = Path(__file__).resolve().parent.parent / "theme" / "fonts"
PACKAGES = [
    {
        "name": "noto-sans-jp",
        "version": "5.3.2",
        "integrity": "sha512-u0L7ctzYPVNcNXSgnclPMaf/VTTmT5bE4FucRZFpQKnezCx9Q2HNFBgMGy6U6FfYkxdymu5WWstp3dxicyRsnA==",
        "css": ["400.css", "700.css"],
    },
    {
        "name": "roboto-mono",
        "version": "5.3.1",
        "integrity": "sha512-yjxz2b7hK2UgC+cL2GTslEH5lQwSiG9kjryGvUek1lySCq/3Z04k4CqDeho0CAEo/v9zGDXK7HFZ/F3tt47HsA==",
        "css": ["latin-400.css", "latin-700.css"],
    },
]


def main():
    shutil.rmtree(FONTS, ignore_errors=True)
    (FONTS / "files").mkdir(parents=True)
    css = ["/* fetch_fonts.py で作ったファイル。手で編集しない */"]
    for package in PACKAGES:
        read = download(f"@fontsource/{package['name']}", package["version"], package["integrity"])
        for css_name in package["css"]:
            # woff2 だけを使い、woff の指定は外す
            text = re.sub(r", url\([^)]*\.woff\) format\('woff'\)", "", read(css_name).decode())
            for font in re.findall(r"url\(\./files/([\w.-]+\.woff2)\)", text):
                (FONTS / "files" / font).write_bytes(read(f"files/{font}"))
            css.append(text.strip())
        (FONTS / f"LICENSE-{package['name']}.txt").write_bytes(read("LICENSE"))
        print(f"取得: {package['name']} {package['version']}")
    (FONTS / "fonts.css").write_text("\n".join(css) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

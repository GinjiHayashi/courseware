"""npm のパッケージを、版とチェックサムを確かめて取得する。

キットに同梱する部品を更新する fetch_*.py から使う。
"""

import base64
import hashlib
import io
import tarfile
import urllib.request


def download(name, version, integrity):
    """パッケージを取得し、中のファイルを読む関数を返す。integrity は npm view <名前>@<版> dist.integrity の値。"""
    base = name.split("/")[-1]
    url = f"https://registry.npmjs.org/{name}/-/{base}-{version}.tgz"
    with urllib.request.urlopen(url) as response:
        data = response.read()
    actual = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if actual != integrity:
        raise SystemExit(f"{name} {version} のチェックサムが一致しません")
    archive = tarfile.open(fileobj=io.BytesIO(data))
    return lambda path: archive.extractfile(f"package/{path}").read()

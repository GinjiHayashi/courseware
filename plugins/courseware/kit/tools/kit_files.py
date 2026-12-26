"""教材の _kit/ が、プラグインの入れたままかを、チェックサムで確かめる。

チェックサムの一覧（_kit/CHECKSUMS）は、教材を作るときとキットを更新するときに書く。
ベースカラーを変えられる tokens.json と、ビルドで作られるファイルは調べない。
Pythonの標準ライブラリだけで動く。check_contract.py、init_course.py、update_kit.py が使う。
"""

import hashlib
from pathlib import Path

LIST = "CHECKSUMS"
SKIP = {LIST, "tokens.json", "palette.json", "theme/tokens-light.scss", "theme/tokens-dark.scss"}


def sums(kit):
    """{パス: チェックサム} を返す。"""
    files = (p for p in Path(kit).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    names = {p.relative_to(kit).as_posix(): p for p in files}
    return {name: hashlib.sha256(names[name].read_bytes()).hexdigest() for name in sorted(names) if name not in SKIP}


def write(kit):
    lines = [f"{digest}  {name}\n" for name, digest in sums(kit).items()]
    (Path(kit) / LIST).write_text("".join(lines), encoding="utf-8")


def changed(kit):
    """入れたときから変わったファイルを (パス, 変わり方) の一覧で返す。チェックサムの一覧がない教材（0.19.2 まで）では空。"""
    path = Path(kit) / LIST
    if not path.is_file():
        return []
    before = {name: digest for digest, name in (line.split("  ", 1) for line in path.read_text(encoding="utf-8").splitlines() if "  " in line)}
    now = sums(kit)
    found = [(name, "消えています" if name not in now else "書き換えられています") for name in before if now.get(name) != before[name]]
    return found + [(name, "足されています") for name in now if name not in before]

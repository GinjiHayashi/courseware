"""ページの文章を調べ、読みにくくなりやすいところを示す。直すかどうかは、読んで決める。

使い方: python _kit/tools/check_text.py [原稿のファイル…]（教材リポジトリのルートで実行。省くと全ページ）
指摘があっても終了コードは0。
"""

import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_source import blocks, pages  # noqa: E402

MAX_LENGTH = 80  # 1文の長さの目安（文字）

SENTENCE = re.compile(r"[^。！？]*(?:[。！？]+[*）)」』]*|$)", re.S)
POLITE = re.compile(r"(です|ます|でした|ました|ません|でしょう|ましょう|ください)(か|ね|よ)?$")
QUESTION = re.compile(r"([?？]|か|とは)$")
# 避ける言い回しと、直し方
PHRASES = [
    (r"ことができ", "「〜できます」と短く書く"),
    (r"ことが可能", "「〜できます」と短く書く"),
    (r"を可能に", "何がどうなるかを書く（例：速くなります）"),
    (r"を(行い|行う|行っ|行わ)", "「〜します」と短く書く"),
    (r"非常に|きわめて|鍵とな|画期的", "大げさな言葉を消し、何がどうなるかを書く"),
    (r"(見て|学んで|確認して)いきましょう|について(見|説明し|解説し)ていきます", "前置きを消し、結論から書く"),
    (r"(覚えて|押さえて)おきましょう", "呼びかけを消し、理由を書く"),
    (r"(単なる|ただの)[^。]{1,20}ではなく", "否定からの言い換えをやめ、何であるかを書く"),
    (r"[→⇒]", "記号を言葉にする"),
]


def plain(text):
    """Markdownの記号を除き、画面に出る文字だけにする。"""
    text = re.sub(r"\$[^$]+\$", "式", text)
    text = re.sub(r"\[\[\d+\]\]\(#source-\d+\)(\{[^}]*\})?", "", text)  # 出典を指す [1] は文に数えない
    text = re.sub(r"\[!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?\]\([^)]*\)", "", text)  # 図と動画の、画像の説明
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)(\{[^}]*\})?", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\{[^}]*\}", r"\1", text)
    return re.sub(r"\*\*|`|\n|</?\w[^>]*>", "", text).strip()


def check_sentence(kind, sentence):
    """1文を調べ、指摘の一覧を返す。"""
    found = []
    text = plain(sentence)
    if len(text) > MAX_LENGTH:
        found.append(f"1文が{len(text)}文字あります（目安は{MAX_LENGTH}文字まで）。文を分けられないか確かめる")
    ended = re.sub(r"(（[^（）]*）)?[。！？]+[）」』]*$", "", text)
    if kind in ("paragraph", "item") and ended != text and not POLITE.search(ended):
        found.append("です・ます調ではない文です")
    if re.fullmatch(r"\*\*[^*]+\*\*[。！？]?", sentence.strip()) and (kind == "paragraph" or re.search(r"[。！？]", sentence)):
        found.append("文全体が太字です。重要な部分だけにする")
    words = re.sub(r"`[^`]*`|「[^」]*」", "", sentence)  # コードと引用は調べない
    for pattern, advice in PHRASES:
        if match := re.search(pattern, words):
            if match[0] in "→⇒" and kind == "cell":
                continue
            found.append(f"「{match[0]}」：{advice}")
    return found


def check(path):
    """原稿を調べ、(行, 指摘, 該当する文) の一覧を返す。"""
    found = []
    for block in blocks(path):
        if block.kind == "heading" and QUESTION.search(plain(block.text)):
            found.append((block.line, "見出しが疑問形です。何の話かがわかる名詞句にする", plain(block.text)))
        if block.kind not in ("paragraph", "item", "cell"):
            continue
        for match in SENTENCE.finditer(block.text):
            if match[0].strip():
                start = match.start() + len(match[0]) - len(match[0].lstrip())
                line = block.line + block.text.count("\n", 0, start)
                found += [(line, message, plain(match[0])) for message in check_sentence(block.kind, match[0])]
    return found


def main():
    root = Path.cwd()
    targets = [Path(name).resolve() for name in sys.argv[1:]] or pages(root)
    if missing := [str(path) for path in targets if not path.is_file()]:
        sys.exit(f"ファイルがありません：{'、'.join(missing)}")
    lines = []
    for path in targets:
        name = path.relative_to(root) if path.is_relative_to(root) else path
        for line, message, text in check(path):
            lines += [f"- {name}:{line}: {message}", f"    {text if len(text) <= 60 else text[:60] + '…'}"]
    print("\n".join(["確かめるところ（文章）", *lines]) if lines else "文章に、確かめるところはありません")


if __name__ == "__main__":
    main()

"""ページの文章を調べ、読みにくくなりやすいところを示す。直すかどうかは、読んで決める。

使い方: python _kit/tools/check_text.py [--bold] [原稿のファイル…]（教材リポジトリのルートで実行。省くと全ページ）
--bold を付けると、太字だけを節ごとに抜き出す。拾って読み、節の要点がわかるかを確かめる。
指摘があっても終了コードは0。
"""

import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_source import blocks, pages  # noqa: E402

MAX_LENGTH = 80  # 1文の長さの目安（文字）
ENDING_RUN = 3  # 同じ文末の文が、これだけ続いたら指摘する
ENDINGS = ("ません", "ください", "です", "ます")  # 「〜します」は「ます」に含める
BOLD_SHARE = (10, 30)  # 節の文章のうち、太字にする割合の目安（%）
BOLD_MIN_TEXT = 150  # これより文章が短い節は、割合を調べない（文字）
FIXED_SECTIONS = {"TL;DR", "全体像", "確認問題", "出典"}  # 太字で要点を示す節ではない部分

BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)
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


def whole_bold(sentence):
    """文全体が太字か。出典の [1] と句読点は数えない。"""
    def bare(text):
        return re.sub(r"[。、！？\s]", "", plain(text))
    return bool(bare(sentence)) and "".join(bare(text) for text in BOLD.findall(sentence)) == bare(sentence)


def sections(path):
    """解説の節ごとに、(行, 見出し, 文章の文字数, 太字の一覧) を返す。表とコードは数えない。"""
    found, current = [], None
    for block in blocks(path):
        if block.kind == "heading" and block.level == 2:
            name = plain(block.text)
            current = None if name in FIXED_SECTIONS else [block.line, name, 0, []]
            if current:
                found.append(current)
        elif current and block.kind in ("paragraph", "item"):
            current[2] += len(plain(block.text))
            current[3] += [plain(text) for text in BOLD.findall(block.text)]
    return found


def share(length, bolds):
    return round(100 * sum(map(len, bolds)) / length) if length else 0


def check_bold(path):
    """節ごとに、太字の割合が目安に収まっているかを調べる。"""
    found = []
    for line, name, length, bolds in sections(path):
        rate = share(length, bolds)
        if length >= BOLD_MIN_TEXT and not BOLD_SHARE[0] <= rate <= BOLD_SHARE[1]:
            found.append((line, f"太字が文章の{rate}%です（目安は{BOLD_SHARE[0]}〜{BOLD_SHARE[1]}%）。太字だけで節の要点がわかるかを確かめる", name))
    return found


def check_endings(path):
    """段落の中と、続く段落の間で、同じ文末が続くところを調べる。見出し、箇条書き、表、図、コードで区切る。"""
    lines = path.read_text(encoding="utf-8").splitlines()
    found, run = [], []

    def close():
        if len(run) >= ENDING_RUN and run[0][1]:
            found.append((run[0][0], f"「〜{run[0][1]}」で終わる文が{len(run)}つ続いています。つながる文をまとめるか、文の組み立てを変える", run[0][2]))
        run.clear()

    last = 0
    for block in blocks(path):
        if block.kind != "paragraph" or any(line.lstrip().startswith("```") for line in lines[last:block.line - 1]):
            close()
        last = block.line
        if block.kind != "paragraph":
            continue
        for match in SENTENCE.finditer(block.text):
            text = plain(match[0])
            if not re.search(r"[。！？][）」』]*$", text):
                continue
            words = re.sub(r"(（[^（）]*）)?[。！？]+[）」』]*$", "", text)
            end = next((name for name in ENDINGS if words.endswith(name)), None)
            if run and run[-1][1] != end:
                close()
            start = match.start() + len(match[0]) - len(match[0].lstrip())
            run.append((block.line + block.text.count("\n", 0, start), end, text))
    close()
    return found


def show_bold(path, name):
    print(f"太字だけの一覧（{name}）")
    for _, title, length, bolds in sections(path):
        print(f"\n## {title}（{len(bolds)}か所、文章の{share(length, bolds)}%）")
        print("\n".join(f"- {text}" for text in bolds) or "- 太字がありません")


def check_sentence(kind, sentence):
    """1文を調べ、指摘の一覧を返す。"""
    found = []
    text = plain(sentence)
    if len(text) > MAX_LENGTH:
        found.append(f"1文が{len(text)}文字あります（目安は{MAX_LENGTH}文字まで）。文を分けられないか確かめる")
    ended = re.sub(r"(（[^（）]*）)?[。！？]+[）」』]*$", "", text)
    if kind in ("paragraph", "item") and ended != text and not POLITE.search(ended):
        found.append("です・ます調ではない文です")
    if whole_bold(sentence) and (kind == "paragraph" or re.search(r"[。！？]", sentence)):
        found.append("文全体が太字です。要点になる句だけにする")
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
    if path.parent.parent.name == "lecture":  # 表紙と用語集には、解説の節がない
        found += check_bold(path)
    found += check_endings(path)
    return sorted(found, key=lambda item: item[0])


def main():
    root = Path.cwd()
    names = [name for name in sys.argv[1:] if name != "--bold"]
    targets = [Path(name).resolve() for name in names] or pages(root)
    if missing := [str(path) for path in targets if not path.is_file()]:
        sys.exit(f"ファイルがありません：{'、'.join(missing)}")
    if "--bold" in sys.argv[1:]:
        for path in targets:
            show_bold(path, path.relative_to(root) if path.is_relative_to(root) else path)
        return
    lines = []
    for path in targets:
        name = path.relative_to(root) if path.is_relative_to(root) else path
        for line, message, text in check(path):
            lines += [f"- {name}:{line}: {message}", f"    {text if len(text) <= 60 else text[:60] + '…'}"]
    print("\n".join(["確かめるところ（文章）", *lines]) if lines else "文章に、確かめるところはありません")


if __name__ == "__main__":
    main()

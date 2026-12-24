# 教材の制作環境。版を変えるときは、チェックサムも合わせて直す
FROM mcr.microsoft.com/devcontainers/python:3.3.4-3.13-trixie

ARG TARGETARCH
ARG QUARTO_VERSION=1.11.9
ARG MANIM_VERSION=0.22.1
ARG PLAYWRIGHT_VERSION=1.66.0
ARG PYYAML_VERSION=6.0.5
ARG FONTTOOLS_VERSION=4.69.1
ARG MATPLOTLIB_VERSION=3.11.2
# 書体は google/fonts のコミットで固定する
ARG FONTS_COMMIT=ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9

SHELL ["/bin/bash", "-euo", "pipefail", "-c"]

# Manim（pycairo、ManimPango）のビルドに要るもの
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      build-essential pkg-config libcairo2-dev libpango1.0-dev fontconfig \
 && rm -rf /var/lib/apt/lists/*

# Quarto
RUN case "$TARGETARCH" in \
      amd64) sum=64078d1623d9ab89da766591f3410a0756f3737a37efb0897c7e84b863bf092a ;; \
      arm64) sum=17aef0c6b02c93a295483063571b5db3315095fe76f4274f286f1f9e44cdac9e ;; \
      *) echo "対応していないCPUです: $TARGETARCH" >&2; exit 1 ;; \
    esac \
 && curl -fsSL -o /tmp/quarto.deb "https://github.com/quarto-dev/quarto-cli/releases/download/v${QUARTO_VERSION}/quarto-${QUARTO_VERSION}-linux-${TARGETARCH}.deb" \
 && echo "$sum  /tmp/quarto.deb" | sha256sum -c - \
 && dpkg -i /tmp/quarto.deb \
 && rm /tmp/quarto.deb

# 書体（どちらも SIL Open Font License 1.1）
# 配布元は太さを変えられる形式で、図に埋め込むと最も細い太さになることがある。標準と太字に分けて入れる
RUN dir=/usr/local/share/fonts/courseware \
 && base="https://raw.githubusercontent.com/google/fonts/${FONTS_COMMIT}/ofl" \
 && mkdir -p "$dir" /tmp/fonts \
 && curl -fsSL -o /tmp/fonts/NotoSansJP.ttf "$base/notosansjp/NotoSansJP%5Bwght%5D.ttf" \
 && curl -fsSL -o /tmp/fonts/RobotoMono.ttf "$base/robotomono/RobotoMono%5Bwght%5D.ttf" \
 && echo "c2f3b4d463500a2ddcd3849cded1fceeb9fd6d1c32e6cbecd568453ba50fc68f  /tmp/fonts/NotoSansJP.ttf" | sha256sum -c - \
 && echo "66a80e79d17e4c7cabd162e2916578a4cc08fd19eef6e2a643305eae9c567b2b  /tmp/fonts/RobotoMono.ttf" | sha256sum -c - \
 && python -m venv /tmp/fonts/venv \
 && /tmp/fonts/venv/bin/pip install --no-cache-dir "fonttools==${FONTTOOLS_VERSION}" \
 && for name in NotoSansJP RobotoMono; do \
      /tmp/fonts/venv/bin/fonttools varLib.instancer --static --update-name-table -o "$dir/$name-Regular.ttf" "/tmp/fonts/$name.ttf" wght=400; \
      /tmp/fonts/venv/bin/fonttools varLib.instancer --static --update-name-table -o "$dir/$name-Bold.ttf" "/tmp/fonts/$name.ttf" wght=700; \
    done \
 && rm -rf /tmp/fonts \
 && fc-cache -f

# Manim、図を作るときに使う Matplotlib と fontTools（書体の一部を図に埋め込む）、画面の確認に使う Playwright（Chromium）、状態ファイルを読む PyYAML
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
RUN pip install --no-cache-dir "manim==${MANIM_VERSION}" "matplotlib==${MATPLOTLIB_VERSION}" "fonttools==${FONTTOOLS_VERSION}" "playwright==${PLAYWRIGHT_VERSION}" "pyyaml==${PYYAML_VERSION}" \
 && playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

# 名前付きボリュームの置き場所。先に作っておくと、ボリュームの所有者が vscode になる
RUN install -d -o vscode -g vscode /home/vscode/.claude /home/vscode/.config /home/vscode/.config/gh

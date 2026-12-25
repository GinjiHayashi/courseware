# 期待どおりになったかを確かめる。1つでも違えば、0以外で終わる
set -e
grep -q "ここに" "$RESULTS/start.md"

"""道具の準備（setup_env.py）を確かめる。道具がそろった環境で実行する。何も入れ直さない。

使い方: python tests/setup/check.py
"""

import http.server
import importlib.util
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parents[2] / "plugins/courseware/kit/tools/setup_env.py"
spec = importlib.util.spec_from_file_location("setup_env", SCRIPT)
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

failed = []


def report(ok, label):
    print(("  OK  " if ok else "  NG  ") + label)
    if not ok:
        failed.append(label)


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"changed")

    def log_message(self, *args):
        pass


r = subprocess.run([sys.executable, SCRIPT, "--check"], capture_output=True, text=True)
report(r.returncode == 0 and "そろっています" in r.stdout, "そろっている環境では、何も入れずに終わる " + r.stdout.strip())

with tempfile.TemporaryDirectory() as temp:
    setup.ROOT = Path(temp)
    listed = setup.ROOT / "requirements.txt"
    listed.write_text("# 注釈==1.0\nno-such-library==1.2.3  # 用途\n", encoding="utf-8")
    report(setup.missing_packages() == ["no-such-library==1.2.3"], "requirements.txt の足りないライブラリだけを挙げる")
    setup.FONT_DIR = setup.ROOT / "fonts"
    report(setup.missing_fonts() == ["NotoSansJP", "RobotoMono"], "書体がないことに気づく")
    icons = setup.ICON_DIR
    report(all(any((icons / path).glob("*.svg")) for path in ("tabler/icons/outline", "tabler/icons/filled", "logos/icons")),
           "アイコンの素材集が、説明どおりの場所にある")
    report(setup.manim_ready(), "動画を作る Manim が入っている（--manim）")
    setup.MANIM_DIR = setup.ROOT / "manim"
    report(not setup.manim_ready(), "Manim がないことに気づく")
    setup.ICON_DIR = setup.ROOT / "icons"
    report(setup.missing_icons() == ["tabler", "logos"], "アイコンがないことに気づく")

server = http.server.HTTPServer(("127.0.0.1", 0), Page)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    setup.download(f"http://127.0.0.1:{server.server_port}/", "0" * 64)
    report(False, "チェックサムが違うファイルを受け付けない")
except RuntimeError as error:
    report("チェックサムが違います" in str(error), "チェックサムが違うファイルを受け付けない")
server.shutdown()

sys.exit(1 if failed else 0)

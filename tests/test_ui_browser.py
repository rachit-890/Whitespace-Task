"""T4: drive the real page in headless Chrome (DevTools protocol, no extra packages).

Starts the real server on a free port, then runs tools/ui_check.mjs, which clicks through every role,
asserts what each role sees, captures screenshots, and fails on console errors, CSP violations or any
request that leaves the page's own origin. Skipped when node or Chrome is missing.
"""
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")

pytestmark = pytest.mark.skipif(not (NODE and CHROME), reason="needs node and Chrome/Chromium")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_browser_click_through_for_every_role(tmp_path):
    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/meta", timeout=1)
                break
            except Exception:
                time.sleep(0.2)
        r = subprocess.run([NODE, "tools/ui_check.mjs", f"http://127.0.0.1:{port}", str(tmp_path)], cwd=ROOT,
                           capture_output=True, text=True, timeout=240, env={"CHROME": CHROME, "PATH": "/usr/bin:/bin:" + str(Path(NODE).parent)})
        out = r.stdout + r.stderr
        assert r.returncode == 0, out
        m = re.search(r"(\d+) of (\d+) browser checks passed", out)
        assert m and m.group(1) == m.group(2) and int(m.group(2)) >= 40, out
        assert (tmp_path / "desktop.png").stat().st_size > 10_000 and (tmp_path / "mobile.png").stat().st_size > 10_000
    finally:
        server.terminate()
        try:
            server.wait(timeout=8)
        except subprocess.TimeoutExpired:
            server.kill()

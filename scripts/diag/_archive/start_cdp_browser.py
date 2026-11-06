# -*- coding: utf-8 -*-
"""start_cdp_browser.py — 为 param_drawables 探针起一个常驻 CDP 浏览器。

`build_param_drawables.py --probe` 假定已有浏览器在 CDP 端口（默认 9333）上，
但它自己**不启动**浏览器。本脚本补上这一步。

用法：
  py -3 scripts/diag/start_cdp_browser.py            # 默认 9333
  py -3 scripts/diag/start_cdp_browser.py --port 9333
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import paths as P  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9333
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_param_{PORT}")
URL = "http://127.0.0.1:8777/gallery_v2/index.html"


def main():
    # 清理旧进程
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % PROFILE.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 等 CDP 就绪
    for i in range(60):
        try:
            v = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version"))
            print(f"  ✅ CDP 就绪: {v.get('Browser')}")
            print(f"     webSocketDebuggerUrl = {v.get('webSocketDebuggerUrl')}")
            return 0
        except Exception:
            pass
        time.sleep(0.5)
    print("  ❌ CDP 未就绪")
    return 1


if __name__ == "__main__":
    sys.exit(main())
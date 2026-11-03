# -*- coding: utf-8 -*-
"""diag_server_correct.py — 用**本仓库**的 Output 目录启动服务器并验证（只读）。

事故（2026-11-03）：
  `http://127.0.0.1:8777/` 实际 serving 的是 **`D:\Azur Lane Assets\Output\gallery_v2`**
  （另一个副本），不是本仓库的 `D:\azurlane-assetbundle-toolkit\Output\gallery_v2`。
  证据：`index.json` 服务器返回 925029 B，本地只有 2136 B；
        `costume_params.json` 服务器 404，本地 59358 B。
  ⇒ 本轮所有 CDP 取证都跑在错误产物上，结论需全部重测。

本脚本：
  ① 在本仓库 Output/gallery_v2 上起一个**已知端口**的静态服务器
  ② 逐个探测关键 JSON 是否 200 且大小与本地一致
  ③ 打印 CDP 用的 URL，供后续探针使用
"""
import http.server
import json
import os
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GALLERY = os.path.join(ROOT, "Output")     # 服务器根 = Output（URL 里带 /gallery_v2/）

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8791
KEYS = ["index.json", "costume_params.json", "l2d_runtime_meta.json",
        "motion_curve_sets.json", "param_drawables.json", "touchareas.json",
        "index.html", "motion_chain.json", "anim_state.json", "ship_l2d_map.json"]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def free_port(p):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", p))
        s.close()
        return True
    except OSError:
        return False


def main():
    if not os.path.isdir(GALLERY):
        print(f"!! 缺目录 {GALLERY}")
        return 2
    if not free_port(PORT):
        print(f"!! 端口 {PORT} 被占用，请用 --port 换一个")
        return 2

    os.chdir(GALLERY)
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(0.6)
    print(f"== 已在 {GALLERY} 起服务器，端口 {PORT}\n")

    base = f"http://127.0.0.1:{PORT}/gallery_v2"
    print("=" * 82)
    print(f"{'文件':<28}{'HTTP':>6}{'服务器字节':>14}{'本地字节':>12}{'一致':>6}")
    print("=" * 82)
    all_ok = True
    for k in KEYS:
        lp = os.path.join(GALLERY, "gallery_v2", k)
        lsize = os.path.getsize(lp) if os.path.isfile(lp) else None
        try:
            r = urllib.request.urlopen(f"{base}/{k}", timeout=10)
            body = r.read()
            code, ssize = r.status, len(body)
        except Exception as e:
            code, ssize = getattr(e, "code", "ERR"), None
        same = "✅" if (lsize is not None and ssize == lsize) else "❌"
        if same == "❌":
            all_ok = False
        print(f"{k:<28}{str(code):>6}{str(ssize):>14}{str(lsize):>12}{same:>6}")

    print("\n" + "=" * 82)
    print("判定")
    print("=" * 82)
    if all_ok:
        print("  ✅ 全部文件可达且大小一致 ⇒ 这是**本仓库**的产物")
        print(f"\n  后续探针请用：")
        print(f"    GALLERY_URL=http://127.0.0.1:{PORT}/gallery_v2/index.html")
        print(f"    或 --port {PORT}")
    else:
        print("  ❌ 有不一致项 ⇒ 服务器根可能仍不对，或本地缺文件")

    # 顺带核对：本仓库的 costume_params.json 里 ougen_8 是否有丝袜条目
    cp = os.path.join(GALLERY, "gallery_v2", "costume_params.json")
    if os.path.isfile(cp):
        with open(cp, encoding="utf-8") as f:
            d = json.load(f)
        v = d.get("ougen_8") or []
        print(f"\n  本仓库 costume_params.json: {len(d)} 个模型；ougen_8 有 {len(v)} 条")
        ids = [it.get("id") for it in v]
        print(f"    ids: {ids}")
        silk = [it for it in v if it.get("id") in ("Stock1", "Stock2", "ShoseOff")]
        print(f"    丝袜条目: {len(silk)} 个")
        for it in silk:
            print(f"      {json.dumps(it, ensure_ascii=False)}")

    print("\n  服务器在后台线程运行；本脚本退出后即停。")
    print("  要长期服务请用 scripts/diag/ensure_server_l2d.py（但需确认它的根目录）。")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
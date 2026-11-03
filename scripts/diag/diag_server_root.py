# -*- coding: utf-8 -*-
"""diag_server_root.py — 找出 8777 服务器真实根目录（只读）。"""
import json
import os
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    base = "http://127.0.0.1:8777"
    probes = [
        "/gallery_v2/index.json",
        "/gallery_v2/costume_params.json",
        "/gallery_v2/l2d_runtime_meta.json",
        "/gallery_v2/motion_curve_sets.json",
        "/gallery_v2/param_drawables.json",
        "/gallery_v2/touchareas.json",
        "/gallery_v2/index.html",
        "/gallery_v2/motion_chain.json",
        "/gallery_v2/anim_state.json",
        "/gallery_v2/bgm.json",
    ]
    print("=" * 78)
    print(f"{base} 可达性")
    print("=" * 78)
    for p in probes:
        try:
            r = urllib.request.urlopen(base + p, timeout=8)
            n = len(r.read())
            print(f"  200  {n:>9} B  {p}")
        except Exception as e:
            code = getattr(e, "code", "ERR")
            print(f"  {code}  {'':>9}  {p}")

    # 本地实际文件
    print("\n" + "=" * 78)
    print("本地 Output/gallery_v2 实际文件")
    print("=" * 78)
    d = os.path.join(ROOT, "Output", "gallery_v2")
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".json") or fn.endswith(".html"):
            p = os.path.join(d, fn)
            print(f"  {os.path.getsize(p):>9} B  {fn}")

    print("\n" + "=" * 78)
    print("判定")
    print("=" * 78)
    print("  若 index.json 200 而 costume_params.json 404：")
    print("   ⇒ 服务器**不是** serving Output/gallery_v2（根目录不同），")
    print("     或该目录下这些文件是被后加的、服务器有缓存白名单。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
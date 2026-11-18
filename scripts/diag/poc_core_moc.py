# -*- coding: utf-8 -*-
"""PoC 页：直接探 live2dcubismcore 5.1.0 是否缺 5.3 新增的 hasMocConsistency。"""
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

EXPRS = [
    ("proto.props",
     "window.Live2DCubismCore ? Object.getOwnPropertyNames(window.Live2DCubismCore.Moc.prototype).join(',') : 'none'"),
    ("hasMocConsistency",
     "window.Live2DCubismCore ? String(typeof window.Live2DCubismCore.Moc.prototype.hasMocConsistency) : 'none'"),
    ("model.fromMoc",
     "window.Live2DCubismCore && window.Live2DCubismCore.Model ? String(typeof window.Live2DCubismCore.Model.fromMoc) : 'none'"),
    # 直接拿真实 moc3 试一次 fromArrayBuffer，看报什么
    ("try.fromArrayBuffer",
     "(async () => { try { const r = await fetch('/Resources/abeikelongbi_3/abeikelongbi_3.moc3');"
     " const b = await r.arrayBuffer();"
     " const m = window.Live2DCubismCore.Moc.fromArrayBuffer(b);"
     " return 'OK moc=' + String(!!m) + ' ver=' + String(window.Live2DCubismCore.Version.csmGetMocVersion(b));"
     " } catch (e) { return 'ERR ' + String(e); } })()"),
]


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5199/"
    pg = poc_cdp.open_poc_page(url, tag="dbg5")
    try:
        time.sleep(7)
        for label, expr in EXPRS:
            print("%-20s => %s" % (label, pg.ev(expr)))
        print("%-20s => %s" % ("fromArrayBuffer(await)",
                               pg.ev(EXPRS[3][1], await_promise=True)))
    finally:
        pg.close()


if __name__ == "__main__":
    main()

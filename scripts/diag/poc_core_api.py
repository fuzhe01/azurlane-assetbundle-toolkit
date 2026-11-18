# -*- coding: utf-8 -*-
"""PoC 页：查 Live2DCubismCore.Moc 上的静态方法，判断 core 与 framework 版本是否匹配。"""
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

EXPRS = [
    ("Moc.props",
     "window.Live2DCubismCore ? Object.getOwnPropertyNames(window.Live2DCubismCore.Moc).join(',') : 'none'"),
    ("Moc.fromArrayBuffer",
     "window.Live2DCubismCore && window.Live2DCubismCore.Moc ? String(typeof window.Live2DCubismCore.Moc.fromArrayBuffer) : 'none'"),
    ("Moc._fromArrayBuffer",
     "window.Live2DCubismCore && window.Live2DCubismCore.Moc ? String(typeof window.Live2DCubismCore.Moc._fromArrayBuffer) : 'none'"),
    ("Model.props",
     "window.Live2DCubismCore ? Object.getOwnPropertyNames(window.Live2DCubismCore.Model).join(',') : 'none'"),
    ("Version.fns",
     "window.Live2DCubismCore && window.Live2DCubismCore.Version ? Object.getOwnPropertyNames(window.Live2DCubismCore.Version).join(',') : 'none'"),
    ("latestMocVersion",
     "window.Live2DCubismCore && window.Live2DCubismCore.Version ? String(window.Live2DCubismCore.Version.csmGetLatestMocVersion()) : 'none'"),
]


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5199/"
    pg = poc_cdp.open_poc_page(url, tag="dbg4")
    try:
        time.sleep(7)
        for label, expr in EXPRS:
            print("%-22s => %s" % (label, pg.ev(expr)))
    finally:
        pg.close()


if __name__ == "__main__":
    main()

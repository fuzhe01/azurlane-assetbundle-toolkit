# -*- coding: utf-8 -*-
"""PoC 页：检查 Live2DCubismCore 是否就绪。"""
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

EXPRS = [
    ("core.type", "String(typeof window.Live2DCubismCore)"),
    ("core.keys", "window.Live2DCubismCore ? Object.keys(window.Live2DCubismCore).slice(0,12).join(',') : 'none'"),
    ("core.version", "window.Live2DCubismCore && window.Live2DCubismCore.Version ? String(window.Live2DCubismCore.Version.csmGetVersion()) : 'no Version'"),
    ("core.moc", "window.Live2DCubismCore ? String(window.Live2DCubismCore.Moc) : 'none'"),
    ("scripts.n", "String(document.scripts.length)"),
    ("scripts.src", "Array.from(document.scripts).map(function(s){return s.src||'inline'}).join(' | ')"),
]


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5199/"
    pg = poc_cdp.open_poc_page(url, tag="dbg3")
    try:
        time.sleep(7)
        for label, expr in EXPRS:
            print("%-13s => %s" % (label, pg.ev(expr)))
    finally:
        pg.close()


if __name__ == "__main__":
    main()

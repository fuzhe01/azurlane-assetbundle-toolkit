# -*- coding: utf-8 -*-
"""PoC 启动诊断：dump 页面全局标志，定位 harness 卡在哪一步。"""
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

EXPRS = [
    ("models", "JSON.stringify(window.__pocModels || null)"),
    ("errors", "JSON.stringify(window.__pocErrors || [])"),
    ("d404", "JSON.stringify((window.__poc404 || []).slice(0,10))"),
    ("canvasN", "String(document.querySelectorAll('canvas').length)"),
    ("bodyLen", "String(document.body ? document.body.innerHTML.length : -1)"),
    ("gotoType", "String(typeof window.__pocGoto)"),
    ("diagType", "String(typeof window.__pocDiag)"),
]


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5199/"
    pg = poc_cdp.open_poc_page(url, tag="boot")
    try:
        for t in (4, 8, 14):
            time.sleep(t if t == 4 else (t - 4 if t == 8 else 6))
            print("--- t=%ds ---" % t)
            for label, expr in EXPRS:
                print("   %-9s => %s" % (label, pg.ev(expr)))
    finally:
        pg.close()


if __name__ == "__main__":
    main()

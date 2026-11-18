# -*- coding: utf-8 -*-
"""PoC 页调试：打开页面并 dump 诊断状态。"""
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
    ("typeof __pocGoto", "typeof window.__pocGoto"),
    ("typeof __pocDiag", "typeof window.__pocDiag"),
    ("models", "JSON.stringify(window.__pocModels)"),
    ("diag", "JSON.stringify(window.__pocDiag ? window.__pocDiag() : null)"),
    ("errors", "JSON.stringify(window.__pocErrors||[])"),
    ("f404", "JSON.stringify((window.__poc404||[]).slice(0,10))"),
    ("canvasCount", "String(document.querySelectorAll('canvas').length)"),
    ("bodyHtmlLen", "String(document.body ? document.body.innerHTML.length : -1)"),
]


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5199/"
    goto = sys.argv[2] if len(sys.argv) > 2 else ""
    pg = poc_cdp.open_poc_page(url, tag="dbg")
    try:
        time.sleep(7)
        for label, expr in EXPRS:
            print("%-14s => %s" % (label, pg.ev(expr)))
        if goto:
            print("--- goto %s ---" % goto)
            print("ret =>", pg.ev("String(window.__pocGoto && window.__pocGoto(%s))"
                                  % json.dumps(goto)))
            for i in range(12):
                time.sleep(1.0)
                d = pg.ev("JSON.stringify(window.__pocDiag ? window.__pocDiag() : null)")
                print("t=%2ds => %s" % (i + 1, d))
                if d and '"state":"loaded"' in d:
                    break
            print("errors =>", pg.ev("JSON.stringify(window.__pocErrors||[])"))
            print("f404   =>", pg.ev("JSON.stringify((window.__poc404||[]).slice(0,20))"))
    finally:
        pg.close()


if __name__ == "__main__":
    main()

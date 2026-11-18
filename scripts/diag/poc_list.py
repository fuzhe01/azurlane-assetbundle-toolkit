# -*- coding: utf-8 -*-
"""PoC：列出 feiteliekaer_4 的动作组名与目标 drawable 名（G-19 前置排查）。"""
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

MODEL = sys.argv[1] if len(sys.argv) > 1 else "feiteliekaer_4"
FILTER = sys.argv[2] if len(sys.argv) > 2 else "ArtMesh2"


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", tag="grp")
    try:
        time.sleep(6)
        print("goto =>", pg.ev("String(window.__pocGoto(%s))" % json.dumps(MODEL)))
        for i in range(40):
            time.sleep(0.8)
            d = pg.ev("JSON.stringify(window.__pocDiag?window.__pocDiag():null)")
            if d and '"state":"loaded"' in d:
                print("loaded t=%.1fs" % ((i + 1) * 0.8))
                break

        g = pg.ev("JSON.stringify(window.__pocGroups?window.__pocGroups():[])")
        groups = json.loads(g) if g else []
        print("\nmotion groups (%d):" % len(groups))
        print("  ", groups)

        n = pg.ev("JSON.stringify(window.__pocDrawNames?window.__pocDrawNames(%s):[])"
                  % json.dumps(FILTER))
        names = json.loads(n) if n else []
        print("\ndrawable names matching %r (%d):" % (FILTER, len(names)))
        print("  ", names[:40])
    finally:
        pg.close()


if __name__ == "__main__":
    main()

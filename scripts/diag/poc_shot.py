# -*- coding: utf-8 -*-
"""PoC：切到指定模型，CDP 截图落盘（供目视核对官方 framework 渲染是否正确）。

⚠️ 守看图预算（AGENTS.md）：默认最长边 1024、≤200 KB；只落盘，不进上下文。

用法：py -3 scripts/diag/poc_shot.py <modelKey> [outPng]
"""
import base64
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "feiteliekaer_4"
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        ROOT, ".diag", "cubism_fw", "shot_%s.png" % key)
    url = os.environ.get("POC_URL", "http://127.0.0.1:5199/")

    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="shot")
    try:
        time.sleep(6)
        print("goto =>", pg.ev("String(window.__pocGoto && window.__pocGoto(%r))" % key))
        for i in range(25):
            time.sleep(1.0)
            d = pg.ev("JSON.stringify(window.__pocDiag ? window.__pocDiag() : null)")
            if d and '"state":"loaded"' in d:
                print("loaded at t=%ds" % (i + 1))
                break
        time.sleep(2.0)
        raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
        png = base64.b64decode(raw["data"])
        with open(out, "wb") as f:
            f.write(png)
        print("raw: %s  %.0f KB" % (out, len(png) / 1024.0))
        print("diag =>", pg.ev("JSON.stringify(window.__pocDiag())"))

        # 缩到预算内（≤1024 最长边、≤200 KB）
        from PIL import Image
        im = Image.open(out).convert("RGB")
        w, h = im.size
        m = max(w, h)
        if m > 1024:
            k = 1024.0 / m
            im = im.resize((int(w * k), int(h * k)), Image.LANCZOS)
        small = out.replace(".png", "_small.png")
        q = 88
        while True:
            im.save(small, "JPEG", quality=q) if False else im.save(
                small.replace("_small.png", "_small.jpg"), "JPEG", quality=q)
            p = small.replace("_small.png", "_small.jpg")
            if os.path.getsize(p) <= 200 * 1024 or q <= 40:
                break
            q -= 8
        print("small: %s  %dx%d  %.0f KB" % (p, im.size[0], im.size[1],
                                             os.path.getsize(p) / 1024.0))
    finally:
        pg.close()


if __name__ == "__main__":
    main()

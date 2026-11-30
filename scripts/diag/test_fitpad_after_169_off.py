# -*- coding: utf-8 -*-
"""16:9 已关的前提下，测 FIT_PAD 对 Param373 视觉变化量的影响。

当年 10-30 的取景：baseK = min(cw/fw, ch/fh)，FIT_PAD=1.06，无 16:9 子矩形。
记录：Param373 0→20 变化 65.4%，包围盒 [25,78..1105,700] 宽 1080。
当前（16:9 已关、FIT_PAD=1.0）：30.11%，宽 899。
"""
import base64, json, os, sys, time
import numpy as np
from PIL import Image

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

OUT = os.path.join(ROOT, ".diag", "repro_174")


def run(pad):
    pg = poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",
                               win=(1400, 1000), tag="fp" + str(pad).replace(".", ""))
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)") == "function":
                break
        pg.ev("window.__l2FitPad=%s;1" % pad)
        pg.ev("(()=>{const t=document.getElementById('mTabs');"
              "const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');"
              "if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'") == "y":
                break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)
        sc = pg.ev("(()=>{const m=window.__l2ModelRef();return String(+m.scale.x.toFixed(5))})()")
        shots = {}
        for v in (0, 20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);"
                  "window.__l2DragTarget['Param373']=%s;return 1})()" % v)
            time.sleep(1.2)
            raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
            p = os.path.join(OUT, "fp%s_v%d.png" % (str(pad).replace(".", ""), v))
            open(p, "wb").write(base64.b64decode(raw["data"]))
            shots[v] = p
        A = np.asarray(Image.open(shots[0]).convert("RGB")).astype(int)
        B = np.asarray(Image.open(shots[20]).convert("RGB")).astype(int)
        rect = json.loads(pg.ev(
            "(()=>{const c=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');"
            "const r=c.getBoundingClientRect();"
            "return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});})()"))
        x0, y0, w, h = int(rect["x"]), int(rect["y"]), int(rect["w"]), int(rect["h"])
        a = A[y0:y0 + h, x0:x0 + w]
        b = B[y0:y0 + h, x0:x0 + w]
        m = (np.abs(a - b).max(axis=2)) > 8
        ys, xs = np.nonzero(m)
        box = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if m.any() else None
        return sc, round(m.sum() / m.size * 100, 2), box
    finally:
        pg.close()


def main():
    os.makedirs(OUT, exist_ok=True)
    print("%-8s %-10s %-10s %s" % ("pad", "scale", "变化%", "包围盒"))
    for pad in (1.0, 1.06, 1.12):
        sc, r, box = run(pad)
        print("%-8s %-10s %-10s %s" % (pad, sc, r, box))
    print()
    print("当年: 65.4%  包围盒 [25,78..1105,700] 宽1080")


if __name__ == "__main__":
    main()

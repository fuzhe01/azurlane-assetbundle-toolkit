# -*- coding: utf-8 -*-
"""用产品自己的入口走一遍 MoveCamera，看画面是否真的分屏。

前面直接 setParameterValueByIndex 被 core.update 的 loadParameters 复原了，
所以顶点不动是"写入被复原"，不代表 MoveCamera 无效。

这里改用产品的 paramExec / __l2DragTarget 写入路径，
然后用 CDP 截图对比 -1 / +1 两档画面。
"""
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

BASE = "http://127.0.0.1:8778/gallery_v2"
OUT = os.path.join(ROOT, ".diag", "ougen8_product")


def shot(pg, name):
    os.makedirs(OUT, exist_ok=True)
    raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
    import base64
    p = os.path.join(OUT, name)
    with open(p, "wb") as f:
        f.write(base64.b64decode(raw["data"]))
    return p


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="prd")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)") == "function":
                break
        pg.ev(r"""(() => { const t=document.getElementById('mTabs');
          const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');
          if(e) e.click(); return 1; })()""")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'") == "y":
                break

        # 列可用的写入出口
        exits = pg.ev(r"""JSON.stringify({
          l2DragTarget: typeof window.__l2DragTarget,
          paramExecPut: typeof window.__l2ParamExecPut,
          setParam: typeof window.__l2SetParam,
          play: typeof window.__l2play
        })""")
        print("exits =", exits)

        # 用 paramExec.put 写（产品单一写入口）
        for v, name in ((-1, "m1.png"), (1, "p1.png")):
            r = pg.ev("""(() => {
              try {
                if (typeof window.__l2ParamExecPut === 'function') {
                  window.__l2ParamExecPut('MoveCamera', %s, 30);
                  return 'put ok';
                }
                return 'no put';
              } catch(e){ return 'ERR '+String(e); }
            })()""" % v)
            time.sleep(1.2)
            pv = pg.ev("""(() => { const c=window.__l2CoreRef();
              const i=c.getParameterIndex('MoveCamera');
              return String(c.getParameterValueByIndex(i)); })()""")
            print("v=%s put=%s readback=%s" % (v, r, pv))
            shot(pg, name)

        # 拼图
        from PIL import Image, ImageDraw
        ims = []
        for f, lbl in (("m1.png", "MoveCamera=-1"), ("p1.png", "MoveCamera=+1")):
            p = os.path.join(OUT, f)
            if os.path.exists(p):
                im = Image.open(p).convert("RGB")
                w, h = im.size
                k = 560.0 / max(w, h)
                im = im.resize((int(w*k), int(h*k)), Image.LANCZOS)
                ims.append((im, lbl))
        if len(ims) == 2:
            cw = max(i.size[0] for i, _ in ims); ch = max(i.size[1] for i, _ in ims)
            sheet = Image.new("RGB", (2*(cw+8)+8, ch+30+8), (24,26,32))
            d = ImageDraw.Draw(sheet)
            for n, (im, lbl) in enumerate(ims):
                x = 8+n*(cw+8)
                sheet.paste(im, (x, 8)); d.text((x+4, ch+12), lbl, fill=(230,230,235))
            out = os.path.join(OUT, "compare.jpg")
            sheet.save(out, "JPEG", quality=88)
            print("sheet:", out, sheet.size)
    finally:
        pg.close()


if __name__ == "__main__":
    main()
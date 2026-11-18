# -*- coding: utf-8 -*-
"""用 __l2DragTarget 直接写 MoveCamera（页面唯一有效写入源），观察画面与顶点。

前面 core.setParameterValueByIndex 被 loadParameters 复原是预期的。
产品的常驻写入源是 __l2DragTarget[param]，stateApply 每帧 put 它。
这里直接写这个表，等几帧，再看参数值 + 顶点 + 截图。
"""
import base64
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
OUT = os.path.join(ROOT, ".diag", "ougen8_dragtarget")
os.makedirs(OUT, exist_ok=True)


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="dt")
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
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.0)

        for v in (-1, 0, 1):
            # 写 __l2DragTarget
            pg.ev("(() => { window.__l2DragTarget=window.__l2DragTarget||Object.create(null); window.__l2DragTarget['MoveCamera']=%s; return 1; })()" % v)
            time.sleep(1.0)
            st = pg.ev(r"""(() => {
              const c=window.__l2CoreRef();
              const i=c.getParameterIndex('MoveCamera');
              const p=c.getDrawableVertexPositions(632);
              return JSON.stringify({
                param:+c.getParameterValueByIndex(i).toFixed(3),
                tgt:window.__l2DragTarget['MoveCamera'],
                v632: p?[+p[0].toFixed(2),+p[1].toFixed(2)]:null
              });
            })()""")
            raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
            with open(os.path.join(OUT, "dt_%s.png" % str(v).replace("-", "m")), "wb") as f:
                f.write(base64.b64decode(raw["data"]))
            print("v=%s => %s" % (v, st))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
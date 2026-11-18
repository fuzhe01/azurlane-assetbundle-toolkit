# -*- coding: utf-8 -*-
"""ougen_8 分屏线真实拖动验证（在 splitDbg 给出的真实线位置按）。

关键点：之前拖动在画布中心 x0，但分屏线在 sx=1222（可能出画布），
根本没命中。这次直接从 __l2SplitDbg 拿 sx，在正确位置按下。

同时验证：
  A. idle8 下 Param373 的曲线值 + 线的屏幕位置
  B. 在 sx 位置真实拖动 → Param373 是否变化
  C. 若线出画布 → 说明 idle8 默认档看不到线，需要先调参数把它拉进来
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


def state(pg):
    return pg.ev(r"""(() => {
      const c=window.__l2CoreRef(); if(!c) return '{}';
      const i=c.getParameterIndex('Param373');
      const r={p373: i<0?'NO_IDX':+c.getParameterValueByIndex(i).toFixed(3)};
      r.tgt = window.__l2DragTarget && window.__l2DragTarget['Param373'];
      r.group = (window.__l2CurGroup && window.__l2CurGroup()) || 
                (document.getElementById('l2Curr')?document.getElementById('l2Curr').textContent:null);
      return JSON.stringify(r);
    })()""")


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1400, 1000), tag="rd")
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
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y":
                break

        print("play idle8:", pg.ev("(typeof window.__l2play==='function')?String(window.__l2play('idle8')):'no'"))
        time.sleep(2.5)
        print("state:", state(pg))

        wrap = json.loads(pg.ev(r"""(() => { const w=document.getElementById('l2wrap');
          const r=w.getBoundingClientRect();
          return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height,
                                 right:r.right,bottom:r.bottom}); })()"""))
        print("wrap:", wrap)

        # 在不同 cy 上取 splitDbg，看线在哪
        for frac in (0.3, 0.5, 0.7):
            cy = wrap["y"] + wrap["h"]*frac
            dbg = pg.ev("(typeof window.__l2SplitDbg==='function')?JSON.stringify(window.__l2SplitDbg(%d)):'no'" % int(cy))
            print("cy=%.0f:" % cy, dbg)

        # 直接把 Param373 设到中间档 10，让线进画布
        print("\n--- 设 Param373=10 让线进画布 ---")
        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=10;return 1})()")
        time.sleep(1.0)
        print("state:", state(pg))
        cy = wrap["y"] + wrap["h"]*0.5
        dbg = json.loads(pg.ev("JSON.stringify(window.__l2SplitDbg(%d))" % int(cy)))
        print("splitDbg:", dbg)
        sx = dbg[-1].get("sx") if dbg and isinstance(dbg,list) else None
        print("line sx =", sx)

        if sx and wrap["x"] <= sx <= wrap["right"]:
            print("\n--- 在 sx=%.0f 真实拖动 ---" % sx)
            y = int(cy)
            x0 = int(sx)
            pg.cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":x0,"y":y,"button":"left","buttons":1,"clickCount":1})
            time.sleep(0.2)
            print("down:", state(pg))
            for dx in (-40, -80, -120, 40, 80):
                pg.cmd("Input.dispatchMouseEvent", {"type":"mouseMoved","x":x0+dx,"y":y,"button":"left","buttons":1})
                time.sleep(0.2)
                print("  move %+d:" % dx, state(pg))
            pg.cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":x0+80,"y":y,"button":"left","buttons":0,"clickCount":1})
            time.sleep(0.3)
            print("up:", state(pg))
        else:
            print("\n!! 线不在画布内 (sx=%s, canvas=[%.0f,%.0f])，无法直接拖" % (sx, wrap["x"], wrap["right"]))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
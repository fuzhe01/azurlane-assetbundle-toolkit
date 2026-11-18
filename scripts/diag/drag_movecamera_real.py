# -*- coding: utf-8 -*-
"""用真实鼠标事件拖 ougen_8 分屏线，观察 MoveCamera 是否变化 + 画面。

前面所有直接写入都被 _initOvHold 每帧重申 start_value=0 覆盖了。
产品的真实拖动路径会写 __l2DragTarget[param]，那个才是常驻有效的写入源。

做法：CDP Input.dispatchMouseEvent 在画布上拖，
同时轮询 core 的 MoveCamera 值 + __l2DragTarget 内容。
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


def read_state(pg):
    return pg.ev(r"""(() => {
      const c = window.__l2CoreRef ? window.__l2CoreRef() : null;
      let mc = null;
      if (c) { try { const i=c.getParameterIndex('MoveCamera');
                     mc = i<0?'NO_IDX':+c.getParameterValueByIndex(i).toFixed(3); } catch(e){ mc='ERR'; } }
      let tgt = null;
      try { tgt = window.__l2DragTarget && window.__l2DragTarget['MoveCamera']; } catch(e){}
      let p373 = null;
      if (c) { try { const i=c.getParameterIndex('Param373');
                     p373 = i<0?'NO_IDX':+c.getParameterValueByIndex(i).toFixed(3); } catch(e){} }
      return JSON.stringify({MoveCamera:mc, target:tgt, Param373:p373});
    })()""")


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="drag")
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

        # 播 idle8（分屏线所在状态）
        print("play idle8 =>", pg.ev("(typeof window.__l2play==='function')?String(window.__l2play('idle8')):'no'"))
        time.sleep(2.0)
        print("before:", read_state(pg))

        # 拿 wrap 区域
        wrap = json.loads(pg.ev(r"""(() => {
          const w=document.getElementById('l2wrap');
          const r=w.getBoundingClientRect();
          return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});
        })()"""))
        print("wrap:", wrap)

        # 分屏线诊断（拿线的屏幕 x）
        cy = wrap["y"] + wrap["h"]/2
        dbg = pg.ev("(typeof window.__l2SplitDbg==='function')?JSON.stringify(window.__l2SplitDbg(%d)):'no'" % int(cy))
        print("splitDbg:", dbg)

        # 在画布中间横向拖
        y = int(cy)
        x0 = int(wrap["x"] + wrap["w"]*0.5)
        pg.cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":x0,"y":y,"button":"left","buttons":1,"clickCount":1})
        time.sleep(0.15)
        print("after down:", read_state(pg))
        for dx in (60, 120, 180, 240):
            pg.cmd("Input.dispatchMouseEvent", {"type":"mouseMoved","x":x0+dx,"y":y,"button":"left","buttons":1})
            time.sleep(0.15)
            print("  drag +%d:" % dx, read_state(pg))
        pg.cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":x0+240,"y":y,"button":"left","buttons":0,"clickCount":1})
        time.sleep(0.3)
        print("after up:", read_state(pg))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
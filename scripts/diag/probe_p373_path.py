# -*- coding: utf-8 -*-
"""验证原始 Param373 路径的拖动是否真的可用（回退决策依据）。

播 idle8 → Param373 被曲线驱动到 ~9.42 → 分屏线在画布内 → 
模拟真实拖动 → 看 Param373 是否变化。

若原始路径能用 ⇒ 回退我的 MoveCamera 改动，保留原状
若原始路径也不能用 ⇒ 两个都不行，需另想办法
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
      const c=window.__l2CoreRef(); if(!c) return 'NO_CORE';
      const r={};
      for(const p of ['Param373','MoveCamera','Param147']){
        const i=c.getParameterIndex(p);
        r[p]= i<0?'NO_IDX':+c.getParameterValueByIndex(i).toFixed(3);
      }
      r.tgt373 = window.__l2DragTarget && window.__l2DragTarget['Param373'];
      r.tgtMC  = window.__l2DragTarget && window.__l2DragTarget['MoveCamera'];
      return JSON.stringify(r);
    })()""")


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="p373")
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
        print("after idle8:", state(pg))

        # 直接写 __l2DragTarget['Param373']，看参数是否跟随（曲线会不会覆盖）
        for v in (0, 5, 15, 20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()" % v)
            time.sleep(0.8)
            print("  tgt373=%s =>" % v, state(pg))

        # 清掉
        pg.ev("(()=>{delete window.__l2DragTarget['Param373'];return 1})()")
        time.sleep(0.5)
        print("after clear:", state(pg))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
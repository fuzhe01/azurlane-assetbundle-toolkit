# -*- coding: utf-8 -*-
"""裁决：页面 core 能否用 getParameterIndex('MoveCamera') 找到参数？

PoC 实测：getParameterIndex('MoveCamera') 返回 582（=count，找不到），
         自遍历 getParameterId(i).getString().s 能找到 idx=63。
若页面也一样 ⇒ 所有用 getParameterIndex 的写入路径（paramExec / splitCalib / 探针）
              对 MoveCamera 全部失效，这就是分屏换不成的根因。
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

JS = r"""
(() => {
  const c = window.__l2CoreRef ? window.__l2CoreRef() : null;
  if (!c) return JSON.stringify({err:'NO_CORE'});
  const byName = c.getParameterIndex('MoveCamera');
  let byScan=-1, name63='';
  for(let i=0;i<c.getParameterCount();i++){
    try{ const s=c.getParameterId(i).getString().s;
         if(s==='MoveCamera') byScan=i;
         if(i===63) name63=s;
    }catch(e){}
  }
  // 也测 Param373 / touch_drag28 作对照
  return JSON.stringify({
    count:c.getParameterCount(),
    MoveCamera_byName:byName, MoveCamera_byScan:byScan, name63:name63,
    Param373_byName:c.getParameterIndex('Param373'),
    touch_drag28_byName:c.getParameterIndex('touch_drag28')
  });
})()
"""


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="idx2")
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
        print(pg.ev(JS))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
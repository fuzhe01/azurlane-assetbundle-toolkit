# -*- coding: utf-8 -*-
"""最终诊断：页面 core 里 MoveCamera=1 后，到底有没有任何 drawable 顶点变化。

扫描全部 842 个 drawable（不是只看 632），对比 MoveCamera -1 vs +1：
  若 0 个变 ⇒ 页面 core 完全不响应 MoveCamera
  若 N 个变（只是不含632）⇒ 我们看错了目标件，PoC 的 600 件在页面是另一批

同一 evaluate 内完成，避免 ticker 干扰。
"""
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
  const c=window.__l2CoreRef();
  const idx=c.getParameterIndex('MoveCamera');
  function snap(){
    c.update();
    const out=[];
    for(let i=0;i<c.getDrawableCount();i++){
      const p=c.getDrawableVertexPositions(i);
      let x=0,y=0,cnt=0;
      for(let k=0;k+1<p.length;k+=2){x+=p[k];y+=p[k+1];cnt++;}
      out.push([x/cnt,y/cnt]);
    }
    return out;
  }
  c.setParameterValueByIndex(idx,-1); const A=snap();
  c.setParameterValueByIndex(idx,1);  const B=snap();
  const moved=[];
  for(let i=0;i<A.length;i++){
    const d=Math.abs(B[i][0]-A[i][0])+Math.abs(B[i][1]-A[i][1]);
    if(d>0.05) moved.push([i,+d.toFixed(3)]);
  }
  moved.sort((a,b)=>b[1]-a[1]);
  return JSON.stringify({idx, count:A.length, movedCount:moved.length, top:moved.slice(0,15)});
})()
"""


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="scan")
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
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.0)
        print(pg.ev(JS))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
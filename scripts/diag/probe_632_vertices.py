# -*- coding: utf-8 -*-
"""对比 632 全部顶点：PoC 里 MoveCamera 让它怎么动，页面里为什么不动。

不只看 p[0]/p[1]，看完整顶点数组 + 该 drawable 的 parentPartIndices / 变形器。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

PROBE = r"""
(() => {
  const c=%s;
  const m=c._model, p=m.parameters;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  function snap(){
    m.update();
    const v=m.drawables.vertexPositions[632];
    return v?Array.from(v).map(x=>+x.toFixed(4)):null;
  }
  const out={idx, paramCount:p.count, drawCount:m.drawables.count,
             parentPart632:m.drawables.parentPartIndices?m.drawables.parentPartIndices[632]:'none'};
  p.values[idx]=-1; out.m1=snap();
  p.values[idx]=1;  out.p1=snap();
  return JSON.stringify(out);
})()
"""

def main():
    print("=== PAGE ===")
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="v1")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        raw=pg.ev(PROBE % "window.__l2CoreRef()")
        j=json.loads(raw)
        print("idx=%s paramCount=%s drawCount=%s parentPart632=%s"%(j.get("idx"),j.get("paramCount"),j.get("drawCount"),j.get("parentPart632")))
        print("m1:",j.get("m1"))
        print("p1:",j.get("p1"))
        same = j.get("m1")==j.get("p1")
        print("两档顶点相同:",same)
    finally: pg.close()

    print("\n=== POC ===")
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="v2")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        raw=pg.ev(PROBE % "window.__pocCore()")
        j=json.loads(raw)
        print("idx=%s paramCount=%s drawCount=%s parentPart632=%s"%(j.get("idx"),j.get("paramCount"),j.get("drawCount"),j.get("parentPart632")))
        print("m1:",j.get("m1"))
        print("p1:",j.get("p1"))
        same = j.get("m1")==j.get("p1")
        print("两档顶点相同:",same)
    finally: pg.close()

if __name__=="__main__": main()
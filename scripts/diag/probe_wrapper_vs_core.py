# -*- coding: utf-8 -*-
"""裁决：PoC 的分屏效果来自核心 update 还是官方 framework 的包装层？

三种调用方式对比 632 顶点：
  A. 裸 core：p.values[idx]=v + m.update()
  B. 包装层：c.setParameterValueByIndex(v) + c.update()   ← 官方 framework 的 CubismModel
  C. 包装层后再读：同上 + 立即读

若只有 B/C 动 ⇒ 差异在 framework 包装层（pixi 的 CubismModel.update 可能少了什么）
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=%s;
  const m=c._model, p=m.parameters;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  function v632(){ const v=m.drawables.vertexPositions[632]; return v?[+v[0].toFixed(3),+v[1].toFixed(3)]:null; }
  const out={idx};
  // A 裸 core
  p.values[idx]=-1; m.update(); out.A_minus=v632();
  p.values[idx]=1;  m.update(); out.A_plus=v632();
  // B 包装层（若存在 setParameterValueByIndex / update）
  if(typeof c.setParameterValueByIndex==='function' && typeof c.update==='function'){
    c.setParameterValueByIndex(idx,-1); c.update(); out.B_minus=v632();
    c.setParameterValueByIndex(idx,1);  c.update(); out.B_plus=v632();
  } else { out.B='NO_WRAPPER'; }
  out.hasWrapperUpdate = typeof c.update==='function';
  out.hasWrapperSet = typeof c.setParameterValueByIndex==='function';
  return JSON.stringify(out);
})()
"""

def run(url, expr, tag, prep=None):
    pg=poc_cdp.open_poc_page(url,win=(1200,900),tag=tag)
    try:
        if prep: prep(pg)
        raw=pg.ev(JS % expr)
        j=json.loads(raw)
        print("---",tag,"---")
        for k,v in j.items(): print("  %-18s %s"%(k,v))
        return j
    finally: pg.close()

def prep_page(pg):
    for i in range(60):
        time.sleep(1)
        if pg.ev("String(typeof window.__l2Rows)")=="function": break
    pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
    for i in range(60):
        time.sleep(1)
        if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break

def prep_poc(pg):
    time.sleep(6)
    pg.ev("String(window.__pocGoto('ougen_8'))")
    for i in range(40):
        time.sleep(0.6)
        d=pg.ev("JSON.stringify(window.__pocDiag())")
        if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break

if __name__=="__main__":
    run("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8","window.__l2CoreRef()","PAGE",prep_page)
    print()
    run("http://127.0.0.1:5199/","window.__pocCore()","POC",prep_poc)
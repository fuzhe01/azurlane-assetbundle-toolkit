# -*- coding: utf-8 -*-
"""关键补测：Param373 / MoveCamera 是否改变 drawable 的 **UV**（不是顶点位置）。

用户描述「右侧画面也向右移动，角色头部一直在画面中」——
这是**贴图采样区域平移**的典型表现，在 Live2D 里靠 UV 变化实现，顶点位置可以不变。
之前所有探针都只测 vertexPositions，从未测 vertexUvs。

本脚本：对每个参数设 lo/hi，比较全部 842 件的 UV 数组。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=%s;
  const m=c._model, d=m.drawables, p=m.parameters;
  const out={};
  function findIdx(name){
    for(let i=0;i<p.count;i++){ try{ if(p.ids[i]===name) return i; }catch(e){} }
    return -1;
  }
  function snapUv(){
    m.update();
    const arr=[];
    for(let i=0;i<d.count;i++){
      const uv=d.vertexUvs[i];
      arr.push(uv?Array.from(uv).map(x=>+x.toFixed(5)):null);
    }
    return arr;
  }
  for(const name of ['Param373','MoveCamera']){
    const idx=findIdx(name);
    if(idx<0){ out[name]={err:'NO_IDX'}; continue; }
    const lo=p.minimumValues[idx], hi=p.maximumValues[idx];
    const orig=p.values[idx];
    p.values[idx]=lo; const A=snapUv();
    p.values[idx]=hi; const B=snapUv();
    p.values[idx]=orig;
    const moved=[];
    for(let i=0;i<A.length;i++){
      if(!A[i]||!B[i]) continue;
      let mx=0;
      for(let k=0;k<Math.min(A[i].length,B[i].length);k++) mx=Math.max(mx,Math.abs(B[i][k]-A[i][k]));
      if(mx>1e-4) moved.push([i,+mx.toFixed(5)]);
    }
    moved.sort((a,b)=>b[1]-a[1]);
    out[name]={idx,lo,hi,uvMovedCount:moved.length,top:moved.slice(0,10)};
  }
  return JSON.stringify(out);
})()
"""

def run(url, expr, tag, prep):
    pg=poc_cdp.open_poc_page(url,win=(1200,900),tag=tag)
    try:
        prep(pg)
        return json.loads(pg.ev(JS % expr))
    finally: pg.close()

def prep_page(pg):
    for i in range(60):
        time.sleep(1)
        if pg.ev("String(typeof window.__l2Rows)")=="function": break
    pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
    for i in range(50):
        time.sleep(1)
        if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break

def prep_poc(pg):
    time.sleep(6)
    pg.ev("String(window.__pocGoto('ougen_8'))")
    for i in range(40):
        time.sleep(0.6)
        d=pg.ev("JSON.stringify(window.__pocDiag())")
        if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break

def main():
    print("=== PAGE ===")
    a=run("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8","window.__l2CoreRef()","uv1",prep_page)
    for k,v in a.items():
        print(" %-12s uvMoved=%s top=%s"%(k,v.get("uvMovedCount"),v.get("top")))
    print()
    print("=== POC ===")
    b=run("http://127.0.0.1:5199/","window.__pocCore()","uv2",prep_poc)
    for k,v in b.items():
        print(" %-12s uvMoved=%s top=%s"%(k,v.get("uvMovedCount"),v.get("top")))

if __name__=="__main__": main()